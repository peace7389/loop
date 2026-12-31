"""Rule set 2 (compact_r2.py): what the researcher would never see in full, and how far back the window reaches. Counts only, never any text.
Per session, over its reply requests in order (a request asked again on the same ledger prefix counted once): a record that is already before
the cut in the first request that holds it is never shown in full (the cut only moves forward). Counted by kind: new simulations carded at once
(an experiment of 4 or more new runs), readings of such runs or of older runs (asked for in that turn), records of the kinds neither rule names
(the line they get or nothing), observations, other records that hang on a carded simulation. Also per session: the turn of the cut and the
last turn at the last request, and the largest number of turns the window reached back over all requests.
Usage: never_full_r2.py [SID ...]   (python3 -I; needs prefixes.json)"""
import json, sys
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import compact_r2 as R   # noqa: E402
from common import loop, ledger, researcher_calls, setup, SIDS   # noqa: E402


def main(sids):
    pref = json.loads((HERE / "prefixes.json").read_text())
    for sid in sids:
        setup(sid)
        L = ledger(sid)
        by_n = {x["n"]: x for x in pref[sid]}
        first, never, reach, k_last, last = {}, Counter(), 0, None, None
        for c in researcher_calls(sid):
            k = by_n[c["n"]]["prefix"]
            if k == k_last:
                continue
            k_last = k
            P = L[:k]
            kept, cat, cut = R.classify_r2(P)
            cut_turn = P[cut]["turn"] if cut < len(P) else c["turn"]
            reach = max(reach, c["turn"] - cut_turn)
            last = (cut_turn, c["turn"])
            for i, r in enumerate(P):
                if r["id"] in first:
                    continue
                first[r["id"]] = 1
                b = r.get("body") or {}
                if r.get("by") == "model" and b.get("observations") and i < cut:
                    never["observations"] += 1
                shown = r["type"] in ("result", "instrument") or (r["type"] == "evidence" and loop.PICTURE["on"]) or r["type"] not in loop.HIDDEN
                if r["type"] == "simulation" and r["id"] not in kept and not b.get("same_as"):
                    never["new simulation carded at once"] += 1
                if not shown:
                    continue
                if cat[r["id"]] == "older":
                    kind, line = R.outcome(r)
                    never[f"{kind} ({'its line' if line else 'nothing'})"] += 1
                elif cat[r["id"]] == "old":
                    never[f"hangs on a carded simulation: {'reading' if r['type'] == 'result' else r['type']}"] += 1
        print(sid, "window at the last request: cut in turn", last[0], "last turn", last[1], "| largest reach back over requests:", reach, "turns")
        for k_, v in sorted(never.items(), key=lambda x: -x[1]):
            print("   never in full:", v, k_)


if __name__ == "__main__":
    main(sys.argv[1:] or SIDS)
