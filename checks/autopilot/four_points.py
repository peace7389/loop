"""The operator's four points after a session with s088's review switches (autopilot, 2026-12-15). Records only: no draft is read (the
ledger's draft records are skipped by type; drafts.jsonl, calls.jsonl and live_call.json are never opened).
  1. Was the prediction sent back (B1's matching question, "report.prediction: your number ...") and what did the researcher do?
  2. Was the report labeled "explanation untested" (B3)?
  3. Idle-tail notes (B5): simulation records with body.idle.
  4. The last-turn safeguard note ("accepted although ...: this is the last turn's second attempt ...").
    python3 four_points.py SID"""
import json, sys
from pathlib import Path
sid = sys.argv[1]; d = Path.home() / "project/sessions" / sid
L = [json.loads(l) for l in open(d / "ledger.jsonl") if l.strip()]
L = [r for r in L if r.get("type") != "draft"]
MATCH = "report.prediction: your number "
print(f"{sid}: {len(L)} records (drafts skipped)")
sent = [r for r in L if r["type"] in ("note", "malformed") and MATCH in json.dumps(r["body"])]
print("\n1. prediction sent back:", len(sent))
for r in sent:
    b = json.dumps(r["body"], ensure_ascii=False); i = b.index(MATCH)
    print(f"   turn {r.get('turn')} {r['type']}: {b[i:i + 420]}")
src = [r for r in L if r["type"] in ("note", "malformed") and ("report.prediction.from" in json.dumps(r["body"]) or "report.prediction.how" in json.dumps(r["body"]))]
print("   from/how refusals:", len(src))
for r in src:
    print(f"   turn {r.get('turn')} {r['type']}: {json.dumps(r['body'], ensure_ascii=False)[:300]}")
reps = [r for r in L if r["type"] == "report"]
rep = reps[-1]["body"] if reps else None
if rep:
    print("   final prediction:", json.dumps(rep.get("prediction"), ensure_ascii=False)[:700])
    print("   added.prediction:", json.dumps((rep.get("added") or {}).get("prediction"), ensure_ascii=False)[:700])
else:
    print("   no report")
print("\n2. explanation:", json.dumps((rep or {}).get("added", {}).get("explanation"), ensure_ascii=False)[:500])
idle = [r for r in L if r["type"] == "simulation" and (r["body"].get("idle"))]
print(f"\n3. idle-tail notes: {len(idle)} of {sum(r['type'] == 'simulation' for r in L)} simulations")
for r in idle:
    print(f"   {r['body'].get('run_id')}: {json.dumps(r['body']['idle'], ensure_ascii=False)[:300]}")
ev = [r for r in L if r["type"] == "evidence" and " NOTE: " in json.dumps(r["body"])]
print("   evidence lines with a NOTE:", len(ev))
meas = [r for r in L if r["type"] == "result" and '"idle' in json.dumps(r["body"])]
print("   measure results with an idle reading:", len(meas))
last = [r for r in L if r["type"] == "note" and "last turn's second attempt" in json.dumps(r["body"])]
print("\n4. last-turn safeguard notes:", len(last))
for r in last:
    print(f"   turn {r.get('turn')}: {json.dumps(r['body'], ensure_ascii=False)[:600]}")
