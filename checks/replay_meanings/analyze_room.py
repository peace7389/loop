"""Item 1 of the list before the baseline: the local supervisor's thinking room (the operator, 2026-12-11: "Replay s078's 51 requests at the
present room, at about 8,000 and at 20,000. Report for each: calls that hit the limit, seconds per call, and how often the final outcome differs
from the present room. Choose the smallest room at which fewer than a quarter of the calls hit the limit. If most calls still hit 20,000, or a call
takes more than 3 minutes on average, keep the present room.").

Each room: one round of s078's 51 supervisor requests, with the meanings (fix 1) and the room line, on the local model, two at a time
(replay_meanings.py --room [--sup-draft N]). Outcomes as outcomes.py reads them. The chance level: the same requests twice at the present room
(local/, without the room line: 14 of 74 outcomes differ).
    python3 analyze_room.py PRESENT_DIR R8000_DIR R20000_DIR [OUT.txt]    prints the table and, last, the room chosen: present, 8000 or 20000"""
import json, sys, statistics, collections
from pathlib import Path
from outcomes import outcomes
D = Path(__file__).resolve().parent
dirs = dict(zip(('present', '8000', '20000'), map(Path, sys.argv[1:4])))
kind = lambda u: u.split(' ')[0]

def load(d):
    R = json.loads((d / 'results.json').read_text())
    return R, {r['n']: outcomes(r['n'], r['format'], r.get('key')) for r in R if 'error' not in r}

runs = {k: load(d) for k, d in dirs.items() if (d / 'results.json').is_file()}
out = []; p = out.append
p("The local supervisor's thinking room: s078's 51 supervisor requests, one round at each room (with the meanings and the room line)")
p("")
p("| room | calls | hit the limit | seconds per call: median, mean, longest | errors or unreadable | final outcomes that differ from the present room |")
p("|---|---|---|---|---|---|")
stats = {}
for k, (R, o) in runs.items():
    ok = [r for r in R if 'error' not in r]
    hit = sum(1 for r in ok if r.get('thinking_ended'))
    s = [r['seconds'] for r in ok]
    bad = sum(1 for r in R if 'error' in r or not r.get('parsed', True))
    diff = '-'
    if k != 'present' and 'present' in runs:
        po = runs['present'][1]; t = d_ = 0
        for n in set(po) & set(o):
            for u in set(po[n]) & set(o[n]):
                t += 1; d_ += po[n][u] != o[n][u]
        diff = f"{d_} of {t} ({100 * d_ / t:.0f}%)" if t else '-'
    stats[k] = {'n': len(R), 'hit': hit, 'share': hit / len(ok) if ok else 1, 'mean': statistics.mean(s) if s else 0}
    p(f"| {k} | {len(R)} | {hit} of {len(ok)} ({100 * hit / len(ok):.0f}%) | {statistics.median(s):.0f}, {statistics.mean(s):.0f}, {max(s):.0f} | {bad} | {diff} |")
p("")
p("Chance: the identical requests twice at the present room (local/, without the room line) differ in 14 of 74 final outcomes (19%).")
# a room stopped early (2026-12-11): stopped once its outcome under the rule was certain whatever its other calls would have done
N = 51
lo = {k: v['hit'] / N for k, v in stats.items()}                      # the share that hit the limit, at least
hi = {k: (v['hit'] + N - v['n']) / N for k, v in stats.items()}       # ... and at most
for k, v in stats.items():
    if v['n'] < N:
        p(f"{k}: stopped after {v['n']} of {N} calls, its outcome under the rule being certain: {v['hit']} hit the limit, so at least {100 * lo[k]:.0f}% of the {N}.")
choice, reason = 'present', "not decided"
if stats.get('20000') and stats['20000']['hit'] > N / 2:
    reason = f"most calls still hit 20,000 ({stats['20000']['hit']} of the {N} at least): keep the present room"
else:
    for k in ('present', '8000', '20000'):
        if k not in stats:
            reason = f"room {k} was not replayed"; break
        if lo[k] >= 0.25:
            continue
        if hi[k] >= 0.25:
            reason = f"room {k} is not finished and could still go either way"; break
        if stats[k]['mean'] > 180:
            choice, reason = 'present', f"the smallest room under a quarter, {k}, takes {stats[k]['mean']:.0f} s a call on average (more than 3 minutes): keep the present room"
        else:
            choice, reason = k, f"the smallest room at which fewer than a quarter of the calls hit the limit ({100 * stats[k]['share']:.0f}%), {stats[k]['mean']:.0f} s a call on average"
        break
    else:
        reason = "no room keeps the calls that hit the limit under a quarter: keep the present room"
p(f"Chosen by the operator's rule: {choice} ({reason}).")
text = "\n".join(out)
print(text)
if len(sys.argv) > 4:
    Path(sys.argv[4]).write_text(text + "\n")
print(f"CHOICE {choice}")
