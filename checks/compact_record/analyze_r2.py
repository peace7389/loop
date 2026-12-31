"""Rule set 2 (compact_r2.py): from counts_<sid>_r2.json (or _r2s.json, the seen-once variant) the largest researcher request as stored and with
the rules, the part that does not grow with simulations, what one more simulation adds, and how many simulations fit in 131,072 - 32,000 =
99,072 tokens. Numbers only. Writes results_r2.json (results_r2s.json). Usage: analyze_r2.py [--suffix _r2s]   (python3 -I)
The model: request(N) = F + (N - 3) (row + s + o) + N (g5 + u), where per older new run: its card's row, its sentences s (0 or the 400-character
allowance), o = the one-line outcomes of the older records per older run; per run: g5 = the parts kept in full the whole session (findings list,
ideas list, idea records, hypotheses, drops, COMPARED) and u = the reused cards; F = all the rest of the largest request (instructions,
template, brief and settings, tail, legend, and the window from the cut on: the last 3 new runs in full with what hangs on them and every
record after the cut). At N = the session's runs it gives the measured request. Conservative: that window at its largest over the session's
requests. The decomposition is taken at the session's last turn (its largest request there), where all the growth stands; the largest request
of the session is reported beside it (in two sessions it is in mid-session, where the window holds long readings and few runs are older)."""
import json, statistics as st, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
SIDS = "s214 s215 s216 s217 s218 s219 s220".split()
ROOM = 131_072 - 32_000
G5 = ("head_findings", "head_ideas", "head_compared", "c0.idea", "c0.hyp", "c0.drop")
RULE5 = ("head_findings", "head_ideas", "c0.idea", "c0.hyp")


def window(t):
    """The window from the cut on, in tokens: the last 3 new runs with what hangs on them, and every other record after the cut (or not yet shown)."""
    return sum(v for k, v in t.items() if k == "c0.kept_sim" or k.startswith("c0.recent_") or k == "c0.fresh")


def session(sid, m, suffix):
    C = json.loads((HERE / f"counts_{sid}{suffix}.json").read_text())
    big_stored = max(C, key=lambda c: c[m]["stored"])
    largest = max(C, key=lambda c: c[m]["c0"])
    last_turn = max(c["turn"] for c in C)
    big = max((c for c in C if c["turn"] == last_turn), key=lambda c: c[m]["c0"])   # the decomposition and the fit: the session's last turn (all growth in it)
    t = big[m]
    g5 = sum(t.get(k, 0) for k in G5)
    oc = t.get("c0.outcome", 0)
    rows = t.get("c0.card_row", 0)
    reused = t.get("c0.card_reused", 0)
    F = t["c0"] - g5 - oc - rows - reused
    cards, runs = big["cards"], big["runs"]
    row = rows / cards if cards else 0
    sent = t.get("c400.card_sent", 0) / cards if cards else 0
    o = oc / cards if cards else 0
    u = reused / runs
    gr = g5 / runs
    k = runs - cards
    W = window(t)
    Wmax = max(window(c[m]) for c in C)
    out = {"sid": sid, "calls": len(C), "stored_max": big_stored[m]["stored"], "stored_max_turn": big_stored["turn"], "c0_at_stored_max": big_stored[m]["c0"],
           "c400_at_stored_max": big_stored[m]["c400"], "c0_max": largest[m]["c0"], "c400_max": largest[m]["c400"], "c0_max_turn": largest["turn"], "c0_max_mode": largest["mode"],
           "c0_last": t["c0"], "c400_last": t["c400"], "last_turn": big["turn"], "last_mode": big["mode"],
           "runs": runs, "cards": cards, "cards_reused": big["cards_reused"], "kept_full_runs": k, "fixed": F, "row": row, "sent400": sent,
           "outcome_tokens": oc, "outcome_lines": big.get("outcome_lines"), "outcome_per_line": oc / big["outcome_lines"] if big.get("outcome_lines") else 0,
           "outcome_per_older_run": o, "reused_per_run": u, "g5_total": g5, "g5_per_run": gr, "rule5_per_turn": sum(t.get(x, 0) for x in RULE5) / big["turn"],
           "g5_parts": {x: t.get(x, 0) for x in G5}, "window": W, "window_max_over_calls": Wmax,
           "window_parts": {x: v for x, v in t.items() if x == "c0.kept_sim" or x.startswith("c0.recent_") or x == "c0.fresh"},
           "system": t["system"], "template": t["c0"] - t["system"] - t["user_c0"], "head_brief_etc": t["head_brief_etc"], "tail": t["tail"], "legend": t.get("c0.legend", 0),
           "older_kinds": big.get("older_kinds"), "old_records": big.get("old_records"), "cut": big.get("cut"), "fresh_records": big.get("fresh_records"),
           "kept_sim_records": big.get("kept_sim_records")}
    for name, s in (("0", 0.0), ("400", sent)):
        per_old, per_run = row + s + o, gr + u
        out[f"per_sim_{name}"] = per_old + per_run
        out[f"fit_{name}"] = int((ROOM - F + k * per_old) // (per_old + per_run))
        out[f"fit_cons_{name}"] = int((ROOM - (F - W + Wmax) + k * per_old) // (per_old + per_run))
    return out


def stress(R):
    """Not the agreed measure: each session's growth with the largest window of ANY session's request (a pessimistic bound)."""
    wmax = max(r["window_max_over_calls"] for r in R)
    for r in R:
        for name, s in (("0", 0.0), ("400", r["sent400"])):
            per_old, per_run = r["row"] + s + r["outcome_per_older_run"], r["g5_per_run"] + r["reused_per_run"]
            r[f"fit_stress_{name}"] = int((ROOM - (r["fixed"] - r["window"] + wmax) + r["kept_full_runs"] * per_old) // (per_old + per_run))
    return wmax


def main(suffix):
    res = {m: [session(s, m, suffix) for s in SIDS] for m in ("flash", "qwen4")}
    wmax = {m: stress(R) for m, R in res.items()}
    (HERE / f"results{suffix}.json").write_text(json.dumps(res, indent=1) + "\n")
    for m, R in res.items():
        print(f"== {m} ({suffix}); stress: the largest window of any request, {wmax[m]}, in every session")
        print("sid stored_max(turn) | rules c0/c400 at that call | rules c0/c400 max (turn) | last turn c0/c400 (turn) | fixed window(max) | row sent400 outcome/older-run (lines, tok/line) reused/run g5/run | per-sim 0/400 | fit 0/400 | cons 0/400")
        for r in R:
            print(r["sid"], r["stored_max"], f"({r['stored_max_turn']})", "|", r["c0_at_stored_max"], r["c400_at_stored_max"], "|", r["c0_max"], r["c400_max"], f"({r['c0_max_turn']},{r['c0_max_mode']})", "|",
                  r["c0_last"], r["c400_last"], f"({r['last_turn']},{r['last_mode']})", "|", r["fixed"], r["window"], f"({r['window_max_over_calls']})", "|", round(r["row"], 1), round(r["sent400"], 1), round(r["outcome_per_older_run"], 1),
                  f"({r['outcome_lines']}, {round(r['outcome_per_line'], 1)})", round(r["reused_per_run"], 1), round(r["g5_per_run"]), "|", round(r["per_sim_0"]), round(r["per_sim_400"]), "|",
                  r["fit_0"], r["fit_400"], "|", r["fit_cons_0"], r["fit_cons_400"])
        for k in ("fit_0", "fit_400", "fit_cons_0", "fit_cons_400", "fit_stress_0", "fit_stress_400"):
            v = [r[k] for r in R]
            print(k, "lowest", min(v), "median", st.median(v), "all", v)


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[a.index("--suffix") + 1] if "--suffix" in a else "_r2")
