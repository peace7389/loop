"""Checks of the probe (--probe, 2026-12-03; ~/project plans/2026-12-03-self-incast-plan.md, step 2): it only listens, and it records
what it says it records.

    python3 probe_checks.py OUT BIN      runs every check into OUT/ (all at once, CPU only, a few minutes) and prints one line each
    python3 probe_checks.py OUT BIN --check-only     the checks again on what OUT/ holds, without running anything

1. It changes nothing. Each configuration is run twice with BIN, without and with --probe=1e-05. The two give the same files byte for
   byte: metrics.json, series.csv, flows.csv, ports.csv, goodput.csv; summary.json in every value but the wall time and the run's own
   folder and name, which it lists; run_info.txt in every line but the wall time.
   Where an earlier run of the configuration exists (the reproduction of 2026-12-03; session s074's r005), the run without the probe
   is compared with it: the simulator with the probe's hook gives what it gave before. The earlier runs were made by older programs, which
   wrote less into summary.json and run_info.txt (s074: before the fixes of 2026-12-02; the reproduction: before --ownNotice and
   --lossThresholdEcmpMs, 2026-12-03 evening): what both hold is compared.
2. What it records:
   - marked shares and the servers' marked packets and notices are 0 where no switch marks (hpcc, none: ECN off);
   - paused shares are 0 with pause frames off;
   - with one server a leaf and mixed cables (plan B), each leaf routes about half its data onto its short uplinks;
   - what the leaves send up equals what they hand down to their servers, and that is the goodput with its headers (all short: nothing
     resent);
   - the data arriving at each leaf's ports to its servers, added over the servers, is what arrives at the leaves for their servers over
     short and long cables, at every row and over the measured part (no flow stays under one leaf: avoidSameLeaf);
   - at every row of series.csv, the probe's largest queue over the step that ends then is at least series.csv's max_queue_kb at that
     time;
   - each leaf's data on each of its uplinks (2026-12-04, one column a leaf-spine cable, leaf<j>_up_spine<k>_gbps): the uplinks of one
     kind of cable (topology.txt's delays against --longCableUs) add up to that leaf's sum of that kind, at every row and over the
     measured part;
   and, as numbers only: for each congestion control that marks, the packets marked in the switches, the marked packets that reached
   a receiver, and the notices that reached a sender.
"""
import json, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, str(Path.home() / "project" / "harness"))
import rdma

STEP = "1e-05"
REPRO = Path.home() / "rdma" / "repro" / "2026-12-03"
S074 = Path.home() / "project" / "sessions" / "s074" / "runs" / "r005"
SAME = ("metrics.json", "series.csv", "flows.csv", "ports.csv", "goodput.csv")


def plan_b(cc):
    b = json.loads((Path.home() / "project" / "briefs" / "long-cable-realistic.json").read_text())
    return {**rdma.values(b), "hostsPerLeaf": 1, "trafficScope": "same_site", "reorderPkts": 65536, "bufferMb": 6,
            "headroomCapKb": 1024, "pfc": "on", "rtxMode": "go_back_n", "routing": "adaptive", "crossSiteKm": 1000, "ccMode": cc}


def from_cmd(path):
    """The command of an earlier run, as written in its cmd.txt (the reproduction)."""
    return [a for a in path.read_text().split() if not a.startswith(("--name=", "--out="))][1:]


def from_opts(opts):
    flags = [f"--{k}={rdma.CHOICE_FLAG[k][v] if k in rdma.CHOICE_FLAG else v}" for k, v in opts.items() if k in rdma.SETTINGS and v != ""]
    return flags + [f"--seriesUs={rdma.series_step_us(opts)}", f"--longCableUs={rdma.LONG_US}"]


# name -> (the program's flags without --name/--out, the folder of an earlier run of it or None, does it mark)
CONFIGS = {
    "all_short_dcqcn": (from_cmd(REPRO / "all_short-pause_on-seed1" / "cmd.txt"), REPRO / "all_short-pause_on-seed1", True),
    "mixed_dcqcn": (from_cmd(REPRO / "mixed-pause_on-seed1" / "cmd.txt"), REPRO / "mixed-pause_on-seed1", True),
    "mixed_dcqcn_pause_off": (from_cmd(REPRO / "mixed-pause_off-seed1" / "cmd.txt"), REPRO / "mixed-pause_off-seed1", True),
    "s074_r005_hpcc": (from_opts(json.loads((S074 / "params.json").read_text())), S074, False),
    "plan_b_none": (from_opts(plan_b("none")), None, False),
    "plan_b_timely": (from_opts(plan_b("timely")), None, False),
}


OWN = {"wall_seconds", "name", "flows_file", "topology", "settings.out", "settings.name", "settings.flows", "settings.topology"}   # the wall time; the run's folder and name


def flat(d, pre=""):
    if isinstance(d, dict):
        return {k2: v2 for k, v in d.items() for k2, v2 in flat(v, f"{pre}.{k}" if pre else k).items()}
    if isinstance(d, list):
        return {k2: v2 for i, v in enumerate(d) for k2, v2 in flat(v, f"{pre}[{i}]").items()}
    return {pre: d}


def differ(new, old, earlier=False):
    """What differs between two output folders (empty: the same). earlier: old is a run of an older program: only what both hold."""
    bad = [f for f in SAME if not (new / f).is_file() or not (old / f).is_file() or (new / f).read_bytes() != (old / f).read_bytes()]
    if not (new / "summary.json").is_file() or not (old / "summary.json").is_file():
        return bad + ["summary.json missing"]
    a, b = flat(json.loads((new / "summary.json").read_text())), flat(json.loads((old / "summary.json").read_text()))
    keys = ((set(a) & set(b)) if earlier else (set(a) | set(b))) - OWN
    off = sorted(k for k in keys if a.get(k) != b.get(k))
    if off:
        bad.append(f"summary.json: {', '.join(off[:6])}")
    la, lb = ([l for l in (d / "run_info.txt").read_text().splitlines() if not l.startswith("wall_seconds ")] for d in (new, old))
    if (any(l not in la for l in lb) if earlier else la != lb):
        bad.append("run_info.txt")
    return bad


def rows(path):
    lines = path.read_text().splitlines()
    head = lines[0].split(",")
    return head, [dict(zip(head, map(float, l.split(",")))) for l in lines[1:] if l.strip()]


def uplink_kinds(run, flags):
    """{(leaf index, spine index): "short" or "long"} from a run's topology.txt: leaves are the switches with a server's cable, spines the
    other switches, each numbered in the order of their node ids (as the probe numbers them); a cable is long when its one-way delay is
    above --longCableUs (as the program's CableKind)."""
    long_ns = 1000 * next((float(a.split("=", 1)[1]) for a in flags if a.startswith("--longCableUs=")), 100.0)
    lines = [l.split() for l in (run / "topology.txt").read_text().splitlines() if l.strip() and not l.startswith("#")]
    switches = set(map(int, lines[1]))
    links = [(int(a), int(b), float(d)) for a, b, _, d, *_ in lines[2:]]
    leaves = sorted({b if a not in switches else a for a, b, _ in links if (a in switches) != (b in switches)})
    spines = sorted(switches - set(leaves))
    out = {}
    for a, b, d in links:
        if a in leaves and b in spines or b in leaves and a in spines:
            leaf, spine = (a, b) if a in leaves else (b, a)
            out[(leaves.index(leaf), spines.index(spine))] = "long" if d > long_ns else "short"
    return out


def main(out, binary, check_only=False):
    out = Path(out)
    lib = str(Path(binary).resolve().parents[2] / "lib")
    procs, t0 = {}, time.time()
    for name, (flags, _, _) in ({} if check_only else CONFIGS).items():
        for tag, extra in (("plain", []), ("probe", [f"--probe={STEP}"])):
            d = out / name / tag
            d.mkdir(parents=True, exist_ok=True)
            cmd = [binary] + flags + [f"--name={name}", f"--out={d}"] + extra
            (d / "cmd.txt").write_text(" ".join(cmd) + "\n")
            procs[(name, tag)] = subprocess.Popen(cmd, cwd=d, env={"LD_LIBRARY_PATH": lib}, stdout=subprocess.DEVNULL, stderr=open(d / "stderr.txt", "w"))
    for k, p in procs.items():
        p.wait()
        if p.returncode:
            print(f"{k[0]} {k[1]}: exit {p.returncode}: {(out / k[0] / k[1] / 'stderr.txt').read_text()[-300:]}")
    if not check_only:
        print(f"all runs done in {time.time() - t0:.0f} s")
    fails = 0
    def say(ok, text):
        nonlocal fails
        fails += not ok
        print(("PASS " if ok else "FAIL ") + text)
    for name, (flags, earlier, marks) in CONFIGS.items():
        plain, probe = out / name / "plain", out / name / "probe"
        wall = lambda d: json.loads((d / "summary.json").read_text()).get("wall_seconds") if (d / "summary.json").is_file() else None
        say(not differ(plain, probe), f"{name}: with and without the probe the same files {differ(plain, probe) or ''} (wall {wall(plain)} s, with the probe {wall(probe)} s)")
        if earlier:
            older = True   # every earlier run was made by an older program: what both hold is compared (the reproduction ran before
            # --ownNotice and --lossThresholdEcmpMs of 2026-12-03 evening, which summary.json's settings list since; s074 before the fixes)
            say(not differ(plain, earlier, older), f"{name}: the same as the earlier run {earlier}{' (what both hold)' if older else ''} {differ(plain, earlier, older) or ''}")
        if not (probe / "probe.csv").is_file():
            say(False, f"{name}: no probe.csv")
            continue
        head, data = rows(probe / "probe.csv")
        pj = json.loads((probe / "probe.json").read_text())
        m = json.loads((probe / "metrics.json").read_text())
        info = dict(l.split(" ", 1) for l in (probe / "run_info.txt").read_text().splitlines() if " " in l)
        cc = next((a.split("=")[1] for a in flags if a.startswith("--ccMode=")), "?")
        if not marks:
            hot = [c for c in head if (c.endswith("_marked") or c.endswith("_notices")) and any(r[c] for r in data)]
            say(not hot, f"{name}: nothing marked, no notices (ccMode {cc}, ECN {info.get('ecn')}) {hot or ''}")
        if "--pfc=off" in flags:
            hot = [c for c in head if c.endswith("_paused") and any(r[c] for r in data)]
            say(not hot, f"{name}: nothing paused with pause frames off {hot or ''}")
        kinds_of = uplink_kinds(probe, flags)
        want = [f"leaf{j}_up_spine{k}_gbps" for j, k in sorted(kinds_of)]
        cols = [c for c in head if "_up_spine" in c]
        worst = worst_pj = 0.0
        for j in sorted({j for j, _ in kinds_of}):
            for kd in ("short", "long"):
                ks = [k for (jj, k), v in kinds_of.items() if jj == j and v == kd]
                for r in data:
                    ref = r[f"leaf{j}_up_{kd}_gbps"]
                    worst = max(worst, abs(sum(r[f"leaf{j}_up_spine{k}_gbps"] for k in ks) - ref) / max(1.0, ref))
                lj = pj["leaves"][f"leaf{j}"]
                ref = lj[f"up_{kd}_gbps"] or 0
                worst_pj = max(worst_pj, abs(sum(lj[f"up_spine{k}_gbps"] or 0 for k in ks) - ref) / max(1.0, ref))
        say(sorted(cols) == sorted(want) and worst < 1e-5 and worst_pj < 1e-6,
            f"{name}: one column for each of the {len(want)} uplinks ({cols[:2]}...), and those of one kind add up to the leaf's sum of that kind "
            f"at each of the {len(data)} rows (largest difference {worst:.1e}) and over the measured part ({worst_pj:.1e})")
        if name.startswith("plan_b"):
            shares = {l: v["up_short_share"] for l, v in pj["leaves"].items()}
            say(all(v is not None and 0.45 <= v <= 0.55 for v in shares.values()), f"{name}: each leaf's share of data routed onto its short uplinks near 0.5: {shares}")
        up = sum((v["up_short_gbps"] or 0) + (v["up_long_gbps"] or 0) for v in pj["leaves"].values())
        down = sum((v["in_short_gbps"] or 0) + (v["in_long_gbps"] or 0) for v in pj["leaves"].values())
        say(down > 0 and abs(up / down - 1) < 0.01, f"{name}: data up {up:.2f} Gb/s, down to the servers {down:.2f} Gb/s")
        if "--avoidSameLeaf=true" in flags:
            ports = sum(v["in_gbps"] or 0 for v in pj["servers"].values())
            srv = [c for c in head if c.endswith("_in_gbps") and c.startswith("server")]
            lv = [c for c in head if c.startswith("leaf") and (c.endswith("_in_short_gbps") or c.endswith("_in_long_gbps"))]
            off = max(abs(sum(r[c] for c in srv) - sum(r[c] for c in lv)) - 1e-5 * max(1.0, sum(r[c] for c in lv)) for r in data)
            say(abs(ports - down) <= 1e-6 * max(1.0, down) and off <= 0, f"{name}: arrivals at the ports to the servers {ports:.2f} Gb/s = at the leaves for their servers {down:.2f} Gb/s, and at each of the {len(data)} rows (largest difference beyond rounding {max(off, 0):.2g} Gb/s)")
        if name.startswith("all_short"):
            wire = float(info["data_packet_wire_bytes"]) / float(next(a.split("=")[1] for a in flags if a.startswith("--mtu=")))
            say(m["resent_frac"] == 0 and abs(down / (m["goodput_gbps"] * wire) - 1) < 0.01,
                f"{name}: down to the servers {down:.2f} Gb/s = goodput {m['goodput_gbps']:.2f} Gb/s x {wire:.3f} (headers), nothing resent")
        _, ser = rows(probe / "series.csv")
        at = {round(r["t"], 9): r for r in data}
        kinds = [c for c in head if c.endswith("_qmax_kb")]
        short = [(r["t"], r["max_queue_kb"], max(at[round(r["t"], 9)][c] for c in kinds)) for r in ser if round(r["t"], 9) in at
                 and max(at[round(r["t"], 9)][c] for c in kinds) + 1e-6 < r["max_queue_kb"]]
        say(not short and len(at) >= len(data), f"{name}: the probe's largest queue at least series.csv's at each of its {len(ser)} rows {short[:3] or ''}")
        if marks:
            ports = sum(v["marked_pkts"] for v in pj["ports"].values())
            got = sum(v["marked"] for v in pj["servers"].values())
            told = sum(v["notices"] for v in pj["servers"].values())
            print(f"     {name}: over the measured part, packets marked in the switches {ports:,}; marked packets that reached a receiver {got:,}; "
                  f"notices that reached a sender {told:,} ({told / got:.3f} of the marked packets)" if got else f"     {name}: no marked packet reached a receiver")
    print(f"{fails} failed")
    return fails


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1], sys.argv[2], "--check-only" in sys.argv[3:]) else 0)
