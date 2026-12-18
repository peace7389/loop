"""The "same" tolerance: seed runs (plans/2026-12-18-rounds-plan.md §8; the rule was fixed and committed on 12-19, ba1bcb99, before the runs).

48 runs outside any session: 6 configurations, each a stored run's settings with only seed and trafficSeed changed, together
(seed = trafficSeed = 1 ... 8); at the lowest priority (nice 19), at most 16 at once. The run folders go outside the repo (RAW below).
    python3 -I seed_runs.py check     # the copied runs and the commands, nothing run
    python3 -I seed_runs.py run       # runs what is missing, then the summary
    python3 -I seed_runs.py summary   # the summary only, from the run folders
The summary writes seed_runs.json (each run's settings and outputs, and the numbers) and seed_summary.md beside this file. Reads the copied
runs' params.json and metrics.json and, for the counts, stored runs' params.json and metrics.json; nothing else of a session."""
import json, math, os, statistics, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import rdma  # noqa: E402  (stdlib only)

SESS = ROOT / "sessions"
RAW = Path(os.environ.get("SEED_RUNS_RAW") or (Path.home() / "research/tools/rounds_plan/seed_runs"))
OUT = Path(os.environ.get("SEED_RUNS_OUT") or HERE)   # where seed_runs.json and seed_summary.md go (a dry test sets both)
SEEDS = list(range(1, 9))
AT_ONCE = 16
TIMEOUT_S = 1800
MEASURES = ("goodput_frac", "local_frac", "cross_site_frac", "slowest_flow_frac")
WAS = 0.01      # the tolerance the measured ones replace
STEP = 0.005    # rounded up to a multiple of this, and at least this
CONFIGS = [     # key, brief, configuration, routing, copied from (session, run), the one setting it differs from its brief's default in
    ("main_default_1000", "main", "default at 1,000 km", "adaptive", ("s116", "r001"), None),
    ("main_default_1", "main", "default at 1 km", "adaptive", ("s116", "r002"), "crossSiteKm"),
    ("main_ecmp_1000", "main", "ECMP at 1,000 km", "ecmp", ("s116", "r003"), "routing"),
    ("hold_default_1000", "hold-out", "default at 1,000 km", "adaptive", ("s118", "r001"), None),
    ("hold_default_1", "hold-out", "default at 1 km", "adaptive", ("s118", "r002"), "crossSiteKm"),
    ("hold_adaptive_short_1000", "hold-out", "adaptive_short at 1,000 km", "adaptive_short", ("s118", "r007"), "routing"),
]
BRIEF_ROUTINGS = {"main": ("adaptive", "ecmp"), "hold-out": ("adaptive", "adaptive_short")}
PAIRS = [  # (brief, label, minuend, subtrahend)
    ("main", "1,000 km minus 1 km (default)", "main_default_1000", "main_default_1"),
    ("main", "ECMP minus the default, at 1,000 km", "main_ecmp_1000", "main_default_1000"),
    ("hold-out", "1,000 km minus 1 km (default)", "hold_default_1000", "hold_default_1"),
    ("hold-out", "adaptive_short minus the default, at 1,000 km", "hold_adaptive_short_1000", "hold_default_1000"),
]
BASE18 = "s088 s092 s093 s095 s096 s098 s099 s101 s102 s104 s105 s107 s108 s110 s111 s113 s114 s116".split()
STORED_228 = BASE18 + ["s117"]   # the 12 chosen runs of each, against its r001
D1_EXAMPLE = ("s116", "r006", "r001")
SEED_CHECKS = [("s110", "r013", "r001", "main"), ("s106", "r011", "r001", "hold-out")]


def stored(sid, run):
    d = SESS / sid / "runs" / run
    return json.loads((d / "params.json").read_text()), json.loads((d / "metrics.json").read_text())


def params_for(cfg, seed):
    p, _ = stored(*cfg[4])
    return {**p, "seed": seed, "trafficSeed": seed}


def check():
    """Each copied run differs from its brief's default (the session's r001) only in the setting named; seed and trafficSeed are 1."""
    out = []
    for key, brief, label, routing, (sid, run), differs in CONFIGS:
        p, _ = stored(sid, run)
        d0, _ = stored(sid, "r001")
        diff = sorted(k for k in set(p) | set(d0) if p.get(k) != d0.get(k))
        assert diff == ([differs] if differs else []), (key, diff)
        assert p.get("seed") == 1 and p.get("trafficSeed") == 1 and p.get("routing") == routing, (key, p.get("seed"), p.get("trafficSeed"), p.get("routing"))
        out.append(f"{key}: {sid} {run}, differs from the default in {differs or 'nothing'}; routing {routing}")
    return out


def folder(key, seed):
    return RAW / key / f"seed{seed}"


def run_all():
    RAW.mkdir(parents=True, exist_ok=True)
    todo = []
    for cfg in CONFIGS:
        for s in SEEDS:
            f = folder(cfg[0], s)
            if (f / "metrics.json").is_file():
                continue
            if f.exists():
                for x in f.iterdir():
                    x.unlink()
            f.mkdir(parents=True, exist_ok=True)
            todo.append((cfg, s, f))
    print(f"{time.strftime('%H:%M:%S')} {len(todo)} runs to do, at most {AT_ONCE} at once, nice 19", flush=True)
    env = {"LD_LIBRARY_PATH": str(rdma.LIB)}
    running = {}
    while todo or running:
        while todo and len(running) < AT_ONCE:
            cfg, s, f = todo.pop(0)
            cmd = rdma.command(params_for(cfg, s), f)   # writes f/params.json
            p = subprocess.Popen(cmd, cwd=f, env=env, stdout=open(f / "stdout.txt", "w"), stderr=subprocess.STDOUT,
                                 preexec_fn=lambda: os.nice(19))
            running[p.pid] = (p, cfg, s, f, time.time())
        time.sleep(2)
        for pid, (p, cfg, s, f, t0) in list(running.items()):
            rc = p.poll()
            if rc is None and time.time() - t0 > TIMEOUT_S:
                p.kill()
                rc = p.wait()
                (f / "timeout.txt").write_text(f"killed after {TIMEOUT_S} s\n")
            if rc is not None:
                del running[pid]
                (f / "wall_s.txt").write_text(f"{time.time() - t0:.1f}\n")
                ok = (f / "metrics.json").is_file()
                print(f"{time.strftime('%H:%M:%S')} {cfg[0]} seed {s}: exit {rc}, {'metrics' if ok else 'NO METRICS'}, {time.time() - t0:.0f} s", flush=True)


def tol_of(sd):
    """Twice the spread, rounded up to a multiple of STEP, at least STEP (None when there is no spread to use)."""
    if sd is None:
        return None
    k = math.ceil(round(2 * sd / STEP, 9))
    return max(STEP, k * STEP)


def num(x, fmt):
    return "n/a" if x is None else format(x, fmt)


def reads(d, tol):
    return "up" if d > tol + 1e-12 else "down" if d < -tol - 1e-12 else "same"


def f3(x):
    return f"{x:.3f}"


def f4(x):
    return f"{x:+.4f}"


def summary():
    runs, results = [], {}
    for key, brief, label, routing, (sid, run), differs in CONFIGS:
        _, m_copied = stored(sid, run)
        for s in SEEDS:
            f = folder(key, s)
            m = json.loads((f / "metrics.json").read_text()) if (f / "metrics.json").is_file() else None
            p = json.loads((f / "params.json").read_text()) if (f / "params.json").is_file() else None
            if p is not None:
                p0 = params_for(next(c for c in CONFIGS if c[0] == key), s)
                assert p == p0, (key, s, "the settings run are not the planned ones")
            w = (f / "wall_s.txt").read_text().strip() if (f / "wall_s.txt").is_file() else None
            runs.append({"config": key, "brief": brief, "configuration": label, "routing": routing, "copied_from": f"{sid} {run}", "seed": s,
                         "trafficSeed": s, "settings": p, "outputs": m, "wall_s": float(w) if w else None})
            results[(key, s)] = m
    # seed 1 reproduces the copied run
    repro = {}
    for key, brief, label, routing, (sid, run), differs in CONFIGS:
        _, m_copied = stored(sid, run)
        m1 = results.get((key, 1))
        repro[key] = m1 is not None and all(m1.get(k) == v for k, v in m_copied.items())
    complete = {c[0]: all(results.get((c[0], s)) is not None for s in SEEDS) for c in CONFIGS}
    # spreads
    spread = {}
    for c in CONFIGS:
        vals = {m: [results[(c[0], s)][m] for s in SEEDS if results.get((c[0], s))] for m in MEASURES}
        spread[c[0]] = {m: {"values": v, "mean": statistics.mean(v) if v else None, "sd": statistics.stdev(v) if len(v) > 1 else None,
                            "min": min(v) if v else None, "max": max(v) if v else None, "n": len(v)} for m, v in vals.items()}
    # tolerances: per brief, per measure, per routing; a routing not measured takes the brief's largest
    tol = {}
    for brief, routings in BRIEF_ROUTINGS.items():
        tol[brief] = {}
        for r in routings:
            cs = [c[0] for c in CONFIGS if c[1] == brief and c[3] == r]
            if not cs:
                continue
            tol[brief][r] = {m: tol_of(max((spread[k][m]["sd"] for k in cs if spread[k][m]["sd"] is not None), default=None)) for m in MEASURES}
        tol[brief]["(not measured)"] = {m: max((tol[brief][r][m] for r in tol[brief] if tol[brief][r][m] is not None), default=None) for m in MEASURES}
    def tol_for(brief, r1, r2, m):
        t = tol[brief]
        v = [x for x in (t.get(r1, t["(not measured)"])[m], t.get(r2, t["(not measured)"])[m]) if x is not None]
        return max(v) if v else WAS
    # paired differences per seed
    pairs = []
    for brief, label, a, b in PAIRS:
        rows = {m: [results[(a, s)][m] - results[(b, s)][m] for s in SEEDS if results.get((a, s)) and results.get((b, s))] for m in MEASURES}
        pairs.append({"brief": brief, "pair": label, "per_seed": rows,
                      "mean": {m: statistics.mean(v) for m, v in rows.items() if v}, "sd": {m: statistics.stdev(v) for m, v in rows.items() if len(v) > 1}})
    # the 228 stored main-brief runs against their session's default
    count = {m: {"within_new": 0, "within_0.01": 0} for m in MEASURES}
    n = 0
    within_list = {m: [] for m in MEASURES}
    for sid in STORED_228:
        p0, m0 = stored(sid, "r001")
        for d in sorted((SESS / sid / "runs").glob("r*")):
            if d.name == "r001" or not (d / "metrics.json").is_file():
                continue
            p, mm = stored(sid, d.name)
            n += 1
            for m in MEASURES:
                dd = abs(mm[m] - m0[m])
                if dd <= tol_for("main", p.get("routing"), p0.get("routing"), m) + 1e-12:
                    count[m]["within_new"] += 1
                    within_list[m].append(f"{sid} {d.name}")
                if dd <= WAS + 1e-12:
                    count[m]["within_0.01"] += 1
    # D1's example and the two stored runs with another seed
    def compare(sid, run, base, brief):
        p, mm = stored(sid, run)
        p0, m0 = stored(sid, base)
        out = []
        for m in MEASURES:
            d = mm[m] - m0[m]
            t = tol_for(brief, p.get("routing"), p0.get("routing"), m)
            out.append({"measure": m, "base": m0[m], "run": mm[m], "change": d, "tolerance": t, "reads": reads(d, t), "reads_at_0.01": reads(d, WAS)})
        return out
    d1 = compare(D1_EXAMPLE[0], D1_EXAMPLE[1], D1_EXAMPLE[2], "main")
    seed_checks = [{"run": f"{sid} {run}", "rows": compare(sid, run, base, brief)} for sid, run, base, brief in SEED_CHECKS]
    numbers = {"seed1_reproduces": repro, "complete": complete, "spread": spread, "tolerance": tol, "pairs": pairs,
               "stored_runs": {"sessions": STORED_228, "runs": n, "within": count, "within_new_list": within_list},
               "d1_example": d1, "seed_checks": seed_checks}
    (OUT / "seed_runs.json").write_text(json.dumps({"rule": "plans/2026-12-18-rounds-plan.md §8", "raw": str(RAW), "runs": runs, "numbers": numbers}, indent=1) + "\n")
    # the summary as text
    L = ["# Seed runs for the \"same\" tolerance (rounds plan §8)", "",
         f"Written {time.strftime('%Y-%m-%d %H:%M')} by checks/rounds_plan/seed_runs.py from {sum(1 for r in runs if r['outputs'])} of {len(runs)} runs "
         f"(run folders: {RAW}). The rule (fixed before the runs): spread = the standard deviation over the 8 seeds; tolerance per brief, "
         "measure and routing = twice the larger spread among that routing's configurations, rounded up to a multiple of 0.005, at least "
         "0.005; a routing not measured takes the brief's largest; a comparison uses the larger of its two runs' tolerances.", "",
         "## Checks", ""]
    for c in CONFIGS:
        L.append(f"- {c[1]}, {c[2]} (copied from {c[4][0]} {c[4][1]}): seed 1 reproduces the stored outputs: "
                 f"{'yes' if repro[c[0]] else 'NO'}; all 8 seeds ran: {'yes' if complete[c[0]] else 'NO'}")
    ok_all = all(repro.values()) and all(complete.values())
    if not ok_all:
        L += ["", "**A check failed: the numbers below are reported, but no tolerance is proposed from them (the rule, §8).**"]
    L += ["", "## Spread of each share over the 8 seeds", "", "standard deviation (mean; lowest to highest)", "",
          "| brief | configuration | " + " | ".join(MEASURES) + " |", "|---|---|" + "---|" * len(MEASURES)]
    for c in CONFIGS:
        sp = spread[c[0]]
        L.append(f"| {c[1]} | {c[2]} | " + " | ".join(f"{num(sp[m]['sd'], '.4f')} ({num(sp[m]['mean'], '.3f')}; {num(sp[m]['min'], '.3f')}-{num(sp[m]['max'], '.3f')})" for m in MEASURES) + " |")
    L += ["", "## The tolerances, beside the 0.01 they replace", "", "| brief | routing | " + " | ".join(MEASURES) + " |", "|---|---|" + "---|" * len(MEASURES)]
    for brief in tol:
        for r, tm in tol[brief].items():
            L.append(f"| {brief} | {r} | " + " | ".join(f"{num(tm[m], '.3f')} (was {WAS})" for m in MEASURES) + " |")
    L += ["", "## Paired differences, seed by seed", ""]
    for pr in pairs:
        L += [f"**{pr['brief']}: {pr['pair']}**", "", "| seed | " + " | ".join(MEASURES) + " |", "|---|" + "---|" * len(MEASURES)]
        for i, s in enumerate(SEEDS):
            if all(len(pr["per_seed"][m]) > i for m in MEASURES):
                L.append(f"| {s} | " + " | ".join(f4(pr["per_seed"][m][i]) for m in MEASURES) + " |")
        L.append("| mean | " + " | ".join(num(pr["mean"].get(m), "+.4f") for m in MEASURES) + " |")
        L.append("| spread | " + " | ".join(num(pr["sd"].get(m), ".4f") for m in MEASURES) + " |")
        L.append("")
    L += ["## The 228 stored main-brief runs against their session's default", "",
          f"The 12 chosen runs of the 18 baseline sessions and s117 ({n} runs), each against its session's r001.", "",
          "| measure | within the new tolerance | within 0.01 |", "|---|---|---|"]
    for m in MEASURES:
        L.append(f"| {m} | {count[m]['within_new']} | {count[m]['within_0.01']} |")
    L += ["", f"## D1's example: {D1_EXAMPLE[0]} {D1_EXAMPLE[1]} (dctcp) against {D1_EXAMPLE[2]}", "",
          "| measure | r001 | r006 | change | tolerance | reads | at 0.01 it read |", "|---|---|---|---|---|---|---|"]
    for x in d1:
        L.append(f"| {x['measure']} | {f3(x['base'])} | {f3(x['run'])} | {f4(x['change'])} | {x['tolerance']:.3f} | {x['reads']} | {x['reads_at_0.01']} |")
    L += ["", "## The two stored long-cable runs with another seed (checks: each is its default with only seed changed)", ""]
    for sc in seed_checks:
        L += [f"**{sc['run']}**", "", "| measure | default | this run | change | tolerance | reads |", "|---|---|---|---|---|---|"]
        for x in sc["rows"]:
            L.append(f"| {x['measure']} | {f3(x['base'])} | {f3(x['run'])} | {f4(x['change'])} | {x['tolerance']:.3f} | {x['reads']} |")
        L.append("")
    (OUT / "seed_summary.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "check"
    if what == "check":
        print("\n".join(check()))
        print(f"{len(CONFIGS) * len(SEEDS)} runs planned into {RAW}; binary {rdma.BIN} (exists: {Path(rdma.BIN).is_file()})")
    elif what == "run":
        print("\n".join(check()), flush=True)
        run_all()
        summary()
    elif what == "summary":
        summary()
    else:
        sys.exit(__doc__)
