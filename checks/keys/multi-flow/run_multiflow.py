"""Multi-flow reference runs (the operator, 2026-12-30 ~23:00, "NOW, NO GPU", items 1 and 4; the professor's direction 1, traffic "multi-flow":
every server sends 4 long flows, 2 to servers in its own site and 2 to servers in the other site, never under its own leaf, and every server
receives 4; one dial: how many servers per site take the cross-site flows, 8, 4, 2 or 1). As the fan-in runs (../fan-in/run_fanin.py, whose
base and corrected buffer are used unchanged): the frozen simulator (harness/rdma.py's BIN) run with the harness's own command, the program's
existing flags only (--flows for a hand-written list, --traffic=all_to_all for 12 flows a server, the listening probe --probe=0.001
--probePorts=1), 600 ms, adaptive, dcqcn, every other setting as compare-3's reference run (sessions/s212/runs/r001). Under checks/keys/,
which no session's tools reach.
The lists (item 1), all lines as the generator writes them:
  gen/in_site_seed<N>     the in-site flows, drawn "leaf to leaf" (the operator's answer of 23:08; the program cannot draw a same_site
                          permutation here): insite.cc, the generator's own random source and seed, each leaf's servers sending one each
                          to the other leaf of its site in a shuffled order, start times drawn after
  gen/cross_site_seed<N>  the program's own permutation with trafficScope cross_site and trafficSeed N (it is stopped as soon as its
                          flows.txt holds its 16 lines, which it writes before the simulation starts)
  flows/flows4.txt        4 a server, dial 8: in-site seeds 1 and 2, then cross-site seeds 1 and 2 (64 flows; a pair may appear twice)
  flows/dial4.txt, dial2.txt, dial1.txt   flows4 with its cross-site flows re-aimed ("Same position", the operator's answer of 23:08): a
                          flow that went to the k-th server of its site (k = 0-7 in server order) goes to chosen server k mod n, the
                          chosen servers being the n lowest of the site's first leaf (leaf 0 and leaf 2); in-site flows, senders and
                          start times unchanged
  flows/flows2.txt        2 a server: in-site seed 1, then cross-site seed 1 (32 flows)
Cases: 1 km, 100 km and 1,000 km with today's headroom (per_cable_capped, bufferMb 6), and 1,000 km with the corrected headroom (per_cable,
bufferMb 93.41520690917969 = run_fanin.shared_ref_buffer: every port's headroom equals its need and the leaves share 3.85 MB, the fan-in
runs' "shared385"). Groups in the operator's order: a (flows4, four cases), e (dials 4, 2, 1 at 1 km, 1,000 km, 1,000 km corrected),
f (flows4 at 1,000 km, both headrooms, one change each: ccMode dctcp, hpcc, timely; routing ecmp), b (flows2, four cases), c (1 a server:
the program's own permutation, seed 1, scope any; a stored run with exactly a case's settings is named instead of run), d (12 a server:
all_to_all at 1,000 km corrected; the other three cases are the fan-in runs P1_1km, P1_100km, P1_1000km).
    python3 -I run_multiflow.py lists                the lists and their checks
    python3 -I run_multiflow.py plan                 the runs, one line each, and any stored run with exactly a case's settings
    python3 -I run_multiflow.py run GROUP|NAME,...   at once at nice 19 in the order given, each into runs/NAME/"""
import json, os, shutil, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = HERE.parents[2]
sys.path.insert(0, str(P / "harness"))
sys.path.insert(0, str(HERE.parent / "fan-in"))
import rdma  # noqa: E402
import run_fanin as rf  # noqa: E402  (base(), shared_ref_buffer(): read only)

RUNS, LISTS, GEN, META, LOGS = HERE / "runs", HERE / "flows", HERE / "gen", HERE / "meta", HERE / "logs"
PROBE = ["--probe=0.001", "--probePorts=1"]
SIM_MS = 600
LOG = HERE / "run_multiflow.log"
SEEDS = (1, 2)
DIALS = (4, 2, 1)
CASES = {"1km": 1, "100km": 100, "1000km": 1000, "1000km_shared385": 1000}
CXX = ["/usr/bin/c++", "-O3", "-DNDEBUG", "-std=c++20", "-march=native", "-mtune=native"]   # build.sh's compile flags (no ns-3 parts)


def say(text):
    line = f"{time.strftime('%H:%M:%S')} {text}"
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def flow_lines(path):
    ls = [l for l in Path(path).read_text().splitlines() if l.strip() and not l.startswith("#")]
    return ls[1:]


def where(b):
    """server -> (leaf, site) in the reference network (4 leaves of 4 servers, leafSites AABB)"""
    H = b["hostsPerLeaf"]
    return {h: (h // H, b["leafSites"][h // H]) for h in range(b["leaves"] * H)}


def site_servers(b):
    w = where(b)
    return {s: sorted(h for h in w if w[h][1] == s) for s in sorted(set(b["leafSites"]))}


def chosen(b, n):
    """the n lowest servers of each site's first leaf: {site: [servers]}"""
    H = b["hostsPerLeaf"]
    return {s: [b["leafSites"].index(s) * H + j for j in range(n)] if n <= H else site_servers(b)[s] for s in sorted(set(b["leafSites"]))}


def reaim(b, line, n):
    """a cross-site flow's line with its receiver re-aimed for dial n (same position: the k-th server of the site -> chosen server k mod n)"""
    s, d, size, t = line.split()
    w = where(b)
    site = w[int(d)][1]
    k = site_servers(b)[site].index(int(d))
    return f"{s} {chosen(b, n)[site][k % n]} {size} {t}"


def write_list(name, what, lines):
    LISTS.mkdir(exist_ok=True)
    (LISTS / f"{name}.txt").write_text(f"# {what}\n{len(lines)}\n# src dst size_bytes start_us\n" + "\n".join(lines) + "\n")


def counts(b, lines):
    """per server: (sends in site, sends across, receives in site, receives across)"""
    w = where(b)
    fl = [tuple(int(x) for x in l.split()[:2]) for l in lines]
    return {h: (sum(1 for s, d in fl if s == h and w[d][1] == w[h][1]), sum(1 for s, d in fl if s == h and w[d][1] != w[h][1]),
                sum(1 for s, d in fl if d == h and w[s][1] == w[h][1]), sum(1 for s, d in fl if d == h and w[s][1] != w[h][1])) for h in w}


def gen_lists():
    b = rf.base()
    w = where(b)
    GEN.mkdir(exist_ok=True)
    exe = GEN / "insite"
    if not exe.is_file() or exe.stat().st_mtime < (HERE / "insite.cc").stat().st_mtime:
        subprocess.run(CXX + ["-o", str(exe), str(HERE / "insite.cc")], check=True)
    for seed in SEEDS:
        out = GEN / f"in_site_seed{seed}"
        out.mkdir(exist_ok=True)
        r = subprocess.run([str(exe), str(seed), str(b["leaves"]), str(b["hostsPerLeaf"]), b["leafSites"], repr(float(b["flowSizeMb"])), repr(float(b["startSpreadUs"]))],
                           capture_output=True, text=True, check=True)
        (out / "flows.txt").write_text(r.stdout)
        out = GEN / f"cross_site_seed{seed}"
        if not (out / "flows.txt").is_file() or len(flow_lines(out / "flows.txt")) != 16:
            shutil.rmtree(out, ignore_errors=True)
            out.mkdir(parents=True)
            cmd = rdma.command({**b, "traffic": "permutation", "trafficScope": "cross_site", "trafficSeed": seed}, out)
            proc = subprocess.Popen(["nice", "-n", "19"] + cmd, cwd=out, env={"LD_LIBRARY_PATH": str(rdma.LIB)}, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
            for _ in range(240):
                if (out / "flows.txt").is_file() and len(flow_lines(out / "flows.txt")) == 16:
                    break
                if proc.poll() is not None:
                    break
                time.sleep(0.5)
            proc.terminate()
            proc.wait()
            for f in out.iterdir():   # only the list and the settings are kept
                if f.name not in ("flows.txt", "params.json"):
                    f.unlink() if f.is_file() else shutil.rmtree(f)
    # each drawn list: every server sends one and receives one, within its scope, never under its own leaf
    for scope in ("in_site", "cross_site"):
        for seed in SEEDS:
            ls = flow_lines(GEN / f"{scope}_seed{seed}" / "flows.txt")
            c = counts(b, ls)
            want = (1, 0, 1, 0) if scope == "in_site" else (0, 1, 0, 1)
            same_leaf = sum(1 for l in ls if w[int(l.split()[0])][0] == w[int(l.split()[1])][0])
            if len(ls) != 16 or any(v != want for v in c.values()) or same_leaf:
                sys.exit(f"gen/{scope}_seed{seed}/flows.txt: {len(ls)} flows, not a permutation of its scope (or a flow under its own leaf)")
    ins = {s: flow_lines(GEN / f"in_site_seed{s}" / "flows.txt") for s in SEEDS}
    crs = {s: flow_lines(GEN / f"cross_site_seed{s}" / "flows.txt") for s in SEEDS}
    f4 = ins[1] + ins[2] + crs[1] + crs[2]
    write_list("flows4", "4 flows a server (dial 8): in-site seeds 1 and 2 (leaf to leaf), then cross-site seeds 1 and 2 (the program's own "
               "permutation, trafficScope cross_site); lines as gen/*/flows.txt", f4)
    write_list("flows2", "2 flows a server: in-site seed 1 (leaf to leaf), then cross-site seed 1; lines as gen/*/flows.txt", ins[1] + crs[1])
    for n in DIALS:
        write_list(f"dial{n}", f"flows4 with its cross-site flows re-aimed to {n} server{'s' if n > 1 else ''} a site ({', '.join(str(x) for s in chosen(b, n).values() for x in s)}; "
                   f"same position: the k-th server of the site -> chosen k mod {n}); in-site flows, senders and start times unchanged",
                   ins[1] + ins[2] + [reaim(b, l, n) for l in crs[1] + crs[2]])
    for name, n_in, n_x, dial in (("flows4", 2, 2, 8), ("flows2", 1, 1, 8), ("dial4", 2, 2, 4), ("dial2", 2, 2, 2), ("dial1", 2, 2, 1)):
        ls = flow_lines(LISTS / f"{name}.txt")
        c = counts(b, ls)
        ch = {x for s in chosen(b, dial).values() for x in s}
        bad = [h for h, v in c.items() if v != (n_in, n_x, n_in, n_x * 8 // dial if h in ch else 0)]
        same_leaf = sum(1 for l in ls if w[int(l.split()[0])][0] == w[int(l.split()[1])][0])
        if bad or same_leaf:
            sys.exit(f"{name}: servers {bad} do not send and receive as they should (or {same_leaf} flows under their own leaf)")
        twice = len(ls) - len({tuple(l.split()[:2]) for l in ls})
        say(f"{name}: {len(ls)} flows; every server sends {n_in} in its site and {n_x} across; receives {n_in} in its site and "
            + (f"{n_x} across" if dial == 8 else f"{n_x * 8 // dial} across if chosen ({sorted(ch)}), none otherwise") + f"; pairs that appear more than once: {twice}")
    return True


def plan():
    b = rf.base()
    shared_mb = rf.shared_ref_buffer(b)
    case = lambda c: {"headroom": "per_cable", "bufferMb": shared_mb} if c.endswith("shared385") else {}
    runs = {}
    for c in CASES:                                                                          # a
        runs[f"flows4_{c}"] = {"group": "a", "km": CASES[c], "change": case(c), "list": "flows4"}
    for n in DIALS:                                                                          # e
        for c in ("1km", "1000km", "1000km_shared385"):
            runs[f"dial{n}_{c}"] = {"group": "e", "km": CASES[c], "change": case(c), "list": f"dial{n}"}
    for c in ("1000km", "1000km_shared385"):                                                 # f
        for tag, ch in (("dctcp", {"ccMode": "dctcp"}), ("hpcc", {"ccMode": "hpcc"}), ("timely", {"ccMode": "timely"}), ("ecmp", {"routing": "ecmp"})):
            runs[f"flows4_{c}_{tag}"] = {"group": "f", "km": 1000, "change": {**case(c), **ch}, "list": "flows4"}
    for c in CASES:                                                                          # b
        runs[f"flows2_{c}"] = {"group": "b", "km": CASES[c], "change": case(c), "list": "flows2"}
    for c in CASES:                                                                          # c
        runs[f"flows1_{c}"] = {"group": "c", "km": CASES[c], "change": case(c), "list": None}
    runs["flows12_1000km_shared385"] = {"group": "d", "km": 1000, "change": {**case("1000km_shared385"), "traffic": "all_to_all"}, "list": None}   # d
    return b, runs


def opts_of(b, r):
    return {**b, "crossSiteKm": 1.0 if r["km"] == 1 else r["km"], "simTimeMs": SIM_MS, **r["change"]}


def stored_matches(opts):
    """stored runs (sessions/*/runs/*, checks/keys/*/runs/*) whose params.json is exactly these settings (the run's name aside) and whose
    flows the program drew itself (flows.txt's first line is the generator's: no --flows list)"""
    want = {k: v for k, v in opts.items() if k != "name"}
    hits = []
    for pj in list(P.glob("sessions/*/runs/*/params.json")) + list(P.glob("checks/keys/*/runs/*/params.json")):
        try:
            got = json.loads(pj.read_text())
        except ValueError:
            continue
        if {k: v for k, v in got.items() if k != "name"} == want:
            ft = pj.parent / "flows.txt"
            first = ft.read_text().splitlines()[0] if ft.is_file() else ""
            if first.startswith("# permutation") or first.startswith("# all_to_all"):
                hits.append(str(pj.parent.relative_to(P)))
    return hits


def start(name, opts, flows=None):
    out = RUNS / name
    if out.exists():
        sys.exit(f"{out} exists already: nothing is run over a stored run")
    out.mkdir(parents=True)
    if flows:
        shutil.copyfile(flows, out / "flows.txt")
    cmd = rdma.command(opts, out) + ([f"--flows={out}/flows.txt"] if flows else []) + PROBE
    LOGS.mkdir(exist_ok=True)
    META.mkdir(exist_ok=True)
    log = open(LOGS / f"{name}.log", "w")
    proc = subprocess.Popen(["nice", "-n", "19"] + cmd, cwd=out, env={"LD_LIBRARY_PATH": str(rdma.LIB)}, stdout=log, stderr=subprocess.STDOUT)
    (META / f"{name}.json").write_text(json.dumps({"name": name, "command": cmd, "flows": str(flows) if flows else None, "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                                   "pid": proc.pid}, indent=1) + "\n")
    say(f"started {name} (pid {proc.pid})")
    return proc, time.time(), log


def wait_all(jobs):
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


def run(sel):
    b, runs = plan()
    want = sel.split(",")
    names = [n for g in want for n in runs if runs[n]["group"] == g] or [n for n in want if n in runs]
    if not names:
        sys.exit(f"no run named {sel}")
    jobs = {}
    for n in names:
        r = runs[n]
        o = opts_of(b, r)
        if r["list"] is None:
            hits = stored_matches(o)
            if hits:
                say(f"{n}: a stored run has exactly its settings, not run again: {', '.join(hits)}")
                continue
        proc, t0, log = start(n, o, flows=LISTS / f"{r['list']}.txt" if r["list"] else None)
        jobs[proc.pid] = (n, t0, log)
    wait_all(jobs)
    say(f"all runs of {sel} ended")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["lists"]:
        gen_lists()
    elif a == ["plan"]:
        b, runs = plan()
        for n, r in runs.items():
            o = opts_of(b, r)
            hits = stored_matches(o) if r["list"] is None else []
            print(f"{n:32} {r['group']} {r['km']:>5} km {r['list'] or 'own':7} {r['change'] or ''}" + (f"  STORED: {', '.join(hits)}" if hits else ""))
    elif len(a) == 2 and a[0] == "run":
        run(a[1])
    else:
        sys.exit(__doc__)
