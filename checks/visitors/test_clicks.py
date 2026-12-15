"""What viewer/track.js reports for a visitor's clicks (2026-12-15: a choice in a list was counted twice, the click that opened the list and
the choice). Headless Chromium on a test page that carries the given track.js; its reports are caught in the page, nothing is sent anywhere.
    ~/research/tools/pw/bin/python -I test_clicks.py TRACK_JS [--expect-old]
C1  a button: one click, by its visible name
C2  the page's session list (a select with hover text, no label, as viewer/evidence.js makes it): opened, a choice made: one event,
    "chose ... in ..." (old track.js: two, as the log shows: 41 "Choose one session to open" beside 13 choices)
C3  a list opened and left without a choice: nothing (old: one)
C4  a tick box by its label: one event, "ticked ..."
C5  a double click on a button: once
C6  a text box: nothing about it"""
import asyncio, json, sys
from pathlib import Path
from playwright.async_api import async_playwright

TRACK = Path(sys.argv[1]).read_text()
OLD = "--expect-old" in sys.argv
PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>t</title></head><body>
<button id="b">Open the run</button>
<span class="grp"><select id="s" data-ch="session" title="Choose one session to open: One complete attempt by the model at one brief"><option value="">choose a session…</option><option value="s089">s089 · long-cable-compare-3 · 2026-12-15</option></select></span>
<label><input type="checkbox" id="c"> no rival</label>
<input type="text" id="x" placeholder="filter">
<script>
window.__sent = [];
Object.defineProperty(navigator, "sendBeacon", { value: undefined });
window.fetch = (u, o) => { window.__sent.push(JSON.parse(o.body)); return Promise.resolve(new Response(null, { status: 204 })); };
</script><script src="/viewer/track.js"></script></body></html>"""
FAILED = []


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:70])


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context()
        await ctx.add_cookies([{"name": "loop_vid", "value": "0123456789abcdef", "url": "http://test.local/"}])
        await ctx.route("http://test.local/viewer/track.js", lambda r: r.fulfill(status=200, content_type="application/javascript", body=TRACK))
        await ctx.route("http://test.local/viewer/", lambda r: r.fulfill(status=200, content_type="text/html", body=PAGE))
        pg = await ctx.new_page()
        await pg.goto("http://test.local/viewer/")
        await pg.wait_for_timeout(300)

        async def clicks(act):
            await pg.evaluate("window.__sent = []")
            await act()
            await pg.wait_for_timeout(450)
            await pg.evaluate("dispatchEvent(new Event('pagehide'))")   # the page sends what it has (as when the visitor leaves)
            await pg.wait_for_timeout(200)
            sent = await pg.evaluate("window.__sent")
            return [e["label"] for s in sent for e in s["ev"] if e["ev"] == "click"]

        c = await clicks(lambda: pg.click("#b"))
        say(c == ["Open the run"], f"C1 a button: {c}")

        async def choose():
            await pg.click("#s")
            await pg.keyboard.press("Escape")
            await pg.select_option("#s", "s089")
        c = await clicks(choose)
        chose = [x for x in c if x.startswith("chose “s089 · long-cable-compare-3 · 2026-12-15” in Choose one session")]
        opened = [x for x in c if not x.startswith("chose ")]   # the click that opened the list (its name: its own text when short, else its hover text)
        say(len(chose) == 1 and len(opened) == (1 if OLD else 0) and len(c) == len(chose) + len(opened),
            f"C2 the page's session list (a select with hover text, no label), opened and a choice made: {c}")

        async def look():
            await pg.click("#s")
            await pg.keyboard.press("Escape")
        c = await clicks(look)
        say(len(c) == (1 if OLD else 0), f"C3 the list opened, no choice: {c}")

        c = await clicks(lambda: pg.click("text=no rival"))
        say(c == ["ticked “no rival”"], f"C4 a tick box by its label: {c}")

        c = await clicks(lambda: pg.dblclick("#b"))
        say(c == ["Open the run"], f"C5 a double click: {c}")

        c = await clicks(lambda: pg.click("#x"))
        say(c == [], f"C6 a text box: {c}")
        await b.close()


asyncio.run(main())
print("FAILED:" if FAILED else "ALL PASS", *FAILED, sep="\n  " if FAILED else "")
sys.exit(1 if FAILED else 0)
