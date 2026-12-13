"""The change-fixed mode on the page (plans/2026-12-11-change-fixed-settings-plan.md, 2.G items 24 to 32, and section 8), on a SCRATCH copy
(EV_PORT) that holds cf1 (make_cf1.py: s078 with S13 beyond the brief) and the stored sessions s078 (RDMA, without the mode) and s006 (two-host):
    ev_cf_page.py [CF_SESSION]
  24 result   S13's settings: reorderPkts and simTimeMs in the main table (marked, the brief's value, the AI's sentence), not in the fold; the
              fold says "fixed unless the AI gave a reason"; S14 (no change) has no such row
  25 head     S13's head lists the fixed changes and never says "every other setting at its default"; simAtDefault is false for a simulation at
              every knob's default that changed a fixed setting (true without the change); the board's box of S13 says "Beyond the brief", its
              chip carries the flag
  26 words    simSays, namePop and nbPlan1 of X6 say the fixed changes, "(beyond the brief)"
  27 tiles    a design that differs from S13 only in a fixed setting, or that changed none while S13 did, is predicted as run, not reused;
              tilePlanDone of X6 counts reorderPkts among S13's differences
  28 best     with a simulation beyond the brief at the recommended settings before S7, bestData still picks S7
  29 kinds    S13's head shows the kinds' icons and warnings (▤ resource, ⏱ measurement); its mark's box lists them
  30 picture  rdmaPic at S13: "changed by the AI" for reorderPkts; at the brief's defaults: "fixed unless the AI gave a reason" for the opened
              settings; s078's picture has neither
  31 flags    the session's settings table has "fixed settings open: on" in cf1, no such row in s078
  32 lists    who decides what, the told/cannot lists, the brief's card and the walk say "unless the AI gave a reason" in cf1 only
  report      the final report has its part "Beyond the brief" (report card and the page's section); claim 2 (its beyond_brief names S13, the
              field the harness writes) and claim 10 (no field; its evidence cites S13) carry the mark, claim 1 does not; the claim's box says it
  box         the mark of S13 on its open panel: a box on hover that names the changes; the page does not move; the mark's text is at least 12 px
  form        New session: the tick "fixed settings" only in the RDMA form, after the notebook, ticked by default (2026-12-13); ticked: change_fixed true;
              not sent from the two-host form even when ticked before; filled in from cf1 it is ticked and sent; from s078 too (every new session)
  errors      no script error
Run as the page checks are: LD_LIBRARY_PATH=~/research/tools/chromelibs/lib EV_PORT=8615 ~/research/tools/pw/bin/python3 -I ev_cf_page.py cf1"""
import os, sys, asyncio
from playwright.async_api import async_playwright
PORT = os.environ.get("EV_PORT", "8615")
assert PORT != "8600", "a scratch copy only"
BASE = f"http://127.0.0.1:{PORT}/viewer/index.html"
CF = sys.argv[1] if len(sys.argv) > 1 else "cf1"
FAILED = []


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:60])


# every part of the session's page the items read, drawn in the page and read through the DOM (nothing is printed in full)
PARTS = r"""() => { const M = EV.M, P = new DOMParser(), dom = h => P.parseFromString('<div>' + h + '</div>', 'text/html'), out = {};
  const s13 = M.simById.S13, s14 = M.simById.S14, T6 = M.tests.find(t => t.exp === 'X6');
  // 24
  const rp = dom(EV.resultPanel(s13, null, { peers: EV.simPeers(s13) })), rp14 = dom(EV.resultPanel(s14, null, { peers: EV.simPeers(s14) }));
  const main = rp.querySelector('table[data-set="knobs"]'), fold = rp.querySelector('details[data-set="fixed"]');
  out.r_main = main ? [...main.querySelectorAll('tr[data-cf]')].map(r => [r.dataset.cf, r.textContent.includes('262144') || r.textContent.includes('300'), !!r.querySelector('[data-beyond]'), r.textContent.includes('“')]) : null;
  out.r_fold_has = fold ? [...fold.querySelectorAll('tr')].some(r => /^reorderPkts|^simTimeMs/.test((r.cells[0] || {}).textContent || '')) : null;
  out.r_fold_says = fold ? fold.querySelector('summary').textContent : null;
  out.r14_cf = rp14.querySelectorAll('tr[data-cf]').length;
  out.r_lead = (rp.querySelector('.ev-top p.sm') || {}).textContent || '';
  // 25 and 29
  const head = EV.simHead(s13, true).setting; out.h = head.replace(/<[^>]+>/g, '');
  const kn = M.brief.knobs, dflt = Object.fromEntries(Object.keys(kn).map(k => [k, kn[k].default]));
  out.at_plain = EV.simAtDefault({ id: 'SD', params: { ...s13.params, ...dflt } });
  out.at_cf = EV.simAtDefault({ id: 'SD', params: { ...s13.params, ...dflt }, fixedChanged: s13.fixedChanged, fixedWhy: s13.fixedWhy });
  EV.simMark(s13); const box = EV.OBJ_SAYS['beyond|S13']; out.box_facts = box ? box.facts.map(f => f[0] + ': ' + f[1]) : null;
  const g = document.querySelector('#ev g.sl[data-sim="S13"]'); out.board = g ? [g.dataset.beyond || '', g.textContent] : null;
  const bf = EV.OBJ_SAYS['S13|board']; out.board_facts = bf ? bf.facts.map(f => f[0]) : null;
  // 26
  out.says = T6 ? EV.simSays(T6, 'hpcc_km1') : null; out.name = EV.namePop('X6:hpcc_km1').replace(/<[^>]+>/g, ' '); out.plan = T6 ? EV.nbPlan1(T6) : null;
  // 27
  const fake = { id: 'XF', type: 'experiment', turn: 99, body: { runs: [{ label: 'a', params: { ...s13.params, crossSiteKm: s13.params.crossSiteKm, routing: s13.params.routing, ccMode: s13.params.ccMode }, fixed: [{ setting: 'reorderPkts', value: 4096, why: 'x' }] },
    { label: 'b', params: { crossSiteKm: s13.params.crossSiteKm, routing: s13.params.routing, ccMode: s13.params.ccMode } }, { label: 'c', params: { crossSiteKm: s13.params.crossSiteKm, routing: s13.params.routing, ccMode: s13.params.ccMode }, fixed: [{ setting: 'reorderPkts', value: 8192, why: 'x' }, { setting: 'simTimeMs', value: 600, why: 'x' }] }] } };
  M.recs.push(fake); try { const P1 = EV.tilePlan({ exp: 'XF' }); out.tile = P1 ? [P1.fresh.map(d => d.label), P1.reused] : null; } finally { M.recs.pop(); }
  const recs = M.recs, x6 = recs.findIndex(r => r.type === 'evidence' && r.parent === 'X6'); M.recs = recs.slice(0, x6 + 1);   // the page as when X6's results had just arrived
  try { const D = EV.tilePlanDone(); out.tiledone = D ? [D.exp, D.fresh.filter(d => d.sim === s13).map(d => d.differs), D.fresh.filter(d => d.sim === s14).map(d => d.differs)] : null; } finally { M.recs = recs; }
  // 28
  const s7 = M.simById.S7, fk = { ...s7, id: 'SF', run: 'rF', fixedChanged: { reorderPkts: [262144, 8192] }, fixedWhy: { reorderPkts: 'x' } }, i7 = M.sims.indexOf(s7);
  M.sims.splice(i7, 0, fk); M._best = undefined; try { const d = EV.bestData(M); out.best = d && d.rec ? d.rec.s.id : null; } finally { M.sims.splice(i7, 1); M._best = undefined; }
  // 30
  const pic = dom(EV.rdmaPic(M.brief, s13)), pic0 = dom(EV.rdmaPic(M.brief, null));
  out.pic = [...pic.querySelectorAll('td[data-cf]')].map(td => [td.dataset.cf, td.textContent.includes('changed by the AI')]);
  out.pic0 = [pic0.querySelectorAll('td[data-cf-open]').length, pic0.querySelectorAll('td[data-cf]').length, (pic0.querySelector('td[data-cf-open]') || {}).textContent || ''];
  // 31 and 32
  const c = EV.setCtx(), runs = dom(EV.setRuns(c)), row = runs.querySelector('tr[data-flag="change_fixed"]'); out.flag = row ? row.textContent : null;
  out.who = EV.setWho(c).replace(/<[^>]+>/g, ' '); out.lists = EV.setLists(c).replace(/<[^>]+>/g, ' '); out.brief = EV.briefCard().replace(/<[^>]+>/g, ' '); out.walk = EV.walkSay('s-system');
  out.line = EV.setLine('who', c);
  // the report
  const rb = dom(EV.reportBody()); out.rep_part = !!rb.querySelector('[data-rp="beyond"] [data-beyond-part]'); out.rep_c10 = !!rb.querySelector('.rp-claim[data-claim="10"] [data-beyond]'); out.rep_c1 = !!rb.querySelector('.rp-claim[data-claim="1"] [data-beyond]');
  const pc = dom(EV.proposesCard()); out.page_part = !!pc.querySelector('[data-pr="beyond"] [data-beyond-part]');
  out.btn10 = EV.claimBtn(M.claims[9]).includes('data-beyond'); out.btn1 = EV.claimBtn(M.claims[0]).includes('data-beyond'); out.pop10 = EV.claimPop(10).includes('beyond the brief');
  out.c2 = [!!rb.querySelector('.rp-claim[data-claim="2"] [data-beyond]'), EV.claimBtn(M.claims[1]).includes('data-beyond'), EV.claimPop(2).includes('beyond the brief'), (M.claims[1].beyond || null)];
  out.answer = EV.answerPop().includes('data-beyond');
  return out; }"""

# the same parts in a session without the mode: none of the new words or marks
PLAIN = r"""() => { const M = EV.M, c = EV.setCtx(), html = [EV.setRuns(c), EV.setWho(c), EV.setLists(c), EV.briefCard(), EV.walkSay('s-system'), EV.rdmaPic(M.brief, null), EV.reportBody(), EV.proposesCard(), EV.setLine('who', c),
    ...M.sims.map(s => EV.simPanel(s.id))].join('\n');
  return { beyond: (html.match(/data-beyond|beyond the brief/g) || []).length, unless: (html.match(/unless the AI gave a reason|unless it gave a reason/g) || []).length, flag: html.includes('data-flag="change_fixed"') }; }"""

FORM = """(part) => { const b = document.getElementById(part); const c = b && b.querySelector('input[data-k="changefixed"]'); const rows = b ? [...b.children].map(d => (d.querySelector('span') || {}).textContent || '') : null;
  const f = EV.flags(); return { has: !!c, ticked: c ? c.checked : null, sent: 'change_fixed' in f ? f.change_fixed : null, rows }; }"""


async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch()
        ctx = await br.new_context(viewport={"width": 1500, "height": 950})
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))

        async def session(sid, item=""):
            await pg.goto(f"{BASE}?session={sid}{item}")
            await pg.wait_for_function("(s) => typeof EV !== 'undefined' && EV.M && EV.M.id === s && EV.RDMA && EV.RDMA.marks", arg=sid, timeout=90000)
            await pg.wait_for_timeout(1500)

        print(f"THE SESSION {CF}")
        await session(CF)
        o = await pg.evaluate(PARTS)
        say(o["r_main"] is not None and sorted(r[0] for r in o["r_main"]) == ["reorderPkts", "simTimeMs"] and all(r[1] and r[2] and r[3] for r in o["r_main"]),
            f"24 S13's main table: the fixed changes, each with the brief's value, the mark and the sentence: {o['r_main']}")
        say(o["r_fold_has"] is False and "fixed unless the AI gave a reason" in (o["r_fold_says"] or "") and o["r14_cf"] == 0 and "beyond the brief" in o["r_lead"],
            f"24 not in the fold; the fold says {o['r_fold_says']!r}; S14 rows {o['r14_cf']}; the lead names the mark")
        say("every other setting at its default" not in o["h"] and "every other setting as the brief gives it" in o["h"] and "fixed by the brief at" in o["h"],
            f"25 S13's head: {o['h'][:230]!r}")
        say(o["at_plain"] is True and o["at_cf"] is False, f"25 simAtDefault at every knob's default: without a fixed change {o['at_plain']}, with one {o['at_cf']}")
        say(o["board"] is not None and o["board"][0] == "1" and "⚑" in o["board"][1] and o["board_facts"] and "Beyond the brief" in o["board_facts"],
            f"25 the board's chip of S13 {o['board']} and its box's facts {o['board_facts']}")
        say(bool(o["says"]) and "(beyond the brief)" in o["says"] and "beyond the brief" in o["name"] and "(beyond the brief)" in (o["plan"] or ""),
            f"26 simSays {o['says']!r} · nbPlan1 {o['plan']!r} · namePop names it: {'beyond the brief' in o['name']}")
        say(o["tile"] is not None and sorted(o["tile"][0]) == ["a", "b"] and o["tile"][1] == ["c"],
            f"27 tilePlan: run {o['tile'] and o['tile'][0]}, reused {o['tile'] and o['tile'][1]} (a: another fixed value, b: none changed, c: S13's own)")
        say(o["tiledone"] is not None and o["tiledone"][0] == "X6" and len(o["tiledone"][1]) == 1 and {"reorderPkts", "simTimeMs"} <= set(o["tiledone"][1][0])
            and all("reorderPkts" not in d for d in o["tiledone"][2]),
            f"27 tilePlanDone of X6: S13 differs in {o['tiledone'] and o['tiledone'][1]}, S14 in {o['tiledone'] and o['tiledone'][2]}")
        say(o["best"] == "S7", f"28 bestData with a simulation beyond the brief at the recommended settings before S7: {o['best']}")
        say(any("▤" in f and "Warning" not in f for f in (o["box_facts"] or [])) and any(f.startswith("Warning: ▤ the AI changed a resource") for f in o["box_facts"] or [])
            and any(f.startswith("Warning: ⏱ the AI changed the measurement") for f in o["box_facts"] or []) and "▤ the AI changed a resource" in o["h"],
            f"29 the kinds: in the head {'▤ the AI changed a resource' in o['h']}; the box {o['box_facts']}")
        say(sorted(o["pic"]) == [["reorderPkts", True], ["simTimeMs", True]] and o["pic0"][0] >= 20 and o["pic0"][1] == 0 and o["pic0"][2] == "fixed unless the AI gave a reason",
            f"30 the picture at S13 {o['pic']}; at the defaults: opened {o['pic0'][0]}, changed {o['pic0'][1]}, {o['pic0'][2]!r}")
        say(o["flag"] is not None and "on" in o["flag"] and "fixed settings open" in o["flag"], f"31 the settings table's row: {o['flag']!r}")
        say("unless the AI gave a reason" in o["who"] and "without a one-sentence reason" in o["lists"] and "unless the AI gave a reason" in o["brief"] and "unless it gave a reason" in o["walk"]
            and "unless the AI gave a reason" in o["line"], f"32 who decides what, the lists, the brief's card, the walk, the folded line: {o['line']!r}")
        say(o["rep_part"] and o["page_part"] and o["rep_c10"] and not o["rep_c1"] and o["btn10"] and not o["btn1"] and o["pop10"] and o["answer"],
            f"report: its part (card {o['rep_part']}, page {o['page_part']}); claim 10 marked from its evidence (card {o['rep_c10']}, button {o['btn10']}, box {o['pop10']}), claim 1 not ({o['rep_c1']}, {o['btn1']}); the answer's box {o['answer']}")
        say(o["c2"][:3] == [True, True, True] and o["c2"][3] == ["S13"], f"report: claim 2 marked from its beyond_brief (the harness's field), its evidence naming no such simulation: card, button, box, field {o['c2']}")

        print("THE MARK'S BOX")
        await session(CF, "&item=S13")
        mk = pg.locator('#ev [data-beyond][data-wd]').first
        n = await pg.locator('#ev [data-beyond][data-wd]').count()
        if n:
            await mk.scroll_into_view_if_needed()
            y0 = await pg.evaluate("() => scrollY")
            await mk.hover()
            await pg.wait_for_timeout(500)
            pop = await pg.evaluate("() => { const p = document.getElementById('wd-pop'); return p ? p.textContent : null; }")
            y1 = await pg.evaluate("() => scrollY")
            px = await mk.evaluate("el => parseFloat(getComputedStyle(el).fontSize)")
            say(bool(pop) and "reorder" in pop.lower() and "the brief" in pop and y0 == y1 and px >= 12, f"{n} marks on the open panel; the box: {(pop or '')[:150]!r}; moved {y1 - y0}; {px} px")
            await pg.mouse.move(5, 5)
        else:
            say(False, "no mark with a box on S13's open panel")

        print("WITHOUT THE MODE: s078")
        await session("s078")
        q = await pg.evaluate(PLAIN)
        say(q == {"beyond": 0, "unless": 0, "flag": False}, f"s078: marks and words of the mode {q}")

        print("THE FORM")
        await pg.goto(f"{BASE}?tab=new")
        await pg.wait_for_function("() => typeof EV !== 'undefined' && document.getElementById('be-flags')", timeout=60000)
        await pg.wait_for_timeout(1200)
        st = await pg.evaluate(FORM, "be-flags")
        say(st["has"] is False and st["sent"] is None, f"two-host form: no tick, nothing sent {st['has']}, {st['sent']}")
        await pg.locator('label.kind-card:has(input[name="ev-kind"][value="net"])').click()
        await pg.wait_for_function("() => document.getElementById('bn-flags')", timeout=60000)
        await pg.wait_for_timeout(700)
        st = await pg.evaluate(FORM, "bn-flags")
        say(st["has"] is False and st["sent"] is None, f"network form: no tick, nothing sent {st['has']}, {st['sent']}")
        await pg.locator('label.kind-card:has(input[name="ev-kind"][value="rdma"])').click()
        await pg.wait_for_function("() => document.getElementById('rd-flags')", timeout=60000)
        await pg.wait_for_timeout(700)
        st = await pg.evaluate(FORM, "rd-flags")
        i = st["rows"].index("the researcher’s notebook") if st["rows"] and "the researcher’s notebook" in st["rows"] else -1
        # ticked by default since 2026-12-13 (the operator: "Switch --change-fixed on for every new session")
        j = st["rows"].index("fixed settings") if st["rows"] and "fixed settings" in st["rows"] else -1   # after the notebook; "what to look for" and "more records" came between them on 2026-12-13
        say(st["has"] and st["ticked"] is True and st["sent"] is True and 0 <= i < j,
            f"RDMA form: the tick “fixed settings” after the notebook (after {st['rows'][j - 1] if j > 0 else st['rows']!r}), ticked by default {st['ticked']}, sent {st['sent']}")
        await pg.locator('#rd-flags input[data-k="changefixed"]').check()
        await pg.wait_for_timeout(300)
        on = await pg.evaluate(FORM, "rd-flags")
        await pg.locator('#rd-flags input[data-k="changefixed"]').uncheck()
        await pg.wait_for_timeout(300)
        off = await pg.evaluate(FORM, "rd-flags")
        say(on["sent"] is True and off["sent"] is None, f"ticked: change_fixed {on['sent']}; unticked again: {off['sent']}")
        await pg.locator('#rd-flags input[data-k="changefixed"]').check()
        await pg.locator('label.kind-card:has(input[name="ev-kind"][value="two"])').click()
        await pg.wait_for_function("() => document.getElementById('be-flags')", timeout=60000)
        await pg.wait_for_timeout(700)
        st = await pg.evaluate(FORM, "be-flags")
        say(st["sent"] is None, f"ticked in the RDMA form, then the two-host form: nothing sent {st['sent']}")
        await pg.evaluate("() => { try { localStorage.setItem('ev-kind', 'two'); } catch (e) {} }")
        await pg.goto(f"{BASE}?tab=new&from={CF}")
        await pg.wait_for_function("() => typeof EV !== 'undefined' && document.getElementById('rd-flags')", timeout=60000)
        await pg.wait_for_timeout(1500)
        st = await pg.evaluate(FORM, "rd-flags")
        say(st["ticked"] is True and st["sent"] is True, f"filled in from {CF}: ticked {st['ticked']}, sent {st['sent']}")
        await pg.goto(f"{BASE}?tab=new&from=s078")
        await pg.wait_for_function("() => typeof EV !== 'undefined' && document.getElementById('rd-flags')", timeout=60000)
        await pg.wait_for_timeout(1500)
        st = await pg.evaluate(FORM, "rd-flags")
        f = await pg.evaluate("() => EV.flags()")
        say(st["ticked"] is True and st["sent"] is True and f.get("arm") == "supervised", f"filled in from s078 (without the mode): ticked and sent, as every new session; the request's flags {f}")

        print("ERRORS")
        say(not errs, f"no script error: {errs[:3]}")
        await br.close()
    print("RESULT:", "PASS" if not FAILED else "FAIL " + " | ".join(FAILED))

asyncio.run(main())
