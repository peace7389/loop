"""The split seed runs (plans/2026-12-18-rounds-plan.md §8, "Split"; the operator 12-19): which of the two seeds moves the outcome at 1,000 km.

For the main default at 1,000 km (s116 r001's settings) and the hold-out default at 1,000 km (s118 r001's): seeds 2 to 8 with trafficSeed 1
(only seed changed), and trafficSeed 2 to 8 with seed 1 (only trafficSeed changed): 28 runs outside any session, nice 19, at most 16 at
once; run folders outside the repo (RAW). Seed 1 with trafficSeed 1 is the copied run itself (seed_runs.py showed it repeats exactly), so
each spread is over 8 runs, as the spread with both changed (seed_runs.json) is.
    python3 -I split_seed_runs.py check | run | summary
The summary writes split_seed_runs.json and split_seed_summary.md beside this file: the spread of each share with only seed changed, with
only trafficSeed changed and with both, and the rule of §8 (twice the spread, rounded up to a multiple of 0.005, at least 0.005) applied to
the seed-only spread, beside 0.01. Nothing is adopted."""
import json, os, statistics, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import seed_runs as S   # noqa: E402  (stored(), tol_of(), MEASURES, WAS, rdma)

rdma = S.rdma
RAW = Path(os.environ.get("SPLIT_RUNS_RAW") or (Path.home() / "research/tools/rounds_plan/split_seed_runs"))
OUT = Path(os.environ.get("SPLIT_RUNS_OUT") or HERE)
AT_ONCE, TIMEOUT_S = 16, 1800
CONFIGS = [("main_default_1000", "main", "default at 1,000 km", ("s116", "r001")),
           ("hold_default_1000", "hold-out", "default at 1,000 km", ("s118", "r001"))]
OTHER = list(range(2, 9))
PLAN = [(c, "seed only", s, 1) for c in CONFIGS for s in OTHER] + [(c, "trafficSeed only", 1, t) for c in CONFIGS for t in OTHER]


def params_for(cfg, seed, traffic):
    p, _ = S.stored(*cfg[3])
    assert p.get("seed") == 1 and p.get("trafficSeed") == 1
    return {**p, "seed": seed, "trafficSeed": traffic}


def folder(cfg, seed, traffic):
    return RAW / cfg[0] / f"seed{seed}_traffic{traffic}"


def check():
    out = []
    for c in CONFIGS:
        p, _ = S.stored(*c[3])
        d0, _ = S.stored(c[3][0], "r001")
        assert p == d0, c[0]
        out.append(f"{c[0]}: copied from {c[3][0]} {c[3][1]} (the brief's default; seed 1, trafficSeed 1)")
    out.append(f"{len(PLAN)} runs planned into {RAW}")
    return out


def run_all():
    RAW.mkdir(parents=True, exist_ok=True)
    todo = []
    for c, kind, s, t in PLAN:
        f = folder(c, s, t)
        if (f / "metrics.json").is_file():
            continue
        if f.exists():
            for x in f.iterdir():
                x.unlink()
        f.mkdir(parents=True, exist_ok=True)
        todo.append((c, s, t, f))
    print(f"{time.strftime('%H:%M:%S')} {len(todo)} runs to do, at most {AT_ONCE} at once, nice 19", flush=True)
    env = {"LD_LIBRARY_PATH": str(rdma.LIB)}
    running = {}
    while todo or running:
        while todo and len(running) < AT_ONCE:
            c, s, t, f = todo.pop(0)
            cmd = rdma.command(params_for(c, s, t), f)   # writes f/params.json
            p = subprocess.Popen(cmd, cwd=f, env=env, stdout=open(f / "stdout.txt", "w"), stderr=subprocess.STDOUT,
                                 preexec_fn=lambda: os.nice(19))
            running[p.pid] = (p, c, s, t, f, time.time())
        time.sleep(2)
        for pid, (p, c, s, t, f, t0) in list(running.items()):
            rc = p.poll()
            if rc is None and time.time() - t0 > TIMEOUT_S:
                p.kill()
                rc = p.wait()
                (f / "timeout.txt").write_text(f"killed after {TIMEOUT_S} s\n")
            if rc is not None:
                del running[pid]
                (f / "wall_s.txt").write_text(f"{time.time() - t0:.1f}\n")
                ok = (f / "metrics.json").is_file()
                print(f"{time.strftime('%H:%M:%S')} {c[0]} seed {s} trafficSeed {t}: exit {rc}, {'metrics' if ok else 'NO METRICS'}, "
                      f"{time.time() - t0:.0f} s", flush=True)


def summary():
    both = json.loads((HERE / "seed_runs.json").read_text())["numbers"]["spread"]
    runs, vals, complete = [], {}, True
    for c in CONFIGS:
        _, m11 = S.stored(*c[3])
        for kind in ("seed only", "trafficSeed only"):
            vals[(c[0], kind)] = [(1, 1, m11)]
        for c2, kind, s, t in PLAN:
            if c2 is not c:
                continue
            f = folder(c, s, t)
            m = json.loads((f / "metrics.json").read_text()) if (f / "metrics.json").is_file() else None
            p = json.loads((f / "params.json").read_text()) if (f / "params.json").is_file() else None
            if p is not None:
                assert p == params_for(c, s, t), (c[0], s, t, "the settings run are not the planned ones")
            w = (f / "wall_s.txt").read_text().strip() if (f / "wall_s.txt").is_file() else None
            runs.append({"config": c[0], "brief": c[1], "kind": kind, "seed": s, "trafficSeed": t, "settings": p, "outputs": m,
                         "wall_s": float(w) if w else None})
            if m is None:
                complete = False
            else:
                vals[(c[0], kind)].append((s, t, m))
    spread = {}
    for c in CONFIGS:
        spread[c[0]] = {}
        for kind in ("seed only", "trafficSeed only"):
            spread[c[0]][kind] = {}
            for m in S.MEASURES:
                v = [x[2][m] for x in vals[(c[0], kind)]]
                spread[c[0]][kind][m] = {"values": v, "n": len(v), "mean": statistics.mean(v), "sd": statistics.stdev(v) if len(v) > 1 else None,
                                         "min": min(v), "max": max(v)}
        spread[c[0]]["both"] = {m: {k: both[c[0]][m][k] for k in ("n", "mean", "sd", "min", "max")} for m in S.MEASURES}
    tol_seed_only = {c[1]: {m: S.tol_of(spread[c[0]]["seed only"][m]["sd"]) for m in S.MEASURES} for c in CONFIGS}
    numbers = {"complete": complete, "spread": spread, "tolerance_from_seed_only": tol_seed_only}
    (OUT / "split_seed_runs.json").write_text(json.dumps({"rule": "plans/2026-12-18-rounds-plan.md §8 (Split)", "raw": str(RAW), "runs": runs,
                                                          "numbers": numbers}, indent=1) + "\n")
    n_ok = sum(1 for r in runs if r["outputs"])
    L = ["# Split seed runs: which seed moves the outcome at 1,000 km (rounds plan §8, Split)", "",
         f"Written {time.strftime('%Y-%m-%d %H:%M')} by checks/rounds_plan/split_seed_runs.py from {n_ok} of {len(runs)} runs (run folders: {RAW}). "
         "Each spread is the standard deviation over 8 runs: seed 1 with trafficSeed 1 (the copied run) and the 7 others. Nothing is adopted.", ""]
    if not complete:
        L += ["**Some runs gave no outputs: the spreads below use the runs that did.**", ""]
    for c in CONFIGS:
        L += [f"## {c[1]}, {c[2]} (copied from {c[3][0]} {c[3][1]})", "",
              "| measure | only seed changed | only trafficSeed changed | both changed |", "|---|---|---|---|"]
        for m in S.MEASURES:
            cell = lambda d: f"{S.num(d['sd'], '.4f')} ({d['min']:.3f}-{d['max']:.3f})"
            L.append(f"| {m} | {cell(spread[c[0]]['seed only'][m])} | {cell(spread[c[0]]['trafficSeed only'][m])} | {cell(spread[c[0]]['both'][m])} |")
        L += ["", "standard deviation (lowest to highest)", ""]
        for kind in ("seed only", "trafficSeed only"):
            L += [f"**{kind}**", "", "| seed | trafficSeed | " + " | ".join(S.MEASURES) + " |", "|---|---|" + "---|" * len(S.MEASURES)]
            for s, t, mm in vals[(c[0], kind)]:
                L.append(f"| {s} | {t} | " + " | ".join(f"{mm[m]:.3f}" for m in S.MEASURES) + " |")
            L.append("")
    L += ["## The rule of §8 applied to the seed-only spread, beside 0.01", "",
          "Twice the spread with only seed changed, rounded up to a multiple of 0.005, at least 0.005 (adaptive routing, the default, at 1,000 km).", "",
          "| brief | " + " | ".join(S.MEASURES) + " |", "|---|" + "---|" * len(S.MEASURES)]
    for brief, tm in tol_seed_only.items():
        L.append(f"| {brief} | " + " | ".join(f"{S.num(tm[m], '.3f')} (was {S.WAS})" for m in S.MEASURES) + " |")
    (OUT / "split_seed_summary.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "check"
    if what == "check":
        print("\n".join(check()))
    elif what == "run":
        print("\n".join(check()), flush=True)
        run_all()
        summary()
    elif what == "summary":
        summary()
    else:
        sys.exit(__doc__)
