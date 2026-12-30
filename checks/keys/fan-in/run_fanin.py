"""Fan-in reference runs (the operator, 2026-12-30 ~20:10, part B: "FAN-IN REFERENCE RUNS: GO, start now beside the test (no GPU)"; the
professor's direction 1). The frozen simulator (harness/rdma.py's BIN, Jakob's ns-3 with our changes) is run directly with the harness's own
command (rdma.command: every setting as the harness passes it) and the program's existing flags only: --flows for a hand-written flow list,
--traffic=all_to_all for P1, and the probe as the harness's listening run makes it (--probe=0.001 --probePorts=1: the program's own record,
which only listens). No instrumentation is added, the simulator and the harness are not changed, and everything is under checks/keys/, which
no session's tools reach.
The base settings are those of compare-3's reference run as the current simulator made it: sessions/s212/runs/r001 (1,000 km; r002 is the
same at 1 km). The 16 ordinary flows are the lines of sessions/s078/runs/r001/flows.txt, unchanged.
    python3 -I run_fanin.py plan                 the runs, one line each (nothing is run)
    python3 -I run_fanin.py check                the reference run's own 16 flows through --flows (300 ms, 1,000 km), compared with
                                                 sessions/s212/runs/r001 file by file (tools._comparable, the harness's own rule)
    python3 -I run_fanin.py run GROUP|NAME,...   runs at once at nice 19, each into runs/NAME/ (GROUP: core, headroom, ecmp)
    python3 -I run_fanin.py lists                P2-P5 from P1's flows.txt (start values) and the ordinary flows, and the pair check
A run's wall time and largest memory (the process's own rusage) go to meta/NAME.json, its terminal output to logs/NAME.log."""
import json, os, shutil, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = HERE.parent.parent.parent
sys.path.insert(0, str(P / "harness"))
import rdma  # noqa: E402

REF = P / "sessions/s212/runs"
ORDINARY = P / "sessions/s078/runs/r001/flows.txt"
RUNS, LISTS, META, LOGS = HERE / "runs", HERE / "flows", HERE / "meta", HERE / "logs"
PROBE = ["--probe=0.001", "--probePorts=1"]
SIM_MS = 600
SIZE = 2000000000
FANIN = {"P2": [(5, 0), (8, 0), (12, 0), (4, 1), (9, 1), (15, 1), (7, 2), (10, 2), (14, 2), (6, 3), (11, 3), (13, 3)],
         "P3": [(5, 0), (8, 0), (12, 0)]}
LOG = HERE / "run_fanin.log"


def say(text):
    line = f"{time.strftime('%H:%M:%S')} {text}"
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def base():
    """compare-3's reference settings (s212 r001), and a check that r002 differs from it only in crossSiteKm"""
    a = json.loads((REF / "r001/params.json").read_text())
    b = json.loads((REF / "r002/params.json").read_text())
    diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    if diff != ["crossSiteKm"]:
        sys.exit(f"s212 r001 and r002 differ in more than crossSiteKm: {diff}")
    return a


def headroom_bytes(v):
    """the program's rule (longcable.cc 2458-2541, mirrored in rdma.headroom_problems): per switch, its ports' headroom + 4 KB a port + 1 MB to
    share; returns {switch: bytes it needs in its buffer} for headroom per_cable"""
    L, S, H, per_km, wire = v["leaves"], v["spines"], v["hostsPerLeaf"], v["fiberUsPerKm"], v["mtu"] + 80
    host, fab = rdma._llround(v["hostGbps"] * 1e9), rdma._llround(v["fabricGbps"] * 1e9)
    km = [[v["sameSiteKm"] if v["leafSites"][l] == v["spineSites"][s] else v["crossSiteKm"] for s in range(S)] for l in range(L)]
    need = lambda rate, ns: rate * ns * 3 // (8 * 10 ** 9) + 4 * wire
    ns = lambda k: rdma._llround(k * per_km * 1000)
    sw = {f"L{l}": [need(host, rdma._llround(v["hostCableM"] / 1000 * per_km * 1000))] * H + [need(fab, ns(km[l][s])) for s in range(S)] for l in range(L)}
    sw.update({f"S{s}": [need(fab, ns(km[l][s])) for l in range(L)] for s in range(S)})
    return {k: sum(p) + 4096 * len(p) + 1048576 for k, p in sw.items()}


def smallest_buffer(v):
    """the smallest bufferMb at which every port gets its full need (headroom per_cable): the largest switch's need, in MB of 1,048,576 bytes,
    exactly (a double holds it exactly: the program's llround(bufferMb x 1048576) gives the bytes back); checked with the harness's own mirror"""
    v = {**v, "headroom": "per_cable"}
    need = max(headroom_bytes(v).values())
    mb = need / 1048576
    if rdma.headroom_problems({**v, "bufferMb": mb}) or not rdma.headroom_problems({**v, "bufferMb": (need - 1) / 1048576}):
        sys.exit("the smallest buffer does not agree with rdma.headroom_problems")
    return mb, need


def shared_ref_buffer(b, km=1000):
    """the bufferMb (MB of 1,048,576 bytes) at which, with headroom per_cable at km (the cable between the sites), every leaf keeps the shared
    part it has in the reference run (1,000 km, headroom per_cable_capped, bufferMb 6): the program's split (run_info.txt: buffer = headroom +
    reserve + shared)"""
    v = {**b, "crossSiteKm": 1000}                                           # the reference run: its shared part
    full = headroom_bytes({**b, "crossSiteKm": km, "headroom": "per_cable"})["L0"]   # the leaf's headroom at km + reserve + 1 MB
    L, S, H = v["leaves"], v["spines"], v["hostsPerLeaf"]
    host, fab, wire = rdma._llround(v["hostGbps"] * 1e9), rdma._llround(v["fabricGbps"] * 1e9), v["mtu"] + 80
    cap = int(v["headroomCapKb"] * 1024)
    ns = lambda k: rdma._llround(k * v["fiberUsPerKm"] * 1000)
    km = [v["sameSiteKm"] if v["leafSites"][0] == v["spineSites"][s] else v["crossSiteKm"] for s in range(S)]
    need = lambda rate, d: rate * d * 3 // (8 * 10 ** 9) + 4 * wire
    ref_ports = [min(need(host, rdma._llround(v["hostCableM"] / 1000 * v["fiberUsPerKm"] * 1000)), cap)] * H + [min(need(fab, ns(k)), cap) for k in km]
    shared_ref = rdma._llround(v["bufferMb"] * 1048576) - sum(ref_ports) - 4096 * len(ref_ports)
    return (full - 1048576 + shared_ref) / 1048576


def plan():
    b = base()
    hr_mb, _ = smallest_buffer({**b, "crossSiteKm": 1000})
    runs = {}
    for p in ("P1", "P2", "P3", "P4", "P5"):
        for km in (1, 100, 1000):
            runs[f"{p}_{km}km"] = {"group": "core", "pattern": p, "km": km, "change": {}}
    for p in ("P2", "P3", "P4", "P5"):
        runs[f"{p}_1000km_headroom"] = {"group": "headroom", "pattern": p, "km": 1000, "change": {"headroom": "per_cable", "bufferMb": hr_mb}}
    for p in ("P2", "P4"):
        for km in (1, 1000):
            runs[f"{p}_{km}km_ecmp"] = {"group": "ecmp", "pattern": p, "km": km, "change": {"routing": "ecmp"}}
    shared_mb = shared_ref_buffer(b)   # contrast 2 as corrected (the operator, 12-30 ~20:45): full headroom, the leaves share what they share in the reference
    for p in ("P2", "P3", "P4", "P5"):
        runs[f"{p}_1000km_headroom_shared385"] = {"group": "headroom_ok", "pattern": p, "km": 1000, "change": {"headroom": "per_cable", "bufferMb": shared_mb}}
    # why P2's senders inside the site starve (the operator, 12-30 ~20:58, item 3): the corrected base, each run changing one thing
    for name, extra, lst in (("P2_1000km_shared385_inside", {}, "P2_inside"), ("P2_1000km_shared385_other", {}, "P2_other"),
                             ("P2_1000km_shared385_dctcp", {"ccMode": "dctcp"}, None), ("P2_1000km_shared385_ecmp", {"routing": "ecmp"}, None)):
        runs[name] = {"group": "why_p2", "pattern": "P2", "km": 1000, "change": {"headroom": "per_cable", "bufferMb": shared_mb, **extra}, **({"list": lst} if lst else {})}
    runs["P2_100km_shared385"] = {"group": "why_p2", "pattern": "P2", "km": 100, "change": {"headroom": "per_cable", "bufferMb": shared_ref_buffer(b, 100)}}
    # the key's lengths (the operator, 12-30 22:20, NOW 1): P2 with today's capped headroom, everything else as the core runs, at more lengths
    for km in (5, 10, 20, 30, 50, 200, 300, 500):
        runs[f"P2_{km}km"] = {"group": "lengths", "pattern": "P2", "km": km, "change": {}}
    # NOW 2: P2 at 1,000 km with the corrected headroom (the leaves share 3.85 MB), one change each
    for name, extra in (("P2_1000km_shared385_hpcc", {"ccMode": "hpcc"}), ("P2_1000km_shared385_timely", {"ccMode": "timely"}),
                        ("P2_1000km_shared385_dctcp_ecmp", {"ccMode": "dctcp", "routing": "ecmp"})):
        runs[name] = {"group": "cc_1000", "pattern": "P2", "km": 1000, "change": {"headroom": "per_cable", "bufferMb": shared_mb, **extra}}
    for p in ("P2", "P3"):   # contrast 1: two more draws of the fan-in flows' start times (trafficSeed 2 and 3 of the program's own generator)
        for seed in DRAWS:
            runs[f"{p}_1000km_draw{seed}"] = {"group": "draws", "pattern": p, "km": 1000, "change": {}, "list": f"{p}_draw{seed}"}
    return b, runs


DRAWS = (2, 3)


SUBSETS = {"P2_inside": ("the 4 senders inside leaf 0's site (servers 4-7, leaf 1)", range(4, 8)),
           "P2_other": ("the 8 senders from the other site (servers 8-15, leaves 2 and 3)", range(8, 16))}


def subset_lists():
    """Item 3 a and b: P2's own lines (flows/P2.txt, start times unchanged) of one sender group only"""
    lines = flow_lines(LISTS / "P2.txt")
    for name, (what, senders) in SUBSETS.items():
        ls = [l for l in lines if int(l.split()[0]) in senders]
        (LISTS / f"{name}.txt").write_text(f"# P2 with only {what}: its lines of flows/P2.txt, unchanged\n{len(ls)}\n# src dst size_bytes start_us\n" + "\n".join(ls) + "\n")
    say("subset lists written: " + ", ".join(f"{n} ({len([l for l in lines if int(l.split()[0]) in s])} flows)" for n, (_, s) in SUBSETS.items()))


def draw_lists():
    """Contrast 1's flow lists: P2 and P3 with the fan-in flows' starts drawn as the generator draws them for trafficSeed 2 and 3. The program's
    own generator writes them: it is started with all_to_all and that seed (everything else as the reference run) into draws/seed<N>/, and stopped
    as soon as its flows.txt holds all its lines (the list is written before the simulation starts); the first 12 starts go to P2, the first 3 to P3,
    as for seed 1."""
    b = base()
    for seed in DRAWS:
        out = HERE / "draws" / f"seed{seed}"
        if not (out / "flows.txt").is_file():
            out.mkdir(parents=True, exist_ok=True)
            cmd = rdma.command({**b, "traffic": "all_to_all", "trafficSeed": seed}, out)
            proc = subprocess.Popen(["nice", "-n", "19"] + cmd, cwd=out, env={"LD_LIBRARY_PATH": str(rdma.LIB)}, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
            for _ in range(600):
                if (out / "flows.txt").is_file() and len(flow_lines(out / "flows.txt")) == 192:
                    break
                time.sleep(0.5)
            proc.terminate()
            proc.wait()
            for f in out.iterdir():   # only the list and the settings are kept
                if f.name not in ("flows.txt", "params.json"):
                    f.unlink() if f.is_file() else shutil.rmtree(f)
        starts = [l.split()[3] for l in flow_lines(out / "flows.txt")]
        if len(starts) != 192:
            sys.exit(f"draws/seed{seed}/flows.txt holds {len(starts)} flows, not 192")
        for p, pairs in FANIN.items():
            ls = [f"{s} {d} {SIZE} {starts[i]}" for i, (s, d) in enumerate(pairs)]
            (LISTS / f"{p}_draw{seed}.txt").write_text(f"# {p} with the fan-in starts of trafficSeed {seed}: the first values of the program's own all_to_all list for that seed "
                                                       f"(draws/seed{seed}/flows.txt)\n{len(ls)}\n# src dst size_bytes start_us\n" + "\n".join(ls) + "\n")
    say("draw lists written: " + ", ".join(f"{p}_draw{s}" for p in FANIN for s in DRAWS))


def opts_of(b, r):
    o = {**b, "crossSiteKm": 1.0 if r["km"] == 1 else r["km"], "simTimeMs": SIM_MS, **r["change"]}
    if r["pattern"] == "P1":
        o["traffic"] = "all_to_all"
    return o


def start(name, opts, flows=None, run_name=None):
    out = RUNS / name
    if out.exists():
        sys.exit(f"{out} exists already: nothing is run over a stored run")
    out.mkdir(parents=True)
    if flows:
        shutil.copyfile(flows, out / "flows.txt")
    cmd = rdma.command(opts, out)
    if run_name:
        cmd = [f"--name={run_name}" if c.startswith("--name=") else c for c in cmd]
    cmd += ([f"--flows={out}/flows.txt"] if flows else []) + PROBE
    LOGS.mkdir(exist_ok=True)
    META.mkdir(exist_ok=True)
    log = open(LOGS / f"{name}.log", "w")
    proc = subprocess.Popen(["nice", "-n", "19"] + cmd, cwd=out, env={"LD_LIBRARY_PATH": str(rdma.LIB)}, stdout=log, stderr=subprocess.STDOUT)
    (META / f"{name}.json").write_text(json.dumps({"name": name, "command": cmd, "flows": str(flows) if flows else None, "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                                   "pid": proc.pid}, indent=1) + "\n")
    say(f"started {name} (pid {proc.pid})")
    return proc, time.time(), log


def wait_all(jobs):
    """jobs: {pid: (name, t0, log)}; waits for every one with the process's own rusage: wall time, largest memory, exit"""
    while jobs:
        pid, status, ru = os.wait4(-1, 0)
        if pid not in jobs:
            continue
        name, t0, log = jobs.pop(pid)
        log.close()
        m = json.loads((META / f"{name}.json").read_text())
        m.update(ended=time.strftime("%Y-%m-%dT%H:%M:%S"), wall_seconds=round(time.time() - t0, 1), max_rss_mb=round(ru.ru_maxrss / 1024, 1),
                 cpu_seconds=round(ru.ru_utime + ru.ru_stime, 1), exit=os.waitstatus_to_exitcode(status))
        (META / f"{name}.json").write_text(json.dumps(m, indent=1) + "\n")
        say(f"ended {name}: exit {m['exit']}, {m['wall_seconds']} s, largest memory {m['max_rss_mb']} MB; {len(jobs)} still running")


def check():
    """the reference run's own 16 flows through --flows: every file the stored run has must come out the same (tools._comparable: summary.json
    and run_info.txt without folder paths, the run's name and wall_seconds; every other file byte for byte)"""
    import tools
    b = json.loads((REF / "r001/params.json").read_text())
    proc, t0, log = start("check_ref_1000km_300ms", b, flows=ORDINARY, run_name="r001")
    wait_all({proc.pid: ("check_ref_1000km_300ms", t0, log)})
    mine, ref = RUNS / "check_ref_1000km_300ms", REF / "r001"
    names = sorted(p.name for p in ref.iterdir() if p.is_file())
    have = sorted(p.name for p in mine.iterdir() if p.is_file())
    rows, ok = [], names == have
    if not ok:
        rows.append(f"the files differ: stored {names}, this run {have}")
    for n in names:
        if (mine / n).is_file():
            same = tools._comparable(ref / n, ref) == tools._comparable(mine / n, mine)
            ok = ok and same
            rows.append(f"{n}: {'the same' if same else 'DIFFERENT'}")
    text = "\n".join([f"--flows check {time.strftime('%Y-%m-%d %H:%M')}: the reference run's own 16 flows (sessions/s078/runs/r001/flows.txt) "
                      f"through --flows, against sessions/s212/runs/r001 (the same settings, its probe from the harness's listening run): "
                      f"{'IDENTICAL' if ok else 'NOT IDENTICAL'}", *rows])
    (HERE / "check_flows.txt").write_text(text + "\n")
    say(text.replace("\n", "; "))
    return ok


def flow_lines(path):
    lines = [l for l in Path(path).read_text().splitlines() if l.strip() and not l.lstrip().startswith("#")]
    n = int(lines[0].split()[0])
    return lines[1:1 + n]


def lists():
    """P2-P5 (P1 is the program's own all_to_all). Start times: the generator's way, a fresh stream of trafficSeed 1 drawn once per flow in list
    order (uniform over 0 to startSpreadUs), printed as the program prints them; taken from P1's own flows.txt (all_to_all draws the start of each
    flow in order from a fresh stream: no shuffle comes first), its first 12 values for P2 and its first 3 for P3. P4 and P5: the 16 ordinary
    lines unchanged, then the fan-in lines with the starts they have in P2 and P3 (the operator's (a))."""
    p1 = [RUNS / f"P1_{k}km/flows.txt" for k in (1, 100, 1000)]
    texts = {p.read_text() for p in p1 if p.is_file()}
    if len(texts) != 1:
        sys.exit(f"P1's flows.txt: {len(texts)} different texts among {[str(p) for p in p1 if p.is_file()]}")
    starts = [l.split()[3] for l in flow_lines(p1[0])]
    ordinary = flow_lines(ORDINARY)
    LISTS.mkdir(exist_ok=True)
    out = {}
    for p, pairs in FANIN.items():
        out[p] = [f"{s} {d} {SIZE} {starts[i]}" for i, (s, d) in enumerate(pairs)]
    body = {"P2": out["P2"], "P3": out["P3"], "P4": ordinary + out["P2"], "P5": ordinary + out["P3"]}
    head = {"P2": "P2: servers 4-15 into the four servers of leaf 0 (0 from 5, 8, 12; 1 from 4, 9, 15; 2 from 7, 10, 14; 3 from 6, 11, 13)",
            "P3": "P3: servers 5, 8 and 12 into server 0",
            "P4": "P4: the 16 ordinary flows of seed 1 (lines unchanged from sessions/s078/runs/r001/flows.txt), then P2's 12 fan-in flows",
            "P5": "P5: the 16 ordinary flows of seed 1 (lines unchanged from sessions/s078/runs/r001/flows.txt), then P3's 3 fan-in flows"}
    for p, ls in body.items():
        (LISTS / f"{p}.txt").write_text(f"# {head[p]}; fan-in starts: the first values of a fresh trafficSeed-1 stream (P1's flows.txt)\n"
                                        f"{len(ls)}\n# src dst size_bytes start_us\n" + "\n".join(ls) + "\n")
    report = []
    for p, path in [("P1", p1[0])] + [(p, LISTS / f"{p}.txt") for p in body]:
        pairs = [tuple(l.split()[:2]) for l in flow_lines(path)]
        dup = sorted({x for x in pairs if pairs.count(x) > 1})
        report.append(f"{p}: {len(pairs)} flows, {len(set(pairs))} different sender-receiver pairs, " + ("no pair twice" if not dup else f"TWICE: {dup}"))
    (LISTS / "pair_check.txt").write_text("\n".join(report) + "\n")
    say("lists written; " + "; ".join(report))
    return all("no pair twice" in r for r in report)


def run(sel):
    b, runs = plan()
    names = [n for n in runs if runs[n]["group"] in sel.split(",")] or [n for n in sel.split(",") if n in runs]
    if not names:
        sys.exit(f"no run named {sel}")
    jobs = {}
    later = []
    for n in names:
        r = runs[n]
        if r["pattern"] == "P1":
            proc, t0, log = start(n, opts_of(b, r))
            jobs[proc.pid] = (n, t0, log)
        else:
            later.append(n)
    if later:
        if not all((LISTS / f"{p}.txt").is_file() for p in ("P2", "P3", "P4", "P5")):
            for _ in range(120):   # P1's flows.txt comes first in its run (written before the simulation starts)
                if all((RUNS / f"P1_{k}km/flows.txt").is_file() for k in (1, 100, 1000)):
                    break
                time.sleep(1)
            time.sleep(2)
            if not lists():
                say("a pair appears twice: the runs that use a hand-written list are not started")
                later = []
        if any(str(runs[n].get("list")).startswith(("P2_draw", "P3_draw")) for n in later):
            draw_lists()
        if any(runs[n].get("list") in SUBSETS for n in later):
            subset_lists()
        for n in later:
            r = runs[n]
            proc, t0, log = start(n, opts_of(b, r), flows=LISTS / f"{r.get('list') or r['pattern']}.txt")
            jobs[proc.pid] = (n, t0, log)
    wait_all(jobs)
    say(f"all {len(names)} runs of {sel} ended")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["plan"]:
        b, runs = plan()
        mb, need = smallest_buffer({**b, "crossSiteKm": 1000})
        print(f"smallest bufferMb with headroom per_cable at 1,000 km: {mb!r} ({need} bytes, the program's own rounding up: {(need + 1048575) // 1048576})")
        for k, v in headroom_bytes({**b, "headroom": "per_cable", "crossSiteKm": 1000}).items():
            print(f"  {k}: needs {v} bytes ({v / 1048576:.4f} MB); shared at that buffer {(need - v) / 1048576 + 1:.4f} MB")
        print("check_ref_1000km_300ms  the reference run (300 ms, 1,000 km) with its own 16 flows through --flows")
        for n, r in runs.items():
            print(f"{n:24} {r['group']:8} {r['pattern']} {r['km']:>5} km, {SIM_MS} ms {r['change'] or ''}")
    elif a == ["check"]:
        sys.exit(0 if check() else 1)
    elif a == ["lists"]:
        sys.exit(0 if lists() else 1)
    elif len(a) == 2 and a[0] == "run":
        run(a[1])
    else:
        sys.exit(__doc__)
