"""The four counts of count_conditions.py for exploratory sessions (F2 long-cable-explore, F1 long-cable-many-flows, long-cable-fan-in),
each beside the same counts over the 55 ordinary runs (the compare-3 sessions s131-s212 with a score in checks/autopilot/counts.jsonl, the
55 of score_f2.py). For the operator's point 7 (2026-12-30 21:37: "I decide after I have seen whether F2's paragraph changed the counts").
Every number is measured: count_conditions.session() on the stored files (the ledger without its draft records, report.json,
runs/index.json, calls.jsonl's sizes only). An F2 session differs from compare-3 in two things, its paragraph and its 14 simulations
(compare-3: 12), so a count that grows with the simulations is not the paragraph's alone.
    python3 -I beside_55.py SID [SID ...]       prints the table (markdown)"""
import json, statistics as st, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = HERE.parents[1]
sys.path.insert(0, str(HERE))
import count_conditions as cc  # noqa: E402


def the_55():
    rows = [json.loads(l) for l in open(P / "checks/autopilot/counts.jsonl") if l.strip()]
    m = sorted({r["session"] for r in rows if r.get("brief") == "long-cable-compare-3" and r.get("session", "")[1:].isdigit()
                and 131 <= int(r["session"][1:]) <= 212 and isinstance(r.get("score"), (int, float))})
    if len(m) != 55:
        sys.exit(f"counts.jsonl has {len(m)} scored compare-3 sessions in s131-s212, not 55")
    return m


def measures(s):
    """one session's counts, as count_conditions.py names them"""
    f = s["findings_status"]
    i = s["ideas"]
    nums = [r for r in s["changed"].values() if r["kind"] == "number"]
    return {
        "turns": s["turns"],
        "simulations run": s["simulations"],
        "1 findings in all": s["findings"],
        "1 findings open at the end (working + unresolved)": f.get("working", 0) + f.get("unresolved", 0),
        "1 findings closed by an idea (closed + same as)": f.get("closed", 0) + f.get("same_as", 0),
        "2 ideas in the report: tested": i.get("tested", 0),
        "2 ideas in the report: not tested": i.get("not tested", 0),
        "2 ideas in the report: given up": i.get("given up", 0),
        "2 ideas in the report: shown by a reading": i.get("shown by a reading", 0),
        "3 probe requests": s["requests"].get("probe", 0),
        "3 probe series requests": s["requests"].get("series_probe", 0),
        "3 instruments answered without an error": s["instruments_built"],
        "3 readings shown (shown_by_reading)": s["shown_by_reading"],
        "4 settings changed": len(s["changed"]),
        "4 numeric settings run at 3 or more values": sum(1 for r in nums if r["values"] >= 3),
        "4 numeric settings run at both ends of their range": sum(1 for r in nums if r.get("low_end") and r.get("high_end")),
        "window: researcher's largest request (tokens)": s["largest_request"]["researcher"],
        "window: researcher's calls cut at the window": s["calls_cut_at_window"]["researcher"],
    }


def main(sids):
    full = [s for s in (cc.session(P / "sessions" / sid) for sid in the_55()) if s]
    base = [measures(s) for s in full]
    mine = []
    for sid in sids:
        s = cc.session(P / "sessions" / sid)
        if not s:
            sys.exit(f"{sid}: stopped from outside")
        mine.append((sid, s, measures(s)))
    L = [f"# The four counts: {', '.join(sids)} beside the 55 ordinary runs (compare-3, s131-s212), all measured", "",
         "| count | the 55: median (min-max) | the 55: mean | " + " | ".join(f"{sid} ({s['brief'].replace('long-cable-', '')})" for sid, s, _ in mine) + " |",
         "|---|---|---|" + "---|" * len(mine)]
    for k in base[0]:
        v = [b[k] for b in base]
        L.append(f"| {k} | {st.median(v):g} ({min(v):g}-{max(v):g}) | {st.mean(v):.2f} | " + " | ".join(f"{m[k]:,}" for _, _, m in mine) + " |")
    L += ["", "How each ended: " + "; ".join(f"{sid}: {s['how']} ({s['ended']}; {s['turns']} turns, {s['simulations']} simulations"
                                            f"{'; the ledger limit stopped it' if s['ledger_limit_stopped'] else ''})" for sid, s, _ in mine),
          f"The 55 ({len(full)} counted): ends " + ", ".join(f"{k} {v}" for k, v in sorted(Counter(s["ended"] for s in full).items())) + "."]
    print("\n".join(L))


if __name__ == "__main__":
    if not sys.argv[1:]:
        sys.exit(__doc__)
    main(sys.argv[1:])
