"""The ideas lane (viewer/evidence_ideas.js), step 1 of same_standing.sh: on a SCRATCH copy (EV_PORT), for every session named, the page's ideas
(EV.ideaAll) at the end and at the last step of every turn of the replay, each with the records the page shows at that step; written to OUT.json.
No model, nothing is run.
    LD_LIBRARY_PATH=~/research/tools/chromelibs/lib EV_PORT=8617 ~/research/tools/pw/bin/python -I page_ideas.py OUT.json SID [SID ...]"""
import asyncio, json, os, sys
from playwright.async_api import async_playwright

PORT = os.environ.get("EV_PORT", "8617")
assert PORT != "8600", "a scratch copy only"
BASE = f"http://127.0.0.1:{PORT}/viewer/index.html"
OUT, SIDS = sys.argv[1], sys.argv[2:]
DUMP = """() => { const M = EV.M, pick = i => ({ id: i.id, turn: i.turn, standing: i.standing, gone: i.gone ? i.gone.kind : null,
  tests: i.tests.map(t => [t.hyp, t.ruling, t.ruling ? t.outcome : t.result === 'dropped' ? 'given up before its test' : 'not tested yet'].concat('look' in t ? [t.look ? t.look.decides : null] : [])),
  rival: i.rival ? [i.rival.hyp, i.rival.ruling] : null, joins: i.joins.map(j => j.id),
  readings: (i.readings || []).map(c => [c.claim, c.reading, c.shows, c.status]) });
  const turns = [...new Set((M.recs || []).map(r => r.turn))].filter(t => t != null).sort((a, b) => a - b), out = [];
  const at = k => { EV.s.step = k; M._ideas = null; const vis = (M.recs || []).filter(r => EV.seen(r.id)).map(r => r.id); return { step: k, visible: vis, ideas: EV.ideaAll().map(pick) }; };
  turns.forEach(t => { const ks = (M.recs || []).filter(r => r.turn === t).map(r => M.recStep[r.id]).filter(k => k != null); if (ks.length) out.push({ turn: t, ...at(Math.max(...ks)) }); });
  EV.s.step = null; M._ideas = null; const end = { turn: 'end', step: null, visible: (M.recs || []).map(r => r.id), ideas: EV.ideaAll().map(pick) };
  return { supervised: !!M.supervised, ended: !!M.ended, at: out, end }; }"""


async def main():
    res = {}
    async with async_playwright() as p:
        br = await p.chromium.launch()
        ctx = await br.new_context(viewport={"width": 1500, "height": 1000})
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        for sid in SIDS:
            await pg.goto(f"{BASE}?session={sid}")
            await pg.wait_for_function("(s) => typeof EV !== 'undefined' && EV.M && EV.M.id === s && document.getElementById('ev-head')", arg=sid, timeout=90000)
            await pg.wait_for_timeout(500)
            res[sid] = await pg.evaluate(DUMP)
            res[sid]["errors"] = list(errs)
            errs.clear()
            print(f"{sid}: {len(res[sid]['end']['ideas'])} ideas, {len(res[sid]['at'])} turns", flush=True)
        await br.close()
    with open(OUT, "w") as f:
        json.dump(res, f)

asyncio.run(main())
