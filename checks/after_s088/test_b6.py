"""B6 of s088's review (the operator, 2026-12-14): every place in harness/ and checks/ that reads a fixed setting from the brief instead of the run's own
settings, and each one that was wrong fixed. The list: plans/2026-12-14-b6-fixed-reads.md. One place was wrong and is fixed here: the new report's
"this case was already run" check took a simulation that changed a fixed setting for the predicted case (which runs on the brief's fixed settings).
    python3 -I test_b6.py SCRATCH_DIR
B6.1  s087's and s088's reports, as given: accepted before and after (their predicted case was never run, with or without fixed changes)
B6.2  a prediction at knobs only a changed-fixed simulation ran (s088 without S6 and S7, the same knobs on the brief's settings): no longer refused as already run
B6.3  the same prediction with S6 and S7 in the ledger: still refused, naming the first"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import say, setup, session, end  # noqa: E402

loop, tools, rdma = setup(sys.argv[1])
GIVEN = ("surprise", "tree", "prediction", "lesson", "recommendation", "open_questions", "beyond_brief", "structure")

print("B6.1  THE STORED REPORTS")
for sid in ("s087", "s088"):
    meta, led, rep, brief = session(loop, tools, rdma, sid)
    given = {k: rep[k] for k in GIVEN if k in rep}
    why = loop.tree_problem(given, brief, {r["id"] for r in led}, led)
    say(why is None, f"{sid}: its report as given is accepted ({why or 'no refusal'}); prediction {given['prediction']['params']} = {given['prediction']['value']}")

print("B6.2  A CASE ONLY A CHANGED-FIXED SIMULATION RAN")
meta, led, rep, brief = session(loop, tools, rdma, "s088")
given = {k: rep[k] for k in GIVEN if k in rep}
case = {"crossSiteKm": 1000, "routing": "adaptive", "ccMode": "dctcp"}
twins = [r["id"] for r in led if r["type"] == "simulation" and all(loop.same_value(v, (r["body"].get("params") or {}).get(k)) for k, v in case.items())]
fixed = [r for r in led if r["id"] in twins and r["body"].get("fixed_changed")]
say(bool(fixed) and len(twins) > len(fixed), f"s088's simulations at {case}: {twins}; changed fixed settings: {[(r['id'], r['body']['fixed_changed']) for r in fixed]}")
without = [r for r in led if not (r["id"] in twins and not r["body"].get("fixed_changed"))]   # the brief's-settings twin taken out
why = loop.tree_problem({**given, "prediction": {**given["prediction"], "params": case}}, brief, {r["id"] for r in without}, without)
say(why is None or "already run" not in why, f"without the brief's-settings twin: not refused as already run ({why or 'accepted'})")

print("B6.3  WITH THE BRIEF'S-SETTINGS SIMULATION")
why = loop.tree_problem({**given, "prediction": {**given["prediction"], "params": case}}, brief, {r["id"] for r in led}, led)
plain = [t for t in twins if t not in {r["id"] for r in fixed}]
say(bool(why) and "already run" in why and plain[0] in why, f"refused, naming {plain}: {why}")
end()
