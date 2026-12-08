"""Plan C of ~/project plans/2026-12-03-self-incast-plan.md (step 4): runs made by the program, no AI, all with the probe (--probe=1e-05),
at plan B's settings (the brief long-cable-pairs at its defaults: one server a leaf, pairs within a site, reorder buffer 65,536, switch
buffer 6 MB, headroom cap 1,024 KB, pause frames on, go-back-N, plain adaptive routing, DCQCN, the simulator's fixes as the brief writes
them), each row of the plan's table changing what it names, two seeds each as in the reproduction (seed N: trafficSeed N and seed N).

    python3 plan_c.py OUT [row ...]       runs them side by side into OUT/r<row>-seed<s>/ (CPU only; the longest, four servers a leaf, ~4 min)
    python3 plan_c.py --dry OUT           writes nothing but OUT/; prints each run's command and any setting the program would refuse
    python3 plan_c.py --table OUT         the table (markdown) from each run's metrics.json, summary.json, probe.json and probe.csv

PLANC_PROJECT=<folder> takes the harness and the brief from that folder instead of ~/project (to try it before a deploy).
"""
import json, os, subprocess, sys, time
from pathlib import Path

PROJECT = Path(os.environ.get("PLANC_PROJECT") or Path.home() / "project")
sys.path.insert(0, str(PROJECT / "harness"))
import rdma

STEP = "1e-05"
WINDOW_S = 1e-3   # the arrival column: the largest rate over any window of this length
MIXED = {"sameSiteKm": 1, "crossSiteKm": 1000}
SHORT = {"sameSiteKm": 1, "crossSiteKm": 1}
FOUR = {"hostsPerLeaf": 4, "trafficScope": "any"}
# row -> (cables, congestion control, change from plan B, the settings that differ from the brief's defaults)
ROWS = {
    1: ("mixed", "dcqcn", "-", {**MIXED, "ccMode": "dcqcn"}),
    2: ("all short", "dcqcn", "-", {**SHORT, "ccMode": "dcqcn"}),
    3: ("mixed", "none", "-", {**MIXED, "ccMode": "none"}),
    4: ("mixed", "dcqcn", "switch buffer 32 MB", {**MIXED, "ccMode": "dcqcn", "bufferMb": 32}),
    5: ("mixed", "dcqcn", "reorder buffer 8,192", {**MIXED, "ccMode": "dcqcn", "reorderPkts": 8192}),
    6: ("mixed", "dcqcn", "routing ecmp", {**MIXED, "ccMode": "dcqcn", "routing": "ecmp"}),
    7: ("mixed", "dcqcn", "4 servers a leaf, pairs any", {**MIXED, "ccMode": "dcqcn", **FOUR}),
    8: ("all short", "dcqcn", "4 servers a leaf, pairs any", {**SHORT, "ccMode": "dcqcn", **FOUR}),
    9: ("all short", "none", "4 servers a leaf, pairs any", {**SHORT, "ccMode": "none", **FOUR}),
    10: ("all short", "none", "-", {**SHORT, "ccMode": "none"}),
    11: ("mixed", "timely", "-", {**MIXED, "ccMode": "timely"}),
    12: ("all short", "timely", "-", {**SHORT, "ccMode": "timely"}),
    13: ("mixed", "none", "4 servers a leaf, pairs any", {**MIXED, "ccMode": "none", **FOUR}),   # the missing run (2026-12-03, the operator)
}
SEEDS = {1: {"trafficSeed": 1, "seed": 1}, 2: {"trafficSeed": 2, "seed": 2}}
RUNS = {f"r{r:02d}-seed{s}": (r, s) for r in ROWS for s in SEEDS}


def brief():
    return json.loads((PROJECT / "briefs" / "long-cable-pairs.json").read_text())


def opts(name):
    r, s = RUNS[name]
    return {**rdma.values(brief()), **ROWS[r][3], **SEEDS[s]}


def run(out, names, dry=False):
    procs, t0 = {}, time.time()
    for n in names:
        o = opts(n)
        bad = rdma.problems(o)
        d = Path(out) / n
        d.mkdir(parents=True, exist_ok=True)
        cmd = rdma.command(o, d) + [f"--probe={STEP}"]
        if dry or bad:
            print(f"{n}: {'REFUSED: ' + '; '.join(bad) if bad else ' '.join(cmd[1:])}")
            continue
        (d / "cmd.txt").write_text(" ".join(cmd) + "\n")
        procs[n] = subprocess.Popen(cmd, cwd=d, env={"LD_LIBRARY_PATH": str(rdma.LIB)}, stdout=subprocess.DEVNULL, stderr=open(d / "stderr.txt", "w"))
    for n, p in procs.items():
        p.wait()
        print(f"{n}: exit {p.returncode} ({time.time() - t0:.0f} s)", flush=True)


def arrivals(d, from_s, port_gbps):
    """The largest rate at which data arrived at one leaf's port to a server over any WINDOW_S of the measured part, as a share of the
    port's speed, with the server and the time the window ends (from probe.csv's server<i>_in_gbps, one row a step)."""
    lines = (d / "probe.csv").read_text().splitlines()
    head = lines[0].split(",")
    cols = [i for i, c in enumerate(head) if c.startswith("server") and c.endswith("_in_gbps")]
    rows = [list(map(float, l.split(","))) for l in lines[1:] if l.strip()]
    step = float(STEP)
    rows = [r for r in rows if r[0] - step >= from_s - 1e-12]   # the steps that lie in the measured part
    w = int(round(WINDOW_S / step))
    best = (0.0, None, None)
    for i in cols:
        acc = 0.0
        for k, r in enumerate(rows):
            acc += r[i]
            if k >= w:
                acc -= rows[k - w][i]
            if k >= w - 1 and acc / w > best[0]:
                best = (acc / w, head[i][: -len("_in_gbps")], r[0])
    return best[0] / port_gbps, best[1], best[2]


def table(out):
    hd = ["row", "cables, control, change", "seed", "goodput_frac", "within / between sites", "resent_frac", "queue to a server: mean / largest (KB)",
          "largest 1 ms arrival at a port to a server (x its speed)", "marks made", "notices received", "notices / marked packets that arrived",
          "paused: long / short / servers", "drops: measured / whole run", "short share of each leaf's uplink data (min to max)", "flows stopped"]
    rows = ["| " + " | ".join(hd) + " |", "|" + "---|" * len(hd)]
    pc = lambda x: f"{100 * x:.1f} %" if isinstance(x, (int, float)) else "-"
    for n, (r, s) in RUNS.items():
        cab, cc, ch, _ = ROWS[r]
        what = f"{cab}, {cc}" + (f", {ch}" if ch != "-" else "")
        d = Path(out) / n
        if not (d / "metrics.json").exists() or not (d / "probe.json").exists():
            why = (d / "stderr.txt").read_text()[-120:].strip() if (d / "stderr.txt").exists() else "not run"
            rows.append(f"| {r} | {what} | {s} | (no result: {why}) |" + " |" * (len(hd) - 4))
            continue
        m, S, P = (json.loads((d / f).read_text()) for f in ("metrics.json", "summary.json", "probe.json"))
        o = json.loads((d / "params.json").read_text())
        fr = [f["goodput_gbps"] / f["ideal_gbps"] for f in S["per_flow"] if f.get("ideal_gbps")]
        two = o.get("trafficScope") == "any"
        ts = P["ports"]["to_server"]
        share, who, at = arrivals(d, P["from_s"], float(o["hostGbps"]))
        marks = sum(v["marked_pkts"] for v in P["ports"].values())
        got = sum(v["marked"] for v in P["servers"].values())
        told = sum(v["notices"] for v in P["servers"].values())
        sh = [v["up_short_share"] for v in P["leaves"].values() if v["up_short_share"] is not None]
        rows.append(" | ".join([
            f"| {r}", what, str(s), f"**{m['goodput_frac']:.3f}**",
            f"{m.get('local_frac', 0):.3f} / {m.get('cross_site_frac', 0):.3f}" if two else "-",
            f"{m['resent_frac']:.3f}",
            f"{ts['qmean_kb']:,.0f} / {ts['qmax_kb']:,.0f}" if ts["qmean_kb"] is not None else "-",
            f"{share:.2f} ({who}, {at * 1000:.1f} ms)" if who else "-",
            f"{marks:,}", f"{told:,}", f"{told / got:.2f} of {got:,}" if got else "-",
            f"{pc(m.get('paused_long_frac'))} / {pc(m.get('paused_short_frac'))} / {pc(m.get('paused_server_frac'))}",
            f"{m['drops']:,} / {S['drops_pkts']:,}",
            f"{min(sh):.3f} to {max(sh):.3f}" if sh else "-",
            f"{sum(x < 0.01 for x in fr)} of {len(fr)} |"]))
    return "\n".join(rows)


if __name__ == "__main__":
    if sys.argv[1] == "--table":
        print(table(sys.argv[2]))
    elif sys.argv[1] == "--dry":
        run(sys.argv[2], list(RUNS), dry=True)
    else:
        run(sys.argv[1], [n for n in RUNS if not sys.argv[2:] or str(RUNS[n][0]) in sys.argv[2:]])
