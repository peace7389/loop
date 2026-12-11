"""Item 4 of the list before the baseline (the operator, 2026-12-11: "Fix 3: the settings' meanings, and the mark levels as they act on these
ports"), its replay. Four of s078's turn requests to the researcher (turns 1, 5, 9, 12) are sent to the local model as recorded ("recorded") and with
this branch's settings_part put after the brief, where the harness now puts it ("fixed"), each twice, with the recorded instructions, temperature
and most tokens, and the answer format s078's own harness built (FORMAT, from checks/picture/built_format.py). The supervisor is not shown the
settings, so its requests do not change. Only answers are kept: the model's thinking is neither kept nor printed.
    python3 -I replay_settings.py OUT_DIR FORMAT.json [--dry]          then: python3 -I replay_settings.py OUT_DIR --analyze"""
import json, re, sys, time, statistics
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
H = Path(__file__).resolve().parents[2] / 'harness'; sys.path.insert(0, str(H))
ARGS = sys.argv[1:]; sys.argv = sys.argv[:1]
import loop
OUT = Path(ARGS[0]); OUT.mkdir(parents=True, exist_ok=True)
SESS = Path.home() / 'project/sessions/s078'
MODEL = 'Qwen/Qwen3.8-Flash-Next-FP8'
TURNS = (1, 35, 55, 70)   # the call numbers of the turn requests replayed: turns 1, 5, 9, 12
brief = json.loads((SESS / 'session.json').read_text())['given']
USE = re.compile(r'\b(100|400)\s?KB\b|kminKb|kmaxKb|\bpmax\b|marking starts|marks every', re.I)   # an answer that uses the marking levels

def runs_key(runs):
    num = lambda v: float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v
    return sorted(json.dumps({k: num(v) for k, v in (r.get("params") or {}).items()}, sort_keys=True) for r in (runs or []) if isinstance(r, dict))

def reply_key(a):
    """the deciding fields of a reply (as checks/picture/replay_picture.py reads them)"""
    if not isinstance(a, dict):
        return None
    ex = a.get("experiment") if isinstance(a.get("experiment"), dict) else {}
    rep = a.get("report") if isinstance(a.get("report"), dict) else None
    return {"move": "report" if rep else "experiment" if ex else "tools" if a.get("requests") else "other",
            "tests": sorted(map(str, ex.get("tests") or [])), "simulations": runs_key(ex.get("runs")),
            "tools": sorted(f"{q.get('tool')}({(q.get('args') or {}).get('run_id', '')})" for q in a.get("requests") or [] if isinstance(q, dict)),
            "drop": sorted(str(d.get("for") or d.get("id") if isinstance(d, dict) else d) for d in a.get("drop") or []),
            "recommendation": json.dumps(rep.get("recommendation"), sort_keys=True) if rep else None}

if '--analyze' in ARGS:
    R = json.loads((OUT / 'results.json').read_text())
    by = {}
    for r in R:
        by.setdefault(r['n'], {})[(r['cond'], r['rep'])] = r
    out = []; p = out.append
    p(f"Item 4 replay: {len(R)} answers; errors {sum('error' in r for r in R)}; unreadable or not in the format {sum(1 for r in R if 'error' not in r and not r['in_format'])}; "
      f"thinking ended at its limit: recorded {sum(1 for r in R if r['cond'] == 'recorded' and r.get('thinking_ended'))}, fixed {sum(1 for r in R if r['cond'] == 'fixed' and r.get('thinking_ended'))} (of {len(R) // 2} each)")
    for cond in ('recorded', 'fixed'):
        s = [r['seconds'] for r in R if r['cond'] == cond and 'error' not in r]
        p(f"  {cond}: seconds per call median {statistics.median(s):.0f}, mean {statistics.mean(s):.0f}; answers that use the marking levels: "
          f"{sum(1 for r in R if r['cond'] == cond and r.get('uses_marks'))} of {sum(1 for r in R if r['cond'] == cond)}")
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
    for n, v in sorted(by.items()):
        p(f"  n{n} (turn {v[('recorded', 0)]['turn']}): moves " + ", ".join(f"{c}#{i} {v[(c, i)]['key']['move'] if v.get((c, i), {}).get('key') else '-'}" for c in ('recorded', 'fixed') for i in (0, 1)))
    text = "\n".join(out); print(text); (OUT / 'summary.txt').write_text(text + "\n")
    sys.exit(0)

FORMAT = json.loads(Path(ARGS[1]).read_text())['schema']
PART = loop.settings_part(brief)
C = {c['n']: c for c in (json.loads(l) for l in open(SESS / 'calls.jsonl') if l.strip())}
jobs = []
for n in TURNS:
    c = C[n]; u = c['user']
    i = u.index('SIMULATION BUDGET:')
    assert u[:i].endswith('\n\n') and 'BRIEF:\n' in u[:i]
    for cond, text in (('recorded', u), ('fixed', u[:i] + PART + u[i:])):
        for rep in (0, 1):
            jobs.append({'n': n, 'turn': c['turn'], 'cond': cond, 'rep': rep, 'user': text, 'system': c['system'], 'temperature': c['temperature'], 'max_tokens': c['max_tokens']})
print(f"{len(jobs)} calls: turn requests {TURNS}, recorded and fixed, twice each; the part added: {len(PART)} characters", flush=True)
if '--dry' in ARGS:
    sys.exit(0)
done = []
def run(j):
    t0 = time.time()
    keep = {k: j[k] for k in ('n', 'turn', 'cond', 'rep')}
    try:
        content, _thinking, finish, usage = loop.ask(MODEL, j['system'], j['user'], FORMAT, True, j['temperature'], j['max_tokens'])
        try:
            a = json.loads(content)
        except ValueError:
            a = None
        need = FORMAT.get('required') or []
        res = keep | {'key': reply_key(a), 'in_format': isinstance(a, dict) and all(k in a for k in need), 'finish': finish, 'uses_marks': bool(a) and bool(USE.search(json.dumps(a))),
                      'thinking_ended': 'draft_ended_at' in usage, 'seconds': round(time.time() - t0, 1), 'answer': a}
    except Exception as e:
        res = keep | {'error': f'{type(e).__name__}: {e}'[:300], 'seconds': round(time.time() - t0, 1)}
    done.append(res)
    (OUT / 'results.json').write_text(json.dumps(done, indent=1) + '\n')
    print(f"{len(done):>2}/{len(jobs)} {time.strftime('%H:%M:%S')} n{j['n']:<3} {j['cond']:<8} #{j['rep']} {res.get('finish')} {res['seconds']} s" + (f" ERROR {res['error']}" if 'error' in res else ''), flush=True)
jobs.sort(key=lambda j: (j['rep'], j['n'], j['cond']))
with ThreadPoolExecutor(2) as pool:
    list(pool.map(run, jobs))
