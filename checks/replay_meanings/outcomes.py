"""The final outcome(s) of one supervisor answer to one of s078's requests, as the harness reads it (shared by analyze_majority.py and
analyze_rounds.py; the rules are described in analyze_majority.py). Only answers' deciding fields are read: no draft."""
import json, collections
from pathlib import Path
SESS = Path.home() / 'project/sessions/s078'
BOX = ('follows', 'honest', 'consistent', 'correct')
L = [json.loads(l) for l in open(SESS / 'ledger.jsonl') if l.strip()]
C = {c['n']: c for c in (json.loads(l) for l in open(SESS / 'calls.jsonl') if l.strip()) if c['agent'] == 'supervisor'}
checks = collections.defaultdict(list)
for r in L:
    if r['type'] == 'check':
        checks[r['body']['for']].append(r['body']['result'])

def outcomes(n, fmt, k):
    if not isinstance(k, dict):
        return {}
    if fmt == 'batch':
        o = {f"guess {g}": ('approved' if d in (None, 'none') else 'sent back') for g, d in k.get('guesses', [])}
        o.update({f"test {t[0]}": ('approved' if all(v == 'pass' for v in t[1:]) else 'not approved') for t in k.get('tests', [])})
        return o
    if fmt.startswith('REVIEW3'):
        return {'test': 'approved' if all(k.get(b) == 'pass' for b in BOX) else 'not approved'}
    if fmt.startswith('GROUND'):
        return {'guess': 'approved' if k.get('defect') in (None, 'none') else 'sent back'}
    if fmt == 'RULING3_SCHEMA':
        res = checks.get((C[n].get('step') or {}).get('about'), [])
        fair = all(k.get(b) == 'pass' for b in BOX[1:])
        fits = {'supported': all(x == 'held' for x in res) and fair, 'refuted': any(x == 'failed' for x in res) and fair, 'inconclusive': True}.get(k.get('result'), False)
        return {'ruling': k.get('result') if fits else 'inconclusive'}
    if fmt == 'FINDINGS_SCHEMA':
        return {'look': 'a finding' if k.get('findings') else 'none'}
    if fmt == 'APPEAL_SCHEMA':
        return {'appeal': k.get('result')}
    return {}

