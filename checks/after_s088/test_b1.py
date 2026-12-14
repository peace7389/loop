"""B1 of s088's review (--prediction-source on; the operator, 2026-12-14): the prediction says where its number comes from, and a number that
matches a stored simulation one setting away is sent back once, then labeled. Run on copies of s087's and s088's stored records; nothing is simulated.
    python3 -I test_b1.py SCRATCH_DIR
B1.1  the answer format and the instructions: off as before; on: from and how required, item 7 names them; the instructions' size
B1.2  a copy of s088's report with from and how filled in (a number that matches nothing): accepted at the first attempt
B1.3  refused: from not an idea of the tree; how empty; how naming no record
B1.4  s088's own prediction (0.95) with from and how: sent back at the first attempt (r002, ccMode); accepted after; the label quotes how,
      at most 300 characters; s087's (0.951) gets the same label; a continued session finds the question asked in its ledger
B1.5  the last turn: a report without how is refused at the first attempt and kept at the second, with the note (LAST_TRY)
B1.6  how much of 0.6-1.0 each rule labels: one setting apart (this rule) and any simulation (the broad rule), on s087's and s088's runs
B1.7  start and server: --prediction-source on without --report-tree refused, no folder left; the server sends it with report_tree only"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import say, setup, session, texts, server, start, end  # noqa: E402

loop, tools, rdma = setup(sys.argv[1])
GIVEN = ("surprise", "tree", "prediction", "lesson", "recommendation", "open_questions")
pr_of = lambda sc: next(x for x in sc["properties"]["report"]["anyOf"] if x.get("type") == "object")["properties"]["prediction"]

print("B1.1  THE FORMAT AND THE INSTRUCTIONS")
sc0, sys0, _ = texts(loop, tools, rdma, "s088")
sc1, sys1, _ = texts(loop, tools, rdma, "s088", extra=("PRED_SOURCE",))
loop.PRED_SOURCE["on"] = False
p0, p1 = pr_of(sc0), pr_of(sc1)
say(p0["required"] == ["params", "output", "value"] and "from" not in p0["properties"] and loop.TREE_ITEM_SOURCE_NEW not in sys0, "off: the prediction and item 7 as before")
say(p1["required"] == ["params", "output", "value", "from", "how"] and p1["properties"]["from"]["pattern"] == "^Y[0-9]+$", f"on: required {p1['required']}")
say(sys1.count(loop.TREE_ITEM_SOURCE_NEW) == 1 and sys1.replace(loop.TREE_ITEM_SOURCE_NEW, loop.TREE_ITEM_SOURCE_OLD) == sys0, "on: item 7 names from and how, once; nothing else changes")
say(len(sys1) <= 10500, f"the instructions as sent with s088's switches: {len(sys0):,} off, {len(sys1):,} on (+{len(sys1) - len(sys0)}); the limit is 10,500")


def attempt(led, brief, report, mode, second):
    t = loop.lean_fill({"report": json.loads(json.dumps(report)), "done": True}, brief)
    ok, no = loop.sort_out(t, brief, led, 0, mode=mode, insist=False, supervised=True, second=second)
    return ok, [w for part, w in no if part == "report"]


meta, led, rep, brief = session(loop, tools, rdma, "s088")
loop.PRED_SOURCE.update(on=True, sent=False)
given = {k: rep[k] for k in GIVEN if k in rep}
HOW = "S1 (r002) gives 0.951 for DCQCN at 1 km and T45 gives 0.9525 for DCTCP at 1,000 km over 0.25-0.75 s, so DCTCP at 1 km should reach the same."
src = {**given["prediction"], "from": "Y30", "how": HOW}

print("B1.2  FROM AND HOW FILLED IN")
ok, no = attempt(led, brief, {**given, "prediction": {**src, "value": 0.9}}, "budget", False)
say(ok.get("report") is not None and not no, f"a number that matches nothing (0.9): accepted at the first attempt ({no or 'no refusal'})")

print("B1.3  REFUSED")
for name, change, want in (("from not in the tree", {"from": "Y1"}, "report.prediction.from"), ("how empty", {"how": " "}, "report.prediction.how"),
                           ("how naming no record", {"how": "DCTCP should do about as well as DCQCN at 1 km."}, "report.prediction.how")):
    ok, no = attempt(led, brief, {**given, "prediction": {**src, "value": 0.9, **change}}, None, False)
    say(ok.get("report") is None and no and no[0].startswith(want), f"{name}: refused ({no[0][:100] if no else '-'})")

print("B1.4  A NUMBER ONE SETTING AWAY")
near = loop.prediction_matches(src, led, brief)
say(len(near) == 1 and near[0]["run"] == "r002" and near[0]["setting"] == "ccMode", f"s088's 0.95: matches {[(x['simulation'], x['run'], round(x['value'], 4), x['setting'], x['theirs'], x['yours']) for x in near]}")
ok, no = attempt(led, brief, {**given, "prediction": src}, "budget", False)
say(ok.get("report") is None and no and no[0].startswith(loop.MATCH_SAID) and "r002" in no[0] and "ccMode" in no[0], f"first attempt: sent back: {no[0] if no else '-'}")
loop.PRED_SOURCE["sent"] = True   # as the loop marks it
ok, no = attempt(led, brief, {**given, "prediction": src}, "budget", True)
say(ok.get("report") is not None and not no and not ok.get("report_note"), "second attempt: accepted as it comes, no note")
lab = loop.tree_in_report(ok["report"], led, brief)["added"]["prediction"]
say(lab["label"] and "r002" in lab["label"] and "ccMode (dcqcn instead of dctcp)" in lab["label"] and HOW in lab["label"], f"the label: {lab['label']}")
long_how = HOW + " " + "It rests on the same fabric and the same reorder buffer, " * 8
lab2 = loop.tree_in_report({**ok["report"], "prediction": {**src, "how": long_how}}, led, brief)["added"]["prediction"]["label"]
q = lab2.split("“", 1)[1].rstrip("”")
say(len(q) <= 300 and q.endswith("…"), f"a how of {len(long_how)} characters is quoted in {len(q)}, ending with …")
led_note = led + [{"id": "N999", "turn": 9, "type": "note", "body": {"part": "report", "reason": loop.match_words(src, near[0])}}]
loop.PRED_SOURCE["sent"] = False
say(loop.match_asked(led_note) and not loop.match_asked(led), "a continued session finds the question asked in its ledger (a refusal's note)")
m87, l87, r87, b87 = session(loop, tools, rdma, "s087")
loop.PRED_SOURCE.update(on=True, sent=True)
lab87 = loop.tree_in_report({**{k: r87[k] for k in GIVEN if k in r87}, "prediction": {**r87["prediction"], "from": r87["tree"]["reasons"][0]["idea"], "how": HOW}}, l87, b87)["added"]["prediction"]["label"]
say(lab87 and "r002" in lab87 and "ccMode" in lab87, f"s087's 0.951: {lab87[:110]}…")

print("B1.5  THE LAST TURN")
meta, led, rep, brief = session(loop, tools, rdma, "s088")
loop.PRED_SOURCE.update(on=True, sent=False)
ok, no = attempt(led, brief, {**given, "prediction": {**src, "value": 0.9, "how": ""}}, "budget", False)
say(ok.get("report") is None and no and "how" in no[0], f"first attempt: refused ({no[0][:80] if no else '-'})")
ok, no = attempt(led, brief, {**given, "prediction": {**src, "value": 0.9, "how": ""}}, "budget", True)
say(ok.get("report") is not None and "report.prediction.how" in (ok.get("report_note") or ""), f"second attempt: kept, with the note: {(ok.get('report_note') or '-')[:90]}")

print("B1.6  HOW MUCH OF 0.6-1.0 EACH RULE LABELS")
for sid in ("s087", "s088"):
    meta, led, rep, brief = session(loop, tools, rdma, sid)
    loop.PRED_SOURCE.update(on=True, sent=False)
    p = {**rep["prediction"]}
    vals = [round(0.6 + i / 1000, 3) for i in range(401)]
    sims = [r for r in led if r["type"] == "simulation" and type((r["body"].get("metrics") or {}).get(p["output"])) in (int, float)]
    narrow = sum(1 for v in vals if loop.prediction_matches({**p, "value": v}, led, brief)) / len(vals)
    broad = sum(1 for v in vals if any(abs(r["body"]["metrics"][p["output"]] - v) <= loop.MATCH_NEAR + 1e-12 for r in sims)) / len(vals)
    one = sorted({(x["simulation"], x["setting"]) for v in vals for x in loop.prediction_matches({**p, "value": v}, led, brief)})
    say(narrow < broad, f"{sid}: one setting apart {narrow:.0%} (from {one}), any simulation {broad:.0%}")

print("B1.7  START AND SERVER")
code, err, left = start(["--brief", "long-cable-compare-3", "--arm", "supervised", "--no-rival", "on", "--ideas", "on", "--prediction-source", "on", "--budget", "1"])
say(code != 0 and "--prediction-source on needs --report-tree on" in err and not left, f"--prediction-source on without --report-tree: refused, no folder left ({err.strip().splitlines()[-1][:90] if err.strip() else '-'})")
base = {"brief": "long-cable-compare-3", "arm": "supervised", "no_rival": True, "ideas": True}
o = server({"on": {**base, "report_tree": True, "prediction_source": True}, "without the tree": {**base, "prediction_source": True},
            "not a boolean": {**base, "report_tree": True, "prediction_source": "on"}, "left out": {**base, "report_tree": True}})
cmd = lambda k: " ".join((o.get(k) or {}).get("cmd") or [])
ref = lambda k: (o.get(k) or {}).get("refused", [None])[0]
say("--prediction-source on" in cmd("on") and ref("without the tree") == 400 and ref("not a boolean") == 400 and "--prediction-source" not in cmd("left out"),
    "the server: sent with report_tree; refused without it or as a non-boolean; left out: not sent")
end()
