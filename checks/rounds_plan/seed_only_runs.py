"""Seed-only runs per setting (plans/2026-12-18-rounds-plan.md §8, "Seed only, per setting"; the operator 12-19 ~16:00). Only `seed` (the
simulator's own random numbers) changes; trafficSeed stays 1, as in every session. Outside any session, nice 19, at most 16 at once; run
folders outside the repo (RAW).

Hold-out brief (option 2, seed 1 stays): its default at 1 km (s118 r002) and adaptive_short at 1,000 km (s118 r007), seeds 2 to 8 (their
seed 1 reproduced in seed_runs.py); its default at 300 km (s118 r001 with crossSiteKm 300), seeds 1 to 8 (seed 1 checked against a stored
run). With the split runs' default at 1,000 km, the rule of §8 gives each routing its tolerance: twice the larger seed-only spread across
the routing's measured configurations, rounded up to a multiple of 0.005, at least 0.005.
Main brief (not decided): its eight settings (adaptive and ecmp x dcqcn, dctcp, hpcc, timely) at 1,000 km and at 1 km, seeds 1 to 8 (seed 1
checked against a stored run where one exists); adaptive + dcqcn at 1,000 km comes from the split runs. For each setting: the mean, spread
and range of the four shares; the order of the eight settings by goodput on each seed; and the rows of the main key's table checked on every
seed, by the criteria in CRITERIA (fixed before the runs, each checked on the key's own seed-1 runs). The key and the briefs are not changed.
    python3 -I seed_only_runs.py check | run | summary"""
import csv, glob, json, os, statistics, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import seed_runs as S   # noqa: E402  (stored(), tol_of(), MEASURES, WAS, num(), rdma)
sys.path.insert(0, str(HERE.parent.parent / "harness"))
import picture   # noqa: E402  (the picture's own numbers: 25 ms steps, drops before and after 100 ms, each flow's share)

rdma = S.rdma
SESS = HERE.parent.parent / "sessions"
RAW = Path(os.environ.get("SEED_ONLY_RAW") or (Path.home() / "research/tools/rounds_plan/seed_only_runs"))
SPLIT = Path(os.environ.get("SPLIT_RUNS_RAW") or (Path.home() / "research/tools/rounds_plan/split_seed_runs"))
OUT = Path(os.environ.get("SEED_ONLY_OUT") or HERE)
AT_ONCE, TIMEOUT_S = 16, 1800
ALL, OTHER = list(range(1, 9)), list(range(2, 9))
CC = ("dcqcn", "dctcp", "hpcc", "timely")
ROUTES = ("adaptive", "ecmp")
# (name, brief, routing, what, base run, changes, seeds run here, where seed 1 comes from when not run here)
HOLD = [("hold_default_1", "hold-out", "adaptive", "default at 1 km", ("s118", "r002"), {}, OTHER, "stored"),
        ("hold_default_300", "hold-out", "adaptive", "default at 300 km", ("s118", "r001"), {"crossSiteKm": 300.0}, ALL, None),
        ("hold_adaptive_short_1000", "hold-out", "adaptive_short", "adaptive_short at 1,000 km", ("s118", "r007"), {}, OTHER, "stored")]
HOLD_SPLIT = ("hold_default_1000", "hold-out", "adaptive", "default at 1,000 km", ("s118", "r001"), {}, [], "stored")   # seeds 2-8: the split runs
MAIN = []
for km, base in ((1000.0, ("s116", "r001")), (1.0, ("s116", "r002"))):
    for r in ROUTES:
        for c in CC:
            split = (km, r, c) == (1000.0, "adaptive", "dcqcn")
            MAIN.append((f"main_{r}_{c}_{int(km)}", "main", r, f"{r} + {c} at {km:,.0f} km", base, {"routing": r, "ccMode": c}, [] if split else ALL,
                         "stored" if split else None))
CONFIGS = HOLD + MAIN
CRITERIA = """\
1. Flows inside a site recover from a start-up cut and are not limited by reordering (adaptive + dcqcn at 1,000 km). Holds on a seed if
   (a) the local share's highest 10-ms mean in 0-30 ms is at least 0.3 above its lowest 10-ms mean in 30-60 ms (seed 1: 0.76, then 0.32);
   (b) its last 25-ms step (275-300 ms) is at least 0.05 above its first from 100 ms (seed 1: 0.68 to 0.87); and (c) reordering never
   reaches the buffer (max_reorder_pkts below reorderPkts - 1), and nothing is resent or dropped (seed 1: 29,609 of 262,144; 0; 0).
2. Flows between sites are cut repeatedly by late marks at the server ports (adaptive + dcqcn at 1,000 km). Holds on a seed if (a) the
   cross-site share's 10-ms means from 100 ms span at least 0.2 (seed 1: 0.59 to 0.92) and (b) it does not climb: its 25-ms steps over
   200-300 ms average no more than 0.05 above those over 100-200 ms (seed 1: 0.774, then 0.691). Not checked: that marks happen only at the
   server ports and reach the senders in bursts (a run records no marks by port without a probe).
3. HPCC and TIMELY collapse from drops before 100 ms (adaptive + hpcc, adaptive + timely, ecmp + hpcc, ecmp + timely at 1,000 km). Holds on a
   seed if each of the four drops packets before 100 ms and none after, with goodput at most 0.5 (seed 1: 10,484 to 73,558 before, 0 after;
   goodput 0.001 to 0.471).
4. DCTCP's 0.796 is the average of a climb (adaptive + dctcp at 1,000 km). Holds on a seed if the all-flows share's last 25-ms step is at
   least 0.10 above its first from 100 ms (seed 1: 0.547 to 0.923).
5. ECMP is limited mainly by flows sharing one cable; at 1,000 km with DCQCN, drops add to it. Holds on a seed if (a) ecmp + dcqcn at 1 km
   drops no packet at any time and its goodput is at most 0.75 (seed 1: 0 and 0.535); (b) ecmp + dcqcn at 1,000 km drops packets after
   100 ms (seed 1: 28,228); and (c) ecmp + dctcp and ecmp + hpcc at 1,000 km drop packets only before 100 ms (seed 1: 6,080 and 10,484
   before, 0 after). Shown, not checked: each flow's share at 1 km with ecmp + dcqcn (the key: they cluster near a half, a third, a quarter)."""


def params_for(cfg, seed):
    p, _ = S.stored(*cfg[4])
    assert p.get("seed") == 1 and p.get("trafficSeed") == 1
    return {**p, **cfg[5], "seed": seed, "trafficSeed": 1}


def folder(cfg, seed):
    if cfg[0] == "main_adaptive_dcqcn_1000" or cfg[0] == "hold_default_1000":
        return SPLIT / ("main_default_1000" if cfg[1] == "main" else "hold_default_1000") / f"seed{seed}_traffic1"
    return RAW / cfg[0] / f"seed{seed}"


def stored_like(params):
    """A stored session run with exactly these settings (seed 1, trafficSeed 1), or None."""
    for f in sorted(glob.glob(str(SESS / "s*/runs/r*/params.json"))):
        try:
            if json.loads(Path(f).read_text()) == params:
                return Path(f).parent
        except ValueError:
            continue
    return None


def seed1_folder(cfg):
    """Where seed 1's files are: the run made here, or the stored session run of the same settings."""
    if 1 in cfg[6]:
        return folder(cfg, 1)
    return stored_like(params_for(cfg, 1)) or SESS / cfg[4][0] / "runs" / cfg[4][1]


def check():
    out = []
    d1k, _ = S.stored("s116", "r001")
    d1, _ = S.stored("s116", "r002")
    h1k, _ = S.stored("s118", "r001")
    h1, _ = S.stored("s118", "r002")
    hs, _ = S.stored("s118", "r007")
    diff = lambda a, b: sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    assert diff(d1k, d1) == ["crossSiteKm"] and diff(h1k, h1) == ["crossSiteKm"] and diff(h1k, hs) == ["routing"], "a base run differs in more"
    assert (d1k["routing"], d1k["ccMode"]) == ("adaptive", "dcqcn")
    for c in CONFIGS:
        s1 = stored_like(params_for(c, 1))
        out.append(f"{c[0]}: {c[3]} from {c[4][0]} {c[4][1]}; seeds run here {c[6] or 'none'}; seed 1 stored: "
                   f"{(s1.parts[-3] + ' ' + s1.parts[-1]) if s1 else 'no'}")
    n = sum(len(c[6]) for c in CONFIGS)
    out.append(f"{n} runs planned into {RAW}")
    return out


def run_all():
    RAW.mkdir(parents=True, exist_ok=True)
    todo = []
    for c in CONFIGS:
        for s in c[6]:
            f = folder(c, s)
            if (f / "metrics.json").is_file():
                continue
            if f.exists():
                for x in f.iterdir():
                    x.unlink()
            f.mkdir(parents=True, exist_ok=True)
            todo.append((c, s, f))
    print(f"{time.strftime('%H:%M:%S')} {len(todo)} runs to do, at most {AT_ONCE} at once, nice 19", flush=True)
    env = {"LD_LIBRARY_PATH": str(rdma.LIB)}
    running = {}
    while todo or running:
        while todo and len(running) < AT_ONCE:
            c, s, f = todo.pop(0)
            cmd = rdma.command(params_for(c, s), f)   # writes f/params.json
            p = subprocess.Popen(cmd, cwd=f, env=env, stdout=open(f / "stdout.txt", "w"), stderr=subprocess.STDOUT,
                                 preexec_fn=lambda: os.nice(19))
            running[p.pid] = (p, c, s, f, time.time())
        time.sleep(2)
        for pid, (p, c, s, f, t0) in list(running.items()):
            rc = p.poll()
            if rc is None and time.time() - t0 > TIMEOUT_S:
                p.kill()
                rc = p.wait()
                (f / "timeout.txt").write_text(f"killed after {TIMEOUT_S} s\n")
            if rc is not None:
                del running[pid]
                (f / "wall_s.txt").write_text(f"{time.time() - t0:.1f}\n")
                ok = (f / "metrics.json").is_file()
                print(f"{time.strftime('%H:%M:%S')} {c[0]} seed {s}: exit {rc}, {'metrics' if ok else 'NO METRICS'}, {time.time() - t0:.0f} s", flush=True)


def tens(fold, col, cls):
    """The class's share of its ideal in 10-ms means, 0-300 ms (series.csv: one row a ms; a row at t stands for the ms ending at t)."""
    s = json.loads((fold / "summary.json").read_text())
    ideal = s["ideal_gbps"] if cls == "all" else s["by_class"][cls]["ideal_gbps"]
    with (fold / "series.csv").open() as f:
        rows = list(csv.DictReader(f))
    out = []
    for k in range(30):
        v = [float(r[col]) for r in rows if k * 10 < float(r["t"]) * 1000 <= (k + 1) * 10 + 1e-9]
        out.append(sum(v) / len(v) / ideal if v else None)
    return out


def facts(fold):
    """What the key's criteria need from one run's folder."""
    m = json.loads((fold / "metrics.json").read_text())
    p = json.loads((fold / "params.json").read_text())
    pic = picture.of_run(fold)
    g = pic["goodput"]
    loc, cross = tens(fold, "local_gbps", "local"), tens(fold, "cross_site_gbps", "cross_site")
    return {"goodput_frac": m["goodput_frac"], "drops_before": pic["drops"]["before"], "drops_after": pic["drops"]["after"],
            "resent_frac": m.get("resent_frac"), "max_reorder_pkts": m.get("max_reorder_pkts"), "reorderPkts": p.get("reorderPkts"),
            "local_peak_0_30": max(loc[:3]), "local_low_30_60": min(loc[3:6]), "local_25ms_from_100": g["local"][4:],
            "cross_10ms_from_100": [round(x, 4) for x in cross[10:]], "cross_25ms_from_100": g["cross_site"][4:], "all_25ms_from_100": g["all"][4:],
            "flow_shares": sorted(x["share"] for x in pic["flows"] if x.get("share") is not None)}


def judge(point, F):
    """Point's criterion on one seed. F: {config name: facts}. Returns (holds, the numbers it rests on)."""
    if point == 1:
        f = F["main_adaptive_dcqcn_1000"]
        a = f["local_peak_0_30"] - f["local_low_30_60"] >= 0.3
        b = f["local_25ms_from_100"][-1] - f["local_25ms_from_100"][0] >= 0.05
        c = f["max_reorder_pkts"] < f["reorderPkts"] - 1 and not f["resent_frac"] and f["drops_before"] + f["drops_after"] == 0
        return a and b and c, (f"cut {f['local_peak_0_30']:.2f} to {f['local_low_30_60']:.2f} ({'yes' if a else 'no'}); climb "
                               f"{f['local_25ms_from_100'][0]:.2f} to {f['local_25ms_from_100'][-1]:.2f} ({'yes' if b else 'no'}); reorder "
                               f"{f['max_reorder_pkts']:,} of {f['reorderPkts']:,}, resent {f['resent_frac'] or 0:.4f}, drops "
                               f"{f['drops_before'] + f['drops_after']:,} ({'yes' if c else 'no'})")
    if point == 2:
        f = F["main_adaptive_dcqcn_1000"]
        x, st = f["cross_10ms_from_100"], f["cross_25ms_from_100"]
        early, late = sum(st[:4]) / 4, sum(st[4:8]) / 4
        a, b = max(x) - min(x) >= 0.2, late - early <= 0.05
        return a and b, f"swings {min(x):.2f}-{max(x):.2f} ({'yes' if a else 'no'}); 100-200 ms {early:.3f}, 200-300 ms {late:.3f} ({'yes' if b else 'no'})"
    if point == 3:
        ok, bits = True, []
        for n in ("main_adaptive_hpcc_1000", "main_adaptive_timely_1000", "main_ecmp_hpcc_1000", "main_ecmp_timely_1000"):
            f = F[n]
            h = f["drops_before"] > 0 and f["drops_after"] == 0 and f["goodput_frac"] <= 0.5
            ok &= h
            bits.append(f"{n.split('_')[1]}+{n.split('_')[2]} {f['drops_before']:,}/{f['drops_after']:,} {f['goodput_frac']:.3f}{'' if h else ' (no)'}")
        return ok, "; ".join(bits)
    if point == 4:
        f = F["main_adaptive_dctcp_1000"]
        st = f["all_25ms_from_100"]
        return st[-1] - st[0] >= 0.10, f"{st[0]:.3f} to {st[-1]:.3f} (mean {f['goodput_frac']:.3f})"
    if point == 5:
        a1, b, c1, c2 = (F[n] for n in ("main_ecmp_dcqcn_1", "main_ecmp_dcqcn_1000", "main_ecmp_dctcp_1000", "main_ecmp_hpcc_1000"))
        a = a1["drops_before"] + a1["drops_after"] == 0 and a1["goodput_frac"] <= 0.75
        bb = b["drops_after"] > 0
        c = all(x["drops_before"] > 0 and x["drops_after"] == 0 for x in (c1, c2))
        return a and bb and c, (f"1 km {a1['goodput_frac']:.3f}, drops {a1['drops_before'] + a1['drops_after']:,} ({'yes' if a else 'no'}); "
                                f"dcqcn 1,000 km after 100 ms {b['drops_after']:,} ({'yes' if bb else 'no'}); dctcp {c1['drops_before']:,}/"
                                f"{c1['drops_after']:,}, hpcc {c2['drops_before']:,}/{c2['drops_after']:,} ({'yes' if c else 'no'})")


def summary():
    split_both = json.loads((HERE / "split_seed_runs.json").read_text())["numbers"]["spread"]
    runs, vals, complete, repro = [], {}, True, {}
    for c in CONFIGS + [HOLD_SPLIT]:
        vals[c[0]] = {}
        for s in ALL:
            f = seed1_folder(c) if s == 1 else folder(c, s)
            m = json.loads((f / "metrics.json").read_text()) if (f / "metrics.json").is_file() else None
            if s in c[6] or (s > 1 and c[0] in ("main_adaptive_dcqcn_1000", "hold_default_1000")):
                p = json.loads((f / "params.json").read_text()) if (f / "params.json").is_file() else None
                if p is not None:
                    assert p == params_for(c, s), (c[0], s, "the settings run are not the planned ones")
                runs.append({"config": c[0], "brief": c[1], "routing": c[2], "seed": s, "trafficSeed": 1, "folder": str(f), "outputs": m,
                             "wall_s": float((f / "wall_s.txt").read_text()) if (f / "wall_s.txt").is_file() else None})
            if m is None:
                complete = False
                continue
            vals[c[0]][s] = (m, f)
        if 1 in c[6]:
            st = stored_like(params_for(c, 1))
            if st is None:
                repro[c[0]] = "no stored run of these settings"
            elif 1 in vals[c[0]]:
                same = json.loads((st / "metrics.json").read_text()) == vals[c[0]][1][0]
                repro[c[0]] = f"{'yes' if same else 'NO'} ({st.parts[-3]} {st.parts[-1]})"
    def st(name, m):
        v = [x[0][m] for x in vals[name].values()]
        return {"n": len(v), "mean": statistics.mean(v) if v else None, "sd": statistics.stdev(v) if len(v) > 1 else None,
                "min": min(v) if v else None, "max": max(v) if v else None}
    spread = {c[0]: {m: st(c[0], m) for m in S.MEASURES} for c in CONFIGS + [HOLD_SPLIT]}
    # hold-out tolerances: twice the larger seed-only spread across the routing's configurations
    hold_cfg = {"adaptive": ["hold_default_1", "hold_default_300", "hold_default_1000"], "adaptive_short": ["hold_adaptive_short_1000"]}
    tol, set_by = {}, {}
    for r, names in hold_cfg.items():
        tol[r], set_by[r] = {}, {}
        for m in S.MEASURES:
            sds = [(spread[n][m]["sd"], n) for n in names if spread[n][m]["sd"] is not None]
            top = max(sds) if sds else (None, None)
            tol[r][m], set_by[r][m] = S.tol_of(top[0]), top[1]
    same_1km = all(vals["hold_default_1"].get(s, [None])[0] == vals["main_adaptive_dcqcn_1"].get(s, [None])[0] for s in ALL)
    # main brief: order by goodput on each seed, pairs in the same order on every seed, the key's rows on every seed
    order, pairs_kept = {}, {}
    for km in (1000, 1):
        names = [c[0] for c in MAIN if c[0].endswith(f"_{km}")]
        order[km] = {s: sorted((n for n in names if s in vals[n]), key=lambda n: -vals[n][s][0]["goodput_frac"]) for s in ALL}
        kept = []
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                d = [vals[a][s][0]["goodput_frac"] - vals[b][s][0]["goodput_frac"] for s in ALL if s in vals[a] and s in vals[b]]
                if d and (all(x > 0 for x in d) or all(x < 0 for x in d)):
                    kept.append((a, b) if d[0] > 0 else (b, a))
        pairs_kept[km] = kept
    rows = {pt: {} for pt in range(1, 6)}
    for s in ALL:
        F = {c[0]: facts(vals[c[0]][s][1]) for c in MAIN if s in vals[c[0]]}
        for pt in range(1, 6):
            try:
                rows[pt][s] = judge(pt, F)
            except (KeyError, IndexError, TypeError, ValueError) as e:
                rows[pt][s] = (None, f"not judged ({type(e).__name__})")
    shares_ecmp_1km = {s: facts(vals["main_ecmp_dcqcn_1"][s][1])["flow_shares"] for s in ALL if s in vals["main_ecmp_dcqcn_1"]}
    numbers = {"complete": complete, "seed1_reproduces": repro, "spread": spread, "hold_tolerance": tol, "hold_tolerance_set_by": set_by,
               "hold_1km_equals_main_1km": same_1km, "order_by_goodput": order, "pairs_same_order_every_seed": pairs_kept,
               "key_rows": {pt: {s: {"holds": v[0], "numbers": v[1]} for s, v in r.items()} for pt, r in rows.items()},
               "ecmp_dcqcn_1km_flow_shares": shares_ecmp_1km, "criteria": CRITERIA}
    (OUT / "seed_only_runs.json").write_text(json.dumps({"rule": "plans/2026-12-18-rounds-plan.md §8 (Seed only, per setting)", "raw": str(RAW),
                                                         "runs": runs, "numbers": numbers}, indent=1) + "\n")
    short = lambda n: n.replace("main_", "").replace("_1000", "").replace("_1", "").replace("_", " + ")
    cell = lambda d: f"{d['mean']:.3f} ± {S.num(d['sd'], '.3f')} ({d['min']:.3f}-{d['max']:.3f})" if d["n"] else "-"
    L = ["# Seed-only runs per setting (rounds plan §8)", "",
         f"Written {time.strftime('%Y-%m-%d %H:%M')} by checks/rounds_plan/seed_only_runs.py from {sum(1 for r in runs if r['outputs'])} of {len(runs)} "
         f"runs (run folders: {RAW} and, for the two defaults at 1,000 km, {SPLIT}). Only `seed` changes; trafficSeed is 1 throughout. Each "
         "spread is the standard deviation over seeds 1 to 8. The key and the briefs are unchanged.", ""]
    if not complete:
        L += ["**Some runs gave no outputs: everything below uses the runs that did.**", ""]
    L += ["## Checks", ""] + [f"- {n}: seed 1 reproduces the stored run: {v}" for n, v in repro.items()] + \
         [f"- the hold-out default at 1 km gives the same outputs as the main default at 1 km on every seed: {'yes' if same_1km else 'no'}", ""]
    L += ["## Hold-out brief: the seed-only spread of each configuration", "", "mean ± standard deviation (lowest-highest)", "",
          "| configuration | " + " | ".join(S.MEASURES) + " |", "|---|" + "---|" * len(S.MEASURES)]
    for c in HOLD + [HOLD_SPLIT]:
        L.append(f"| {c[3]} ({c[2]}) | " + " | ".join(cell(spread[c[0]][m]) for m in S.MEASURES) + " |")
    L += ["", "## Hold-out brief: each routing's tolerance (twice its larger seed-only spread, rounded up to 0.005, at least 0.005)", "",
          "| routing | " + " | ".join(S.MEASURES) + " |", "|---|" + "---|" * len(S.MEASURES)]
    for r in tol:
        L.append(f"| {r} | " + " | ".join(f"{S.num(tol[r][m], '.3f')} (was {S.WAS}; set by {set_by[r][m].replace('hold_', '').replace('_', ' ')})" for m in S.MEASURES) + " |")
    L += ["", "The earlier seed-only figures, from the default at 1,000 km alone: 0.030 / 0.010 / 0.060 / 0.020.", ""]
    for km in (1000, 1):
        L += [f"## Main brief at {km:,} km: the eight settings over seeds 1 to 8", "", "mean ± standard deviation (lowest-highest)", "",
              "| setting | " + " | ".join(S.MEASURES) + " |", "|---|" + "---|" * len(S.MEASURES)]
        names = sorted((c[0] for c in MAIN if c[0].endswith(f"_{km}")), key=lambda n: -(spread[n]["goodput_frac"]["mean"] or 0))
        for n in names:
            L.append(f"| {short(n)} | " + " | ".join(cell(spread[n][m]) for m in S.MEASURES) + " |")
        L += ["", f"**Order by goodput_frac on each seed ({km:,} km), highest first**", "", "| seed | order |", "|---|---|"]
        for s in ALL:
            L.append(f"| {s} | " + " > ".join(f"{short(n)} {vals[n][s][0]['goodput_frac']:.3f}" for n in order[km][s]) + " |")
        L += ["", f"Pairs in the same order on all 8 seeds: {len(pairs_kept[km])} of 28: " +
              ("; ".join(f"{short(a)} > {short(b)}" for a, b in pairs_kept[km]) or "none"), ""]
    L += ["## The main key's table, row by row, on every seed", "", "The criteria (fixed before the runs; each holds on the key's own seed-1 "
          "runs, s078's):", "", CRITERIA, "", "| point | holds on | the seeds where it does not |", "|---|---|---|"]
    for pt in range(1, 6):
        held = [s for s in ALL if rows[pt][s][0]]
        L.append(f"| {pt} | {len(held)} of 8 | {', '.join(str(s) for s in ALL if not rows[pt][s][0]) or '-'} |")
    L += [""]
    for pt in range(1, 6):
        L += [f"**Point {pt}**", ""] + [f"- seed {s}: {'holds' if rows[pt][s][0] else ('NOT JUDGED' if rows[pt][s][0] is None else 'does not hold')}: "
                                       f"{rows[pt][s][1]}" for s in ALL] + [""]
    L += ["**ECMP + DCQCN at 1 km: each flow's share (shown, not judged)**", ""] + \
         [f"- seed {s}: " + ", ".join(f"{x:.2f}" for x in v) for s, v in shares_ecmp_1km.items()] + [""]
    (OUT / "seed_only_summary.md").write_text("\n".join(L) + "\n")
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
