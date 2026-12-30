"""Checks of the fan-in traffic choices (branch fan-in-traffic; the operator, 2026-12-30 ~20:58, item 4: "Prepare the fan-in traffic choice
for the simulator on a branch, with its checks (a default run stays the same byte for byte). It should produce P2, and P2 beside the
ordinary flows. Do not merge and do not deploy"). The branch's program is built by build.sh into its own folder; the live program
(~/rdma/ns3-rdma) is only read. Every run goes to RUNS (outside both trees) at nice 19.
  quick  the flow lists only (each program is stopped once its flows.txt is complete):
         fan_in, seeds 1-3, against P2's lists of 12-30 (~/project/checks/keys/fan-in/flows/P2.txt, P2_draw2.txt, P2_draw3.txt);
         permutation_fan_in, seed 1, against P4.txt; permutation (seeds 1-5) and all_to_all (seeds 1-3) the same from the branch's
         program and the live one, byte for byte; the refusals (other networks, another trafficScope, an unknown choice, and each seed
         1-40 whose permutation already has a fan-in pair)
  full   whole runs, compared file by file with stored runs of the live program (tools._comparable, the harness's own rule; for the
         fan-in choices also without the lines that only name the traffic: params.json's and summary.json's traffic and flows,
         flows.txt's comment lines): the default runs (sessions/s212/runs/r001, 1,000 km, and r002, 1 km), all_to_all (fan-in
         runs/P1_1000km), fan_in (runs/P2_1000km, made with --flows), permutation_fan_in (runs/P4_1000km, made with --flows)
  compare  full's comparisons again on the runs it made (nothing is run)
  dup    a seed whose permutation already has a fan-in pair (6): the whole run ends and both flows of the pair deliver data
    python3 -I check_fan_in.py quick|full|compare [BRANCH_BINARY]"""
import json, os, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WT = HERE.parents[1]
sys.path.insert(0, str(WT / "harness"))
import rdma, tools  # noqa: E402

PROJECT = Path("/home/chunguck.kim/project")
FANIN = PROJECT / "checks/keys/fan-in"
LIVE = Path(rdma.BIN)
BRANCH = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/research/silbmark/chunguck.kim/tools/fanin_build/branch/ns3.43-longcable-optimized")
RUNS = Path("/research/silbmark/chunguck.kim/tools/fanin_build/checks")
ENV = {"LD_LIBRARY_PATH": str(rdma.LIB)}
OUT = []


def say(line):
    OUT.append(line)
    print(line, flush=True)


def flow_lines(path):
    return [l for l in Path(path).read_text().splitlines() if l.strip() and not l.lstrip().startswith("#")]


def ref():
    return json.loads((PROJECT / "sessions/s212/runs/r001/params.json").read_text())


def cmd_of(binary, opts, out, extra=()):
    c = rdma.command(opts, out)
    return [str(binary)] + c[1:] + list(extra)


def list_only(binary, opts, out, n):
    """start the program, wait until its flows.txt holds n flows (or it ends), stop it; (exit code or None, stderr text, flows.txt lines)"""
    out.mkdir(parents=True, exist_ok=True)
    p = subprocess.Popen(["nice", "-n", "19"] + cmd_of(binary, opts, out), cwd=out, env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    f = out / "flows.txt"
    for _ in range(1200):
        if p.poll() is not None:
            break
        if f.is_file():
            ls = [l for l in f.read_text().splitlines() if l.strip()]
            if len(ls) >= 3 and ls[1].strip().isdigit() and int(ls[1]) == n and len(flow_lines(f)) == n + 1:   # the count line, then n flows
                break
        time.sleep(0.25)
    code = p.poll()
    if code is None:
        p.terminate()
        p.wait()
    err = p.stderr.read()
    return code, err.strip(), (f.read_text() if f.is_file() else "")


def quick():
    b = ref()
    ok = True
    for seed, name in ((1, "P2.txt"), (2, "P2_draw2.txt"), (3, "P2_draw3.txt")):
        code, err, text = list_only(BRANCH, {**b, "traffic": "fan_in", "trafficSeed": seed}, RUNS / f"quick/fan_in_seed{seed}", 12)
        same = flow_lines_text(text) == flow_lines(FANIN / "flows" / name)
        ok &= same
        say(f"fan_in seed {seed}: its 12 flows {'are' if same else 'are NOT'} the lines of flows/{name} (comment lines aside)")
    code, err, text = list_only(BRANCH, {**b, "traffic": "permutation_fan_in"}, RUNS / "quick/permutation_fan_in_seed1", 28)
    same = flow_lines_text(text) == flow_lines(FANIN / "flows/P4.txt")
    ok &= same
    say(f"permutation_fan_in seed 1: its 28 flows {'are' if same else 'are NOT'} the lines of flows/P4.txt (comment lines aside)")
    for traffic, seeds, n in (("permutation", range(1, 6), 16), ("all_to_all", range(1, 4), 192)):
        for seed in seeds:
            texts = [list_only(binary, {**b, "traffic": traffic, "trafficSeed": seed}, RUNS / f"quick/{traffic}_seed{seed}_{tag}", n)[2]
                     for binary, tag in ((LIVE, "live"), (BRANCH, "branch"))]
            same = texts[0] == texts[1] and texts[0] != ""
            ok &= same
            say(f"{traffic} seed {seed}: flows.txt from the branch's program {'the same as' if same else 'DIFFERENT from'} the live program's, byte for byte")
    refusals = [("fan_in on 3 leaves", {"traffic": "fan_in", "leaves": 3, "leafSites": "AAB"}),
                ("fan_in with 8 servers a leaf", {"traffic": "fan_in", "hostsPerLeaf": 8}),
                ("fan_in with trafficScope cross_site", {"traffic": "fan_in", "trafficScope": "cross_site"}),
                ("permutation_fan_in with trafficScope same_site", {"traffic": "permutation_fan_in", "trafficScope": "same_site"}),
                ("an unknown choice", {"traffic": "fan_out"})]
    for what, change in refusals:
        code, err, _ = list_only(BRANCH, {**b, **change}, RUNS / f"quick/refuse_{what.replace(' ', '_')}", 10 ** 9)
        good = code == 2 and "ERROR" in err
        ok &= good
        say(f"refused, {what}: {'yes' if good else 'NO'} (exit {code}: {err.splitlines()[-1][:200] if err else ''})")
    twice, refused = {}, []
    for seed in range(1, 41):   # a pair may appear twice (the operator, 2026-12-30 ~21:40): every seed gives its 28 flows
        code, err, text = list_only(BRANCH, {**b, "traffic": "permutation_fan_in", "trafficSeed": seed}, RUNS / f"quick/pfi_seed{seed}", 28)
        pairs = [tuple(l.split()[:2]) for l in flow_lines_text(text)[1:]]
        if code == 2 or len(pairs) != 28:
            refused.append(seed)
        dup = sorted({p for p in pairs if pairs.count(p) > 1})
        if dup:
            twice[seed] = [" ".join(p) for p in dup]
    ok &= not refused
    say(f"permutation_fan_in, seeds 1-40: all give their 28 flows: {'yes' if not refused else 'NO, not for ' + str(refused)}; a pair appears twice for "
        f"{len(twice)} seeds: " + "; ".join(f"{k}: {', '.join(v)}" for k, v in twice.items()))
    return ok


def flow_lines_text(text):
    return [l for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")]


def comparable_files(a, b, loose=()):
    """{file: True/False} for every file of a stored run a against a new run b: tools._comparable; for the names in loose, params.json and
    summary.json without their traffic and flows entries, flows.txt without its comment lines"""
    res = {}
    for f in sorted(p.name for p in a.iterdir() if p.is_file()):
        if f.startswith("picture_probe.") and (b / f[len("picture_"):]).is_file():   # the harness keeps a picture run's listened files under this name
            res[f"{f} (as {f[len('picture_'):]})"] = (a / f).read_bytes() == (b / f[len("picture_"):]).read_bytes()
            continue
        if not (b / f).is_file():
            res[f] = False
            continue
        if f in loose and f == "flows.txt":
            res[f] = flow_lines(a / f) == flow_lines(b / f)
        elif f in loose and f in ("params.json", "summary.json"):
            x, y = (json.loads(tools._comparable(p / f, p)) if f == "summary.json" else json.loads((p / f).read_text()) for p in (a, b))
            for d in (x, y):
                for k in ("traffic", "flows", "flows_file"):
                    d.pop(k, None)
                    if isinstance(d.get("settings"), dict):
                        d["settings"].pop(k, None)
            res[f] = x == y
        else:
            res[f] = tools._comparable(a / f, a) == tools._comparable(b / f, b)
    extra = sorted({p.name for p in b.iterdir() if p.is_file()} - {p.name for p in a.iterdir() if p.is_file()} - {"terminal.log"}
                   - {p.name[len("picture_"):] for p in a.iterdir() if p.name.startswith("picture_probe.")})
    if extra:
        res["files only in the new run: " + ", ".join(extra)] = False
    return res


def jobs_list():
    jobs = []
    for r in ("r001", "r002"):
        opts = json.loads((PROJECT / f"sessions/s212/runs/{r}/params.json").read_text())
        jobs.append((f"default {r} (sessions/s212/runs/{r})", PROJECT / f"sessions/s212/runs/{r}", RUNS / f"full/default_{r}",
                     lambda out, o=opts, r=r: [x if not x.startswith("--name=") else f"--name={r}" for x in cmd_of(BRANCH, o, out, ["--probe=0.001", "--probePorts=1"])], ()))
    for name, traffic, loose in (("P1_1000km", None, ()), ("P2_1000km", "fan_in", ("params.json", "summary.json", "flows.txt")),
                                 ("P4_1000km", "permutation_fan_in", ("params.json", "summary.json", "flows.txt"))):
        stored = json.loads((FANIN / "meta" / f"{name}.json").read_text())["command"]
        def make(out, stored=stored, traffic=traffic):
            c = [str(BRANCH)] + [x for x in stored[1:] if not x.startswith("--flows=")]
            c = [f"--out={out}" if x.startswith("--out=") else x for x in c]
            if traffic:
                c = [f"--traffic={traffic}" if x.startswith("--traffic=") else x for x in c]
            return c
        jobs.append((f"{name} ({traffic or 'all_to_all'}, the stored run of the live program{' made with --flows' if traffic else ''})", FANIN / "runs" / name,
                     RUNS / f"full/{name}_{traffic or 'all_to_all'}", make, loose))
    return jobs


def dup():
    """a seed whose permutation already has a fan-in pair (seed 6: 6 -> 3): the whole run (the reference settings, 300 ms) ends, and both flows
    of that pair deliver data"""
    b = ref()
    out = RUNS / "dup/permutation_fan_in_seed6"
    if out.exists():
        sys.exit(f"{out} exists already")
    out.mkdir(parents=True)
    t0 = time.time()
    code = subprocess.run(["nice", "-n", "19"] + cmd_of(BRANCH, {**b, "traffic": "permutation_fan_in", "trafficSeed": 6}, out), cwd=out, env=ENV,
                          stdout=open(out / "terminal.log", "w"), stderr=subprocess.STDOUT).returncode
    import csv
    rows = list(csv.DictReader(open(out / "flows.csv"))) if (out / "flows.csv").is_file() else []
    pairs = [(r["src"], r["dst"]) for r in rows]
    dups = sorted({p for p in pairs if pairs.count(p) > 1})
    got = {p: [int(r["delivered_bytes"]) for r in rows if (r["src"], r["dst"]) == p] for p in dups}
    good = code == 0 and len(rows) == 28 and bool(dups) and all(all(x > 0 for x in v) for v in got.values())
    say(f"permutation_fan_in seed 6, whole run: exit {code}, {time.time() - t0:.0f} s, {len(rows)} flows; the pair(s) twice: "
        + "; ".join(f"{a} -> {b}: delivered {v[0]:,} and {v[1]:,} bytes" for (a, b), v in got.items()) + f": {'both deliver' if good else 'NOT AS EXPECTED'}")
    return good


def compare():
    """the comparisons of full() again, on the runs it made (nothing is run)"""
    ok = True
    for what, stored, out, make, loose in jobs_list():
        res = comparable_files(stored, out, loose)
        same = all(res.values())
        ok &= same
        say(f"{what}: " + ("every file the same" + (" (the lines naming the traffic aside)" if loose else "") if same else "DIFFERENT: " + ", ".join(k for k, v in res.items() if not v))
            + f"; compared: {', '.join(res)}")
    return ok


def full():
    procs = []
    for what, stored, out, make, loose in jobs_list():
        if out.exists():
            sys.exit(f"{out} exists already")
        out.mkdir(parents=True)
        c = make(out)
        if any(x.startswith("--traffic=") for x in c) is False:
            sys.exit(f"{what}: no --traffic in its command")
        if not what.startswith("default"):   # params.json is the harness's record (rdma.command writes it before the program starts): the stored one, with the choice
            p = json.loads((stored / "params.json").read_text())
            p["traffic"] = next(x.split("=", 1)[1] for x in c if x.startswith("--traffic="))
            (out / "params.json").write_text(json.dumps(p) + "\n")
        log = open(out / "terminal.log", "w")
        procs.append((what, stored, out, loose, subprocess.Popen(["nice", "-n", "19"] + c, cwd=out, env=ENV, stdout=log, stderr=subprocess.STDOUT), time.time()))
        say(f"{time.strftime('%H:%M:%S')} started: {what}")
    ok = True
    for what, stored, out, loose, p, t0 in procs:
        code = p.wait()
        res = comparable_files(stored, out, loose)
        same = code == 0 and all(res.values())
        ok &= same
        say(f"{time.strftime('%H:%M:%S')} {what}: exit {code}, {time.time() - t0:.0f} s; " + ("every file the same" + (" (the lines naming the traffic aside)" if loose else "")
                                                                                      if same else "DIFFERENT: " + ", ".join(k for k, v in res.items() if not v)))
    return ok


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in ("quick", "full", "compare", "dup"):
        sys.exit(__doc__)
    say(f"{time.strftime('%Y-%m-%d %H:%M')} check_fan_in.py {mode}: branch program {BRANCH} (built by build.sh), live program {LIVE}")
    good = {"quick": quick, "full": full, "compare": compare, "dup": dup}[mode]()
    say(f"{mode}: {'PASS' if good else 'FAIL'}")
    with open(HERE / f"result_{mode}.txt", "w") as f:
        f.write("\n".join(OUT) + "\n")
    sys.exit(0 if good else 1)
