"""The researcher's notebook on the page (part B of the notebook sheet, 2026-12-10), on a SCRATCH copy (EV_PORT, EV_ROOT) that holds the
scripted session nb1 of notebook_off.py (--notebook on; B1 in turn 1, B2 and B3 in turn 2, B3 cut):   ev_nb_page.py [session]
  log      each turn's work log shows that turn's notebooks under "3 · Why, in its own words": the icon and the record's name, a link with its
           box, the words "its notebook", its text as written (line breaks kept); two in one turn say which of the two; a cut one says so
  box      pointing at the record's name opens the page's box: what B stands for, who wrote it (the AI), when, what it says; the page does not move
  step     the notebook belongs to the turn's answer step: at an earlier step of the replay it is not shown
  setting  the session's settings show "the researcher's notebook: on"; a session without it shows the default (off)
  form     New session: a field "the researcher's notebook" (off by default, a box on hover) in the two-host form, the network form and the RDMA
           form; on, the request to start sends notebook on, off sends nothing; filled in from a session with the notebook it is on, from
           one without it off. Nothing is started.
  errors   no script error on any of these pages
Run as the page checks are: LD_LIBRARY_PATH=~/research/tools/chromelibs/lib EV_PORT=8614 EV_ROOT=<scratch>/home/project ~/research/tools/pw/bin/python -I ev_nb_page.py"""
import os, sys, asyncio
from playwright.async_api import async_playwright
PORT = os.environ.get("EV_PORT", "8614")
assert PORT != "8600", "a scratch copy only"
BASE = f"http://127.0.0.1:{PORT}/viewer/index.html"
SID = sys.argv[1] if len(sys.argv) > 1 else "nb1"
FAILED = []


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:60])


async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch()
        ctx = await br.new_context(viewport={"width": 1500, "height": 950})
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        await pg.goto(f"{BASE}?page=full&session={SID}")
        await pg.wait_for_function("(s) => typeof EV !== 'undefined' && EV.M && EV.M.id === s && document.getElementById('ev-head')", arg=SID, timeout=60000)
        await pg.wait_for_timeout(600)

        print("LOG")
        recs = await pg.evaluate("() => EV.M.recs.filter(r => r.type === 'notebook').map(r => [r.id, r.turn, EV.M.recStep[r.id] ?? null])")
        say([r[:2] for r in recs] == [["B1", 1], ["B2", 2], ["B3", 2]] and all(r[2] is not None for r in recs), f"the page reads the three notebooks, each in a step of its turn: {recs}")
        await pg.evaluate("() => { EV.s.sel = { t: 'log', id: 1 }; EV.draw(); }")
        await pg.wait_for_timeout(400)
        l1 = await pg.evaluate("""() => { const p = document.querySelector('[data-nb="B1"]'); if (!p) return null; const a = p.querySelector('a[data-wd="r:B1"]');
            const sec = p.closest('.who'); return { link: !!a, icon: a ? a.textContent.trim() : '', head: p.querySelector('b').textContent, text: p.querySelector('[data-own="model"]').textContent,
            pre: getComputedStyle(p.querySelector('[data-own="model"]')).whiteSpace, sec: sec ? sec.querySelector('h3').textContent : '' }; }""")
        say(bool(l1) and l1["link"] and l1["icon"].startswith("✍") and "B1" in l1["icon"] and "its notebook" in l1["head"] and l1["sec"].startswith("3 · Why, in its own words")
            and l1["text"].startswith("NBMARK-1") and "\n- a doubt" in l1["text"] and l1["pre"] == "pre-wrap",
            f"turn 1's work log: under “3 · Why, in its own words”, ✍ B1 (a link with a box) “its notebook” and its text with its line breaks: {l1 and {k: l1[k] for k in ('icon', 'head', 'sec')}}")
        mark = pg.locator('[data-nb="B1"] a[data-wd="r:B1"]')
        await mark.scroll_into_view_if_needed()
        await pg.wait_for_timeout(150)
        y0 = await pg.evaluate("() => scrollY")
        await mark.hover()
        await pg.wait_for_timeout(400)
        box = await pg.evaluate("() => { const p = document.getElementById('wd-pop'); return p ? { text: p.innerText, y: scrollY } : null; }")
        say(bool(box) and "researcher’s notebook" in box["text"] and "the AI" in box["text"] and "turn 1" in box["text"] and "NBMARK-1" in box["text"] and box["y"] == y0,
            f"pointing at B1 opens the box: what B stands for, written by the AI, turn 1, what it says; the page did not move: {bool(box) and box['text'][:140]!r}")
        await pg.mouse.move(3, 3)
        await pg.wait_for_timeout(250)
        await pg.evaluate("() => { EV.s.sel = { t: 'log', id: 2 }; EV.draw(); }")
        await pg.wait_for_timeout(400)
        l2 = await pg.evaluate("() => [...document.querySelectorAll('[data-nb]')].map(p => [p.dataset.nb, p.textContent.replace(/\\s+/g, ' ').slice(0, 170)])")
        say([x[0] for x in l2] == ["B2", "B3"] and "(1 of 2 this turn" in l2[0][1] and "(2 of 2 this turn" in l2[1][1] and "cut at 1,200 of its" in l2[1][1] and "cut at" not in l2[0][1],
            f"turn 2's work log: both notebooks of its two answers, each saying which, the cut one saying so: {[x[0] for x in l2]}")

        print("STEP")
        st = await pg.evaluate("() => { const k = EV.M.recStep['B1']; EV.s.step = Math.max(0, k - 1); EV.s.sel = { t: 'log', id: 1 }; EV.draw(); const before = !!document.querySelector('[data-nb=\"B1\"]'); EV.s.step = k; EV.draw(); const at = !!document.querySelector('[data-nb=\"B1\"]'); EV.s.step = null; EV.draw(); return [k, before, at]; }")
        say(st[1] is False and st[2] is True, f"replay: at the step before turn 1's answer B1 is not shown, at that step it is: {st}")

        print("SETTING")
        cells = "(f) => { const d = document.createElement('div'); d.innerHTML = EV.setRuns({ mode: 'session', flags: f }); const r = d.querySelector('tr[data-flag=\"notebook\"]'); return r ? [...r.cells].map(c => c.textContent.trim()) : null; }"
        rows = await pg.evaluate(cells, await pg.evaluate("() => EV.M.meta.flags"))
        say(bool(rows) and rows[0].startswith("the researcher’s notebook") and rows[1] == "on" and rows[2] == "default: off", f"the session's settings: {rows}")
        pg2 = await ctx.new_page()
        pg2.on("pageerror", lambda e: errs.append(str(e)[:200]))
        await pg2.goto(f"{BASE}?page=full&session=s006")
        await pg2.wait_for_function("() => typeof EV !== 'undefined' && EV.M && EV.M.id === 's006' && document.getElementById('ev-head')", timeout=60000)
        old = await pg2.evaluate(cells, await pg2.evaluate("() => EV.M.meta.flags"))
        say(bool(old) and old[1] == "the default" and old[2] == "default: off" and not any(r.startswith("B") for r in await pg2.evaluate("() => EV.M.recs.map(r => r.id)")), f"an older session (s006): {old!r}, and no notebook record")
        await pg2.close()

        print("FORM")
        await pg.goto(f"{BASE}?tab=new")
        await pg.wait_for_function("() => typeof EV !== 'undefined' && document.getElementById('be-flags')", timeout=60000)
        await pg.wait_for_timeout(500)
        f0 = await pg.evaluate("""() => { const s = document.querySelector('#be-flags #nw-notebook'); if (!s) return null; const row = s.closest('div');
            return { v: s.value, title: s.title, label: row.querySelector('span').textContent, note: row.querySelectorAll('span')[1].textContent, sent: 'notebook' in EV.flags(), after: row.previousElementSibling ? row.previousElementSibling.querySelector('span').textContent : '' }; }""")
        say(bool(f0) and f0["v"] == "off" and not f0["sent"] and f0["label"] == "the researcher’s notebook" and "never to the supervisor" in f0["note"] and "never reviewed or refused" in f0["title"] and f0["after"] == "a rival in each test",
            f"the two-host form: the field after “a rival in each test” (since the merge with no-rival, 2026-12-11; that one after “who rules on the tests”), off by default, a box on hover, nothing sent: {f0 and {k: f0[k] for k in ('v', 'label', 'note')}}")
        await pg.select_option("#be-flags #nw-notebook", "on")
        await pg.wait_for_timeout(300)
        on = await pg.evaluate("() => [EV.nw.notebook, EV.flags().notebook, (document.querySelector('#be-flags #nw-notebook') || {}).value]")
        await pg.select_option("#be-flags #nw-notebook", "off")
        await pg.wait_for_timeout(300)
        off = await pg.evaluate("() => [EV.nw.notebook, 'notebook' in EV.flags()]")
        say(on == ["on", "on", "on"] and off == ["off", False], f"on: the request to start sends notebook on {on}; off again: nothing sent {off}")
        for kind, part in (("net", "bn-flags"), ("rdma", "rd-flags")):
            await pg.locator(f'label.kind-card:has(input[name="ev-kind"][value="{kind}"])').click()
            await pg.wait_for_timeout(700)
            has = await pg.evaluate(f"() => {{ const s = document.querySelector('#{part} #nw-notebook'); return s ? [s.value, s.closest('div').querySelector('span').textContent] : null; }}")
            say(has == ["off", "the researcher’s notebook"], f"the {'network' if kind == 'net' else 'RDMA'} form (#{part}): the same field, off: {has}")
        # back to the two-host form: "from" a two-host session keeps the kind chosen last (a form of the page, seen 2026-12-11, not changed here)
        await pg.locator('label.kind-card:has(input[name="ev-kind"][value="two"])').click()
        await pg.wait_for_timeout(500)
        await pg.goto(f"{BASE}?tab=new&from={SID}")
        await pg.wait_for_function("() => typeof EV !== 'undefined' && document.getElementById('be-flags')", timeout=60000)
        await pg.wait_for_timeout(1500)
        cp = await pg.evaluate("() => [(document.querySelector('#be-flags #nw-notebook') || {}).value, EV.nw.notebook, EV.flags().notebook]")
        await pg.goto(f"{BASE}?tab=new&from=s006")
        await pg.wait_for_function("() => typeof EV !== 'undefined' && document.getElementById('be-flags')", timeout=60000)
        await pg.wait_for_timeout(1500)
        cp0 = await pg.evaluate("() => [(document.querySelector('#be-flags #nw-notebook') || {}).value, EV.nw.notebook, 'notebook' in EV.flags()]")
        say(cp == ["on", "on", "on"] and cp0 == ["off", "off", False], f"filled in from {SID} (notebook on): {cp}; from s006 (none): {cp0}")

        print("ERRORS")
        say(not errs, f"no script error: {errs[:3]}")
        await br.close()
    print("RESULT:", "PASS" if not FAILED else "FAIL " + " | ".join(FAILED))

asyncio.run(main())
