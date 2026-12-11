"""The no-rival mode on the New session page, after the merge with the notebook (2026-12-11), on a SCRATCH copy (EV_PORT) that holds the
scripted no-rival session n1 (test_no_rival.py) and the stored sessions s006 (two-host) and s078 (RDMA, brief long-cable-compare-3):
    ev_nr_form.py [NR_SESSION]
  fields   each form (two-host #be-flags, network #bn-flags, RDMA #rd-flags) has "a rival in each test" (unticked) and "the researcher's notebook"
           (off), in that order, after "who rules on the tests"; with nothing changed the request to start sends neither no_rival nor notebook
  tick     ticked with a supervisor: the request sends no_rival true and no notebook; with one AI (hypotheses) it sends no no_rival
  from     filled in from the no-rival session it is ticked; from s078 (the RDMA form, the operator's next session) it is unticked and the
           notebook off; ticked there, the request is the one s078 was started with plus no_rival true (brief, draft on, baseline, arm supervised)
  errors   no script error
Run as the page checks are: LD_LIBRARY_PATH=~/research/tools/chromelibs/lib EV_PORT=8615 ~/research/tools/pw/bin/python -I ev_nr_form.py n1"""
import os, sys, asyncio
from playwright.async_api import async_playwright
PORT = os.environ.get("EV_PORT", "8615")
assert PORT != "8600", "a scratch copy only"
BASE = f"http://127.0.0.1:{PORT}/viewer/index.html"
NR = sys.argv[1] if len(sys.argv) > 1 else "n1"
FAILED = []
ROWS = """(part) => { const b = document.getElementById(part); if (!b) return null; return [...b.children].map(d => (d.querySelector('span') || {}).textContent || ''); }"""
STATE = """(part) => { const b = document.getElementById(part); const c = b && b.querySelector('input[data-k="norival"]'); const n = b && b.querySelector('#nw-notebook');
  const f = EV.flags(); return { rival: c ? c.checked : null, notebook: n ? n.value : null, sent_nr: 'no_rival' in f ? f.no_rival : null, sent_nb: 'notebook' in f ? f.notebook : null, arm: f.arm || null }; }"""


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

        print("FIELDS")
        await form("", "be-flags")
        for kind, part in (("two", "be-flags"), ("net", "bn-flags"), ("rdma", "rd-flags")):
            if kind != "two":
                await pg.locator(f'label.kind-card:has(input[name="ev-kind"][value="{kind}"])').click()
                await pg.wait_for_function("(p) => document.getElementById(p)", arg=part, timeout=30000)
                await pg.wait_for_timeout(700)
            rows = await pg.evaluate(ROWS, part)
            i = rows.index("who rules on the tests") if rows and "who rules on the tests" in rows else -1
            st = await pg.evaluate(STATE, part)
            say(i >= 0 and rows[i + 1:i + 3] == ["a rival in each test", "the researcher’s notebook"] and st["rival"] is False and st["notebook"] == "off"
                and st["sent_nr"] is None and st["sent_nb"] is None,
                f"{kind} form (#{part}): after “who rules on the tests”: {rows[i + 1:i + 3] if i >= 0 else rows}; unticked, off, neither sent: {st}")
        await pg.locator('label.kind-card:has(input[name="ev-kind"][value="two"])').click()
        await pg.wait_for_timeout(500)

        print("TICK")
        await form("", "be-flags")
        await pg.locator('#be-flags input[data-k="norival"]').check()
        await pg.wait_for_timeout(300)
        on = await pg.evaluate(STATE, "be-flags")
        say(on["rival"] is True and on["sent_nr"] is True and on["arm"] == "supervised" and on["sent_nb"] is None, f"ticked, a supervisor: no_rival true sent, no notebook: {on}")
        arm = await pg.evaluate("() => { const s = document.querySelector('#be-flags [data-k=\"arm\"]'); return s ? [...s.options].map(o => o.value) : null; }")
        if arm and "hypotheses" in arm:
            await pg.select_option('#be-flags [data-k="arm"]', "hypotheses")
            await pg.wait_for_timeout(300)
            one = await pg.evaluate(STATE, "be-flags")
            say(one["sent_nr"] is None, f"ticked, one AI: no_rival not sent: {one}")
        else:
            say(False, f"the arm's field was not found as a select: {arm}")

        print("FROM")
        await pg.evaluate("() => { try { localStorage.setItem('ev-kind', 'two'); } catch (e) {} }")
        await form(f"&from={NR}", "be-flags")
        st = await pg.evaluate(STATE, "be-flags")
        say(st["rival"] is True and st["sent_nr"] is True, f"filled in from {NR} (no-rival): ticked, sent: {st}")
        await form("&from=s078", "rd-flags")
        st = await pg.evaluate(STATE, "rd-flags")
        say(st["rival"] is False and st["notebook"] == "off" and st["sent_nr"] is None and st["sent_nb"] is None, f"filled in from s078 (RDMA): unticked, notebook off: {st}")
        await pg.locator('#rd-flags input[data-k="norival"]').check()
        await pg.wait_for_timeout(300)
        f = await pg.evaluate("() => EV.flags()")
        say(f.get("no_rival") is True and f.get("arm") == "supervised" and f.get("draft") == "on" and f.get("baseline") in (True, None) and "notebook" not in f,
            f"from s078, ticked: the request's flags {f}")

        print("ERRORS")
        say(not errs, f"no script error: {errs[:3]}")
        await br.close()
    print("RESULT:", "PASS" if not FAILED else "FAIL " + " | ".join(FAILED))

asyncio.run(main())
