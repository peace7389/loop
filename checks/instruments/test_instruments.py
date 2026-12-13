"""The instrument (2026-12-13, the operator's decision and standing order; plans/2026-12-13-instruments-design.md; loop.py --instruments,
control.py instruments). The supervisor is a stand-in here (no model is asked); N6 builds and runs one hand-written instrument on a stored
simulation under the sandbox (about 5 minutes); everything else reads stored runs.
    python3 -I test_instruments.py SCRATCH_DIR [BASE_COMMIT]   (BASE_COMMIT: the branch records, 1ddd215, which this one starts from)
N1  off: on every brief, in every arm and mode, with and without --records, the instructions, the answer format and the tools' lines are
    byte for byte the base's
N2  on (RDMA briefs, --records on, the arm supervised): the instructions are those with records plus INSTRUMENT_TEXT once after the
    records' sentence; the answer format is records' plus the field instrument (last, required) and the measurements' of naming I<k>_<column>;
    the tools' lines are records' plus the instrument's line; sizes for long-cable-compare-3 as the next session starts
N3  start: --instruments on without --records, or in the arm hypotheses, is refused and leaves no folder; session.json's flags get instruments
N4  the server: instruments true sends --instruments on; left out, nothing; "on" refused; a continued session never gets it
N5  a kept record (I1.csv, I1.json in a run's folder): series(record=I1) and measure over the ports, the flows and the time with I<k>_<column>,
    alone and with the run's own columns; the run's own files still compare as before (same_files leaves the kept record out)
N6  the step: an instrument refused by the text check, by the supervisor, for a run that does not exist, by the compiler; one approved and
    proved on a stored simulation (built, run under the sandbox, files as stored, known number, kept); the ledger records and the reading
N7  a test's measurement that names I1_<column>: the validator accepts a proved instrument's columns only; the harness proves it on the test's
    simulations that lack its record (a stand-in proof) and says so in a note
N8  the ledger as the agents read it: the newest instrument's code in full, an older one by its length; the supervisor's line"""
import json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREE = HERE.parent.parent
REAL = Path("/home/chunguck.kim/project")
PY = "/home/chunguck.kim/miniforge3/bin/python3"
SCR = Path(sys.argv[1]).resolve()
BASE = sys.argv[2] if len(sys.argv) > 2 else "1ddd215"
BIN = Path(os.environ.get("INSTR_BIN", "/tmp/claude-406613322/s/737694898066/scratchpad/wt_ns3in/build/scratch/longcable/ns3.43-longcable-optimized"))
LIB = Path(os.environ.get("INSTR_LIB", "/tmp/claude-406613322/s/737694898066/scratchpad/wt_ns3in/build/lib"))
assert "scratch" in str(SCR)
shutil.rmtree(SCR, ignore_errors=True)
FAILED = []


def copy_run(src, dst):
    """A stored run copied for a check, as if it had run in its new folder: summary.json and run_info.txt name their folder, which the
    comparison of a run's files leaves out only for the folder the file is in (tools._comparable)."""
    shutil.copytree(src, dst)
    for f in ("summary.json", "run_info.txt"):
        if (Path(dst) / f).is_file():
            (Path(dst) / f).write_text((Path(dst) / f).read_text().replace(str(Path(src).resolve()), str(Path(dst).resolve())))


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
                       capture_output=True, text=True, timeout=2400)
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-3000:])
    return json.loads((h / "texts.json").read_text())


print("N1  OFF: THE SAME AS THE BASE")
hb, ht = home("base", BASE), home("tree", "tree")
tb, tt = texts(hb), texts(ht)
strip = lambda v: {k: x for k, x in v.items() if k not in ("schema_full", "tools_full")}
off = {k: strip(v) for k, v in tt.items() if k.endswith("|instruments 0")}
bo = {k: strip(v) for k, v in tb.items()}
diff = [k for k in bo if bo[k] != off.get(k)]
nb = [k for k in bo if "not_built" in bo[k]]
say(set(bo) == set(off) and not diff,
    f"{len(bo)} texts ({len({k.split('|')[0] for k in bo})} briefs x arms and modes, records off and on): {len(bo) - len(diff)} byte for byte the base's"
    + (f" ({len(nb)} of them a brief neither harness can build, with the same refusal: {sorted({k.split('|')[0] for k in nb})})" if nb else "") + (f"; different: {diff[:4]}" if diff else ""))

print("N2  ON: ONE SENTENCE, THE FIELD, THE TOOL'S LINE")
sys.path.insert(0, str(TREE / "harness"))
src = (TREE / "harness/loop.py").read_text()
TEXT = json.loads(re.search(r'^INSTRUMENT_TEXT = ("(?:[^"\\]|\\.)*")', src, re.M).group(1))
on = [k for k in tt if k.endswith("|instruments 1") and "not_built" not in tt[k[:-1] + "0"]]   # a brief the harness cannot build at all is left out (N1)
bad = []
for k in on:
    a, b = tt[k[:-1] + "0"], tt[k]
    if "not_built" in b or "not_built" in a:
        bad.append(f"{k}: not built")
        continue
    if b["system"].count(TEXT) != 1 or b["system"].replace(TEXT, "", 1) != a["system"]:
        bad.append(f"{k}: instructions")
    sa, sb = a["schema_full"], b["schema_full"]
    if list(sb["properties"])[-1] != "instrument" or sb["required"][-1] != "instrument" or {x: y for x, y in sb["properties"].items() if x not in ("instrument", "experiment")} != {x: y for x, y in sa["properties"].items() if x != "experiment"}:
        bad.append(f"{k}: answer format")
    ta, tb2 = a["tools_full"], b["tools_full"]
    if list(tb2) != list(ta) + ["instrument"] or {x: tb2[x] for x in ta} != ta:
        bad.append(f"{k}: tools' lines")
say(on and not bad, f"{len(on)} texts with the switch on (RDMA briefs, records on, supervised): instructions = records' + one sentence; answer format = records' + instrument "
    f"(last, required); tools' lines = records' + the instrument's line" + (f"; wrong: {bad[:4]}" if bad else ""))
k3 = "long-cable-compare-3|supervised|rival 0|ideas 1|look-for 1|records 1|instruments "
if k3 + "1" in tt:
    a, b = tt[k3 + "0"], tt[k3 + "1"]
    ex = json.dumps(b["schema_full"]["properties"]["experiment"])
    say("I<k>_<column>" in ex, "a measurement's of says an instrument's columns may stand in it")
    print(f"      long-cable-compare-3 (no rival, ideas, look-for, records): instructions {len(a['system']):,} -> {len(b['system']):,} characters (limit 10,500); "
          f"tools' lines {a['tools_len']:,} -> {b['tools_len']:,}; answer format {len(json.dumps(a['schema_full'])):,} -> {len(json.dumps(b['schema_full'])):,}")
    say(len(b["system"]) <= 10500, "the instructions stay within 10,500 characters")
over = [k for k in on if len(tt[k]["system"]) > 10500]
print(f"      with the switch on, {len(over)} of {len(on)} texts are over 10,500 characters" + (f" (all with a rival: {all('|rival 1|' in k for k in over)})" if over else ""))

print("N3  START")
h3 = home("start", "tree")
env3 = {**os.environ, "HOME": str(h3), "PYTHONDONTWRITEBYTECODE": "1"}
r = subprocess.run([PY, str(h3 / "project/harness/loop.py"), "--brief", "long-cable-compare-3", "--arm", "supervised", "--instruments", "on", "--budget", "1"],
                   env=env3, capture_output=True, text=True, timeout=300, cwd=h3 / "project/harness")
say(r.returncode != 0 and "--instruments on needs --records on" in r.stderr and not any((h3 / "project/sessions").iterdir()), "--instruments on without --records: refused, no folder left")
r = subprocess.run([PY, str(h3 / "project/harness/loop.py"), "--brief", "long-cable-compare-3", "--arm", "hypotheses", "--records", "on", "--instruments", "on", "--budget", "1"],
                   env=env3, capture_output=True, text=True, timeout=300, cwd=h3 / "project/harness")
say(r.returncode != 0 and "--instruments on needs" in r.stderr and not any((h3 / "project/sessions").iterdir()), "--instruments on in the arm hypotheses: refused, no folder left")
flags_line = next(l for l in src.splitlines() if '"flags": {"budget": a.budget' in l)
say('**({"instruments": True} if instruments_on else {})' in flags_line, "session.json's flags get instruments when it is on (the flags line)")

print("N4  THE SERVER")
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
base = {"brief": "long-cable-compare-3", "arm": "supervised", "records": True}
for name, body in (("on", {**base, "instruments": True}), ("left out", base), ("not a boolean", {**base, "instruments": "on"}),
                   ("continued", {**base, "instruments": True, "session": "s084"})):
    got.clear()
    try:
        control.start_session(body, who="test")
        out[name] = {"cmd": got[0] if got else None}
    except control.Refused as e:
        out[name] = {"refused": [e.args[0], str(e.args[1])[:160]] if len(e.args) > 1 else str(e)}
    control.STARTED.clear(); control.SESSION.clear()
print(json.dumps(out))
'''
h4 = home("server", "tree")
shutil.copytree(REAL / "sessions/s084", h4 / "project/sessions/s084", ignore=shutil.ignore_patterns("runs"))
r = subprocess.run([PY, "-I", "-c", probe, str(h4 / "project/harness")], cwd=h4 / "project/harness", env={**os.environ, "HOME": str(h4), "PYTHONDONTWRITEBYTECODE": "1"},
                   capture_output=True, text=True, timeout=120)
try:
    o = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    print(r.stdout[-1500:], r.stderr[-2500:])
    o = {}
cmd = lambda k: " ".join((o.get(k) or {}).get("cmd") or [])
say("--instruments on" in cmd("on") and "--records on" in cmd("on"), "instruments true: --instruments on (with --records on)")
say(cmd("left out") and "--instruments" not in cmd("left out"), "left out: no --instruments")
say("refused" in (o.get("not a boolean") or {}), "\"on\" instead of true: refused " + str((o.get("not a boolean") or {}).get("refused"))[:100])
say(cmd("continued") and "--instruments" not in cmd("continued"), "a continued session never gets it")

print("N5  A KEPT RECORD, READ BY SERIES AND MEASURE")
import instruments, records, tools  # noqa: E402
P = Path("/tmp/claude-406613322/s/737694898066/scratchpad/instr_proof/scratch")
T5 = SCR / "n5/sessions/sX"
(T5 / "runs").mkdir(parents=True)
copy_run(REAL / "sessions/s085/runs/r001", T5 / "runs/r001")
(T5 / "runs/index.json").write_text(next(l for l in (REAL / "sessions/s085/runs/index.json").read_text().splitlines() if '"id": "r001"' in l) + "\n")
d5 = T5 / "runs/r001"
for k, n in ((1, "ports"), (2, "flows"), (3, "time")):
    instruments.keep(P / f"P2_{n}_s085_r001", d5, f"I{k}", {"says": n})
tools.SESSION, tools.INSTRUMENTS["on"] = T5, True
tools.BRIEF = {**tools.load_brief("long-cable-compare-3"), **tools.MANIFEST}
plain = SCR / "n5/plain"
shutil.copytree(REAL / "sessions/s085/runs/r001", plain)
say(tools.same_files(d5, d5) and set(p.name for p in d5.iterdir()) - set(p.name for p in plain.iterdir()) == {"I1.csv", "I1.json", "I2.csv", "I2.json", "I3.csv", "I3.json"}
    and all(tools._listener_record(f"I{k}.{x}") for k in (1, 2, 3) for x in ("csv", "json")), "the kept records are left out of the comparison of a run's files")
pr = json.loads(tools.measure_r("r001", "I1_pauses", "sum", over="ports"))
say(pr["value"] == 3.0 and pr["items"] == 64, f"measure I1_pauses sum over the ports = {pr['value']} (ports.csv: 3 pauses)")
mx = json.loads(tools.measure_r("r001", "I1_pauses - pauses", "max", over="ports"))
mn = json.loads(tools.measure_r("r001", "I1_pauses - pauses", "min", over="ports"))
say(mx["value"] == 0 and mn["value"] == 0, "I1_pauses - pauses over the ports: 0 everywhere (arithmetic with the record's own column)")
fl = json.loads(tools.measure_r("r001", "I2_pkts_sent - pkts_sent", "max", over="flows", where="class=cross_site"))
say(fl["value"] == 0 and fl["items"] == 8, f"I2_pkts_sent - pkts_sent over the cross-site flows: {fl['value']} over {fl['items']} flows")
col = records.instrument_record(d5, "I3")[1][1]
tm = json.loads(tools.measure_r("r001", f"I3_{col}", "max"))
say("value" in tm and "instrument I3" in tm["note"], f"measure over the time of I3_{col}: {tm.get('value')} ({tm.get('samples')} rows)")
mix = tools.measure_r("r001", f"I3_{col} + goodput_gbps", "mean")
say(mix.startswith("{") and "and the record of the instrument I3" in mix, "an instrument's column with the series' (same times): computed")
s1 = tools.series_r("r001", record="I1", columns="drops,pauses", where="kind=up_long")
say(s1.splitlines()[0] == "port,drops,pauses" and len(s1.splitlines()) == 9, "series(record=I1, where=kind=up_long): the 8 long uplinks")
say(tools.series_r("r001", record="I9").startswith("error: no record of I9 is kept for r001 (it keeps: I1, I2, I3)"), "series of an instrument the run lacks: refused, the kept ones named")
say("Instruments' records over the time kept for it: I3" in tools.measure_r("r001", "I9_x", "mean"), "measure of an unknown I<k>_ column: refused, the kept ones named")
tools.INSTRUMENTS["on"] = False

print("N6  THE STEP")
import loop  # noqa: E402
T6 = SCR / "n6/sessions/sY"
(T6 / "runs").mkdir(parents=True)
for rid in ("r001",):
    copy_run(REAL / "sessions/s085/runs" / rid, T6 / "runs" / rid)
(T6 / "runs/index.json").write_text(next(l for l in (REAL / "sessions/s085/runs/index.json").read_text().splitlines() if '"id": "r001"' in l) + "\n")
tools.SESSION = T6
loop.LEDGER = T6 / "ledger.jsonl"
loop.tools.SESSION = T6
brief = tools.BRIEF
seen_reviews = []
logged = []


def sup(answer):
    def ask(m, user, schema):
        seen_reviews.append(user)
        return answer
    return ask


GOOD = [l for l in (HERE / "program_proof.py").read_text().split('PORTS = """', 1)[1].split('"""', 1)[0].splitlines()]
GOOD = "\n".join(GOOD)
rep = {"of": "pauses", "stat": "sum", "where": None, "equals": {"record": "ports", "of": "pauses", "stat": "sum", "where": None}}
ledger = [{"id": "S1", "turn": 1, "type": "simulation", "by": "simulator", "parent": None, "body": {"label": "base", "run_id": "r001"}}]   # a simulation of the session, by its label
WRONG = 'void start() { columns("port,pauses"); }\nvoid end(double t) { for (int i = 0; i < ports(); ++i) row({double(i), 1.0}); }'
cases = [("text", {"says": "x", "code": "#include <cstdio>\nvoid start(){columns(\"t,a\");}", "every": None, "runs": ["r001"], "reproduces": None, "none_because": "none"}, sup({}), None),
         ("no run", {"says": "x", "code": GOOD, "every": None, "runs": ["r042"], "reproduces": None, "none_because": "none"}, sup({}), None),
         ("sent back", {"says": "each port's pauses", "code": GOOD, "every": None, "runs": ["r001_pauses"], "reproduces": rep, "none_because": None},
          sup({"only_reads": True, "measures_what_it_says": False, "because": "it counts drops, not pauses"}), None),
         ("build", {"says": "x", "code": "void start() { columns(\"port,a\"); row({1, 2}) }", "every": None, "runs": ["r001"], "reproduces": None, "none_because": "none"},
          sup({"only_reads": True, "measures_what_it_says": True, "because": "fine"}), None),
         ("proved", {"says": "each port's pauses, drops, most queued and data out", "code": GOOD, "every": None, "runs": ["BASE"], "reproduces": rep, "none_because": None},
          sup({"only_reads": True, "measures_what_it_says": True, "because": "it counts what it says"}), "real"),
         ("same name", {"says": "a 1 for every port, under the name pauses", "code": WRONG, "every": None, "runs": ["r001"], "reproduces": None, "none_because": "none"},
          sup({"only_reads": True, "measures_what_it_says": True, "because": "fine"}), "real")]
out = {}
for name, ins, ask, real in cases:
    prove = None if real else (lambda *a, **k: (_ for _ in ()).throw(AssertionError("no proof expected")) if name != "build" else instruments.prove(*a, **k))
    if name == "build":
        prove = lambda n, code, every, rp, dirs, same: instruments.prove(n, code, every, rp, dirs, same, bin_path=BIN, lib_dir=LIB)
    if real:
        prove = lambda n, code, every, rp, dirs, same: instruments.prove(n, code, every, rp, dirs, same, bin_path=BIN, lib_dir=LIB)
    tid = loop.instrument_step("m", brief, ledger, 3, None, ins, lambda *a: logged.append(a), ask_fn=ask, prove=prove)
    out[name] = next(r for r in ledger if r["id"] == tid)
said = {k: v["body"]["result"] for k, v in out.items()}
say(said["text"].startswith("I1 was refused before it was built: "), "refused by the text check (an include): " + said["text"][:120])
say(said["no run"].startswith("I2 was not run: r042 is not a simulation of this session already run (an instrument runs on stored simulations; to have it on a test's")
    and said["no run"].endswith("its simulations so far: r001 (base)"), "a run that does not exist: refused, the session's simulations named: " + said["no run"])
q3 = next(r for r in ledger if r["type"] == "request" and r["parent"] == "I3")
say(q3["body"]["args"]["runs"] == ["r001"], "a name that begins with a run id (r001_pauses) is that run: " + str(q3["body"]["args"]))
say(said["sent back"].startswith("I3 was sent back by the supervisor (G1) and was not built: it counts drops, not pauses"), "the supervisor's no: " + said["sent back"][:110])
say(said["build"].startswith("I4 did not build. The compiler said:") and "error" in said["build"], "a build error comes back: " + " ".join(said["build"].split())[:150])
say(said["proved"].startswith("I5 built, the supervisor's review G3: approved. Runs named by their label: BASE is r001.") and "byte for byte as stored" in said["proved"]
    and "reproduced" in said["proved"] and "its columns named as the run's own (pauses) equal them at every port. Kept." in said["proved"]
    and (T6 / "runs/r001/I5.csv").is_file(), "approved, built, run under the sandbox, the same files, the known number, the same-named column: kept\n      " + said["proved"].replace("\n", "\n      "))
say("its column pauses is named as the run's own pauses but differs from it" in said["same name"] and "Nothing kept" in said["same name"] and not (T6 / "runs/r001/I6.csv").is_file(),
    "a column named as the run's own that differs: thrown away: " + " ".join(said["same name"].split())[:200])
types = [r["type"] for r in ledger]
say([r["id"] for r in ledger if r["type"] == "instrument"] == ["I1", "I2", "I3", "I4", "I5", "I6"] and types.count("review") == 4 and types.count("request") == 6 and types.count("result") == 6,
    "the ledger: an instrument record each (I1..I6), its request and its result, a review for each that reached the supervisor (4)")
g = [r for r in ledger if r["type"] == "review"]
say(all(r["by"] == "supervisor" and r["body"]["gate"] == "instrument" for r in g) and g[0]["body"]["decision"] == "sent_back" and g[2]["body"]["decision"] == "approved"
    and len(logged) == 4 and all(x[1] == "instrument" for x in logged), "the reviews are the supervisor's, gate instrument, kept beside the ledger as its others (supervisor.jsonl)")
say(all("THE HEADER THE RESEARCHER WROTE AGAINST" in u and "ITS CODE:" in u and "BRIEF" not in u.split("THE HEADER")[0][-200:] for u in seen_reviews), "the supervisor was shown the header, the sentence and the code")
say(all(r["body"]["code"] == c[1]["code"] and r["body"]["says"] == c[1]["says"] for r, c in zip([r for r in ledger if r["type"] == "instrument"], cases)), "each instrument record keeps its code as written, its sentence and its known number")
n5 = records.instrument_record(T6 / "runs/r001", "I5")
say(n5 and n5[0] == "port" and len(n5[2]) == 64, "I5's record is kept in r001's folder: 64 ports")

print("N7  A TEST'S MEASUREMENT NAMES AN INSTRUMENT")
loop.INSTRUMENTS["on"] = True
loop.records.ON["on"] = True
m_ok = {"name": "m1", "of": "I5_pauses", "stat": "sum", "over": "ports", "where": None, "t_from": None, "t_to": None, "level": None}
m_bad = {**m_ok, "of": "I7_pauses"}
say(loop.records_problem(m_ok, "m1", brief) is None, "the validator accepts a proved instrument's column (I5_pauses over the ports)")
say("I7_pauses" in (loop.records_problem(m_bad, "m1", brief) or ""), "and refuses one of an instrument not proved: " + str(loop.records_problem(m_bad, "m1", brief))[:120])
copy_run(REAL / "sessions/s085/runs/r002", T6 / "runs/r002")
with (T6 / "runs/index.json").open("a") as f:
    f.write(next(l for l in (REAL / "sessions/s085/runs/index.json").read_text().splitlines() if '"id": "r002"' in l) + "\n")
called = []


def stand_in(n, code, every, rp, dirs, same):
    called.append((n, [d.name for d in dirs]))
    for d in dirs:
        shutil.copy(T6 / "runs/r001/I5.csv", d / "I5.csv")
        shutil.copy(T6 / "runs/r001/I5.json", d / "I5.json")
    return {"build": "ok", "runs": [{"run": d.name, "kept": True} for d in dirs]}


n0 = len(ledger)
loop.attach_instruments(ledger, 4, "X1", [m_ok], ["r001", "r002"], prove=stand_in)
note = [r for r in ledger[n0:] if r["type"] == "note"]
say(called == [("I5", ["r002"])] and note and "kept on r002" in note[0]["body"]["text"], "proved only where its record is lacking (r002), at once, and said in a note: " + (note[0]["body"]["text"][:120] if note else ""))
loop.attach_instruments(ledger, 4, "X1", [{**m_ok, "of": "I4_a"}], ["r001"], prove=stand_in)
say("I4 has no record proved" in ledger[-1]["body"]["text"], "an instrument never proved is not run: " + ledger[-1]["body"]["text"][:100])
loop.INSTRUMENTS["on"] = False
loop.records.ON["on"] = False

print("N8  THE LEDGER AS THE AGENTS READ IT")
loop.INSTRUMENTS["on"] = True
text = loop.render(ledger, supervised=True)
say("[I6] turn 3 instrument: says" in text and "its code:\n    " + WRONG.splitlines()[0] in text, "the newest instrument's code stands in full")
say(re.search(r"\[I1\] turn 3 instrument: .*its code: \d+ characters \(kept in the ledger\)", text) is not None, "an older one by its sentence and its length")
say(all(f"reading instrument" in text for _ in [0]) and "I5 built, the supervisor's review G3: approved." in text, "the outcome stands as a reading of the tool instrument")
say(loop.record_line(next(r for r in ledger if r["id"] == "I5"), ledger).startswith("[I5] turn 3 instrument: says"), "the supervisor's line for an instrument record")
loop.INSTRUMENTS["on"] = False

print("N9  THE RECORD'S SHAPE (prepared files, no run)")
d9 = SCR / "n9"
copy_run(REAL / "sessions/s085/runs/r001", d9)
def shaped(head, rows):
    (d9 / "instrument.json").write_text(json.dumps({"columns": len(head.split(",")), "events": ["start", "tick"], "cut": False}))
    (d9 / "instrument.csv").write_text(head + "\n" + "".join(",".join(str(v) for v in r) + "\n" for r in rows))
    return instruments.read_record(d9)
ok_t = shaped("t,a", [(0.001, 1), (0.002, 2), (0.003, 3)])
say(ok_t[0] is not None and len(ok_t[0]) == 3, "a record over the time with one row per time: read")
long_t = shaped("t,flow,a", [(0.001, 0, 1), (0.001, 1, 2), (0.002, 0, 3), (0.002, 1, 4)])
say(long_t[0] is None and long_t[1].startswith("its record has more than one row at the time 0.001 (its rows 1 and 2): a record over the time has one row per time"),
    "a record with two rows at one time (t, flow, ...): not read: " + str(long_t[1])[:130])
back_t = shaped("t,a", [(0.002, 1), (0.001, 2)])
say(back_t[0] is None and "more than one row at the time" in back_t[1], "a record whose time goes back: not read")
twice_p = shaped("port,a", [(0, 1), (3, 2), (3, 5)])
say(twice_p[0] is None and twice_p[1] == "its record has two rows for port 3: a record by port has one row for each port", "a port twice: not read: " + str(twice_p[1]))
far_f = shaped("flow,a", [(0, 1), (16, 2)])
say(far_f[0] is None and far_f[1] == "its record names flow 16, which the run does not have (flow 0 to 15)", "a flow the run does not have: not read: " + str(far_f[1]))
ok_p = shaped("port,a", [(0, 1), (63, 2)])
say(ok_p[0] is not None and ok_p[0][1]["port"] == loop.records.ports(d9)[63]["port"], "a record by port, one row each: read, its ports named")

print(f"\n{'PASS' if not FAILED else 'FAIL: ' + '; '.join(FAILED)}")
sys.exit(1 if FAILED else 0)
