"""Two rounds of the identical requests, compared by final outcome (the operator, 2026-12-11: "replay s078's 51 supervisor requests on the local
model, each twice, as recorded (with the meanings ...). Report how often the final outcome differs between the two rounds, in the same table as
the DeepSeek replay, and the seconds per call").

Usage: python3 analyze_rounds.py [OUT.txt]. Compares, by the outcome rules of outcomes.py:
  local     the model server's model, condition "meanings", round 0 against round 1 (local/results.json)
  DeepSeek  DeepSeek V4 Flash on OpenRouter, condition "meanings", run1 against run2 (the same requests, the same text)
  DeepSeek  condition "same" (the requests without the meanings), run1 against run2, for reference"""
import json, sys, statistics, collections
from pathlib import Path
from outcomes import outcomes
D = Path(__file__).resolve().parent
kind = lambda u: u.split(' ')[0]
KINDS = ('test', 'guess', 'ruling', 'look', 'appeal')

def pairs(a, b):
    """{n: outcomes} twice -> Counter of items compared and items that differ, by kind; items in both answers only"""
    tot, dif = collections.Counter(), collections.Counter()
    for n in set(a) & set(b):
        for u in set(a[n]) & set(b[n]):
            tot[kind(u)] += 1; dif[kind(u)] += a[n][u] != b[n][u]
    return tot, dif

def load(f, cond, rep=None):
    R = [r for r in json.load(open(f)) if r['cond'] == cond and (rep is None or r.get('rep') == rep)]
    return {r['n']: outcomes(r['n'], r['format'], r.get('key')) for r in R if 'error' not in r}, R

loc0, L0 = load(D / 'local/results.json', 'meanings', 0)
loc1, L1 = load(D / 'local/results.json', 'meanings', 1)
dm1, M1 = load(D / 'run1/results.json', 'meanings'); dm2, M2 = load(D / 'run2/results.json', 'meanings')
ds1, S1 = load(D / 'run1/results.json', 'same'); ds2, S2 = load(D / 'run2/results.json', 'same')
cols = [('local, with the meanings', pairs(loc0, loc1)), ('DeepSeek, with the meanings', pairs(dm1, dm2)), ('DeepSeek, as recorded', pairs(ds1, ds2))]
out = []
p = out.append
p("Two rounds of s078's 51 supervisor requests, the identical request twice: how often the final outcome differs")
p("")
p("| outcome | " + " | ".join(c for c, _ in cols) + " |")
p("|---|" + "---|" * len(cols))
for k in KINDS + ('all',):
    cells = []
    for _c, (tot, dif) in cols:
        t, d = (sum(tot.values()), sum(dif.values())) if k == 'all' else (tot[k], dif[k])
        cells.append(f"{d} of {t} ({100 * d / t:.0f}%)" if t else "-")
    p(f"| {k} | " + " | ".join(cells) + " |")
p("")
def secs(R, name):
    s = [r['seconds'] for r in R if 'error' not in r]
    if not s:
        return f"{name}: no answer"
    errs = sum('error' in r for r in R); unread = sum(1 for r in R if 'error' not in r and not r.get('parsed', True))
    ended = sum(1 for r in R if r.get('thinking_ended'))
    return (f"{name}: {len(s)} answers; seconds per call median {statistics.median(s):.0f}, mean {statistics.mean(s):.0f}, longest {max(s):.0f}, "
            f"total {sum(s) / 60:.0f} min; errors {errs}, unreadable {unread}" + (f", thinking ended at its limit {ended}" if any('thinking_ended' in r for r in R) else ""))
p(secs(L0 + L1, "local (Qwen/Qwen3.8-Flash-Next-FP8, 2 at once)"))
p(secs(M1 + M2, "DeepSeek with the meanings (8 at once)"))
p(secs(S1 + S2, "DeepSeek as recorded (8 at once)"))
by = collections.defaultdict(list)
for r in L0 + L1:
    if 'error' not in r:
        by[r['format']].append(r['seconds'])
p("local seconds by kind of request (median): " + "; ".join(f"{f} {statistics.median(v):.0f} s ({len(v)})" for f, v in sorted(by.items())))
# how strict: how often each model approves, against the session's own answers
def rate(d, what):
    xs = [v for o in d.values() for u, v in o.items() if kind(u) == what]
    return f"{sum(v == 'approved' for v in xs)} of {len(xs)}" if xs else "-"
orig = {r['n']: outcomes(r['n'], r['format'], r['orig']) for r in S1}
p("")
p("How strict (approved, all answers of the condition): tests " + ", ".join(f"{n} {rate(d, 'test')}" for n, d in (('local r0', loc0), ('local r1', loc1), ('DeepSeek m1', dm1), ('DeepSeek m2', dm2), ('session', orig)))
  + "; guesses " + ", ".join(f"{n} {rate(d, 'guess')}" for n, d in (('local r0', loc0), ('local r1', loc1), ('DeepSeek m1', dm1), ('DeepSeek m2', dm2), ('session', orig))))
rul = lambda d: dict(collections.Counter(v for o in d.values() for u, v in o.items() if kind(u) == 'ruling'))
p("Rulings: " + "; ".join(f"{n} {rul(d)}" for n, d in (('local r0', loc0), ('local r1', loc1), ('DeepSeek m1', dm1), ('DeepSeek m2', dm2), ('session', orig))))
text = "\n".join(out)
print(text)
if len(sys.argv) > 1:
    Path(sys.argv[1]).write_text(text + "\n")
