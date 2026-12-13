"""A + B (2026-12-13, the operator: "Build A + B, run the checks, start its session"; loop.py --records, control.py records). No model is asked
and nothing is simulated (the tools read stored runs).
    python3 -I test_records.py SCRATCH_DIR [MAIN_COMMIT]
R1  off: on every brief, in every arm and mode, the instructions, the answer format and the tools' lines are byte for byte main's
R2  on (RDMA briefs): the instructions are the ones built off with RECORDS_TEXT once after the measurement's fields; the answer format's
    measurements have over and where (and the statistics over items); the tools' lines are records_told of the lines off
R3  sizes: long-cable-compare-3 as the next session starts (no rival, ideas on, look-for on): the instructions and the tools' lines off and on
R4  start: --records on for a brief that is not an RDMA network is refused and leaves no folder; a copy of s084 continued with --records on is
    refused; session.json's flags get records (the flags line)
R5  the server (control.start_session with a stand-in child): records true sends --records on; left out, nothing; "on" refused; a continued
    session never gets it
R6  the tools on a copy of s084's runs, with the switch on: series and measure answer from flow_rate, flows and ports; measure over the time
    combines the series and the flows' rates; min over the flows names the flow; the refusals; the switch off: the tools are main's
R7  an experiment's measurements with the switch on: the validator's answers; the probe is asked only for a measurement that reads it"""
import json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREE = HERE.parent.parent
REAL = Path("/home/chunguck.kim/project")
PY = "/home/chunguck.kim/miniforge3/bin/python3"
SCR = Path(sys.argv[1]).resolve()
MAIN = sys.argv[2] if len(sys.argv) > 2 else "main"
assert "scratch" in str(SCR)
shutil.rmtree(SCR, ignore_errors=True)
FAILED = []


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:70])


def home(name, harness_from):
    h = SCR / name
    (h / "project/sessions").mkdir(parents=True)
    (h / "project/checks/sessions").mkdir(parents=True)
    if harness_from == "tree":
        shutil.copytree(TREE / "harness", h / "project/harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
    else:
        (h / "project/harness").mkdir()
        subprocess.run(f"git -C {REAL} archive {harness_from} harness | tar -x -C {h / 'project'}", shell=True, check=True)
    shutil.copytree(REAL / "briefs", h / "project/briefs")
    os.symlink(REAL / "ns-3.49", h / "project/ns-3.49")
    return h


def texts(h):
    r = subprocess.run([PY, "-I", str(HERE / "texts.py"), str(h / "texts.json")], env={**os.environ, "HOME": str(h), "PYTHONDONTWRITEBYTECODE": "1"},
                       capture_output=True, text=True, timeout=1500)
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-3000:])
    return json.loads((h / "texts.json").read_text())


print("R1  OFF: THE SAME AS MAIN")
hm, ht = home("main", MAIN), home("tree", "tree")
tm, tt = texts(hm), texts(ht)
strip = lambda v: {k: x for k, x in v.items() if k != "schema_full"}
off = {k: strip(v) for k, v in tt.items() if k.endswith("|records 0")}
mo = {k: strip(v) for k, v in tm.items()}
diff = [k for k in mo if mo[k] != off.get(k)]
say(set(mo) == set(off) and not diff, f"{len(mo)} texts ({len({k.split('|')[0] for k in mo})} briefs x arms and modes): {len(mo) - len(diff)} byte for byte main's (instructions, answer format, tools' lines)"
    + (f"; different: {diff[:4]}" if diff else ""))

print("R2  ON: ONE SENTENCE, OVER AND WHERE, THE RECORDS IN THE TOOLS' LINES")
sys.path.insert(0, str(TREE / "harness"))
src = (TREE / "harness/loop.py").read_text()
TEXT = "".join(json.loads(x) for x in re.findall(r'"(?:[^"\\]|\\.)*"', re.search(r'RECORDS_TEXT = \((.*?)\)\n', src, re.S).group(1)))
AFTER = "and level (the number time_above and the like compare with; null otherwise)."
on_keys = [k for k in tt if k.endswith("|records 1")]
bad, built = [], 0
for k in on_keys:
    a, b = tt[k[:-1] + "0"], tt[k]
    if "not_built" in a or "not_built" in b:
        if ("not_built" in a) != ("not_built" in b):
            bad.append((k, "built one way only", a.get("not_built"), b.get("not_built")))
        continue
    built += 1
    items = [x["properties"]["measurements"]["items"] for x in b["schema_full"]["properties"]["experiment"]["anyOf"] if "measurements" in x.get("properties", {})]
    ok_schema = items and all({"over", "where"} <= set(i["properties"]) and {"over", "where"} <= set(i["required"]) and "sum" in i["properties"]["stat"]["enum"] for i in items)
    if not (a["system"].count(AFTER) == 1 and b["system"] == a["system"].replace(AFTER, AFTER + TEXT) and ok_schema and b["tools"] != a["tools"]):
        bad.append((k, "not as expected"))
say(on_keys and not bad, f"{built} RDMA texts built on ({len(on_keys) - built} not built either way): the sentence once after the measurement's fields, over and where in the answer format, the records in the tools' lines"
    + (f"; wrong: {bad[:3]}" if bad else ""))
say(not [k for k in on_keys if not tt[k].get("rdma", True)], "the switch is built for RDMA briefs only (the loop refuses the others: R4)")

print("R3  SIZES")
k = "long-cable-compare-3|supervised|rival 0|ideas 1|look-for 1|records "
n0, n1 = len(tt[k + "0"]["system"]), len(tt[k + "1"]["system"])
say(n1 - n0 == len(TEXT) and n1 <= 10500, f"long-cable-compare-3 (no rival, ideas on, look-for on): instructions {n0:,} off, {n1:,} on (+{n1 - n0}); the limit is 10,500")
print(f"       its tools' lines (in the BRIEF part of every request, not in the instructions): {tt[k + '0']['tools_len']:,} characters off, {tt[k + '1']['tools_len']:,} on")
over = [(kk, len(tt[kk]["system"])) for kk in on_keys if "system" in tt[kk] and len(tt[kk]["system"]) > 10500 and len(tt[kk[:-1] + "0"]["system"]) <= 10500]
print(f"       RDMA texts over 10,500 only with the switch: {len(over)}" + (f" ({', '.join(f'{x.split(chr(124))[0]} {x.split(chr(124))[2]} {x.split(chr(124))[3]} {x.split(chr(124))[4]}: {n:,}' for x, n in over[:4])})" if over else ""))

print("R4  START")
h4 = home("start", "tree")
env4 = {**os.environ, "HOME": str(h4), "PYTHONDONTWRITEBYTECODE": "1"}
loop_py = h4 / "project/harness/loop.py"
r = subprocess.run([PY, str(loop_py), "--session", "x1", "--brief", "two-hosts-open", "--records", "on"], cwd=h4 / "project/harness", env=env4, capture_output=True, text=True, timeout=300)
say(r.returncode != 0 and "--records on is for an RDMA network only" in r.stderr and not (h4 / "project/sessions/x1").exists(),
    f"a two-hosts brief with --records on: refused, no folder left ({r.stderr.strip().splitlines()[-1][:110] if r.stderr.strip() else r.returncode})")
shutil.copytree(REAL / "sessions/s084", h4 / "project/sessions/s084", ignore=shutil.ignore_patterns("runs"))
(h4 / "project/sessions/s084/runs").mkdir()
r = subprocess.run([PY, str(loop_py), "--session", "s084", "--brief", "long-cable-compare-3", "--records", "on"], cwd=h4 / "project/harness", env=env4, capture_output=True, text=True, timeout=300)
say(r.returncode != 0 and "works without the records of every simulation, so --records on does not apply to it" in r.stderr,
    f"s084 (a copy) continued with --records on: refused ({r.stderr.strip().splitlines()[-1][:110] if r.stderr.strip() else r.returncode})")
say('**({"records": True} if records_on else {})' in src, "session.json's flags get records true when on (the line that writes the flags)")

print("R5  THE SERVER")
probe = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import control
class P:
    pid = 1
    def poll(self): return 0
got = []
control.subprocess.Popen = lambda cmd, **k: (got.append(cmd), P())[1]
out = {}
for name, body in (("on", {"brief": "long-cable-compare-3", "arm": "supervised", "records": True}), ("left out", {"brief": "long-cable-compare-3", "arm": "supervised"}),
                   ("not a boolean", {"brief": "long-cable-compare-3", "arm": "supervised", "records": "on"}),
                   ("continued", {"brief": "long-cable-compare-3", "arm": "supervised", "records": True, "session": "s084"})):
    got.clear()
    try:
        control.start_session(body, who="test")
        out[name] = {"cmd": got[0] if got else None}
    except control.Refused as e:
        out[name] = {"refused": [e.args[0], str(e.args[1])[:160]] if len(e.args) > 1 else str(e)}
    control.STARTED.clear(); control.SESSION.clear()
print(json.dumps(out))
'''
h5 = home("server", "tree")
shutil.copytree(REAL / "sessions/s084", h5 / "project/sessions/s084", ignore=shutil.ignore_patterns("runs"))
r = subprocess.run([PY, "-I", "-c", probe, str(h5 / "project/harness")], cwd=h5 / "project/harness", env={**os.environ, "HOME": str(h5), "PYTHONDONTWRITEBYTECODE": "1"},
                   capture_output=True, text=True, timeout=120)
try:
    o = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    print(r.stdout[-1500:], r.stderr[-2500:])
    o = {}
cmd = lambda n: " ".join((o.get(n) or {}).get("cmd") or [])
say("--records on" in cmd("on"), f"records true: the loop is started with --records on ({cmd('on')[-80:]!r})")
say(bool(cmd("left out")) and "--records" not in cmd("left out"), "records left out: no --records")
say("refused" in o.get("not a boolean", {}), f"records \"on\" (not true/false): refused ({o.get('not a boolean')})")
say(bool(cmd("continued")) and "--records" not in cmd("continued"), "a continued session (s084): no --records sent, it keeps its own")

print("R6  THE TOOLS ON STORED RUNS")
h6 = home("tools", "tree")
shutil.copytree(REAL / "sessions/s084", h6 / "project/sessions/s084", ignore=shutil.ignore_patterns("drafts.jsonl", "flowmon.xml"))
P3 = Path(os.environ.get("PROOF_OUT", "/tmp/claude-406613322/s/737694898066/scratchpad/ab_proof")) / "s084_r001_P3"
r001 = h6 / "project/sessions/s084/runs/r001"
if (P3 / "probe.csv").is_file():   # the picture's 1 ms record as the program writes it with each switch port's columns (program_proof.py's P3 of s084/r001)
    shutil.copy(P3 / "probe.csv", r001 / "picture_probe.csv")
    shutil.copy(P3 / "probe.json", r001 / "picture_probe.json")
    (r001 / "probe.csv").unlink(); (r001 / "probe.json").unlink()
probe6 = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import tools, records, rdma
tools.open_session("s084")
off = {"series": tools.TOOLS["series"] is tools.series, "measure": tools.TOOLS["measure"] is tools.measure}
records.ON["on"] = True
T = tools.TOOLS_RECORDS
J = lambda s: json.loads(s) if isinstance(s, str) and s.startswith("{") else s
out = {"off": off,
       "fr": T["series"]("r001", record="flow_rate", columns="flow0_gbps,flow4_gbps", t_from=0.1, t_to=0.105),
       "fl": T["series"]("r001", record="flows", columns="flow,class,share", where="class=local"),
       "po": T["series"]("r001", record="ports", columns="port,kind,headroom_needed_kb", where="kind=up_long; leaf=L0"),
       "sum": J(T["measure"]("r001", "flow0_gbps + flow1_gbps + flow2_gbps + flow3_gbps + flow4_gbps + flow5_gbps + flow6_gbps + flow7_gbps + flow8_gbps + flow9_gbps + flow10_gbps + flow11_gbps + flow12_gbps + flow13_gbps + flow14_gbps + flow15_gbps - goodput_gbps", "max")),
       "share": J(T["measure"]("r001", "flow4_gbps / goodput_gbps", "mean")),
       "min": J(T["measure"]("r001", "share", "min", over="flows")),
       "maxp": J(T["measure"]("r001", "headroom_needed_kb - headroom_kb", "max", over="ports", where="kind=up_long,down_long")),
       "old": T["measure"]("r001", "goodput_gbps", "mean") == tools.measure("r001", "goodput_gbps", "mean"),
       "mix": T["measure"]("r005", "up_long_qmax_kb + goodput_gbps", "max"),
       "tfrom": T["measure"]("r001", "share", "min", t_from=0.1, over="flows"),
       "badkey": T["measure"]("r001", "share", "min", over="flows", where="port=L0"),
       "badstat": T["measure"]("r001", "share", "slope", over="flows"),
       "metrics": json.loads(open(tools._dir("r001") / "metrics.json").read())}
records.ON["on"] = False
out["kept_off"] = tools._kept_probe(tools._dir("r001"), "r001", 0.005)
records.ON["on"] = True
out["kept_on"] = J(tools.probe("r001", 0.005))
print(json.dumps(out))
'''
r = subprocess.run([PY, "-I", "-c", probe6, str(h6 / "project/harness")], cwd=h6 / "project/harness", env={**os.environ, "HOME": str(h6), "PYTHONDONTWRITEBYTECODE": "1"},
                   capture_output=True, text=True, timeout=300)
try:
    o = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    print(r.stdout[-1500:], r.stderr[-2500:])
    o = {}
say(o.get("off") == {"series": True, "measure": True}, "the switch off: series and measure are main's own functions (TOOLS unchanged)")
say(str(o.get("fr", "")).startswith("t,flow0_gbps,flow4_gbps\n0.101,") and len(str(o.get("fr")).splitlines()) == 6, f"series(record=flow_rate): rows at the series' times ({str(o.get('fr'))[:70]!r})")
say(str(o.get("fl", "")).startswith("flow,class,share\n") and all(",local," in l for l in str(o.get("fl")).splitlines()[1:]) and len(str(o.get("fl")).splitlines()) == 9, "series(record=flows, where=class=local): 8 rows, each local")
say(str(o.get("po", "")).startswith("port,kind,headroom_needed_kb\nL0_S") and len(str(o.get("po")).splitlines()) == 3, f"series(record=ports, where=kind=up_long; leaf=L0): 2 rows ({str(o.get('po'))[29:70]!r})")
say(isinstance(o.get("sum"), dict) and abs(o["sum"]["value"]) <= 0.01, f"measure over the time: the 16 flows' rates minus goodput_gbps, at most {(o.get('sum') or {}).get('value')} (the series and flow_rate combined)")
m = o.get("metrics") or {}
say(isinstance(o.get("min"), dict) and abs(o["min"]["value"] - m.get("slowest_flow_frac", -1)) < 1e-5 and o["min"].get("which", "").startswith("flow"),
    f"min of share over the flows = slowest_flow_frac {m.get('slowest_flow_frac')}, and says which: {(o.get('min') or {}).get('which')}")
say(isinstance(o.get("maxp"), dict) and o["maxp"]["items"] == 16 and "port to a spine" in o["maxp"].get("which", "") or "spine's port" in (o.get("maxp") or {}).get("which", ""),
    f"max over the ports where kind=up_long,down_long: 16 ports, {(o.get('maxp') or {}).get('value')} at {(o.get('maxp') or {}).get('which')}")
say(o.get("old") is True, "a measurement of the series alone: the same answer as main's measure")
say(str(o.get("mix", "")).startswith("error: arithmetic across records needs rows at the same times"), f"the probe (5 ms in r005) with the series: refused ({str(o.get('mix'))[:100]!r})")
say(str(o.get("tfrom", "")).startswith("error: over the flows"), "over the flows with t_from: refused")
say(str(o.get("badkey", "")).startswith("error: where:"), "a filter key the flows do not have: refused")
say(str(o.get("badstat", "")).startswith("error: over the flows, stat is one of"), "slope over the flows: refused")
k = o.get("kept_on") if isinstance(o.get("kept_on"), dict) else {}
say(o.get("kept_off") is None and k.get("every_s") == 0.001 and len(k.get("ports") or []) == 48 and len(json.dumps(k)) < 6000,
    f"probe(r001, 0.005) with the picture's 1 ms record kept (with the ports): off, no record taken (it runs again, as main); on, answered from it at its own step "
    f"{k.get('every_s')} s without running, the 48 ports named, {len(json.dumps(k)):,} characters")

print("R7  AN EXPERIMENT'S MEASUREMENTS")
probe7 = r'''
import json, sys
sys.path.insert(0, sys.argv[1]); sys.argv = sys.argv[:1]
import loop, tools, records, rdma
b = {**tools.load_brief("long-cable-compare-3"), **tools.MANIFEST}
b["outputs"] = rdma.outputs(b); b["tools"] = rdma.tools_told(b["tools"])
M = lambda **k: {"name": "m1", "of": "share", "stat": "min", "t_from": None, "t_to": None, "level": None, **k}
ex = lambda *ms: {"runs": [{"label": "a", "params": {}}], "measurements": list(ms)}
off = loop.measurement_problem(ex(M(over="flows", where=None)), b)
records.ON["on"] = True
out = {"off": off,
       "flows": loop.measurement_problem(ex(M(over="flows", where="class=cross_site")), b),
       "ports": loop.measurement_problem(ex(M(of="paused_frac", stat="max", over="ports", where="kind=up_long")), b),
       "time": loop.measurement_problem(ex(M(of="flow3_gbps / goodput_gbps", stat="p05", over="time", where=None)), b),
       "probe": loop.measurement_problem(ex(M(of="up_long_qmax_kb", stat="max", over="time", where=None)), b),
       "port_col": loop.measurement_problem(ex(M(of="L0_S2_qmax_kb", stat="max", over="time", where=None)), b),
       "mixed": loop.measurement_problem(ex(M(of="up_long_qmax_kb + goodput_gbps", stat="max", over="time", where=None)), b),
       "level": loop.measurement_problem(ex(M(over="flows", where=None, level=3)), b),
       "where_time": loop.measurement_problem(ex(M(of="goodput_gbps", stat="mean", over="time", where="kind=up_long")), b),
       "sum_time": loop.measurement_problem(ex(M(of="goodput_gbps", stat="sum", over="time", where=None)), b),
       "needs": [loop.needs_probe([M(over="flows")], b), loop.needs_probe([M(of="flow3_gbps", stat="mean", over="time")], b), loop.needs_probe([M(of="up_long_qmax_kb", stat="max", over="time")], b)]}
records.ON["on"] = False
out["needs_off"] = loop.needs_probe([M(over="flows")], b)
print(json.dumps(out))
'''
h7 = home("valid", "tree")
r = subprocess.run([PY, "-I", "-c", probe7, str(h7 / "project/harness")], cwd=h7 / "project/harness", env={**os.environ, "HOME": str(h7), "PYTHONDONTWRITEBYTECODE": "1"},
                   capture_output=True, text=True, timeout=300)
try:
    o = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    print(r.stdout[-1500:], r.stderr[-2500:])
    o = {}
say(str(o.get("off", "")).startswith("measurement m1: of must be a column a simulation records"), f"the switch off: over and where are not read (the answer format has neither): share is refused as before ({str(o.get('off'))[:70]!r})")
say(o.get("flows") is None and o.get("ports") is None and o.get("time") is None and o.get("probe") is None and o.get("port_col") is None,
    "accepted: min of share over the cross-site flows; max of paused_frac over the long uplinks; p05 of a flow's rate over goodput; the probe's kind and port columns")
say(str(o.get("mixed", "")).find("arithmetic needs rows at the same times") > 0, f"the probe's column with the series': refused ({str(o.get('mixed'))[:90]!r})")
say(all(o.get(k) for k in ("level", "where_time", "sum_time")), f"refused: level over the flows; where over the time; sum over the time ({[str(o.get(k))[:40] for k in ('level', 'where_time', 'sum_time')]})")
say(o.get("needs") == [False, False, True] and o.get("needs_off") is True, f"the probe is run for an experiment only when a measurement reads it ({o.get('needs')}); off: for any ({o.get('needs_off')})")

print(f"\n{'PASS' if not FAILED else 'FAIL'}: {len(FAILED)} failed" + (f": {FAILED}" if FAILED else ""))
sys.exit(1 if FAILED else 0)
