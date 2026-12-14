"""B2 of s088's review (--number-context on; the operator, 2026-12-14): each record of the report's tree with its runs' congestion control and the
time window its number covers, and the surprise's numbers traced to the records that hold them. On a copy of s088's stored records.
    python3 -I test_b2.py SCRATCH_DIR
B2.1  off: what the harness adds is as before
B2.2  on: the tree's records with their runs (a reading's own window, a simulation's measured part)
B2.3  the headline: the surprise's numbers 0.950909 and 362.171488 come from different algorithms and different windows
B2.4  start and server: --number-context on without --report-tree refused, no folder left; the server sends it with report_tree only"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import say, setup, session, server, start, end  # noqa: E402

loop, tools, rdma = setup(sys.argv[1])
meta, led, rep, brief = session(loop, tools, rdma, "s088")
GIVEN = ("surprise", "tree", "prediction", "lesson", "recommendation", "open_questions")
given = {k: rep[k] for k in GIVEN if k in rep}

print("B2.1  OFF")
off = loop.tree_in_report(given, led, brief)["added"]
say("surprise_numbers" not in off and not any("runs" in x for b in off["reasons"] for x in b["evidence"]), "off: no runs, no surprise numbers")

print("B2.2  THE TREE'S RECORDS")
loop.NUMBER_CONTEXT["on"] = True
on = loop.tree_in_report(given, led, brief)["added"]
ev = {x["record"]: x["runs"] for b in on["reasons"] + [on["ruled_out"]] for x in b["evidence"]}
for rid, run, cc, w, part in (("T45", "r011", "dctcp", [0.25, 0.75], "chosen"), ("T46", "r010", "dcqcn", [0.25, 0.75], "chosen"), ("S0", "r001", "dcqcn", [0.1, 0.3], "measured part")):
    got = (ev.get(rid) or [{}])[0]
    say(got.get("run") == run and got.get("cc") == cc and got.get("window") == w and got.get("part") == part, f"{rid}: {got}")
say(all(isinstance(v, list) for v in ev.values()), f"every record of the tree has its runs listed ({len(ev)} records; of no run: {[k for k, v in ev.items() if not v]})")

print("B2.3  THE HEADLINE")
nums = {x["number"]: x["records"] for x in on["surprise_numbers"]}
a, b = (nums.get("0.950909") or [{}])[0], (nums.get("362.171488") or [{}])[0]
say(a.get("run") == "r002" and b.get("run") == "r011", f"0.950909 -> {a.get('record')} {a.get('run')} {a.get('cc')} {a.get('window')}; 362.171488 -> {b.get('record')} {b.get('run')} {b.get('cc')} {b.get('window')}")
say(a.get("cc") and b.get("cc") and a.get("cc") != b.get("cc") and a.get("window") != b.get("window"), "the headline's two numbers: different algorithms and different windows")
say(all(len(v) <= 2 for v in nums.values()), f"every number of the surprise: {[(k, [r['record'] for r in v]) for k, v in nums.items()]}")
loop.NUMBER_CONTEXT["on"] = False

print("B2.4  START AND SERVER")
code, err, left = start(["--brief", "long-cable-compare-3", "--arm", "supervised", "--no-rival", "on", "--ideas", "on", "--number-context", "on", "--budget", "1"])
say(code != 0 and "--number-context on needs --report-tree on" in err and not left, "--number-context on without --report-tree: refused, no folder left")
code, err, left = start(["--brief", "harness_fixed", "--arm", "supervised", "--no-rival", "on", "--ideas", "on", "--report-tree", "on", "--number-context", "on", "--budget", "1"])
say(code != 0 and "--number-context on is for a brief of an RDMA network only" in err and not left, "--number-context on with a brief of no RDMA network: refused, no folder left")
base = {"brief": "long-cable-compare-3", "arm": "supervised", "no_rival": True, "ideas": True}
o = server({"on": {**base, "report_tree": True, "number_context": True}, "without the tree": {**base, "number_context": True},
            "not a boolean": {**base, "report_tree": True, "number_context": "on"}, "left out": {**base, "report_tree": True}})
cmd = lambda k: " ".join((o.get(k) or {}).get("cmd") or [])
ref = lambda k: (o.get(k) or {}).get("refused", [None])[0]
say("--number-context on" in cmd("on") and ref("without the tree") == 400 and ref("not a boolean") == 400 and "--number-context" not in cmd("left out"),
    "the server: sent with report_tree; refused without it or as a non-boolean; left out: not sent")
end()
