"""B1 after s089 (the operator, 2026-12-15): "after a send-back, label the prediction if its how cites the matched run (its value, record or
run id), or if the number stays within 0.05 of it". s089 was sent back at 0.95 (r002's 0.951, ccMode) and answered 0.94, 0.011 away, just
outside the 0.01 match: no label. Run on a copy of s089's stored records (no drafts); nothing is simulated.
    python3 -I test_b1_kept.py SCRATCH_DIR
K1  s089's own report: the send-back found in its ledger (N73: r002, S2, ccMode, the value as S2 holds it); labelled: its how names r002
    and gives 0.950909, and 0.94 is within 0.05
K2  moved away: 0.88 with a how that names no run: no label; the same with r002, S2 or 0.951 in the how: labelled; 0.92 (within 0.05),
    how naming no run: labelled
K3  still within 0.01 (0.955): the label of before; a session with no send-back (s088's records): no sent_back, nothing new"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "after_s088"))
from common import say, setup, session, end  # noqa: E402

loop, tools, rdma = setup(sys.argv[1])
GIVEN = ("surprise", "tree", "prediction", "lesson", "recommendation", "open_questions")


def added(rep, led, brief, **change):
    r = {k: rep[k] for k in GIVEN if k in rep}
    r["prediction"] = {**r["prediction"], **change}
    return loop.tree_in_report(r, led, brief)["added"]["prediction"]


print("K1  S089'S OWN REPORT")
meta, led, rep, brief = session(loop, tools, rdma, "s089")
loop.PRED_SOURCE.update(on=True, sent=True)
sent = loop.sent_back_match(led, "goodput_frac")
say(sent and sent["run"] == "r002" and sent["simulation"] == "S2" and sent["setting"] == "ccMode" and abs(sent["value"] - 0.950908586) < 1e-9,
    f"the send-back from the ledger: {sent}")
a = added(rep, led, brief)
say(a["label"] and a["sent_back"]["cites"] and a["sent_back"]["within"] and "r002" in a["label"] and "names that run and it is within 0.05" in a["label"],
    f"labelled: {a['label'][:200]}…")

print("K2  MOVED AWAY")
plain = "Y30's path split is absent at 1 km, so the 1 km case loses only DCTCP's slower ramp (T47, T50)."
a = added(rep, led, brief, value=0.88, how=plain)
say(a["label"] is None and a["sent_back"] and not a["sent_back"]["cites"] and not a["sent_back"]["within"], f"0.88, no run named: no label ({a.get('sent_back')})")
for cite in ("r002", "S2", "0.951"):
    a = added(rep, led, brief, value=0.88, how=plain + f" At 1 km DCQCN gives {cite}." if cite == "0.951" else plain + f" See {cite}.")
    say(a["label"] and a["sent_back"]["cites"] and not a["sent_back"]["within"], f"0.88, the how names {cite}: labelled ({a['label'][:90]}…)")
a = added(rep, led, brief, value=0.92, how=plain)
say(a["label"] and not a["sent_back"]["cites"] and a["sent_back"]["within"] and "within 0.05" in a["label"], f"0.92, no run named, within 0.05: labelled")

print("K3  THE CASES OF BEFORE")
a = added(rep, led, brief, value=0.955, how=plain)
say(a["matches"] and a["label"].startswith("0.955 matches r002") and "sent_back" not in a, f"0.955 (within 0.01): the label of before: {a['label'][:80]}…")
meta, led8, rep8, brief8 = session(loop, tools, rdma, "s088")
loop.PRED_SOURCE.update(on=True, sent=False)
say(loop.sent_back_match(led8, "goodput_frac") is None, "s088's records: no send-back in its ledger")
a = added(rep8, led8, brief8, value=0.9, how=plain, **{"from": rep8["tree"]["reasons"][0]["idea"]})
say(a["label"] is None and "sent_back" not in a, "s088's records, 0.9: no label, no sent_back")
end()
