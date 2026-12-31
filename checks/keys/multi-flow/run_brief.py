"""Reference runs for long-cable-multi-flow's key with the brief's own defaults (the operator, 2026-12-31 ~09:10, "GO. The buffer stays
closed in long-cable-multi-flow: its brief does not change. Reference runs for its key, no GPU, at the lowest priority (they must not slow
the sessions or the model retest), under checks/keys/multi-flow/, 600 ms, reported as the earlier ones"):
  g1  flows4 at 1,000 km with the brief's defaults, then one change each over the settings a researcher may change in this brief: pfc off;
      pfc off_long; each window choice (bdp, off; auto is the default); startSpreadUs at its highest allowed value (measureFromMs x 1000 =
      100,000); kminKb 5; kmaxKb 400; minRateMbps at its lowest (1); rateOnFirstCnp at its lowest (0.01); each rtxMode choice (go_back_n;
      selective_repeat is the default); each lossRecovery choice (as_received; ours is the default); ecmp with dctcp; ecmp with hpcc
  g2  flows4 with the defaults at 10, 30, 50, 200, 300 and 500 km
  g3  flows4 at 1 km: the defaults (added by me, the reference for the three), ecmp, dctcp, hpcc (my reading of "with ecmp, with dctcp and
      with hpcc": three single changes), and ecmp with dctcp, ecmp with hpcc (the other reading, as g1's pairs)
  g4  the two best single changes of g1 together (named on the command line once g1 has ended)
Settings: briefs/long-cable-multi-flow.json, system + every knob's default (traffic multi_flow: the program draws the 4 flows a server
itself, as in the sessions; its list is flows/flows4.txt), simTimeMs 600, crossSiteKm as the case says, the change; the allowed values are
harness/rdma.py's SAFE (fixed_ok and combo_problems check every run before it starts). The frozen simulator (rdma.BIN) with the harness's
own command (rdma.command) and the listening probe of the earlier runs (--probe=0.001 --probePorts=1). Each run at nice 19 and in the
idle I/O class, into runs/<name>, its command and figures in meta/<name>.json, its output in logs/<name>.log.
    python3 -I run_brief.py plan                 the runs, one line each, with their checks
    python3 -I run_brief.py run g1,g2,g3         start them all at once, wait for them
    python3 -I run_brief.py run g4 NAME1 NAME2   the two named single changes of g1 together"""
import json, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = HERE.parents[2]
sys.path.insert(0, str(P / "harness"))
sys.path.insert(0, str(HERE))
import rdma  # noqa: E402
import run_multiflow as rm  # noqa: E402  (say, wait_all, PROBE, folders: read only)

BRIEF = P / "briefs/long-cable-multi-flow.json"
SIM_MS = 600


def defaults():
    b = json.loads(BRIEF.read_text())
    return {**b["system"], **{k: v["default"] for k, v in b["knobs"].items()}, "simTimeMs": SIM_MS}, b


G1 = {"defaults": {}, "pfc_off": {"pfc": "off"}, "pfc_off_long": {"pfc": "off_long"}, "window_bdp": {"window": "bdp"}, "window_off": {"window": "off"},
      "spread_max": {"startSpreadUs": "max"}, "kmin5": {"kminKb": 5}, "kmax400": {"kmaxKb": 400}, "minrate_min": {"minRateMbps": "min"},
      "firstcnp_min": {"rateOnFirstCnp": "min"}, "go_back_n": {"rtxMode": "go_back_n"}, "as_received": {"lossRecovery": "as_received"},
      "ecmp_dctcp": {"routing": "ecmp", "ccMode": "dctcp"}, "ecmp_hpcc": {"routing": "ecmp", "ccMode": "hpcc"}}
G3 = {"defaults": {}, "ecmp": {"routing": "ecmp"}, "dctcp": {"ccMode": "dctcp"}, "hpcc": {"ccMode": "hpcc"},
      "ecmp_dctcp": {"routing": "ecmp", "ccMode": "dctcp"}, "ecmp_hpcc": {"routing": "ecmp", "ccMode": "hpcc"}}


def lowest_highest(name, v, end):
    lo, hi = (rdma.SAFE_BOUND[x](v) if isinstance(x, str) else x for x in rdma.SAFE[name])
    return lo if end == "min" else hi


def plan(g4=()):
    d, b = defaults()
    runs = {}
    for tag, ch in G1.items():
        runs[f"b_1000km_{tag}"] = {"group": "g1", "km": 1000, "change": ch}
    for km in (10, 30, 50, 200, 300, 500):
        runs[f"b_{km}km_defaults"] = {"group": "g2", "km": km, "change": {}}
    for tag, ch in G3.items():
        runs[f"b_1km_{tag}"] = {"group": "g3", "km": 1, "change": ch}
    if g4:
        a, c = (G1[n.replace("b_1000km_", "")] for n in g4)
        if set(a) & set(c):
            sys.exit(f"{g4[0]} and {g4[1]} change the same setting: they cannot be put together")
        runs[f"b_1000km_{g4[0].replace('b_1000km_', '')}+{g4[1].replace('b_1000km_', '')}"] = {"group": "g4", "km": 1000, "change": {**a, **c}}
    out = {}
    for n, r in runs.items():
        v = {**d, "crossSiteKm": float(r["km"])}
        ch = {k: (lowest_highest(k, v, x) if x in ("min", "max") else x) for k, x in r["change"].items()}
        fixed = [k for k in ch if k in rdma.SAFE]
        acc, bad = rdma.fixed_ok([{"setting": k, "value": ch[k], "why": "reference run"} for k in fixed], v, set(fixed), b)
        bad += [f"{k}={ch[k]!r} not among {b['knobs'][k]['choices']}" for k in ch if k not in rdma.SAFE and ch[k] not in b["knobs"].get(k, {}).get("choices", [ch[k]])]
        opts = {**v, **ch}
        bad += rdma.combo_problems(opts)
        if len(acc) != len(fixed):
            bad.append(f"fixed_ok kept {len(acc)} of {len(fixed)} changes")
        out[n] = dict(r, change=ch, opts=opts, problems=bad)
    return out


def start(name, opts):
    out = rm.RUNS / name
    if out.exists():
        sys.exit(f"{out} exists already: nothing is run over a stored run")
    out.mkdir(parents=True)
    cmd = rdma.command(opts, out) + rm.PROBE
    rm.LOGS.mkdir(exist_ok=True)
    rm.META.mkdir(exist_ok=True)
    log = open(rm.LOGS / f"{name}.log", "w")
    proc = subprocess.Popen(["ionice", "-c", "3", "nice", "-n", "19"] + cmd, cwd=out, env={"LD_LIBRARY_PATH": str(rdma.LIB)}, stdout=log, stderr=subprocess.STDOUT)
    (rm.META / f"{name}.json").write_text(json.dumps({"name": name, "command": cmd, "settings": opts, "brief": str(BRIEF.relative_to(P)),
                                                      "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "pid": proc.pid}, indent=1) + "\n")
    rm.say(f"started {name} (pid {proc.pid})")
    return proc, time.time(), log


def run(sel, g4=()):
    runs = plan(g4)
    want = sel.split(",")
    names = [n for n, r in runs.items() if r["group"] in want]
    bad = {n: runs[n]["problems"] for n in names if runs[n]["problems"]}
    if bad:
        sys.exit(f"not started, settings refused: {bad}")
    jobs = {}
    for n in names:
        proc, t0, log = start(n, runs[n]["opts"])
        jobs[proc.pid] = (n, t0, log)
    rm.wait_all(jobs)
    rm.say(f"all runs of {sel} ended")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "plan":
        d, _ = defaults()
        for n, r in plan(tuple(a[1:3]) if len(a) == 3 else ()).items():
            print(f"{n:34} {r['group']} {r['km']:>5} km {r['change'] or 'defaults'}" + (f"  REFUSED: {r['problems']}" if r["problems"] else ""))
    elif len(a) == 2 and a[0] == "run":
        run(a[1])
    elif len(a) == 4 and a[0] == "run" and a[1] == "g4":
        run("g4", (a[2], a[3]))
    else:
        sys.exit(__doc__)
