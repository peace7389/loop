"""The change-fixed mode off (2026-12-11): the parts of a session's page that the change touches and checks/no_rival/same_page.py does not dump,
for every stored session, as hashes (the HTML is never printed), in same_page.py's format, so that its compare reads them:
    python3 -I same_more.py PORT OUT.json SID [SID ...]       the page served on 127.0.0.1:PORT (a scratch server: control.py of one tree)
    python3 -I ../no_rival/same_page.py compare OLD.json NEW.json
The parts: each simulation's panel (its head, its settings and measures, the picture of an RDMA network at it) and its words on the board, each
experiment's panel and its box, the final report (its card, the page's section, the answer's box, each claim's button and box), the brief's card,
blocks 2 to 7 of the setting and their folded lines, the walk's line of the setting, each design's name box and words, the tiles of the last
experiment, the simulation at the recommended settings. A drawing that throws is recorded with its error.
Run with Playwright: LD_LIBRARY_PATH=~/research/tools/chromelibs/lib ~/research/tools/pw/bin/python3 -I same_more.py ..."""
import hashlib, json, sys

PARTS = r"""() => { const M = EV.M, out = {}, put = (k, f) => { try { out[k] = String(f()); } catch (e) { out[k] = 'ERROR ' + e.message; } };
  for (const s of M.sims) { put('sim ' + s.id, () => EV.simPanel(s.id)); if (EV.isRdma(M.brief)) put('pic ' + s.id, () => EV.rdmaPic(M.brief, s)); }
  for (const x of M.exps) { put('exp ' + x.id, () => EV.expPanel(x.id)); put('xpop ' + x.id, () => EV.expPop(x.id));
    for (const r of x.runs || []) put('name ' + x.id + ':' + r.label, () => EV.namePop(x.id + ':' + r.label)); }
  for (const T of M.tests) for (const l of T.labels || []) put('says ' + T.id + ':' + l, () => EV.simSays(T, l));
  put('board', () => EV.viewMap ? EV.viewMap() : '');
  put('boardsays', () => JSON.stringify(Object.keys(EV.OBJ_SAYS).filter(k => /\|board$/.test(k)).sort().map(k => [k, EV.OBJ_SAYS[k]])));
  put('report', () => EV.reportBody()); put('proposes', () => EV.proposesCard()); put('answer', () => EV.answerPop()); put('brief', () => EV.briefCard());
  for (const c of M.claims) { put('claim ' + c.n, () => EV.claimBtn(c)); put('cpop ' + c.n, () => EV.claimPop(c.n)); }
  const c = EV.setCtx(); put('who', () => EV.setWho(c)); put('lists', () => EV.setLists(c)); put('runs', () => EV.setRuns(c)); put('walk', () => EV.walkSay('s-system'));
  for (const k of ['who', 'aim', 'told', 'limits', 'kept', 'runs']) put('line ' + k, () => EV.setLine(k, c));
  if (EV.isRdma(M.brief)) put('pic0', () => EV.rdmaPic(M.brief, null));
  put('tiles', () => JSON.stringify(EV.tilePlanDone())); put('best', () => { M._best = undefined; const d = EV.bestData(M); return d && d.rec ? d.rec.s.id : 'none'; });
  return out; }"""


def main():
    from playwright.sync_api import sync_playwright
    port, dst, sids = sys.argv[1], sys.argv[2], sys.argv[3:]
    assert port != "8600", "a scratch copy only"
    got, errs = {}, []
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1500, "height": 1000})
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        for sid in sids:
            pg.goto(f"http://127.0.0.1:{port}/viewer/index.html?session={sid}")
            pg.wait_for_function("(s) => typeof EV !== 'undefined' && EV.M && EV.M.id === s && (!EV.isRdma(EV.M.brief) || (EV.RDMA && EV.RDMA.marks))", arg=sid, timeout=90000)
            # what the parts fetch once (the runs' summaries, the chart library) is fetched first, so that both trees draw them in the same state
            pg.evaluate("() => { EV.M.sims.forEach(s => { if (EV.rdmaSigns) EV.rdmaSigns(s); }); EV.chartJs(); }")
            pg.wait_for_function("() => Object.values(EV.rdmaChk || {}).every(v => v !== 'loading') && EV.cj !== 'loading'", timeout=90000)
            pg.wait_for_timeout(300)
            got[sid] = pg.evaluate(PARTS)
        b.close()
    h = {sid: {k: hashlib.sha256(v.encode()).hexdigest()[:20] + (" ERROR" if v.startswith("ERROR ") else "") for k, v in parts.items()} for sid, parts in got.items()}
    open(dst, "w").write(json.dumps({"parts": h, "page_errors": errs}, indent=0, sort_keys=True))
    print(f"{len(h)} sessions, {sum(len(v) for v in h.values())} parts, {sum(1 for v in h.values() for x in v.values() if x.endswith('ERROR'))} drawings that threw; page errors: {errs or 'none'}")


main()
