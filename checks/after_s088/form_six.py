"""The run form's six boxes for s088's switches (2026-12-14): where they stand in the RDMA, network and two-host forms, each with a hover box,
unticked by default and nothing sent; each one usable only with what it needs (the final report as a tree; ideas; instruments; an RDMA
network), and sent as its request field once ticked; one that can no longer be used is disabled, unticked and not sent; a session's settings
copied to the form tick them. EV.flags() is the request the Start button would send: nothing is sent.
    form_six.py URL      (a scratch copy of the page, e.g. http://127.0.0.1:8631/viewer/index.html)"""
import asyncio, sys
from playwright.async_api import async_playwright
BASE, bad = sys.argv[1], []
def say(ok, text): print(("  ok   " if ok else "  FAIL ") + text); bad.append(text) if not ok else None
SIX = {"untestedlist": ("untested ideas", "untested_list"), "predsource": ("the prediction’s source", "prediction_source"),
       "numctx": ("numbers in the report", "number_context"), "untestedlabel": ("an untested explanation", "untested_label"),
       "instrexample": ("instruments explained", "instrument_example"), "idlenote": ("flows finished early", "idle_note")}
AFTER = {"untestedlist": "ideas", "predsource": "the final report", "numctx": "the prediction’s source", "untestedlabel": "numbers in the report",
         "instrexample": "instruments", "idlenote": "each simulation’s picture"}
ST = """([part, six]) => { const b = document.getElementById(part); const rows = b ? [...b.children].map(d => (d.querySelector('span') || {}).textContent || '') : [];
  const f = EV.flags(), out = { rows, f, box: {} };
  for (const [k, field] of six) { const c = b && b.querySelector(`input[data-k="${k}"]`); const l = c && c.closest('label');
    out.box[k] = c ? { ticked: c.checked, disabled: c.disabled, title: (l && l.title) || '', sent: field in f ? f[field] : null } : null; }
  return out; }"""
async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch(); pg = await br.new_page(viewport={"width": 1500, "height": 1200}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        await pg.goto(f"{BASE}?tab=new")
        await pg.wait_for_function("() => typeof EV !== 'undefined' && document.getElementById('be-flags')", timeout=60000); await pg.wait_for_timeout(1000)
        six = [[k, v[1]] for k, v in SIX.items()]
        st = lambda part: pg.evaluate(ST, [part, six])
        tick = lambda part, k, on=True: (pg.locator(f'#{part} input[data-k="{k}"]').check() if on else pg.locator(f'#{part} input[data-k="{k}"]').uncheck())
        for kind, part, want in (("rdma", "rd-flags", list(SIX)), ("net", "bn-flags", ["untestedlist", "predsource", "untestedlabel"]),
                                 ("two", "be-flags", ["untestedlist", "predsource", "untestedlabel"])):
            await pg.locator(f'label.kind-card:has(input[name="ev-kind"][value="{kind}"])').click()
            await pg.wait_for_function(f"() => document.getElementById('{part}')", timeout=60000); await pg.wait_for_timeout(700)
            s = await st(part); r = s["rows"]
            have = [k for k in SIX if s["box"][k]]
            say(have == want, f"{kind} form: the boxes {have}")
            before = lambda k: "the prediction’s source" if k == "untestedlabel" and "numctx" not in want else AFTER[k]
            order = all(SIX[k][0] in r and before(k) in r and r.index(SIX[k][0]) == r.index(before(k)) + 1 for k in want)
            say(order, f"{kind} form: each row right after the box it belongs to: " + "; ".join(f"{SIX[k][0]} after {before(k)}" for k in want))
            say(all(s["box"][k]["ticked"] is False and s["box"][k]["sent"] is None for k in want), f"{kind} form: all unticked, nothing sent")
            say(all(len(s["box"][k]["title"]) > 60 for k in want), f"{kind} form: each box has its hover box")
            if kind == "net":
                await tick(part, "reptree"); await tick(part, "predsource"); await pg.wait_for_timeout(300); n = await st(part)
                say(n["box"]["predsource"]["sent"] is True and "number_context" not in n["f"], "net form: the prediction’s source sent with the tree; numbers in the report not offered")
                await tick(part, "reptree", False); await pg.wait_for_timeout(300)
            if kind != "rdma":
                continue
            say(all(s["box"][k]["disabled"] for k in ("predsource", "numctx", "untestedlabel", "instrexample")) and not s["box"]["idlenote"]["disabled"] and not s["box"]["untestedlist"]["disabled"],
                "rdma form: the three report boxes wait for the tree, instruments explained for instruments; flows finished early and untested ideas usable at once")
            await tick(part, "reptree"); await pg.wait_for_timeout(300)
            for k in ("predsource", "numctx", "untestedlabel", "untestedlist", "idlenote"):
                await tick(part, k); await pg.wait_for_timeout(150)
            await tick(part, "records"); await pg.wait_for_timeout(200); await tick(part, "instruments"); await pg.wait_for_timeout(200); await tick(part, "instrexample"); await pg.wait_for_timeout(300)
            s = await st(part)
            say(all(s["box"][k]["sent"] is True for k in SIX), f"rdma form, all six ticked: sent {[SIX[k][1] for k in SIX if s['box'][k]['sent'] is True]}")
            await tick(part, "norival", False); await pg.wait_for_timeout(300); s = await st(part)
            gone = [k for k in ("predsource", "numctx", "untestedlabel") if s["box"][k]["disabled"] and not s["box"][k]["ticked"] and s["box"][k]["sent"] is None]
            say(len(gone) == 3 and s["box"]["untestedlist"]["sent"] is True, f"“no rival” unticked: the tree goes, and with it {gone}; untested ideas stays (it needs ideas only)")
            await tick(part, "ideas", False); await pg.wait_for_timeout(300); s = await st(part)
            say(s["box"]["untestedlist"]["disabled"] and s["box"]["untestedlist"]["sent"] is None, "“ideas” unticked: untested ideas disabled, not sent")
            await tick(part, "instruments", False); await pg.wait_for_timeout(300); s = await st(part)
            say(s["box"]["instrexample"]["disabled"] and s["box"]["instrexample"]["sent"] is None and s["box"]["idlenote"]["sent"] is True, "instruments unticked: instruments explained disabled, not sent; flows finished early still sent")
            got = await pg.evaluate("() => { const nw = {}; EV.swFrom({prediction_source: true, number_context: true, untested_label: false, untested_list: true, idle_note: true, instrument_example: true}, nw); return nw; }")
            got = {k: got[k] for k in SIX}   # the six of s088's review (later switches have boxes of their own checks: checks/after_s089)
            say(got == {"predsource": True, "numctx": True, "untestedlabel": False, "untestedlist": True, "idlenote": True, "instrexample": True}, f"a session’s settings copied to the form: {got}")
            await tick(part, "ideas"); await tick(part, "norival"); await pg.wait_for_timeout(300)
        say(not errs, f"script errors: {errs[:3] or 'none'}"); await br.close()
    print("RESULT: " + ("PASS" if not bad else "FAIL " + bad[0][:80]))
asyncio.run(main())
