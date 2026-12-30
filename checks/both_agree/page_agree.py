"""The page with --both-agree on (build 3 of 2026-12-30), on a scratch copy holding two sessions replayed by checks/after_s116/crash_replay.py
(test_both_agree.py's s199_no3: the report held back twice, then accepted, not agreed; and s212_default: both agreed):
  P1  the head: how it ended, with "both agreed" or "not agreed" beside it, and why in its hover box
  P2  turn by turn: the supervisor's two answers (still_missing, agreement) in its column, in plain words
  P3  the live view (the session played back as running, as evidence_checks/ev_live.py does): the harness names still_missing or agree_to_end in
      now.json: the banner says what the supervisor is asked, the turn's track has that step on, the step before it done
No drafts are in the copy; nothing is sent.
    page_agree.py URL      (the scratch copy's page, e.g. http://127.0.0.1:8616/viewer/index.html)"""
import asyncio, json, sys, time, email.utils
from pathlib import Path
from playwright.async_api import async_playwright
BASE, bad = sys.argv[1], []
ROOT = Path(sys.argv[2]) if len(sys.argv) > 2 else None   # the scratch copy's project folder (its sessions are read for the playback)
def say(ok, text): print(("  ok   " if ok else "  FAIL ") + text); bad.append(text) if not ok else None


async def open_page(b, sid, store=None):
    ctx = await b.new_context(viewport={"width": 1500, "height": 1000})
    await ctx.add_init_script("try { const s = %s; for (const k in s) localStorage.setItem(k, s[k]); } catch (e) {}" % json.dumps({"ev-read": "1", "ev-find": "1", "ev-turns": "1", **(store or {})}))
    pg = await ctx.new_page(); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e)[:200]))
    return ctx, pg


async def load(pg, sid):
    await pg.goto(f"{BASE}?session={sid}&page=full")
    await pg.wait_for_function("(s) => typeof EV !== 'undefined' && EV.M && EV.M.id === s && document.getElementById('ev-head')", arg=sid, timeout=60000)
    await pg.wait_for_timeout(800)


HEAD = """() => { const h = document.getElementById('ev-head'); const sp = [...h.querySelectorAll('span[title]')].find(x => /agreed$/.test(x.textContent.trim()));
  return { text: h.innerText.replace(/\\s+/g, ' '), mark: sp ? sp.textContent.trim() : null, title: sp ? sp.title : null }; }"""
TURNS = """(ids) => { const out = {}; for (const id of ids) { const it = document.querySelector(`#s-turns .tn-item[data-rid="${id}"]`); if (!it) { out[id] = null; continue; }
  const t = el => (el ? el.innerText.replace(/\\s+/g, ' ').trim() : ''); out[id] = { col: it.closest('.tn-box').dataset.by, what: t(it.querySelector('b')), says: t(it.querySelector('.tn-says')), ground: t(it.querySelector('.tn-ground')) }; }
  return out; }"""
LIVE = """() => { const bar = document.getElementById('live-bar'), t = el => (el ? el.innerText.replace(/\\s+/g, ' ').trim() : null);
  return { phase: bar ? bar.dataset.phase : null, say: t(document.getElementById('live-say')), steps: [...document.querySelectorAll('.lv-track li.lv-st')].map(li => [li.dataset.key, li.className.replace('lv-st', '').replace('lv-go', '').trim(), li.dataset.by]) }; }"""


async def play(pg, sid, k, now):
    """sid as running, its ledger cut after k lines, now.json as given (evidence_checks/ev_live.py's play(), shortened)."""
    lines = [x for x in (ROOT / "sessions" / sid / "ledger.jsonl").read_text().splitlines() if x.strip()]
    meta = json.loads((ROOT / "sessions" / sid / "session.json").read_text())
    body = "".join(x + "\n" for x in lines[:k])
    async def status(route):
        r = await route.fetch(); st = await r.json()
        for x in st["sessions"]:
            if x["id"] == sid: x.update(running=True, stoppable=False, records=k, how=None)
        await route.fulfill(status=200, content_type="application/json", body=json.dumps(st))
    async def ledger(route):
        t = time.time()
        await route.fulfill(status=200, body=body, headers={"Content-Type": "application/octet-stream", "Date": email.utils.formatdate(t, usegmt=True), "Last-Modified": email.utils.formatdate(t - 5, usegmt=True), "Content-Length": str(len(body.encode()))})
    async def session(route):
        await route.fulfill(status=200, content_type="application/json", body=json.dumps({k2: v for k2, v in meta.items() if k2 not in ("ended", "how", "report", "left_open", "without_verdict", "turns", "simulations", "calls", "cut_off", "agreement", "agreement_why", "reports_held_back")}))
    async def nowjson(route):
        await route.fulfill(status=200, content_type="application/json", body=json.dumps(now))
    async def missing(route):
        await route.fulfill(status=404, body="")
    await pg.route("**/api/status*", status); await pg.route(f"**/sessions/{sid}/ledger.jsonl*", ledger); await pg.route(f"**/sessions/{sid}/session.json*", session)
    await pg.route(f"**/sessions/{sid}/report.json*", missing); await pg.route(f"**/sessions/{sid}/now.json*", nowjson)
    return lines


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        print("P1 the head: how it ended")
        for sid, mark, why in (("s199", "not agreed", "The session ended without the supervisor’s agreement: it said no after the report had been held back 2 times"),
                               ("s212", "both agreed", "The supervisor agreed to end with the final report")):
            ctx, pg = await open_page(b, sid); await load(pg, sid)
            h = await pg.evaluate(HEAD)
            say(h["mark"] == mark and (h["title"] or "").startswith(why), f"{sid}: “How it ended” … · {h['mark']} (hover: {(h['title'] or '')[:110]})")
            print("P2 turn by turn" if sid == "s199" else "", end="\n" if sid == "s199" else "")
            ids = ["SM1", "AG1", "AG2", "AG3"] if sid == "s199" else ["SM1", "AG1"]
            got = await pg.evaluate(TURNS, ids)
            for i in ids:
                g = got.get(i)
                print(f"       {sid} {i}: {json.dumps(g, ensure_ascii=False)[:300]}")
            want = {"s199": {"SM1": ("what is still missing, asked once (3 of 12 simulations left)", "nothing, in the supervisor’s view"),
                             "AG1": ("agrees to end with the final report?", "no: the report is held back (1 of at most 2 times)"),
                             "AG2": ("agrees to end with the final report?", "no: the report is held back (2 of at most 2 times)"),
                             "AG3": ("agrees to end with the final report?", "the report is accepted, not agreed")},
                    "s212": {"SM1": ("what is still missing, asked once (3 of 12 simulations left)", "nothing, in the supervisor’s view"),
                             "AG1": ("agrees to end with the final report?", "yes: the report is accepted, both agreed")}}[sid]
            say(all(got.get(i) and got[i]["col"] == "supervisor" and got[i]["what"] == w and got[i]["says"] == s for i, (w, s) in want.items()),
                f"{sid}: {', '.join(want)} in the supervisor's column, in plain words")
            if sid == "s199":
                say("F2 is still open" in got["AG1"]["ground"] and "held back 2 times" in got["AG3"]["ground"], "s199: a no's list and the accepted report's why under them")
            say(not pg.errs, f"{sid}: script errors: {pg.errs[:3] or 'none'}"); await ctx.close()
        print("P3 the live view")
        L = [json.loads(x) for x in (ROOT / "sessions/s199/ledger.jsonl").read_text().splitlines() if x.strip()]
        sm = next(i for i, r in enumerate(L) if r["type"] == "still_missing"); ag = next(i for i, r in enumerate(L) if r["type"] == "agreement")
        for k, step, turn, on, before, sentence in ((sm, "still_missing", L[sm]["turn"], "still_missing", None, "the supervisor says what is still missing, from the harness’s lists"),
                                                     (ag, "agree_to_end", L[ag]["turn"], "agree_to_end", "reply", "the supervisor is asked whether it agrees to end with the researcher’s final report")):
            ctx, pg = await open_page(b, "s199")
            await play(pg, "s199", k, {"turn": turn, "step": step, "about": None, "at": time.time()})
            await load(pg, "s199")
            await pg.wait_for_function("() => document.getElementById('live-bar')", timeout=30000); await pg.wait_for_timeout(2500)
            got = await pg.evaluate(LIVE)
            st = {key: cls for key, cls, _by in got["steps"]}
            say(got["phase"] == step and sentence in (got["say"] or "") and st.get(on) == "on" and (before is None or st.get(before) == "done")
                and all(by == "supervisor" for key, _c, by in got["steps"] if key == on),
                f"turn {turn}, now.json “{step}”: the banner: “{(got['say'] or '')[:150]}”; the track {got['steps']}")
            say(not pg.errs, f"{step}: script errors: {pg.errs[:3] or 'none'}"); await ctx.close()
        await b.close()
    print("RESULT: " + ("PASS" if not bad else "FAIL " + bad[0][:80]))
asyncio.run(main())
