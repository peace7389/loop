"""Two fixes after s087's turn 1 (2026-12-14, the operator): an idea restated after a refusal of the harness's had no reading of the supervisor's
(--ground-restated on: it is read, as every other idea); and "Record a reply's findings before its ideas, so an idea can name a finding from the
same reply" (--findings-first on). Each a switch, off by default; every new session of the arm supervised gets both from control.py.
    python3 -I test_turn_fixes.py SCRATCH_DIR
R1  s087's turn-1 answer (its findings F1-F3 and its three ideas as first stated, both from s087's ledger), sorted out on s087's records of turn 0:
    both off: each idea is refused by the harness (F ids not in the ledger), restated and kept without a reading of the supervisor's (as in s087);
    --ground-restated on: the same, and each restated idea is read by the supervisor and kept with its reading;
    --findings-first on: F1-F3 are recorded first, the ideas are accepted as stated (none restated), each read once, the findings are not recorded
    again at the end of the turn, and each idea works on the finding it names (the harness's decision)
R2  a finding left out with a note (no text): the id after it is mapped to the id it got; an idea that names the one left out is refused, and the
    reason says so; an answer with a finding that rests on a record not made yet keeps all its findings for the end of the turn, as before
R3  start and server: loop.py takes both switches; session.json's flags get them; a continued session keeps its own; the server sends both for a
    new session of the arm supervised, never for a continued one or another arm"""
import json, os, shutil, subprocess, sys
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
sys.argv = sys.argv[:1]
sys.path.insert(0, str(TREE / "harness"))
import loop, tools, rdma, records  # noqa: E402


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:70])


# s087's settings that sort_out reads
loop.COMP["on"], loop.COMP["rival"] = True, False
for sw in (loop.IDEAS, loop.LOOK_FOR, loop.SHOWN, loop.TEST_LOOK, loop.CLOSE_BY_IDEA, loop.RUN_START, loop.FINDINGS_ALL):
    sw["on"] = True
records.ON["on"] = True
brief = {**tools.load_brief("long-cable-compare-3"), **tools.MANIFEST}
brief["outputs"] = rdma.outputs(brief)
brief["tools"] = rdma.records_told(rdma.tools_told(brief["tools"]))
tools.BRIEF = brief
schema = loop.answer_format(json.loads((TREE / "harness/schema.json").read_text()), brief)
WHY_KEYS = set(schema["properties"]["whys"]["items"]["properties"])

# s087's records (no draft record is read: their text is not in the ledger, and the draft records are left out)
L87 = [json.loads(l) for l in open(REAL / "sessions/s087/ledger.jsonl") if l.strip()]
L87 = [r for r in L87 if r["type"] != "draft"]
base = [r for r in L87 if r["turn"] == 0]
F = {r["id"]: r["body"] for r in L87 if r["type"] == "finding" and r["id"] in ("F1", "F2", "F3")}
Y = {r["id"]: r["body"] for r in L87 if r["type"] == "why" and r["id"] in ("Y1", "Y2", "Y3")}
assert len(F) == 3 and len(Y) == 3 and all((Y[y].get("restated") or {}).get("by") == "harness" for y in Y)


def first_said(b):   # the idea as first stated: its fields, with the parts the harness had it restate put back
    return {**{k: v for k, v in b.items() if k in WHY_KEYS}, **b["restated"]["was"]}


def answer():
    t = {"findings": [{"about": F[f]["about"], "text": F[f]["text"], **({"name": F[f]["name"]} if F[f].get("name") else {})} for f in ("F1", "F2", "F3")],
         "whys": [first_said(Y[y]) for y in ("Y1", "Y2", "Y3")], "decisions": []}
    return loop.lean_fill(t, brief)


def run(ground_restated, findings_first, t=None, ledger_file="r.jsonl"):
    loop.GROUND_RESTATED["on"], loop.FINDINGS_FIRST["on"] = ground_restated, findings_first
    loop.LEDGER = SCR / ledger_file
    loop.LEDGER.write_text("".join(json.dumps(r) + "\n" for r in base))
    ledger = json.loads(json.dumps(base))
    read, restated = [], []
    ground = lambda w: (read.append(w["guess"]), {"records_show": "E0 shows it", "nearest_earlier": "none", "defect": "none", "because": "", "refuse": False, "warning": False})[1]
    restate = lambda w, why, by: (restated.append((why, by)), {**w, "about": ["E0"]})[1]
    t = t or answer()
    if loop.FINDINGS_FIRST["on"]:   # as the turn does it (the arm supervised, an ordinary turn)
        t = loop.findings_first(loop.findings_fill(t), ledger, 1)
    t = loop.findings_in_whys(loop.findings_fill(t), ledger)
    found_before = [r["id"] for r in ledger if r["type"] == "finding"]
    ok, no = loop.sort_out(t, brief, ledger, 7, None, insist=True, judge=None, supervised=True, ground=ground, short=False, restate=restate)
    ys = [f"Y{i + 1}" for i in range(len(ok["whys"]))]
    loop.settle_findings(loop.remap_refs(t), ledger, 1, [], [], [x for x in zip(ys, [w.get("_findings") or [] for w in ok["whys"]]) if x[1]])
    return {"ok": ok, "no": no, "read": read, "restated": restated, "found_before": found_before, "ledger": ledger}


print("R1  S087'S TURN-1 ANSWER")
a = run(False, False)
w = a["ok"]["whys"]
say(len(w) == 3 and all(x.get("restated", {}).get("by") == "harness" and "not in the ledger" in x["restated"]["reason"] for x in w) and not any("ground" in x for x in w)
    and not a["read"], f"both off: {len(w)} ideas, each refused by the harness and restated ({[x['restated']['reason'] for x in w]}), none read by the supervisor: as in s087")
say([r["id"] for r in a["ledger"] if r["type"] == "finding"] == ["F1", "F2", "F3"] and not a["found_before"], "both off: F1-F3 recorded at the end of the turn, after the ideas")
b = run(True, False)
w = b["ok"]["whys"]
say(len(w) == 3 and all(x.get("restated", {}).get("by") == "harness" and x.get("ground", {}).get("defect") == "none" for x in w) and len(b["read"]) == 3,
    f"--ground-restated on: each restated idea read by the supervisor ({len(b['read'])} readings) and kept with its reading")
c = run(False, True)
w, fs = c["ok"]["whys"], [r for r in c["ledger"] if r["type"] == "finding"]
named = [x.get("_findings") for x in w]
say(c["found_before"] == ["F1", "F2", "F3"] and len(fs) == 3, f"--findings-first on: F1-F3 recorded before the ideas ({c['found_before']}), and not again at the end of the turn ({len(fs)} in all)")
say(len(w) == 3 and not any("restated" in x for x in w) and not c["restated"] and len(c["read"]) == 3 and named == [y["restated"]["was"]["about"][:0] + [a for a in y["restated"]["was"]["about"] if a.startswith("F")] for y in (Y["Y1"], Y["Y2"], Y["Y3"])],
    f"--findings-first on: the three ideas accepted as stated, none restated, each read once ({len(c['read'])}); the findings each names: {named}")
work = [(r["body"]["for"], r["body"]["refs"]) for r in c["ledger"] if r["type"] == "decision" and r["body"].get("action") == "work"]
say(sorted(f for f, _ in work) == ["F1", "F2", "F3"] and all(rf[0].startswith("Y") for _, rf in work), f"--findings-first on: each named finding is worked on by its idea (the harness's decisions {work})")
say(all(set(x["about"]) <= {"E0", "S0"} for x in w), f"--findings-first on: each idea's about is the records its findings rest on: {[x['about'] for x in w]}")

print("R2  A FINDING LEFT OUT")
t = answer()
t["findings"] = [{"about": ["E0"], "text": ""}, t["findings"][1]]
t["whys"] = [{**t["whys"][0], "about": ["F2"]}, {**t["whys"][1], "about": ["F1"]}]
d = run(True, True, t)
fs = [(r["id"], r["body"]["text"][:30]) for r in d["ledger"] if r["type"] == "finding"]
notes = [r["body"]["reason"] for r in d["ledger"] if r["type"] == "note" and r["body"].get("part") == "finding"]
w = d["ok"]["whys"]
say(len(fs) == 1 and fs[0][0] == "F1" and any("needs text" in n for n in notes), f"the first finding left out with a note, the second recorded as F1: {fs}")
say(w[0].get("_findings") == ["F1"] and "restated" not in w[0], "an idea that named the second as F2 is mapped to F1 and accepted as stated")
say(len(d["restated"]) == 1 and "F1 (a finding of this answer that was left out)" in d["restated"][0][0], f"an idea that named the one left out is refused, and says so: {d['restated'][0][0] if d['restated'] else None!r}")

t = answer()
t["findings"][0] = {**t["findings"][0], "about": ["T99"]}
e = run(True, True, t)
say(not e["found_before"] and len(e["restated"]) == 3, "an answer with a finding that rests on a record not made yet (T99): all its findings wait for the end of the turn, as before (its ideas restated as when off)")

print("R3  START AND SERVER")
src = (TREE / "harness/loop.py").read_text()
flags_line = next(l for l in src.splitlines() if '"flags": {"budget": a.budget' in l)
say('**({"ground_restated": True} if GROUND_RESTATED["on"] else {})' in flags_line and '**({"findings_first": True} if FINDINGS_FIRST["on"] else {})' in flags_line
    and 'sw["on"] = kept if was else getattr(a, arg) == "on"' in src, "session.json's flags get ground_restated and findings_first; a continued session keeps its own")
r = subprocess.run([PY, str(TREE / "harness/loop.py"), "--help"], capture_output=True, text=True, timeout=120, cwd=TREE / "harness")
say("--ground-restated" in r.stdout and "--findings-first" in r.stdout, "loop.py takes --ground-restated and --findings-first")
h = SCR / "server"
(h / "project/sessions").mkdir(parents=True)
(h / "project/checks/sessions").mkdir(parents=True)
shutil.copytree(TREE / "harness", h / "project/harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
shutil.copytree(REAL / "briefs", h / "project/briefs")
os.symlink(REAL / "ns-3.49", h / "project/ns-3.49")
shutil.copytree(REAL / "sessions/s084", h / "project/sessions/s084", ignore=shutil.ignore_patterns("runs", "calls.jsonl", "drafts.jsonl", "live_call.json"))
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
for name, body in (("new supervised", {"brief": "long-cable-compare-3", "arm": "supervised", "no_rival": True, "ideas": True}),
                   ("continued", {"brief": "long-cable-compare-3", "arm": "supervised", "no_rival": True, "ideas": True, "session": "s084"}),
                   ("arm hypotheses", {"brief": "long-cable-compare-3", "arm": "hypotheses"})):
    got.clear()
    try:
        control.start_session(body, who="test")
        out[name] = got[0] if got else None
    except control.Refused as e:
        out[name] = "refused: " + str(e.args)[:200]
    control.STARTED.clear(); control.SESSION.clear()
print(json.dumps(out))
'''
r = subprocess.run([PY, "-I", "-c", probe, str(h / "project/harness")], cwd=h / "project/harness", env={**os.environ, "HOME": str(h), "PYTHONDONTWRITEBYTECODE": "1"},
                   capture_output=True, text=True, timeout=120)
try:
    o = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    print(r.stdout[-1500:], r.stderr[-2500:])
    o = {}
has = lambda cmd: isinstance(cmd, list) and " ".join(cmd).count("--ground-restated on") == 1 and " ".join(cmd).count("--findings-first on") == 1
say(has(o.get("new supervised")), "the server sends --ground-restated on and --findings-first on for a new session of the arm supervised")
say(isinstance(o.get("continued"), list) and "--ground-restated" not in o["continued"] and "--findings-first" not in o["continued"], "never for a continued session")
say(isinstance(o.get("arm hypotheses"), list) and "--ground-restated" not in o["arm hypotheses"], "never for another arm")

print("RESULT: " + ("PASS" if not FAILED else f"FAIL ({len(FAILED)}): {FAILED[0]}"))
