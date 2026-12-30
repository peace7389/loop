"""The page with two sessions at a time (build 2, 2026-12-30), on a scratch copy served from this branch (EV_PORT): the set-up page's Start
button and its notice, the bar's running buttons and the foot, with the server's answer to /api/status changed on its way to the page:
  none   nothing runs (most_at_once 2): Start on, no notice
  one    one runs (most_at_once 2): Start on, no notice; one running button
  two    two run (most_at_once 2): Start off; the notice names both and says two run at a time, on the button and under it; two running buttons
  old    main's answer (one_at_a_time true, no most_at_once), one runs: the notice exactly as before ("One session runs at a time")
The foot says "two sessions run at a time" with most_at_once 2 and "one session runs at a time" with main's answer. No script error.
    LD_LIBRARY_PATH=~/research/tools/chromelibs/lib EV_PORT=8613 ~/research/tools/pw/bin/python -I check_wait_notice.py"""
import json, os, sys
from playwright.sync_api import sync_playwright

PORT = os.environ.get("EV_PORT", "8613")
BASE = f"http://127.0.0.1:{PORT}/viewer/index.html"
A, B = "s006", "s014"
FAILED = []
T = "el => (el ? el.textContent.replace(/\\s+/g, ' ').trim() : null)"


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:70])


STATES = {"none": ([], 2), "one": ([A], 2), "two": ([A, B], 2), "old": ([A], None)}


def look(b, name):
    run, most = STATES[name]
    ctx = b.new_context(viewport={"width": 1440, "height": 1000})
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))

    def change(route):
        resp = route.fetch()
        d = resp.json()
        rows = d["sessions"] if isinstance(d, dict) else d
        for x in rows:
            if x["id"] in run:
                x.update(running=True, by="a colleague")
        if isinstance(d, dict):
            d["running_now"] = [{"id": i, "by": "a colleague"} for i in run]
            d["one_at_a_time"] = most is None
            d.pop("most_at_once", None)
            if most is not None:
                d["most_at_once"] = most
        route.fulfill(response=resp, body=json.dumps(d), headers={**resp.headers, "content-type": "application/json"})

    pg.route("**/api/status*", change)
    pg.route("**/api/sessions*", change)
    pg.goto(f"{BASE}?tab=new")
    pg.wait_for_selector("#new-setup #be-start", timeout=60000)
    pg.wait_for_function("() => document.querySelector('#be-pic svg.sy')", timeout=60000)
    pg.wait_for_timeout(900)
    r = pg.evaluate(f"() => {{ const t = {T}, s = document.getElementById('be-start'); return {{ off: s.disabled, title: s.title, wait: t(document.getElementById('be-wait')),"
                    f" foot: t(document.getElementById('ev-share')), pills: [...document.querySelectorAll('#ev .ev-nav [data-running]')].map(x => x.dataset.running) }}; }}")
    ctx.close()
    return r, errs


with sync_playwright() as p:
    b = p.chromium.launch()
    r, e = look(b, "none")
    say(not r["off"] and r["wait"] is None and not r["pills"] and not e, "nothing runs: Start on, no notice, no running button")
    say(r["foot"] and "two sessions run at a time" in r["foot"], f"the foot with most_at_once 2: “…{(r['foot'] or '')[-45:]}”")
    r, e = look(b, "one")
    say(not r["off"] and r["wait"] is None and r["pills"] == [A] and not e, f"one runs ({A}): Start still on, no notice, one running button")
    r, e = look(b, "two")
    say(r["off"] and r["wait"] and A in r["wait"] and B in r["wait"] and "Two sessions run at a time" in r["wait"] and r["title"] == r["wait"] and not e,
        f"two run: Start off; the notice on the button and under it: “{r['wait']}”")
    say(sorted(r["pills"]) == sorted([A, B]), f"two running buttons in the bar ({r['pills']})")
    r, e = look(b, "old")
    say(r["off"] and r["wait"] and "One session runs at a time" in r["wait"] and r["title"] == r["wait"] and not e,
        f"main's answer, one runs: the notice as before: “{r['wait']}”")
    say(r["foot"] and "one session runs at a time" in r["foot"], "the foot with main's answer: one session runs at a time")
    b.close()
print("RESULT:", "PASS" if not FAILED else f"FAIL {FAILED}")
sys.exit(1 if FAILED else 0)
