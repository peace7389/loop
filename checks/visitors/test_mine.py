"""The visitor dashboard's "this is me" (2026-12-16, the operator, of their own phone and laptop through the public link: "I dont need to
check this two"), in headless Chromium against a scratch server (never the live one: it writes that server's checks/visitors_mine.json).
    LD_LIBRARY_PATH=~/research/tools/chromelibs/lib ~/research/tools/pw/bin/python -I test_mine.py http://127.0.0.1:PORT OUT_DIR
Start with no browser marked (an empty or missing visitors_mine.json); the test leaves none marked.
T1  each browser's row in the Visitors table has "🙋 me"; a person's row (account, personal link) has none
T2  "🙋 me" on the first browser row: it leaves the table, the visits and the log; the totals drop; a note says so with "undo"; the row
    did not open; the card did not move on the screen; the "include my own visits" label counts the marked browser
T3  "undo": the row is back, nothing marked
T4  marked again, then "include my own visits": the row is back with "🙋 you" and "not me", and its visits carry "🙋 you"
T5  "not me": nothing marked; no page error throughout"""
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


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await (await b.new_context(viewport={"width": 1440, "height": 1000})).new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        await pg.goto(BASE + "/viewer/visitors.html?days=all")
        await pg.wait_for_selector("#people table", timeout=60000)

        async def settle():
            await pg.wait_for_function("!document.getElementById('main').classList.contains('busy')", timeout=60000)
            await pg.wait_for_timeout(300)

        d = await pg.evaluate("S.data")
        say(d["marked_mine"] == 0, f"start: {d['marked_mine']} marked")
        rows = pg.locator("#people tbody tr.row")
        n = await rows.count()
        people = [x for x in d["people"]][:n]
        mebtn = [await rows.nth(i).locator("button", has_text="🙋 me").count() for i in range(n)]
        persons = [i for i, x in enumerate(await pg.evaluate("S.data.people.map((p) => p.key)")) if i < n and x.startswith("person|")]
        say(all(mebtn[i] == 0 for i in persons) and sum(mebtn) == n - len(persons) > 0, f"T1 {sum(mebtn)} of {n} rows have 🙋 me; person rows {len(persons)}, with it {sum(mebtn[i] for i in persons)}")

        row = pg.locator("#people tbody tr.row", has=pg.locator("button", has_text="🙋 me")).first
        name = await row.locator("td").first.locator("span").first.inner_text()
        key = await pg.evaluate(f"S.data.people.find((p) => p.visitor === {name!r} && !p.key.startsWith('person|')).key")
        t0 = d["totals"]
        await pg.locator("#people").scroll_into_view_if_needed()
        top0 = await pg.evaluate("document.getElementById('people').getBoundingClientRect().top")
        label_me = await row.locator("button", has_text="🙋 me").get_attribute("aria-label")   # the button's own name: two rows may show the same address
        await row.locator("button", has_text="🙋 me").click()
        await pg.wait_for_selector("#people [role=status]", timeout=60000)
        await settle()
        d = await pg.evaluate("S.data")
        top1 = await pg.evaluate("document.getElementById('people').getBoundingClientRect().top")
        note = await pg.locator("#people [role=status]").inner_text()
        label = await pg.locator("label:has(#me)").inner_text()
        gone = not any(x["key"] == key for x in d["people"]) and not any(x["key"] == key for x in d["visits"]) and not any(x["key"] == key for x in d["log"])
        say(gone and d["totals"]["visitors"] == t0["visitors"] - 1 and d["marked_mine"] == 1 and "undo" in note and "1 browser marked" in label
            and await pg.locator("#people tr.detail").count() == 0 and abs(top1 - top0) < 1,
            f"T2 {name} marked: gone {gone}; visitors {t0['visitors']} -> {d['totals']['visitors']}; note {note[:60]!r}; label {label!r}; card moved {top1 - top0:.0f} px")
        await pg.locator("#people [role=status]").screenshot(path=str(OUT / "mine_note.png"))

        await pg.locator("#people [role=status] button", has_text="undo").click()
        await pg.wait_for_function("S.data && S.data.marked_mine === 0", timeout=60000)
        await settle()
        d = await pg.evaluate("S.data")
        say(any(x["key"] == key for x in d["people"]) and d["totals"]["visitors"] == t0["visitors"], f"T3 undo: back {any(x['key'] == key for x in d['people'])}, visitors {d['totals']['visitors']}")

        await pg.locator(f"#people tbody tr.row button[aria-label={json.dumps(label_me)}]").click()   # (2026-12-16: by the shown name, a browser and an address-only visitor with that same address were both found)
        await pg.wait_for_function("S.data && S.data.marked_mine === 1", timeout=60000)
        await pg.locator("#me").check()
        await pg.wait_for_function("S.data && S.data.include_me", timeout=60000)
        await settle()
        mine = pg.locator("#people tbody tr.row", has=pg.locator("span.chip", has_text="🙋 you"))
        nv = await pg.evaluate(f"S.data.visits.filter((v) => v.key === {key!r}).length")
        chips = await pg.locator("#visits span.chip", has_text="🙋 you").count()
        say(await mine.count() == 1 and await mine.locator("button", has_text="not me").count() == 1 and chips == min(nv, chips) and chips > 0,
            f"T4 included: rows with 🙋 you {await mine.count()}, not me {await mine.locator('button', has_text='not me').count()}; visits with 🙋 you {chips} of {nv}")
        await mine.screenshot(path=str(OUT / "mine_row.png"))

        await mine.locator("button", has_text="not me").click()
        await pg.wait_for_function("S.data && S.data.marked_mine === 0", timeout=60000)
        await settle()
        say(await pg.locator("#people span.chip", has_text="🙋 you").count() == 0 and not errors, f"T5 not me: none marked; page errors {errors or 'none'}")
        await b.close()


asyncio.run(main())
print("ALL PASS" if not FAILED else f"FAILED: {FAILED}")
sys.exit(1 if FAILED else 0)
