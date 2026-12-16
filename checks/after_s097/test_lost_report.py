"""s097 (2026-12-16, the hold-out) ended without a report. Its last answer (turn 13, mode budget) gave whys, decisions and a report; the report was
refused because its beyond_brief (the change-fixed mode's optional, unscored list) named evidence records E8 and E11 where the check wanted the
simulations' S ids. The whys were accepted, so the answer counted as usable at its first attempt: no second attempt, LAST_TRY never ran, and the
session ended "all simulations used, no usable report". Two changes:
  - an evidence record (E id) in beyond_brief's evidence stands for the simulations of its experiment, as a run id stands for its simulation;
  - LAST_REPORT: in a last turn (modes budget and report), a first attempt whose report was refused is asked once more even when other parts could
    be used; the second attempt keeps its report with LAST_TRY's note.
    python3 -I test_lost_report.py SCRATCH_DIR
R0  the stored session: the refusal note in turn 13, the session's end, and no report
R1  s097's own report, as received, through sort_out in its last turn. Against the finished ledger: accepted at the first attempt, beyond_brief's
    evidence read as S ids. Against the ledger as it stood when the answer came (the start of turn 13): a second fault was hidden behind the first
    (the tree names Y22, a why of that same answer, not yet on record), so the first attempt is still refused, now asked again, and the second
    attempt keeps the report with LAST_TRY's note: the session would have ended with this report
R2  report_asked_again: true only for a last turn's first attempt whose report was refused, with --report-tree on (LAST_TRY's switch), and not when the report waits for verdicts (WAIT:
    that answer is accepted as before, its verdicts recorded, and one more last turn follows)
R3  a beyond_brief still wrong after the reading (a simulation that changed nothing): refused at the first attempt and asked again; kept at the
    second with LAST_TRY's note; in an ordinary turn refused at both attempts, as before
R4  the loop asks again only through report_asked_again, and nothing else in the acceptance rule changed"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "after_s088"))
from common import say, setup, session, end, REAL  # noqa: E402

loop, tools, rdma = setup(sys.argv[1])
meta, led, rep, brief = session(loop, tools, rdma, "s097")
loop.FIXED.update(on=True, open=loop.fixed_open(meta["given"]) if meta.get("given") else meta["flags"]["fixed_open"])

print("R0  THE STORED SESSION")
note = [r for r in led if r["type"] == "note" and str(r["body"].get("text", "")).startswith("refused part of the answer: report")]
say(rep is None and meta.get("how") == "all simulations used, no usable report" and len(note) == 1 and "E8, E11" in note[0]["body"]["reason"],
    f"s097: no report.json, ended {meta.get('how')!r}; the refusal: {note[0]['body']['reason'][:110] if note else '-'}")
given = None
for line in (REAL / "sessions/s097/answers.jsonl").read_text().splitlines():
    a = json.loads(line)
    if isinstance((a.get("answer") or {}).get("report"), dict):
        given = a["answer"]["report"]
say(given is not None and given.get("beyond_brief") and given["beyond_brief"][0]["evidence"] == ["E8", "E11"], "the report as received (answers.jsonl, turn 13), beyond_brief's evidence E8, E11")


def attempt(report, mode, second):
    t = loop.lean_fill({"report": json.loads(json.dumps(report)), "done": True}, brief)
    ok, no = loop.sort_out(t, brief, led, 0, mode=mode, insist=False, supervised=True, second=second)
    return ok, [w for part, w in no if part == "report"], no


print("R1  S097'S OWN REPORT, NOW")
ok, why, no = attempt(given, "budget", False)
bb = (ok.get("report") or {}).get("beyond_brief") or [{}]
say(ok.get("report") is not None and not why and not ok.get("report_note"), f"accepted at the first attempt of the last turn, no note (refusals: {why})")
sims = loop.evidence_sims(led)
say(bb[0].get("evidence") == list(dict.fromkeys(sims["E8"] + sims["E11"])) and all(s.startswith("S") for s in bb[0]["evidence"]),
    f"beyond_brief's evidence read as the experiments' simulations: E8 -> {sims['E8']}, E11 -> {sims['E11']}; stored {bb[0].get('evidence')}")
changed = [s for s in bb[0]["evidence"] if "ewmaGain" in (next(r for r in led if r["id"] == s)["body"].get("fixed_changed") or {})]
say(bool(changed), f"and at least one of them changed ewmaGain, the setting it recommends ({changed})")
cut = next(i for i, r in enumerate(led) if r["type"] == "turn" and r["turn"] == 13) + 1
at13 = led[:cut]
t = loop.lean_fill({"report": json.loads(json.dumps(given)), "done": True}, brief)
ok, no = loop.sort_out(t, brief, at13, 0, mode="budget", insist=False, supervised=True, second=False)
why = [w for part, w in no if part == "report"]
say(ok.get("report") is None and why and "Y id" in why[0] and loop.report_asked_again(ok, no, "budget", 0),
    f"the ledger at the start of turn 13, first attempt: refused ({why[0][:90] if why else '-'}), and the last turn asks again")
t = loop.lean_fill({"report": json.loads(json.dumps(given)), "done": True}, brief)
ok, no = loop.sort_out(t, brief, at13, 0, mode="budget", insist=False, supervised=True, second=True)
say(ok.get("report") is not None and not [w for part, w in no if part == "report"] and ok.get("report_note"),
    f"second attempt: kept, with the note: {(ok.get('report_note') or '-')[:90]}")

print("R2  WHEN A LAST TURN IS ASKED AGAIN")
refused = [("report", "report.beyond_brief: something"), ("decision for F5", "x")]
cases = [("budget", 0, None, refused, True), ("report", 0, None, refused, True), ("budget", 1, None, refused, False), (None, 0, None, refused, False),
         ("free", 0, None, refused, False), ("budget", 0, {"tree": {}}, [], False), ("budget", 0, None, [("decision for F5", "x")], False),
         ("budget", 0, None, [("report", loop.WAIT + "no verdict yet for H5"), ("decision for F5", "x")], False)]
for mode, att, report, no_, want in cases:
    got = loop.report_asked_again({"report": report, "whys": [{"id": "Y1"}]}, no_, mode, att)
    say(got is want, f"mode {mode}, attempt {att + 1}, report {'accepted' if report else 'absent'}, refused parts {[p for p, _ in no_]}: asked again {got}")
loop.REPORT_TREE["on"] = False
got = loop.report_asked_again({"report": None, "whys": [{"id": "Y1"}]}, refused, "budget", 0)
loop.REPORT_TREE["on"] = True
say(got is False, f"--report-tree off (no LAST_TRY): asked again {got}")

print("R3  A BEYOND_BRIEF STILL WRONG AFTER THE READING")
plain = next(r["id"] for r in led if r["type"] == "simulation" and not r["body"].get("fixed_changed"))
bad = {**given, "beyond_brief": [{**given["beyond_brief"][0], "evidence": [plain]}]}
ok, why, no = attempt(bad, "budget", False)
say(ok.get("report") is None and why and "beyond_brief" in why[0] and loop.report_asked_again(ok, no, "budget", 0),
    f"first attempt: refused ({why[0][:100] if why else '-'}), and the last turn asks again")
ok, why, no = attempt(bad, "budget", True)
say(ok.get("report") is not None and not why and "beyond_brief" in (ok.get("report_note") or ""), f"second attempt: kept, with the note: {(ok.get('report_note') or '-')[:100]}")
for second in (False, True):
    ok, why, no = attempt(bad, None, second)
    say(ok.get("report") is None and why, f"an ordinary turn, {'second' if second else 'first'} attempt: refused as before")

print("R4  THE LOOP")
src = Path(loop.__file__).read_text()
cond = [l for l in src.splitlines() if "if (any(ok.values()) or rq or ins or" in l]
say(len(cond) == 1 and "and not report_asked_again(ok, no, mode, _attempt)" in cond[0] and src.count("report_asked_again(") == 2,
    "the acceptance rule is the old one with 'and not report_asked_again(...)' added, and nothing else calls it")
end()
