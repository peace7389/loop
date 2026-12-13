"""What to look for on the New session page (2026-12-13, loop.py --look-for), on a SCRATCH copy (EV_PORT) that holds s084 (RDMA, the picture on)
and LF_SESSION, a copy of s084 whose session.json says look_for true:
    ev_lf_form.py [LF_SESSION]
  fields   each form (two-host #be-flags, network #bn-flags, RDMA #rd-flags): "what to look for" right after "the researcher's notebook", the rows
           before it as they were (a rival in each test, ideas, the researcher's notebook); unticked; its line says the default; nothing sent
  tick     ticked with a supervisor: look_for true sent; with one AI: not sent
  next     the RDMA form as the next session starts (2026-12-13, the operator: the picture, ideas, no rival and what to look for): the request sends
           picture, ideas, no_rival and look_for true, the arm supervised
  from     filled in from s084 (no look_for): unticked, the picture ticked; from LF_SESSION: ticked
  errors   no script error
Run as the page checks are: LD_LIBRARY_PATH=~/research/tools/chromelibs/lib EV_PORT=8617 ~/research/tools/pw/bin/python -I ev_lf_form.py s900"""
import os, sys, asyncio
from playwright.async_api import async_playwright
PORT = os.environ.get("EV_PORT", "8617")
assert PORT != "8600", "a scratch copy only"
BASE = f"http://127.0.0.1:{PORT}/viewer/index.html"
LF = sys.argv[1] if len(sys.argv) > 1 else "s900"
FAILED = []
ROWS = """(part) => { const b = document.getElementById(part); if (!b) return null; return [...b.children].map(d => (d.querySelector('span') || {}).textContent || ''); }"""
STATE = """(part) => { const b = document.getElementById(part); const c = b && b.querySelector('input[data-k="lookfor"]'); const p = b && b.querySelector('input[data-k="picture"]');
  const f = EV.flags(); return { box: c ? c.checked : null, sent: 'look_for' in f ? f.look_for : null, picture: p ? p.checked : null, arm: f.arm || null }; }"""
LINE = """(p) => { const b = document.getElementById(p); const c = b && b.querySelector('input[data-k="lookfor"]'); const row = c && c.closest('#' + p + ' > *'); return row ? row.textContent : null; }"""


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

        async def form(q, part):
            await pg.goto(f"{BASE}?tab=new{q}")
            await pg.wait_for_function("(p) => typeof EV !== 'undefined' && document.getElementById(p)", arg=part, timeout=60000)
            await pg.wait_for_timeout(1500)

        async def kind(k, part):
            await pg.locator(f'label.kind-card:has(input[name="ev-kind"][value="{k}"])').click()
            await pg.wait_for_function("(p) => document.getElementById(p)", arg=part, timeout=30000)
            await pg.wait_for_timeout(700)

        print("FIELDS")
        await form("", "be-flags")
        for k, part in (("two", "be-flags"), ("net", "bn-flags"), ("rdma", "rd-flags")):
            if k != "two":
                await kind(k, part)
            rows = await pg.evaluate(ROWS, part)
            i = rows.index("who rules on the tests") if rows and "who rules on the tests" in rows else -1
            st = await pg.evaluate(STATE, part)
            say(i >= 0 and rows[i + 1:i + 5] == ["a rival in each test", "ideas", "the researcher’s notebook", "what to look for"] and st["box"] is False and st["sent"] is None,
                f"{k} form (#{part}): after “who rules on the tests”: {rows[i + 1:i + 5] if i >= 0 else rows}; unticked, nothing sent: {st}")
            line = await pg.evaluate(LINE, part)
            say(bool(line) and "default: unticked" in line and "before explaining a result" in line and "only with a supervisor" in line, f"{k} form: its line says the default: {(line or '')[-90:]!r}")
            title = await pg.evaluate("(p) => { const c = document.querySelector('#' + p + ' input[data-k=\"lookfor\"]'); const l = c && c.closest('label'); return l ? l.title : null; }", part)
            say(bool(title) and "Ask for the rows over time, not one number." in title and "Before you explain a result" in title, f"{k} form: pointing at the box shows the paragraph ({len(title or '')} characters)")
        await kind("two", "be-flags")

        print("TICK")
        await form("", "be-flags")
        await pg.locator('#be-flags input[data-k="lookfor"]').check()
        await pg.wait_for_timeout(300)
        on = await pg.evaluate(STATE, "be-flags")
        say(on["box"] is True and on["sent"] is True and on["arm"] == "supervised", f"ticked, a supervisor: look_for true sent: {on}")
        await pg.select_option('#be-flags [data-k="arm"]', "hypotheses")
        await pg.wait_for_timeout(300)
        one = await pg.evaluate(STATE, "be-flags")
        say(one["sent"] is None, f"ticked, one AI: no look_for sent: {one}")

        print("NEXT")
        await pg.evaluate("() => { try { localStorage.setItem('ev-kind', 'rdma'); } catch (e) {} }")
        await form("", "rd-flags")
        await pg.locator('#rd-flags input[data-k="picture"]').check()
        await pg.locator('#rd-flags input[data-k="lookfor"]').check()
        await pg.wait_for_timeout(300)
        f = await pg.evaluate("() => EV.flags()")
        say(f.get("picture") is True and f.get("ideas") is True and f.get("no_rival") is True and f.get("look_for") is True and f.get("arm") == "supervised",
            f"the RDMA form with the picture and what to look for ticked: the request's flags {f}")

        print("FROM")
        await form("&from=s084", "rd-flags")
        st = await pg.evaluate(STATE, "rd-flags")
        say(st["box"] is False and st["sent"] is None and st["picture"] is True, f"filled in from s084 (no look_for, the picture on): unticked, the picture ticked: {st}")
        await form(f"&from={LF}", "rd-flags")
        st = await pg.evaluate(STATE, "rd-flags")
        say(st["box"] is True and st["sent"] is True, f"filled in from {LF} (look_for true): ticked, sent: {st}")

        print("ERRORS")
        say(not errs, f"no script error: {errs[:3]}")
        await br.close()
    print("RESULT:", "PASS" if not FAILED else "FAIL " + " | ".join(FAILED))

asyncio.run(main())
