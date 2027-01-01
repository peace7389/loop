"""--shared-picture (the operator, 2027-01-01 ~21:35 and ~21:50): tests on this tree's harness. Records and answers only: no draft record is read,
no calls.jsonl is opened, no model is called, nothing is simulated.
    python3 -I test_shared_picture.py SCRATCH
P1  the fold: a proposal is kept only when it can be applied and every record it cites is in the ledger with a number in its evidence; a yes
    applies it, a no (with its reason and evidence) leaves the picture as it was; each kind (raise, move, split, merge, rank, edit, case, done,
    drop) changes the picture as it says; a yes to a change that can no longer be applied is kept as agreed and not applied
P2  the researcher's part (settle_picture): answers to the supervisor's open proposals only, decisions only for board themes not done, a note for
    one owed and not given; its picture block asks for the report once every board theme is agreed done
P3  the held reports' guard (report_waits) and the kind of a no (refusal_of), as the operator's rule of ~21:35 says
P4  the texts: with the trial's switches (s227's flags, --compact-record on, --both-agree on) and --shared-picture on, the instructions hold the
    picture's section once and the findings' section not at all, within 10,500 characters; the answer format has the picture's fields and
    neither findings nor decisions; the look's request and its thinking limit (6,000); the agreement question shows the picture, not the lists
P5  the report: picture_in_report lists the board, the themes set aside and, at its end, the dropped findings
P6  the operator's 3a and 3b (~22:27): a finding raised or moved into a done theme makes it not done again; while a board theme is not done, or
    the board is empty, a report is not sent to the supervisor (board_not_done names the themes); in a replay of s225 with the switch on (stand-in
    picture answers, so the board stays empty) no agreement question is asked before the last turn, and the reports given before it get the note"""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "after_s088"))
import common  # noqa: E402
from common import say, end  # noqa: E402

SCR = Path(sys.argv[1]).resolve()
loop, tools, rdma = common.setup(SCR / "u")
meta, L0, rep, brief = common.session(loop, tools, rdma, "s225")
loop.SHARED_PICTURE["on"] = True
loop.LEDGER = SCR / "appended.jsonl"   # what append() writes in these tests
sims = [r["id"] for r in L0 if r["type"] == "simulation"]
S1, S2 = sims[0], sims[1]
L = [r for r in L0 if r["turn"] <= 3]
T = max(r["turn"] for r in L) + 1
ev = lambda rec=S1, num="goodput_frac 0.61": [{"record": rec, "numbers": num}]
types = lambda t: [r for r in L if r["type"] == t]
notes = lambda: [r["body"]["text"] for r in L if r["type"] == "note"]

print("P1 the fold")
n0 = len(notes())
kept = loop.take_proposals(L, T, [
    {"kind": "raise", "title": "1,000 km falls", "text": "goodput_frac 0.61 at 1,000 km against 0.95 at 1 km", "theme": "new", "new_theme_title": "long cable",
     "new_theme_tie": "the long cable's delay", "reason": "measured", "evidence": ev()},
    {"kind": "raise", "title": "ghost", "text": "x 1", "theme": "new", "new_theme_title": "a", "new_theme_tie": "b", "reason": "r", "evidence": ev("S999")},
    {"kind": "raise", "title": "no number", "text": "x", "theme": "new", "new_theme_title": "a", "new_theme_tie": "b", "reason": "r", "evidence": ev(S1, "it fell")},
    {"kind": "raise", "title": "no record", "text": "x", "theme": "new", "new_theme_title": "a", "new_theme_tie": "b", "reason": "r", "evidence": []},
    {"kind": "move", "finding": "F9", "theme": "TH1", "reason": "r", "evidence": ev()}], "supervisor")
say(len(kept) == 1 and len(notes()) == n0 + 4, f"one of five proposals kept ({kept}); four left out with a note: a record not in the ledger, no number, no record, a finding not in the picture")
say(any("S999" in x and "not in the ledger" in x for x in notes()), "the note names the record that is not in the ledger")
st = loop.picture_state(L)
say(not st["findings"] and not st["themes"], "a proposal alone changes nothing")
PP1 = kept[0]
loop.settle_picture({"picture_answers": [{"proposal": PP1, "agree": "yes", "reason": "", "evidence": []},
                                         {"proposal": "PP77", "agree": "yes", "reason": "", "evidence": []}], "picture_proposals": [], "board_decisions": []}, L, T)
st = loop.picture_state(L)
say(list(st["findings"]) == ["F1"] and list(st["themes"]) == ["TH1"] and st["findings"]["F1"]["theme"] == "TH1", "a yes applies it: F1 in a new theme TH1")
say(any("PP77 is not an open proposal" in x for x in notes()), "an answer to no open proposal is left out with a note")
T += 1
p = loop.take_proposals(L, T, [{"kind": "case", "theme": "TH1", "text": "crossSiteKm at 100 and 500", "reason": "between the ends", "evidence": ev()}], "supervisor")
n1 = len(types("proposal_answer"))
loop.take_answers(L, T, [{"proposal": p[0], "agree": "no", "reason": "", "evidence": ev()}], "model")
say(len(types("proposal_answer")) == n1 and p[0] in [r["id"] for r in loop.open_proposals(L)], "a no without its reason is left out; the proposal stays open")
loop.take_answers(L, T, [{"proposal": p[0], "agree": "no", "reason": "both ends run already", "evidence": ev(S2, "0.61 and 0.95")}], "model")
st = loop.picture_state(L)
say(st["themes"]["TH1"]["case"] is None and p[0] not in [r["id"] for r in loop.open_proposals(L)], "a no with reason and evidence: answered, the picture as it was")
r2 = loop.take_proposals(L, T, [
    {"kind": "raise", "title": "queues at the spine", "text": "spine port 3 holds 900 KB", "theme": "new", "new_theme_title": "queues", "new_theme_tie": "where packets wait",
     "reason": "r", "evidence": ev(S2, "900 KB")},
    {"kind": "raise", "title": "pauses", "text": "PFC pauses 120 per ms", "theme": "TH1", "reason": "r", "evidence": ev(S2, "120")}], "model")
loop.take_answers(L, T, [{"proposal": x, "agree": "yes", "reason": "", "evidence": []} for x in r2], "supervisor")
st = loop.picture_state(L)
say(sorted(st["findings"]) == ["F1", "F2", "F3"] and st["themes"]["TH1"]["findings"] == ["F1", "F3"] and st["themes"]["TH2"]["findings"] == ["F2"],
    "the researcher's proposals agreed by the supervisor: F2 in a new theme TH2, F3 into TH1")
T += 1
steps = [({"kind": "move", "finding": "F2", "theme": "TH1"}, lambda s: "TH2" not in s["themes"] and s["themes"]["TH1"]["findings"] == ["F1", "F3", "F2"] and s["ranking"] == ["TH1"],
          "move F2 into TH1: the emptied TH2 is gone"),
         ({"kind": "split", "theme": "TH1", "parts": [{"findings": ["F1", "F2"], "title": "delay", "tie": "t1"}, {"findings": ["F3"], "title": "pauses", "tie": "t2"}]},
          lambda s: s["ranking"] == ["TH3", "TH4"] and s["themes"]["TH3"]["findings"] == ["F1", "F2"] and s["themes"]["TH4"]["findings"] == ["F3"], "split TH1 into TH3 and TH4"),
         ({"kind": "rank", "themes": ["TH4"]}, lambda s: s["ranking"] == ["TH4", "TH3"], "rank: TH4 first, the rest after it"),
         ({"kind": "edit_theme", "theme": "TH4", "title": "PFC pauses"}, lambda s: s["themes"]["TH4"]["title"] == "PFC pauses" and s["themes"]["TH4"]["tie"] == "t2", "edit a theme's title; its tie stays"),
         ({"kind": "edit_finding", "finding": "F3", "text": "PFC pauses 130 per ms"}, lambda s: s["findings"]["F3"]["text"] == "PFC pauses 130 per ms" and s["findings"]["F3"]["title"] == "pauses",
          "edit a finding's text; its title stays"),
         ({"kind": "merge", "themes": ["TH3", "TH4"], "title": "the long cable", "tie": "delay and pauses"},
          lambda s: s["ranking"] == ["TH5"] and sorted(s["themes"]["TH5"]["findings"]) == ["F1", "F2", "F3"], "merge TH3 and TH4 into TH5, at the higher rank"),
         ({"kind": "case", "theme": "TH5", "text": "crossSiteReceivers at 1"}, lambda s: s["themes"]["TH5"]["case"] == "crossSiteReceivers at 1", "a case agreed"),
         ({"kind": "drop", "finding": "F2"}, lambda s: "F2" not in s["findings"] and [d["finding"] for d in s["dropped"]] == ["F2"], "drop F2: on record as dropped")]
for c, ok, text in steps:
    pid = loop.take_proposals(L, T, [{**c, "reason": "r", "evidence": ev()}], "supervisor")
    loop.take_answers(L, T, [{"proposal": pid[0], "agree": "yes", "reason": "", "evidence": []}] if pid else [], "model")
    say(bool(pid) and ok(loop.picture_state(L)), text)
pa = loop.take_proposals(L, T, [{"kind": "edit_finding", "finding": "F1", "title": "delay", "reason": "r", "evidence": ev()}], "supervisor")
pb = loop.take_proposals(L, T, [{"kind": "drop", "finding": "F1", "reason": "r", "evidence": ev()}], "supervisor")
loop.take_answers(L, T, [{"proposal": pb[0], "agree": "yes", "reason": "", "evidence": []}, {"proposal": pa[0], "agree": "yes", "reason": "", "evidence": []}], "model")
last = [r for r in L if r["type"] == "proposal_answer"][-1]["body"]
say(last["agree"] == "yes" and last["applied"] is False and "not in the picture" in last["not_applied"], "a yes to a change that can no longer be applied: agreed, not applied, with why")

print("P2 the researcher's part")
st = loop.picture_state(L)
say(loop.picture_board(st) == ["TH5"] and not loop.picture_all_done(st), "the board: TH5, not done")
T += 1
loop.settle_picture({"picture_answers": [], "picture_proposals": [], "board_decisions": [{"theme": "TH9", "action": "now", "reason": ""}, {"theme": "TH5", "action": "later", "reason": ""}]}, L, T)
nt = [r["body"].get("text", "") for r in L if r["type"] == "note" and r["turn"] == T]
say(any("TH9 is not a theme on the board" in x for x in nt) and any("later needs its reason" in x for x in nt) and any("no decision for TH5" in x for x in nt),
    "a decision for a theme not on the board, a later without its reason: left out; the one owed: a note")
T += 1
loop.settle_picture({"picture_answers": [], "picture_proposals": [{"kind": "done", "theme": "TH5", "reason": "all cases run", "evidence": ev(S2, "0.95")}],
                     "board_decisions": [{"theme": "TH5", "action": "now", "reason": ""}]}, L, T)
say([r["body"]["theme"] for r in L if r["type"] == "theme_decision" and r["turn"] == T] == ["TH5"], "a decision for the board theme: kept")
loop.take_answers(L, T, [{"proposal": [r["id"] for r in loop.open_proposals(L) if r.get("by") == "model"][0], "agree": "yes", "reason": "", "evidence": []}], "supervisor")
st = loop.picture_state(L)
say(loop.picture_all_done(st), "the supervisor agrees TH5 is done: every board theme done")
blk = loop.shared_block(L, T + 1, None)
say("EVERY THEME ON THE BOARD IS DONE" in blk and "give your final report" in blk, "the researcher's block asks for the report")
say("THE SHARED PICTURE" in blk and "DONE (agreed in turn" in blk and "DROPPED FINDINGS" in blk, "its picture: the done mark and the dropped findings")
say(loop.shared_block(L, T + 1, "budget").count("THIS IS THE LAST TURN") == 1, "in the last turn: only the report is asked")

print("P3 the held reports' guard")
G = [dict(r) for r in L]
agr = lambda kind, at: loop.append(G, T, "agreement", None, {"outcome": "refused", "refusal": kind, "sims_at": at})
say(loop.report_waits(G, 7) is None, "no refusal: no wait")
agr("a case still to try", 7)
say(loop.report_waits(G, 7) is not None and loop.report_waits(G, 8) is None, "a refusal naming a case: the next report waits until a simulation has run")
agr("the report itself", 8)
say(loop.report_waits(G, 8) is None, "one refusal for the report itself: a corrected report without a new simulation")
agr("the report itself", 8)
say(loop.report_waits(G, 8) is None, "two in a row: a second corrected report without one")
agr("the report itself", 8)
say(loop.report_waits(G, 8) is not None and loop.report_waits(G, 9) is None, "three in a row: the next report needs a new simulation")
say(loop.refusal_of({"refusal": "the report itself"}, "no") == "the report itself" and loop.refusal_of({}, "yes") is None, "refusal_of: the kind of a no; none for a yes")
try:
    loop.refusal_of({"refusal": "none"}, "no")
    say(False, "refusal_of: a no that names no kind cannot be used")
except ValueError:
    say(True, "refusal_of: a no that names no kind cannot be used")

print("P4 the texts")
for name in ("BOTH_AGREE", "SHARED_PICTURE", "COMPACT"):
    say(hasattr(loop, name), f"loop has {name}")
schema, system, _b = common.texts(loop, tools, rdma, "s227", extra=("BOTH_AGREE", "SHARED_PICTURE", "COMPACT"))
say(system.count("THE SHARED PICTURE. You and the supervisor") == 1 and "FINDINGS. A finding is one thing" not in system, "the picture's section once, the findings' section gone")
say(len(system) <= 10500, f"the instructions within 10,500 characters ({len(system):,})")
pr = schema["properties"]
say(all(k in pr and k in schema["required"] for k in loop.PICTURE_FIELDS) and "findings" not in pr and "decisions" not in pr, "the answer format: the picture's fields, neither findings nor decisions")
loop.SHARED_PICTURE["on"] = False
schema0, system0, _b = common.texts(loop, tools, rdma, "s227", extra=("BOTH_AGREE", "COMPACT"))
loop.SHARED_PICTURE["on"] = True
say("FINDINGS. A finding is one thing" in system0 and "findings" in schema0["properties"], f"switch off: the findings' section and fields as before ({len(system0):,} characters)")
seen = {}
def fake(model, user, schema, max_tokens=9000):
    seen.update(user=user, schema=schema, room=loop.room(model, loop.SUP_SYSTEM if hasattr(loop, "SUP_SYSTEM") else "SUPERVISOR", True, max_tokens))
    return {"answers": [], "proposals": []}
d, user = loop.picture_look("stand-in", brief, L, [S2], L, ask_fn=fake)
say("YOUR REVIEW OF THE SHARED PICTURE" in user and seen["schema"]["required"] == ["answers", "proposals"], "the look's request: the review, its answer format answers and proposals")
say(loop.SUP_ROOM["draft"] is None, "the look's thinking limit is set around its request only")
ctx = loop.picture_context(L, brief)
say("THE SHARED PICTURE, as you and the researcher agreed it" in ctx and "TH5" in ctx, "the agreement question's context: the shared picture")

print("P5 the report")
rp = loop.picture_in_report(L)
say([t["theme"] for t in rp["picture"]["board"]] == ["TH5"] and rp["picture"]["all_done"] and [d["finding"] for d in rp["dropped_findings"]] == ["F2", "F1"],
    "the report: the board (TH5, done), the dropped findings (F2, then F1) at its end")
say(list(rp) == ["picture", "dropped_findings"], "the dropped findings come last")
print("P6 the operator's 3a and 3b")
import subprocess
from common import TREE, PY
say(loop.picture_all_done(loop.picture_state(L)) and loop.board_not_done(L) is None, "every board theme done: a report goes to the supervisor")
T += 1
p6 = loop.take_proposals(L, T, [{"kind": "raise", "title": "late", "text": "a late result 0.42", "theme": "TH5", "reason": "r", "evidence": ev(S2, "0.42")}], "supervisor")
loop.take_answers(L, T, [{"proposal": p6[0], "agree": "yes", "reason": "", "evidence": []}], "model")
x = loop.picture_state(L)["themes"]["TH5"]
newf = [r for r in L if r["type"] == "proposal_answer"][-1]["body"]["made"]["finding"]
say(not x["done"] and x.get("reopened", {}).get("finding") == newf, f"3b: a finding raised into the done TH5 ({newf}) makes it not done again")
why = loop.board_not_done(L) or ""
say("not sent to the supervisor" in why and "TH5" in why, f"3a: a report now is not sent to the supervisor; the note names TH5 ({why[:70]!r})")
blk = loop.shared_block(L, T + 1, None)
say("not done again since turn" in blk and "EVERY THEME ON THE BOARD IS DONE" not in blk, "the picture shows it not done again; the report is no longer asked")
for c in ({"kind": "done", "theme": "TH5"}, {"kind": "raise", "title": "other", "text": "another result 0.3", "theme": "new", "new_theme_title": "other", "new_theme_tie": "t"}):
    q = loop.take_proposals(L, T, [{**c, "reason": "r", "evidence": ev(S2, "0.3")}], "model")
    loop.take_answers(L, T, [{"proposal": q[0], "agree": "yes", "reason": "", "evidence": []}], "supervisor")
st = loop.picture_state(L)
moved = [f for f, v in st["findings"].items() if v["theme"] != "TH5"][0]
other = st["findings"][moved]["theme"]
say(st["themes"]["TH5"]["done"] and other != "TH5", f"TH5 done again; {moved} in its own theme {other}")
q = loop.take_proposals(L, T, [{"kind": "move", "finding": moved, "theme": "TH5", "reason": "r", "evidence": ev(S2, "0.3")}], "supervisor")
loop.take_answers(L, T, [{"proposal": q[0], "agree": "yes", "reason": "", "evidence": []}], "model")
st = loop.picture_state(L)
say(not st["themes"]["TH5"]["done"] and st["themes"]["TH5"]["reopened"]["finding"] == moved and other not in st["themes"], f"3b: {moved} moved into the done TH5: not done again; {other}, emptied, is gone")
E = [r for r in L if r["type"] not in ("proposal", "proposal_answer")]
say("the board is empty" in (loop.board_not_done(E) or ""), "3a: an empty board: not sent, with the note")
out = subprocess.run([PY, "-I", str(TREE / "checks/after_s116/crash_replay.py"), str(SCR / "r6"), "s225", "--shared-picture", "on"],
                     capture_output=True, text=True, timeout=900, cwd=TREE / "checks/after_s116").stdout
res = next((x for x in out.splitlines() if x.startswith("RESULT")), "RESULT none")
LL = [json.loads(x) for x in open(SCR / "r6/home/project/sessions/s225/ledger.jsonl") if x.strip()]
last = max(r["turn"] for r in LL)
ag = [r["turn"] for r in LL if r["type"] == "agreement"]
nn = [r["turn"] for r in LL if r["type"] == "note" and "not sent to the supervisor" in r["body"].get("text", "")]
say(res.startswith("RESULT PASS") and all(t == last for t in ag), f"the replay ({res[:40]}): agreement questions only in the last turn ({ag}, last {last}); reports held with the note in turns {nn}")
end()
