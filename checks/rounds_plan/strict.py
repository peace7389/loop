"""Variant of match.py: the session's default run (run r001, its S id, and evidence/experiment ids of an experiment that ran only it) is not a
matching key, so a line citing the default run no longer matches every finding resting on it. Counts only; no text printed."""
import os, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
import sys, json, re
sys.path.insert(0, HERE)
from led import ledger, REAL
from fids import states, BASE
def ids_in(text):
    return {m.upper() if m[0] in "rR" else m for m in re.findall(r"\b(?:[A-Z]\d+|[rR]\d{3})\b", text)}
tot = dict(live=0, match=0, tree_match=0)
for sid in BASE:
    L = ledger(sid)
    sim_run = {r["id"]: (r["body"].get("run_id") or "").upper() for r in L if r["type"] == "simulation"}
    exp_sims = {}
    for r in L:
        if r["type"] == "simulation":
            exp_sims.setdefault(r.get("parent"), []).append(r["id"])
    ev_exp = {r["id"]: r["body"].get("experiment") for r in L if r["type"] == "evidence"}
    base_s = {s for s, run in sim_run.items() if run == "R001"}
    base_x = {x for x, ss in exp_sims.items() if set(ss) <= base_s}
    drop = base_s | {"R001"} | base_x | {e for e, x in ev_exp.items() if x in base_x}
    def R(f):
        out = set(f["about"])
        for a in f["about"]:
            if a in sim_run and sim_run[a]:
                out.add(sim_run[a])
            if a in ev_exp and len(exp_sims.get(ev_exp[a], [])) == 1:
                s = exp_sims[ev_exp[a]][0]
                out |= {s, sim_run.get(s) or ""} - {""}
        return out - drop
    live = [f for f in states(L).values() if f["status"] in ("open", "working", "parked")]
    rep = json.loads((REAL / sid / "report.json").read_text())
    oq = [q for q in rep.get("open_questions") or [] if isinstance(q, str) and "added by the harness" not in q]
    tree_ids = ids_in(json.dumps(rep.get("tree")) + " " + (rep.get("surprise") if isinstance(rep.get("surprise"), str) else ""))
    oq_ids = [ids_in(q) for q in oq]
    m = t = 0
    for f in live:
        k = R(f)
        tr = f["id"] in tree_ids or bool(tree_ids & k)
        oqm = any(f["id"] in s for s in oq_ids) or any(s & k for s in oq_ids)
        m += tr or oqm; t += tr
    tot["live"] += len(live); tot["match"] += m; tot["tree_match"] += t
    print(sid, len(live), m, t, sorted(drop)[:4])
print(tot, "accounted", round(tot["match"] / tot["live"], 3), "explained", round(tot["tree_match"] / tot["live"], 3))
