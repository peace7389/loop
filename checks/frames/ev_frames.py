"""One frame per experiment (plans/2026-12-11-experiment-frames-proposal.md and the operator's decisions of 2026-12-11: "Frames: the reference is the
simulation closest to the defaults. Under each hypothesis, also name the simulations its rule compares, and mark it when they differ from the frame's
reference pair."). On a SCRATCH copy (EV_PORT; EV_ROOT: its home/project, for the ledgers), never on 8600:
    ev_frames.py s078            the page of s078, against a recount made here from its ledger and its brief:
      frames      one frame per experiment, in its turn's region: X0 to X10; X3 one frame with S5 S6 S7 S8 and the cards of H5 and H6; turn 5 two
                  frames, X4 (S9 S10) and X5 (S11 S12)
      plain       X0 "the harness's baseline · a plain look", X7 and X10 "a plain look: “its question”"; the others "tests H.."
      reference   exactly one ◎ per frame, on the simulation the recount picks (the closest to the brief's defaults, a tie to the first in the plan)
      differs     every other simulation shows each setting in which it differs from the reference, and "N settings" exactly where N >= 2
      reused      S1 S3 S9 S11 S12 S16 S17, and no other, are marked "↩ returned from .., not run again", their id with a dashed edge
      compares    every test names the simulations its rule compares (or "against a number its rule states"); the mark stands exactly where they
                  leave out the frame's reference
      board       a frame per experiment around its chips, its id under it, ◎ on the reference chip, every chip inside its frame; turn 5: X4 and X5
      pane        S11's pane: "S11 · in ▣ X5 with S12 · ◎ the reference: S12"
      boxes       the boxes of ◎, ↩, "N settings" open on hover; the legend has the frame, ◎, ↩ and the mark
      replay      at the step of X3's record its frame's head is there and its simulations are not
      width       the board and the notebook do not scroll sideways at 900 and 1,500 px (lean and full page)
      errors      no script error
    ev_frames.py all SID ...     every session named: no script error; every test card in exactly one frame (its experiment's); every simulation in
                  exactly one frame line (its experiment's); every frame with a simulation exactly one ◎, the one EV.simRef picks, also on the board;
                  every chip inside its board frame; the compare mark where and only where the rule's simulations leave out the reference; no
                  "undefined" or "NaN" in a frame; nothing scrolls sideways at 900 px. Prints the tests that carry the mark.
Run as the page checks are: LD_LIBRARY_PATH=~/research/tools/chromelibs/lib EV_PORT=8614 EV_ROOT=<scratch>/home/project ~/research/tools/pw/bin/python3 -I ev_frames.py s078"""
import os, re, sys, json
from pathlib import Path
from playwright.sync_api import sync_playwright

PORT = os.environ.get("EV_PORT", "8614")
assert PORT != "8600", "a scratch copy only"
ROOT = Path(os.environ.get("EV_ROOT", ""))
BASE = f"http://127.0.0.1:{PORT}/viewer/index.html"
FAILED = []


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:80])


NB = r"""() => { const nb = document.getElementById('s-notebook'), t = el => (el ? el.innerText.replace(/\s+/g, ' ').trim() : '');
  const frames = [...nb.querySelectorAll('.nb-frame')].map(f => ({ id: f.dataset.frame, ref: f.dataset.ref, group: f.closest('.nb-group') ? f.closest('.nb-group').dataset.group : null, head: t(f.querySelector('.nb-fh')),
    refs: f.querySelectorAll('.nb-fref').length, text: f.querySelector('.nb-fsims') ? f.querySelector('.nb-fsims').innerText : '',
    sims: [...f.querySelectorAll('.nb-fs[data-sim]')].filter(l => l.dataset.sim).map(l => ({ id: l.dataset.sim, ref: l.dataset.ref === '1', back: l.dataset.back || '', marks: l.querySelectorAll('.nb-fref').length,
      text: t(l.querySelector('.nb-fd')), n: t(l.querySelector('.nb-fn')), edge: l.querySelector('.nb-fid') ? getComputedStyle(l.querySelector('.nb-fid')).borderTopStyle : '' })),
    cards: [...f.querySelectorAll('.nb-card[data-id]')].map(c => c.dataset.id) }));
  const cards = [...nb.querySelectorAll('.nb-card[data-id]')].map(c => ({ id: c.dataset.id, frame: c.closest('.nb-frame') ? c.closest('.nb-frame').dataset.frame : null,
    uses: (u => (u ? { uses: u.dataset.uses, ref: u.dataset.ref, off: u.dataset.off, text: t(u), marks: u.querySelectorAll('.nb-uoff').length } : null))(c.querySelector('.nb-uses')) }));
  const M = EV.M, model = { tests: M.tests.filter(T => EV.seen(T.exp)).map(T => ({ id: T.id, exp: T.exp, sims: T.sims.map(s => s.id), rule: !!T.rule })), sims: M.sims.filter(s => EV.seen(s.id)).map(s => ({ id: s.id, exp: s.exp })),
    refs: Object.fromEntries(M.exps.map(x => [x.id, (EV.simRef(x) || {}).id || ''])) };
  return { frames, cards, model, legend: t(document.getElementById('nb-legend')) }; }"""
BOARD = r"""() => { const box = r => [+r.getAttribute('x'), +r.getAttribute('y'), +r.getAttribute('width'), +r.getAttribute('height')];
  return { frames: [...document.querySelectorAll('#s-lane g.sl-x')].map(g => ({ exp: g.dataset.exp, turn: g.dataset.turn, box: box(g.querySelector('rect.sl-fr')), label: (g.querySelector('text.sl-xt') || {}).textContent || '', opens: g.querySelector('[data-act=open][data-t=exp]') ? g.querySelector('[data-act=open][data-t=exp]').dataset.id : '' })),
    chips: [...document.querySelectorAll('#s-lane g.sl')].map(g => ({ sim: g.dataset.sim, exp: g.dataset.exp, turn: g.dataset.turn, ref: g.dataset.ref === '1', text: g.querySelector('text').textContent, mark: (g.querySelector('text.sl-ref') || {}).textContent || '', box: box(g.querySelector('rect.sl-frame')) })) }; }"""
WIDTH = r"""() => { const f = document.getElementById('s-find'), n = document.getElementById('s-notebook'), over = el => (el ? [...el.querySelectorAll('*')].filter(q => /(auto|scroll)/.test(getComputedStyle(q).overflowX) && q.scrollWidth > q.clientWidth + 1).length : 0);
  const svg = document.querySelector('#s-map svg'), lane = document.getElementById('s-lane'), vb = svg ? (svg.getAttribute('viewBox') || '').split(' ').map(Number) : null, bb = lane ? lane.getBBox() : null;
  return { doc: document.documentElement.scrollWidth, win: innerWidth, find: over(f), card: f ? f.scrollWidth > f.clientWidth + 1 : false, nb: over(n) + (n && n.scrollWidth > n.clientWidth + 1 ? 1 : 0),
    board: vb ? vb[2] : null, lane: bb ? [Math.round(bb.x * 10) / 10, Math.round((bb.x + bb.width) * 10) / 10] : null }; }"""
# the lean page draws a long session's board at 85 % at the least and lets its card scroll sideways (evidence_views.js, as before the frames): there the
# frames must stay inside the board's own width; the full page must not scroll sideways at all (as ev_board.py asks)
def width_ok(m, full):
    inlane = m["lane"] is None or (m["lane"][0] >= 0 and m["lane"][1] <= m["board"])
    return m["doc"] <= m["win"] and inlane and (not full or (not m["find"] and not m["card"] and not m["nb"]))


def load(pg, sid, full=True, width=1500):
    pg.set_viewport_size({"width": width, "height": 1000})
    pg.goto(f"{BASE}?{'page=full&' if full else ''}session={sid}")
    pg.wait_for_function("(s) => typeof EV !== 'undefined' && EV.M && EV.M.id === s && document.getElementById('s-find')", arg=sid, timeout=90000)
    pg.wait_for_timeout(1500)


def inside(a, b, slack=0.6):
    return a[0] >= b[0] - slack and a[1] >= b[1] - slack and a[0] + a[2] <= b[0] + b[2] + slack and a[1] + a[3] <= b[1] + b[3] + slack


def board_ok(B, refs):
    """every chip inside the frame of its experiment and turn; one ◎ per frame that holds its experiment's reference, none elsewhere; frames of two turns apart"""
    bad = []
    for c in B["chips"]:
        fs = [f for f in B["frames"] if f["exp"] == c["exp"] and f["turn"] == c["turn"]]
        if len(fs) != 1 or not inside(c["box"], fs[0]["box"]):
            bad.append(f"chip {c['sim']} outside its frame")
        if c["ref"] != (refs.get(c["exp"]) == c["sim"]) or (c["mark"] == "◎") != c["ref"] or not c["text"].startswith(c["sim"]):
            bad.append(f"chip {c['sim']}: {c['mark']} {c['text']}")
    for f in B["frames"]:
        n = sum(1 for c in B["chips"] if c["exp"] == f["exp"] and c["turn"] == f["turn"] and c["ref"])
        if n > 1 or (n == 0 and any(c["sim"] == refs.get(f["exp"]) and c["turn"] == f["turn"] for c in B["chips"])):
            bad.append(f"frame {f['exp']}: {n} ◎")
        if f["label"] != f["exp"] or f["opens"] != f["exp"]:
            bad.append(f"frame {f['exp']}: label {f['label']!r}")
    for i, f in enumerate(B["frames"]):
        for g in B["frames"][i + 1:]:
            if f["turn"] != g["turn"] and f["box"][0] < g["box"][0] + g["box"][2] and g["box"][0] < f["box"][0] + f["box"][2]:
                bad.append(f"frames {f['exp']} and {g['exp']} of two turns overlap")
    return bad


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def same(a, b):
    p, q = num(a), num(b)
    return p == q if p is not None and q is not None else str(a) == str(b)


def fmt(v):
    p = num(v)
    return str(int(p)) if p is not None and p == int(p) else str(v)


def recount(sid):
    """from the ledger and the brief: each experiment's simulations in the order of its plan, its reference, the tests' simulations"""
    led = [json.loads(l) for l in (ROOT / "sessions" / sid / "ledger.jsonl").read_text().splitlines() if l.strip()]
    led = [r for r in led if r["type"] not in ("draft", "scratch")]
    ses = json.loads((ROOT / "sessions" / sid / "session.json").read_text())
    brief = ses.get("given") if isinstance(ses.get("given"), dict) and ses["given"].get("knobs") else json.loads((ROOT / "briefs" / f"{ses['brief']}.json").read_text())
    kn = {k: v["default"] for k, v in brief["knobs"].items() if "default" in v}
    sims = [r for r in led if r["type"] == "simulation"]
    out = {}
    for x in [r for r in led if r["type"] == "experiment"]:
        labels = [q.get("label") for q in x["body"].get("runs", [])]
        own = sorted([s for s in sims if s["parent"] == x["id"]], key=lambda s: (labels.index(s["body"]["label"]) if s["body"]["label"] in labels else 10 ** 6))
        val = lambda s, k: s["body"].get("params", {}).get(k, kn.get(k))
        off = lambda s: sum(1 for k in kn if not same(val(s, k), kn[k]))
        cand = [s for s in own if s["body"].get("run_id") and not s["body"].get("error")] or own
        ref = min(cand, key=lambda s: off(s)) if cand else None   # min keeps the first of a tie: the first in the plan
        diffs = {s["id"]: [(k, val(s, k)) for k in kn if not same(val(s, k), val(ref, k))] for s in own if ref and s is not ref}
        rules = [(q.get("for"), q.get("decision_rule") or q.get("rule")) for q in x["body"].get("decision_rules") or x["body"].get("rules") or []]
        tests = [(h, [next((s["id"] for s in own if s["body"]["label"] == l), None) for l in dict.fromkeys(re.findall(r"[A-Za-z_][A-Za-z0-9_]*@([A-Za-z0-9_]+)", str(rule or "")))]) for h, rule in rules]
        out[x["id"]] = {"turn": x["turn"], "sims": [s["id"] for s in own], "ref": ref["id"] if ref else None, "back": {s["id"]: s["body"]["same_as"] for s in own if s["body"].get("same_as")},
                        "diffs": diffs, "tests": tests, "question": x["body"].get("question", ""), "kind": x["body"].get("kind")}
    return out


def one_s078(pg, sid, errs):
    R = recount(sid)
    load(pg, sid)
    d = pg.evaluate(NB)
    F = {f["id"]: f for f in d["frames"]}
    say([f["id"] for f in d["frames"]] == list(R) and all(F[x]["group"] == str(R[x]["turn"]) for x in R),
        f"{sid}: one frame per experiment, each in its turn's region: {', '.join(f['id'] + '@' + str(f['group']) for f in d['frames'])}")
    x3 = F.get("X3", {})
    say([s["id"] for s in x3.get("sims", [])] == ["S5", "S6", "S7", "S8"] and [c.split(".")[1] for c in x3.get("cards", [])] == ["H5", "H6"],
        f"{sid}: X3 is one frame with {' '.join(s['id'] for s in x3.get('sims', []))} and the cards of {', '.join(x3.get('cards', []))}")
    t5 = [f for f in d["frames"] if f["group"] == "5"]
    say([(f["id"], [s["id"] for s in f["sims"]]) for f in t5] == [("X4", ["S9", "S10"]), ("X5", ["S11", "S12"])],
        f"{sid}: turn 5 has two frames: {'; '.join(f['id'] + ': ' + ' '.join(s['id'] for s in f['sims']) for f in t5)}")
    plain = {x: F[x]["head"] for x in ("X0", "X7", "X10") if x in F}
    say("the harness’s baseline · a plain look" in plain.get("X0", "") and all(f"a plain look: “{R[x]['question']}”" in plain.get(x, "") for x in ("X7", "X10"))
        and all("a plain look" not in F[x]["head"] and F[x]["head"].count("tests ") == 1 for x in F if x not in plain),
        f"{sid}: X0, X7 and X10 read “a plain look” (X0: “{plain.get('X0', '')}”; X7: “{plain.get('X7', '')[:70]}…”); every other head names its tests")
    say(all(F[x]["refs"] == 1 and F[x]["ref"] == R[x]["ref"] and [s["id"] for s in F[x]["sims"] if s["ref"]] == [R[x]["ref"]] for x in R) and all(d["model"]["refs"][x] == R[x]["ref"] for x in R),
        f"{sid}: exactly one ◎ per frame, on the simulation the recount picks: {', '.join(x + ' ' + str(F[x]['ref']) for x in R)}")
    bad = []
    for x in R:
        for s in F[x]["sims"]:
            if s["ref"]:
                continue
            want = R[x]["diffs"][s["id"]]
            if not want or any(f"{k} {fmt(v)}" not in s["text"] for k, v in want) or (len(want) >= 2) != bool(s["n"]) or (s["n"] and s["n"] != f"{len(want)} settings"):
                bad.append(f"{s['id']}: “{s['text']}” wants {want}")
    say(not bad, f"{sid}: every other simulation shows the settings in which it differs from its reference, “N settings” where two or more"
        + (f": {bad[:3]}" if bad else f" (X3: {'; '.join(s['id'] + ' ' + s['text'] for s in F['X3']['sims'] if not s['ref'])})"))
    backs = {s["id"]: (s["back"], s["text"], s["edge"]) for f in d["frames"] for s in f["sims"] if s["back"]}
    want = {s: b for x in R for s, b in R[x]["back"].items()}
    say(sorted(backs) == sorted(want) == ["S1", "S11", "S12", "S16", "S17", "S3", "S9"] and all(backs[s][0] == want[s] and f"↩ returned from {want[s]}, not run again" in backs[s][1] and backs[s][2] == "dashed" for s in backs),
        f"{sid}: the 7 reused simulations, and no other, are marked “↩ returned from …, not run again” with a dashed id: {', '.join(s + '←' + backs[s][0] for s in sorted(backs))}")
    C = {c["id"]: c for c in d["cards"]}
    bad, marks = [], []
    for x in R:
        for h, ids in R[x]["tests"]:
            c = C.get(f"{x}.{h}")
            u = c and c["uses"]
            off = len(ids) >= 2 and R[x]["ref"] not in ids
            if not u or u["uses"] != " ".join(i for i in ids if i) or u["off"] != ("1" if off else "0") or u["marks"] != (1 if off else 0) \
                    or (len(ids) == 1 and f"{ids[0]} against a number its rule states" not in u["text"]) or (len(ids) >= 2 and "its rule compares" not in u["text"]):
                bad.append(f"{x}.{h}: {u}")
            if off:
                marks.append(f"{x}.{h}")
    say(not bad and all(c["frame"] == c["id"].split(".")[0] for c in d["cards"]),
        f"{sid}: each test names the simulations its rule compares, the mark exactly where they leave out the reference ({', '.join(marks) or 'none in this session'}): "
        + ("; ".join(f"{c['id']} “{c['uses']['text']}”" for c in d["cards"] if c["id"] in ("X3.H5", "X3.H6", "X4.H8")) if not bad else str(bad[:3])))
    say(all(w in d["legend"] for w in ("a frame", "◎ the reference", "↩ returned, not run again", "not with the reference")), f"{sid}: the notebook's legend has the frame, ◎, ↩ and the mark")
    # the board
    B = pg.evaluate(BOARD)
    bad = board_ok(B, {x: R[x]["ref"] for x in R})
    b5 = [(f["exp"], sorted(c["sim"] for c in B["chips"] if c["exp"] == f["exp"])) for f in B["frames"] if f["turn"] == "5"]
    say(not bad and b5 == [("X4", ["S10", "S9"]), ("X5", ["S11", "S12"])] and len(B["frames"]) == len(R) and sum(c["ref"] for c in B["chips"]) == len(R),
        f"{sid}: the board: {len(B['frames'])} frames, each chip inside its frame, the id under it, ◎ on {', '.join(c['sim'] for c in B['chips'] if c['ref'])}; turn 5: {b5}" + (f"; {bad[:3]}" if bad else ""))
    # the pane
    pg.evaluate("() => { EV.s.sel = { t: 'sim', id: 'S11' }; EV.draw(); }")
    pg.wait_for_timeout(500)
    line = pg.evaluate("() => (document.getElementById('sim-frame') || {}).innerText || ''").replace("\n", " ").strip()
    say(re.sub(r"\s+", " ", line) == "S11 · in ▣ X5 with S12 · ◎ the reference: S12", f"{sid}: S11's pane: “{line}”")
    # the boxes on hover
    pg.evaluate("() => { EV.s.sel = null; EV.draw(); }")
    got = []
    for sel, want in (('.nb-frame[data-frame="X5"] .nb-fref', "the reference of X5"), ('.nb-fs[data-sim="S12"] .nb-fback', "returned, not run again"), ('.nb-fs[data-sim="S8"] .nb-fn', "3 settings"), ('#s-lane g.sl-x[data-exp="X4"] .sl-xl', "Experiment X4")):
        el = pg.query_selector(sel)
        if not el:
            got.append((sel, None)); continue
        el.scroll_into_view_if_needed(); pg.mouse.move(0, 0); pg.wait_for_timeout(150); el.hover(); pg.wait_for_timeout(500)
        txt = pg.evaluate("() => (document.getElementById('wd-pop') || {}).innerText || ''")
        got.append((sel, want in txt))
    say(all(g[1] for g in got), f"{sid}: the boxes of ◎, ↩, “3 settings” and the board frame's id open on hover: {[g[1] for g in got]}")
    # the replay: at the step of X3's record its frame's head is there, its simulations and the simulations its tests name are not
    r = pg.evaluate("""() => { const k = EV.M.recStep['X3']; EV.s.step = k; EV.draw(); const f = document.querySelector('.nb-frame[data-frame="X3"]'), vis = el => !!el && getComputedStyle(el).visibility !== 'hidden';
      const out = { head: vis(f.querySelector('.nb-fh b')), sims: [...f.querySelectorAll('.nb-fs .nb-fid')].map(vis), uses: [...f.querySelectorAll('.nb-uses .nb-fid')].map(vis), sk: EV.M.sims.filter(s => s.exp === 'X3').map(s => EV.M.recStep[s.id] > k) };
      EV.s.step = null; EV.draw(); return out; }""")
    say(r["head"] and not any(r["sims"]) and not any(r["uses"]) and all(r["sk"]), f"{sid}: replay at X3's record: its head shows, its 4 simulations and the ids its tests name do not yet ({r})")
    for full in (False, True):
        for w in (900, 1500):
            load(pg, sid, full, w)
            m = pg.evaluate(WIDTH)
            say(width_ok(m, full), f"{sid}: {'full' if full else 'lean'} page at {w} px: {'nothing scrolls sideways' if full else 'the page does not scroll sideways, the frames stay inside the board'} ({m})")


def one_all(pg, sid, errs):
    n0 = len(errs)
    load(pg, sid)
    d = pg.evaluate(NB)
    bad, M = [], d["model"]
    for T in M["tests"]:
        cs = [c for c in d["cards"] if c["id"] == T["id"]]
        if len(cs) != 1 or cs[0]["frame"] != T["exp"]:
            bad.append(f"card {T['id']} in {[c['frame'] for c in cs]}")
    lines = [(f["id"], s["id"]) for f in d["frames"] for s in f["sims"]]
    for s in M["sims"]:
        where = [f for f, q in lines if q == s["id"]]
        if where != [s["exp"]]:
            bad.append(f"sim {s['id']} in {where}")
    for f in d["frames"]:
        if f["sims"] and (f["refs"] != 1 or f["ref"] != M["refs"].get(f["id"]) or sum(s["ref"] for s in f["sims"]) != 1):
            bad.append(f"frame {f['id']}: {f['refs']} ◎, ref {f['ref']} vs {M['refs'].get(f['id'])}")
        if re.search(r"\bundefined\b|\bNaN\b|\[object", f["head"] + " " + f["text"]):
            bad.append(f"frame {f['id']}: undefined")
    marks = []
    for T in M["tests"]:
        c = next((c for c in d["cards"] if c["id"] == T["id"]), None)
        u = c and c["uses"]
        if not T["rule"]:
            continue
        ref = M["refs"].get(T["exp"])
        off = len(T["sims"]) >= 2 and bool(ref) and ref not in T["sims"]
        if not u or u["off"] != ("1" if off else "0") or u["marks"] != (1 if off else 0) or re.search(r"\bundefined\b|\bNaN\b", u["text"]):
            bad.append(f"uses {T['id']}: {u}")
        if off:
            marks.append(f"{T['id']} ({' '.join(T['sims'])}; ◎ {ref})")
    B = pg.evaluate(BOARD)
    bad += board_ok(B, M["refs"])
    for full in (True, False):
        load(pg, sid, full, 900)
        m = pg.evaluate(WIDTH)
        if not width_ok(m, full):
            bad.append(f"{'full' if full else 'lean'} page at 900 px: {m}")
    e = errs[n0:]
    say(not bad and not e, f"{sid}: {len(d['frames'])} frames, {len(d['cards'])} cards, {len(M['sims'])} simulations, {len(B['frames'])} board frames"
        + (f"; the mark on {', '.join(marks)}" if marks else "") + (f"; {bad[:4]}" if bad else "") + (f"; errors {e[:2]}" if e else ""))
    return marks


def main():
    mode, sids = sys.argv[1], sys.argv[2:]
    errs = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1500, "height": 1000})
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        if mode == "all":
            allm = []
            for sid in sids:
                try:
                    allm += [f"{sid} {m}" for m in one_all(pg, sid, errs)]
                except Exception as ex:   # a page that never loads counts as a failure, and the run goes on
                    say(False, f"{sid}: {str(ex)[:120]}")
            print(f"  the compare mark stands on {len(allm)} tests: {allm}")
        else:
            one_s078(pg, mode, errs)
        say(not errs, f"no script error ({errs[:3]})")
        b.close()
    print(f"{'FAILED: ' + str(len(FAILED)) if FAILED else 'all ok'}")
    sys.exit(1 if FAILED else 0)


main()
