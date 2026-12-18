"""For the 18 baseline reports: which findings were open, working or parked at the end (from the ledger's finding and decision records,
as finding_states reads them), and which of them the researcher's own report lines name by F id. Own lines: open_questions lines without
"added by the harness", the tree's texts (size/reasons/evidence says/ruled_out), the surprise. Counts only; no text printed."""
import os, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
import sys, json, re
sys.path.insert(0, HERE)
from led import ledger, REAL
BASE = "s088 s092 s093 s095 s096 s098 s099 s101 s102 s104 s105 s107 s108 s110 s111 s113 s114 s116".split()
ACTIONS = {"work": "working", "park": "parked", "close": "closed", "same_as": "same_as"}
def states(L):
    out = {}
    for r in L:
        b = r.get("body") or {}
        if r["type"] == "finding":
            out[r["id"]] = {"id": r["id"], "by": r.get("by"), "turn": r["turn"], "about": list(b.get("about") or []), "status": "open"}
        elif r["type"] == "decision" and b.get("for") in out and b.get("action") in ACTIONS:
            out[b["for"]]["status"] = ACTIONS[b["action"]]
        elif r["type"] == "decision" and b.get("for") in out and b.get("action") == "reopen" and r.get("by") == "harness":
            out[b["for"]]["status"] = "open"
    return out
def own_lines(rep):
    oq = [q for q in rep.get("open_questions") or [] if isinstance(q, str)]
    own_oq = [q for q in oq if "added by the harness" not in q]
    added_oq = [q for q in oq if "added by the harness" in q]
    tree = rep.get("tree")
    tree_txt = json.dumps(tree) if tree is not None else ""
    surprise = rep.get("surprise") if isinstance(rep.get("surprise"), str) else ""
    return own_oq, added_oq, tree_txt, surprise
FID = re.compile(r"\bF(\d+)\b")
tot = {"live": 0, "named_oq": 0, "named_any": 0}
rows = []
for sid in BASE:
    L = ledger(sid)
    st = states(L)
    live = [f for f in st.values() if f["status"] in ("open", "working", "parked")]
    rep = json.loads((REAL / sid / "report.json").read_text())
    own_oq, added_oq, tree_txt, surprise = own_lines(rep)
    in_oq = {"F" + m for q in own_oq for m in FID.findall(q)}
    in_tree = {"F" + m for m in FID.findall(tree_txt)}
    in_sur = {"F" + m for m in FID.findall(surprise)}
    added = {"F" + m for q in added_oq for m in FID.findall(q.split(":")[0])}
    named_oq = [f["id"] for f in live if f["id"] in in_oq]
    named_any = [f["id"] for f in live if f["id"] in (in_oq | in_tree | in_sur)]
    n_lines = len(own_oq)
    lines_with_f = sum(1 for q in own_oq if FID.search(q))
    rows.append((sid, len(st), len(live), sum(f["status"] == "parked" for f in live), len(named_oq), len(named_any), len(added & {f["id"] for f in live}), n_lines, lines_with_f, len(in_tree), len(in_sur)))
    tot["live"] += len(live); tot["named_oq"] += len(named_oq); tot["named_any"] += len(named_any)
print("sid  findings live(parked) named_in_own_oq named_in_own_any harness_added own_oq_lines own_oq_lines_with_F F_in_tree F_in_surprise")
for r in rows:
    print(f"{r[0]} {r[1]:3} {r[2]:3}({r[3]}) {r[4]:3} {r[5]:3} {r[6]:3} {r[7]:3} {r[8]:3} {r[9]:3} {r[10]:3}")
print(tot, "share oq", round(tot["named_oq"] / tot["live"], 3), "share any", round(tot["named_any"] / tot["live"], 3))
