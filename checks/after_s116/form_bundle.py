"""The run form's boxes for the bundle's six switches (3a-3f of 2026-12-18), modelled on after_s089/form_keep_open.py: where each stands (the RDMA
form: all six, each right after the box it belongs to; the network and two-host forms: only the one for --close-part, which needs no RDMA network),
each with a hover box, unticked and not sent by default; usable only with what it needs (the look after each test; the final report as a tree;
instruments; fixed settings that may change; an RDMA network); sent as its request field once ticked; disabled, unticked and not sent again when
what it needs is unticked; a session's settings copied to the form tick them. EV.flags() is the request the Start button would send: nothing is sent.
    form_bundle.py URL      (a scratch copy of the page, e.g. http://127.0.0.1:8612/viewer/index.html)"""
import asyncio, sys
from playwright.async_api import async_playwright
BASE, bad = sys.argv[1], []
def say(ok, text): print(("  ok   " if ok else "  FAIL ") + text); bad.append(text) if not ok else None
# box: (its row's label, the request field, the row it follows, the box it needs (None: an RDMA network only))
SIX = {"closepart": ("closing the finding a held test explains in part", "close_part", "an idea kept open", "testlook"),
       "replines": ("one line per setting compared", "report_lines", "an untested explanation", "reptree"),
       "runlabels": ("instruments named by a run’s label", "run_labels", "instruments explained", "instruments"),
       "evchecks": ("a check as evidence beyond the brief", "evidence_checks", "fixed settings", "changefixed"),
       "notyetrun": ("settings not run yet", "not_yet_run", "flows finished early", None),
       "gaplimit": ("reorder gaps against the buffer", "gap_limit", "settings not run yet", None)}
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
        for kind, part, want in (("rdma", "rd-flags", list(SIX)), ("net", "bn-flags", ["closepart"]), ("two", "be-flags", ["closepart"])):
            await pg.locator(f'label.kind-card:has(input[name="ev-kind"][value="{kind}"])').click()
            await pg.wait_for_function(f"() => document.getElementById('{part}')", timeout=60000); await pg.wait_for_timeout(700)
            st = lambda: pg.evaluate(ST, [part, six])
            tick = lambda k, on=True: (pg.locator(f'#{part} input[data-k="{k}"]').check() if on else pg.locator(f'#{part} input[data-k="{k}"]').uncheck())
            s = await st(); r = s["rows"]
            have = [k for k in SIX if s["box"][k]]
            say(have == want, f"{kind} form: the boxes {have}")
            say(all(SIX[k][0] in r and SIX[k][2] in r and r.index(SIX[k][0]) == r.index(SIX[k][2]) + 1 for k in want),
                f"{kind} form: each row right after the box it belongs to: " + "; ".join(f"{SIX[k][0]} after {SIX[k][2]}" for k in want))
            say(all(s["box"][k]["ticked"] is False and s["box"][k]["sent"] is None and len(s["box"][k]["title"]) > 60 for k in want),
                f"{kind} form: all unticked, nothing sent, each with its hover box")
            for k in want:
                label, field, _row, need = SIX[k]
                s = await st()
                if need is None:   # an RDMA network only: usable at once in its form
                    say(not s["box"][k]["disabled"], f"{kind} form: “{label}” usable at once (an RDMA network)")
                    await tick(k); await pg.wait_for_timeout(250); s = await st()
                    say(s["box"][k]["sent"] is True, f"{kind} form: “{label}” ticked: {field} sent")
                    continue
                if need == "changefixed":   # ticked by default in the RDMA form (2026-12-13)
                    say(not s["box"][k]["disabled"] and s["f"].get("change_fixed") is True, f"{kind} form: “{label}” usable at once (fixed settings ticked by default)")
                else:
                    say(s["box"][k]["disabled"], f"{kind} form: “{label}” disabled until its box ({need}) is ticked")
                    if need == "instruments":
                        await tick("records"); await pg.wait_for_timeout(200)
                    await tick(need); await pg.wait_for_timeout(250); s = await st()
                    say(not s["box"][k]["disabled"] and s["box"][k]["sent"] is None, f"{kind} form: {need} ticked: “{label}” usable, still not sent")
                await tick(k); await pg.wait_for_timeout(250); s = await st()
                say(s["box"][k]["sent"] is True, f"{kind} form: “{label}” ticked: {field} sent")
                await tick(need, False); await pg.wait_for_timeout(250); s = await st()
                say(s["box"][k]["disabled"] and not s["box"][k]["ticked"] and s["box"][k]["sent"] is None, f"{kind} form: {need} unticked: “{label}” disabled, unticked, not sent")
                if need == "changefixed":
                    await tick(need); await pg.wait_for_timeout(250)
        got = await pg.evaluate("() => { const nw = {}; EV.swFrom({close_part: true, report_lines: true, not_yet_run: true, gap_limit: true, evidence_checks: true, run_labels: true}, nw); const n2 = {}; EV.swFrom({}, n2); return [nw, n2]; }")
        say(all(got[0].get(k) is True for k in SIX) and all(got[1].get(k) is False for k in SIX), f"a session’s settings copied to the form: with the flags {[got[0].get(k) for k in SIX]}, without {[got[1].get(k) for k in SIX]}")
        say(not errs, f"script errors: {errs[:3] or 'none'}"); await br.close()
    print("RESULT: " + ("PASS" if not bad else "FAIL " + bad[0][:80]))
asyncio.run(main())
