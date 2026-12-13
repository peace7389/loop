"""The new final report (--report-tree; the operator, 2026-12-13): checks before any session.
    python3 -I test_report_tree.py SCRATCH_DIR
T1  off: the instructions and the answer format of the next session (long-cable-compare-3, every other switch on) as before
T2  on: item 7 in the new form, once; the report's format has surprise, tree, prediction, lesson, recommendation, open_questions and nothing of
    the old form; the count with every switch on (one name included)
T3  s085's report rebuilt in the new form from its ledger (the four parts written from its records, see S085 below): accepted; refused when a
    record is not in the ledger, when the surprise names no finding, when the prediction was already run, with one reason only, with a reason that
    names no idea; a run id in a leaf stands for its simulation
T4  what the harness adds to it: how each record is known, a branch with no record "not supported", the sum, the best measured settings, the
    appendix; the copy for the page: SCRATCH_DIR/pages/sessions/s085t
T5  a scripted session (real ns-3, two-hosts-open-2) that ends with a report of the new form: a first one refused (a record not in the ledger),
    the second accepted, report.json with what the harness adds
T6  start and server: --report-tree on without --no-rival or --ideas refused, no folder left; the server sends --report-tree on, refuses it
    without them or as a non-boolean, never for a continued session"""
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
SW = ("IDEAS", "LOOK_FOR", "SHOWN", "CLOSE_BY_IDEA", "RUN_START", "FINDINGS_ALL", "TEST_LOOK", "TRIM")


def next_session(tree):
    loop.COMP["on"], loop.COMP["rival"] = True, False
    for k in SW:
        getattr(loop, k)["on"] = True
    loop.REPORT_TREE["on"] = tree
    brief = {**tools.load_brief("long-cable-compare-3"), **tools.MANIFEST}
    brief["outputs"] = rdma.outputs(brief); brief["tools"] = rdma.tools_told(brief["tools"])
    schema = loop.answer_format(json.loads((Path(loop.__file__).parent / "schema.json").read_text()), brief)
    records.ON["on"] = True
    brief["tools"] = rdma.records_told(brief["tools"])
    try:
        return loop.built_texts(schema, (Path(loop.__file__).parent / "prompt.txt").read_text(), brief, "supervised", True, False, rival=False)
    finally:
        for k in SW + ("REPORT_TREE",):
            getattr(loop, k)["on"] = False
        records.ON["on"] = False


rp_of = lambda sc: next(x for x in sc["properties"]["report"]["anyOf"] if x.get("type") == "object")
print("T1  OFF")
sc0, sys0 = next_session(False)
say(list(rp_of(sc0)["properties"]) == ["goal", "recommendation", "expected", "limit", "explanation", "holds_when", "breaks_when", "claims", "open_questions"]
    and len(loop.TREE_ITEM_AT.findall(sys0)) == 1 and loop.TREE_ITEM not in sys0, f"off: the report as before ({len(sys0):,} characters of instructions)")
print("T2  ON")
sc1, sys1 = next_session(True)
say(sys1.count(loop.TREE_ITEM) == 1 and sys1.replace(loop.TREE_ITEM, loop.TREE_ITEM_AT.search(sys0).group(0)) == sys0, "item 7 in the new form, once; nothing else changes")
say(list(rp_of(sc1)["properties"]) == ["surprise", "tree", "prediction", "lesson", "recommendation", "open_questions"], f"the report's fields: {list(rp_of(sc1)['properties'])}")
loop.ONE_NAME["on"] = True
n_all = len(loop.named(sys1))
loop.ONE_NAME["on"] = False
say(n_all <= 10500, f"{len(sys0):,} -> {len(sys1):,} characters; with one name as sent {n_all:,}; within 10,500 (item 7: {len(loop.TREE_ITEM_AT.search(sys0).group(0)):,} -> {len(loop.TREE_ITEM):,})")

print("T3  S085 IN THE NEW FORM")
D = REAL / "sessions/s085"
meta = json.loads((D / "session.json").read_text())
led = [json.loads(l) for l in (D / "ledger.jsonl").read_text().splitlines() if l.strip()]
old = json.loads((D / "report.json").read_text())
fl = meta.get("flags", {})
loop.IDEAS["on"], loop.TEST_LOOK["on"], loop.SHOWN["on"], loop.REPORT_TREE["on"] = bool(fl.get("ideas")), bool(fl.get("test_look")), bool(fl.get("shown_by_reading")), True
brief = {**tools.load_brief(meta["brief"]), **tools.MANIFEST}
brief["outputs"] = rdma.outputs(brief)
tools.BRIEF = brief   # as a session sets it (tools.clamp reads it)
S085 = {"surprise": "At 1,000 km the network delivers only 0.758 of ideal goodput against 0.951 at 1 km, although nothing is dropped and no port pauses (F1). "
                    "The loss of 0.193 comes with no sign of congestion in the usual places.",
        "tree": {"size": 0.1927,
                 "reasons": [{"idea": "Y1", "share": 0.0851, "evidence": [
                     {"record": "V3", "says": "Within-site flows wait on reorder gaps of 29,609 packets at 1,000 km."},
                     {"record": "V4", "says": "The gap shrinks with the cable: 3,050 packets at 100 km."},
                     {"record": "S5", "says": "At 1 km the gaps stay at 146 packets and within-site flows reach 0.954."}]},
                     {"idea": "Y3", "share": 0.1076, "evidence": [
                     {"record": "T5", "says": "Marks and notices sit on the cross-site senders: 11,297 to 74,217 marked packets against at most 106 within a site."},
                     {"record": "E0", "says": "Cross-site flows reach 0.733 against 0.784 within a site, with no drop or pause."}]}],
                 "ruled_out": {"idea": "Y11", "evidence": [
                     {"record": "T31", "says": "The long cables carry 152.9 to 162.4 of their 200 Gb/s."},
                     {"record": "T39", "says": "Their queues stay near 2 KB."}]}},
        "prediction": {"params": {"crossSiteKm": 300, "routing": "adaptive", "ccMode": "dcqcn"}, "output": "goodput_frac", "value": 0.82},
        "lesson": "When a lossless network slows down on longer links without drops or pauses, look at how long its feedback takes and at the order in which "
                  "packets arrive, not at its queues.",
        "recommendation": old["recommendation"], "open_questions": old["open_questions"]}
ids = {r["id"] for r in led}
why = loop.tree_problem(S085, brief, ids, led)
say(why is None, f"s085's report in the new form is accepted ({why or 'no refusal'})")
chars = {k: len(S085[k]) if isinstance(S085[k], str) else len(json.dumps(S085[k])) for k in ("surprise", "tree", "prediction", "lesson")}
print(f"     the four parts, characters as written (the tree and the prediction as JSON): {chars}")
bad = {"a record not in the ledger": {**S085, "tree": {**S085["tree"], "reasons": [{**S085["tree"]["reasons"][0], "evidence": [{"record": "T999", "says": "x"}]}, S085["tree"]["reasons"][1]]}},
       "no finding named": {**S085, "surprise": "At 1,000 km the network delivers less."},
       "a prediction already run": {**S085, "prediction": {**S085["prediction"], "params": {"crossSiteKm": 1, "routing": "adaptive", "ccMode": "dcqcn"}}},
       "one reason": {**S085, "tree": {**S085["tree"], "reasons": S085["tree"]["reasons"][:1]}},
       "a reason that names no idea": {**S085, "tree": {**S085["tree"], "reasons": [{**S085["tree"]["reasons"][0], "idea": "Y99"}, S085["tree"]["reasons"][1]]}}}
got = {k: loop.tree_problem(v, brief, ids, led) for k, v in bad.items()}
want = {"a record not in the ledger": "not in the ledger: T999", "no finding named": "name its finding", "a prediction already run": "already run (S5)",
        "one reason": "reasons (2 to 4)", "a reason that names no idea": "reason 1 must name an idea"}
say(all(got[k] and want[k] in got[k] for k in want), "refused: " + "; ".join(f"{k}: {(got[k] or 'ACCEPTED')[:90]}" for k in want))

print("T4  WHAT THE HARNESS ADDS")
full = loop.tree_in_report(loop.ideas_in_report(S085, led), led, brief)
A = full["added"]
kn = {x["record"]: x["known"] for b in A["reasons"] + [A["ruled_out"]] for x in b["evidence"]}
say(kn.get("V3") == "tested, held" and kn.get("T5") == "a reading" and kn.get("S5") == "a measurement" and kn.get("E0") == "a measurement",
    f"how each record is known: {kn}")
say([(b["idea"], b["standing"]) for b in A["reasons"]] + [(A["ruled_out"]["idea"], A["ruled_out"]["standing"])] == [("Y1", "tested"), ("Y3", "not tested"), ("Y11", "given up")],
    "each branch with its idea's standing: Y1 tested, Y3 not tested, Y11 given up")
say(A["sum"] == {"shares": 0.1927, "size": 0.1927, "per_cent": 100}, f"the sum: {A['sum']}")
P = A["practical"]
say(P["at_recommendation"] and P["at_recommendation"]["simulation"] in ("S8", "S21", "S23") and abs(P["at_recommendation"]["value"] - 0.796) < 0.001
    and abs(P["best"][0]["value"] - 0.973) < 0.001 and P["best"][0]["differs"] == {"crossSiteKm": 100.0} and len({json.dumps(b["differs"], sort_keys=True) for b in P["best"]}) == 3,
    f"the best measured: at the recommendation {P['at_recommendation']}; best {[(b['simulation'], round(b['value'], 3), b['differs']) for b in P['best']]}")
say(len(A["appendix"]["findings"]) == 19 and "F1" not in [f["id"] for f in A["appendix"]["findings"]] and len(A["appendix"]["open_questions"]) == len(old["open_questions"])
    and len(full.get("ideas") or []) == 15, f"the appendix: {len(A['appendix']['findings'])} other findings, {len(full.get('ideas') or [])} ideas, {len(A['appendix']['open_questions'])} open questions")
nos = loop.tree_in_report({**S085, "tree": {**S085["tree"], "ruled_out": {"idea": "Y11", "evidence": []}}}, led, brief)["added"]["ruled_out"]
say(nos["supported"] is False, "a branch with no record: not supported")
pg = SCR / "pages/sessions/s085t"
shutil.copytree(D, pg, ignore=shutil.ignore_patterns("calls.jsonl", "drafts.jsonl", "live_call.json", "runs"))
lines = []
for l in (pg / "ledger.jsonl").read_text().splitlines():
    r = json.loads(l) if l.strip() else None
    if r and r["type"] == "report":
        r["body"] = full
    lines.append(json.dumps(r) if r else l)
(pg / "ledger.jsonl").write_text("\n".join(lines) + "\n")
(pg / "report.json").write_text(json.dumps(full, indent=1) + "\n")
m2 = {**meta, "flags": {**fl, "report_tree": True}}
(pg / "session.json").write_text(json.dumps(m2, indent=1) + "\n")
(SCR / "s085t_report.json").write_text(json.dumps(full, indent=1))
for k in ("IDEAS", "TEST_LOOK", "SHOWN", "REPORT_TREE"):
    getattr(loop, k)["on"] = False

print("T5  A SCRIPTED SESSION")
KN = dict(udpRate="2Gbps", queuePkts=100, tcpVariant="TcpCubic", duration=2)
d = lambda label, w: {"label": label, "params": {"weightUdp": w, **KN}}
def turn(**k): return {"observations": "read", "findings": [], "requests": [], "drop": [], "decisions": [], "report": None, "whys": [], "hypotheses": [], "experiment": None, **k}
REP = {"surprise": "UDP takes about half of the link whatever its part (F1). We expected the part to decide it.",
       "tree": {"size": 0.4, "reasons": [{"idea": "Y1", "share": 0.3, "evidence": [{"record": "C1", "says": "UDP goodput rises with its part."}]},
                                         {"idea": "Y2", "share": 0.1, "evidence": []}],
                "ruled_out": {"idea": "Y2", "evidence": [{"record": "E0", "says": "the default run"}]}},
       "prediction": {"params": {"weightUdp": 0.5, "udpRate": "2Gbps", "queuePkts": 100, "tcpVariant": "TcpCubic", "duration": 2}, "output": "udp_goodput_bps", "value": 1e9},
       "lesson": "A share set by a scheduler shows only when the link is full.",
       "recommendation": {"weightUdp": 0.7, "udpRate": "2Gbps", "queuePkts": 100, "tcpVariant": "TcpCubic", "duration": 2},
       "open_questions": ["F1: why TCP gets less than its half", "H2: never tested"]}
BADREP = {**REP, "tree": {**REP["tree"], "reasons": [{**REP["tree"]["reasons"][0], "evidence": [{"record": "T77", "says": "x"}]}, REP["tree"]["reasons"][1]]}}
ANS = [turn(findings=[{"about": ["E0"], "text": "TCP's goodput is far below the half it is given", "name": "TCP below its half"}],
            whys=[{"about": ["E0"], "result": "UDP gets about half of the link at the default part", "guess": "the scheduler gives each flow its part", "revises": None, "competes_with": None}],
            hypotheses=[{"from_why": "Y1", "text": "UDP goodput rises with its part"}],
            experiment={"kind": "test", "tests": ["H1"], "question": "", "runs": [d("a", 0.3), d("b", 0.7)], "measurements": [],
                        "decision_rules": [{"for": "H1", "decision_rule": "udp_goodput_bps@b > udp_goodput_bps@a"}]}),
       turn(decisions=[{"id": "F1", "action": "work", "refs": [], "reason": ""}],
            whys=[{"about": ["F1", "E0"], "result": "TCP gets far less than its half", "guess": "TCP backs off at the full queue while UDP does not", "revises": None, "competes_with": None}],
            hypotheses=[{"from_why": "Y2", "text": "UDP goodput at the part 0.7 is above 1 Gbps"}]),
       turn(decisions=[{"id": "F1", "action": "park", "refs": [], "reason": "the part first"}]),
       turn(report=BADREP), turn(report=REP), turn(report=REP)]
h5 = home("session")
f = SCR / "rt1.answers.json"
f.write_text(json.dumps({"answers": ANS, "supervisor": {}}))
env = {**os.environ, "HOME": str(h5), "SCRIPTED_SET": json.dumps({"BATCH_FIRST": False}), "NR_UNEXPECTED": str(SCR / "rt1.unexpected.jsonl"), "PYTHONDONTWRITEBYTECODE": "1"}
r = subprocess.run([PY, "-I", str(TREE / "checks/no_rival/scripted_nr.py"), str(f), "--brief", "two-hosts-open-2", "--session", "rt1", "--budget", "8", "--arm", "supervised",
                    "--no-rival", "on", "--ideas", "on", "--report-tree", "on"], env=env, capture_output=True, text=True, timeout=3000)
S5 = h5 / "project/sessions/rt1"
m5 = json.loads((S5 / "session.json").read_text()) if (S5 / "session.json").is_file() else {}
l5 = [json.loads(l) for l in (S5 / "ledger.jsonl").read_text().splitlines() if l.strip()] if (S5 / "ledger.jsonl").is_file() else []
if "Traceback" in r.stderr or not l5:
    print(r.stdout[-1500:], r.stderr[-3000:])
unexp = (SCR / "rt1.unexpected.jsonl").read_text() if (SCR / "rt1.unexpected.jsonl").is_file() else ""
u5 = json.loads((S5 / "users_sent.json").read_text()) if (S5 / "users_sent.json").is_file() else []
refused = [u for u in u5 if "report: report.tree names records that are not in the ledger: T77" in u]   # an answer none of whose parts could be used is asked once more, with why
rj = json.loads((S5 / "report.json").read_text()) if (S5 / "report.json").is_file() else {}
say(m5.get("how") == "done by the model" and m5.get("flags", {}).get("report_tree") is True and not unexp and refused,
    f"the session ran to its report (how: {m5.get('how')}; flags report_tree {m5.get('flags', {}).get('report_tree')}; the first report refused: {bool(refused)}; unexpected: {unexp[:120] or 'none'})")
say(rj.get("tree") and (rj.get("added") or {}).get("sum", {}).get("per_cent") == 100 and [b["supported"] for b in rj["added"]["reasons"]] == [True, False],
    f"report.json: the tree with what the harness adds (sum {(rj.get('added') or {}).get('sum')}; reason 2 not supported)")

print("T6  START AND SERVER")
h6 = home("start")
for name, args in (("without --no-rival", ["--no-rival", "off", "--ideas", "on"]), ("without --ideas", ["--no-rival", "on", "--ideas", "off"])):
    rr = subprocess.run([PY, str(h6 / "project/harness/loop.py"), "--brief", "long-cable-compare-3", "--arm", "supervised", *args, "--report-tree", "on", "--budget", "1"],
                        env={**os.environ, "HOME": str(h6), "PYTHONDONTWRITEBYTECODE": "1"}, capture_output=True, text=True, timeout=300, cwd=h6 / "project/harness")
    say(rr.returncode != 0 and "--report-tree on is for the arm supervised" in rr.stderr and not any((h6 / "project/sessions").iterdir()), f"--report-tree on {name}: refused, no folder left")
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
for name, body in (("on", {**base, "report_tree": True}), ("left out", base), ("without ideas", {**base, "ideas": False, "report_tree": True}),
                   ("not a boolean", {**base, "report_tree": "on"}), ("continued", {**base, "report_tree": True, "session": "s084"})):
    got.clear()
    try:
        control.start_session(body, who="test")
        out[name] = {"cmd": got[0] if got else None}
    except control.Refused as e:
        out[name] = {"refused": [e.args[0], str(e.args[1])[:160]] if len(e.args) > 1 else str(e)}
    control.STARTED.clear(); control.SESSION.clear()
print(json.dumps(out))
'''
shutil.copytree(REAL / "sessions/s084", h6 / "project/sessions/s084", ignore=shutil.ignore_patterns("runs", "calls.jsonl", "drafts.jsonl", "live_call.json"))
rp = subprocess.run([PY, "-I", "-c", probe, str(h6 / "project/harness")], cwd=h6 / "project/harness", env={**os.environ, "HOME": str(h6), "PYTHONDONTWRITEBYTECODE": "1"},
                    capture_output=True, text=True, timeout=120)
try:
    o = json.loads(rp.stdout.strip().splitlines()[-1])
except Exception:
    print(rp.stdout[-1500:], rp.stderr[-2500:])
    o = {}
cmd = lambda k: " ".join((o.get(k) or {}).get("cmd") or [])
ref = lambda k: (o.get(k) or {}).get("refused", [None])[0]
say("--report-tree on" in cmd("on") and "--report-tree" not in cmd("left out") and ref("without ideas") == 400 and ref("not a boolean") == 400
    and (o.get("continued") or {}).get("cmd") and "--report-tree" not in cmd("continued"), "the server: on sends --report-tree on; left out nothing; without ideas or \"on\" refused; a continued session never gets it")

print(f"\n{'PASS' if not FAILED else 'FAIL: ' + '; '.join(FAILED)}")
sys.exit(1 if FAILED else 0)
