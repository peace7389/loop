"""One name on the page: open a session with flags.one_name in a headless browser, open each card kind a click reaches, and count the old
words in the visible text and in every hover box (title, aria-label) of #ev."""
import asyncio, json, re, sys
from playwright.async_api import async_playwright
URL, SID = sys.argv[1], sys.argv[2]
OLD = re.compile(r"\b(guess|guesses|Guess|Guesses|GUESS|GUESSES|whys|WHYS|Whys|from_why)\b")
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={"width": 1500, "height": 1200})
        errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(f"{URL}?session={SID}"); await pg.wait_for_timeout(4000)
        found, views = {}, 0
        async def look(where):
            t = await pg.evaluate("""() => { const r = document.getElementById('ev'); if (!r) return ''; const a = [r.innerText];
              r.querySelectorAll('[title],[aria-label]').forEach(e => { a.push(e.getAttribute('title') || ''); a.push(e.getAttribute('aria-label') || ''); }); return a.join('\\n'); }""")
            for m in OLD.finditer(t):
                s = t[max(0, m.start() - 60):m.end() + 40].replace("\n", " ")
                found.setdefault(s, where)
        await look("first view")
        for sel in ["[data-act=open][data-t=report]", "[data-act=open][data-t=why]", "[data-act=open][data-t=hyp]", "[data-act=open][data-t=finding]"]:
            els = await pg.query_selector_all(sel)
            for el in els[:3]:
                try:
                    await el.click(timeout=3000); await pg.wait_for_timeout(700); views += 1; await look(sel)
                except Exception:
                    pass
        outside = await pg.evaluate("""async () => { const d = document.createElement('div'); d.id = 'nm-probe'; d.title = 'the guesses'; d.textContent = 'A guess of why it came out so';
          document.body.appendChild(d); await new Promise(r => setTimeout(r, 300)); const out = [d.textContent, d.title]; d.remove(); return out; }""")
        if OLD.search(' '.join(outside)): found.setdefault(' / '.join(outside), 'drawn outside #ev (as the full-size view is)')
        ev = await pg.evaluate("() => EV.oneName && EV.oneName()")
        print(json.dumps({"one_name_seen_by_page": ev, "views": views, "errors": errs[:3], "old_words": len(found), "where": list(found.items())[:12]}, indent=1))
        await b.close()
asyncio.run(main())
