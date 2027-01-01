"""--keep-run-prediction (the operator, 2027-01-01 ~22:12: "For tonight: keep a report that only this rule refuses, with the refusal noted"):
tests on this tree's harness, on s227's stored records (its report R1 as the researcher wrote it, the harness's additions taken out). No draft
record is read, no calls.jsonl is opened, no model is called, nothing is simulated.
    python3 -I test_keep_ran.py SCRATCH
K1  tree_problem: s227's report passes; with its prediction set to S0's case it is refused by the rule (switch off, and on without kept);
    switch on: kept, with the rule's words in kept; switch on with another fault too (an empty lesson): refused with that fault, nothing kept
K2  the loop (crash_replay.py on s227, stored answers): with --keep-run-prediction on, no exception escapes, the session ends with a report, and
    a report the rule alone refused is kept with a note that quotes the rule; session.json's flags say keep_run_prediction
K3  start: loop.py refuses --keep-run-prediction on without --report-tree on, leaving no folder"""
import json, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "after_s088"))
import common  # noqa: E402
from common import say, end, TREE, PY  # noqa: E402

SCR = Path(sys.argv[1]).resolve()
loop, tools, rdma = common.setup(SCR / "u")
meta, L, rep_json, brief = common.session(loop, tools, rdma, "s227")
loop.LEDGER = SCR / "appended.jsonl"
R = next(r for r in L if r["type"] == "report")
before = [r for r in L if r is not R and (r["turn"] < R["turn"] or r["type"] != "note")]
report = {k: v for k, v in R["body"].items() if k not in ("added", "agreement", "observations", "picture", "dropped_findings")}
ids = {r["id"] for r in before}

print("K1 tree_problem")
say(loop.tree_problem(report, brief, ids, before) is None, "s227's report as written passes")
S0 = next(r for r in before if r["type"] == "simulation")
ran_rep = {**report, "prediction": {**report["prediction"], "params": {k: (S0["body"]["params"] or {}).get(k) for k in brief["knobs"]}}}
loop.KEEP_RAN["on"] = False
why = loop.tree_problem(ran_rep, brief, ids, before, kept=[])
say(bool(why) and why.startswith(loop.RAN_WORDS) and "(S0)" in why, f"its prediction set to S0's case: refused by the rule, switch off ({why!r:.90})")
loop.KEEP_RAN["on"] = True
say(loop.tree_problem(ran_rep, brief, ids, before) == why, "switch on, but no kept list given: refused as before")
kept = []
say(loop.tree_problem(ran_rep, brief, ids, before, kept=kept) is None and kept == [why], "switch on: accepted, the rule's words kept for the note")
kept = []
bad = loop.tree_problem({**ran_rep, "lesson": ""}, brief, ids, before, kept=kept)
say(bool(bad) and bad.startswith("report.lesson") and kept == [], f"switch on, with an empty lesson too: refused for the lesson, nothing kept ({bad!r:.60})")
loop.KEEP_RAN["on"] = False

print("K2 the loop")
out = subprocess.run([PY, "-I", str(TREE / "checks/after_s116/crash_replay.py"), str(SCR / "r"), "s227", "--keep-run-prediction", "on"],
                     capture_output=True, text=True, timeout=900, cwd=TREE / "checks/after_s116").stdout
res = next((x for x in out.splitlines() if x.startswith("RESULT")), "RESULT none")
d = SCR / "r/home/project/sessions/s227"
LL = [json.loads(x) for x in open(d / "ledger.jsonl") if x.strip()]
nts = [r["body"].get("text", "") for r in LL if r["type"] == "note"]
fl = json.loads((d / "session.json").read_text()).get("flags", {})
say(res.startswith("RESULT PASS"), f"the replay: {res[:80]}")
say((d / "report.json").is_file() and any(r["type"] == "report" for r in LL), "it ends with a report")
kn = [x for x in nts if "accepted although " + loop.RAN_WORDS in x]
say(len(kn) == 1, f"the report the rule alone refused is kept, with a note quoting the rule ({len(kn)})")
say(fl.get("keep_run_prediction") is True, "session.json's flags: keep_run_prediction")

print("K3 start")
h = SCR / "k3"
(h / "project").mkdir(parents=True, exist_ok=True)
import shutil, os
shutil.rmtree(h / "project/harness", ignore_errors=True)
shutil.copytree(TREE / "harness", h / "project/harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
if not (h / "project/briefs").exists():
    os.symlink(common.REAL / "briefs", h / "project/briefs")
p = subprocess.run([PY, str(h / "project/harness/loop.py"), "--session", "sk3", "--brief", "long-cable-multi-flow-30", "--keep-run-prediction", "on"],
                   capture_output=True, text=True, timeout=120, env={**os.environ, "HOME": str(h)}, cwd=h / "project/harness")
say(p.returncode != 0 and "--keep-run-prediction on needs --report-tree on" in p.stderr and not (h / "project/sessions/sk3").exists(),
    "without --report-tree on: refused, no folder left")
end()
