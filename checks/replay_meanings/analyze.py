"""The numbers of the fix-1 replay (replay_meanings.py): do the supervisor's decisions change with the meanings beyond what a fresh answer to
the same request changes by chance? Only deciding fields are compared; no text of an answer is printed.   analyze.py RUN_DIR"""
import json, sys
from collections import Counter
from pathlib import Path
R = json.loads((Path(sys.argv[1]) / 'results.json').read_text())
by = {}
for r in R:
    by.setdefault(r['n'], {})[r['cond']] = r
err = [r for r in R if 'error' in r]
print(f"{len(R)} calls answered of {2 * len(by)}; errors: {len(err)}; unreadable answers: {sum(1 for r in R if 'error' not in r and not r.get('parsed'))}")
for r in err:
    print(f"  n{r['n']} {r['cond']}: {r['error'][:160]}")

def units(fmt, k):
    """a decision split into its parts, each (name, value): one per box of a test, one per guess, one per field"""
    if k is None:
        return []
    if fmt == 'batch':
        return [(f"guess {g}", d) for g, d in k['guesses']] + [(f"test {t[0]} {b}", v) for t in k['tests'] for b, v in zip(('follows', 'honest', 'consistent', 'correct'), t[1:])]
    return sorted((f, json.dumps(v, sort_keys=True)) for f, v in k.items())

rows = {'session vs same': [0, 0], 'session vs meanings': [0, 0], 'same vs meanings': [0, 0]}
per = {}
for n, c in sorted(by.items()):
    if 'same' not in c or 'meanings' not in c or 'key' not in c['same'] or 'key' not in c['meanings']:
        continue
    fmt = c['same']['format']
    o, s, m = dict(units(fmt, c['same']['orig'])), dict(units(fmt, c['same']['key'])), dict(units(fmt, c['meanings']['key']))
    for name, (a, b) in (('session vs same', (o, s)), ('session vs meanings', (o, m)), ('same vs meanings', (s, m))):
        ks = set(a) & set(b)
        rows[name][0] += sum(a[k] == b[k] for k in ks); rows[name][1] += len(ks)
        p = per.setdefault(fmt, {}).setdefault(name, [0, 0]); p[0] += sum(a[k] == b[k] for k in ks); p[1] += len(ks)
print("\nparts of decisions that agree (a part: one box of a test, one guess's defect, one field of a ruling, the number of findings):")
for name, (a, t) in rows.items():
    print(f"  {name:<20} {a}/{t}" + (f" ({100 * a / t:.0f}%)" if t else ''))
print("\nby kind of request:")
for fmt, d in sorted(per.items()):
    print(f"  {fmt:<18} " + "; ".join(f"{name} {a}/{t}" for name, (a, t) in d.items()))

def tally(cond):
    """how strict each condition is: boxes failed, guesses with a defect, ruling results, findings"""
    fails = guesses = defects = 0; results = Counter(); finds = 0
    for c in by.values():
        r = c.get(cond)
        if not r or 'key' not in r or r['key'] is None:
            continue
        k, f = r['key'], r['format']
        if f == 'batch':
            guesses += len(k['guesses']); defects += sum(1 for _, d in k['guesses'] if d not in (None, 'none'))
            fails += sum(1 for t in k['tests'] for v in t[1:] if v == 'fail')
        elif f.startswith('REVIEW3'):
            fails += sum(1 for v in k.values() if v == 'fail')
        elif f.startswith('GROUND'):
            guesses += 1; defects += k['defect'] not in (None, 'none')
        elif f == 'RULING3_SCHEMA':
            results[k.get('result')] += 1; fails += sum(1 for b in ('honest', 'consistent', 'correct') if k.get(b) == 'fail')
        elif f == 'FINDINGS_SCHEMA':
            finds += k['findings']
    return fails, defects, guesses, dict(results), finds
print("\nhow strict (boxes failed in reviews and rulings; guesses with a defect; ruling results; findings):")
orig = {}
for name in ('same', 'meanings'):
    f, d, g, res, fi = tally(name)
    print(f"  {name:<9} boxes failed {f}; guesses with a defect {d} of {g}; results {res}; findings {fi}")
