"""B3 of s088's review (--untested-label on; the operator, 2026-12-14): each reason of the tree shows its idea's standing (since 2026-12-13), and
the report is labeled "explanation untested" when the reasons whose ideas were never tested carry more than half of the shares. Label only.
    python3 -I test_b3.py SCRATCH_DIR
B3.1  off: what the harness adds is as before; each reason already has its idea's standing
B3.2  on, s088: Y30 and Y33, both not tested, carry all the shares: labeled
B3.3  a tree whose tested reasons carry more than half: no label; exactly half: no label; and the report is never refused for it
B3.4  start and server: --untested-label on without --report-tree refused, no folder left; the server sends it with report_tree only"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import say, setup, session, server, start, end  # noqa: E402

loop, tools, rdma = setup(sys.argv[1])
meta, led, rep, brief = session(loop, tools, rdma, "s088")
GIVEN = ("surprise", "tree", "prediction", "lesson", "recommendation", "open_questions")
given = {k: rep[k] for k in GIVEN if k in rep}

print("B3.1  OFF")
off = loop.tree_in_report(given, led, brief)["added"]
say("explanation" not in off and all("standing" in b for b in off["reasons"]), f"off: no label; the reasons' standings: {[(b['idea'], b['standing']) for b in off['reasons']]}")

print("B3.2  ON, S088")
loop.UNTESTED_LABEL["on"] = True
on = loop.tree_in_report(given, led, brief)["added"]["explanation"]
say(on["label"] == "explanation untested" and on["untested"] == ["Y30", "Y33"] and on["per_cent"] == 100, f"labeled: {on}")

print("B3.3  OTHER TREES")
ideas = {i["id"]: i for i in loop.idea_list(led, final=True)}
tested = next((y for y, i in ideas.items() if i["standing"] not in loop.UNTESTED and i["standing"] != "given up"), None)
say(tested is not None, f"a tested idea of s088 to build trees with: {tested} ({ideas.get(tested, {}).get('standing')})")
def tree(shares):
    rs = [{**given["tree"]["reasons"][0], "idea": tested, "share": shares[0]}, {**given["tree"]["reasons"][1], "share": shares[1]}]
    return {**given, "tree": {**given["tree"], "reasons": rs}}
for name, sh, want in (("tested carries 0.15 of 0.19", (0.15, 0.04), None), ("half and half", (0.1, 0.1), None), ("tested carries 0.04 of 0.19", (0.04, 0.15), "explanation untested")):
    ex = loop.tree_in_report(tree(sh), led, brief)["added"]["explanation"]
    say(ex["label"] == want, f"{name}: label {ex['label']} ({ex['per_cent']}% untested)")
t = loop.lean_fill({"report": json.loads(json.dumps(given)), "done": True}, brief)
ok, no = loop.sort_out(t, brief, led, 0, mode="budget", insist=False, supervised=True)
say(ok.get("report") is not None and not [w for p_, w in no if p_ == "report"], "s088's report is accepted with the switch on: a label, never a refusal")
loop.UNTESTED_LABEL["on"] = False

print("B3.4  START AND SERVER")
code, err, left = start(["--brief", "long-cable-compare-3", "--arm", "supervised", "--no-rival", "on", "--ideas", "on", "--untested-label", "on", "--budget", "1"])
say(code != 0 and "--untested-label on needs --report-tree on" in err and not left, "--untested-label on without --report-tree: refused, no folder left")
base = {"brief": "long-cable-compare-3", "arm": "supervised", "no_rival": True, "ideas": True}
o = server({"on": {**base, "report_tree": True, "untested_label": True}, "without the tree": {**base, "untested_label": True},
            "not a boolean": {**base, "report_tree": True, "untested_label": "on"}, "left out": {**base, "report_tree": True}})
cmd = lambda k: " ".join((o.get(k) or {}).get("cmd") or [])
ref = lambda k: (o.get(k) or {}).get("refused", [None])[0]
say("--untested-label on" in cmd("on") and ref("without the tree") == 400 and ref("not a boolean") == 400 and "--untested-label" not in cmd("left out"),
    "the server: sent with report_tree; refused without it or as a non-boolean; left out: not sent")
end()
