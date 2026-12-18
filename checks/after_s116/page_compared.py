"""The report's "compared" lines on the page (--report-lines, 2026-12-18): the final report of a session whose report has them shows "Settings
compared" beside its tree, one line per setting with what it gave (its records open on a click) and the why when there is one; a report without
them shows no such block. Nothing is sent.
    page_compared.py URL SID_WITH SID_WITHOUT     (a scratch copy of the page that holds both sessions)"""
import asyncio, sys
from playwright.async_api import async_playwright
BASE, WITH, WITHOUT = sys.argv[1:4]
bad = []
def say(ok, text): print(("  ok   " if ok else "  FAIL ") + text); bad.append(text) if not ok else None
ST = """() => { const b = document.querySelector('[data-rt="compared"]'); if (!b) return null; const r = b.getBoundingClientRect();
  return { items: [...b.querySelectorAll('li')].map(l => l.textContent), names: [...b.querySelectorAll('li')].map(l => [...l.querySelectorAll('b abbr')].map(a => a.title)), links: [...b.querySelectorAll('[data-act]')].length, title: (b.querySelector('h3') || {}).title || '',
           shown: r.width > 0 && r.height > 0, tree: !!document.querySelector('.rt-top') }; }"""
async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch(); pg = await br.new_page(viewport={"width": 1500, "height": 1200}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        for sid in (WITH, WITHOUT):
            await pg.goto(f"{BASE}?session={sid}")
            await pg.wait_for_function("(s) => typeof EV !== 'undefined' && EV.M && EV.M.id === s && document.getElementById('ev-head')", arg=sid, timeout=60000)
            await pg.wait_for_timeout(800)
            rep = await pg.evaluate("() => (EV.M.report || {}).compared || null")
            await pg.locator('a[data-act="open"][data-t="report"]:visible').first.click(timeout=20000); await pg.wait_for_timeout(800)   # "the full final report"
            s = await pg.evaluate(ST)
            if sid == WITH:
                say(bool(rep) and s is not None and s["shown"] and s["tree"] and len(s["items"]) == len(rep)
                    and all(all(any(f"(field: {k.split('=')[0].strip()})" in a for a in n) for k in c["setting"].split(",")) for c, n in zip(rep, s["names"])),
                    f"{sid}: the final report shows its {len(rep or [])} compared lines beside the tree, each setting by its name with a hover box: {[t[:60] for t in (s or {}).get('items', [])[:3]]}")
                say(s is not None and s["links"] >= len(rep or []) and len(s["title"]) > 60, f"{sid}: their records open on a click ({(s or {}).get('links')} links); the title has a hover box")
            else:
                say(not rep and s is None, f"{sid}: a report without compared lines shows no such block")
        say(not errs, f"script errors: {errs[:3] or 'none'}"); await br.close()
    print("RESULT: " + ("PASS" if not bad else "FAIL " + bad[0][:80]))
asyncio.run(main())
