"""The thinking-limit replay's numbers (replay_cut.py): where the thinking stops with 48,000 tokens of room, and whether the decisions change
beyond what a fresh sample at the old limit changes by chance. Numbers only; no text of a call.   analyze.py RUN_DIR"""
import json, sys, statistics as st
from pathlib import Path
R = json.loads((Path(sys.argv[1]) / 'results.json').read_text())
by = {}
for r in R:
    by.setdefault((r['sid'], r['n']), {})[r['cond']] = r
def q(xs):
    xs = sorted(xs)
    if not xs: return '-'
    return f"median {int(st.median(xs)):,}, quartiles {int(xs[len(xs)//4]):,}-{int(xs[(3*len(xs))//4]):,}, max {max(xs):,}"
print(f"{len(R)} requests answered of 94; errors: {sum('error' in r for r in R)}")
for kind in ('reply', 'restate', 'repair'):
    rows = [v for v in by.values() if 'room' in v and v['room'].get('kind') == kind]
    room = [v['room'] for v in rows if 'rt' in v['room'] and v['room']['rt'] is not None]
    same = [v['same'] for v in rows if 'same' in v and v['same'].get('rt') is not None]
    lim = rows[0]['room']['orig_limit'] if rows else None
    print(f"\n== {kind} (limit in the sessions {lim:,}; {len(rows)} requests)" if lim else f"\n== {kind}")
    if not room: continue
    print(f"  48,000 room: thinking {q([r['rt'] for r in room])}; still at 48,000: {sum(r['rt'] >= 47999 for r in room)}; "
          f"stopped under the old limit: {sum(r['rt'] < lim - 1 for r in room)}; ended by length: {sum(r.get('finish') == 'length' for r in room)}; unreadable: {sum(not r.get('parsed') for r in room)}")
    if same:
        print(f"  old limit, again: at the limit again {sum(r['rt'] >= r['limit'] - 1 for r in same)} of {len(same)}; unreadable: {sum(not r.get('parsed') for r in same)}")
    print(f"  seconds: 48,000 room {q([r['seconds'] for r in room])}; old limit again {q([r['seconds'] for r in same])}; in the sessions {q([r['orig_seconds'] or 0 for r in room])}")
    def agree(a, b, fields):
        if a is None or b is None: return None
        return all(a.get(f) == b.get(f) for f in fields)
    fields = {'reply': [('the move', ['move']), ('the simulations asked', ['move', 'runs']), ('the hypotheses given up', ['drop']), ('the recommendation', ['move', 'recommendation'])],
              'restate': [('what it revises and competes with', ['revises', 'competes_with']), ('the records it is about', ['about'])],
              'repair': [('the competing guess and its prediction', ['competes_with', 'rival_predicts']), ('the simulations', ['runs'])]}[kind]
    for name, fs in fields:
        both = [v for v in rows if 'same' in v and v['room'].get('key') and v['same'].get('key') and v['room'].get('orig')]
        o_s = sum(agree(v['room']['orig'], v['same']['key'], fs) for v in both)
        o_r = sum(agree(v['room']['orig'], v['room']['key'], fs) for v in both)
        s_r = sum(agree(v['same']['key'], v['room']['key'], fs) for v in both)
        print(f"  same {name}: session vs old limit again {o_s}/{len(both)}; session vs 48,000 room {o_r}/{len(both)}; old limit again vs 48,000 room {s_r}/{len(both)}")
    if kind == 'reply':
        moves = lambda c: [v[c]['key']['move'] if c != 'orig' else v['room']['orig']['move'] for v in rows if (c == 'orig' and v['room'].get('orig')) or (c != 'orig' and c in v and v[c].get('key'))]
        from collections import Counter
        print(f"  moves: in the sessions {dict(Counter(moves('orig')))}; old limit again {dict(Counter(moves('same')))}; 48,000 room {dict(Counter(moves('room')))}")
