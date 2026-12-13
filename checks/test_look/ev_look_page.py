"""The page with the supervisor's look after each test (2026-12-13), on a scratch copy (EV_PORT) that holds a session made by make_look_session.py:
  report   the final report's ideas: the groups Confirmed and Failed beside the others, each idea's line with the supervisor's answer beside each
           ruling, the short count with confirmed and failed
  turns    turn by turn: "looks at the ruling ... what its result decides of the idea ..." and its answer
  log      the supervisor's log card: "its look at the ruling ... (the idea ...): it decides ..."
  lanes    the turn's lanes: "the supervisor says what each result decides: ...", after the harness's ruling
  live     the live track of a session with no rival: Rulings by the harness; with the switch, "What it decides" by the supervisor
  form     the three forms: the row after "ideas"; tickable only with no rival, ideas and the arm supervised; ticked, the request sends
           test_look; unticking ideas or no rival unticks it; filled in from the session
  errors   no script error
    LD_LIBRARY_PATH=~/research/tools/chromelibs/lib EV_PORT=8623 ~/research/tools/pw/bin/python -I ev_look_page.py s903"""
import asyncio, json, os, sys
from playwright.async_api import async_playwright

SID = sys.argv[1]
BASE = f"http://127.0.0.1:{os.environ.get('EV_PORT', '8623')}/viewer/index.html"
FAILED = []


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:80])


STATE = """(part) => { const b = document.getElementById(part); const c = b && b.querySelector('input[data-k="testlook"]');
  const f = EV.flags(); return { box: c ? c.checked : null, disabled: c ? c.disabled : null, sent: 'test_look' in f ? f.test_look : null }; }"""
ROWS = """(part) => { const b = document.getElementById(part); if (!b) return null; return [...b.children].map(d => (d.querySelector('span') || {}).textContent || ''); }"""


async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch()
        ctx = await br.new_context(viewport={"width": 1500, "height": 950})
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        await pg.goto(f"{BASE}?session={SID}")
        await pg.wait_for_function("(s) => typeof EV !== 'undefined' && EV.M && EV.M.id === s && document.getElementById('ev-head') && EV.OB", arg=SID, timeout=90000)
        await pg.wait_for_timeout(2500)

        print("REPORT")
        html = await pg.evaluate("() => EV.reportBody()")
        groups = await pg.evaluate("(h) => { const d = document.createElement('div'); d.innerHTML = h; return [...d.querySelectorAll('details.rp-ideas')].map(x => [x.dataset.standing, x.querySelectorAll('li[data-idea]').length]); }", html)
        g = dict(groups)
        say(g.get("confirmed", 0) >= 1 and g.get("failed", 0) >= 1, f"the ideas grouped by standing, confirmed and failed among them: {groups}")
        y1 = await pg.evaluate("(h) => { const d = document.createElement('div'); d.innerHTML = h; const li = d.querySelector('details.rp-ideas[data-standing=\"confirmed\"] li[data-idea=\"Y1\"]'); return li ? li.textContent : null; }", html)
        say(bool(y1) and "V3: supported; the supervisor: it decides the whole idea" in y1 and "V1: refuted; the supervisor: it decides only the prediction" in y1,
            f"Y1 under Confirmed, the answer beside each ruling: {(y1 or '')[:200]!r}")
        part = await pg.evaluate("(h) => { const d = document.createElement('div'); d.innerHTML = h; return [...d.querySelectorAll('li[data-idea]')].map(li => li.textContent).find(t => t.includes('decides only a part of the idea (')) || null; }", html)
        say(bool(part), f"a part, with which part, beside its ruling: {(part or '')[:160]!r}")
        brief = await pg.evaluate("() => { const r = EV.M.repRec; return r && r.body.ideas ? EV.ideasBrief(r.body.ideas) : null; }")
        say(bool(brief) and " confirmed, " in brief and " failed, " in brief, f"the short count names confirmed and failed: {(brief or '')[:160]!r}")

        print("TURNS")
        looks = await pg.evaluate("() => EV.M.recs.filter(r => r.type === 'review' && r.body.gate === 'test_look').map(r => r.id)")
        say(len(looks) >= 6, f"{len(looks)} looks in the session")
        t = await pg.evaluate("(id) => { const x = EV.tnSays(EV.M.byId[id]); return x ? JSON.stringify(x) : null; }", looks[0]) if looks else None
        say(bool(t) and "looks at the ruling" in t and "what its result decides of the idea" in t and "it decides" in t, f"turn by turn: {(t or '')[:200]}")

        print("LOG")
        lines = await pg.evaluate("(ids) => ids.map(id => { const r = EV.M.byId[id]; const d = document.createElement('div'); d.innerHTML = EV.logCard(r.turn); const li = d.querySelector(`li[data-sup=\"${id}\"]`); return li ? li.textContent : null; })", looks[:3])
        say(all(x and "its look at the ruling" in x and "it decides" in x for x in lines),
            f"the supervisor's log card, the turn of each look: {[(x or '')[:130] for x in lines][:2]}")

        print("LANES")
        lanes = await pg.evaluate("() => EV.M.steps.filter(s => /the supervisor says what each result decides/.test(s.label || '')).map(s => [s.turn, s.label])")
        say(len(lanes) >= 1 and all(":" in l for _, l in lanes), f"the turn's lane: {lanes[:2]}")
        order = await pg.evaluate("() => { const st = EV.M.steps; const i = st.findIndex(s => /the supervisor says what each result decides/.test(s.label || '')); const j = st.findIndex(s => s.turn === (st[i] || {}).turn && /the harness rules from the checks/.test(s.label || '')); return [i, j]; }")
        say(order[0] > order[1] >= 0, f"after the harness's ruling of the same turn: {order}")
        before = await pg.evaluate("() => EV.M.steps.filter(s => /reviews the test before any simulation/.test(s.label || '') && /undefined/.test(s.label)).length")
        say(before == 0, "no look counted as a review before the run")

        print("LIVE")
        tr = await pg.evaluate("() => { const h = EV.liveStage({ turn: 3, phase: 'test_look', about: 'V3' }); const d = document.createElement('div'); d.innerHTML = h; return [...d.querySelectorAll('li.lv-st')].map(li => [li.dataset.key, li.dataset.by, li.className.includes(' on')]); }")
        say(["ruling", "harness", False] in tr and ["test_look", "supervisor", True] in tr, f"the track: Rulings by the harness, then What it decides by the supervisor, now on: {tr}")
        words = await pg.evaluate("() => EV.liveSay({ turn: 3, phase: 'test_look', about: 'V3' })")
        say("the supervisor looks at the ruling V3: does its result decide the whole idea, only the prediction, or only a part of it?" in (words or ''), f"the banner: {(words or '')[:170]!r}")

        print("FORM")
        await pg.evaluate("() => { try { localStorage.setItem('ev-kind', 'rdma'); } catch (e) {} }")
        await pg.goto(f"{BASE}?tab=new")
        await pg.wait_for_function("() => typeof EV !== 'undefined' && document.getElementById('rd-flags')", timeout=60000)
        await pg.wait_for_timeout(1500)
        rows = await pg.evaluate(ROWS, "rd-flags")
        i = rows.index("ideas") if rows and "ideas" in rows else -1
        say(i >= 0 and rows[i + 1] == "the supervisor’s look after each test", f"the RDMA form: the row right after “ideas”: {rows[i:i + 2] if i >= 0 else rows}")
        st = await pg.evaluate(STATE, "rd-flags")
        say(st == {"box": False, "disabled": False, "sent": None}, f"no rival and ideas ticked by default: tickable, unticked, nothing sent: {st}")
        await pg.locator('#rd-flags input[data-k="testlook"]').check()
        st = await pg.evaluate(STATE, "rd-flags")
        say(st["sent"] is True, f"ticked: the request sends test_look true: {st}")
        await pg.locator('#rd-flags input[data-k="ideas"]').uncheck()
        await pg.wait_for_timeout(200)
        st = await pg.evaluate(STATE, "rd-flags")
        say(st == {"box": False, "disabled": True, "sent": None}, f"ideas unticked: unticked, not tickable, nothing sent: {st}")
        await pg.locator('#rd-flags input[data-k="ideas"]').check()
        await pg.locator('#rd-flags input[data-k="norival"]').uncheck()
        await pg.wait_for_timeout(200)
        st = await pg.evaluate(STATE, "rd-flags")
        say(st["disabled"] is True and st["sent"] is None, f"a rival in each test: not tickable: {st}")
        await pg.locator('#rd-flags input[data-k="norival"]').check()
        await pg.select_option('#nw-arm', 'hypotheses')
        await pg.wait_for_timeout(200)
        st = await pg.evaluate(STATE, "rd-flags")
        say(st["disabled"] is True and st["sent"] is None, f"the arm hypotheses: not tickable: {st}")
        for k, part in (("two", "be-flags"), ("net", "bn-flags")):
            await pg.locator(f'label.kind-card:has(input[name="ev-kind"][value="{k}"])').click()
            await pg.wait_for_function("(p) => document.getElementById(p)", arg=part, timeout=30000)
            await pg.wait_for_timeout(600)
            rows = await pg.evaluate(ROWS, part)
            j = rows.index("ideas") if rows and "ideas" in rows else -1
            say(j >= 0 and rows[j + 1] == "the supervisor’s look after each test", f"{k} form: the row after “ideas”")
        await pg.evaluate("() => { try { localStorage.setItem('ev-kind', 'rdma'); } catch (e) {} }")
        await pg.goto(f"{BASE}?tab=new&from={SID}")
        await pg.wait_for_function("() => typeof EV !== 'undefined' && document.getElementById('rd-flags')", timeout=60000)
        await pg.wait_for_timeout(1500)
        st = await pg.evaluate(STATE, "rd-flags")
        say(st["box"] is True and st["sent"] is True, f"filled in from {SID} (test_look true): ticked, sent: {st}")

        print("ERRORS")
        say(not errs, f"no script error: {errs[:3]}")
        await br.close()
    print("RESULT:", "PASS" if not FAILED else "FAIL " + " | ".join(FAILED))


asyncio.run(main())
