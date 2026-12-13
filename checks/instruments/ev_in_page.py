"""The instrument on the page (2026-12-13, loop.py --instruments), on a SCRATCH copy (EV_PORT) that holds IN_SESSION (make_session.py: a copy of
s085 with four instruments in its last turn: refused by the text check, sent back by the supervisor, refused by the compiler, kept on r001):
    ev_in_page.py [IN_SESSION]
  marks    the session's measurements include the four instruments; each stands at a box or a turn; the mark's hover box names them
  card     the card of the box with the instruments: its title says measurements and instruments; each instrument's fate in words (refused before it
           was built, sent back by the supervisor, did not build, kept on r001); the supervisor's two answers; the compiler's words; the kept run's
           rows and known number; the code in a closed part; no "derived metric" anywhere on the page
  turns    turn by turn: the instrument records say "writes an instrument", its review "reads the instrument ... before it is built"
  form     the RDMA form: "instruments" right after "more records"; unticked and not tickable until more records is ticked (the arm supervised);
           ticked, the request sends instruments true with records true; the two-host and network forms have no such row; from IN_SESSION:
           ticked and sent
  errors   no script error
Run as the page checks are: LD_LIBRARY_PATH=~/research/tools/chromelibs/lib EV_PORT=8621 ~/research/tools/pw/bin/python -I ev_in_page.py s902"""
import os, sys, asyncio
from playwright.async_api import async_playwright
PORT = os.environ.get("EV_PORT", "8621")
assert PORT != "8600", "a scratch copy only"
BASE = f"http://127.0.0.1:{PORT}/viewer/index.html"
SID = sys.argv[1] if len(sys.argv) > 1 else "s902"
FAILED = []
ROWS = """(part) => { const b = document.getElementById(part); if (!b) return null; return [...b.children].map(d => (d.querySelector('span') || {}).textContent || ''); }"""
STATE = """(part) => { const b = document.getElementById(part); const c = b && b.querySelector('input[data-k="instruments"]');
  const f = EV.flags(); return { box: c ? c.checked : null, disabled: c ? c.disabled : null, sent: 'instruments' in f ? f.instruments : null, records: 'records' in f ? f.records : null, arm: f.arm || null }; }"""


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

        print("MARKS")
        await pg.goto(f"{BASE}?session={SID}")
        await pg.wait_for_function("(s) => typeof EV !== 'undefined' && EV.M && EV.M.id === s && document.getElementById('ev-head') && EV.OB", arg=SID, timeout=90000)
        await pg.wait_for_timeout(2500)
        ins = await pg.evaluate("() => EV.measAll().filter(it => it.kind === 'instrument').map(it => ({ name: it.name, at: it.at, fate: EV.insFate(it), line: EV.measLine(it) }))")
        say(len(ins) == 4 and all(i["at"] for i in ins), f"{len(ins)} instruments among the session's measurements, each at a box or a turn: {[(i['name'], i['at']) for i in ins]}")
        fates = [i["fate"] for i in ins]
        say(fates == ["refused before it was built", "sent back by the supervisor", "did not build", "kept on r001"], f"their fates: {fates}")
        keys = sorted({k for i in ins for k in i["at"]})
        title = await pg.evaluate("(k) => { const m = [...document.querySelectorAll('g.ms-mark')].find(g => g.dataset.id === k); return m ? m.querySelector('title').textContent : null; }", keys[0])
        say(bool(title) and "the instrument I" in title and "derived metric" not in title and title.startswith("2 measurements and 4 instruments of the baseline"),
            f"the mark at {keys[0]}: its hover box counts them apart and names the instruments: {(title or '')[:160]!r}")

        print("CARD")
        await pg.evaluate("(k) => { const m = [...document.querySelectorAll('g.ms-mark')].find(g => g.dataset.id === k); if (m) m.dispatchEvent(new MouseEvent('click', { bubbles: true })); }", keys[0])
        await pg.wait_for_timeout(1200)
        card = await pg.evaluate("() => { const c = [...document.querySelectorAll('.ms-c[data-kind=\"instrument\"]')]; return { n: c.length, h2: (c[0] && c[0].closest('section, aside, div') && document.querySelector('h2') || {}).textContent || '', text: c.map(x => x.innerText).join('\\n----\\n'), code: c.map(x => !!x.querySelector('details pre.ms-code')) }; }")
        txt = card["text"]
        h2s = await pg.evaluate("() => [...document.querySelectorAll('h2')].map(h => h.textContent)")
        say(card["n"] == 4, f"the card shows the four instruments ({card['n']})")
        say(any(h.startswith("Measurements and instruments the researcher defined") for h in h2s), f"its title: {[h for h in h2s if 'researcher defined' in h][:1]}")
        for want in ("refused before it was built", "sent back by the supervisor", "did not build", "kept on r001", "only reads yes, measures what it says no",
                     "What the compiler said", "kept: 64 rows", "known number 3 against 3", "Its code ("):
            say(want in txt, f"the card says {want!r}")
        say(all(card["code"]), "each instrument's code stands in a closed part")
        body = await pg.evaluate("() => document.body.innerText")
        say("derived metric" not in body.lower(), "no “derived metric” anywhere on the page")

        print("TURNS")
        tn = await pg.evaluate("""() => { const d = document.getElementById('s-turns'); if (d) d.open = true; return d ? d.innerText : ''; }""")
        await pg.wait_for_timeout(1500)
        tn = await pg.evaluate("() => { const d = document.getElementById('s-turns'); return d ? d.innerText : ''; }")
        say("writes an instrument" in tn, "turn by turn: “writes an instrument (its own measuring code)”")
        say("reads the instrument" in tn and "before it is built" in tn, "turn by turn: the supervisor “reads the instrument … before it is built”")

        print("FORM")
        await pg.evaluate("() => { try { localStorage.setItem('ev-kind', 'rdma'); } catch (e) {} }")
        await pg.goto(f"{BASE}?tab=new")
        await pg.wait_for_function("() => typeof EV !== 'undefined' && document.getElementById('rd-flags')", timeout=60000)
        await pg.wait_for_timeout(1500)
        rows = await pg.evaluate(ROWS, "rd-flags")
        i = rows.index("more records") if rows and "more records" in rows else -1
        say(i >= 0 and rows[i + 1] == "instruments", f"the RDMA form: “instruments” right after “more records”: {rows[i:i + 2] if i >= 0 else rows}")
        st = await pg.evaluate(STATE, "rd-flags")
        say(st["box"] is False and st["disabled"] is True and st["sent"] is None, f"unticked, not tickable while more records is unticked, nothing sent: {st}")
        await pg.locator('#rd-flags input[data-k="records"]').check()
        await pg.wait_for_timeout(500)
        st = await pg.evaluate(STATE, "rd-flags")
        say(st["disabled"] is False, f"more records ticked: it can be ticked: {st}")
        await pg.locator('#rd-flags input[data-k="instruments"]').check()
        await pg.wait_for_timeout(300)
        st = await pg.evaluate(STATE, "rd-flags")
        say(st["sent"] is True and st["records"] is True and st["arm"] == "supervised", f"ticked: the request sends instruments and records true, the arm supervised: {st}")
        await pg.select_option('#nw-arm', 'hypotheses')
        await pg.wait_for_timeout(300)
        st = await pg.evaluate(STATE, "rd-flags")
        say(st["box"] is False and st["disabled"] is True and st["sent"] is None, f"the arm hypotheses: unticked, not tickable, nothing sent: {st}")
        await pg.select_option('#nw-arm', 'supervised')
        await pg.wait_for_timeout(300)
        st = await pg.evaluate(STATE, "rd-flags")
        say(st["box"] is False and st["disabled"] is False and st["sent"] is None, f"the arm supervised again: tickable, still unticked: {st}")
        await pg.locator('#rd-flags input[data-k="instruments"]').check()
        await pg.locator('#rd-flags input[data-k="records"]').uncheck()
        await pg.wait_for_timeout(300)
        st = await pg.evaluate(STATE, "rd-flags")
        say(st["box"] is False and st["disabled"] is True and st["sent"] is None, f"more records unticked: instruments unticked, not tickable, nothing sent: {st}")
        for k, part in (("two", "be-flags"), ("net", "bn-flags")):
            await pg.locator(f'label.kind-card:has(input[name="ev-kind"][value="{k}"])').click()
            await pg.wait_for_function("(p) => document.getElementById(p)", arg=part, timeout=30000)
            await pg.wait_for_timeout(600)
            rows = await pg.evaluate(ROWS, part)
            say("instruments" not in (rows or []), f"{k} form: no row “instruments”")
        await pg.evaluate("() => { try { localStorage.setItem('ev-kind', 'rdma'); } catch (e) {} }")
        await pg.goto(f"{BASE}?tab=new&from={SID}")
        await pg.wait_for_function("() => typeof EV !== 'undefined' && document.getElementById('rd-flags')", timeout=60000)
        await pg.wait_for_timeout(1500)
        st = await pg.evaluate(STATE, "rd-flags")
        say(st["box"] is True and st["sent"] is True, f"filled in from {SID} (instruments true): ticked, sent: {st}")

        print("ERRORS")
        say(not errs, f"no script error: {errs[:3]}")
        await br.close()
    print("RESULT:", "PASS" if not FAILED else "FAIL " + " | ".join(FAILED))

asyncio.run(main())
