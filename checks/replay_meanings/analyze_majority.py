"""The majority test (the operator, 2026-12-11: "Run the majority test now (357 calls). Also report, for each of the 51 requests, the split of
its answers"; plans/2026-12-11-supervisor-majority-plan.md, step 1).

Nine answers to each of s078's 51 supervisor requests, all to the identical request: the session's own, the "same" condition of the two
fix-1 rounds (run1, run2), and seven more (majority/, replay_meanings.py --cond same --repeat 7). Each answer is turned into its final
outcome(s) as the harness reads them:
  a test (design review, or a test inside the batched first review): approved only when every box passes, else not approved
    (sent back, or held in its last round: the round decides that, not the answer);
  a guess (ground review, or a guess inside the batched review): approved when it has no defect, else sent back;
  a ruling: its result only when all three boxes pass and the result agrees with the rule checks, else inconclusive (as _rule3 does);
  a look: whether it raised a finding; an appeal: its result.
Only answers' deciding fields are read: no draft.  Usage: python3 analyze_majority.py [OUT.txt]"""
import json, sys, itertools, collections, random
from pathlib import Path
D = Path(__file__).resolve().parent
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

# the nine answers of each request
ans = collections.defaultdict(list)   # n -> [(name, outcomes)]
info = {}
for name, f in (('run1', D / 'run1/results.json'), ('run2', D / 'run2/results.json')):
    for r in json.load(open(f)):
        if r['cond'] != 'same':
            continue
        info[r['n']] = (r['format'], r['step'], r['turn'])
        if name == 'run1':
            ans[r['n']].append(('session', outcomes(r['n'], r['format'], r['orig'])))
        ans[r['n']].append((name, outcomes(r['n'], r['format'], r.get('key'))))
for r in json.load(open(D / 'majority/results.json')):
    ans[r['n']].append((f"rep{r['rep']}", outcomes(r['n'], r['format'], r.get('key'))))

def maj(xs):   # the majority of an odd number of answers, or None (no outcome has more than half)
    v, c = collections.Counter(xs).most_common(1)[0]
    return v if c * 2 > len(xs) else None
NOMAJ = 'inconclusive'   # a ruling (or any item) with no majority among three: the plan's fallback

units = []   # (n, item, [the outcomes of the answers that gave one])
for n in sorted(ans):
    items = sorted({u for _nm, o in ans[n] for u in o})
    for u in items:
        xs = [o[u] for _nm, o in ans[n] if u in o]
        units.append((n, u, xs, {nm: o.get(u) for nm, o in ans[n]}))

out = []
p = lambda *a: out.append(' '.join(str(x) for x in a))
kind = lambda u: u.split(' ')[0]
p(f"The majority test on s078's 51 supervisor requests: {sum(len(v) for v in ans.values())} answers ({', '.join(f'{k}: {v}' for k, v in sorted(collections.Counter(len(v) for v in ans.values()).items()))} answers per request); "
  f"{len(units)} decided items (a batched review decides several).")
p()
# 1. single answers: every pair of answers to the same item
tot, dif = collections.Counter(), collections.Counter()
for n, u, xs, _ in units:
    for a, b in itertools.combinations(xs, 2):
        tot[kind(u)] += 1; dif[kind(u)] += a != b
p("1. Two single answers to the identical request, every pair: how often the final outcome differs")
for k in ('test', 'guess', 'ruling', 'look', 'appeal'):
    if tot[k]:
        p(f"   {k:<7} {dif[k]:>4} of {tot[k]:>4} ({100 * dif[k] / tot[k]:.0f}%)")
p(f"   all     {sum(dif.values()):>4} of {sum(tot.values()):>4} ({100 * sum(dif.values()) / sum(tot.values()):.0f}%)")
# 2. majorities of three: every pair of disjoint triples
tot3, dif3, ties, trip = collections.Counter(), collections.Counter(), 0, 0
for n, u, xs, _ in units:
    idx = range(len(xs))
    for A in itertools.combinations(idx, 3):
        rest = [i for i in idx if i not in A]
        ma = maj([xs[i] for i in A]); trip += 1; ties += ma is None
        for B in itertools.combinations(rest, 3):
            if B < A:
                continue
            mb = maj([xs[i] for i in B])
            tot3[kind(u)] += 1; dif3[kind(u)] += (ma or NOMAJ) != (mb or NOMAJ)
p()
p("2. The majority of three answers against another majority of three (no answer shared), every such pair: how often the outcome differs")
for k in ('test', 'guess', 'ruling', 'look', 'appeal'):
    if tot3[k]:
        p(f"   {k:<7} {100 * dif3[k] / tot3[k]:5.1f}%   (single answers: {100 * dif[k] / tot[k]:.0f}%)")
p(f"   all     {100 * sum(dif3.values()) / sum(tot3.values()):5.1f}%   (single answers: {100 * sum(dif.values()) / sum(tot.values()):.0f}%)")
p(f"   three answers with no majority (three different results, rulings only): {ties} of {trip} triples")
# 2b. how split the items are: the share of the answers that are not the most common outcome
sp = collections.Counter()
for n, u, xs, _ in units:
    m = 1 - collections.Counter(xs).most_common(1)[0][1] / len(xs)
    sp['all the same' if m == 0 else 'one answer in eight or fewer differs' if m <= 1 / 8 else 'up to a third differ' if m <= 1 / 3 else 'more than a third differ (close to even)'] += 1
p("   how split the items are: " + '; '.join(f"{k}: {sp[k]}" for k in ('all the same', 'one answer in eight or fewer differs', 'up to a third differ', 'more than a third differ (close to even)')) + f" (of {len(units)})")
# 3. scheme (b): two answers, a third only when they differ
rnd = random.Random(1); totb = difb = calls = draws = 0
for n, u, xs, _ in units:
    for _ in range(2000):
        s = rnd.sample(range(len(xs)), min(6, len(xs)))
        def scheme(ix):
            a, b, c = (xs[i] for i in ix)
            return (a, 2) if a == b else ((maj([a, b, c]) or NOMAJ), 3)
        (oa, ca), (ob, cb) = scheme(s[:3]), scheme(s[3:6])
        totb += 1; difb += oa != ob; calls += ca + cb; draws += 2
p()
p(f"3. Two answers, a third only when they differ: two such decisions differ {100 * difb / totb:.1f}% of the time; {calls / draws:.2f} calls a decision on average")
# 4. the session's own decisions that the majority of the other eight reverses
p()
p("4. The session's own outcome against the majority of the replays (up to eight; a tie: not counted as a reversal)")
rev = []
for n, u, xs, by in units:
    own = by.get('session')
    others = [v for nm, v in by.items() if nm != 'session' and v is not None]
    if own is None or not others:
        continue
    c = collections.Counter(others); top, cnt = c.most_common(1)[0]
    if top != own and cnt * 2 > len(others):
        rev.append((n, u, own, top, cnt, len(others)))
for n, u, own, top, cnt, m in rev:
    st = C[n].get('step') or {}
    p(f"   n{n:<3} {st.get('step')} {st.get('about') or ''} {u}: the session {own}; {cnt} of {m} replays {top}")
p(f"   {len(rev)} of {sum(1 for x in units if x[3].get('session') is not None)} items reversed")
# 5. the four tests approved in the session and later ruled unfair
p()
p("5. The tests approved in the session and later ruled unfair: their last design review and their ruling, answer by answer")
pos = {r['id']: i for i, r in enumerate(L)}
for v in (r for r in L if r['type'] == 'verdict' and r.get('by') == 'supervisor'):
    x, h = v['body'].get('experiment'), v['body'].get('for')
    if x not in pos or v['body'].get('fair') is not False:
        continue
    b = [r for r in L[:pos[x]] if r['type'] == 'review' and r['body'].get('gate') == 'design' and r['body'].get('for') == h]
    if not (b and b[-1]['body'].get('decision') == 'approved'):
        continue
    des = [n for n in C if (C[n].get('step') or {}).get('step') == 'design' and C[n]['step'].get('about') == h and n < min((m for m in C if (C[m].get('step') or {}).get('step') == 'ruling' and C[m]['step'].get('about') == h), default=10 ** 9)]
    bat = [n for n in C if info.get(n, ('',))[0] == 'batch' and any(u == f'test {h}' for nn, u, _x, _b in units if nn == n)]
    last = max(des + bat) if des + bat else None
    rul = [n for n in C if (C[n].get('step') or {}).get('step') == 'ruling' and C[n]['step'].get('about') == h]
    for label, n, item in (('design review', last, 'test' if last in des else f'test {h}'), ('ruling', rul[-1] if rul else None, 'ruling')):
        if n is None:
            p(f"   {h} {label}: not found"); continue
        xs = next((xs for nn, u, xs, _b in units if nn == n and u == item), [])
        p(f"   {h} {label} (n{n}): {dict(collections.Counter(xs))}; majority {maj(xs) or 'none'}")
# 6. every request's split
p()
p("6. Every request: the split of its answers (session, run1, run2, rep0-rep6), per decided item")
for n in sorted(ans):
    st = C[n].get('step') or {}
    parts = [f"{u}: " + ', '.join(f"{v} {c}" for v, c in collections.Counter(xs).most_common()) for nn, u, xs, _b in units if nn == n]
    p(f"   n{n:<3} turn {info[n][2]:<2} {st.get('step') or info[n][1]:<8} {st.get('about') or '':<4} " + ('; '.join(parts) or '(no decided item)'))
text = '\n'.join(out)
print(text)
if len(sys.argv) > 1:
    Path(sys.argv[1]).write_text(text + '\n')
