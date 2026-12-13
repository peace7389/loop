"""More records on the New session page (2026-12-13, loop.py --records), on a SCRATCH copy (EV_PORT) that holds s084 (RDMA, the picture on) and
RC_SESSION, a copy of s084 whose session.json says records true:
    ev_rc_form.py [RC_SESSION]
  fields   the RDMA form (#rd-flags): "more records" right after "what to look for" (those before it as they were); unticked; its line says the
           default; nothing sent. The two-host and network forms have no such row
  next     the RDMA form as the next session starts (the operator: the picture, ideas, no rival, what to look for, and A + B): the request sends
           picture, ideas, no_rival, look_for and records true, the arm supervised
  from     filled in from s084 (no records): unticked; from RC_SESSION: ticked, sent
  errors   no script error
Run as the page checks are: LD_LIBRARY_PATH=~/research/tools/chromelibs/lib EV_PORT=8619 ~/research/tools/pw/bin/python -I ev_rc_form.py s901"""
import os, sys, asyncio
from playwright.async_api import async_playwright
PORT = os.environ.get("EV_PORT", "8619")
assert PORT != "8600", "a scratch copy only"
BASE = f"http://127.0.0.1:{PORT}/viewer/index.html"
RC = sys.argv[1] if len(sys.argv) > 1 else "s901"
FAILED = []
ROWS = """(part) => { const b = document.getElementById(part); if (!b) return null; return [...b.children].map(d => (d.querySelector('span') || {}).textContent || ''); }"""
STATE = """(part) => { const b = document.getElementById(part); const c = b && b.querySelector('input[data-k="records"]');
  const f = EV.flags(); return { box: c ? c.checked : null, sent: 'records' in f ? f.records : null, arm: f.arm || null }; }"""
LINE = """(p) => { const b = document.getElementById(p); const c = b && b.querySelector('input[data-k="records"]'); const row = c && c.closest('#' + p + ' > *'); return row ? row.textContent : null; }"""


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
            st = await pg.evaluate(STATE, part)
            if k != "rdma":
                say("more records" not in (rows or []) and st["box"] is None, f"{k} form (#{part}): no row “more records”")
                continue
            i = rows.index("who rules on the tests") if rows and "who rules on the tests" in rows else -1
            say(i >= 0 and rows[i + 1:i + 6] == ["a rival in each test", "ideas", "the researcher’s notebook", "what to look for", "more records"] and st["box"] is False and st["sent"] is None,
                f"{k} form: after “who rules on the tests”: {rows[i + 1:i + 6] if i >= 0 else rows}; unticked, nothing sent: {st}")
            line = await pg.evaluate(LINE, part)
            say(bool(line) and "default: unticked" in line and "each switch port" in line, f"{k} form: its line says the default: {(line or '')[-90:]!r}")
        await kind("two", "be-flags")

        print("NEXT")
        await pg.evaluate("() => { try { localStorage.setItem('ev-kind', 'rdma'); } catch (e) {} }")
        await form("", "rd-flags")
        for k in ("picture", "lookfor", "records"):
            await pg.locator(f'#rd-flags input[data-k="{k}"]').check()
        await pg.wait_for_timeout(300)
        f = await pg.evaluate("() => EV.flags()")
        say(all(f.get(k) is True for k in ("picture", "ideas", "no_rival", "look_for", "records")) and f.get("arm") == "supervised",
            f"the RDMA form with the picture, what to look for and more records ticked: the request's flags {f}")

        print("FROM")
        await form("&from=s084", "rd-flags")
        st = await pg.evaluate(STATE, "rd-flags")
        say(st["box"] is False and st["sent"] is None, f"filled in from s084 (no records): unticked: {st}")
        await form(f"&from={RC}", "rd-flags")
        st = await pg.evaluate(STATE, "rd-flags")
        say(st["box"] is True and st["sent"] is True, f"filled in from {RC} (records true): ticked, sent: {st}")

        print("ERRORS")
        say(not errs, f"no script error: {errs[:3]}")
        await br.close()
    print("RESULT:", "PASS" if not FAILED else "FAIL " + " | ".join(FAILED))

asyncio.run(main())
