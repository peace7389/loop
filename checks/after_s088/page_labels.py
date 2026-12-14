"""B1, B2 and B3 on the page (2026-12-14): the final report of a copy of s088 that carries them (make_labelled.py) shows the prediction's source
and its label (⚠; the report's label quotes the researcher's how, which the page shows once, in the line above it), the surprise's numbers with their records, runs, algorithms and windows, each record's run beside it,
and "Explanation untested", each with its hover box; s088 as stored shows none of them (off: as before). No script error.
    page_labels.py URL LABELLED_ID SHOTS_DIR      (a scratch copy of the page that holds s088 and the labelled copy)"""
import asyncio, sys
from playwright.async_api import async_playwright
BASE, NEW, SHOTS, bad = sys.argv[1], sys.argv[2], sys.argv[3], []
def say(ok, text): print(("  ok   " if ok else "  FAIL ") + text); bad.append(text) if not ok else None
ST = """() => { const q = s => document.querySelector(s), t = s => (q(s) || {}).textContent || '', ti = s => (q(s) || {}).title || '';
  const known = [...document.querySelectorAll('.rt-known')].map(x => x.textContent);
  return { pred: !!q('[data-rt="prediction"]'), label: t('[data-rt="prediction-label"]'), labelTitle: ti('[data-rt="prediction-label"]'),
           src: [...document.querySelectorAll('[data-rt="prediction"] p.sm')].map(x => x.textContent).find(x => x.startsWith('From')) || '',
           nums: t('[data-rt="surprise-numbers"]'), numsTitle: ti('[data-rt="surprise-numbers"]'), untested: t('[data-rt="untested"]'), untestedTitle: ti('[data-rt="untested"]'),
           runs: known.filter(x => /\\b r\\d{3}/.test(x) || / r\\d{3} /.test(x) || /r\\d{3} (dcqcn|dctcp)/.test(x)), y: scrollY }; }"""
async def report(pg, sid):
    await pg.goto(f"{BASE}?session={sid}")
    await pg.wait_for_function("() => typeof EV !== 'undefined' && EV.M && EV.M.report", timeout=60000); await pg.wait_for_timeout(800)
    await pg.locator('[data-t="report"][data-id="report"]').first.click(); await pg.wait_for_timeout(900)
    await pg.wait_for_selector('[data-rt="prediction"]', timeout=30000)
    return await pg.evaluate(ST)
async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch(); pg = await br.new_page(viewport={"width": 1440, "height": 900}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        on = await report(pg, NEW)
        await pg.locator('[data-rt="prediction"]').scroll_into_view_if_needed(); await pg.screenshot(path=f"{SHOTS}/labels_on.png")
        say("0.95 matches r002" in on["label"] and "ccMode (dcqcn instead of dctcp)" in on["label"] and "(its how is the line above)" in on["label"] and "The researcher's how" not in on["label"] and len(on["labelTitle"]) > 40,
            f"the prediction's label, with its hover box: {on['label'][:150]}…")
        src = " ".join(on["src"].split())   # a record's link carries its icon before the id
        say(src.startswith("From") and "Y30:" in src[:12] and "S1 (r002) gives 0.951" in src, f"the prediction's source: {on['src'][:100]}…")
        say("0.950909" in on["nums"] and "r002 dcqcn" in on["nums"] and "362.171488" in on["nums"] and "r011 dctcp" in on["nums"] and len(on["numsTitle"]) > 40,
            f"the surprise's numbers: {on['nums'][:180]}")
        say("Explanation untested" in on["untested"] and "100%" in on["untested"] and len(on["untestedTitle"]) > 40, f"the untested mark: {on['untested']}")
        say(any("r011 dctcp, 0.25–0.75 s" in x for x in on["runs"]) and any("its measured part" in x for x in on["runs"]), f"each record's run beside it ({len(on['runs'])}), e.g. {[x for x in on['runs'] if 'r011' in x][:1]}")
        off = await report(pg, "s088")
        await pg.locator('[data-rt="prediction"]').scroll_into_view_if_needed(); await pg.screenshot(path=f"{SHOTS}/labels_off.png")
        say(off["pred"] and not off["label"] and not off["src"] and not off["nums"] and not off["untested"] and not off["runs"], "s088 as stored: the report as before, none of them")
        say(not errs, f"script errors: {errs[:3] or 'none'}"); await br.close()
    print("RESULT: " + ("PASS" if not bad else "FAIL " + bad[0][:80]))
asyncio.run(main())
