"""The researcher's turn requests of s214-s220 rendered again with the operator's rules 1, 2 and 5 of the "compact record" (12-31):
1. the last 3 simulations stay in the rendered ledger as today; 2. an older simulation and what hangs on it becomes a card: the result row of the
rounds plan (section 2; rows.py's rule), plus at most two sentences by the researcher (not in the stored sessions: an allowance); 5. findings,
ideas and hypotheses stay in full.
What hangs on a simulation (the choices this file makes, listed in its report):
- a simulation record S (hidden in the text: its line and picture stand in its experiment's evidence record) is "older" unless it is one of the
  last KEEP simulation records of the ledger (new runs and reused ones alike, in ledger order);
- its evidence line and picture -> its card (a reused simulation: a short card "rNNN XN|reused");
- the experiment record, its design reviews and repairs (the review rounds of a test that then ran), its checks, its harness rulings
  (verdicts), the supervisor's looks at those rulings (test_look), and the harness's notes on any of them: dropped when every simulation of the
  experiment is older (the cards stand for them); kept in full while one of its simulations is among the last KEEP;
- a reading (what a tool returned) of a run all of whose simulation records are older: dropped;
- kept in full: ideas (why), hypotheses, drops, the claims that a reading shows an idea and the supervisor's answers (shown_by_reading), the
  supervisor's reviews of ideas (ground), design reviews of tests that never ran, the findings' close/park reviews, readings that name no single
  run (instrument), notes on anything else, malformed answers, the researcher's observations of each turn ("turn N your observations").
Head (findings, ideas list, brief, settings, budget, tolerance) and tail (tool results, new ids, the room) are the stored text, unchanged.
Readings keep today's forms (reading_forms over all the session's readings, as today's text shows them).
Self-check: with no compaction (KEEP = None) the rendering equals loop.render byte for byte on every request (printed per session).
Writes, per request, its parts (strings) to SCRATCH/parts_<sid>.jsonl for count.py; prints only sizes, never any text.
Usage: compact.py [SID ...]   (needs prefixes.json from reproduce.py)"""
import json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "rounds_plan"))
from common import loop, ledger, researcher_calls, setup, SIDS, SCRATCH, ledger_text   # noqa: E402
import rows   # noqa: E402  (the rounds plan's result row: load, shape, num, unusual)

KEEP = 3
BASE = "r001"
SENTENCE_CHARS = 400
LEGEND = ("EARLIER SIMULATIONS, ONE CARD EACH (every simulation but the last 3; columns separated by |): run id and its experiment | the settings that differ "
          f"from {BASE}, the defaults | goodput_frac and its change against {BASE} | local_frac cross_site_frac slowest_flow_frac | the shape of goodput over the "
          "measured part (steady, climbing, falling, collapsed) | unusual: counters that rose from 0 and measures that changed 2-fold or more against "
          f"{BASE} | your two sentences: what the run showed and which finding it bears on. detail(run) shows a run in full for one turn.")


def card_row(sid, run, xid, cache={}):
    """The result row of the rounds plan for one run against BASE; column 1 (!) left out, column 2 = run id and experiment id."""
    k = (sid, run)
    if k not in cache:
        c, cp, _ = rows.load(sid, BASE)
        m, p, w = rows.load(sid, run)
        diff = [f"{q} {rows.num(v) if isinstance(v, (int, float)) else v}" for q, v in p.items() if cp.get(q) != v and q not in ("name", "out", "topology", "flows")]
        g, d = m["goodput_frac"], m["goodput_frac"] - c["goodput_frac"]
        sh, _a, _b = rows.shape(w)
        cache[k] = (f"|{', '.join(diff) or 'as ' + BASE}|{rows.num(g)} {'+' if d >= 0 else '-'}{rows.num(abs(d))}|"
                    f"{rows.num(m.get('local_frac', 0))} {rows.num(m.get('cross_site_frac', 0))} {rows.num(m['slowest_flow_frac'])}|{sh}|" + ", ".join(rows.unusual(m, c)))
    return f"{run} {xid}" + cache[k]


def sentence_pool(L):
    """The allowance's text: 400-character pieces of the researcher's own observations in this session (its answers), cut at a space."""
    text = " ".join(" ".join(str((r.get("body") or {}).get("observations")).split()) for r in L if r.get("by") == "model" and (r.get("body") or {}).get("observations"))
    out, i = [], 0
    while i + SENTENCE_CHARS <= len(text):
        j = text.rfind(" ", i, i + SENTENCE_CHARS + 1)
        j = j if j > i else i + SENTENCE_CHARS
        out.append(text[i:j])
        i = j + 1
    return out or ["x" * SENTENCE_CHARS]


def classify(P, keep, kept_ids=None):
    """For a ledger prefix: the kept simulation ids, and for every record whether it is 'old' (it goes into the cards), 'kept_sim' (it hangs on one of
    the last simulations) or the part it stays in. kept_ids: the kept simulation records given by the caller (compact_r2.py); None: by keep, as before."""
    sims = [r for r in P if r["type"] == "simulation"]
    kept = set(kept_ids) if kept_ids is not None else {r["id"] for r in sims} if keep is None else {r["id"] for r in sims[-keep:]} if keep else set()
    by = {r["id"]: r for r in P}
    exp_sims = {}
    for s in sims:
        exp_sims.setdefault(s.get("parent"), []).append(s["id"])
    first_kept = min((i for i, r in enumerate(P) if r["id"] in kept), default=len(P))
    pos = {r["id"]: i for i, r in enumerate(P)}
    def exp_cat(xid):
        ss = exp_sims.get(xid)
        if ss:
            return "kept_sim" if any(s in kept for s in ss) else "old"
        return "kept_sim" if pos.get(xid, len(P)) >= first_kept else "old"   # an experiment with no simulation (none in these sessions)
    run_sims = {}
    for s in sims:
        run_sims.setdefault(s["body"].get("run_id"), []).append(s["id"])
    def review_exp(r):
        b = r["body"]
        h, t = b.get("for"), r["turn"]
        m = [x for x in P if x["type"] == "experiment" and x["turn"] == t and h in (x["body"].get("tests") or []) and pos[x["id"]] > pos[r["id"]]]
        return m[0]["id"] if m else None
    cat = {}
    def of(r, depth=0):
        if r["id"] in cat:
            return cat[r["id"]]
        t, b = r["type"], r.get("body") or {}
        if t == "simulation":
            c = "kept_sim" if r["id"] in kept else "old"
        elif t in ("experiment",):
            c = exp_cat(r["id"])
        elif t in ("evidence", "check", "verdict") and b.get("experiment") in exp_sims:
            c = exp_cat(b["experiment"])
        elif t == "review" and b.get("gate") == "test_look":
            v = by.get(b.get("verdict"))
            c = exp_cat(v["body"].get("experiment")) if v and v["body"].get("experiment") else "other"
        elif (t == "review" and b.get("round")) or t == "repair":
            rv = r if t == "review" else by.get(r.get("parent"))
            x = review_exp(rv) if rv else None
            c = exp_cat(x) if x else "review_unrun"
        elif t == "review" and b.get("gate") == "ground":
            c = "ground"
        elif t == "review" and b.get("gate") == "shown_by_reading" or t == "shown_by_reading":
            c = "shown"
        elif t == "result":
            q = by.get(r.get("parent"))
            a = ((q or {}).get("body") or {}).get("args")
            run = a.get("run_id") if isinstance(a, dict) else None
            if run and run in run_sims:
                c = "kept_sim" if any(s in kept for s in run_sims[run]) else "old"
            else:
                c = "reading_other"
        elif t == "why":
            c = "idea"
        elif t == "hypothesis":
            c = "hyp"
        elif t == "drop":
            c = "drop"
        elif t == "note":
            p = by.get(r.get("parent"))
            c = "note"
            if p is not None and r.get("by") == "harness" and depth < 6 and p["type"] in ("simulation", "experiment", "evidence", "check", "verdict", "review", "repair"):
                pc = of(p, depth + 1)
                c = pc if pc in ("old", "kept_sim") else "note"
        else:
            c = "other"
        cat[r["id"]] = c
        return c
    for r in P:
        of(r)
    return kept, cat


def render_compact(P, keep, sid, sentences=None, legend=True):
    """loop.render (arm supervised) with the rules applied: a list of (part, text) lines; joined with \\n it is the LEDGER part."""
    st = dict(loop.states(P)[0])
    for y, w in loop.why_states(P).items():
        st[y] = {**w, "stale": [], "idle": w["worth"] == "verify" and not any(r["type"] == "hypothesis" and r["body"].get("from_why") == y for r in P)}
    for y, v in loop.guess_refutations(P).items():
        if isinstance(st.get(y), dict) and st[y].get("worth") == "verify":
            hid = next((r["body"].get("for") for r in P if r["id"] == v), None)
            own = any(r["type"] == "hypothesis" and r["id"] == hid and r["body"].get("from_why") == y for r in P)
            st[y] = {**st[y], "worth": "refuted", "by": v, "through": "own" if own else "fit", "idle": False}
    by = {r["id"]: r for r in P}
    kept, cat = classify(P, keep)
    out, forms, seen = [], loop.reading_forms(P), set()
    sims_of = loop.line_sims(P)
    k_sent = [0]
    def card(s, xid):
        b = s["body"]
        if b.get("same_as"):   # a reused simulation: no new result, so no sentences
            return [("card_reused", f"{b.get('run_id')} {xid}|reused")]
        row = [("card_row", card_row(sid, b.get("run_id"), xid))]
        if sentences is not None:
            row.append(("card_sent", "|" + sentences[k_sent[0] % len(sentences)]))
            k_sent[0] += 1
        return row
    any_card = False
    for r in P:
        b = r.get("body") or {}
        if r["type"] == "notebook":
            continue
        if r.get("by") == "model" and b.get("observations"):
            out.append([("obs", f"turn {r['turn']} your observations: " + " ".join(str(b["observations"]).split())[:loop.CAP])])
        if r["type"] == "note" and r.get("by") == "model" and not b.get("requests"):
            continue
        c = cat.get(r["id"], "other")
        if r["type"] == "evidence" and loop.PICTURE["on"]:
            ls = list(zip(loop.ev_lines(r, P, sims_of), sims_of(r)))
            if keep is not None and all(s is not None and s["id"] not in kept for _, s in ls):
                for _, s in ls:
                    out.append(card(s, r["body"].get("experiment")))
                any_card = True
                continue
            lines = [("kept_sim", f"[{r['id']}] turn {r['turn']} evidence " + loop.shown(r, {}).split("\n", 1)[0])]
            for l, s in ls:
                if keep is not None and s is not None and s["id"] not in kept:
                    lines += [(p, ("    " if k == 0 else "") + t) for k, (p, t) in enumerate(card(s, r["body"].get("experiment")))]   # one card line (its parts joined in join)
                    any_card = True
                else:
                    lines += [("kept_sim", "    " + l)] + [("kept_sim", x) for x in loop.picture_block(s, by, seen, "      ")]
            out.append(lines)   # joined with \n between the evidence head and each simulation (a card's own parts on one line)
            continue
        if c == "old":
            continue
        if r["type"] == "result":
            out.append([(c, forms[r["id"]])])
        elif r["type"] == "instrument":
            out.append([(c, loop.instrument_line(r, newest=r["id"] == next((q["id"] for q in reversed(P) if q["type"] == "instrument"), None)))])
        elif r["type"] not in loop.HIDDEN:
            out.append([(c, f"[{r['id']}] turn {r['turn']} {r['type']} " + loop.shown(loop.ev_shown(r, P), st)[:loop.CAP])])
    nb = loop.notebook_block(P)
    if nb:
        out.append([("other", nb)])
    if any_card and legend:
        out.insert(0, [("legend", LEGEND)])
    return out


def join(lines):
    """The LEDGER text of render_compact's lines, and its characters by part (the separators counted with the part they follow)."""
    parts, chunks = {}, []
    for i, line in enumerate(lines):
        seg = []
        for j, (p, t) in enumerate(line):
            sep = "" if j == 0 else ("" if p in ("card_sent",) else "\n")   # a card's sentences on its own line
            seg.append(sep + t)
            parts[p] = parts.get(p, 0) + len(sep + t)
        chunks.append("".join(seg))
    text = "\n".join(chunks) or "(empty)"
    return text, parts


def by_part(lines):
    """Each part's own text (its lines joined), for counting tokens part by part."""
    d = {}
    for line in lines:
        for j, (p, t) in enumerate(line):
            d.setdefault(p, []).append(t)
    return {p: "\n".join(v) for p, v in d.items()}


def main(sids):
    pref = json.loads((HERE / "prefixes.json").read_text())
    for sid in sids:
        meta, brief, tg = setup(sid)
        L = ledger(sid)
        pool = sentence_pool(L)
        rows_by_n = {x["n"]: x for x in pref[sid]}
        same, n_calls = 0, 0
        f = open(SCRATCH / f"parts_{sid}.jsonl", "w")
        for c in researcher_calls(sid):
            x = rows_by_n[c["n"]]
            P, ls, le = L[:x["prefix"]], x["ledger_start"], x["ledger_end"]
            user = c["user"]
            nm = (lambda s: loop.named(s)) if loop.ONE_NAME["on"] else (lambda s: s)
            full_text, _ = join(render_compact(P, None, sid))
            n_calls += 1
            same += full_text == ledger_text(P)   # self-check: no compaction = today's rendering
            head, tail = user[:ls - len("\n\nLEDGER:\n")], user[le:]
            Ph = L[:x["head_prefix"]]
            tr = [r for r in L if r["type"] == "turn" and r["turn"] == c["turn"]]
            mode = tr[-1]["body"].get("last_turn") if tr else None
            fb = nm(loop.findings_block(Ph, c["turn"], mode))
            ib = nm(loop.ideas_block(Ph)) if loop.IDEAS["on"] else ""
            assert head.startswith(fb + ib), (sid, c["n"])
            rest = head[len(fb + ib):]
            pieces = {"untested": nm(loop.untested_part(Ph, mode)), "not_run": nm(loop.not_run_part(Ph, brief, mode)), "compared": nm(loop.lines_part(Ph, brief, mode)),
                      "missing": nm(loop.missing_part(Ph, c["turn"]))}
            for k_, v_ in pieces.items():
                assert not v_ or rest.count(v_) == 1, (sid, c["n"], k_)
            brief_etc = rest
            for v_ in pieces.values():
                brief_etc = brief_etc.replace(v_, "", 1) if v_ else brief_etc
            rec = {"sid": sid, "n": c["n"], "turn": c["turn"], "round": c["round"], "mode": mode, "prompt_tokens": (c["usage"] or {}).get("prompt_tokens"),
                   "draft_cut": "draft_ended_at" in (c["usage"] or {}),
                   "runs": sum(1 for r in P if r["type"] == "simulation" and not r["body"].get("same_as")), "sim_records": sum(1 for r in P if r["type"] == "simulation"),
                   "system": c["system"], "stored_user": user,
                   "head_findings": fb, "head_ideas": ib, "head_rest": rest, "head_brief_etc": brief_etc, **{f"head_{k_}": v_ for k_, v_ in pieces.items()},
                   "compared_lines": nm(loop.lines_part(Ph, brief, mode)).count("\n") - 2 if pieces["compared"] else 0, "tail": tail}
            for name, sent in (("c0", None), ("c400", pool)):
                lines = render_compact(P, KEEP, sid, sentences=sent)
                text, chars = join(lines)
                rec[f"user_{name}"] = nm(head + "\n\nLEDGER:\n" + text + tail)
                if name == "c400":
                    rec["parts400"] = {p: nm(t) for p, t in by_part(lines).items()}
                    rec["chars400"] = chars
                else:
                    rec["parts0"] = {p: nm(t) for p, t in by_part(lines).items()}
                    rec["chars0"] = chars
                    rec["cards"] = sum(1 for line in lines for p, _ in line if p == "card_row")
                    rec["cards_reused"] = sum(1 for line in lines for p, _ in line if p == "card_reused")
            # today's text by the same parts (no compaction), to show what the cards replace
            kept_all, cat_all = classify(P, KEEP)
            lines_today = render_compact(P, None, sid)
            rec["parts_today"] = {p: nm(t) for p, t in by_part(lines_today).items()}
            old_ids = [r for r in P if cat_all.get(r["id"]) == "old" and r["type"] not in loop.HIDDEN]
            rec["old_records"] = {}
            for r in old_ids:
                rec["old_records"][r["type"]] = rec["old_records"].get(r["type"], 0) + 1
            f.write(json.dumps(rec) + "\n")
            print(sid, c["n"], "turn", c["turn"], "runs", rec["runs"], "cards", rec["cards"], "+", rec["cards_reused"], "reused", "chars stored", len(user),
                  "compact", len(rec["user_c0"]), "with 400", len(rec["user_c400"]), flush=True)
        f.close()
        print(sid, "self-check (no compaction == loop.render):", same, "of", n_calls, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or SIDS)
