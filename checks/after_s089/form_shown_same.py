"""The run form's box for --shown-same-answer (after s089, 2026-12-15): in the RDMA, network and two-host forms right after "readings that show an
idea", with a hover box, unticked and not sent by default, usable only with that box ticked, sent as shown_same_answer once ticked; disabled,
unticked and not sent again when "readings that show an idea" is unticked; a session's settings copied to the form tick it. Nothing is sent
(EV.flags() is the request the Start button would send).
    form_shown_same.py URL      (a scratch copy of the page, e.g. http://127.0.0.1:8631/viewer/index.html)"""
import asyncio, sys
from playwright.async_api import async_playwright
BASE, bad = sys.argv[1], []
def say(ok, text): print(("  ok   " if ok else "  FAIL ") + text); bad.append(text) if not ok else None
LABEL, BEFORE = "a reading may show an idea of the same answer", "readings that show an idea"
ST = """(part) => { const b = document.getElementById(part); const rows = b ? [...b.children].map(d => (d.querySelector('span') || {}).textContent || '') : [];
  const c = b && b.querySelector('input[data-k="shownsame"]'); const l = c && c.closest('label'); const f = EV.flags();
  return { rows, box: c ? { ticked: c.checked, disabled: c.disabled, title: (l && l.title) || '' } : null, sent: 'shown_same_answer' in f ? f.shown_same_answer : null, sbr: f.shown_by_reading || null }; }"""
async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch(); pg = await br.new_page(viewport={"width": 1500, "height": 1200}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        await pg.goto(f"{BASE}?tab=new")
        await pg.wait_for_function("() => typeof EV !== 'undefined' && document.getElementById('be-flags')", timeout=60000); await pg.wait_for_timeout(1000)
        for kind, part in (("rdma", "rd-flags"), ("net", "bn-flags"), ("two", "be-flags")):
            await pg.locator(f'label.kind-card:has(input[name="ev-kind"][value="{kind}"])').click()
            await pg.wait_for_function(f"() => document.getElementById('{part}')", timeout=60000); await pg.wait_for_timeout(700)
            tick = lambda k, on=True: (pg.locator(f'#{part} input[data-k="{k}"]').check() if on else pg.locator(f'#{part} input[data-k="{k}"]').uncheck())
            s = await pg.evaluate(ST, part); r = s["rows"]
            say(s["box"] is not None and LABEL in r and BEFORE in r and r.index(LABEL) == r.index(BEFORE) + 1, f"{kind} form: the box, right after “{BEFORE}”")
            say(s["box"] and not s["box"]["ticked"] and s["box"]["disabled"] and s["sent"] is None and len(s["box"]["title"]) > 60,
                f"{kind} form: unticked, disabled until “{BEFORE}” is ticked, not sent, with its hover box")
            await tick("shownread"); await pg.wait_for_timeout(250); s = await pg.evaluate(ST, part)
            say(not s["box"]["disabled"] and s["sent"] is None, f"{kind} form: “{BEFORE}” ticked: the box usable, still not sent")
            await tick("shownsame"); await pg.wait_for_timeout(250); s = await pg.evaluate(ST, part)
            say(s["sent"] is True and s["sbr"] is True, f"{kind} form: ticked: shown_same_answer sent with shown_by_reading")
            await tick("shownread", False); await pg.wait_for_timeout(250); s = await pg.evaluate(ST, part)
            say(s["box"]["disabled"] and not s["box"]["ticked"] and s["sent"] is None, f"{kind} form: “{BEFORE}” unticked: the box disabled, unticked, not sent")
        got = await pg.evaluate("() => { const nw = {}; EV.swFrom({shown_same_answer: true}, nw); const n2 = {}; EV.swFrom({}, n2); return [nw.shownsame, n2.shownsame]; }")
        say(got == [True, False], f"a session’s settings copied to the form: with the flag {got[0]}, without {got[1]}")
        say(not errs, f"script errors: {errs[:3] or 'none'}"); await br.close()
    print("RESULT: " + ("PASS" if not bad else "FAIL " + bad[0][:80]))
asyncio.run(main())
