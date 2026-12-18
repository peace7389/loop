"""The researcher's instructions as sent with s116's flags and the bundle's eight switches (as measure_texts.py builds them); nothing is sent:
requests is replaced before the harness is imported."""
import os, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
import sys, json
sys.path.insert(0, HERE + "/../after_s088")
import requests
def no(*a, **k): raise RuntimeError("nothing is sent")
requests.get = requests.post = no
import common
loop, tools, rdma = common.setup(tempfile.mkdtemp(prefix="rounds_plan_"))
tools.run_many = no
EIGHT = ("KEEP_OPEN", "SHOWN_SAME", "REPORT_LINES", "NOT_RUN", "GAP_LIMIT", "EVIDENCE_CHECKS", "RUN_LABELS", "CLOSE_PART")
schema, sent, brief = common.texts(loop, tools, rdma, "s116", extra=EIGHT)
print(len(sent))
open(HERE + "/instructions_bundle.txt", "w").write(sent)
open(HERE + "/schema_bundle.json", "w").write(json.dumps(schema, indent=1))
print("schema chars", len(json.dumps(schema)))
