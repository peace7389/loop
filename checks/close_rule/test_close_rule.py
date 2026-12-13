"""A finding is closed only by a tested idea (2026-12-13, --close-by-idea; the operator: "A finding can be closed only when the decision names an idea
that answers it and that idea is tested (the second look says "the whole idea") or shown by a reading. A close that names only readings or runs is
refused, with a note that says what is missing. The supervisor confirms each closing in its look, yes or no with one sentence, as it does for parks.
On a no the finding returns as due. With the switch for this off, stored requests rebuild byte for byte."): checks before any session.
    python3 -I test_close_rule.py SCRATCH_DIR
C1  the instructions: off, the close clause as before; on, the new clause in its place, once (and nothing else changes)
C2  the rule (settle_findings, on s085's records with second looks and an agreed reading added): refused, each with what is missing: a close that
    names only readings, one that names an idea not tested, only tested (no whole-idea look), failed; accepted: an idea confirmed, an idea shown by
    a reading (its reason kept, the other records it names kept); off: a close that names only readings stands, as before
C3  the supervisor's confirmation: the closes that still stand are asked in its look (the finding, the idea and its standing, the reason, the
    question; the answer format gets closes); yes: a review; no: a review and the harness's reopen (of: close); the finding is open again and DUE,
    with the supervisor's sentence; a close it does not answer waits for its next look
C4  start and server: --close-by-idea on without --ideas, or without --test-look and --shown-by-reading, refused, no folder left; session.json's
    flags get close_by_idea; the server sends --close-by-idea on with ideas and test_look, refuses it without them or as a non-boolean, never
    for a continued session
C5  a scripted session (real ns-3, two-hosts-open-2, no rival, ideas, second look): turn 2 closes F1 with a reading only (refused, the note says
    what is missing); turn 3 closes it with the confirmed idea Y1 (accepted); the look after turn 3's reply answers no: F1 is open again and DUE in
    turn 4, which closes it again"""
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
sys.argv = sys.argv[:1]
sys.path.insert(0, str(TREE / "harness"))
import loop  # noqa: E402

loop.LEDGER = SCR / "unit_ledger.jsonl"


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


def built(brief_id):
    brief = json.loads((REAL / f"briefs/{brief_id}.json").read_text())
    return loop.built_texts(*loop.base_texts(brief, "supervised"), brief, "supervised", True, False, rival=False) if hasattr(loop, "base_texts") else None


print("C1  THE INSTRUCTIONS")
src = (TREE / "harness/loop.py").read_text()
fixed = (src.count(loop.CLOSE_OLD) >= 1 and loop.FINDINGS_TEXT["supervised"].count(loop.CLOSE_OLD) == 1)
say(fixed, "the close clause stands once in the arm supervised's findings text: " + loop.CLOSE_OLD)
system = "BEFORE" + loop.FINDINGS_TEXT["supervised"]
loop.IDEAS["on"], loop.CLOSE_BY_IDEA["on"] = True, True
on = system.replace(loop.CLOSE_OLD, loop.CLOSE_NEW)
say(on.count(loop.CLOSE_NEW) == 1 and on.replace(loop.CLOSE_NEW, loop.CLOSE_OLD) == system and "built_texts" in src
    and 'system = system.replace(CLOSE_OLD, CLOSE_NEW)' in src, f"on: the new clause in its place ({len(loop.CLOSE_NEW) - len(loop.CLOSE_OLD):+d} characters): " + loop.CLOSE_NEW)
loop.IDEAS["on"], loop.CLOSE_BY_IDEA["on"] = False, False

print("C2  THE RULE")
L = [json.loads(l) for l in (REAL / "sessions/s085/ledger.jsonl").read_text().splitlines() if l.strip()]
L = [r for r in L if r["type"] not in ("draft", "scratch")]
loop.TEST_LOOK["on"], loop.SHOWN["on"], loop.IDEAS["on"] = True, True, True
by = {r["id"]: r for r in L}
look = lambda gid, vid, decides: {"id": gid, "turn": by[vid]["turn"], "type": "review", "by": "supervisor", "parent": vid,
                                  "body": {"gate": "test_look", "for": by[vid]["body"]["for"], "verdict": vid, "idea": "", "decides": decides, "part": "", "because": "x"}}
hyp_of = {r["id"]: r["body"].get("from_why") for r in L if r["type"] == "hypothesis"}
gone0 = {i["id"] for i in loop.idea_list(L) if i["standing"] == "given up"}
verd = [r for r in L if r["type"] == "verdict" and r["body"].get("result") in ("supported", "refuted") and hyp_of.get(r["body"]["for"]) not in gone0]
sup_v = next(v for v in verd if v["body"]["result"] == "supported")
ref_v = next(v for v in verd if v["body"]["result"] == "refuted" and hyp_of.get(v["body"]["for"]) != hyp_of.get(sup_v["body"]["for"]))
part_v = next(v for v in verd if hyp_of.get(v["body"]["for"]) not in (hyp_of.get(sup_v["body"]["for"]), hyp_of.get(ref_v["body"]["for"])))
L += [look("G901", sup_v["id"], "whole"), look("G902", ref_v["id"], "whole"), look("G903", part_v["id"], "prediction")]
st0 = {i["id"]: i["standing"] for i in loop.idea_list(L)}
y_conf, y_fail, y_part = hyp_of[sup_v["body"]["for"]], hyp_of[ref_v["body"]["for"]], hyp_of[part_v["body"]["for"]]
y_nt = next(y for y, s in st0.items() if s == "not tested")
y_sh = next(y for y, s in st0.items() if s == "tested" and y not in (y_conf, y_fail, y_part))
reading = next(r["id"] for r in L if r["type"] == "result")
cid = loop.append(L, 14, "shown_by_reading", y_sh, {"guess": y_sh, "reading": reading, "shows": "holds", "how": "x"})
loop.append(L, 14, "review", cid, {"gate": "shown_by_reading", "for": cid, "guess": y_sh, "reading": reading, "shows": "holds", "answer": "yes", "because": "agreed"}, by="supervisor")
st = {i["id"]: i["standing"] for i in loop.idea_list(L)}
say((st[y_conf], st[y_fail], st[y_part], st[y_nt], st[y_sh]) == ("confirmed", "failed", "tested", "not tested", "shown by a reading"),
    f"the ideas used: {y_conf} confirmed, {y_fail} failed, {y_part} tested (only the prediction), {y_nt} not tested, {y_sh} shown by a reading")
fs = loop.finding_states(L)
live = [f for f in fs.values() if f["status"] in ("open", "working", "parked")]
need = 7
if len(live) < need:   # findings of this check's own, on the same records
    for k in range(need - len(live)):
        loop.append(L, 14, "finding", None, {"about": [reading], "text": f"a check's finding {k}: 12% is unexplained", "name": f"check {k}"})
    fs = loop.finding_states(L)
    live = [f for f in fs.values() if f["status"] in ("open", "working", "parked")]
F = [f["id"] for f in live][:need]
cases = [("only readings", [reading], False, "no idea. Missing: the idea (its Y id) in refs"),
         ("not tested", [y_nt, reading], False, f"{y_nt} is not tested. Missing: a test of it whose result decides the whole idea, or a reading that shows it"),
         ("only tested", [y_part], False, f"{y_part} is tested, but no look says a result decides the whole idea. Missing:"),
         ("failed", [y_fail], False, f"{y_fail} failed. Missing: an idea that holds"),
         ("confirmed", [y_conf, reading], True, ""),
         ("shown by a reading", [y_sh], True, "")]


def settle(Lx, decisions, turn=15):
    n0 = len(Lx)
    loop.settle_findings({"findings": [], "decisions": decisions}, Lx, turn, [], [], [])
    return Lx[n0:]


loop.CLOSE_BY_IDEA["on"] = True
for (name, refs, ok, want), fid in zip(cases, F):
    Lx = [dict(r) for r in L]
    new = settle(Lx, [{"id": fid, "action": "close", "refs": refs, "reason": f"{name}: it explains the 12%"}])
    dec = [r for r in new if r["type"] == "decision"]
    notes = [r["body"].get("reason") or r["body"].get("text") or "" for r in new if r["type"] == "note"]
    if ok:
        say(len(dec) == 1 and dec[0]["body"]["refs"] == refs and dec[0]["body"]["reason"] == f"{name}: it explains the 12%" and loop.finding_states(Lx)[fid]["status"] == "closed",
            f"accepted: a close of {fid} naming an idea {name} ({', '.join(refs)}), its reason and other records kept")
    else:
        say(not dec and any(want in n for n in notes), f"refused: a close of {fid} naming {name}: " + (next((n for n in notes if "closed only by an idea" in n), notes[0] if notes else "no note"))[:230])
loop.CLOSE_BY_IDEA["on"] = False
Lx = [dict(r) for r in L]
new = settle(Lx, [{"id": F[0], "action": "close", "refs": [reading], "reason": "x"}])
dec = [r for r in new if r["type"] == "decision"]
say(len(dec) == 1 and dec[0]["body"] == {"for": F[0], "action": "close", "refs": [reading], "reason": ""}, f"off: a close naming only {reading} stands, as before (its reason not kept)")

print("C3  THE SUPERVISOR'S CONFIRMATION")
loop.CLOSE_BY_IDEA["on"] = True
Lc = [dict(r) for r in L]
new = settle(Lc, [{"id": F[0], "action": "close", "refs": [y_conf, reading], "reason": "the idea explains the 12%"}, {"id": F[1], "action": "close", "refs": [y_sh], "reason": "shown"},
                  {"id": F[2], "action": "close", "refs": [y_conf], "reason": "third"}])
a = [r for r in new if r["type"] == "decision"]
pend = [r for r in loop.closes_pending(Lc) if r["turn"] == 15]   # s085's own closes were made without the rule
say([r["id"] for r in pend] == [r["id"] for r in a] and len(a) == 3, f"three closes accepted and waiting for the supervisor: {[r['id'] for r in pend]}")
part = loop.closes_part(Lc, pend)
say(f"== {a[0]['id']} (turn 15): THE CLOSE OF {F[0]} ==" in part and f"THE IDEA {y_conf} (turn" in part and "Its standing: confirmed" in part and f"ALSO NAMED: {reading}" in part
    and "THE RESEARCHER: the idea explains the 12%" in part and part.endswith(loop.CLOSE_ASK), "the look's part: the finding, the idea with its standing, the other records, the reason, the question")
text, props = loop.look_extra(Lc, [], [], pend)
say(props == {"closes": loop.CLOSE_ANSWERS} and text == part, "the look's answer format gets closes")
got = loop.take_closes(Lc, 16, pend, [{"close": a[0]["id"], "answer": "yes", "because": "it explains the 12%."}, {"close": a[1]["id"], "answer": "no", "because": "the reading is about another measure."}],
                       "saw", lambda *x: None)
rv = [r for r in Lc if r["type"] == "review" and r["body"].get("gate") == "close"]
ro = [r for r in Lc if r["type"] == "decision" and r["body"].get("action") == "reopen"]
fs2 = loop.finding_states(Lc)
say([(r["parent"], r["body"]["answer"]) for r in rv] == [(a[0]["id"], "yes"), (a[1]["id"], "no")] and [(r["by"], r["body"]["for"], r["body"]["of"]) for r in ro] == [("harness", F[1], "close")]
    and fs2[F[0]]["status"] == "closed" and fs2[F[1]]["status"] == "open" and fs2[F[2]]["status"] == "closed",
    f"yes: {F[0]} stays closed; no: {F[1]} open again (reopen by the harness, of close); not answered: {F[2]}'s close waits ({[r['id'] for r in loop.closes_pending(Lc) if r['turn'] == 15]})")
blk = loop.findings_block(Lc, 17, None)
line = next((l for l in blk.splitlines() if l.startswith(f"[{F[1]}]")), "")
say("open again: the supervisor did not confirm its close (" in line and "the reading is about another measure." in line and "; DUE" in line, "the researcher's list: " + line[:200])
say(f"by the supervisor, on the close {a[1]['id']} of {F[1]} (does {y_sh} answer it?): no. the reading is about another measure. The finding is open again." in loop.shown(rv[1], {}),
    "the ledger line the researcher reads: " + loop.shown(rv[1], {})[:160])
loop.CLOSE_BY_IDEA["on"] = loop.TEST_LOOK["on"] = loop.SHOWN["on"] = loop.IDEAS["on"] = False

print("C4  START AND SERVER")
h4 = home("start")
env4 = {**os.environ, "HOME": str(h4), "PYTHONDONTWRITEBYTECODE": "1"}
for name, args in (("without ideas", ["--ideas", "off", "--test-look", "off"]), ("without test-look or shown-by-reading", ["--ideas", "on"])):
    r = subprocess.run([PY, str(h4 / "project/harness/loop.py"), "--brief", "long-cable-compare-3", "--arm", "supervised", "--no-rival", "on", *args, "--close-by-idea", "on", "--budget", "1"],
                       env=env4, capture_output=True, text=True, timeout=300, cwd=h4 / "project/harness")
    say(r.returncode != 0 and "--close-by-idea on needs --ideas on" in r.stderr and not any((h4 / "project/sessions").iterdir()), f"--close-by-idea on {name}: refused, no folder left")
flags_line = next(l for l in src.splitlines() if '"flags": {"budget": a.budget' in l)
say('**({"close_by_idea": True} if CLOSE_BY_IDEA["on"] else {})' in flags_line and 'CLOSE_BY_IDEA["on"] = close_on' in src, "session.json's flags get close_by_idea; a continued session keeps its own")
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
for name, body in (("on", {**base, "test_look": True, "close_by_idea": True}), ("with readings", {**base, "shown_by_reading": True, "close_by_idea": True}),
                   ("left out", base), ("without either", {**base, "close_by_idea": True}), ("not a boolean", {**base, "test_look": True, "close_by_idea": "on"}),
                   ("continued", {**base, "test_look": True, "close_by_idea": True, "session": "s084"})):
    got.clear()
    try:
        control.start_session(body, who="test")
        out[name] = {"cmd": got[0] if got else None}
    except control.Refused as e:
        out[name] = {"refused": [e.args[0], str(e.args[1])[:160]] if len(e.args) > 1 else str(e)}
    control.STARTED.clear(); control.SESSION.clear()
print(json.dumps(out))
'''
h5 = home("server")
shutil.copytree(REAL / "sessions/s084", h5 / "project/sessions/s084", ignore=shutil.ignore_patterns("runs"))
r = subprocess.run([PY, "-I", "-c", probe, str(h5 / "project/harness")], cwd=h5 / "project/harness", env={**os.environ, "HOME": str(h5), "PYTHONDONTWRITEBYTECODE": "1"},
                   capture_output=True, text=True, timeout=120)
try:
    o = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    print(r.stdout[-1500:], r.stderr[-2500:])
    o = {}
cmd = lambda k: " ".join((o.get(k) or {}).get("cmd") or [])
ref = lambda k: (o.get(k) or {}).get("refused", [None])[0]
say("--close-by-idea on" in cmd("on") and "--close-by-idea on" in cmd("with readings") and "--close-by-idea" not in cmd("left out") and ref("without either") == 400
    and ref("not a boolean") == 400 and (o.get("continued") or {}).get("cmd") and "--close-by-idea" not in cmd("continued"),
    "the server: sent with ideas and test_look or shown_by_reading; left out nothing; without either, or \"on\", refused; a continued session never gets it")

if "--no-c5" not in sys.argv:
    print("C5  A SCRIPTED SESSION")
    h = home("session")
    KN = dict(udpRate="2Gbps", queuePkts=100, tcpVariant="TcpCubic", duration=2, seed=1)
    d = lambda label, w: {"label": label, "params": {"weightUdp": w, **KN}}
    def turn(**k): return {"observations": "read", "findings": [], "requests": [], "drop": [], "decisions": [], "report": None, "whys": [], "hypotheses": [], "experiment": None, **k}
    REPORT = {"goal": "the largest UDP goodput", "recommendation": {"weightUdp": 0.7, "udpRate": "2Gbps", "queuePkts": 100, "tcpVariant": "TcpCubic", "duration": 2},
              "limit": "the part of the link: C1 shows it", "explanation": "a larger part gives UDP more", "claims": [{"text": "UDP gets more with a larger part", "evidence": ["C1", "V1"]}], "open_questions": []}
    ANS = [turn(findings=[{"about": ["E0"], "text": "UDP's goodput is 48% of the link at the default part", "name": "UDP at half"}],
                whys=[{"about": ["E0"], "result": "UDP gets about half of the link at the default part", "guess": "the scheduler gives each flow its part", "revises": None, "competes_with": None}],
                hypotheses=[{"from_why": "Y1", "text": "UDP goodput rises with its part"}],
                experiment={"kind": "test", "tests": ["H1"], "question": "", "runs": [d("a", 0.3), d("b", 0.7)], "measurements": [],
                            "decision_rules": [{"for": "H1", "decision_rule": "udp_goodput_bps@b > udp_goodput_bps@a"}]}),
           turn(decisions=[{"id": "F1", "action": "close", "refs": ["E0"], "reason": "E0 shows it"}],
                hypotheses=[{"from_why": "Y1", "text": "UDP goodput at the part 0.6 is above its goodput at 0.4"}],
                experiment={"kind": "test", "tests": ["H2"], "question": "", "runs": [d("c", 0.4), d("e", 0.6)], "measurements": [],
                            "decision_rules": [{"for": "H2", "decision_rule": "udp_goodput_bps@e > udp_goodput_bps@c"}]}),
           turn(decisions=[{"id": "F1", "action": "close", "refs": ["Y1", "E1"], "reason": "Y1 explains the 48%: the scheduler gives UDP its part"}],
                hypotheses=[{"from_why": "Y1", "text": "UDP goodput at the part 0.5 is about half of the link"}]),   # a step: the turn ends, the look follows
           turn(decisions=[{"id": "F1", "action": "close", "refs": ["Y1"], "reason": "Y1 explains it, as E1 shows"}],
                hypotheses=[{"from_why": "Y1", "text": "UDP goodput at the part 0.8 is above its goodput at 0.7"}]),
           turn(report=REPORT)]
    NO = {"findings": [], "closes": [{"close": "A1", "answer": "no", "because": "the script's supervisor: the idea is about the part, the finding about the link"}]}
    f = SCR / "cr1.answers.json"
    f.write_text(json.dumps({"answers": ANS, "supervisor": {"extras": [NO]}}))
    env = {**os.environ, "HOME": str(h), "SCRIPTED_SET": json.dumps({"BATCH_FIRST": False}), "NR_UNEXPECTED": str(SCR / "cr1.unexpected.jsonl"), "PYTHONDONTWRITEBYTECODE": "1"}
    r = subprocess.run([PY, "-I", str(TREE / "checks/no_rival/scripted_nr.py"), str(f), "--brief", "two-hosts-open-2", "--session", "cr1", "--budget", "8", "--arm", "supervised",
                        "--no-rival", "on", "--ideas", "on", "--test-look", "on", "--close-by-idea", "on"], env=env, capture_output=True, text=True, timeout=3000)
    S = h / "project/sessions/cr1"
    led = [json.loads(l) for l in (S / "ledger.jsonl").read_text().splitlines() if l.strip()] if (S / "ledger.jsonl").is_file() else []
    meta = json.loads((S / "session.json").read_text()) if (S / "session.json").is_file() else {}
    users = json.loads((S / "users_sent.json").read_text()) if (S / "users_sent.json").is_file() else []
    sup = json.loads((S / "supervisor_sent.json").read_text()) if (S / "supervisor_sent.json").is_file() else []
    unexpected = (SCR / "cr1.unexpected.jsonl").read_text() if (SCR / "cr1.unexpected.jsonl").is_file() else ""
    if "Traceback" in r.stderr or not led:
        print(r.stdout[-1500:], r.stderr[-3000:])
    say(meta.get("flags", {}).get("close_by_idea") is True and meta.get("how") == "done by the model" and not unexpected,
        f"ran to its report (how: {meta.get('how')}; unexpected requests: {unexpected[:160] or 'none'})")
    dec = [(r["id"], r["turn"], r["by"], r["body"]["action"], r["body"].get("refs"), r["body"].get("of")) for r in led if r["type"] == "decision" and r["body"].get("for") == "F1"]
    notes2 = [r["body"].get("reason") or "" for r in led if r["type"] == "note" and r["turn"] == 2]
    idea = {i["id"]: i for i in (next((r["body"] for r in led if r["type"] == "report"), {}).get("ideas") or [])}
    say(any("this close names only E0 and no idea. Missing: the idea (its Y id) in refs" in n for n in notes2), "turn 2: the close naming only E0 refused, the note says what is missing")
    rv = [r for r in led if r["type"] == "review" and r["body"].get("gate") == "close"]
    say([d_[1:5] for d_ in dec if d_[3] in ("close", "reopen")][:3] == [(3, "model", "close", ["Y1", "E1"]), (3, "harness", "reopen", []), (4, "model", "close", ["Y1"])]
        and [(r["turn"], r["parent"], r["body"]["answer"]) for r in rv][:1] == [(3, "A1", "no")],
        f"turn 3: closed with Y1 ({idea.get('Y1', {}).get('standing')}), the look after its reply answered no, F1 reopened; turn 4: closed again: {[d_[:4] for d_ in dec]}")
    say(len(users) > 3 and "[F1] raised by you in turn 1; open again: the supervisor did not confirm its close (" in users[3] and "; DUE" in users[3].split("[F1]", 1)[1].split("\n", 1)[0]
        and loop.CLOSE_NEW in meta.get("prompt", "") and loop.CLOSE_OLD not in meta.get("prompt", ""), "turn 4's request: F1 open again and DUE; the instructions (session.json) carry the new close clause")
    say(any("THE CLOSE OF F1" in x and loop.CLOSE_ASK in x for x in sup), "the supervisor was asked inside its look")

print(f"\n{'PASS' if not FAILED else 'FAIL: ' + '; '.join(FAILED)}")
sys.exit(1 if FAILED else 0)
