"""The bundle's switches on real sessions (review of 2026-12-20): for each switch, the count of the problem it targets, in the kept
setup's sessions (s088-s116) and in the bundle's (s118-s128). Reads only non-draft ledger records (never drafts.jsonl, never a call's
reasoning); prints counts only. Run from the repo root: python3 -I checks/plan_review/switch_counts.py"""
import json
import collections

P = "sessions"
GROUPS = {
    "kept setup, main (18)": "s088 s092 s093 s095 s096 s098 s099 s101 s102 s104 s105 s107 s108 s110 s111 s113 s114 s116".split(),
    "kept setup, hold-out (8)": "s091 s094 s100 s103 s106 s109 s112 s115".split(),
    "bundle, main (7)": "s119 s120 s122 s123 s125 s126 s128".split(),
    "bundle, hold-out (4)": "s118 s121 s124 s127".split(),
}
ROWS = [
    ("shown-same-answer: readings refused 'guess must be one of your guesses on record'", "reading_refused"),
    ("keep-open: ideas kept open beside their revision", "kept_beside"),
    ("close-part: findings closed by the harness", "closed_by_harness"),
    ("findings closed by the agents", "closed_by_agents"),
    ("report-lines: compared lines in the report", "compared_lines"),
    ("report-lines: compared lines with no why", "compared_no_why"),
    ("not-yet-run: runs of ECMP at 1 km", "ecmp_1km"),
    ("not-yet-run: runs of DCTCP at 1 km", "dctcp_1km"),
    ("evidence-checks: evidence ids refused as not simulations", "evidence_refused"),
    ("run-labels: instruments asked for", "instruments"),
    ("run-labels: instrument results kept", "instrument_kept"),
    ("all refused parts (notes with a part)", "refusals"),
]


def records(sid):
    with open(f"{P}/{sid}/ledger.jsonl") as f:
        return [r for r in map(json.loads, f) if r.get("type") != "draft"]


def counts(sid):
    c = collections.Counter()
    for r in records(sid):
        t, b = r["type"], r.get("body") or {}
        if t == "note":
            part, reason = str(b.get("part") or ""), str(b.get("reason") or "")
            c["refusals"] += bool(part)
            c["reading_refused"] += part.startswith("shown_by_reading") and reason.startswith("guess must be one of your guesses on record")
            c["evidence_refused"] += "are not simulations of this session" in reason
        elif t == "why":
            c["kept_beside"] += bool(b.get("beside"))
        elif t == "decision" and b.get("action") == "close":
            c["closed_by_harness" if r.get("by") == "harness" else "closed_by_agents"] += 1
        elif t == "report" and isinstance(b.get("compared"), list):
            c["compared_lines"] += len(b["compared"])
            c["compared_no_why"] += sum(not str((x or {}).get("why") or "").strip() for x in b["compared"] if isinstance(x, dict))
        elif t == "simulation":
            p = b.get("params") or {}
            try:
                km = float(p.get("crossSiteKm"))
            except (TypeError, ValueError):
                km = None
            c["ecmp_1km"] += km == 1.0 and p.get("routing") == "ecmp"
            c["dctcp_1km"] += km == 1.0 and p.get("ccMode") == "dctcp"
        elif t == "instrument":
            c["instruments"] += 1
        elif t == "result" and b.get("instrument"):
            c["instrument_kept"] += any(x.get("kept") for x in ((b.get("outcome") or {}).get("runs") or []) if isinstance(x, dict))
    return c


per = {g: {s: counts(s) for s in ss} for g, ss in GROUPS.items()}
print("| count | " + " | ".join(GROUPS) + " |")
print("|---|" + "---|" * len(GROUPS))
for label, key in ROWS:
    cells = []
    for g, ss in GROUPS.items():
        vals = [per[g][s][key] for s in ss]
        cells.append(f"{sum(vals)} ({sum(v > 0 for v in vals)} of {len(ss)})")
    print(f"| {label} | " + " | ".join(cells) + " |")
