"""The baseline comparison's numbers for one session (plans/2026-12-11-baseline-comparison.md). Records only: no draft is read.
Usage: python3 compare.py SID [SID ...]   (one JSON line per session)"""
import json, sys, datetime, collections, re
from pathlib import Path
SD = Path.home() / 'project/sessions'
def one(sid):
    d = SD / sid; m = json.loads((d / 'session.json').read_text()); L = [json.loads(l) for l in open(d / 'ledger.jsonl') if l.strip()]
    rep = [r for r in L if r['type'] == 'report']; rec = rep[-1]['body'].get('recommendation') if rep else None
    sims = [r for r in L if r['type'] == 'simulation']; ev = {}
    for r in sorted((SD / sid / 'runs').glob('r0*')):
        p = json.loads((r / 'params.json').read_text()); mt = json.loads((r / 'metrics.json').read_text()) if (r / 'metrics.json').is_file() else {}
        ev[r.name] = (p, mt.get('goodput_frac'))
    at = None
    changed = {r['body'].get('run_id') for r in sims if r['body'].get('fixed_changed')}   # runs that changed a fixed setting (--change-fixed on) are not the recommendation's case (2026-12-14: s087 r013, s088 r011)
    if isinstance(rec, dict):
        for rid, (p, g) in ev.items():
            if rid in changed:
                continue
            eq = lambda x, y: (float(x) == float(y)) if all(str(z).replace('.', '', 1).isdigit() for z in (x, y)) else str(x) == str(y)
            if all(eq(p.get(k), v) for k, v in rec.items() if k != 'crossSiteKm') and float(p.get('crossSiteKm', 0)) == 1000.0:
                at = (rid, g)
    vs = [r for r in L if r['type'] == 'verdict' and r.get('by') == 'supervisor']
    # without rivals (s085 on) the harness rules from the test's rule: no fairness ruling, counted as "by the harness"
    kinds = collections.Counter([f"{v['body'].get('result')} ({'fair' if v['body'].get('fair') else 'unfair'})" for v in vs]
                                + [f"{r['body'].get('result')} (by the harness)" for r in L if r['type'] == 'verdict' and r.get('by') == 'harness'])
    pos = {r['id']: i for i, r in enumerate(L)}; appr = unfair = 0
    for v in vs:
        x, h = v['body'].get('experiment'), v['body'].get('for')
        if x not in pos: continue
        b = [r for r in L[:pos[x]] if r['type'] == 'review' and r['body'].get('gate') == 'design' and r['body'].get('for') == h]
        if b and b[-1]['body'].get('decision') == 'approved':
            appr += 1; unfair += v['body'].get('fair') is False
    hs = [r['id'] for r in L if r['type'] == 'hypothesis']; tested = {h for r in L if r['type'] == 'experiment' for h in (r['body'].get('tests') or [])}
    reqs = [r['body'] for r in L if r['type'] == 'request' and r['body'].get('tool') in ('measure', 'series')]
    def named(a):   # the columns a request names (of, or the list of columns)
        c = a.get('columns'); c = c if isinstance(c, list) else [x.strip() for x in c.split(',')] if isinstance(c, str) else None
        return (str(a.get('of') or '') + ' ' + ' '.join(map(str, c or []))), c
    early = explicit = lc = lc_all = srv = srv_all = 0
    for q in reqs:
        a = q.get('args') or {}; text, cols = named(a); tf = a.get('t_from')
        try: tf = None if tf is None else float(tf)
        except (TypeError, ValueError): tf = None
        early += (tf is not None and tf < 0.1) or (q['tool'] == 'series' and tf is None)   # a series with no start begins at 0
        explicit += tf is not None and tf < 0.1
        lc += bool(re.search(r'\b(local_gbps|cross_site_gbps)\b', text)); lc_all += q['tool'] == 'series' and not a.get('probe') and cols is None
        srv += bool(re.search(r'\bserver\d+_', text)); srv_all += q['tool'] == 'series' and bool(a.get('probe')) and cols is None
    counts = {'measure and series requests': len(reqs), 'before 100 ms': f"{early} (asked explicitly: {explicit})",
              'local_gbps or cross_site_gbps': f"{lc} (and {lc_all} series with every column)", "a single server's column": f"{srv} (and {srv_all} probe series with every column)",
              'probe runs': sum(1 for r in L if r['type'] == 'request' and r['body'].get('tool') == 'probe')}
    ran = {(str(p.get('routing')), str(p.get('ccMode')), float(p.get('crossSiteKm', 0))) for p, _g in ev.values()}
    try: mins = round((datetime.datetime.fromisoformat(m['ended']) - datetime.datetime.fromisoformat(m['started'])).total_seconds() / 60)
    except Exception: mins = None
    return {'session': sid, 'recommendation': rec, 'goodput at it (1000 km)': at, 'rulings': dict(kinds), 'approved then unfair': f"{unfair} of {appr}",
            'never tested': f"{sum(h not in tested for h in hs)} of {len(hs)}", 'calls': m.get('calls_by_agent') or m.get('calls'), 'minutes': mins,
            'simulations': m.get('simulations'), 'turns': m.get('turns'), 'how': m.get('how'), 'requests': counts,
            'key points that count (the session ran the setting)': {'1 inside a site': True, '2 between sites': True,
                '3 HPCC and TIMELY': any(c in ('hpcc', 'timely') and km == 1000 for _r, c, km in ran), '4 DCTCP climb': ('adaptive', 'dctcp', 1000.0) in ran,
                '5 ECMP': any(r == 'ecmp' for r, _c, _k in ran)}}
for s in sys.argv[1:]:
    print(json.dumps(one(s), default=str))
