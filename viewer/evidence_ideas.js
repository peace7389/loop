// ======================================================================================================
// Ideas on the board of "What it needed to find out" (2026-12-13, the operator: "do it", on the reviewed proposal "Ideas become one more lane"
// with six corrections). An idea is the researcher's proposed cause for a result: a record of the type "why" (Y1, Y2, ...). The arm supervised only.
//  - one bar for each idea, under the findings' bars: from the line before the turn it was written to the line after the turn it was given up
//    (an end), or on to the last turn (a chevron: still standing). Outlined while it is not tested yet, filled from the turn its first ruling came;
//  - on the bar, in the turn each happened: a ruling on a hypothesis from it (a tick held, a cross failed, ≈ not decided), a ruling in which it
//    failed as the rival of another hypothesis (a cross in a ring; sessions with rivals only), a stroke across the bar where it was said again and
//    joined; each with the hover box of its record;
//  - in the column of the answer, once the final report is there: how it stands at the end, and the claims that cite it. "Cites it" is the rule
//    the harness writes beside each claim (--ideas on): a claim cites a ruling or a check on a hypothesis that comes from the idea. An idea never
//    tested cannot be cited: no ruling stands on it;
//  - its standing is the harness's own (loop.idea_list): given up (dropped, or replaced by a newer idea that revises it), tested (a ruling stands
//    on a hypothesis from it, or it failed as the rival in another's test), or not tested. checks/ideas_lane/same_standing.py compares the two
//    on every supervised session, also at every turn of the replay;
//  - the counts above the lane are buttons: each shows only those ideas, and the lane says so; "show all" or the same button again shows all;
//  - pointing at a bar lights its hypotheses, their simulations and the findings it is about or that its hypotheses work on, as the other lanes
//    do; pointing at a hypothesis lights the bar of its idea; a click opens the idea beside the board (the pane of a guess of why, with its course).
// During the replay only what was recorded by then is drawn.
// ======================================================================================================
Object.assign(EV, {
  // every idea of the open session as it stands at the step the page is at, made once per step
  ideaAll() {
    const M = EV.M; if (!M || !M.supervised) return [];
    const key = String(EV.s.step); if (M._ideas && M._ideas.k === key) return M._ideas.v;
    const recs = M.recs || [], seen = r => EV.seen(r.id), st = {};
    // its state in the order of the records, as loop.why_states: a later idea that revises it, a rethink, a drop of it (the last one counts)
    recs.forEach(r => { if (!seen(r)) return; const b = r.body || {};
      if (r.type === 'why') { st[r.id] = { worth: b.worth, turn: r.turn, id: r.id }; if (b.revises && st[b.revises] && b.revises !== r.id) st[b.revises] = { worth: 'revised', turn: r.turn, id: r.id, as: r.id }; }
      else if (r.type === 'rethink' && st[b.for]) st[b.for] = { worth: b.now, turn: r.turn, id: r.id };
      else if (r.type === 'drop' && st[b.for]) st[b.for] = { worth: 'dropped', turn: r.turn, id: r.id, why: b.why }; });
    const revised = new Set(recs.filter(r => seen(r) && r.type === 'why' && r.body && r.body.revises).map(r => r.body.revises));
    const dropOf = {}; recs.forEach(r => { if (seen(r) && r.type === 'drop' && r.body && r.body.for && !(r.body.for in dropOf)) dropOf[r.body.for] = r; });
    const checksOf = h => recs.filter(r => seen(r) && r.type === 'check' && (r.body || {}).for === h);
    const OUT = { supported: 'held', refuted: 'failed' }, fl = (M.meta || {}).flags || {}, TL = !!fl.test_look, D = EV.ideaDecided();
    // --shown-by-reading (2026-12-13), as loop.shown_by and shown_claims: the readings named for each idea, with the supervisor's answer; the latest agreed one stands
    const named = {}, shownBy = {}, ans = {}, ended = !!M.ended && EV.s.step == null;
    if (fl.shown_by_reading) { recs.forEach(r => { const b = r.body || {}; if (seen(r) && r.type === 'review' && b.gate === 'shown_by_reading') ans[b.for] = r; });
      recs.forEach(r => { const b = r.body || {}; if (!seen(r) || r.type !== 'shown_by_reading') return; const a = ans[r.id];
        (named[b.guess] = named[b.guess] || []).push({ claim: r.id, reading: b.reading, shows: b.shows || 'holds', turn: r.turn, review: a ? a.id : null, because: a ? a.body.because || '' : '',
          status: !a ? (ended ? 'claimed, not checked' : 'waiting for the supervisor') : a.body.answer === 'yes' ? 'agreed' : 'not agreed' }); });
      recs.forEach((r, i) => { const b = r.body || {}; const c = b.for && M.byId[b.for];
        if (seen(r) && r.type === 'review' && b.gate === 'shown_by_reading' && b.answer === 'yes' && c && c.type === 'shown_by_reading') shownBy[c.body.guess] = { reading: c.body.reading, claim: c.id, review: r.id, at: i, turn: r.turn, because: b.because || '', shows: c.body.shows || 'holds' }; }); }
    const v = recs.filter(r => r.type === 'why' && seen(r)).map(r => {
      const y = r.id, b = r.body || {}, hs = M.hyps.filter(h => h.from_why === y && EV.seen(h.id)), tests = [];
      hs.forEach(h => { const ru = EV.standRuling(h.id);
        if (ru) tests.push({ hyp: h.id, ruling: ru.id, turn: ru.turn, result: ru.body.result, outcome: OUT[ru.body.result] || 'not decided', checks: checksOf(h.id),
          ...(TL && OUT[ru.body.result] ? { look: D.look[ru.id] ? { id: D.look[ru.id].id, decides: D.look[ru.id].body.decides, part: D.look[ru.id].body.part || '' } : null } : {}) });
        else if (dropOf[h.id]) tests.push({ hyp: h.id, ruling: null, turn: dropOf[h.id].turn, result: 'dropped', outcome: 'given up before its test', drop: dropOf[h.id].id, checks: [] });
        else tests.push({ hyp: h.id, ruling: null, turn: null, result: 'open', outcome: 'not tested yet', checks: [] }); });
      const own = tests.filter(t => t.ruling).map(t => t.ruling), g = revised.has(y) ? null : EV.guessRefutedBy(y);
      const rival = g && !own.includes(g.v.id) ? { hyp: g.v.body.for, ruling: g.v.id, turn: g.v.turn } : null;
      const w = st[y] || {}, gone = w.worth === 'dropped' ? { kind: 'dropped', turn: w.turn, id: w.id, why: w.why } : w.worth === 'revised' ? { kind: 'revised', turn: w.turn, id: w.id, as: w.as } : null;
      const ruled = tests.filter(t => t.ruling).length + (rival ? 1 : 0), dec = TL ? D.dec[y] : null, sb = shownBy[y];
      /* as loop.idea_list: given up first; then, with both on, the later of a whole-idea look and an agreed reading */
      const standing = gone ? 'given up' : dec && !(sb && sb.at > (D.at[dec.v] ?? -1)) ? dec.st : sb ? (sb.shows === 'wrong' ? 'contradicted by a reading' : 'shown by a reading') : ruled ? 'tested' : 'not tested';
      const joins = recs.filter(q => seen(q) && q.type === 'note' && q.body && q.body.joined && typeof q.body.joined === 'object' && q.body.joined.to === y)
        .map(q => ({ id: q.id, turn: q.turn, by: q.body.joined.by, words: q.body.joined.guess }));
      const reviews = recs.filter(q => seen(q) && q.type === 'review' && (q.body || {}).gate === 'ground' && q.body.for === y);
      const claims = EV.repNow() ? (M.claims || []).filter(c => (c.hyps || []).some(h => hs.some(x => x.id === h))).map(c => c.n) : null;
      const turns = tests.filter(t => t.ruling).map(t => t.turn).concat(rival ? [rival.turn] : [], sb ? [sb.turn] : []), firstTest = turns.length ? Math.min(...turns) : null;
      return { id: y, turn: r.turn, guess: b.guess || '', result: b.result || '', about: b.about || [], hyps: hs.map(h => h.id), tests, rival, gone, standing, joins, reviews, claims, firstTest,
        decided: dec || null, shownBy: sb || null, readings: named[y] || [] };
    });
    M._ideas = { k: key, v };
    return v;
  },
  ideaOf(id) { return EV.ideaAll().find(i => i.id === id) || null; },
  // --test-look (2026-12-13), as loop.idea_decided: {idea: {v, st}} from the standing rulings on its hypotheses whose supervisor's look says the result
  // decides the whole idea, the latest such ruling (supported: confirmed; refuted: failed); and where the look at each ruling stands in the records
  ideaDecided() {
    const M = EV.M, key = String(EV.s.step); if (M._dec && M._dec.k === key) return M._dec.v;
    const recs = M.recs || [], pos = {}, look = {}, at = {}, dec = {};
    recs.forEach((r, i) => { pos[r.id] = i; const b = r.body || {}; if (EV.seen(r.id) && r.type === 'review' && b.gate === 'test_look') { at[b.verdict] = i; if (r.by === 'supervisor') look[b.verdict] = r; } });
    if (((M.meta || {}).flags || {}).test_look) M.hyps.forEach(h => { if (!EV.seen(h.id) || !h.from_why) return; const v = EV.standRuling(h.id), lk = v && look[v.id];
      if (lk && lk.body.decides === 'whole' && (v.body.result === 'supported' || v.body.result === 'refuted') && (!dec[h.from_why] || pos[v.id] > pos[dec[h.from_why].v]))
        dec[h.from_why] = { v: v.id, st: v.body.result === 'supported' ? 'confirmed' : 'failed' }; });
    M._dec = { k: key, v: { dec, at, pos, look } };
    return M._dec.v;
  },
  // the idea's course in words: its tests, its failure as a rival, its repeats, its end (the harness says the same in the idea's "says")
  ideaSays(i, html, noTests) {
    const e = EV.e, L = x => (html ? EV.link(x) : e(x)), out = [];
    const LOOK = { whole: 'decides the whole idea', prediction: 'decides only the prediction', part: 'decides only a part of the idea' };   /* --test-look: the supervisor's answer beside the ruling */
    const look = t => !('look' in t) ? '' : !t.look ? '; the supervisor’s look: none' : `; the supervisor: ${e(LOOK[t.look.decides] || t.look.decides)}${t.look.decides === 'part' && t.look.part ? ` (${e(t.look.part)})` : ''}`;
    if (!noTests) i.tests.forEach(t => out.push(t.ruling ? `${L(t.hyp)} ${e(t.outcome)} (${L(t.ruling)}, turn ${e(t.turn)}${look(t)})` : t.drop ? `${L(t.hyp)} given up before its test (turn ${e(t.turn)})` : `${L(t.hyp)} not tested yet`));
    (i.readings || []).forEach(c => out.push(`the reading ${L(c.reading)} named in ${L(c.claim)} as showing it ${c.shows === 'wrong' ? 'is wrong' : 'holds'}: ${c.status === 'agreed' ? `the supervisor agreed (${L(c.review)})` : c.status === 'not agreed' ? `the supervisor did not agree (${L(c.review)})${c.because ? `: <span data-own="supervisor">${e(c.because)}</span>` : ''}` : e(c.status)}`));
    if (i.rival) out.push(`failed as the rival in the test of ${L(i.rival.hyp)} (${L(i.rival.ruling)}, turn ${e(i.rival.turn)}: the result does not fit it)`);
    if (i.joins.length) out.push(`said again ${i.joins.length === 1 ? 'once' : i.joins.length + ' times'} (turn ${i.joins.map(j => e(j.turn)).join(', ')}), joined to it`);
    if (i.gone) out.push(i.gone.kind === 'revised' ? `replaced in turn ${e(i.gone.turn)} by the newer idea ${L(i.gone.as)}, which revises it` : `given up in turn ${e(i.gone.turn)}${i.gone.why ? `: <span data-own="model">${e(i.gone.why)}</span>` : ''}`);
    return out;
  },
  // how it stands at the end, in a few words (the column of the answer)
  ideaEnd(i) {
    if (i.gone) return i.gone.kind === 'revised' ? `replaced: ${i.gone.as}` : 'given up';
    if (i.standing === 'not tested') return 'not tested';
    if (i.standing === 'confirmed' || i.standing === 'failed') return i.standing;   /* --test-look: decided by a whole-idea look */
    if (i.shownBy && i.standing !== 'tested') return `${i.standing === 'contradicted by a reading' ? 'contradicted' : 'shown'}: ${i.shownBy.reading}`;
    const o = new Set(i.tests.filter(t => t.ruling).map(t => t.outcome)), w = [o.has('held') ? 'held' : '', o.has('failed') ? 'failed' : '', o.has('not decided') ? 'not decided' : ''].filter(Boolean);
    return w.length ? w.join(', ') + (i.rival ? ', rival: failed' : '') : 'rival: failed';
  },
  // the lane: o = { cols, colX, NW, GX, y0 (the top of the lane), last (the last turn drawn), endX (the answer's column, or null), small }
  ideaLane(o) {
    const all = EV.ideaAll(); if (!all.length) return { h: 0, svg: '' };
    /* the standings in the harness's order (loop.idea_list); the three first always have a button, the others when an idea has them (--test-look, --shown-by-reading) */
    const STANDS = ['confirmed', 'failed', 'shown by a reading', 'contradicted by a reading', 'tested', 'not tested', 'given up'], BASE = ['tested', 'not tested', 'given up'];
    const e = EV.e, M = EV.M, { cols, colX, NW, GX } = o, RH = 28, BT = 15, BH = 7, HH = 26, f = STANDS.includes(EV.s.ideaF) ? EV.s.ideaF : 'all';
    const show = f === 'all' ? all : all.filter(i => i.standing === f);
    const xL = t => { if (t <= 0) return 6; const i = cols.indexOf(t); if (i >= 0) return colX(t); const after = cols.findIndex(c => c > t);
      if (after < 0) return colX(cols[cols.length - 1]) + Math.min(GX * 0.6, (t - cols[cols.length - 1]) * GX * 0.3);
      const a = after === 0 ? { t: 0, x: 6 } : { t: cols[after - 1], x: colX(cols[after - 1]) }, b = { t: cols[after], x: colX(cols[after]) }; return a.x + (t - a.t) / (b.t - a.t) * (b.x - a.x); };
    const lineL = t => (t <= 0 ? 1 : (cols.includes(t) ? colX(t) : xL(t)) - GX / 2), lineR = t => (t <= 0 ? 6 + NW + GX / 2 : (cols.includes(t) ? colX(t) : xL(t)) + NW + GX / 2);
    const last = Math.max(o.last || 0, ...all.flatMap(i => [i.turn, ...i.tests.map(t => t.turn || 0), i.rival ? i.rival.turn : 0, i.gone ? i.gone.turn : 0, ...i.joins.map(j => j.turn)]));
    // the header: the counts, each a button that shows only those ideas
    const n = k => all.filter(i => i.standing === k).length, y0 = o.y0 + 6;
    let hx = 6;
    const word = (t, cls) => { const s = `<text class="${cls}" x="${hx}" y="${y0 + 12}">${e(t)}</text>`; hx += Math.round(t.length * 6.3) + 8; return s; };
    const chip = (k, label) => { const w = Math.round(label.length * 6.1) + 16, on = f === k && k !== 'all', s = `<g class="il-f${on ? ' on' : ''}" data-act="ideaf" data-id="${e(on ? 'all' : k)}" data-wd="l:key-ifilter" tabindex="0" role="button" aria-pressed="${on}"><rect x="${hx}" y="${y0}" width="${w}" height="17" rx="8.5"/><text x="${(hx + w / 2).toFixed(1)}" y="${y0 + 12.5}">${e(label)}</text></g>`; hx += w + 6; return s; };
    const head = `<g class="il-h">${word('Ideas', 'il-title')}${word(`${all.length} · each a proposed cause for a result:`, 'il-n')}${STANDS.filter(k => BASE.includes(k) || n(k)).map(k => chip(k, `${n(k)} ${k}`)).join('')}`
      + (f === 'all' ? '' : `${word(`showing only those ${f}`, 'il-n')}${chip('all', `show all ${all.length}`)}`) + '</g>';
    const yR = y0 + HH, steps = M.recStep || {};
    const rows = show.map((i, k) => {
      const y = yR + k * RH, yb = y + BT, cy = yb + BH / 2, x1 = lineL(i.turn), endT = i.gone ? Math.max(i.gone.turn, i.turn) : Math.max(last, i.turn), xEnd = lineR(endT), t1 = i.firstTest;
      const spans = t1 == null || t1 > endT ? [[i.turn, endT, 'il-open']] : (t1 > i.turn ? [[i.turn, t1 - 1, 'il-open']] : []).concat([[Math.max(t1, i.turn), endT, 'il-tested']]);
      const bars = spans.map(([a, b, c]) => { const sx = lineL(a), ex = lineR(b); return ex - sx < 1 ? '' : `<rect class="il-bar ${c}" x="${sx.toFixed(1)}" y="${yb}" width="${(ex - sx).toFixed(1)}" height="${BH}" rx="2.5"/>`; }).join('');
      // the marks of a turn stand at its right end, the latest rightmost: the strokes of repeats, then the rulings
      const ev = [...i.joins.map(j => ({ turn: j.turn, kind: 'join', rec: j.id, step: steps[j.id] })), ...i.tests.filter(t => t.ruling).map(t => ({ turn: t.turn, kind: t.outcome === 'held' ? 'held' : t.outcome === 'failed' ? 'failed' : 'undecided', rec: t.ruling, step: steps[t.ruling] })),
        ...(i.rival ? [{ turn: i.rival.turn, kind: 'rival', rec: i.rival.ruling, step: steps[i.rival.ruling] }] : [])].filter(q => q.turn != null);
      const byT = {}; ev.forEach(q => { (byT[q.turn] = byT[q.turn] || []).push(q); });
      const GLY = { held: '✓', failed: '✗', undecided: '≈', rival: '✗' }, marks = [];
      Object.entries(byT).forEach(([t, qs]) => { qs.forEach((q, j) => { const cx = lineR(+t) - 9 - (qs.length - 1 - j) * 14;
        marks.push(q.kind === 'join' ? `<g class="il-m il-join" data-step="${q.step ?? 0}" data-wd="r:${e(q.rec)}"><path d="M${cx.toFixed(1)},${yb - 4} V${yb + BH + 4}"/><rect class="il-hit" x="${(cx - 5).toFixed(1)}" y="${yb - 4}" width="10" height="${BH + 8}"/></g>`
          : `<g class="il-m il-${q.kind}" data-step="${q.step ?? 0}" data-wd="r:${e(q.rec)}"><circle cx="${cx.toFixed(1)}" cy="${cy}" r="6"/><text x="${cx.toFixed(1)}" y="${cy + 3.6}">${GLY[q.kind]}</text></g>`); }); });
      const room = (o.endX != null ? o.endX - 10 : lineR(last) - 4) - (x1 + 18), chars = Math.max(0, Math.floor(room / 6.9)), say = `${i.id} · ${i.guess}`;
      const label = chars < 4 ? i.id : say.length > chars ? say.slice(0, chars - 1) + '…' : say;
      const cap = i.gone ? `<path class="il-cap" d="M${xEnd.toFixed(1)},${yb - 3} V${yb + BH + 3}"/>${i.gone.kind === 'revised' ? `<text class="il-as" x="${(xEnd + 4).toFixed(1)}" y="${cy + 4}">→ ${e(i.gone.as)}</text>` : ''}`
        : `<path class="il-go" d="M${(xEnd - 1).toFixed(1)},${yb - 2} L${(xEnd + 5).toFixed(1)},${cy} L${(xEnd - 1).toFixed(1)},${yb + BH + 2}"/>`;
      const q = `<g class="il-q"><circle cx="${(x1 + 8).toFixed(1)}" cy="${y + 7}" r="5.8"/><text x="${(x1 + 8).toFixed(1)}" y="${y + 10.6}">?</text></g>`;
      const endTxt = o.endX == null ? '' : (() => { const max = Math.max(4, Math.floor((NW - 8) / 6.9)), fit = t => (t.length > max ? t.slice(0, max - 1) + '…' : t), cl = i.claims == null ? '' : i.claims.length ? `claim ${i.claims.join(', ')}` : 'no claim';
        return `<g class="il-end" data-wd="l:key-iend"><text x="${(o.endX + 4).toFixed(1)}" y="${y + 11}">${e(fit(EV.ideaEnd(i)))}</text>${cl ? `<text class="${i.claims.length ? 'il-cited' : 'il-nocl'}" x="${(o.endX + 4).toFixed(1)}" y="${cy + 4}">${e(fit(cl))}</text>` : ''}</g>`; })();
      const fnds = (i.about || []).filter(a => /^F\d+$/.test(a));
      return `<g class="il" data-y="${e(i.id)}" data-standing="${e(i.standing)}" data-step="${steps[i.id] ?? 0}" data-hyps="${e(i.hyps.concat(i.rival ? [i.rival.hyp] : []).join(' '))}" data-fnds="${e(fnds.join(' '))}" data-act="open" data-t="why" data-id="${e(i.id)}" data-wd="y:${e(i.id)}" tabindex="0">`
        + `${bars}${cap}${q}<text class="il-t" x="${(x1 + 18).toFixed(1)}" y="${y + 11}">${e(label)}</text>${marks.join('')}${endTxt}</g>`;
    }).join('') || `<text class="il-n" x="6" y="${yR + 12}">No idea is ${e(f)}.</text>`;
    const h = 6 + HH + Math.max(1, show.length) * RH + 4;
    return { h, svg: `<g class="i-lane" id="i-lane">${head}${rows}</g>` };
  },
  // the mark of an idea in the legend: the question mark in a ring
  ideaIcon() { return '<svg class="mk-ic il-key" width="26" height="16" viewBox="0 0 26 16"><g class="il-q"><circle cx="13" cy="8" r="6.5"/><text x="13" y="11.8">?</text></g></svg>'; },
  // the legend's row for the ideas: only the marks this board has
  ideaKey(row, it) {
    const all = EV.ideaAll(); if (!all.length) return '';
    const has = k => all.some(k), sv = (w, inner) => `<svg class="il-key" width="${w}" height="14" viewBox="0 0 ${w} 14" style="display:inline;vertical-align:-2px">${inner}</svg>`;
    const mk = (cls, g) => `<g class="il-m il-${cls}"><circle cx="8" cy="7" r="6"/><text x="8" y="10.6">${g}</text></g>`;
    const items = [['iopen', sv(28, '<rect class="il-bar il-open" x="1" y="4" width="26" height="7" rx="2.5"/>'), 'not tested yet', has(i => i.firstTest == null || i.firstTest > i.turn)],
      ['itested', sv(28, '<rect class="il-bar il-tested" x="1" y="4" width="26" height="7" rx="2.5"/>'), 'tested', has(i => i.firstTest != null)],
      ['iheld', sv(16, mk('held', '✓')), 'held', has(i => i.tests.some(t => t.outcome === 'held'))], ['ifailed', sv(16, mk('failed', '✗')), 'failed', has(i => i.tests.some(t => t.outcome === 'failed'))],
      ['iundec', sv(16, mk('undecided', '≈')), 'not decided', has(i => i.tests.some(t => t.ruling && t.outcome === 'not decided'))], ['irival', sv(16, mk('rival', '✗')), 'failed as the rival', has(i => i.rival)],
      ['ijoin', sv(14, '<g class="il-m il-join"><path d="M7,0 V14"/></g>'), 'said again, joined', has(i => i.joins.length)],
      ['igone', sv(28, '<rect class="il-bar il-tested" x="1" y="4" width="22" height="7" rx="2.5"/><path class="il-cap" d="M23.5,1 V13"/>'), 'given up', has(i => i.gone)],
      ['igo', sv(28, '<rect class="il-bar il-open" x="1" y="4" width="20" height="7" rx="2.5"/><path class="il-go" d="M21,2 L26,7.5 L21,13"/>'), 'still standing', has(i => !i.gone)]]
      .filter(x => x[3]).map(([k, m, t]) => it(k, m, t, '')).join('');
    return row('idea', 'A question mark', 'is an idea, the researcher’s proposed cause for a result; its bar spans its turns', items);
  },
  // the hover box of an idea (the guess's box, evidence_notebook.js whyPop): one line on its standing
  ideaPop(id, line) {
    const i = EV.ideaOf(id); if (!i) return '';
    const says = EV.ideaSays(i, false);
    return line('Standing', `<b>${EV.e(i.standing)}</b>${says.length ? '<br>' + says.join('<br>') : ''}`);
  },
  // the pane of an idea (the guess's pane, evidence_notebook.js whyCard): its standing, the supervisor's check of it, the rules of its tests, its repeats, the claims that cite it
  ideaRows(id, row) {
    const i = EV.ideaOf(id); if (!i) return ''; const e = EV.e, M = EV.M;
    const rv = i.reviews.map(r => { const b = r.body || {}; return `<p>${EV.link(r.id)} turn ${e(r.turn)}: ${e(b.decision || '')}${b.defect && b.defect !== 'none' ? ` · <span class="sm">${e(b.defect)}</span>` : ''}${b.warning ? ' · <span class="sm">accepted with a warning</span>' : ''}${b.because ? ` <span data-own="supervisor">${e(b.because)}</span>` : ''}</p>`; }).join('');
    const tests = i.tests.map(t => `<p>${EV.link(t.hyp)} <b>${e(t.outcome)}</b>${t.ruling ? ` · the ruling ${EV.link(t.ruling)} (${e(t.result)}, turn ${e(t.turn)})` : ''}</p>`
      + t.checks.map(c => `<p class="sm">its rule ${EV.link(c.id)} <b>${e((c.body || {}).result || '')}</b>: <code>${e((c.body || {}).decision_rule || '')}</code>${(c.body || {}).with_numbers ? ` → <code>${e(c.body.with_numbers)}</code>` : ''}</p>`).join('')).join('')
      + (i.rival ? `<p>failed as the rival in the test of ${EV.link(i.rival.hyp)}: the ruling ${EV.link(i.rival.ruling)} (turn ${e(i.rival.turn)}) found that the result does not fit it</p>` : '');
    const joins = i.joins.map(j => `<p>${EV.link(j.id)} turn ${e(j.turn)}${j.by ? ` · <span class="sm">${e(j.by === 'harness' ? 'the same words: joined by the harness' : 'the supervisor found it says the same')}</span>` : ''}: <span data-own="model">${e(j.words || '')}</span></p>`).join('');
    const cl = i.claims == null ? '<p class="sm">The final report is not written yet.</p>' : i.claims.length ? i.claims.map(n => { const c = (M.claims || []).find(q => q.n === n); return `<p>claim ${e(n)} <span data-own="model">${e(c ? c.text : '')}</span></p>`; }).join('')
      : `<p class="sm">No claim cites a ruling or check on a hypothesis from it${i.standing === 'not tested' ? ': it was never tested, so none stands on it' : ''}.</p>`;
    return row('Standing', `<p><b>${e(i.standing)}</b></p>${EV.ideaSays(i, true, true).map(s => `<p class="sm">${s}</p>`).join('')}`)
      + (rv ? row('Supervisor’s check', rv) : '') + (tests ? row('Its tests', tests) : '') + (joins ? row('Said again', joins) : '') + row('In the report', cl);
  },
});
Object.assign(EV.LEGEND_SAYS = EV.LEGEND_SAYS || {}, {
  'key-iopen': ['an idea not tested yet', 'a stretch of an idea’s bar', 'No ruling stands on a hypothesis from this idea yet, and it has not failed as the rival in another test. A bar outlined to its end was never tested.'],
  'key-itested': ['a tested idea', 'a stretch of an idea’s bar', 'From the turn the first ruling came: a ruling stands on a hypothesis from this idea, or it failed as the rival in another hypothesis’s test.'],
  'key-iheld': ['held', 'a mark on an idea’s bar', 'The ruling on a hypothesis from this idea: supported. The mark stands in the turn the ruling came; it opens that ruling.'],
  'key-ifailed': ['failed', 'a mark on an idea’s bar', 'The ruling on a hypothesis from this idea: refuted. The mark stands in the turn the ruling came; it opens that ruling.'],
  'key-iundec': ['not decided', 'a mark on an idea’s bar', 'The ruling on a hypothesis from this idea neither supported nor refuted it (inconclusive).'],
  'key-irival': ['failed as the rival', 'a mark on an idea’s bar', 'In a session with rivals: another hypothesis’s test named this idea as its competing explanation, and the ruling found that the result does not fit it. The harness counts the idea as tested.'],
  'key-ijoin': ['said again, joined', 'a stroke across an idea’s bar', 'In this turn the researcher wrote this idea again (the same words, or the supervisor found it says the same) and the harness joined it to this one instead of refusing it.'],
  'key-igone': ['given up', 'the end of an idea’s bar', 'The researcher gave the idea up, with a reason, or replaced it with a newer idea that revises it (→ its id after the end).'],
  'key-igo': ['still standing', 'the end of an idea’s bar', 'The idea was not given up: its bar runs on to the last turn.'],
  'key-iend': ['at the end', 'the column of the answer', 'How the idea stands at the end of the session, and the claims of the final report that cite it: a claim cites an idea when it cites a ruling or a check on a hypothesis that comes from it (the rule the harness writes beside each claim). An idea that was never tested cannot be cited.'],
  'key-ifilter': ['show only some ideas', 'a button above the ideas', 'Shows only the ideas of one standing: tested, not tested or given up, and, where a session has them, confirmed or failed (the supervisor’s look says the result decides the whole idea) and shown or contradicted by a reading (the supervisor agreed); the lane then says which it shows. The same button again, or “show all”, shows them all.'],
});
EV.act = Object.assign(EV.act || {}, { ideaf(id) { EV.s.ideaF = id; EV.draw(); } });
// pointing at an idea's bar lights its hypotheses, their simulations and its findings; pointing at a hypothesis lights its idea's bar. The handlers of the
// findings and of the simulations (registered before this file) first take every mark off; these add the idea's
EV.ideaPoint = g => { const map = g && g.closest('.ev-map'); if (!map) return; const has = (el, k, id) => (el.dataset[k] || '').split(' ').includes(id);
  if (g.matches('g.il')) { g.classList.add('f-me'); const hs = (g.dataset.hyps || '').split(' ').filter(Boolean), fs = (g.dataset.fnds || '').split(' ').filter(Boolean);
    hs.forEach(h => map.querySelectorAll(`g[data-node="${CSS.escape(h)}"]`).forEach(x => x.classList.add('f-rel')));
    map.querySelectorAll('g.sl, g.fb').forEach(x => { if (hs.some(h => has(x, 'hyps', h)) || (x.dataset.f && fs.includes(x.dataset.f))) x.classList.add('f-rel'); }); }
  else if (g.matches('g[data-node]')) { const h = g.dataset.node; map.querySelectorAll('g.il').forEach(x => { if (has(x, 'hyps', h)) { x.classList.add('f-rel'); g.classList.add('f-me'); } }); }
  map.classList.toggle('f-on', !!map.querySelector('.f-rel')); };
document.addEventListener('mouseover', ev => { const g = ev.target.closest && ev.target.closest('.ev-map g.il, .ev-map g[data-node]'); if (g) EV.ideaPoint(g); });
document.addEventListener('focusin', ev => { const g = ev.target.closest && ev.target.closest('.ev-map g.il'); if (g) { if (EV.fndUnpoint) EV.fndUnpoint(); if (EV.simUnpoint) EV.simUnpoint(); EV.ideaPoint(g); } });
document.addEventListener('focusout', ev => { if (ev.target.closest && ev.target.closest('.ev-map g.il')) { if (EV.fndUnpoint) EV.fndUnpoint(); if (EV.simUnpoint) EV.simUnpoint(); } });
(() => {
  const css = `
.ev .i-lane .il-title { font-size: var(--f-note); font-weight: 700; fill: var(--text-primary); }
.ev .i-lane .il-n { font-size: var(--f-note); fill: var(--text-secondary); }
.ev .i-lane .il-f { cursor: pointer; } .ev .i-lane .il-f rect { fill: var(--surface-1, #fff); stroke: var(--border); stroke-width: 1; }
.ev .i-lane .il-f text { font-size: var(--f-note); fill: var(--text-primary); text-anchor: middle; pointer-events: none; }
.ev .i-lane .il-f:hover rect, .ev .i-lane .il-f:focus rect { stroke: var(--text-primary); } .ev .i-lane .il-f.on rect { stroke: var(--text-primary); stroke-width: 1.8; fill: color-mix(in srgb, var(--text-secondary) 18%, var(--surface-1, #fff)); }
.ev .il-bar { stroke: var(--text-secondary); stroke-width: 1.2; } .ev .il-bar.il-open { fill: var(--surface-1, #fff); } .ev .il-bar.il-tested { fill: color-mix(in srgb, var(--text-secondary) 30%, var(--surface-1, #fff)); }
.ev .i-lane .il-t { font-size: var(--f-note); fill: var(--text-primary); pointer-events: none; }
.ev .il-q circle { fill: var(--surface-1, #fff); stroke: var(--text-primary); stroke-width: 1.3; } .ev .il-q text { font-size: var(--f-note); font-weight: 700; fill: var(--text-primary); text-anchor: middle; pointer-events: none; }
.ev .il-m circle { stroke-width: 1.3; } .ev .il-m text { font-size: var(--f-note); font-weight: 700; text-anchor: middle; pointer-events: none; }
.ev .il-held circle { fill: var(--good); stroke: var(--good); } .ev .il-held text { fill: #fff; } .ev .il-failed circle { fill: var(--critical); stroke: var(--critical); } .ev .il-failed text { fill: #fff; }
.ev .il-undecided circle { fill: var(--text-muted); stroke: var(--text-muted); } .ev .il-undecided text { fill: #fff; } .ev .il-rival circle { fill: var(--surface-1, #fff); stroke: var(--critical); stroke-dasharray: 2 1.5; } .ev .il-rival text { fill: var(--critical); }
.ev .il-join path { stroke: var(--text-primary); stroke-width: 2.2; } .ev .il-join .il-hit { fill: transparent; }
.ev .il-cap { stroke: var(--text-primary); stroke-width: 2.2; } .ev .il-go { fill: none; stroke: var(--text-secondary); stroke-width: 1.5; } .ev .i-lane .il-as { font-size: var(--f-note); fill: var(--text-secondary); }
.ev .i-lane .il-end text { font-size: var(--f-note); fill: var(--text-primary); } .ev .i-lane .il-end text.il-nocl { fill: var(--text-muted); } .ev .i-lane .il-cited { font-weight: 700; } .ev .i-lane .il-nocl { fill: var(--text-muted); }
.ev .i-lane g.il { cursor: pointer; } .ev .i-lane g.il:hover .il-bar, .ev .i-lane g.il.f-me .il-bar, .ev .i-lane g.il.f-rel .il-bar, .ev .i-lane g.il:focus .il-bar { stroke: var(--text-primary); stroke-width: 2; }
.ev .ev-map g.il { transition: opacity .12s; } .ev .ev-map.f-on g.il:not(.f-me):not(.f-rel) { opacity: .25; }
`;
  const st = document.createElement('style'); st.id = 'ev-ideas-css'; st.textContent = css; document.head.appendChild(st);
})();
