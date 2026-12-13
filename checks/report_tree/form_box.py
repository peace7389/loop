"""The run form's box for the new final report (--report-tree): it stands in the RDMA, network and two-host forms (after "the instructions"
and before "one name"), unticked by default; ticked it sends report_tree: true; unticking "no rival" or the ideas disables and unticks it.
    form_box.py URL      (a scratch copy of the page, e.g. http://127.0.0.1:8614/viewer/index.html)"""
import asyncio, sys
from playwright.async_api import async_playwright
BASE, bad = sys.argv[1], []
def say(ok, text): print(("  ok   " if ok else "  FAIL ") + text); bad.append(text) if not ok else None
ST = """(part) => { const b = document.getElementById(part); const c = b && b.querySelector('input[data-k="reptree"]');
  const rows = b ? [...b.children].map(d => (d.querySelector('span') || {}).textContent || '') : [];
  const f = EV.flags(); return { has: !!c, ticked: c ? c.checked : null, disabled: c ? c.disabled : null, sent: 'report_tree' in f ? f.report_tree : null, rows }; }"""
async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch(); pg = await br.new_page(viewport={"width": 1500, "height": 1200}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        await pg.goto(f"{BASE}?tab=new")
        await pg.wait_for_function("() => typeof EV !== 'undefined' && document.getElementById('be-flags')", timeout=60000); await pg.wait_for_timeout(1000)
        for kind, part in (("rdma", "rd-flags"), ("net", "bn-flags"), ("two", "be-flags")):
            await pg.locator(f'label.kind-card:has(input[name="ev-kind"][value="{kind}"])').click()
            await pg.wait_for_function(f"() => document.getElementById('{part}')", timeout=60000); await pg.wait_for_timeout(700)
            st = await pg.evaluate(ST, part); r = st["rows"]
            i, j, k = (r.index(x) if x in r else -1 for x in ("the instructions", "the final report", "one name"))
            say(st["has"] and st["ticked"] is False and st["sent"] is None and i < j < k and i >= 0,
                f"{kind} form: the box after “the instructions” and before “one name” ({i}, {j}, {k}), unticked {st['ticked'] is False}, nothing sent {st['sent']}")
            if kind != "rdma": continue
            await pg.locator(f'#{part} input[data-k="reptree"]').check(); await pg.wait_for_timeout(300); on = await pg.evaluate(ST, part)
            say(on["sent"] is True, f"rdma form, ticked: report_tree {on['sent']}")
            await pg.locator(f'#{part} input[data-k="norival"]').uncheck(); await pg.wait_for_timeout(300); off = await pg.evaluate(ST, part)
            say(off["disabled"] is True and off["ticked"] is False and off["sent"] is None, f"“no rival” unticked: the box disabled {off['disabled']}, unticked, nothing sent {off['sent']}")
            await pg.locator(f'#{part} input[data-k="norival"]').check(); await pg.wait_for_timeout(300)
        say(not errs, f"script errors: {errs[:3] or 'none'}"); await br.close()
    print("RESULT: " + ("PASS" if not bad else "FAIL " + bad[0][:80]))
asyncio.run(main())
