"""LAST_TRY (part of --report-tree; the operator, 2026-12-14, after s088's review): a last turn's second attempt keeps its report when the new form's
check refuses it, with a note saying what the check found; the first attempt, and every attempt of an ordinary turn, is refused as before.
    python3 -I test_last_turn.py SCRATCH_DIR
L1  s088's report as given: accepted at once in its last turn (mode budget), no note
L2  the same report with a surprise that names no finding: refused at the first attempt of the last turn, kept at the second with the note
L3  in a last turn given for the report alone (mode report): the same; in an ordinary turn: refused at both attempts
L4  the harness's additions are made for the report kept (its tree is whole), and the loop writes the note"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import say, setup, session, end  # noqa: E402

loop, tools, rdma = setup(sys.argv[1])
meta, led, rep, brief = session(loop, tools, rdma, "s088")
GIVEN = ("surprise", "tree", "prediction", "lesson", "recommendation", "open_questions")
given = {k: rep[k] for k in GIVEN if k in rep}


def attempt(report, mode, second):
    t = loop.lean_fill({"report": json.loads(json.dumps(report)), "done": True}, brief)
    ok, no = loop.sort_out(t, brief, led, 0, mode=mode, insist=False, supervised=True, second=second)
    return ok, [w for part, w in no if part == "report"]


print("L1  THE REPORT AS GIVEN")
ok, no = attempt(given, "budget", False)
say(ok.get("report") is not None and not no and "report_note" not in ok, f"accepted at the first attempt of the last turn, no note (refusals: {no})")

print("L2  A REPORT THE CHECK REFUSES, IN THE LAST TURN")
bad = {**given, "surprise": "The default network delivers 0.758 of ideal. At 1 km it delivers 0.951."}
ok, no = attempt(bad, "budget", False)
say(ok.get("report") is None and no and "name its finding" in no[0], f"first attempt: refused ({no[0][:90] if no else '-'})")
ok, no = attempt(bad, "budget", True)
say(ok.get("report") is not None and not no and "name its finding" in (ok.get("report_note") or ""), f"second attempt: kept, with the note: {ok.get('report_note', '-')[:90]}")

print("L3  A LAST TURN FOR THE REPORT ALONE, AND AN ORDINARY TURN")
ok, no = attempt(bad, "report", True)
say(ok.get("report") is not None and ok.get("report_note"), "mode report, second attempt: kept with the note")
for second in (False, True):
    ok, no = attempt(bad, None, second)
    say(ok.get("report") is None and no, f"an ordinary turn, {'second' if second else 'first'} attempt: refused as before")

print("L4  THE ADDITIONS AND THE NOTE")
ok, no = attempt(bad, "budget", True)
out = loop.tree_in_report(ok["report"], led, brief)
say(len(out["added"]["reasons"]) == len(bad["tree"]["reasons"]) and out["added"]["sum"]["size"] == bad["tree"]["size"], f"the additions are made: {len(out['added']['reasons'])} reasons, sum {out['added']['sum']}")
src = (Path(loop.__file__)).read_text()
say("accepted although {ok['report_note']}" in src and "second=_attempt > 0" in src, "the loop passes the attempt to sort_out and writes the note into the ledger")
end()
