"""Sizes (characters) of the parts of the researcher's turn requests (step reply), found by the harness's own headings. Only positions and
sizes are computed; no text is printed or kept."""
import os, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
import sys, json, statistics as st
from pathlib import Path
REAL = Path("/home/chunguck.kim/project/sessions")
BASE = "s088 s092 s093 s095 s096 s098 s099 s101 s102 s104 s105 s107 s108 s110 s111 s113 s114 s116".split()
HEADS = [("findings", "FINDINGS"), ("ideas", "IDEAS"), ("brief", "BRIEF:\n"), ("settings", "WHAT EACH SETTING OF THE BRIEF'S system IS"),
         ("fixed", "FIXED SETTINGS YOU MAY CHANGE, WITH A REASON:"), ("untested", "UNTESTED IDEAS BEHIND"), ("budget", "SIMULATION BUDGET:"),
         ("tolerance", "\n\nTOLERANCE:"), ("ledger", "\n\nLEDGER:\n"), ("tool_results", "\n\nTOOL RESULTS:"), ("goes_on", "\n\nTHIS TURN GOES ON"),
         ("new_ids", "\n\nNEW IDS:"), ("again", "\n\nYOUR ANSWER TO THIS TURN COULD NOT BE USED")]
def split(u):
    pos = []
    start = 0
    for name, h in HEADS:
        i = u.find(h, start) if name not in ("findings",) else (0 if u.startswith(h) else -1)
        if i >= 0:
            pos.append((i, name)); start = i + 1
    pos.sort()
    out = {}
    for k, (i, name) in enumerate(pos):
        j = pos[k + 1][0] if k + 1 < len(pos) else len(u)
        out[name] = j - i
    out["_total"] = len(u)
    out["_unassigned"] = len(u) - sum(v for k, v in out.items() if not k.startswith("_"))
    return out
allrows = []
for sid in BASE:
    best = None
    for line in open(REAL / sid / "calls.jsonl"):
        if not line.strip():
            continue
        r = json.loads(line)
        step = (r.get("step") or {}).get("step") if isinstance(r.get("step"), dict) else r.get("step")
        if r.get("agent") != "researcher" or step != "reply":
            r = None; continue
        parts = split(r.get("user") or "")
        meta = {"sid": sid, "turn": r.get("turn"), "prompt_tokens": (r.get("usage") or {}).get("prompt_tokens"), "system_chars": len(r.get("system") or ""), **parts}
        r = None
        allrows.append(meta)
        if best is None or meta["_total"] > best["_total"]:
            best = meta
    print(json.dumps(best))
names = [n for n, _ in HEADS]
print("mean over all", len(allrows), "replies:", {n: round(st.mean(x.get(n, 0) for x in allrows)) for n in names + ["_total", "system_chars", "prompt_tokens"]})
big = sorted(allrows, key=lambda x: -x["_total"])[:18]
print("mean over the 18 largest:", {n: round(st.mean(x.get(n, 0) for x in big)) for n in names + ["_total", "system_chars", "prompt_tokens"]})
first = [x for x in allrows if x["turn"] == 1]
print("turn 1 mean:", {n: round(st.mean(x.get(n, 0) for x in first)) for n in names + ["_total", "system_chars", "prompt_tokens"]})
