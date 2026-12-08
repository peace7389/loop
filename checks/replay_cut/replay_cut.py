"""The thinking-limit replay (the operator, 2026-12-08: "do it", on the test proposed 2026-12-07 21:58).
Every request of the local researcher in s075-s078 whose thinking reached its limit (47: 21 replies at 16,000, 13 restatements and
13 repairs at 6,000) is sent again exactly as recorded (instructions, request, answer format, temperature, model) in two conditions:
  room  - thinking may run to 48,000 tokens; the answer keeps the room it had (16,000 or 6,000)
  same  - the limit it had (the control: what a fresh sample at the same limit changes by chance)
Kept per request: where the thinking stopped, why the call ended, seconds, and the answer's deciding fields (no text is printed).
New requests wait while a session runs (a loop.py of this user), so the replay never competes with a session for long.
Usage: replay_cut.py OUT_DIR [--dry]"""
import sys, json, time, os, threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
H = Path.home() / 'project/harness'; sys.path.insert(0, str(H))
import loop, tools, rdma, network
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
DRY = '--dry' in sys.argv
SESS = ['s075', 's076', 's077', 's078']
ROOM = 48000
CONC = 8

def built(sid):
    """the researcher's instructions and answer formats of a session (arm supervised, competitors), as loop.main builds them"""
    meta = json.loads((Path.home() / 'project/sessions' / sid / 'session.json').read_text())
    bid = meta['brief']
    brief = {**tools.load_brief(bid), **tools.MANIFEST}
    if tools.is_rdma(brief):
        brief['outputs'] = rdma.outputs(brief); brief['tools'] = rdma.tools_told(brief['tools'])
    elif brief.get('topology'):
        brief['outputs'] = network.outputs(brief['topology']); brief['tools'] = network.tools_told(brief['tools'])
    loop.COMP['on'] = True
    schema = loop.answer_format(json.loads((H / 'schema.json').read_text()), brief)
    schema, system = loop.built_texts(schema, (H / 'prompt.txt').read_text(), brief, 'supervised', True, False)
    why = schema['properties']['whys']['items']
    RV = 'competes_with'
    repair = {"type": "object", "additionalProperties": False, "required": ["decision_rule", RV, "rival_predicts", "runs"], "properties": {
        "decision_rule": {"type": "string"}, RV: {"type": "string", "pattern": "^Y[0-9]+$", "description": "the id of an existing live guess the rule competes with (not the hypothesis's own)"},
        "rival_predicts": {"type": "string", "enum": ["held", "failed"]},
        "runs": {"type": "array", "items": schema["properties"]["experiment"]["anyOf"][0]["properties"]["runs"]["items"], "description": "only if the simulations must change; empty keeps them"}}}
    return system, {'reply': schema, 'restate': why, 'repair': repair}

def runs_key(runs):
    return sorted(json.dumps(r.get('params') or {}, sort_keys=True) for r in (runs or []) if isinstance(r, dict))

def key(kind, a):
    """the answer's deciding fields"""
    if not isinstance(a, dict):
        return None
    if kind == 'reply':
        exp = a.get('experiment') or {}
        rep = a.get('report') or None
        move = 'report' if rep else 'experiment' if exp else 'tools' if a.get('requests') else 'other'
        return {'move': move, 'runs': runs_key(exp.get('runs')) if isinstance(exp, dict) else [],
                'tests_of': sorted(str(x) for x in ([exp.get('for')] if isinstance(exp, dict) and exp.get('for') else [])),
                'tools': sorted(f"{r.get('tool')}" for r in a.get('requests') or [] if isinstance(r, dict)),
                'drop': sorted(str(d.get('id') if isinstance(d, dict) else d) for d in a.get('drop') or []),
                'n_whys': len(a.get('whys') or []), 'n_hyp': len(a.get('hypotheses') or []), 'n_obj': len(a.get('objections') or []),
                'recommendation': json.dumps((rep or {}).get('recommendation'), sort_keys=True) if rep else None}
    if kind == 'restate':
        return {'revises': a.get('revises'), 'competes_with': a.get('competes_with'), 'about': sorted(a.get('about') or [])}
    if kind == 'repair':
        return {'competes_with': a.get('competes_with'), 'rival_predicts': a.get('rival_predicts'), 'runs': runs_key(a.get('runs'))}

def session_running():
    me = os.getuid()
    for p in Path('/proc').iterdir():
        try:
            if not p.name.isdigit() or p.stat().st_uid != me:
                continue
            args = (p / 'cmdline').read_bytes().split(b'\0')
            if any(x.endswith(b'loop.py') for x in args[1:3]):
                return True
        except OSError:
            continue
    return False

jobs, mismatch = [], {}
for sid in SESS:
    system, schemas = built(sid)
    for l in open(Path.home() / 'project/sessions' / sid / 'calls.jsonl'):
        r = json.loads(l)
        if r.get('agent') != 'researcher':
            continue
        kind = r['step']['step'] if isinstance(r.get('step'), dict) else str(r.get('step'))
        u = r.get('usage') or {}
        rt = (u.get('completion_tokens_details') or {}).get('reasoning_tokens') or 0
        lim = r.get('thinking_limit') or r['max_tokens'] // 2
        if rt < lim - 1:
            continue
        if kind == 'reply' and r['system'] != system:
            mismatch[sid] = mismatch.get(sid, 0) + 1
        try:
            orig = key(kind, json.loads(r['answer']))
        except Exception:
            orig = None
        room = r['max_tokens'] - lim   # the answer's room
        base = {'sid': sid, 'n': r['n'], 'turn': r['turn'], 'kind': kind, 'model': r['model'], 'temperature': r['temperature'], 'system': r['system'], 'user': r['user'],
                'schema': schemas[kind], 'orig': orig, 'orig_rt': rt, 'orig_seconds': r.get('seconds'), 'orig_limit': lim, 'prompt_tokens': u.get('prompt_tokens')}
        jobs.append({**base, 'cond': 'same', 'limit': lim, 'max_tokens': r['max_tokens']})
        jobs.append({**base, 'cond': 'room', 'limit': ROOM, 'max_tokens': ROOM + room})
print(len(jobs), 'requests;', 'by kind:', {k: sum(1 for j in jobs if j['kind'] == k and j['cond'] == 'room') for k in ('reply', 'restate', 'repair')},
      '; instructions rebuilt differ from the recorded ones (reply calls):', mismatch or 'none', flush=True)
if DRY:
    sys.exit(0)

lock = threading.Lock()
done = []
def run(j):
    while session_running():
        time.sleep(30)
    loop.QUIET.on = True
    body = {"model": j['model'], "messages": [{"role": "system", "content": j['system']}, {"role": "user", "content": j['user']}], "temperature": j['temperature'],
            "max_tokens": j['max_tokens'], "response_format": {"type": "json_schema", "json_schema": {"name": "turn", "schema": j['schema']}}, "thinking_token_budget": j['limit']}
    keep = {k: j[k] for k in ('sid', 'n', 'turn', 'kind', 'cond', 'limit', 'max_tokens', 'orig', 'orig_rt', 'orig_seconds', 'orig_limit', 'prompt_tokens')}
    t0 = time.time()
    try:
        r = loop.post_stream(loop.API + "/chat/completions", body, 3600)
        ch = r["choices"][0]; u = r.get("usage", {}); c = ch["message"].get("content") or ""
        try:
            k = key(j['kind'], json.loads(c))
        except Exception:
            k = None
        res = keep | {'rt': (u.get('completion_tokens_details') or {}).get('reasoning_tokens'), 'out': u.get('completion_tokens'), 'finish': ch.get('finish_reason'),
                      'parsed': k is not None, 'key': k, 'seconds': round(time.time() - t0, 1), 'at': time.strftime('%H:%M:%S')}
        text = {'sid': j['sid'], 'n': j['n'], 'cond': j['cond'], 'reasoning': ch["message"].get("reasoning") or "", 'answer': c}
    except Exception as e:
        res = keep | {'error': f'{type(e).__name__}: {e}'[:300], 'seconds': round(time.time() - t0, 1)}
        text = None
    with lock:
        done.append(res)
        (OUT / 'results.json').write_text(json.dumps(done, indent=1) + '\n')
        if text:
            with (OUT / 'texts.jsonl').open('a') as f:
                f.write(json.dumps(text) + '\n')
        print(f"{len(done):>3}/{len(jobs)} {res['at'] if 'at' in res else ''} {j['sid']} n{j['n']} {j['kind']:<7} {j['cond']:<4} thinking {res.get('rt')} of {j['limit']} "
              f"{res.get('finish')} {res['seconds']} s{' ERROR ' + res['error'] if 'error' in res else ''}", flush=True)
    return res

# the long requests first, so that the end is not one long request alone
jobs.sort(key=lambda j: (j['cond'] != 'room', j['kind'] != 'reply'))
with ThreadPoolExecutor(CONC) as pool:
    list(pool.map(run, jobs))
print('all done', time.strftime('%H:%M:%S'), flush=True)
