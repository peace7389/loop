"""The supervisor's look after each test, without rivals (2026-12-13, plans/2026-12-13-test-look.md): checks before any session.
    python3 -I test_test_look.py SCRATCH_DIR [BASE]      (BASE: the commit the branch starts from, default 1ddd215)
L1  off: on every brief, in every arm and mode, the instructions, the answer format and the tools' lines are the base's, byte for byte
L2  start: --test-look on without --no-rival on or without --ideas on is refused and leaves no folder; session.json's flags get test_look
L3  the server: test_look true with no_rival and ideas sends --test-look on; without them refused; "on" refused; left out nothing; a continued
    session never gets it
L4  the call (test_look), on s085's ledger to turn 8 (a stand-in supervisor): what it is shown (the idea, the hypothesis, its prediction, the
    simulations its rules name, the checks, the harness's ruling, the question in the operator's words); none for an inconclusive ruling or a
    hypothesis from no idea; an answer that is none of the three is refused
L5  the turn's step (look_rulings): a review each (gate test_look, parent the ruling), the log beside the ledger, a look that cannot be read
    leaves a note, none for the inconclusive ruling
L6  the ideas list: the answer beside each ruling; confirmed or failed only by a result that decides the whole idea (the latest such counts);
    the refutation every reader uses (guess_refutations) follows; switched off, the same ledger gives the standings as before
L7  the ledger as the agents read it: the look's line for the researcher and for the supervisor"""
import json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREE = HERE.parent.parent
REAL = Path("/home/chunguck.kim/project")
PY = "/home/chunguck.kim/miniforge3/bin/python3"
SCR = Path(sys.argv[1]).resolve()
BASE = sys.argv[2] if len(sys.argv) > 2 else "1ddd215"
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
    r = subprocess.run([PY, "-I", str(TREE / "checks/records/texts.py"), str(h / "texts.json")], env={**os.environ, "HOME": str(h), "PYTHONDONTWRITEBYTECODE": "1"},
                       capture_output=True, text=True, timeout=2400)
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-3000:])
    return json.loads((h / "texts.json").read_text())


print("L1  OFF: THE SAME AS THE BASE")
bo, off = texts(home("base", BASE)), texts(home("tree", "tree"))
diff = [k for k in bo if bo[k] != off.get(k)]
say(set(bo) == set(off) and not diff, f"{len(off)} texts (every brief, arm, rival or not, ideas, look-for, records) are the base's, byte for byte"
    + (f"; differ: {diff[:4]}" if diff else "") + f" ({sum(1 for v in off.values() if 'not_built' in v)} not built in both)")
src = (TREE / "harness/loop.py").read_text()

print("L2  START")
h2 = home("start", "tree")
env2 = {**os.environ, "HOME": str(h2), "PYTHONDONTWRITEBYTECODE": "1"}
for args, why in ((["--ideas", "on"], "without --no-rival"), (["--no-rival", "on"], "without --ideas")):
    r = subprocess.run([PY, str(h2 / "project/harness/loop.py"), "--brief", "long-cable-compare-3", "--arm", "supervised", *args, "--test-look", "on", "--budget", "1"],
                       env=env2, capture_output=True, text=True, timeout=300, cwd=h2 / "project/harness")
    say(r.returncode != 0 and "--test-look on needs --no-rival on" in r.stderr and not any((h2 / "project/sessions").iterdir()), f"--test-look on {why}: refused, no folder left")
flags_line = next(l for l in src.splitlines() if '"flags": {"budget": a.budget' in l)
say('**({"test_look": True} if test_look_on else {})' in flags_line, "session.json's flags get test_look when it is on (the flags line)")

print("L3  THE SERVER")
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
for name, body in (("on", {**base, "test_look": True}), ("left out", base), ("not a boolean", {**base, "test_look": "on"}),
                   ("without no_rival", {**base, "no_rival": False, "test_look": True}), ("without ideas", {**base, "ideas": False, "test_look": True}),
                   ("continued", {**base, "test_look": True, "session": "s084"})):
    got.clear()
    try:
        control.start_session(body, who="test")
        out[name] = {"cmd": got[0] if got else None}
    except control.Refused as e:
        out[name] = {"refused": [e.args[0], str(e.args[1])[:160]] if len(e.args) > 1 else str(e)}
    control.STARTED.clear(); control.SESSION.clear()
print(json.dumps(out))
'''
h3 = home("server", "tree")
shutil.copytree(REAL / "sessions/s084", h3 / "project/sessions/s084", ignore=shutil.ignore_patterns("runs"))
r = subprocess.run([PY, "-I", "-c", probe, str(h3 / "project/harness")], cwd=h3 / "project/harness", env={**os.environ, "HOME": str(h3), "PYTHONDONTWRITEBYTECODE": "1"},
                   capture_output=True, text=True, timeout=120)
try:
    o = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    print(r.stdout[-1500:], r.stderr[-2500:])
    o = {}
cmd = lambda k: " ".join((o.get(k) or {}).get("cmd") or [])
say("--test-look on" in cmd("on") and "--no-rival on" in cmd("on") and "--ideas on" in cmd("on"), "test_look true: --test-look on (with --no-rival on and --ideas on)")
say(cmd("left out") and "--test-look" not in cmd("left out"), "left out: no --test-look")
for k in ("not a boolean", "without no_rival", "without ideas"):
    say("refused" in (o.get(k) or {}), f"{k}: refused " + str((o.get(k) or {}).get("refused"))[:110])
say(cmd("continued") and "--test-look" not in cmd("continued"), "a continued session never gets it")

print("L4  THE CALL")
h4 = home("call", "tree")
S4 = h4 / "project/sessions/sX"
S4.mkdir()
os.symlink(REAL / "sessions/s085/runs", S4 / "runs")
LEDGER = [r for r in (json.loads(l) for l in (REAL / "sessions/s085/ledger.jsonl").read_text().splitlines() if l.strip()) if r["turn"] <= 8]
os.environ["HOME"] = str(h4)
sys.path.insert(0, str(h4 / "project/harness"))
sys.argv = sys.argv[:1]
import loop, tools  # noqa: E402
tools.SESSION = S4
loop.LEDGER = S4 / "ledger.jsonl"   # append() writes each record there too, as in a session
brief = {**tools.load_brief("long-cable-compare-3"), **tools.MANIFEST}
loop.IDEAS["on"], loop.TEST_LOOK["on"] = True, True
loop.COMP["on"], loop.COMP["rival"] = True, False   # the no-rival mode, as main() sets it for s085's flags
ANS = {"V1": ("only the prediction", ""), "V2": ("the whole idea", ""), "V3": ("the whole idea", ""), "V4": ("only a part of the idea", "the queue at the receivers' ports"),
       "V5": None, "V6": ("only the prediction", ""), "V7": ("the whole idea", "")}
shown = {}
def stand_in(model, user, schema, max_tokens=9000):
    vid = re.search(r"THE HARNESS HAS RULED ON ITS PREDICTION FROM ITS RULE: (V\d+) ", user).group(1)
    shown[vid] = (user, schema, max_tokens)
    a = ANS.get(vid)
    if a is None:
        return {"decides": "both", "part": "", "because": "x"}   # none of the three: refused
    return {"decides": a[0], "part": a[1], "because": f"the stand-in's reason for {vid}"}
got, u = loop.test_look("m", brief, LEDGER, "V3", ask_fn=stand_in)
y1 = next(r for r in LEDGER if r["id"] == "Y1")["body"]
h3r = next(r for r in LEDGER if r["id"] == "H3")["body"]
say(got == {"decides": "whole", "part": "", "because": "the stand-in's reason for V3"}, f"the answer as recorded: {got}")
q = "does this result decide the whole idea, only the prediction, or only a part of the idea (which part)?"
say(q in u, "the question in the operator's words")
say("THE IDEA Y1 (turn" in u and " ".join(y1["guess"].split()) in u and " ".join(y1["result"].split()) in u, "shown: the idea, in the researcher's words, and the result it explains")
say("THE HYPOTHESIS H3, from it: " + " ".join(h3r["text"].split()) in u and ("ITS PREDICTION: " in u) == bool(h3r.get("prediction")), "shown: the hypothesis and its prediction")
say("THE SIMULATIONS ITS RULES NAME, as measured:" in u and "THE HARNESS'S CHECKS (facts):" in u and "[C3]" in u and "V3 SUPPORTED (every rule held (C3))" in u,
    "shown: the simulations its rules name, the checks with their numbers, the harness's ruling")
say(u.startswith(loop._system_for_supervisor(brief)) and "THE TASK" not in u.upper()[:200], "the supervisor's system without the task, as its other calls")
say(shown["V3"][1] is loop.TEST_LOOK_SCHEMA and shown["V3"][1]["properties"]["decides"]["enum"] == ["the whole idea", "only the prediction", "only a part of the idea"],
    "its answer: decides (the three, in the operator's words), part, because")
say(loop.test_look("m", brief, LEDGER, "V8", ask_fn=stand_in) is None and "V8" not in shown, "none for the inconclusive ruling V8 (it decides nothing): no call")
noidea = [dict(r, body={**r["body"], "from_why": None}) if r["id"] == "H3" else r for r in LEDGER]
say(loop.test_look("m", brief, noidea, "V3", ask_fn=lambda *a, **k: 1 / 0) is None, "none for a hypothesis from no idea: no call")
try:
    loop.test_look("m", brief, LEDGER, "V5", ask_fn=stand_in)
    say(False, "an answer that is none of the three is refused")
except ValueError as e:
    say("none of the three" in str(e), f"an answer that is none of the three is refused: {e}")

print("L5  THE STEP IN A TURN")
L5 = [dict(r) for r in LEDGER]
logged = []
n0 = len(L5)
loop.look_rulings("m", brief, L5, 8, [r["id"] for r in L5 if r["type"] == "verdict" and r.get("by") == "harness"], lambda *a: logged.append(a), ask_fn=stand_in)
new = L5[n0:]
looks = [r for r in new if r["type"] == "review"]
say([r["parent"] for r in looks] == ["V1", "V2", "V3", "V4", "V6", "V7"] and all(r["by"] == "supervisor" and r["body"]["gate"] == "test_look" for r in looks),
    "a review by the supervisor for each ruling it could read (gate test_look, parent the ruling): " + ", ".join(f"{r['id']}<-{r['parent']}" for r in looks))
lk3 = next(r for r in looks if r["parent"] == "V3")["body"]
say(lk3 == {"gate": "test_look", "for": "H3", "verdict": "V3", "idea": "Y1", "decides": "whole", "part": "", "because": "the stand-in's reason for V3"}, f"its body: {lk3}")
lk4 = next(r for r in looks if r["parent"] == "V4")["body"]
say(lk4["decides"] == "part" and lk4["part"] == "the queue at the receivers' ports", "a part, with which part")
note = [r for r in new if r["type"] == "note"]
say(len(note) == 1 and note[0]["parent"] == "V5" and "could not be read" in note[0]["body"]["text"] and "decides nothing of the idea" in note[0]["body"]["text"],
    "a look that cannot be read: a note, and that ruling decides nothing of the idea: " + (note[0]["body"]["text"] if note else ""))
say(len(logged) == 6 and all(x[1] == "test_look" and x[0].startswith("G") for x in logged), "each look kept beside the ledger with what was shown (supervisor.jsonl)")
say(json.loads((S4 / "now.json").read_text())["step"] == "test_look", "the page's step: test_look")

print("L6  THE IDEAS LIST")
ideas = {i["id"]: i for i in loop.idea_list(L5)}
st = {k: ideas[k]["standing"] for k in ("Y1", "Y2", "Y4", "Y7", "Y9", "Y10", "Y12")}
say(st == {"Y1": "confirmed", "Y2": "given up", "Y4": "tested", "Y7": "given up", "Y9": "tested", "Y10": "tested", "Y12": "failed"},
    f"standings (Y2 and Y7 were revised in s085: given up comes first, as before): {st}")
say(ideas["Y1"]["says"] == "confirmed: H1 failed (V1: refuted; the supervisor: it decides only the prediction); H3 held (V3: supported; the supervisor: it decides the whole idea)",
    "Y1 (V1 refuted on the prediction only, then V3 supported on the whole idea): " + ideas["Y1"]["says"])
say(ideas["Y4"]["says"].startswith("tested: H5 held (V4: supported; the supervisor: it decides only a part of the idea (the queue at the receivers' ports))"), "a part, beside its ruling: " + ideas["Y4"]["says"][:150])
say("H7 failed (V5: refuted; the supervisor's look: none)" in ideas["Y7"]["says"], "a look that could not be read: " + ideas["Y7"]["says"])
say("H2 failed (V2: refuted; the supervisor: it decides the whole idea)" in ideas["Y2"]["says"], "a revised idea keeps its tests and looks in its line: " + ideas["Y2"]["says"][:140])
say("(V8: inconclusive)" in ideas["Y9"]["says"] and "the supervisor" not in ideas["Y9"]["says"], "an inconclusive ruling: no look beside it: " + ideas["Y9"]["says"][:120])
t3 = next(x for x in ideas["Y1"]["tests"] if x["hypothesis"] == "H3")
say(t3.get("decides") == "whole" and t3.get("look") == next(r["id"] for r in looks if r["parent"] == "V3"), f"each test carries the look (the report's b): {t3}")
ref = loop.guess_refutations(L5)
say(ref == {"Y12": "V7"}, f"failed only through a whole-idea look: {ref} (Y10: every hypothesis refuted, but only the prediction decided; Y2: refuted on the whole idea, but revised)")
later = L5 + [{"id": "V99", "turn": 9, "type": "verdict", "by": "harness", "parent": "H1", "body": {"for": "H1", "experiment": "X1", "result": "refuted", "because": "a rule failed (C1)", "checks": ["C1"], "follows": "pass"}},
              {"id": "G99", "turn": 9, "type": "review", "by": "supervisor", "parent": "V99", "body": {"gate": "test_look", "for": "H1", "verdict": "V99", "idea": "Y1", "decides": "whole", "part": "", "because": "x"}}]
say(loop.idea_decided(later)["Y1"] == ("V99", "failed") and next(i for i in loop.idea_list(later) if i["id"] == "Y1")["standing"] == "failed",
    "the latest whole-idea ruling counts: a later refutation on the whole idea turns Y1 from confirmed to failed")
blk = loop.ideas_block(L5)
say(blk.startswith("IDEAS (your guesses of why, each with its standing: not tested; tested (each ruling with the supervisor's answer") and "[Y1] confirmed: H1 failed" in blk,
    "the list at the top of every turn: its header says the standings; " + blk.splitlines()[1][:120])
rep = loop.ideas_in_report({"claims": []}, L5)
say(next(i for i in rep["ideas"] if i["id"] == "Y12")["standing"] == "failed" and next(i for i in rep["ideas"] if i["id"] == "Y1")["standing"] == "confirmed"
    and any(t.get("decides") for i in rep["ideas"] for t in i["tests"]), "the final report's ideas (b) carry the same")
rep = loop.ideas_in_report({"claims": [{"text": "a claim", "evidence": ["V3", "V4", "V8", "E0"]}]}, L5)   # the report (2026-12-13, the operator: "The ideas list and the report show the answer beside the ruling")
cr = {r["ruling"]: r for r in rep["claims"][0]["rulings"]}
say(cr["V3"].get("decides") == "whole" and cr["V4"].get("decides") == "part" and cr["V4"].get("part") == "the queue at the receivers' ports" and "decides" not in cr["V8"] and set(cr) == {"V3", "V4", "V8"},
    f"a claim's cited rulings (a) carry the answer beside each: V3 {cr['V3'].get('decides')}, V4 {cr['V4'].get('decides')} ({cr['V4'].get('part')}), V8 (inconclusive) none")
loop.TEST_LOOK["on"] = False
plain = {i["id"]: (i["standing"], i["says"]) for i in loop.idea_list(LEDGER)}
withlooks = {i["id"]: (i["standing"], i["says"]) for i in loop.idea_list(L5)}
say(plain == withlooks and loop.ideas_block(LEDGER) == loop.ideas_block(L5) and loop.guess_refutations(LEDGER) == loop.guess_refutations(L5),
    "switched off: the ledger with the looks gives the list, its text and the refutations as the ledger without them")
say(set(loop.guess_refutations(LEDGER)) == {"Y10", "Y12"} and all(s in ("tested", "not tested", "given up") for s, _ in plain.values()),
    f"and as before: refuted when every hypothesis was refuted ({sorted(loop.guess_refutations(LEDGER))}); no confirmed or failed standing")
loop.TEST_LOOK["on"] = True

print("L7  THE LEDGER AS THE AGENTS READ IT")
text = loop.render(L5, supervised=True)
g3 = next(r for r in looks if r["parent"] == "V3")
line = f"by the supervisor, its look at the ruling V3 on H3 (from the idea Y1), with the result in hand: it decides the whole idea. the stand-in's reason for V3"
say(line in text, "the researcher reads: " + line[:110])
say(f"it decides only a part of the idea (the queue at the receivers' ports)" in text, "a part, with which part")
rl = loop.record_line(g3, L5)
say(rl == f"[{g3['id']}] the supervisor's look at the ruling V3 on H3 (the idea Y1): it decides the whole idea. the stand-in's reason for V3", "the supervisor's own view of it: " + rl)
loop.TEST_LOOK["on"] = loop.IDEAS["on"] = False

print(f"\n{'PASS' if not FAILED else 'FAIL: ' + '; '.join(FAILED)}")
sys.exit(1 if FAILED else 0)
