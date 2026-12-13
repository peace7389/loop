"""One name, "idea" (--one-name; the operator, 2026-12-13): checks before any session.
    python3 -I test_one_name.py SCRATCH_DIR
N1  off: what a call sends and what it gives back are the very objects given (every stored request rebuilds as before: rebuilt_requests.sh)
N2  the next session's instructions as sent (long-cable-compare-3, every switch on, trimmed): no "guess", "whys" or "from_why" left; the
    definition once; the count; how many of each old word were renamed
N3  the answer formats: the researcher's (every switch on), a restated idea's, the batched first review's and every supervisor's renamed
    without a clash; an answer written under the new names comes back exactly as the harness's names would have it
N4  a scripted session (real ns-3, two-hosts-open-2, no rival, ideas, one name, trim, second look, readings, close rule, run start, all findings)
    whose model sees only what is sent: it runs to its report; no request or format sent has an old word; every answer fits the sent format;
    the ledger keeps the type why and the ids Y1, Y2; session.json's flags get one_name
N5  start and server: --one-name on without --ideas refused, no folder left; the server sends --one-name on with ideas, refuses it without them
    or as a non-boolean, never for a continued session
N6  the page: evidence_name.js's rules are the harness's (the same text in, the same text out, on every request of N4 and the instructions)"""
import json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREE = HERE.parent.parent
REAL = Path("/home/chunguck.kim/project")
PY = "/home/chunguck.kim/miniforge3/bin/python3"
SCR = Path(sys.argv[1]).resolve()
assert "scratch" in str(SCR) or "scr_" in str(SCR)
shutil.rmtree(SCR, ignore_errors=True)
SCR.mkdir(parents=True)
FAILED = []
OLD = re.compile(r"\b(guess|guesses|Guess|Guesses|GUESS|GUESSES|whys|WHYS|Whys|from_why)\b")


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:70])


def home(name):
    h = SCR / name
    (h / "project/sessions").mkdir(parents=True)
    (h / "project/checks/sessions").mkdir(parents=True)
    shutil.copytree(TREE / "harness", h / "project/harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
    shutil.copytree(REAL / "briefs", h / "project/briefs")
    os.symlink(REAL / "ns-3.49", h / "project/ns-3.49")
    return h


h0 = home("unit")
os.environ["HOME"] = str(h0)
sys.path.insert(0, str(h0 / "project/harness"))
sys.argv = sys.argv[:1]
import loop, tools, rdma, records  # noqa: E402

print("N1  OFF")
sysx, userx, schx = "s guess", "u whys", {"properties": {"whys": {}}}
got = loop.named_call(sysx, userx, schx)
say(got[0] is sysx and got[1] is userx and got[2] is schx and loop.named_back('{"ideas": 1}', schx) == '{"ideas": 1}' and not loop.is_sup(loop.named(loop.SUPERVISOR) + " "),
    "off: the call sends the very texts and format given, and gives the answer back untouched")


def next_instr():
    loop.COMP["on"], loop.COMP["rival"] = True, False
    for k in ("IDEAS", "LOOK_FOR", "SHOWN", "CLOSE_BY_IDEA", "RUN_START", "FINDINGS_ALL", "TEST_LOOK", "TRIM"):
        getattr(loop, k)["on"] = True
    brief = {**tools.load_brief("long-cable-compare-3"), **tools.MANIFEST}
    brief["outputs"] = rdma.outputs(brief); brief["tools"] = rdma.tools_told(brief["tools"])
    schema = loop.answer_format(json.loads((loop.Path(loop.__file__).parent / "schema.json").read_text()), brief)
    records.ON["on"] = True
    brief["tools"] = rdma.records_told(brief["tools"])
    return loop.built_texts(schema, (loop.Path(loop.__file__).parent / "prompt.txt").read_text(), brief, "supervised", True, False, rival=False)


print("N2  THE INSTRUCTIONS")
schema, system = next_instr()
loop.ONE_NAME["on"] = True
sent = loop.named(system)
left = sorted({m.group(0) for m in OLD.finditer(sent)})
say(not left and sent.count("an idea is your proposed cause for a result") == 1, f"no old word left ({left or 'none'}); the definition once")
say(len(sent) <= 10500 and loop.named(sent) == sent, f"{len(system):,} -> {len(sent):,} characters as sent; within 10,500; renaming again changes nothing")
counts = {}
for m in OLD.finditer(system):
    counts[m.group(0)] = counts.get(m.group(0), 0) + 1
print(f"     renamed in the instructions: {counts}")
sup_sent = loop.named(loop.SUPERVISOR)
say(not OLD.search(sup_sent) and loop.is_sup(sup_sent) and loop.is_sup(loop.SUPERVISOR), f"the supervisor's instructions: no old word left, still known as the supervisor's ({len(loop.SUPERVISOR):,} -> {len(sup_sent):,})")

print("N3  THE ANSWER FORMATS")
forms = {"the researcher's": schema, "a restated idea's": schema["properties"]["whys"]["items"], "the batched first review": loop.batch_schema(["NEW1", "NEW2"], ["H1"])}
forms.update({n: getattr(loop, n) for n in dir(loop) if n.endswith("_SCHEMA") or n.startswith("FINDINGS_SCHEMA") or n == "TEST_LOOK_SCHEMA"})
bad = []
for n, f in forms.items():
    try:
        s2 = loop.name_schema(f)
        if OLD.search(json.dumps(s2)):
            bad.append((n, sorted({m.group(0) for m in OLD.finditer(json.dumps(s2))})[:4]))
    except ValueError as e:
        bad.append((n, str(e)))
say(not bad, f"{len(forms)} formats renamed without a clash and without an old word left" + (f"; {bad}" if bad else ""))
ANS = {"observations": "read", "whys": [{"about": ["E0"], "result": "r", "guess": "g", "revises": None, "competes_with": None}],
       "hypotheses": [{"from_why": "Y1", "text": "t"}], "shown_by_reading": [{"guess": "Y1", "reading": "T1", "shows": "holds", "how": "h"}]}
s2 = loop.name_schema(schema)
fwd = {"observations": "observations", "whys": "ideas", "hypotheses": "hypotheses", "shown_by_reading": "shown_by_reading"}
new = {"observations": "read", "ideas": [{"about": ["E0"], "result": "r", "idea": "g", "revises": None, "competes_with": None}],
       "hypotheses": [{"from_idea": "Y1", "text": "t"}], "shown_by_reading": [{"idea": "Y1", "reading": "T1", "shows": "holds", "how": "h"}]}
props = s2["properties"]
fits = "ideas" in props and "idea" in props["ideas"]["items"]["properties"] and "from_idea" in props["hypotheses"]["items"]["properties"] and "whys" not in props
say(fits and json.loads(loop.named_back(json.dumps(new), schema)) == ANS, "an answer under the new names (ideas, idea, from_idea) comes back as whys, guess, from_why")
batch = {"ideas": [{"idea": "NEW1", "records_show": "x"}], "tests": [{"for": "H1"}]}
say(json.loads(loop.named_back(json.dumps(batch), loop.batch_schema(["NEW1"], ["H1"]))) == {"guesses": [{"guess": "NEW1", "records_show": "x"}], "tests": [{"for": "H1"}]},
    "the batched first review's ideas come back as guesses")
loop.ONE_NAME["on"] = False
for k in ("IDEAS", "LOOK_FOR", "SHOWN", "CLOSE_BY_IDEA", "RUN_START", "FINDINGS_ALL", "TEST_LOOK", "TRIM"):
    getattr(loop, k)["on"] = False
records.ON["on"] = False

print("N4  A SCRIPTED SESSION")
KN = dict(udpRate="2Gbps", queuePkts=100, tcpVariant="TcpCubic", duration=2)
d = lambda label, w: {"label": label, "params": {"weightUdp": w, **KN}}
def turn(**k): return {"observations": "read", "findings": [], "requests": [], "drop": [], "decisions": [], "report": None, "whys": [], "hypotheses": [], "experiment": None, "shown_by_reading": [], **k}
REPORT = {"goal": "the largest UDP goodput", "recommendation": {"weightUdp": 0.7, "udpRate": "2Gbps", "queuePkts": 100, "tcpVariant": "TcpCubic", "duration": 2},
          "limit": "the part of the link: C1 shows it", "explanation": "a larger part gives UDP more", "claims": [{"text": "UDP gets more with a larger part", "evidence": ["C1", "V1"]}],
          "open_questions": ["F1: why TCP gets less than its half", "H2: never tested"]}
ANS = [turn(findings=[{"about": ["E0"], "text": "TCP's goodput is far below the half it is given", "name": "TCP below its half"}],
            whys=[{"about": ["E0"], "result": "UDP gets about half of the link at the default part", "guess": "the scheduler gives each flow its part", "revises": None, "competes_with": None}],
            hypotheses=[{"from_why": "Y1", "text": "UDP goodput rises with its part"}],
            experiment={"kind": "test", "tests": ["H1"], "question": "", "runs": [d("a", 0.3), d("b", 0.7)], "measurements": [],
                        "decision_rules": [{"for": "H1", "decision_rule": "udp_goodput_bps@b > udp_goodput_bps@a"}]}),
       turn(decisions=[{"id": "F1", "action": "close", "refs": ["E0"], "reason": "E0 shows it"}],
            whys=[{"about": ["F1", "E0"], "result": "TCP gets far less than its half", "guess": "TCP backs off at the full queue while UDP does not", "revises": None, "competes_with": None}],
            hypotheses=[{"from_why": "Y2", "text": "UDP goodput at the part 0.7 is above 1 Gbps"}]),
       turn(decisions=[{"id": "F1", "action": "park", "refs": [], "reason": "the part first"}]),
       turn(report=REPORT), turn(report=REPORT)]
h4 = home("session")
f = SCR / "on1.answers.json"
f.write_text(json.dumps({"answers": ANS, "supervisor": {}}))
env = {**os.environ, "HOME": str(h4), "SCRIPTED_SET": json.dumps({"BATCH_FIRST": False}), "NR_UNEXPECTED": str(SCR / "on1.unexpected.jsonl"),
       "NAME_LEFT": str(SCR / "on1.left.jsonl"), "PYTHONDONTWRITEBYTECODE": "1"}
r = subprocess.run([PY, "-I", str(HERE / "scripted_name.py"), str(f), "--brief", "two-hosts-open-2", "--session", "on1", "--budget", "8", "--arm", "supervised",
                    "--no-rival", "on", "--ideas", "on", "--one-name", "on", "--trim", "on", "--test-look", "on", "--shown-by-reading", "on", "--close-by-idea", "on",
                    "--run-start", "on", "--findings-all", "on"], env=env, capture_output=True, text=True, timeout=3000)
S4 = h4 / "project/sessions/on1"
meta = json.loads((S4 / "session.json").read_text()) if (S4 / "session.json").is_file() else {}
led = [json.loads(l) for l in (S4 / "ledger.jsonl").read_text().splitlines() if l.strip()] if (S4 / "ledger.jsonl").is_file() else []
if "Traceback" in r.stderr or not led:
    print(r.stdout[-1500:], r.stderr[-3000:])
unexp = (SCR / "on1.unexpected.jsonl").read_text() if (SCR / "on1.unexpected.jsonl").is_file() else ""
lefts = [json.loads(l) for l in (SCR / "on1.left.jsonl").read_text().splitlines()] if (SCR / "on1.left.jsonl").is_file() else []
calls = [json.loads(l) for l in (S4 / "calls.jsonl").read_text().splitlines() if l.strip()] if (S4 / "calls.jsonl").is_file() else []
say(meta.get("how") == "done by the model" and meta.get("flags", {}).get("one_name") is True and not unexp,
    f"the session ran to its report (how: {meta.get('how')}; flags one_name {meta.get('flags', {}).get('one_name')}; unexpected: {unexp[:150] or 'none'})")
by = {}
for c in calls:
    by[c["agent"]] = by.get(c["agent"], 0) + 1
say(calls and not lefts, f"{len(calls)} requests sent ({by}): no old word in a text or format, every answer fits its format" + (f"; {lefts[:3]}" if lefts else ""))
whys = [x["id"] for x in led if x["type"] == "why"]
notes = [json.dumps(x["body"]) for x in led if x["type"] == "note" and x["turn"] == 2]
say(whys[:2] == ["Y1", "Y2"] and any("no idea" in n for n in notes), f"the ledger keeps the type why ({whys}); turn 2's refused close is noted in the one name")
say(sum("an idea is your proposed cause for a result" in (c.get("system") or "") for c in calls if c["agent"] == "researcher") >= 1, "the researcher's instructions as sent define it")

print("N5  START AND SERVER")
h5 = home("start")
rr = subprocess.run([PY, str(h5 / "project/harness/loop.py"), "--brief", "long-cable-compare-3", "--arm", "supervised", "--no-rival", "on", "--ideas", "off", "--one-name", "on",
                     "--budget", "1"], env={**os.environ, "HOME": str(h5), "PYTHONDONTWRITEBYTECODE": "1"}, capture_output=True, text=True, timeout=300, cwd=h5 / "project/harness")
say(rr.returncode != 0 and "--one-name on needs --ideas on" in rr.stderr and not any((h5 / "project/sessions").iterdir()), "--one-name on without --ideas: refused, no folder left")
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
base = {"brief": "long-cable-compare-3", "arm": "supervised", "no_rival": True, "ideas": True}
for name, body in (("on", {**base, "one_name": True}), ("left out", base), ("without ideas", {**base, "ideas": False, "one_name": True}),
                   ("not a boolean", {**base, "one_name": "on"}), ("continued", {**base, "one_name": True, "session": "s084"})):
    got.clear()
    try:
        control.start_session(body, who="test")
        out[name] = {"cmd": got[0] if got else None}
    except control.Refused as e:
        out[name] = {"refused": [e.args[0], str(e.args[1])[:160]] if len(e.args) > 1 else str(e)}
    control.STARTED.clear(); control.SESSION.clear()
print(json.dumps(out))
'''
shutil.copytree(REAL / "sessions/s084", h5 / "project/sessions/s084", ignore=shutil.ignore_patterns("runs", "calls.jsonl", "drafts.jsonl", "live_call.json"))
rp = subprocess.run([PY, "-I", "-c", probe, str(h5 / "project/harness")], cwd=h5 / "project/harness", env={**os.environ, "HOME": str(h5), "PYTHONDONTWRITEBYTECODE": "1"},
                    capture_output=True, text=True, timeout=120)
try:
    o = json.loads(rp.stdout.strip().splitlines()[-1])
except Exception:
    print(rp.stdout[-1500:], rp.stderr[-2500:])
    o = {}
cmd = lambda k: " ".join((o.get(k) or {}).get("cmd") or [])
ref = lambda k: (o.get(k) or {}).get("refused", [None])[0]
say("--one-name on" in cmd("on") and "--one-name" not in cmd("left out") and ref("without ideas") == 400 and ref("not a boolean") == 400
    and (o.get("continued") or {}).get("cmd") and "--one-name" not in cmd("continued"), "the server: on sends --one-name on; left out nothing; without ideas or \"on\" refused; a continued session never gets it")

print("N6  THE PAGE'S RULES")
texts = [system] + [c.get("user") or "" for c in calls] + [loop.SUPERVISOR]
texts = [t for t in texts if t]
(SCR / "texts.json").write_text(json.dumps(texts))
js = r'''
const fs = require('fs'); global.EV = {}; global.document = { readyState: 'loading', addEventListener() {}, getElementById() { return null; } };
eval(fs.readFileSync(process.argv[2], 'utf8'));
const texts = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
fs.writeFileSync(process.argv[4], JSON.stringify(texts.map(t => EV.named(t))));
'''
(SCR / "named.js").write_text(js)
rn = subprocess.run(["node", str(SCR / "named.js"), str(TREE / "viewer/evidence_name.js"), str(SCR / "texts.json"), str(SCR / "texts_js.json")], capture_output=True, text=True, timeout=120)
page = json.loads((SCR / "texts_js.json").read_text()) if (SCR / "texts_js.json").is_file() else []
loop.ONE_NAME["on"] = True
diff = [i for i, (t, p) in enumerate(zip(texts, page)) if loop.named(t) != p]
say(len(page) == len(texts) and not diff, f"the page renames {len(texts)} texts exactly as the harness does" + (f"; differ: {diff[:5]} {rn.stderr[-300:]}" if diff or len(page) != len(texts) else ""))

print(f"\n{'PASS' if not FAILED else 'FAIL: ' + '; '.join(FAILED)}")
sys.exit(1 if FAILED else 0)
