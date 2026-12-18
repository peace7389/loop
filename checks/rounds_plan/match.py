"""Baseline A6 by matching: a finding live at the end (open, working or parked) is accounted for by a researcher's own report line that
names its F id or cites one of its records R(f): its about ids; the run id of each S id there; for an E id whose experiment ran one
simulation, that S id and its run. Own lines: open_questions lines without "added by the harness" (listed), and the tree with the
surprise (explained). Ids are matched as whole words. Counts only; no text printed."""
import os, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
import sys, json, re
sys.path.insert(0, HERE)
from led import ledger, REAL
from fids import states, BASE
def ids_in(text):
    return {m.upper() if m[0] in "rR" else m for m in re.findall(r"\b(?:[A-Z]\d+|[rR]\d{3})\b", text)}
def r_of(L):
    sim_run = {r["id"]: r["body"].get("run_id") for r in L if r["type"] == "simulation"}
    exp_sims = {}
    for r in L:
        if r["type"] == "simulation":
            exp_sims.setdefault(r.get("parent"), []).append(r["id"])
    ev_exp = {r["id"]: r["body"].get("experiment") for r in L if r["type"] == "evidence"}
    def R(f):
        out = set(f["about"])
        for a in f["about"]:
            if a in sim_run and sim_run[a]:
                out.add(sim_run[a].upper())
            if a in ev_exp and len(exp_sims.get(ev_exp[a], [])) == 1:
                s = exp_sims[ev_exp[a]][0]
                out |= {s, (sim_run.get(s) or "").upper()} - {""}
        return out
    return R
tot = dict(live=0, fid=0, match=0, tree_match=0, tree_fid=0, oq_match=0)
print("sid  live  F-id  match  explained(tree)  listed(oq)  by_sup by_model(live)")
per = []
for sid in BASE:
    L = ledger(sid)
    st = states(L)
    live = [f for f in st.values() if f["status"] in ("open", "working", "parked")]
    rep = json.loads((REAL / sid / "report.json").read_text())
    oq = [q for q in rep.get("open_questions") or [] if isinstance(q, str) and "added by the harness" not in q]
    tree = json.dumps(rep.get("tree")) + " " + (rep.get("surprise") if isinstance(rep.get("surprise"), str) else "")
    oq_ids = [ids_in(q) for q in oq]
    tree_ids = ids_in(tree)
    R = r_of(L)
    c = dict(live=len(live), fid=0, match=0, tree_match=0, tree_fid=0, oq_match=0)
    for f in live:
        keys = R(f)
        in_oq_f = any(f["id"] in s for s in oq_ids)
        in_tree_f = f["id"] in tree_ids
        oq_m = in_oq_f or any(s & keys for s in oq_ids)
        tr_m = in_tree_f or bool(tree_ids & keys)
        c["fid"] += in_oq_f or in_tree_f
        c["tree_fid"] += in_tree_f
        c["match"] += oq_m or tr_m
        c["tree_match"] += tr_m
        c["oq_match"] += oq_m
    by_sup = sum(f["by"] == "supervisor" for f in live)
    print(f"{sid} {c['live']:4} {c['fid']:5} {c['match']:6} {c['tree_match']:8} {c['oq_match']:12} {by_sup:6} {c['live'] - by_sup:6}")
    per.append((sid, c))
    for k in tot:
        tot[k] += c[k]
print(tot)
print("F-id share", round(tot["fid"] / tot["live"], 3), "match share", round(tot["match"] / tot["live"], 3), "explained (tree, match) share", round(tot["tree_match"] / tot["live"], 3), "tree by F id", tot["tree_fid"])
import statistics as stt
print("per-session F-id share mean", round(stt.mean(c["fid"] / c["live"] for _, c in per), 3), "min", round(min(c["fid"] / c["live"] for _, c in per), 3))
print("per-session match share mean", round(stt.mean(c["match"] / c["live"] for _, c in per), 3), "min", round(min(c["match"] / c["live"] for _, c in per), 3))
print("per-session explained share mean", round(stt.mean(c["tree_match"] / c["live"] for _, c in per), 3), "min", round(min(c["tree_match"] / c["live"] for _, c in per), 3), "max", round(max(c["tree_match"] / c["live"] for _, c in per), 3))
