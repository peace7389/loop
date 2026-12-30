"""The run form's box for --both-agree (build 3 of 2026-12-30), modelled on checks/after_s116/form_bundle.py: on the RDMA form only, right after the
close of a finding a held test explains in part, with a hover box, unticked and not sent by default; usable with the arm supervised and ideas (both
the form's defaults); sent as both_agree once ticked; disabled, unticked and not sent when ideas are unticked or the arm is not supervised, usable (unticked) again
when they are back, as the other switches; not on the network and two-host forms; a session's settings copied to the form tick it. EV.flags() is the request the
Start button would send: nothing is sent.
    form_agree.py URL      (a scratch copy of the page, e.g. http://127.0.0.1:8616/viewer/index.html)"""
import asyncio, sys
from playwright.async_api import async_playwright
BASE, bad = sys.argv[1], []
def say(ok, text): print(("  ok   " if ok else "  FAIL ") + text); bad.append(text) if not ok else None
LABEL, AFTER = "ending when both agree", "closing the finding a held test explains in part"
ST = """(part) => { const b = document.getElementById(part); const rows = b ? [...b.children].map(d => (d.querySelector('span') || {}).textContent || '') : [];
  const c = b && b.querySelector('input[data-k="bothagree"]'), l = c && c.closest('label'), f = EV.flags();
  return { rows, box: c ? { ticked: c.checked, disabled: c.disabled, title: (l && l.title) || '' } : null, sent: 'both_agree' in f ? f.both_agree : null, arm: EV.nw.arm, ideas: EV.nw.ideas }; }"""
async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch(); pg = await br.new_page(viewport={"width": 1500, "height": 1200}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        await pg.goto(f"{BASE}?tab=new")
        await pg.wait_for_function("() => typeof EV !== 'undefined' && document.getElementById('be-flags')", timeout=60000); await pg.wait_for_timeout(1000)
        for kind, part in (("net", "bn-flags"), ("two", "be-flags"), ("rdma", "rd-flags")):
            await pg.locator(f'label.kind-card:has(input[name="ev-kind"][value="{kind}"])').click()
            await pg.wait_for_function(f"() => document.getElementById('{part}')", timeout=60000); await pg.wait_for_timeout(700)
            s = await pg.evaluate(ST, part)
            if kind != "rdma":
                say(s["box"] is None and LABEL not in s["rows"] and s["sent"] is None, f"{kind} form: no box, nothing sent")
        st = lambda: pg.evaluate(ST, "rd-flags")
        s = await st(); r = s["rows"]
        say(LABEL in r and AFTER in r and r.index(LABEL) == r.index(AFTER) + 1, f"rdma form: “{LABEL}” right after “{AFTER}”")
        say(s["box"] and not s["box"]["ticked"] and s["sent"] is None and len(s["box"]["title"]) > 200, f"rdma form: unticked, not sent, a hover box of {len(s['box']['title']) if s['box'] else 0} characters")
        say(s["arm"] == "supervised" and s["ideas"] is True and not s["box"]["disabled"], "rdma form: usable at once (the arm supervised and ideas are the form's defaults)")
        box = pg.locator('#rd-flags input[data-k="bothagree"]')
        await box.check(); await pg.wait_for_timeout(250); s = await st()
        say(s["box"]["ticked"] and s["sent"] is True, "rdma form: ticked: both_agree sent")
        ideas = pg.locator('#rd-flags input[data-k="ideas"]')
        if await ideas.count():
            await ideas.uncheck(); await pg.wait_for_timeout(300); s = await st()
            say(s["box"]["disabled"] and not s["box"]["ticked"] and s["sent"] is None, "rdma form: ideas unticked: disabled, unticked, not sent")
            await ideas.check(); await pg.wait_for_timeout(300); s = await st()
            say(not s["box"]["disabled"] and not s["box"]["ticked"] and s["sent"] is None, f"rdma form: ideas ticked again: usable again, unticked, not sent, as the other switches ({s['box']}, sent {s['sent']})")
            await box.check(); await pg.wait_for_timeout(250); s = await st()
            say(s["box"]["ticked"] and s["sent"] is True, "rdma form: ticked again: both_agree sent")
        else:
            say(False, "rdma form: the ideas box (data-k ideas) is not found")
        got = await pg.evaluate("() => { const was = EV.nw.arm; EV.nw.arm = 'hypotheses'; const f = EV.flags(), can = EV.NEW_SW.bothagree(EV.nw); EV.nw.arm = was; return { sent: 'both_agree' in f, can }; }")
        say(got["sent"] is False and got["can"] is False, "rdma form: another arm: not usable, not sent")
        got = await pg.evaluate("() => { const a = {}, b = {}; EV.swFrom({both_agree: true}, a); EV.swFrom({}, b); return [a.bothagree, b.bothagree]; }")
        say(got == [True, False], f"a session’s settings copied to the form: with the flag {got[0]}, without {got[1]}")
        say(not errs, f"script errors: {errs[:3] or 'none'}"); await br.close()
    print("RESULT: " + ("PASS" if not bad else "FAIL " + bad[0][:80]))
asyncio.run(main())
