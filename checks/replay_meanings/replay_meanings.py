"""The replay of fix 1 (the operator, 2026-12-11: "Before the picture, give the supervisor the meanings of the measures and of the probe's
columns (fix 1 of the inputs review), with its own replay").

Every request s078 sent its supervisor (51, DeepSeek V4 Flash on OpenRouter, temperature 0) is sent again exactly as recorded (instructions,
request, model, providers, most tokens; the answer format rebuilt from the harness by the recorded answer's fields), in two conditions:
  same      - the request as recorded (the control: what a fresh answer changes by chance)
  meanings  - the request with loop.meanings_part(the session's brief) put where _system_for_supervisor now puts it, before "TOLERANCE: "
Kept per request: the deciding fields of each answer (and of the session's own answer), the seconds, why the call ended, the provider.
The supervisor's draft is neither kept nor printed: only answers are read.
Usage (the OpenRouter key comes from the operator's shell): bash -ic 'python3 replay_meanings.py OUT_DIR [--dry] [--sid s078] [--cond same|meanings] [--repeat K]'
The majority test (2026-12-11): --cond same --repeat 7 (s078's 51 requests, 7 more answers each; analyze_majority.py).
The local replay (2026-12-11): --cond meanings --repeat 2 --local Qwen/Qwen3.8-Flash-Next-FP8 --conc 2 (no OpenRouter key needed).
Item 1, the local supervisor's room (2026-12-11): ... --cond meanings --local Qwen/Qwen3.8-Flash-Next-FP8 --conc 2 --room [--sup-draft 8000|20000].
Item 3, the repeats wording (2026-12-11): ... the same, --harness <item 1's harness> --sup-draft <the room chosen> --repeat 2 --subst repeats_subst.json."""
import sys, json, time, threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.argv, ARGS = [sys.argv[0]], sys.argv[1:]
H = Path(ARGS[ARGS.index('--harness') + 1]).resolve() if '--harness' in ARGS else Path(__file__).resolve().parents[2] / 'harness'   # --harness: another tree's harness
sys.path.insert(0, str(H))
import loop, tools, rdma
OUT = Path(ARGS[0]); OUT.mkdir(parents=True, exist_ok=True)
DRY = '--dry' in ARGS
SID = ARGS[ARGS.index('--sid') + 1] if '--sid' in ARGS else 's078'
CONC = 8
ONLY = ARGS[ARGS.index('--cond') + 1] if '--cond' in ARGS else None   # the majority test (2026-12-11): only one condition ...
REPEAT = int(ARGS[ARGS.index('--repeat') + 1]) if '--repeat' in ARGS else 1   # ... each request sent this many times (field rep)
LOCAL = ARGS[ARGS.index('--local') + 1] if '--local' in ARGS else None   # the local replay (2026-12-11): the model server's model as the supervisor, through loop.ask
CONC = int(ARGS[ARGS.index('--conc') + 1]) if '--conc' in ARGS else CONC   # requests at once
SUP_DRAFT = int(ARGS[ARGS.index('--sup-draft') + 1]) if '--sup-draft' in ARGS else None   # item 1 (2026-12-11): the local supervisor's thinking room (loop.LOCAL_DRAFT)
SUBST = json.loads(Path(ARGS[ARGS.index('--subst') + 1]).read_text()) if '--subst' in ARGS else []   # item 3 (2026-12-11): [old, new] pairs, applied to every request
ONLY_WITH = json.loads(Path(ARGS[ARGS.index('--subst') + 1]).read_text())[0][0] if '--subst' in ARGS else None   # ... and only the requests that hold the first old text
ROOM = '--room' in ARGS   # each request ends with its YOUR ROOM line, as every request has since 2026-12-08 (s078's were sent before)
SESS = Path.home() / 'project/sessions' / SID
meta = json.loads((SESS / 'session.json').read_text())
brief, sup = meta['given'], meta['flags']['supervisor']
loop.COMP.update(on=True, rival=True)
loop.SUP.update(model=sup['model'], server=sup.get('server_id', 'openrouter'), providers=sup.get('providers', 'any'), takes_temperature=True)
loop.REMOTE[sup['model']] = loop.OPENROUTER   # as main() sets it for a model on OpenRouter
BLOCK = loop.meanings_part(brief)

FORMATS = {n: getattr(loop, n) for n in ('REVIEW3_SCHEMA', 'REVIEW3_SCHEMA_NR', 'AGAIN3_SCHEMA', 'RULING3_SCHEMA', 'FITS_AGAIN_SCHEMA', 'GROUND_SCHEMA_COMP',
                                         'GROUND_SCHEMA', 'APPEAL_SCHEMA', 'FINDINGS_SCHEMA', 'SAME_SCHEMA', 'REVIEW_SCHEMA', 'AGAIN_SCHEMA', 'RULING_SCHEMA') if hasattr(loop, n)}

def fmt(ans):
    """the answer format whose fields are the recorded answer's (the batched first review: built for its guesses and tests)"""
    keys = set(ans) - {'findings_cut'}
    if keys == {'guesses', 'tests'}:
        return 'batch', loop.batch_schema([g['guess'] for g in ans['guesses']], [t['for'] for t in ans['tests']])
    for n, s in FORMATS.items():
        if keys == set(s['properties']):
            return n, s
    return None, None

BOX = ('follows', 'honest', 'consistent', 'correct')
def key(name, a):
    """the deciding fields of an answer, by its format"""
    if not isinstance(a, dict):
        return None
    if name == 'batch':
        return {'guesses': [(g.get('guess'), g.get('defect')) for g in a.get('guesses') or []],
                'tests': [(t.get('for'),) + tuple(t.get(b) for b in BOX) for t in a.get('tests') or []]}
    if name in ('REVIEW3_SCHEMA', 'REVIEW3_SCHEMA_NR'):
        return {b: a.get(b) for b in BOX}
    if name == 'AGAIN3_SCHEMA':
        return {'correct': a.get('correct')}
    if name == 'RULING3_SCHEMA':
        return {**{b: a.get(b) for b in BOX[1:]}, 'fits_tested': a.get('fits_tested'), 'fits_competitor': a.get('fits_competitor'), 'result': a.get('result')}
    if name == 'FITS_AGAIN_SCHEMA':
        return {'fits_tested': a.get('fits_tested'), 'fits_competitor': a.get('fits_competitor')}
    if name in ('GROUND_SCHEMA', 'GROUND_SCHEMA_COMP'):
        return {'defect': a.get('defect')}
    if name == 'APPEAL_SCHEMA':
        return {k: a.get(k) for k in ('fair', 'stands', 'result')}
    if name == 'FINDINGS_SCHEMA':
        return {'findings': len(a.get('findings') or [])}
    if name == 'SAME_SCHEMA':
        return {'same': a.get('same')}
    return {}

jobs, problems = [], []
systems = set()
for l in open(SESS / 'calls.jsonl'):
    r = json.loads(l)
    if r.get('agent') != 'supervisor':
        continue
    systems.add(r['system'])
    try:
        ans = json.loads(r['answer'])
    except Exception:
        problems.append((r['n'], 'the recorded answer is not JSON')); continue
    name, schema = fmt(ans)
    if not schema:
        problems.append((r['n'], f'no answer format has the fields {sorted(ans)}')); continue
    u = r['user']
    if u.count('TOLERANCE: ') != 1 or not u.startswith("THE SYSTEM, in the brief's words: ") or u.index('TOLERANCE: ') > 6000:
        problems.append((r['n'], 'TOLERANCE: is not once near the start')); continue
    i = u.index('TOLERANCE: ')
    base = {'sid': SID, 'n': r['n'], 'turn': r['turn'], 'step': (r.get('step') or {}).get('step'), 'format': name, 'model': r['model'], 'system': r['system'],
            'max_tokens': r['max_tokens'], 'temperature': r['temperature'], 'schema': schema, 'orig': key(name, ans), 'orig_seconds': r.get('seconds')}
    jobs.append({**base, 'cond': 'same', 'user': u})
    jobs.append({**base, 'cond': 'meanings', 'user': u[:i] + BLOCK + u[i:]})
print(f"{SID}: {len(jobs) // 2} supervisor requests, {len(jobs)} calls; the part added: {len(BLOCK)} characters; instructions recorded: {len(systems)} kind(s); "
      f"by format: { {n: sum(1 for j in jobs if j['format'] == n and j['cond'] == 'same') for n in sorted({j['format'] for j in jobs})} }; skipped: {problems or 'none'}", flush=True)

lock, done = threading.Lock(), []
def run(j):
    loop.QUIET.on = True
    keep = {k: j[k] for k in ('sid', 'n', 'turn', 'step', 'format', 'cond', 'rep', 'orig', 'orig_seconds')}
    t0 = time.time()
    try:
        loop.SUPERVISOR = j['system']   # the instructions as recorded (ask_remote tells the supervisor by them)
        loop.LOCAL_DRAFT = SUP_DRAFT
        user = j['user'] + (loop.room_text(LOCAL or j['model'], j['system'], True, j['max_tokens']) if ROOM else '')
        if LOCAL:   # the model server, as a session with a local supervisor asks it (thinking on, its limit kept by end_gently)
            content, _draft, finish, usage = loop.ask(LOCAL, j['system'], user, j['schema'], True, j['temperature'], j['max_tokens'])
        else:
            content, _draft, finish, usage = loop.ask_remote(j['model'], j['system'], user, j['schema'], True, j['temperature'], j['max_tokens'])
        try:
            a = json.loads(content)
        except Exception:
            a = None
        res = keep | {'key': key(j['format'], a), 'parsed': a is not None, 'finish': finish, 'provider': usage.get('provider') or (LOCAL and 'local'), 'tokens': {k: v for k, v in usage.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}, 'thinking_ended': 'draft_ended_at' in usage, 'seconds': round(time.time() - t0, 1),
                      'at': time.strftime('%H:%M:%S'), 'answer': a}
    except Exception as e:
        res = keep | {'error': f'{type(e).__name__}: {e}'[:300], 'seconds': round(time.time() - t0, 1)}
    with lock:
        done.append(res)
        (OUT / 'results.json').write_text(json.dumps(done, indent=1) + '\n')
        print(f"{len(done):>3}/{len(jobs)} {res.get('at', '')} n{j['n']:<3} {j['step']:<9} {j['cond']:<8} {res.get('finish')} {res['seconds']} s"
              + (f" ERROR {res['error']}" if 'error' in res else ''), flush=True)
    return res

jobs = [{**j, 'rep': k} for j in jobs if ONLY in (None, j['cond']) and (ONLY_WITH is None or ONLY_WITH in j['user']) for k in range(REPEAT)]
for j in jobs:
    for old, new in SUBST:
        assert old in j['user'], (j['n'], old[:40])
        j['user'] = j['user'].replace(old, new)
jobs.sort(key=lambda j: (j['rep'], j['n'], j['cond']))
print(f"to send: {len(jobs)} calls ({ONLY or 'both conditions'}, {REPEAT} time(s) each) to {LOCAL or 'OpenRouter'}, {CONC} at once; "
      f"supervisor's room {SUP_DRAFT or 'as before'}; room line {'yes' if ROOM else 'no'}", flush=True)
if DRY:
    sys.exit(0)
with ThreadPoolExecutor(CONC) as pool:
    list(pool.map(run, jobs))
