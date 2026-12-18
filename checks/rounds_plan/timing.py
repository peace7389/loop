"""Per session: wall time, simulation phases (experiment record -> its evidence record), model time by agent (calls.jsonl seconds only),
turns, largest request sizes. No text field of calls.jsonl is kept (led.calls_meta keeps sizes only)."""
import os, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
import sys, json, datetime as dt
sys.path.insert(0, HERE)
from led import ledger, calls_meta, REAL
from collections import defaultdict
BASE = "s088 s092 s093 s095 s096 s098 s099 s101 s102 s104 s105 s107 s108 s110 s111 s113 s114 s116".split()
T = lambda s: dt.datetime.fromisoformat(s)
rows = []
for sid in BASE:
    meta = json.loads((REAL / sid / "session.json").read_text())
    wall = (T(meta["ended"]) - T(meta["started"])).total_seconds()
    L = ledger(sid)
    ts = {r["id"]: r["ts"] for r in L}
    ev = {r["body"].get("experiment"): r["ts"] for r in L if r["type"] == "evidence"}
    simphase = 0.0
    nsim_new = 0
    for r in L:
        if r["type"] == "experiment" and r["id"] in ev:
            simphase += (T(ev[r["id"]]) - T(r["ts"])).total_seconds()
    runs = sorted({r["body"].get("run_id") for r in L if r["type"] == "simulation" and r["body"].get("run_id")})
    C = calls_meta(sid)
    by = defaultdict(lambda: [0, 0.0, 0, 0, 0])
    for c in C:
        b = by[c["agent"]]
        b[0] += 1; b[1] += c["seconds"] or 0
        u = c["usage"] or {}
        b[2] = max(b[2], u.get("prompt_tokens") or 0)
        b[3] = max(b[3], c["user_chars"] + c["system_chars"])
        b[4] += (u.get("completion_tokens") or 0)
    turns = meta.get("turns")
    rows.append(dict(sid=sid, wall=wall, turns=turns, runs=len(runs), simphase=simphase, res=by["researcher"][1], sup=by["supervisor"][1],
                     res_n=by["researcher"][0], sup_n=by["supervisor"][0], res_maxtok=by["researcher"][2], sup_maxtok=by["supervisor"][2],
                     res_maxch=by["researcher"][3], sup_maxch=by["supervisor"][3], res_out=by["researcher"][4], sup_out=by["supervisor"][4]))
print(f"{'sid':5} {'wall_h':>6} {'turns':>5} {'runs':>4} {'sim_h':>5} {'res_h':>5} {'sup_h':>5} {'resN':>4} {'supN':>4} {'resMaxTok':>9} {'supMaxTok':>9} {'resMaxCh':>8} {'supMaxCh':>8}")
for r in rows:
    print(f"{r['sid']:5} {r['wall']/3600:6.2f} {r['turns']:5} {r['runs']:4} {r['simphase']/3600:5.2f} {r['res']/3600:5.2f} {r['sup']/3600:5.2f} {r['res_n']:4} {r['sup_n']:4} {r['res_maxtok']:9} {r['sup_maxtok']:9} {r['res_maxch']:8} {r['sup_maxch']:8}")
import statistics as st
for k in ("wall", "simphase", "res", "sup", "turns", "res_n", "sup_n", "res_maxtok", "sup_maxtok", "res_maxch", "sup_maxch"):
    v = [r[k] for r in rows]
    print(k, "mean", round(st.mean(v), 1), "median", round(st.median(v), 1), "min", min(v), "max", max(v))
tot_turns = sum(r["turns"] for r in rows)
print("model seconds per turn (res+sup) over all 18:", round(sum(r["res"] + r["sup"] for r in rows) / tot_turns, 1), "res", round(sum(r["res"] for r in rows) / tot_turns, 1), "sup", round(sum(r["sup"] for r in rows) / tot_turns, 1))
print("total turns", tot_turns)
