"""Characters of the readings as the harness shows them (loop.reading_forms) in each session's largest researcher request:
ledger records (drafts skipped) written before that call. Sizes only; nothing is printed but numbers."""
import os, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
import sys, statistics as st, io, contextlib
from datetime import datetime
sys.path.insert(0, HERE + "/../after_s088")
sys.path.insert(0, HERE)
import requests
def no(*a, **k): raise RuntimeError("nothing is sent")
requests.get = requests.post = no
import common
with contextlib.redirect_stdout(io.StringIO()):
    loop, tools, rdma = common.setup(tempfile.mkdtemp(prefix="rounds_plan_"))
from led import ledger, calls_meta
BASE = "s088 s092 s093 s095 s096 s098 s099 s101 s102 s104 s105 s107 s108 s110 s111 s113 s114 s116".split()
def t(x):
    if isinstance(x, (int, float)): return float(x)
    return datetime.fromisoformat(str(x).replace("Z", "+00:00")).timestamp()
rows = []
for sid in BASE:
    L = ledger(sid)
    c = [m for m in calls_meta(sid) if m["agent"] == "researcher" and ((m["step"] or {}).get("step") if isinstance(m["step"], dict) else m["step"]) == "reply"]
    b = max(c, key=lambda m: m["user_chars"])
    upto = [r for r in L if r.get("ts") is not None and t(r["ts"]) < t(b["at"])]
    forms = loop.reading_forms(upto)
    res = [r for r in upto if r["type"] == "result"]
    raw = sum(min(len(str(r["body"].get("result"))), loop.CAP) for r in res)
    shown = sum(len(v) for v in forms.values())
    rows.append((sid, b["turn"], b["user_chars"], len(res), raw, shown))
    print(sid, "turn", b["turn"], "user", b["user_chars"], "readings", len(res), "raw", raw, "shown", shown)
print("mean shown", round(st.mean(r[5] for r in rows)), "min", min(r[5] for r in rows), "max", max(r[5] for r in rows), "| mean user", round(st.mean(r[2] for r in rows)), "| mean readings", round(st.mean(r[3] for r in rows), 1))
