"""Per agent and step over the 18 baseline sessions: calls, seconds (mean, p90, max), prompt tokens (mean, max), completion tokens (mean).
calls.jsonl metadata only (led.calls_meta)."""
import os, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
import sys, statistics as st
sys.path.insert(0, HERE)
from led import calls_meta
from collections import defaultdict
BASE = "s088 s092 s093 s095 s096 s098 s099 s101 s102 s104 s105 s107 s108 s110 s111 s113 s114 s116".split()
g = defaultdict(list)
per_turn = defaultdict(lambda: defaultdict(float))
for sid in BASE:
    for c in calls_meta(sid):
        step = c["step"].get("step") if isinstance(c["step"], dict) else c["step"]
        u = c["usage"] or {}
        g[(c["agent"], step)].append((c["seconds"] or 0, u.get("prompt_tokens") or 0, u.get("completion_tokens") or 0, c["user_chars"], c["system_chars"], c["finish_reason"]))
        per_turn[(sid, c["turn"])][c["agent"]] += c["seconds"] or 0
def q(v, p):
    v = sorted(v); return v[min(len(v) - 1, int(p * len(v)))]
for k, v in sorted(g.items(), key=lambda kv: -sum(x[0] for x in kv[1])):
    s = [x[0] for x in v]; pt = [x[1] for x in v]; ct = [x[2] for x in v]; uc = [x[3] + x[4] for x in v]
    print(f"{k[0]:10} {k[1]:10} n={len(v):4} sec mean {st.mean(s):6.1f} p90 {q(s,.9):6.1f} max {max(s):6.1f} total_h {sum(s)/3600:5.2f} | prompt_tok mean {st.mean(pt):7.0f} max {max(pt):7} | out_tok mean {st.mean(ct):6.0f} | chars mean {st.mean(uc):7.0f} max {max(uc):7}")
# researcher replies by turn index position: first vs last
