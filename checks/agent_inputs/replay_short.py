"""Item 2 of the list before the baseline (the operator, 2026-12-11: "Fix 4 without more room: the short calls get the records the guess cites and
the meanings of the measures"), its replay. s078's 14 short calls of the researcher (7 restatements, 7 repairs) are sent to the local model as
recorded ("recorded") and as this branch's harness builds them ("fixed": the measures' meanings, and for a restatement the records its guess cites
that the request did not show, from the ledger as it stood when the call was made), each twice, with the recorded instructions, temperature and
most tokens, and the format the harness builds for them. Only answers are kept: the model's thinking is neither kept nor printed.
    python3 -I replay_short.py OUT_DIR [--dry]          then: python3 -I replay_short.py OUT_DIR --analyze"""
import json, re, sys, time, statistics, collections
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
H = Path(__file__).resolve().parents[2] / 'harness'; sys.path.insert(0, str(H))
ARGS = sys.argv[1:]; sys.argv = sys.argv[:1]
import loop
OUT = Path(ARGS[0]); OUT.mkdir(parents=True, exist_ok=True)
SESS = Path.home() / 'project/sessions/s078'
MODEL = 'Qwen/Qwen3.8-Flash-Next-FP8'
meta = json.loads((SESS / 'session.json').read_text()); brief = meta['given']; f = meta['flags']
C = [json.loads(l) for l in open(SESS / 'calls.jsonl') if l.strip()]
LEDGER = [json.loads(l) for l in open(SESS / 'ledger.jsonl') if l.strip()]

def formats():
    """the restatement's and the repair's formats, as main() builds them for a session of the arm supervised with competing guesses"""
    loop.COMP.update(on=True, rival=True)
    schema = loop.answer_format(json.loads((H / 'schema.json').read_text()), brief)
    schema, _system = loop.built_texts(schema, (H / 'prompt.txt').read_text(), brief, 'supervised', True, False, rival=True)
    why = schema['properties']['whys']['items']
    rep = {"type": "object", "additionalProperties": False, "required": ["decision_rule", "competes_with", "rival_predicts", "runs"], "properties": {
        "decision_rule": {"type": "string"}, "competes_with": {"type": "string", "pattern": "^Y[0-9]+$", "description": "the id of an existing live guess the rule competes with (not the hypothesis's own)"},
        "rival_predicts": {"type": "string", "enum": ["held", "failed"]},
        "runs": {"type": "array", "items": schema["properties"]["experiment"]["anyOf"][0]["properties"]["runs"]["items"], "description": "only if the simulations must change; empty keeps them"}}}
    return why, rep

def ts(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return time.mktime(time.strptime(str(x)[:19], '%Y-%m-%dT%H:%M:%S'))

def fixed_text(c):
    """the request as this branch builds it: the recorded text with the two parts put where the harness puts them"""
    u, st = c['user'], c['step']['step']
    start = ts(c['at']) - (c.get('seconds') or 0)
    led = [r for r in LEDGER if ts(r.get('ts')) <= start]
    i = u.index('WHAT HAS BEEN MEASURED SO FAR:')
    add = ''
    if st == 'restate':
        m = re.search(r'^  about: (.*)$', u, re.M)
        about = [x.strip() for x in m.group(1).split(',')] if m and m.group(1).strip() else []
        add += loop.cited_part(about, led)
    add += loop.measures_part(brief)
    return u[:i] + add + u[i:], add

def key(st, a):
    """the deciding fields of an answer"""
    if not isinstance(a, dict):
        return None
    if st == 'restate':
        return {'about': sorted(map(str, a.get('about') or [])), 'revises': a.get('revises'), 'competes_with': a.get('competes_with')}
    return {'competes_with': a.get('competes_with'), 'rival_predicts': a.get('rival_predicts'), 'rule': ' '.join(str(a.get('decision_rule')).split()),
            'runs': sorted(str(r.get('label')) for r in (a.get('runs') or []) if isinstance(r, dict))}

if '--analyze' in ARGS:
    R = json.loads((OUT / 'results.json').read_text())
    by = collections.defaultdict(dict)
    for r in R:
        by[r['n']][(r['cond'], r['rep'])] = r
    out = []
    p = out.append
    p(f"Item 2 replay: {len(R)} answers; errors {sum('error' in r for r in R)}; unreadable or not in the format {sum(1 for r in R if 'error' not in r and not r['in_format'])}; "
      f"thinking ended at its limit: recorded {sum(1 for r in R if r['cond'] == 'recorded' and r.get('thinking_ended'))}, fixed {sum(1 for r in R if r['cond'] == 'fixed' and r.get('thinking_ended'))} (of {len(R) // 2} each)")
    for cond in ('recorded', 'fixed'):
        s = [r['seconds'] for r in R if r['cond'] == cond and 'error' not in r]
        p(f"  {cond}: seconds per call median {statistics.median(s):.0f}, mean {statistics.mean(s):.0f}")
    def agree(pairs):
        t = d = 0
        for a, b in pairs:
            if a and b and a.get('key') and b.get('key'):
                for k in a['key']:
                    t += 1; d += a['key'][k] != b['key'][k]
        return f"{t - d} of {t} fields the same"
    p("  the same request twice, recorded: " + agree([(v.get(('recorded', 0)), v.get(('recorded', 1))) for v in by.values()]))
    p("  the same request twice, fixed:    " + agree([(v.get(('fixed', 0)), v.get(('fixed', 1))) for v in by.values()]))
    p("  recorded against fixed (4 pairings): " + agree([(v.get(('recorded', i)), v.get(('fixed', j))) for v in by.values() for i in (0, 1) for j in (0, 1)]))
    p("  characters added per request: " + ", ".join(f"n{n} {v[('fixed', 0)]['added']}" for n, v in sorted(by.items()) if ('fixed', 0) in v))
    p("  cited records added to restatements: " + "; ".join(f"n{n} {v[('fixed', 0)]['cited']}" for n, v in sorted(by.items()) if ('fixed', 0) in v and v[('fixed', 0)]['cited']))
    text = "\n".join(out); print(text); (OUT / 'summary.txt').write_text(text + "\n")
    sys.exit(0)

WHY, REP = formats()
jobs = []
for c in C:
    st = (c.get('step') or {}).get('step')
    if c['agent'] != 'researcher' or st not in ('restate', 'repair'):
        continue
    fx, add = fixed_text(c)
    cited = re.findall(r'^\[?([A-Z]{1,2}\d+)\]?', add.split('THE MEASURES')[0], re.M) if add.startswith('THE RECORDS') else []
    for cond, u in (('recorded', c['user']), ('fixed', fx)):
        for rep in (0, 1):
            jobs.append({'n': c['n'], 'turn': c['turn'], 'step': st, 'cond': cond, 'rep': rep, 'user': u, 'system': c['system'], 'temperature': c['temperature'],
                         'max_tokens': c['max_tokens'], 'schema': WHY if st == 'restate' else REP, 'added': len(fx) - len(c['user']), 'cited': cited})
print(f"{len(jobs)} calls: {sum(1 for j in jobs if j['step'] == 'restate') // 4} restatements and {sum(1 for j in jobs if j['step'] == 'repair') // 4} repairs, "
      f"recorded and fixed, twice each; max_tokens {sorted({j['max_tokens'] for j in jobs})}; characters added {sorted({j['added'] for j in jobs})}", flush=True)
if '--dry' in ARGS:
    j = next(j for j in jobs if j['cond'] == 'fixed' and j['cited'])
    print('a fixed restatement, the part added (records cited):', j['cited'], '| length added', j['added'])
    sys.exit(0)
done = []
def run(j):
    t0 = time.time()
    keep = {k: j[k] for k in ('n', 'turn', 'step', 'cond', 'rep', 'added', 'cited')}
    try:
        content, _thinking, finish, usage = loop.ask(MODEL, j['system'], j['user'], j['schema'], True, j['temperature'], j['max_tokens'])
        try:
            a = json.loads(content)
        except ValueError:
            a = None
        need = j['schema'].get('required') or []
        res = keep | {'key': key(j['step'], a), 'in_format': isinstance(a, dict) and all(k in a for k in need), 'finish': finish,
                      'thinking_ended': 'draft_ended_at' in usage, 'seconds': round(time.time() - t0, 1), 'answer': a}
    except Exception as e:
        res = keep | {'error': f'{type(e).__name__}: {e}'[:300], 'seconds': round(time.time() - t0, 1)}
    done.append(res)
    (OUT / 'results.json').write_text(json.dumps(done, indent=1) + '\n')
    print(f"{len(done):>2}/{len(jobs)} {time.strftime('%H:%M:%S')} n{j['n']:<3} {j['step']:<8} {j['cond']:<8} #{j['rep']} {res.get('finish')} {res['seconds']} s"
          + (f" ERROR {res['error']}" if 'error' in res else ''), flush=True)
jobs.sort(key=lambda j: (j['rep'], j['n'], j['cond']))
with ThreadPoolExecutor(2) as pool:
    list(pool.map(run, jobs))
