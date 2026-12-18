"""The direct counts of decision 1 (the operator, 12-18) for the sessions filed before the runner filed any, once, so the baseline is in
the same form as the runner's lines (file_session.counts): from the stored verdicts (blind/scores, named in map.json) and the records.
Records only (the ledger's draft records skipped by type). Writes counts.jsonl beside this file; refuses if it holds lines already.
    python3 -I backfill_counts.py [FIRST LAST]      (default s088 s116)"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import file_session as fs   # noqa: E402

first, last = sys.argv[1:3] if len(sys.argv) > 2 else ("s088", "s116")
out = HERE / "counts.jsonl"
if out.is_file() and out.read_text().strip():
    sys.exit(f"{out} holds lines already: not written again")
mp = json.loads((fs.BLIND / "map.json").read_text())
rows = []
for n in range(int(first[1:]), int(last[1:]) + 1):
    sid = f"s{n:03d}"
    d = fs.P / "sessions" / sid
    if not (d / "session.json").is_file() or json.loads((d / "session.json").read_text()).get("brief") not in (fs.MAIN, fs.HOLDOUT):
        continue
    name = mp.get(sid)
    f = fs.BLIND / "scores" / f"{name}.json" if name else None
    c = fs.counts(sid, json.loads(f.read_text()) if f and f.is_file() else None, name)
    refused = mp.get(f"{sid} (refused report)")
    if refused and (fs.BLIND / "scores" / f"{refused}.json").is_file():   # s097: no report; the one its last turn gave was refused, scored apart
        v = json.loads((fs.BLIND / "scores" / f"{refused}.json").read_text())
        c["refused_report"] = {"blind": refused, "score": v.get("score"), "score_with_b": v.get("score_with_b")}
    rows.append({**c, "filed_by": "backfill"})
out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
print(f"{len(rows)} sessions ({rows[0]['session']} to {rows[-1]['session']}) -> {out}")
