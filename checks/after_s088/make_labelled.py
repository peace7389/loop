"""A copy of s088 whose final report carries what B1, B2 and B3 add (--prediction-source, --number-context, --untested-label), for the page
check page_labels.py: the stored report with from and how in its prediction and the harness's "added" worked out again with the three
switches on. Written into a scratch copy's sessions as NEW_ID (without drafts.jsonl, calls.jsonl, live_call.json).
    python3 -I make_labelled.py SCRATCH_DIR PAGE_SESSIONS_DIR NEW_ID"""
import json, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import REAL, setup, session  # noqa: E402

dest, new = Path(sys.argv[2]), sys.argv[3]
loop, tools, rdma = setup(sys.argv[1])
meta, led, rep, brief = session(loop, tools, rdma, "s088")
loop.PRED_SOURCE["on"] = loop.NUMBER_CONTEXT["on"] = loop.UNTESTED_LABEL["on"] = True
how = "S1 (r002) gives 0.951 for DCQCN at 1 km and T45 gives 0.9525 for DCTCP at 1,000 km over 0.25-0.75 s, so DCTCP at 1 km should reach the same."
given = {k: rep[k] for k in ("surprise", "tree", "prediction", "lesson", "recommendation", "open_questions") if k in rep}
given["prediction"] = {**given["prediction"], "from": "Y30", "how": how}
out = {**rep, "prediction": given["prediction"], "added": loop.tree_in_report(given, led, brief)["added"]}
d = dest / new
shutil.rmtree(d, ignore_errors=True)
shutil.copytree(REAL / "sessions/s088", d,
                ignore=shutil.ignore_patterns("drafts.jsonl", "calls.jsonl", "live_call.json", "flowmon.xml"))
(d / "report.json").write_text(json.dumps(out, indent=1))
lines = (d / "ledger.jsonl").read_text().split("\n")   # the page reads the report from its ledger record: only that line is parsed and replaced
last = max(i for i, l in enumerate(lines) if '"type": "report"' in l and json.loads(l).get("type") == "report")
r = json.loads(lines[last]); r["body"] = out; lines[last] = json.dumps(r)
(d / "ledger.jsonl").write_text("\n".join(lines))
m = json.loads((d / "session.json").read_text())
if m.get("id") == "s088":
    m["id"] = new
(d / "session.json").write_text(json.dumps(m, indent=1))
a = out["added"]
print(f"{new}: prediction label {bool(a['prediction']['label'])}, surprise numbers {len(a['surprise_numbers'])}, explanation {a['explanation']['label']}")
