"""The visitor dashboard's map (2026-12-15, the operator: "a map showing where visitors come from"; "when I click a point it should show
relevant visitor information"), in headless Chromium against a scratch server (never the live one: its own log would get the test's visits).
    LD_LIBRARY_PATH=~/research/tools/chromelibs/lib ~/research/tools/pw/bin/python -I test_map.py http://127.0.0.1:PORT OUT_DIR
M1  the map draws: the outline, one point per place the server gives, no page error, no request to any other site
M2  hover on the largest point: a hover box with the place, its visitors and visits
M3  click it: the panel beside the map names the place and lists each of its visitors (network, device, visits from there); the point is
    ringed; the page did not scroll
M4  a visitor's "their visits from here, step by step" opens their visits in the panel
M5  "only this place": the whole page is focused on the place (the focus bar says so, the totals are the place's), the panel stays
M6  + zooms in (points keep their pixel size), "every point" goes back; a drag moves the map and picks nothing
M7  dark mode: the map and the panel draw, screenshot"""
import asyncio, json, sys
from pathlib import Path
from playwright.async_api import async_playwright

BASE, OUT = sys.argv[1].rstrip("/"), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
FAILED = []


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:70])


async def run(dark):
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 1440, "height": 1000}, color_scheme="dark" if dark else "light")
        pg = await ctx.new_page()
        errors, outside = [], []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("request", lambda r: outside.append(r.url) if not r.url.startswith(BASE) and not r.url.startswith("data:") else None)
        await pg.goto(BASE + "/viewer/visitors.html?days=all")
        await pg.wait_for_selector("#map svg .hitpt", timeout=30000)
        d = await pg.evaluate("S.data")
        n = await pg.locator("#map .hitpt").count()
        if dark:
            await pg.locator("#mapcard").screenshot(path=str(OUT / "map_dark_world.png"))
        else:
            await pg.locator("#mapcard").screenshot(path=str(OUT / "map_world.png"))
            say(n == len(d["places"]) and await pg.locator("#map path.land").count() == 1 and not errors and not outside,
                f"M1 the map: {n} points for {len(d['places'])} places; page errors {errors or 'none'}; other sites asked: {outside or 'none'}")
        big = max(d["places"], key=lambda x: (x["visitors"], x["name"]))
        hit = pg.locator(f'#map .hitpt[aria-label^="{big["name"]}"]').first
        box = await hit.bounding_box()
        cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        await pg.mouse.move(cx, cy)
        await pg.wait_for_timeout(200)
        tip = await pg.locator("#tip").inner_text()
        if not dark:
            say(big["name"] in tip and f"{big['visitors']} visitor" in tip and "visit" in tip, f"M2 hover on {big['name']}: {tip!r}")
        y0 = await pg.evaluate("scrollY")
        await pg.mouse.click(cx, cy)
        await pg.wait_for_timeout(300)
        side = await pg.locator("#mapside").inner_text()
        persons = await pg.locator("#mapside .person").count()
        ring = await pg.locator("#map circle.ring").count()
        if not dark:
            say(big["name"] in side and persons == min(len(big["people"]), 60) and ring == 1 and await pg.evaluate("scrollY") == y0
                and all(w["visitor"] in side for w in big["people"][:5]) and "from here" in side,
                f"M3 clicked: the panel names {big['name']} and lists {persons} visitors ({big['visitors']} there); ringed {ring}; scrolled {await pg.evaluate('scrollY') - y0} px")
            await pg.locator("#mapcard").screenshot(path=str(OUT / "map_picked.png"))
            w0 = big["people"][0]
            tog = pg.locator("#mapside .person").first.locator("button.open")
            await tog.click()
            await pg.wait_for_timeout(300)
            j = await pg.locator("#mapside .journey").count()
            say(j == min(len([i for i in w0["visit_ids"] if any(v["id"] == i for v in d["visits"])]), 10) and j > 0, f"M4 {w0['visitor']}'s visits from here, step by step: {j} shown")
            await pg.locator("#mapcard").screenshot(path=str(OUT / "map_visits.png"))
            await pg.locator("#mapside button", has_text="only this place").click()
            await pg.wait_for_function(f"S.data && S.data.focus.length === 1", timeout=30000)
            await pg.wait_for_timeout(500)
            bar = await pg.locator("#focusbar").inner_text()
            d2 = await pg.evaluate("S.data")
            side2 = await pg.locator("#mapside").inner_text()
            say(big["name"] in bar and d2["totals"]["visitors"] == big["visitors"] and len(d2["places"]) == 1 and big["name"] in side2,
                f"M5 only this place: focus bar {bar.splitlines()[0:2]}, visitors {d2['totals']['visitors']}, places {len(d2['places'])}, panel kept")
            await pg.goto(BASE + "/viewer/visitors.html?days=all")
            await pg.wait_for_selector("#map svg .hitpt", timeout=30000)
            sizes = "Object.fromEntries([...document.querySelectorAll('#map circle.pt')].map((c) => [c.dataset.place, c.getBoundingClientRect().width]))"
            r0 = await pg.evaluate(sizes)
            await pg.locator("#zin").click()
            await pg.wait_for_timeout(200)
            z = await pg.evaluate("S.map.z")
            r1 = await pg.evaluate(sizes)
            both = sorted(set(r0) & set(r1))
            same = bool(both) and all(abs(r0[k] - r1[k]) < 0.6 for k in both)
            await pg.locator("#zfit").click()
            await pg.wait_for_timeout(200)
            z2 = await pg.evaluate("S.map.z")
            mb = await pg.locator("#map svg").bounding_box()
            t0 = await pg.evaluate("[S.map.tx, S.map.ty]")
            await pg.mouse.move(mb["x"] + 40, mb["y"] + mb["height"] - 30)
            await pg.mouse.down()
            await pg.mouse.move(mb["x"] + 140, mb["y"] + mb["height"] - 60, steps=8)
            await pg.mouse.up()
            await pg.wait_for_timeout(200)
            t1 = await pg.evaluate("[S.map.tx, S.map.ty]")
            say(z > z2 and same and t1 != t0 and await pg.evaluate("S.map.place") is None,
                f"M6 zoom {z2:.2f} -> {z:.2f} and back; {len(both)} points on screen at both zooms keep their size in px; drag moved {t0} -> {[round(x) for x in t1]}, picked nothing")
        else:
            await pg.locator("#mapcard").screenshot(path=str(OUT / "map_dark_picked.png"))
            say(big["name"] in side and persons > 0 and not errors, f"M7 dark: the panel names {big['name']} with {persons} visitors; page errors {errors or 'none'}")
        await b.close()


asyncio.run(run(False))
asyncio.run(run(True))
print("FAILED:" if FAILED else "ALL PASS", *FAILED, sep="\n  " if FAILED else "")
sys.exit(1 if FAILED else 0)
