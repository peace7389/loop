"""From counts_<sid>.json (count.py): per session, the largest researcher request as stored and with the rules, the part that does not grow with
simulations, the tokens one more older simulation adds (its card's row; its two sentences as an allowance of 400 characters), the growth of the
parts kept in full (findings, ideas, hypotheses, ...), and how many simulations fit in 131,072 - 32,000 = 99,072 tokens. Numbers only.
Usage: analyze.py   (python3 -I; no third-party module)"""
import json, statistics as st
from pathlib import Path
HERE = Path(__file__).resolve().parent
SIDS = "s214 s215 s216 s217 s218 s219 s220".split()
ROOM = 131_072 - 32_000
GROW = ("head_findings", "head_ideas", "head_compared", "c0.idea", "c0.hyp", "c0.drop", "c0.shown", "c0.ground", "c0.obs", "c0.note", "c0.reading_other",
        "c0.review_unrun", "c0.other")
RULE5 = ("head_findings", "head_ideas", "c0.idea", "c0.hyp")


def fit(N_parts):
    """Least squares slope and intercept of y on x."""
    xs, ys = zip(*N_parts)
    mx, my = st.mean(xs), st.mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else 0.0
    return b, my - b * mx


def session(sid, m):
    C = json.loads((HERE / f"counts_{sid}.json").read_text())
    ok = [c for c in C if not c["draft_cut"]]
    usage_same = sum(c[m]["stored"] == c["prompt_tokens"] for c in ok) if m == "flash" else None
    big_stored = max(C, key=lambda c: c[m]["stored"])
    big = max(C, key=lambda c: c[m]["c0"])
    t = big[m]
    g = sum(t.get(k, 0) for k in GROW)
    cards = t.get("c0.card_row", 0) + t.get("c0.card_reused", 0)
    F = t["c0"] - g - cards
    row = t.get("c0.card_row", 0) / big["cards"] if big["cards"] else 0
    sent = t.get("c400.card_sent", 0) / big["cards"] if big["cards"] else 0
    runs, k_full = big["runs"], big["runs"] - big["cards"]
    u = t.get("c0.card_reused", 0) / runs
    gr = g / runs
    out = {"sid": sid, "calls": len(C), "usage_checked": (usage_same, len(ok)), "stored_max": big_stored[m]["stored"], "stored_max_turn": big_stored["turn"],
           "c0_at_stored_max": big_stored[m]["c0"], "c400_at_stored_max": big_stored[m]["c400"], "c0_max": t["c0"], "c400_max": t["c400"], "c0_max_turn": big["turn"],
           "c0_max_mode": big["mode"], "runs": runs, "cards": big["cards"], "cards_reused": big["cards_reused"], "kept_full_runs": k_full, "turns": max(c["turn"] for c in C),
           "fixed": F, "row": row, "sent400": sent, "reused_per_run": u,
           "grow_total": g, "grow_per_run": gr, "grow_parts": {k: t.get(k, 0) for k in GROW}, "kept_sim": t.get("c0.kept_sim", 0), "legend": t.get("c0.legend", 0),
           "system": t["system"], "head_brief_etc": t["head_brief_etc"], "tail": t["tail"], "head_not_run": t["head_not_run"], "head_missing": t["head_missing"],
           "template": t["c0"] - t["system"] - t["user_c0"], "compared_lines": big["compared_lines"], "old_records": big["old_records"],
           "today_kept_sim_at_max": t.get("today.kept_sim", 0)}
    out["kept_sim_max_over_calls"] = max(c[m].get("c0.kept_sim", 0) for c in C)
    # A: everything kept in full grows in proportion to the simulations run (G(N) = N * G/runs)
    for name, s in (("0", 0.0), ("400", sent)):
        per = row + s + gr + u
        out[f"fit_A_{name}"] = int((ROOM - F + k_full * (row + s)) // per)
        out[f"per_sim_A_{name}"] = per
    # A_max: as A, with the last 3 simulations in full at their largest over the session's requests (a conservative fixed part)
    Fm = F - out["kept_sim"] + out["kept_sim_max_over_calls"]
    out["fixed_max"] = Fm
    for name, s in (("0", 0.0), ("400", sent)):
        out[f"fit_Amax_{name}"] = int((ROOM - Fm + k_full * (row + s)) // (row + s + gr + u))
    # U: only the rule-5 parts (findings, ideas list, idea records, hypotheses) and the COMPARED list grow; every other kept part stays at its
    # measured size (as if the operator also compacts or bounds the ideas' reviews, notes, observations, ...): what the rules alone allow at best
    g5 = sum(t.get(k, 0) for k in RULE5 + ("head_compared",))
    out["grow5_per_run"] = g5 / runs
    for name, s in (("0", 0.0), ("400", sent)):
        out[f"fit_U_{name}"] = int((ROOM - F - (g - g5) + k_full * (row + s)) // (row + s + g5 / runs + u))
    # B: the kept parts' slope over the turns that still ran simulations (mode None), the last turns' extra as a constant
    pts = [(c["runs"], sum(c[m].get(k, 0) for k in GROW)) for c in C if c["mode"] is None and c["runs"] >= 2]
    b, a = fit(pts)
    out["slope_B"], out["extra_last_turns_B"] = b, g - (a + b * runs)
    for name, s in (("0", 0.0), ("400", sent)):
        # request(N) = F + (N - k)(row + s) + N u + [g + b (N - runs)]
        per = row + s + u + b
        out[f"fit_B_{name}"] = int((ROOM - F - g + b * runs + k_full * (row + s)) // per)
        out[f"per_sim_B_{name}"] = per
    # per turn: the rule-5 parts and all kept parts at the largest request, over its turns
    out["rule5_at_max"] = sum(t.get(k, 0) for k in RULE5)
    out["rule5_per_turn"] = out["rule5_at_max"] / big["turn"]
    out["grow_per_turn"] = g / big["turn"]
    out["runs_per_turn"] = runs / big["turn"]
    out["same_text_counts_both_models"] = all(c["flash"]["user_c0"] == c["qwen4"]["user_c0"] and c["flash"]["stored_user"] == c["qwen4"]["stored_user"] for c in C)
    out["qwen4_own_equals_compat"] = all(c["qwen4_own_equals_compat"] for c in C)
    return out


def main():
    res = {m: [session(s, m) for s in SIDS] for m in ("flash", "qwen4")}
    (HERE / "results.json").write_text(json.dumps(res, indent=1) + "\n")
    for m, R in res.items():
        print(f"== {m}")
        print("sid  calls usage=count  stored_max(turn)  rules_c0/c400 at that call  rules_c0_max(turn)  c400_max  fixed  kept_sim  row  sent400  reused/run  grow/run  grow_total  fitA0 fitA400  fitB0 fitB400")
        for r in R:
            print(r["sid"], r["calls"], r["usage_checked"], r["stored_max"], f"({r['stored_max_turn']})", r["c0_at_stored_max"], r["c400_at_stored_max"], r["c0_max"], f"({r['c0_max_turn']},{r['c0_max_mode']})",
                  r["c400_max"], r["fixed"], r["kept_sim"], round(r["row"], 1), round(r["sent400"], 1), round(r["reused_per_run"], 1), round(r["grow_per_run"], 1), r["grow_total"],
                  r["fit_A_0"], r["fit_A_400"], r["fit_B_0"], r["fit_B_400"])
        for k in ("fit_A_0", "fit_A_400", "fit_Amax_0", "fit_Amax_400", "fit_B_0", "fit_B_400", "fit_U_0", "fit_U_400"):
            v = [r[k] for r in R]
            print(k, "lowest", min(v), "median", st.median(v), "all", v)
    print("same text token counts in both tokenizers:", all(r["same_text_counts_both_models"] for r in res["flash"]), "| qwen4 own == compat:", all(r["qwen4_own_equals_compat"] for r in res["qwen4"]))


if __name__ == "__main__":
    main()
