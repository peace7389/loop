"""The figures the operator asked for on a compact-record trial (2026-12-31 ~21:30, verbatim: "Tell me when the trial passes 15
simulations, or stops before: the largest researcher request and supervisor request so far, how many cards were written and checked, how
often detail was used, and whether F had to shorten anything"). Reads the trial's ledger (record types and fields of the harness, never a
text) and calls.jsonl (agent, step, turn and usage only: never a reply, nor the part an agent writes before it).
  - simulations: as the budget counts them (control.py: not S0, not a repeat of the same settings);
  - the largest request of each agent: usage.prompt_tokens as stored, and, when the harness ended a long pre-answer part and asked for the
    answer with that part sent back (usage.ended_with), the request as first sent: prompt_tokens less draft_ended_at (about: some 40
    tokens of the harness's own line are left in; s221: 127,389 stored, 111,345 by this rule, 111,306 counted by the chat template);
  - cards (records "card"), card checks (records "card_check": both yes / corrected / no without a correction / not checked),
    detail (records "request" with tool detail), F (records "note" with a "compact" part), views (records "view").
    python3 -I trial_report.py TRIAL_ID [--wait PID] [--past N]     (--wait: until more than N simulations (default 15) have run, or PID
    has ended; then the figures)"""
import json, sys, time
from pathlib import Path

T = Path(__file__).resolve().parents[2]


def lines(p):
    out = []
    try:
        with open(p) as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        pass
    return out


def records(sid):
    return [r for r in lines(T / "sessions" / sid / "ledger.jsonl") if r.get("type") not in ("draft", "scratch")]


def budget_sims(recs):
    return sum(r["type"] == "simulation" and r["id"] != "S0" and not (r.get("body") or {}).get("same_as") for r in recs)


def alive(pid):
    try:
        with open(f"/proc/{pid}/status") as f:
            return next(l for l in f if l.startswith("State:")).split()[1] != "Z"
    except (OSError, StopIteration, IndexError):
        return False


def largest(calls, agent):
    """(stored prompt_tokens, its turn and step, the largest request as first sent (about), its turn and step, calls, ended long parts)."""
    rows = [c for c in calls if c.get("agent") == agent and isinstance(c.get("usage"), dict)]
    if not rows:
        return None
    def sent(c):
        u = c["usage"]
        return (u.get("prompt_tokens") or 0) - ((u.get("draft_ended_at") or 0) if u.get("ended_with") else 0)
    big = max(rows, key=lambda c: c["usage"].get("prompt_tokens") or 0)
    first = max(rows, key=sent)
    step = lambda c: (c.get("step") or {}).get("step") if isinstance(c.get("step"), dict) else c.get("step")
    return {"stored": big["usage"].get("prompt_tokens"), "stored_at": (big.get("turn"), step(big)), "sent": sent(first),
            "sent_at": (first.get("turn"), step(first)), "calls": len(rows), "ended": sum(bool(c["usage"].get("ended_with")) for c in rows),
            "finish": {k: sum((c.get("finish_reason") or "?") == k for c in rows) for k in sorted({c.get("finish_reason") or "?" for c in rows})}}


def report(sid, pid=None):
    D = T / "sessions" / sid
    recs, calls = records(sid), lines(D / "calls.jsonl")
    n, turns = budget_sims(recs), max([r.get("turn", 0) for r in recs], default=0)
    log = T / "checks/sessions" / f"{sid}.log"
    stopped = next((l.strip() for l in (log.read_text(errors="replace").splitlines() if log.is_file() else []) if l.startswith("stopped:")), None)
    state = stopped or ("running" if pid is None or alive(pid) else "ended without a stopped line (see its log)")
    print(f"{sid}: {n} simulations run (as the budget counts), turn {turns}; {state}")
    for agent in ("researcher", "supervisor"):
        g = largest(calls, agent)
        if not g:
            print(f"  {agent}: no call yet")
            continue
        print(f"  {agent}: largest request {g['stored']:,} tokens as stored (turn {g['stored_at'][0]}, {g['stored_at'][1]}); as first sent "
              f"about {g['sent']:,} (turn {g['sent_at'][0]}, {g['sent_at'][1]}); {g['calls']} calls, {g['ended']} with a long pre-answer part "
              f"ended by the harness; how they ended: {g['finish']}")
    cards = [r for r in recs if r["type"] == "card"]
    checks = [r["body"] for r in recs if r["type"] == "card_check"]
    yes = sum(b.get("true_to_numbers") == "yes" and b.get("nothing_left_out") == "yes" for b in checks)
    unread = sum(bool(b.get("unread")) for b in checks)
    no = [b for b in checks if not b.get("unread") and not (b.get("true_to_numbers") == "yes" and b.get("nothing_left_out") == "yes")]
    corrected = sum(bool(str(b.get("corrected") or "").strip()) for b in no)
    print(f"  cards written {len(cards)} (runs {', '.join(str(r['body'].get('run')) for r in cards) or '-'}); checked {len(checks)}: both yes {yes}, "
          f"corrected {corrected}, no without a correction (reason shown) {len(no) - corrected}, not checked (unreadable) {unread}; "
          f"not true to the numbers {sum(b.get('true_to_numbers') == 'no' for b in no)}, something left out {sum(b.get('nothing_left_out') == 'no' for b in no)}")
    det = [r for r in recs if r["type"] == "request" and (r.get("body") or {}).get("tool") == "detail"]
    print(f"  detail used {len(det)} times" + (f" (turns {', '.join(str(r['turn']) for r in det)}; by {sorted({r.get('by') for r in det})})" if det else ""))
    fn = [r for r in recs if r["type"] == "note" and isinstance((r.get("body") or {}).get("compact"), dict)]
    if fn:
        for r in fn:
            c = r["body"]["compact"]
            print(f"  F shortened, turn {r['turn']}: the request came to {c.get('tokens'):,} (limit {c.get('limit'):,}); {len(c.get('shortened') or [])} "
                  f"records shortened, {len(c.get('observations') or [])} turns' observations")
    else:
        print("  F shortened nothing (no note of the compact record's size limit)")
    print(f"  views (one per accepted answer): {sum(r['type'] == 'view' for r in recs)}")
    # both-agree (the operator, 12-31 ~23:45: "whether both agents agreed to finish"): the harness's own records and session.json's ending
    # (loop.py agreement_end), outcomes and counts only, no text
    sm = [r for r in recs if r["type"] == "still_missing"]
    ag = [r for r in recs if r["type"] == "agreement"]
    meta = json.loads((D / "session.json").read_text()) if (D / "session.json").is_file() else {}
    asks = "; ".join(f"turn {r['turn']} ({r['id']}): agree {r['body'].get('agree')!r}, {r['body'].get('outcome')}"
                     f"{'' if r['body'].get('usable', True) else ', not usable'}, {len(r['body'].get('missing') or [])} lines missing, "
                     f"{r['body'].get('left')} of {r['body'].get('of')} simulations left" for r in ag)
    print(f"  both-agree: still missing asked {len(sm)} times" + (f" (turn {', '.join(str(r['turn']) for r in sm)})" if sm else "")
          + f"; asked to agree to end {len(ag)} times" + (f": {asks}" if ag else "")
          + (f"; the session ended: {meta['agreement']} (reports held back {meta.get('reports_held_back', 0)})" if meta.get("agreement")
             else "; not ended yet (session.json has no agreement)"))


def main(argv):
    sid = argv[0]
    pid = int(argv[argv.index("--wait") + 1]) if "--wait" in argv else None
    past = int(argv[argv.index("--past") + 1]) if "--past" in argv else 15
    if pid is not None:
        while budget_sims(records(sid)) <= past and alive(pid):
            time.sleep(30)
        print(time.strftime("%H:%M:%S"), f"more than {past} simulations" if budget_sims(records(sid)) > past else "the trial stopped first")
    report(sid, pid)


if __name__ == "__main__":
    main(sys.argv[1:])
