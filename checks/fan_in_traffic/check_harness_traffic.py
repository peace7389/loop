"""Check of the harness part of the fan-in traffic (branch fan-in-traffic, 2026-12-30; the operator, B: "add the harness part: the two new traffic
values in the list of choices, the checks that name them, and a list per brief of which traffic values its researcher may choose, so that
sessions on the old briefs cannot pick the new ones. Do not merge and do not deploy."). Nothing of the live tree is changed or run; each part
runs in a scratch home with a copy of a harness.
  1. old briefs unchanged: for every RDMA brief in the live briefs folder, everything the agents read or get back that the traffic choices could
     touch, made by the live harness (~/project/harness) and by the branch's: the checked brief (task, description, every field), the settings'
     lines (settings_part), the opened fixed settings with their allowed values (fixed_open, fixed_part), the supervisor's view of the system,
     the outputs, every allowed-values text, the design check (problems), and the answer to a change of traffic to each of the four choices and
     to one that is none of them. Each must be byte for byte the same.
  2. the new list: test briefs (copies of long-cable-compare-3 in the scratch briefs folder) that allow the new choices, or break the rules,
     each with what it must give.
  3. one short simulation of traffic fan_in through the harness's own command line (rdma.command) with the branch's program
     (fanin_build/branch, built by build.sh): it must end and write 12 flows and its measures.
    python3 -I check_harness_traffic.py      (writes result_harness.txt beside it)"""
import json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WT = HERE.parent.parent
PY = "/home/chunguck.kim/miniforge3/bin/python3"
LIVE_HARNESS, BRANCH_HARNESS = Path("/home/chunguck.kim/project/harness"), WT / "harness"
LIVE_BRIEFS = Path("/home/chunguck.kim/project/briefs")
BRANCH_BIN = Path("/research/silbmark/chunguck.kim/tools/fanin_build/branch/ns3.43-longcable-optimized")
LIVE_LIB = Path("/home/chunguck.kim/rdma/ns3-rdma/build/lib")
OUT = HERE / "result_harness.txt"
PROBES = ("all_to_all", "fan_in", "permutation", "permutation_fan_in", "ring")


def home(scr, harness, briefs):
    """A scratch home with a copy of harness and of briefs; the harness's modules imported from it."""
    h = Path(scr) / "home"
    (h / "project/sessions").mkdir(parents=True)
    (h / "project/checks/sessions").mkdir(parents=True)
    shutil.copytree(harness, h / "project/harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
    shutil.copytree(briefs, h / "project/briefs")
    os.symlink("/home/chunguck.kim/project/ns-3.49", h / "project/ns-3.49")
    os.environ["HOME"] = str(h)
    sys.path.insert(0, str(h / "project/harness"))
    sys.argv = sys.argv[:1]
    import loop, tools, rdma  # noqa: E402
    return loop, tools, rdma, h / "project/briefs"


def safe(rdma, k, b):
    try:
        return rdma.safe_text(k, b)
    except TypeError:   # the live harness: one argument
        return rdma.safe_text(k)


def fixed(rdma, items, base, open_, b):
    try:
        return rdma.fixed_ok(items, base, open_, b)
    except TypeError:
        return rdma.fixed_ok(items, base, open_)


def texts(loop, tools, rdma, name):
    b = tools.load_brief(name)
    loop.FIXED["on"] = True
    loop.FIXED["open"] = loop.fixed_open(b)
    base = rdma.values(b)
    out = {"brief": json.dumps(b, sort_keys=True, ensure_ascii=False), "settings_part": loop.settings_part(b), "fixed_open": loop.fixed_open(b),
           "fixed_part": loop.fixed_part(b), "outputs": json.dumps(rdma.outputs(b), sort_keys=True), "safe": {k: safe(rdma, k, b) for k in rdma.SAFE},
           "problems": rdma.problems(base),
           "change_traffic": {v: fixed(rdma, [{"setting": "traffic", "value": v, "why": "a check"}], base, loop.FIXED["open"], b) for v in PROBES}}
    try:
        out["supervisor"] = loop._system_for_supervisor(b)
    except Exception as e:   # noqa: BLE001 (said, and then the same on both sides or not)
        out["supervisor"] = f"error {type(e).__name__}: {e}"
    return out


def dump(harness, scr, dest):
    loop, tools, rdma, bdir = home(scr, harness, LIVE_BRIEFS)
    names = sorted(f.stem for f in bdir.glob("*.json") if json.loads(f.read_text()).get("program") == "rdma")
    Path(dest).write_text(json.dumps({n: texts(loop, tools, rdma, n) for n in names}, ensure_ascii=False))


def new(scr):
    """Part 2 and 3, with the branch's harness."""
    sim = Path(scr) / "sim"
    (sim / "build/scratch/longcable").mkdir(parents=True)
    os.symlink(BRANCH_BIN, sim / "build/scratch/longcable/ns3.43-longcable-optimized")
    os.symlink(LIVE_LIB, sim / "build/lib")
    os.environ["RDMA_SIM"] = str(sim)
    bdir = Path(scr) / "briefs"
    shutil.copytree(LIVE_BRIEFS, bdir)
    c3 = json.loads((LIVE_BRIEFS / "long-cable-compare-3.json").read_text())

    def make(name, system=None, drop=(), knobs=None, **top):
        b = json.loads(json.dumps(c3))
        b["id"] = name
        b["system"].update(system or {})
        for k in drop:
            b["system"].pop(k, None)
        b["knobs"].update(knobs or {})
        b.update(top)
        (bdir / f"{name}.json").write_text(json.dumps(b, indent=1))
    make("t-fanin", {"traffic": "fan_in"}, traffic_choices=["fan_in", "permutation_fan_in"])
    make("t-fanin-alone", {"traffic": "fan_in"}, traffic_choices=["fan_in"])
    make("t-perm-plus", {"traffic": "permutation"}, traffic_choices=["permutation", "permutation_fan_in"])
    make("t-knob", drop=("traffic",), knobs={"traffic": {"choices": ["fan_in", "permutation"], "default": "permutation", "meaning": "the traffic"}})
    make("t-nolist", {"traffic": "fan_in"})
    make("t-badlist", {"traffic": "fan_in"}, traffic_choices=["fan_in", "ring"])
    make("t-shape", {"traffic": "fan_in", "hostsPerLeaf": 8}, traffic_choices=["fan_in"])
    make("t-scope", {"traffic": "fan_in", "trafficScope": "cross_site"}, traffic_choices=["fan_in"])
    make("t-knob-out", drop=("traffic",), knobs={"traffic": {"choices": ["fan_in", "permutation"], "default": "permutation", "meaning": "the traffic"}},
         traffic_choices=["permutation"])
    make("t-hosts-knob", {"traffic": "fan_in"}, drop=("hostsPerLeaf",), knobs={"hostsPerLeaf": {"min": 2, "max": 4, "default": 4, "meaning": "servers per leaf"}},
         traffic_choices=["fan_in"])
    loop, tools, rdma, _ = home(Path(scr) / "h", BRANCH_HARNESS, bdir)
    res = []

    def case(what, good, detail=""):
        res.append({"case": what, "ok": bool(good), "detail": str(detail)[:400]})

    def line(b):
        return next((l for l in loop.settings_part(b).splitlines() if l.startswith("  traffic (")), "")

    def change(b, v):
        loop.FIXED["on"] = True
        loop.FIXED["open"] = loop.fixed_open(b)
        return rdma.fixed_ok([{"setting": "traffic", "value": v, "why": "a check"}], rdma.values(b), loop.FIXED["open"], b)

    def refused(name, words):
        try:
            tools.load_brief(name)
            return False, "loaded"
        except ValueError as e:
            return words in str(e), str(e)

    c = tools.load_brief("long-cable-compare-3")
    case("the program's choices are the four, in alphabetical order", rdma.SETTINGS["traffic"][6] == ("all_to_all", "fan_in", "permutation", "permutation_fan_in"),
         rdma.SETTINGS["traffic"][6])
    case("compare-3 (no list): fan_in refused with the old allowed values", change(c, "fan_in")[1] == ["traffic='fan_in' is not one of its allowed values: all_to_all or permutation"],
         change(c, "fan_in"))
    case("compare-3 (no list): permutation_fan_in refused the same way", "is not one of its allowed values: all_to_all or permutation" in " ".join(change(c, "permutation_fan_in")[1]),
         change(c, "permutation_fan_in"))
    case("compare-3 (no list): all_to_all still accepted", len(change(c, "all_to_all")[0]) == 1 and not change(c, "all_to_all")[1], change(c, "all_to_all"))
    case("the page's allowed values (no brief) are the old ones", rdma.safe_text("traffic") == "all_to_all or permutation", rdma.safe_text("traffic"))
    b = tools.load_brief("t-fanin")
    ln = line(b)
    case("t-fanin loads; its traffic line names fan_in and permutation_fan_in only", "fan_in: the 12 servers outside leaf 0" in ln and "permutation_fan_in: the flows of permutation" in ln
         and "all_to_all:" not in ln and "permutation: every server" not in ln, ln)
    case("t-fanin: the opened traffic allows fan_in or permutation_fan_in", loop.fixed_open(b).get("traffic") == "fan_in or permutation_fan_in", loop.fixed_open(b).get("traffic"))
    case("t-fanin: a change to permutation_fan_in is accepted", len(change(b, "permutation_fan_in")[0]) == 1 and not change(b, "permutation_fan_in")[1], change(b, "permutation_fan_in"))
    case("t-fanin: a change to permutation is refused with its own allowed values",
         change(b, "permutation")[1] == ["traffic='permutation' is not one of its allowed values: fan_in or permutation_fan_in"], change(b, "permutation"))
    case("t-fanin: its fixed part tells the researcher the fan-in lines", "fan_in: the 12 servers" in loop.fixed_part(b) and "Allowed: fan_in or permutation_fan_in" in loop.fixed_part(b),
         [l for l in loop.fixed_part(b).splitlines() if l.startswith("traffic (")])
    case("t-fanin: the design check passes at its values", rdma.problems(rdma.values(b)) == [], rdma.problems(rdma.values(b)))
    case("t-fanin: the design check refuses trafficScope cross_site", any("takes trafficScope any only" in x for x in rdma.problems({**rdma.values(b), "trafficScope": "cross_site"})),
         rdma.problems({**rdma.values(b), "trafficScope": "cross_site"}))
    a = tools.load_brief("t-fanin-alone")
    case("t-fanin-alone loads; traffic is not opened (one choice is no choice)", "traffic" not in loop.fixed_open(a), loop.fixed_open(a).get("traffic"))
    case("t-fanin-alone: a change of traffic is refused as not opened", "'traffic' is not one of the fixed settings this session may change" in " ".join(change(a, "permutation")[1]),
         change(a, "permutation"))
    case("t-fanin-alone: its traffic line names fan_in only", line(a).startswith("  traffic (traffic pattern): fan_in: ") and ";" not in line(a).split("fan_in: ", 1)[1].split(")", 1)[1], line(a))
    p = tools.load_brief("t-perm-plus")
    case("t-perm-plus (fixed permutation, may add the fan-in flows): opened as permutation or permutation_fan_in",
         loop.fixed_open(p).get("traffic") == "permutation or permutation_fan_in" and "all_to_all" not in line(p) and "fan_in: the 12" not in line(p), [loop.fixed_open(p).get("traffic"), line(p)])
    k = tools.load_brief("t-knob")
    case("t-knob (traffic a knob with fan_in, no list): loads; its choices are the knob's", rdma.traffic_choices(k) == ("fan_in", "permutation") and "traffic" not in loop.fixed_open(k),
         rdma.traffic_choices(k))
    for name, words in (("t-nolist", "list it in traffic_choices"), ("t-badlist", "traffic_choices must be a list of different traffic choices"),
                        ("t-shape", "is a fixed list of flows for a network of 4 leaves with 4 servers each"), ("t-scope", "takes trafficScope any only"),
                        ("t-knob-out", "knob 'traffic': its choices must be among traffic_choices"), ("t-hosts-knob", "knob 'hostsPerLeaf' cannot be a knob in a brief that allows traffic fan_in")):
        good, why = refused(name, words)
        case(f"{name} refused: {words}", good, why)
    # 3: one short simulation of t-fanin through the harness's command line, with the branch's program
    out = Path(scr) / "run_fanin"
    v = {**rdma.values(b), "simTimeMs": 100, "measureFromMs": 50}
    out.mkdir()   # as the harness runs it (tools.py: out.mkdir(), the command (it writes params.json there), the program with cwd=out and only LD_LIBRARY_PATH)
    cmd = rdma.command(v, out)
    t0 = time.time()
    r = subprocess.run(["nice", "-n", "19"] + [str(x) for x in cmd], cwd=out, env={"LD_LIBRARY_PATH": str(rdma.LIB)}, capture_output=True, text=True, timeout=1800)
    fl = (out / "flows.txt").read_text().splitlines() if (out / "flows.txt").is_file() else []
    n = [x for x in fl if x.strip() and not x.startswith("#")]
    m = json.loads((out / "metrics.json").read_text()) if (out / "metrics.json").is_file() else {}
    case(f"one simulation of t-fanin (100 ms) through rdma.command with the branch's program: ends, 12 flows, its measures ({time.time() - t0:.0f} s)",
         r.returncode == 0 and n[:1] == ["12"] and len(n) == 13 and "goodput_frac" in m and "--traffic=fan_in" in " ".join(map(str, cmd)),
         f"exit {r.returncode}; flows.txt {n[:2]}...; goodput_frac {m.get('goodput_frac')}; {' '.join(r.stderr.split())[-200:]}")
    print(json.dumps(res))


def main():
    t0 = time.time()
    scr = tempfile.mkdtemp(prefix="scr_harness_traffic_")
    lines, ok = [f"{time.strftime('%Y-%m-%d %H:%M')} check_harness_traffic.py: live harness {LIVE_HARNESS}, branch harness {BRANCH_HARNESS}, briefs {LIVE_BRIEFS}"], True
    try:
        for side, h in (("live", LIVE_HARNESS), ("branch", BRANCH_HARNESS)):
            r = subprocess.run([PY, "-I", __file__, "dump", str(h), f"{scr}/{side}", f"{scr}/{side}.json"], capture_output=True, text=True, timeout=1800)
            if r.returncode:
                sys.exit(f"the {side} harness: {r.stderr[-800:]}")
        live, branch = (json.loads(Path(f"{scr}/{s}.json").read_text()) for s in ("live", "branch"))
        diff = [(n, k) for n in live for k in live[n] if live[n][k] != branch.get(n, {}).get(k)] + [(n, "-") for n in branch if n not in live]
        n_items = sum(len(v) for v in live.values())
        ok &= not diff and len(live) >= 12
        lines.append(f"1. old briefs unchanged: {len(live)} RDMA briefs, {n_items // max(1, len(live))} items each, {n_items} in all (checked brief, settings' lines, opened settings, fixed part, "
                     f"supervisor's view, outputs, allowed values, design check, a change of traffic to {', '.join(PROBES)}): "
                     + ("all byte for byte the same" if not diff else f"DIFFERENT: {diff[:8]}"))
        lines.append(f"   e.g. long-cable-compare-3, a change of traffic to fan_in, both: {live['long-cable-compare-3']['change_traffic']['fan_in'][1]}")
        print("\n".join(lines), flush=True)
        r = subprocess.run([PY, "-I", __file__, "new", f"{scr}/new"], capture_output=True, text=True, timeout=3600)
        if r.returncode:
            sys.exit(f"part 2: {r.stderr[-1500:]}")
        res = json.loads(r.stdout.strip().splitlines()[-1])
        lines.append(f"2. and 3. the new list ({len(res)} cases):")
        for x in res:
            ok &= x["ok"]
            lines.append(f"   {'PASS' if x['ok'] else 'FAIL'} {x['case']}" + ("" if x["ok"] else f": {x['detail']}"))
    finally:
        shutil.rmtree(scr, ignore_errors=True)
    lines.append(f"check_harness_traffic: {'PASS' if ok else 'FAIL'} ({time.time() - t0:.0f} s)")
    OUT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines[3:]))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    if sys.argv[1:2] == ["dump"]:
        dump(*sys.argv[2:5])
    elif sys.argv[1:2] == ["new"]:
        new(sys.argv[2])
    else:
        main()
