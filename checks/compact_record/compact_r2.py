"""Rule set 2 of the compact record (the operator's answers of 12-31 17:00), beside rule set 1 (compact.py, kept as it was):
- choice 1: the LAST 3 NEW RUNS stay in full with what hangs on them, as today. The cut: the position of the earliest of their simulation records.
  A simulation record before the cut is older (a reused one becomes "rNNN XN|reused"); every simulation record from the cut on (reused ones
  included) stays in full.
- choice 3: the records neither rule names (the supervisor's reviews of ideas, the claims that a reading shows an idea and the supervisor's
  answers, the reviews and repairs of tests that never ran, the notes not tied to a simulation, the researcher's observations of each turn,
  instruments with their reviews and readings, malformed answers, the reviews of closes and parks) leave the window when they stand before the
  cut; each keeps ONE line with its outcome where it has one (outcome() below gives the line and the kind), nothing otherwise.
- everything else as rule set 1: cards (rows.py's row against r001, column 2 = run id + experiment id, reused cards, the legend), what hangs on a
  simulation (its line and picture, the readings of its run when every simulation record of the run is older, its experiment's records when
  every simulation of the experiment is older), findings, ideas, hypotheses and drops in full, readings in today's forms, head and tail unchanged.
--seen-once (a variant, not the operator's rule): besides, every record not yet shown in an earlier turn request of the session (written after
  the previous reply request's ledger prefix) stays in full in this request.
Self-check: with no compaction the rendering equals loop.render byte for byte on every request (printed per session).
--readings-by-position (a variant, not the operator's rule): a reading of an older run stands by its own place in the ledger: in full while it is
  after the cut (as the records of choice 3), nothing once the cut passes it (it hangs on its run's card).
Writes SCRATCH/parts_<sid>_r2.jsonl (_r2s.jsonl with --seen-once, _r2p.jsonl with --readings-by-position) for count.py --suffix; prints only
sizes and counts, never any text.
Usage: compact_r2.py [--seen-once | --readings-by-position] [SID ...]   (needs prefixes.json from reproduce.py)"""
import json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import compact as K   # noqa: E402
from common import loop, ledger, researcher_calls, setup, SIDS, SCRATCH, ledger_text   # noqa: E402

KEEP = 3
READ_POS = {"on": False}   # --readings-by-position
C3 = ("ground", "shown", "review_unrun", "note", "reading_other", "other")   # rule set 1's parts that neither rule names


def outcome(r):
    """(kind, its one line or None) of an older record that neither rule names: the line only where the record has an outcome."""
    t, b, rid = r["type"], r.get("body") or {}, r["id"]
    if t == "review" and b.get("gate") == "ground":
        if b.get("decision") == "sent_back":
            ab = [str(x) for x in (b.get("about") or [])]
            about = f" about {', '.join(ab[:3])}{', ...' if len(ab) > 3 else ''}" if ab else ""
            return "idea review (not accepted)", f"[{rid}] review of a guess{about}: not accepted ({b.get('defect')})"
        out = ("accepted unread" if b.get("unread") else "sound" if b.get("defect") == "none" else f"accepted with a warning ({b.get('defect')})" if b.get("warning")
               else f"accepted, still objected ({b.get('defect')})")
        return "idea review", f"[{rid}] review of {b.get('for')}: {out}"
    if t == "shown_by_reading":
        return "reading-shows claim", None
    if t == "review" and b.get("gate") == "shown_by_reading":
        return "reading-shows answer", f"[{rid}] review of {b.get('for')} ({b.get('reading')} shows {b.get('guess')} {loop.SHOWS.get(b.get('shows'), 'holds')}): {b.get('answer')}"
    if t == "review" and b.get("round"):
        return "review of a test never run", f"[{rid}] review of the test of {b.get('for')}: {str(b.get('decision')).replace('_', ' ')}"
    if t == "repair":
        return "repair of a test never run", None
    if t == "review" and b.get("gate") in ("close", "park"):
        return f"{b['gate']} review", f"[{rid}] review of the {b['gate']} {b.get('for')} of {b.get('finding')}: {b.get('answer')}"
    if t == "review" and b.get("gate") == "instrument":
        return "instrument review", f"[{rid}] review of {b.get('for')}: {'approved' if b.get('decision') == 'approved' else 'sent back'}"
    if t == "instrument":
        return "instrument", None
    if t == "result":   # an instrument's reading (the only readings that name no single run here)
        o = b.get("outcome") if isinstance(b.get("outcome"), dict) else {}
        if str(o.get("build", "")).startswith("ok"):
            runs = [x for x in o.get("runs") or [] if isinstance(x, dict)]
            kept = [str(x.get("run")) for x in runs if x.get("kept")]
            gone = [str(x.get("run")) for x in runs if not x.get("kept")]
            out = "built" + (f", kept for {', '.join(kept)}" if kept else "") + (f", thrown away for {', '.join(gone)}" if gone else "")
        elif o.get("build"):
            out = "build failed"
        elif o.get("dropped") or o.get("as"):
            out = "not run"
        else:
            out = "not built"
        return "instrument reading", f"[{rid}] instrument {b.get('instrument')}: {out}"
    if t == "malformed":
        return "malformed answer", f"[{rid}] answer not used"
    if t == "note" and r.get("by") == "model":
        return "requests-only note", None
    if t == "note":
        text = str(b.get("text", "")) if isinstance(b, dict) else ""
        m = re.match(r"refused part of the answer: (.*?)\. Reason:", text, re.S)
        if m:
            return "note: refused part", f"[{rid}] refused: {' '.join(m.group(1).split(' (')[0].split())[:40]}"
        m = re.match(r"the test of (H\d+) is not run and (H\d+) stays open", text)
        if m:
            return "note: test not run", f"[{rid}] the test of {m.group(1)}: not run, {m.group(2)} stays open"
        m = re.match(r"the test of (H\d+) is not run", text)
        if m:
            return "note: test not run", f"[{rid}] the test of {m.group(1)}: not run"
        m = re.match(r"([HY]\d+) stays open", text)
        if m:
            return "note: stays open", f"[{rid}] {m.group(1)}: stays open"
        m = re.match(r"simulation (\S+) of (X\d+) has the same settings and seed as (S\d+) \(run (r\d+)\)", text)
        if m:
            return "note: simulation reused", f"[{rid}] {m.group(1)} of {m.group(2)}: same as {m.group(3)} ({m.group(4)})"
        if text.startswith("a finding of the supervisor was left out"):
            return "note: finding left out", f"[{rid}] a finding of the supervisor: left out"
        m = re.match(r"decision for (F\d+): left out", text)
        if m:
            return "note: decision not recorded", f"[{rid}] decision for {m.group(1)}: not recorded"
        m = re.search(r"says again what (Y\d+) says", text)
        if text.startswith("your guess") and m:
            return "note: idea joined", f"[{rid}] a guess joined to {m.group(1)}"
        if text.startswith("report: open_questions did not name"):
            return "note: report", f"[{rid}] report: open questions added"
        return "note: other", None
    return f"other: {t}", None


def classify_r2(P, fresh=frozenset()):
    """Rule set 2: (kept simulation ids, categories, the cut). Categories as rule set 1's (K.classify with the kept simulations given), and 'older'
    for a record of C3 before the cut; with fresh (--seen-once) a record not yet shown stays ('fresh' where rule set 1 would have dropped it)."""
    sims = [r for r in P if r["type"] == "simulation"]
    new = [s for s in sims if not s["body"].get("same_as")]
    pos = {r["id"]: i for i, r in enumerate(P)}
    cut = min((pos[s["id"]] for s in new[-KEEP:]), default=0)
    kept = {s["id"] for s in sims if pos[s["id"]] >= cut or s["id"] in fresh}
    _, cat = K.classify(P, KEEP, kept_ids=kept)
    for r in P:
        c = cat[r["id"]]
        if c in C3 and pos[r["id"]] < cut and r["id"] not in fresh:
            cat[r["id"]] = "older"
        elif c == "old" and r["id"] in fresh:
            cat[r["id"]] = "fresh"
        elif c == "old" and READ_POS["on"] and r["type"] == "result" and pos[r["id"]] >= cut:
            cat[r["id"]] = "reading_pos"
    return kept, cat, cut


def render_r2(P, sid, sentences=None, fresh=frozenset(), compact=True):
    """loop.render (arm supervised) with rule set 2: (lines as compact.render_compact gives them, the tally of the older records of C3 by kind:
    [with a line, with nothing], the cut). compact=False: no compaction (the self-check)."""
    st = dict(loop.states(P)[0])
    for y, w in loop.why_states(P).items():
        st[y] = {**w, "stale": [], "idle": w["worth"] == "verify" and not any(r["type"] == "hypothesis" and r["body"].get("from_why") == y for r in P)}
    for y, v in loop.guess_refutations(P).items():
        if isinstance(st.get(y), dict) and st[y].get("worth") == "verify":
            hid = next((r["body"].get("for") for r in P if r["id"] == v), None)
            own = any(r["type"] == "hypothesis" and r["id"] == hid and r["body"].get("from_why") == y for r in P)
            st[y] = {**st[y], "worth": "refuted", "by": v, "through": "own" if own else "fit", "idle": False}
    by = {r["id"]: r for r in P}
    pos = {r["id"]: i for i, r in enumerate(P)}
    if compact:
        kept, cat, cut = classify_r2(P, fresh)
    else:
        kept, cat = K.classify(P, None)
        cut = 0
    out, forms, seen = [], loop.reading_forms(P), set()
    sims_of = loop.line_sims(P)
    k_sent = [0]
    tally = {}
    def card(s, xid):
        b = s["body"]
        if b.get("same_as"):
            return [("card_reused", f"{b.get('run_id')} {xid}|reused")]
        row = [("card_row", K.card_row(sid, b.get("run_id"), xid))]
        if sentences is not None:
            row.append(("card_sent", "|" + sentences[k_sent[0] % len(sentences)]))
            k_sent[0] += 1
        return row
    any_card = False
    for r in P:
        b = r.get("body") or {}
        if r["type"] == "notebook":
            continue
        recent = pos[r["id"]] >= cut or r["id"] in fresh
        if r.get("by") == "model" and b.get("observations"):
            if recent or not compact:
                out.append([("recent_obs", f"turn {r['turn']} your observations: " + " ".join(str(b["observations"]).split())[:loop.CAP])])
            else:
                tally.setdefault("observations", [0, 0])[1] += 1
        if r["type"] == "note" and r.get("by") == "model" and not b.get("requests"):
            continue
        shown_here = r["type"] in ("result", "instrument") or (r["type"] == "evidence" and loop.PICTURE["on"]) or r["type"] not in loop.HIDDEN
        if not shown_here:
            continue
        c = cat.get(r["id"], "other")
        if r["type"] == "evidence" and loop.PICTURE["on"]:
            ls = list(zip(loop.ev_lines(r, P, sims_of), sims_of(r)))
            if compact and all(s is not None and s["id"] not in kept for _, s in ls):
                for _, s in ls:
                    out.append(card(s, r["body"].get("experiment")))
                any_card = True
                continue
            lines = [("kept_sim", f"[{r['id']}] turn {r['turn']} evidence " + loop.shown(r, {}).split("\n", 1)[0])]
            for l, s in ls:
                if compact and s is not None and s["id"] not in kept:
                    lines += [(p, ("    " if k == 0 else "") + t) for k, (p, t) in enumerate(card(s, r["body"].get("experiment")))]
                    any_card = True
                else:
                    lines += [("kept_sim", "    " + l)] + [("kept_sim", x) for x in loop.picture_block(s, by, seen, "      ")]
            out.append(lines)
            continue
        if c == "old":
            continue
        if c == "older":
            kind, line = outcome(r)
            t_ = tally.setdefault(kind, [0, 0])
            if line:
                out.append([("outcome", line)])
                t_[0] += 1
            else:
                t_[1] += 1
            continue
        part = c if c in ("kept_sim", "idea", "hyp", "drop", "fresh") else "recent_" + c
        if r["type"] == "result":
            out.append([(part, forms[r["id"]])])
        elif r["type"] == "instrument":
            out.append([(part, loop.instrument_line(r, newest=r["id"] == next((q["id"] for q in reversed(P) if q["type"] == "instrument"), None)))])
        else:
            out.append([(part, f"[{r['id']}] turn {r['turn']} {r['type']} " + loop.shown(loop.ev_shown(r, P), st)[:loop.CAP])])
    nb = loop.notebook_block(P)
    if nb:
        out.append([("recent_other", nb)])
    if any_card:
        out.insert(0, [("legend", K.LEGEND)])
    return out, tally, cut


def main(sids, seen_once=False, read_pos=False):
    pref = json.loads((HERE / "prefixes.json").read_text())
    READ_POS["on"] = read_pos
    suffix = "_r2s" if seen_once else "_r2p" if read_pos else "_r2"
    for sid in sids:
        meta, brief, tg = setup(sid)
        L = ledger(sid)
        pool = K.sentence_pool(L)
        rows_by_n = {x["n"]: x for x in pref[sid]}
        same, n_calls, k_prev, k_last = 0, 0, 0, None
        nm = (lambda s: loop.named(s)) if loop.ONE_NAME["on"] else (lambda s: s)
        f = open(SCRATCH / f"parts_{sid}{suffix}.jsonl", "w")
        for c in researcher_calls(sid):
            x = rows_by_n[c["n"]]
            k = x["prefix"]
            if k_last is not None and k != k_last:   # a request rendered again after more records came (not the same request asked once more)
                k_prev = k_last
            k_last = k
            P, ls, le = L[:k], x["ledger_start"], x["ledger_end"]
            fresh = frozenset(r["id"] for r in P[k_prev:]) if seen_once else frozenset()
            user = c["user"]
            full_lines, _, _ = render_r2(P, sid, compact=False)
            full_text, _ = K.join(full_lines)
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
            brief_etc = rest
            for v_ in pieces.values():
                brief_etc = brief_etc.replace(v_, "", 1) if v_ else brief_etc
            rec = {"sid": sid, "n": c["n"], "turn": c["turn"], "round": c["round"], "mode": mode, "prompt_tokens": (c["usage"] or {}).get("prompt_tokens"),
                   "draft_cut": "draft_ended_at" in (c["usage"] or {}),
                   "runs": sum(1 for r in P if r["type"] == "simulation" and not r["body"].get("same_as")), "sim_records": sum(1 for r in P if r["type"] == "simulation"),
                   "system": c["system"], "stored_user": user, "head_findings": fb, "head_ideas": ib, "head_rest": rest, "head_brief_etc": brief_etc,
                   **{f"head_{k_}": v_ for k_, v_ in pieces.items()}, "compared_lines": pieces["compared"].count("\n") - 2 if pieces["compared"] else 0, "tail": tail,
                   "fresh_records": len(fresh), "parts_today": {}}
            for name, sent in (("c0", None), ("c400", pool)):
                lines, tally, cut = render_r2(P, sid, sentences=sent, fresh=fresh)
                text, chars = K.join(lines)
                rec[f"user_{name}"] = nm(head + "\n\nLEDGER:\n" + text + tail)
                if name == "c400":
                    rec["parts400"] = {p: nm(t) for p, t in K.by_part(lines).items()}
                    rec["chars400"] = chars
                else:
                    rec["parts0"] = {p: nm(t) for p, t in K.by_part(lines).items()}
                    rec["chars0"] = chars
                    rec["cards"] = sum(1 for line in lines for p, _ in line if p == "card_row")
                    rec["cards_reused"] = sum(1 for line in lines for p, _ in line if p == "card_reused")
                    rec["outcome_lines"] = sum(1 for line in lines for p, _ in line if p == "outcome")
                    rec["older_kinds"] = tally
                    rec["cut"] = cut
            kept_, cat_, _ = classify_r2(P, fresh)
            rec["old_records"] = {}
            for r in P:
                if cat_.get(r["id"]) == "old" and r["type"] not in loop.HIDDEN:
                    rec["old_records"][r["type"]] = rec["old_records"].get(r["type"], 0) + 1
            rec["kept_sim_records"] = len(kept_)
            f.write(json.dumps(rec) + "\n")
            print(sid, c["n"], "turn", c["turn"], "runs", rec["runs"], "cards", rec["cards"], "+", rec["cards_reused"], "reused", "outcome lines", rec["outcome_lines"],
                  "chars stored", len(user), "compact", len(rec["user_c0"]), "with 400", len(rec["user_c400"]), flush=True)
        f.close()
        print(sid, "self-check (no compaction == loop.render):", same, "of", n_calls, flush=True)


if __name__ == "__main__":
    args = sys.argv[1:]
    main([a for a in args if not a.startswith("--")] or SIDS, seen_once="--seen-once" in args, read_pos="--readings-by-position" in args)
