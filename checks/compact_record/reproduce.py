"""Does today's harness code render each stored researcher turn request (step reply) of s214-s220 byte for byte?
For each request: the ledger prefix it was rendered from (the longest prefix whose rendering stands in the stored text), the head (findings, ideas,
brief, settings, fixed settings, untested, not run, compared, still missing, budget, tolerance) rebuilt with the harness's own functions, the
LEDGER part with loop.render, and the tail (tool results, this turn goes on, new ids, the room) taken from the stored text; the whole renamed as
called() sends it (one name) and compared with calls.jsonl's "user". Prints only sizes and match flags, never any text.
Usage: reproduce.py [SID ...]   (writes prefixes.json beside this file: per call, the prefix length, for compact.py)"""
import json, sys
from datetime import datetime, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # run with python3 -I
from common import loop, ledger, researcher_calls, setup, SIDS, ledger_text
HERE = Path(__file__).resolve().parent
TAILS = ("\n\nTOOL RESULTS: your last requests were answered", "\n\nTHIS TURN GOES ON (your reply", "\n\nNEW IDS: ", "\n\nYOUR ANSWER TO THIS TURN COULD NOT BE USED", "\n\nYOUR ROOM: ")


def head_text(L, brief, meta, turn, mode, tol_given, full):
    """The part before LEDGER, as the turn loop builds it (arm supervised, no budget_request)."""
    fl = meta["flags"]
    budget = fl.get("budget") or brief["limits"]["simulations"]
    per = brief["limits"]["simulations_per_experiment"]
    tr = [r for r in full if r["type"] == "turn" and r["turn"] == turn]   # appended right after the rendering: from the whole ledger
    sims_left = tr[-1]["body"]["simulations_left"] if tr else None
    shown = {**brief, "how_to_run": loop.HOW_TO_RUN["other"]} if "how_to_run" in brief else brief
    if shown["limits"].get("simulations") != budget:
        shown = {**shown, "limits": {**shown["limits"], "simulations": budget}}
    no_rival = bool(fl.get("no_rival"))
    last_ask = ("Write the final report (report). The rulings on the tested hypotheses are the supervisor's; none is owed by you." if not no_rival else
                "Write the final report (report). The rulings on the tested hypotheses are the harness's, from its checks; none is owed by you.")
    if mode == "budget":
        bud = "used up. THIS IS THE LAST TURN: no experiment is accepted. " + last_ask
    elif mode is None:
        left = sims_left
        bud = (f"{left} simulations left ({budget} granted so far). This turn's experiment may run at most {loop.spend_cap(left, per)} new simulations (half of what is left, rounded up, "
               f"and never more than the brief's {per} for one experiment; it may list at most {per}, repeats included), so that something remains for what its results raise.")
    elif mode == "free":   # free_left as the loop counts it: FREE_TURNS less the free turns so far, this one included
        free_left = loop.FREE_TURNS - sum(1 for r in full if r["type"] == "turn" and r["turn"] <= turn and r["body"].get("last_turn") == "free")
        bud = (f"used up: all {budget} simulations have run. Before the last turn, which takes only the final report, you have this turn{f' and {free_left} more' if free_left else ''} "
               "to look further and to test on the simulations already run: requests, guesses, hypotheses, and tests whose simulations have all run already. "
               "What those simulations gave is known, so a test on them is decided by a measurement you define for it (computed from what they recorded): a rule on their outputs alone cannot fail and is refused. "
               "An experiment that needs a new simulation is not accepted. You may also give the final report now.")
    else:
        return None   # a report turn: not rebuilt here
    return (loop.findings_block(L, turn, mode) + (loop.ideas_block(L) if loop.IDEAS["on"] else "")
            + f"BRIEF:\n{json.dumps(shown, indent=1)}\n\n{loop.settings_part(brief)}{loop.fixed_part(brief)}{loop.untested_part(L, mode)}{loop.not_run_part(L, brief, mode)}"
            f"{loop.lines_part(L, brief, mode)}{loop.missing_part(L, turn)}SIMULATION BUDGET: " + bud
            + f"\n\nTOLERANCE: {loop.TOLERANCE:g} % ({'stated by the brief' if tol_given else 'the default of the harness: the brief states none'}): {loop.TOLERANCE_IN_A_RULE}. "
              "A difference inside it is not a finding, and a setting is not better for it.")


def find_prefix(L, user, start_ts):
    """The ledger prefix whose rendering stands in the stored text right after LEDGER: and is followed by a known tail (or the end)."""
    i = user.find("\n\nLEDGER:\n")
    if i < 0:
        return None
    ls = i + len("\n\nLEDGER:\n")
    k0 = sum(1 for r in L if r.get("ts", "") <= start_ts)
    for k in sorted(range(1, len(L) + 1), key=lambda k: abs(k - k0)):   # nearest the call's start first
        t = loop.named(ledger_text(L[:k])) if loop.ONE_NAME["on"] else ledger_text(L[:k])
        if user.startswith(t, ls) and (ls + len(t) == len(user) or any(user.startswith(x, ls + len(t)) for x in TAILS)):
            return k, ls, ls + len(t)
    return None


def main(sids):
    out = {}
    for sid in sids:
        meta, brief, tol_given = setup(sid)
        L = ledger(sid)
        res = []
        for c in researcher_calls(sid):
            start = (datetime.fromisoformat(c["at"]) - timedelta(seconds=c["seconds"] or 0)).strftime("%Y-%m-%dT%H:%M:%S")
            user, system = c["user"], c["system"]
            f = find_prefix(L, user, start)
            row = {"n": c["n"], "turn": c["turn"], "round": c["round"], "user_chars": len(user), "prompt_tokens": (c["usage"] or {}).get("prompt_tokens"),
                   "system_same_as_session_prompt": system == (loop.named(meta["prompt"]) if loop.ONE_NAME["on"] else meta["prompt"])}
            if f is None:
                row["ledger_match"] = False
                i = user.find("\n\nLEDGER:\n") + len("\n\nLEDGER:\n")
                best = 0
                for k in range(1, len(L) + 1):   # where the nearest rendering parts from the stored text (a position, never the text)
                    t = loop.named(ledger_text(L[:k])) if loop.ONE_NAME["on"] else ledger_text(L[:k])
                    n = next((j for j, (a, b) in enumerate(zip(t, user[i:])) if a != b), min(len(t), len(user) - i))
                    if n > best:
                        best, bk, blen = n, k, len(t)
                row.update(best_prefix=bk, same_chars=best, rendered_chars=blen, stored_ledger_chars=len(user) - i)
            else:
                k, ls, le = f
                P = L[:k]
                tr = [r for r in L if r["type"] == "turn" and r["turn"] == c["turn"]]
                mode = tr[-1]["body"].get("last_turn") if tr else None
                whole, hk = None, None
                for kh in range(k, min(len(L), k + 24) + 1):   # the head is built after the rendering: the turn's own record, still_missing, ... may stand in its ledger
                    head = head_text(L[:kh], brief, meta, c["turn"], mode, tol_given, L)
                    if head is None:
                        break
                    w = head + "\n\nLEDGER:\n" + ledger_text(P) + user[le:]
                    w = loop.named(w) if loop.ONE_NAME["on"] else w
                    if whole is None or w == user:
                        whole, hk = w, kh
                    if w == user:
                        break
                row.update(ledger_match=True, prefix=k, head_prefix=hk, mode=mode, ledger_start=ls, ledger_end=le, head_chars=ls, ledger_chars=le - ls, tail_chars=len(user) - le,
                           whole_match=(whole == user) if whole is not None else None,
                           head_match=(whole is not None and whole[:ls] == user[:ls]))
            res.append(row)
            print(sid, json.dumps({k: v for k, v in row.items() if k not in ("ledger_start", "ledger_end")}), flush=True)
        out[sid] = res
    p = HERE / "prefixes.json"
    old = json.loads(p.read_text()) if p.exists() else {}
    old.update(out)
    p.write_text(json.dumps(old, indent=1) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:] or SIDS)
