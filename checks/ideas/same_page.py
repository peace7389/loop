"""(--ideas on, 2026-12-12: also the report pane, EV.reportBody, and the report card, EV.proposesCard, with the server's port written PORT: its share line names it.) Proof 9.2 of the no-rival plan: the page of every stored session, the same before and after (and 9.4: the page of a no-rival session).
    python3 -I same_page.py dump PORT OUT.json SID [SID ...]     the page served on 127.0.0.1:PORT (a scratch server: control.py of one tree)
    python3 -I same_page.py compare OLD.json NEW.json            what differs between two dumps
    python3 -I same_page.py words PORT SID [SID ...]             the no-rival session's page: phrases that must not be on it
dump: for each session, the HTML the page draws for every turn's record (EV.logCard), every test pane (EV.testPanel), its notebook card
(EV.nbCard) and its picture (EV.flowSvg), every hypothesis card (EV.hypCard) and its chain (EV.chainCard), the research card, the setting
card (EV.settingCard), the turn-by-turn table (EV.turnsFold) and the steps of the session flow, each as a hash (the HTML is never printed). A drawing that
throws is recorded with its error. compare: how many parts are the same, and which differ. words: every part, searched for the phrases
that would be false in a session without rivals, and for "undefined".
It needs Playwright and the libraries of headless Chromium, as ~/research/tools/evidence_checks/ev.sh sets them: run it as
    LD_LIBRARY_PATH=~/research/tools/chromelibs/lib ~/research/tools/pw/bin/python3 -I same_page.py ...
(compare needs neither)."""
import hashlib, json, sys

PARTS = """() => { const M = EV.M, out = {}, put = (k, f) => { try { out[k] = String(f()); } catch (e) { out[k] = 'ERROR ' + e.message; } };
  for (const t of M.turns) put('log ' + t.n, () => EV.logCard(t.n));
  for (const T of M.tests) { put('test ' + T.id, () => EV.testPanel(T.id)); put('nb ' + T.id, () => EV.nbCard(T)); put('flow ' + T.id, () => EV.flowSvg(T, 900)); }
  for (const h of M.hyps) { put('hyp ' + h.id, () => EV.hypCard(h.id)); put('chain ' + h.id, () => EV.chainCard(h)); }
  put('research', () => EV.researchCard());
  put('setting', () => EV.settingCard());
  put('turns', () => EV.turnsFold());
  put('steps', () => JSON.stringify(M.steps.map(s => [s.turn, s.lane, s.kind, s.label])));
  put('report pane', () => M.report ? EV.reportBody() : 'none'); put('report card', () => EV.proposesCard().split(location.port).join('PORT'));
  return out; }"""
FALSE = ("its rival:", "recorded before decision rules named a rival", "undefined", "ruled by the supervisor", "the supervisor rules:", "judged by the AI",
         "Correct pass", "Correct fail", "competes with the guess", "under the rival", "fits the result", "does not fit the result")


def pages(port, sids):
    from playwright.sync_api import sync_playwright
    out, errs = {}, []
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1500, "height": 1000})
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        for sid in sids:
            pg.goto(f"http://127.0.0.1:{port}/viewer/index.html?session={sid}")
            pg.wait_for_function("(s) => typeof EV !== 'undefined' && EV.M && EV.M.id === s", arg=sid, timeout=90000)
            out[sid] = pg.evaluate(PARTS)
        b.close()
    return out, errs


def main():
    mode = sys.argv[1]
    if mode == "dump":
        port, dst, sids = sys.argv[2], sys.argv[3], sys.argv[4:]
        got, errs = pages(port, sids)
        h = {sid: {k: hashlib.sha256(v.encode()).hexdigest()[:20] + (" ERROR" if v.startswith("ERROR ") else "") for k, v in parts.items()} for sid, parts in got.items()}
        open(dst, "w").write(json.dumps({"parts": h, "page_errors": errs}, indent=0, sort_keys=True))
        print(f"{len(h)} sessions, {sum(len(v) for v in h.values())} parts, {sum(1 for v in h.values() for x in v.values() if x.endswith('ERROR'))} drawings that threw; page errors: {errs or 'none'}")
    elif mode == "compare":
        a, b = (json.load(open(x)) for x in sys.argv[2:4])
        same = diff = 0
        out = []
        kinds = {}
        for sid in sorted(set(a["parts"]) | set(b["parts"])):
            pa, pb = a["parts"].get(sid, {}), b["parts"].get(sid, {})
            for k in sorted(set(pa) | set(pb)):
                kind = k.split(" ")[0]
                kinds.setdefault(kind, [0, 0])
                if pa.get(k) == pb.get(k):
                    same += 1
                    kinds[kind][0] += 1
                else:
                    diff += 1
                    kinds[kind][1] += 1
                    out.append(f"  {sid} {k}: {'missing in OLD' if k not in pa else 'missing in NEW' if k not in pb else 'different'}")
        print(f"sessions {len(set(a['parts']) | set(b['parts']))}; parts the same: {same}; different: {diff}; by kind (same, different): {kinds}")
        print(f"page errors: OLD {a['page_errors'] or 'none'}; NEW {b['page_errors'] or 'none'}")
        print("\n".join(out[:60]))
        sys.exit(1 if diff else 0)
    elif mode == "words":
        port, sids = sys.argv[2], sys.argv[3:]
        got, errs = pages(port, sids)
        bad = [(sid, k, w) for sid, parts in got.items() for k, v in parts.items() for w in FALSE + ("ERROR ",) if w in v]
        n = sum(len(p) for p in got.values())
        print(f"{len(got)} sessions, {n} parts searched for {len(FALSE)} phrases; found: {len(bad)}; page errors: {errs or 'none'}")
        for sid, k, w in bad:
            print(f"  {sid} {k}: {w!r}")
        harness = [(sid, k) for sid, parts in got.items() for k, v in parts.items() if "ruled by the harness from its checks" in v or "How the harness ruled, from its checks" in v or "the harness rules from the checks" in v]
        print(f"parts that say the harness ruled from its checks: {len(harness)} ({', '.join(sorted({k.split(' ')[0] for _, k in harness}))})")
        sys.exit(1 if bad or errs else 0)


main()
