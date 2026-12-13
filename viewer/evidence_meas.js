// ======================================================================================================
// The measurements the researcher defines (called derived metrics on the page until 2026-12-13, when the instrument came) (2026-11-22, the operator: "show measurements it comes up with in each turn on 'What it needed to
// find out' by showing appropriate minimalistic icon on matching hypothesis and show the detail in detail page when clicked"). From the records:
//  - a reading of the tool measure (an expression over recorded quantities, a statistic, a window, a level; on which run; its value) or of the
//    tool probe (a finer record of a run: its quantities and samples, and that the run came out the same);
//  - a measurement an experiment defines: its definition, and its value for each simulation of that experiment (the simulation's metrics).
// Each stands with a box of the board: the hypotheses whose guess, rethink or own record cites the reading; else the hypotheses whose test made the
// run it measured; else that run's exploration; a measurement of the baseline (made in a turn, cited by no hypothesis) under the column of the turn it
// was made in, as a mark of its own (2026-11-22, the operator: "Why all 7 flexible measurements are shown as all occured in turn 0?": until then it
// stood with the aim, at the start, as if made before the first turn). A defined measurement stands with the
// hypotheses its experiment tests (or with its exploration). A small mark on the box says how many; a click opens them in the detail pane, by turn.
// ======================================================================================================
Object.assign(EV, {
  MEAS_STAT: { mean: 'the average of', min: 'the lowest', max: 'the highest', std: 'the spread (standard deviation) of', first: 'the first value of', last: 'the last value of',
               sum: 'the sum of', p05: 'the 5th percentile of', p50: 'the median of', p95: 'the 95th percentile of', slope: 'the change per second of', rate: 'the rise per second of',
               time_above: 'the seconds above the level of', time_below: 'the seconds below the level of', first_time_above: 'the first time above the level of',
               first_time_below: 'the first time below the level of' },
  // every measurement of the open session, with the boxes it stands with (at: 'h:H5', 'x:X3'); kept with the session's model, made once
  measAll() {
    const M = EV.M; if (!M) return []; if (M._meas) return M._meas;
    const recs = (M.recs || []).filter(r => r.type !== 'draft' && r.type !== 'scratch'), by = Object.fromEntries(recs.map(r => [r.id, r])), items = [];
    const parse = s => { try { const v = JSON.parse(s); return v && typeof v === 'object' ? v : null; } catch (x) { return null; } };
    const runExp = {}; recs.forEach(r => { if (r.type === 'simulation' && r.body && r.body.run_id && !(r.body.run_id in runExp)) runExp[r.body.run_id] = r.parent; });
    recs.forEach(r => { const tool = (r.body || {}).tool; if (r.type !== 'result' || !['measure', 'probe'].includes(tool)) return;
      const a = ((by[r.parent] || {}).body || {}).args || {}, out = String(r.body.result ?? ''), v = parse(out);
      items.push({ id: r.id, turn: r.turn, kind: tool, run: a.run_id || a.run, of: a.of, stat: tool === 'measure' ? a.stat || 'mean' : null, t_from: a.t_from, t_to: a.t_to, level: a.level, every: a.every, over: a.over, where: a.where,
                   value: v ? v.value : null, samples: v ? v.samples : null, from_s: v ? v.from_s : null, to_s: v ? v.to_s : null, columns: v ? (Array.isArray(v.columns) ? v.columns : null) : null, colText: v && typeof v.columns === 'string' ? v.columns : null,
                   ports: v && Array.isArray(v.ports) ? v.ports : null, which: v ? v.which : null, items: v ? v.items : null, same: v ? v.same_result : null, err: v ? null : out }); });
    // an instrument (--instruments on, 2026-12-13): the researcher's own measuring code; its reading (tool instrument) says how it was reviewed,
    // built and proved, and the instrument record keeps its code and its sentence
    recs.forEach(r => { if (r.type !== 'result' || (r.body || {}).tool !== 'instrument') return;
      const ins = by[r.body.instrument] || { body: {} }, b = ins.body || {}, rev = recs.find(q => q.type === 'review' && (q.body || {}).gate === 'instrument' && (q.body || {}).for === r.body.instrument);
      items.push({ id: r.id, turn: r.turn, kind: 'instrument', name: r.body.instrument, says: b.says, code: b.code, every: b.every, runs: b.runs || [], run: (b.runs || [])[0], reproduces: b.reproduces, none_because: b.none_because,
                   review: rev ? { id: rev.id, ...rev.body } : null, outcome: r.body.outcome || {}, said: String(r.body.result ?? '') }); });
    recs.forEach(x => { if (x.type !== 'experiment' || !((x.body || {}).measurements || []).length) return;
      const sims = recs.filter(s => s.type === 'simulation' && s.parent === x.id);
      x.body.measurements.forEach(m => items.push({ id: x.id, turn: x.turn, kind: 'defined', name: m.name, of: m.of, stat: m.stat, t_from: m.t_from, t_to: m.t_to, level: m.level, exp: x.id, over: m.over, where: m.where,
        values: sims.map(s => ({ sim: s.id, label: s.body.label, run: s.body.run_id, value: (s.body.metrics || {})[m.name], which: (s.body.which || {})[m.name] })) })); });
    const hyps = recs.filter(r => r.type === 'hypothesis'), fromWhy = y => hyps.filter(h => (h.body || {}).from_why === y).map(h => 'h:' + h.id);
    const ofExp = x => (x && ((x.body || {}).tests || []).length ? x.body.tests.map(h => 'h:' + h) : x ? ['x:' + x.id] : []);
    items.forEach(it => {
      if (it.kind === 'defined') { it.at = ofExp(by[it.exp]); return; }
      const ids = it.kind === 'instrument' ? [it.id, it.name] : [it.id];   // a guess may cite the instrument's reading or the instrument itself
      const cites = recs.filter(r => (r.type === 'why' && ((r.body || {}).about || []).some(c => ids.includes(c))) || (r.type === 'rethink' && ((r.body || {}).in_light_of || []).some(c => ids.includes(c))));
      const at = [...new Set([...cites.flatMap(r => fromWhy(r.type === 'why' ? r.id : r.body.for)), ...hyps.filter(h => ((h.body || {}).follows_from || []).some(c => ids.includes(c))).map(h => 'h:' + h.id)])];
      const x = by[runExp[it.run]];
      it.at = at.length ? at : (!x || x.id === 'X0') && it.turn > 0 ? ['t:' + it.turn] : ofExp(x);
    });
    return (M._meas = items);
  },
  // the turns with measurements of the baseline that stand under their turn's column ('t:3'): each such turn gets a column of the board
  measTurns() { return [...new Set(EV.measAll().filter(it => EV.seen(it.id)).flatMap(it => (it.at || []).filter(k => k.startsWith('t:')).map(k => Number(k.slice(2)))))].sort((a, b) => a - b); },
  // how many of each, as a hover box says it: "2 measurements and 4 instruments" (an instrument is not called a measurement, 2026-12-13)
  measCount(its) { const m = its.filter(it => it.kind !== 'instrument').length, i = its.length - m, one = (k, a, w) => (k === 1 ? a + ' ' + w : k + ' ' + w + 's');
    return [m ? one(m, 'A', 'measurement') : '', i ? one(i, m ? 'an' : 'An', 'instrument') : ''].filter(Boolean).join(' and '); },
  // the mark of those, under the boxes of the turn's column: a ruler, how many, and of what; x, y: its top left, w: the column's width
  measTurnMark(x, y, w, t) {
    const its = EV.measOf('t:' + t); if (!its.length) return ''; const e = EV.e, n = its.length, label = w >= 160 ? `${n} of the baseline` : w >= 110 ? `${n} · baseline` : String(n);
    const says = its.slice(0, 6).map(it => '· ' + EV.measLine(it)).join('\n') + (n > 6 ? `\n… and ${n - 6} more` : '');
    return `<g class="ms-mark ms-tmark" data-act="open" data-t="meas" data-id="t:${t}" data-n="${n}" tabindex="0"><title>${e(`${EV.measCount(its)} of the baseline the researcher defined in turn ${t}, cited by no hypothesis yet:\n${says}\nClick to open ${n === 1 ? 'it' : 'them'} beside the board.`)}</title>`
      + `<rect x="${x}" y="${y}" width="${(33 + label.length * 7.4).toFixed(1)}" height="18" rx="4"/>${EV.measBadge(x + 3, y + 3)}<text x="${x + 25}" y="${y + 13}">${e(label)}</text></g>`;
  },
  measOf(key) { return EV.measAll().filter(it => (it.at || []).includes(key) && EV.seen(it.id)); },
  // the mark of a measurement the researcher defines: a formula badge, ƒx (2026-11-22, the operator: "adopt an icon for flexible measurement in similar spirit with a
  // finding", "more instantly recognizable", then "something can express its custom and on demand nature"): a formula the researcher writes itself
  // and the harness computes when it is asked; white on purple, a colour no other mark of the page has; 18 by 12 at (x, y)
  measBadge: (x, y) => `<g class="ms-fx" transform="translate(${x},${y})"><rect class="fx-b" x="0.5" y="0.5" width="17" height="11" rx="3"/><path class="fx-t" d="M7.9,2.7 C6.9,2.1 5.8,2.6 5.5,3.8 L4.2,9.6 C3.9,10.8 3.1,11 2.3,10.6 M3.6,5.4 H7.2 M9.4,5.3 L13.4,10.3 M14,5.3 L8.8,10.3"/></g>`,   // ƒx drawn as lines: the same on every computer, whatever its fonts
  // the mark of a box: a small formula badge, and how many when more than one, astride the box's lower right corner (it covers none of the box's words, also
  // on a busy board's small boxes); its hover box lists them, a click opens them. xr, yb: the box's right edge and its bottom
  measMark(xr, yb, key) {
    const its = EV.measOf(key); if (!its.length) return ''; const e = EV.e, n = its.length, w = n > 1 ? 35 : 23, x = xr - w + 3, y = yb - 11;
    const says = its.slice(0, 6).map(it => '· ' + EV.measLine(it)).join('\n') + (n > 6 ? `\n… and ${n - 6} more` : '');
    return `<g class="ms-mark" data-act="open" data-t="meas" data-id="${e(key)}" data-n="${n}" tabindex="0"><title>${e(`${EV.measCount(its)} the researcher defined (turn ${[...new Set(its.map(it => it.turn))].join(', ')}):\n${says}\nClick to open ${n === 1 ? 'it' : 'them'} beside the board.`)}</title>`
      + `<rect x="${x}" y="${y + 3}" width="${w}" height="15" rx="4"/>${EV.measBadge(x + 2.5, y + 4.5)}${n > 1 ? `<text x="${x + 23}" y="${y + 14.5}">${n}</text>` : ''}</g>`;
  },
  measNum(v) { return v == null || v === '' ? '–' : !Number.isFinite(+v) ? String(v) : Math.abs(+v) >= 1000 ? Math.round(+v).toLocaleString('en-US') : String(+(+v).toPrecision(4)); },
  // over the flows or the ports, with a filter (--records on, 2026-12-13): in words after the column
  measOver(it) { return it.over === 'flows' || it.over === 'ports' ? ` over the ${it.over}${it.where ? ' where ' + it.where : ''}` : ''; },
  // one measurement in a line of words (hover boxes)
  measLine(it) {
    if (it.kind === 'instrument') return `the instrument ${it.name}: ${it.says || ''} (${EV.insFate(it)})`;
    if (it.kind === 'probe') return `a finer record of ${it.run}${it.columns ? `: ${it.columns.length} quantities` : ''}${it.samples ? `, ${it.samples} samples` : ''}${it.err ? ' (refused)' : ''}`;
    const def = `${EV.MEAS_STAT[it.stat] || it.stat} ${it.of}${EV.measOver(it)}${it.level != null ? ' (level ' + it.level + ')' : ''}`;
    return it.kind === 'defined' ? `${it.name} = ${def}, in ${it.exp}` : `${def} on ${it.run}: ${it.err ? 'refused' : EV.measNum(it.value)}${it.which ? ' (' + it.which + ')' : ''}`;
  },
  // the detail pane: every measurement of that box, by the turn it was made in
  measCard(key) {
    const M = EV.M, e = EV.e, its = EV.measOf(key), id = String(key).slice(2), h = key.startsWith('h:') ? M.hypById[id] : null;
    const whom = h ? `${EV_ICON.hypothesis} hypothesis ${e(id)}` : key.startsWith('t:') ? `the baseline, made in turn ${e(id)} <span class="sm">(cited by no hypothesis yet)</span>` : id === 'X0' ? 'the baseline, before the first turn' : `${EV_ICON.experiment} exploration ${e(id)}`;
    const win = it => (it.t_from != null || it.t_to != null ? ` from ${it.t_from ?? 2} s to ${it.t_to ?? 'the end'}` : '');
    const card = it => {
      if (it.kind === 'instrument') return EV.insCard(it);
      if (it.kind === 'probe') return `<div class="ms-c" data-kind="probe"><p><b>A finer record of ${e(it.run)}</b> <span class="sm">· ${EV.link(it.id)}, the tool probe</span></p>`
        + (it.err ? `<p class="sm">Refused: ${e(it.err.slice(0, 220))}</p>` : `<p class="sm">The same simulation run again with taps that only listen${it.every ? `, a sample every ${e(it.every)} s` : ''}: ${e(it.samples ?? '–')} samples of ${(it.columns || []).length} quantities (${e((it.columns || []).join(', ') || it.colText || '')}${it.ports ? ` · each switch port’s own columns for ${it.ports.length} ports` : ''}). The run came out the same: ${it.same ? 'yes' : 'no'}.</p>`) + '</div>';
      const def = `<b>${e(EV.MEAS_STAT[it.stat] || it.stat)}</b> <code>${e(it.of)}</code>${e(EV.measOver(it))}${e(win(it))}${it.level != null ? ` <span class="sm">(level ${e(it.level)})</span>` : ''}`;
      if (it.kind === 'defined') return `<div class="ms-c" data-kind="defined"><p><b>${e(it.name)}</b> = ${def} <span class="sm">· defined by its experiment ${EV.link(it.exp)}: computed for each of its simulations</span></p>`
        + `<table class="ms-t"><tbody>${it.values.map(v => `<tr><td>${EV.link(v.sim)} ${e(v.label || '')} <span class="sm">${e(v.run || '')}</span></td><td class="ms-v">${e(EV.measNum(v.value))}${v.which ? ` <span class="sm">${e(v.which)}</span>` : ''}</td></tr>`).join('')}</tbody></table></div>`;
      return `<div class="ms-c" data-kind="measure"><p>${def} on ${e(it.run)} <span class="sm">· ${EV.link(it.id)}, the tool measure</span></p>`
        + (it.err ? `<p class="sm">Refused: ${e(it.err.slice(0, 260))}</p>` : (it.items != null ? `<p><span class="ms-v">${e(EV.measNum(it.value))}</span>${it.which ? ` <b>${e(it.which)}</b>` : ''} <span class="sm">over ${e(it.items)} ${e(it.over || 'items')}</span></p>` : `<p><span class="ms-v">${e(EV.measNum(it.value))}</span> <span class="sm">from ${e(it.samples ?? '–')} samples, ${e(it.from_s ?? '–')} to ${e(it.to_s ?? '–')} s</span></p>`)) + '</div>';
    };
    const turns = [...new Set(its.map(it => it.turn))].sort((a, b) => a - b);
    const anyIns = its.some(it => it.kind === 'instrument');
    return `<h2>${anyIns ? 'Measurements and instruments' : 'Measurements'} the researcher defined <small>for ${whom}</small></h2>${h ? `<p class="sm">${e(h.question || h.text || '')}</p>` : ''}
      <p class="sm">A measurement is one the researcher defines itself on top of what a simulation records: what it computes, on which simulation, and what came out. None costs a simulation: the harness computes it from what a simulation recorded (its series, or the finer record of a probe).${anyIns ? ' An instrument is the researcher’s own measuring code: the supervisor reads it, the harness builds it and runs the stored simulation again with it in a sandbox, and keeps its record only if the simulation’s own files come out byte for byte as stored.' : ''}</p>
      ${turns.map(t => `<h3 class="ms-turn">${EV_ICON.turn} Turn ${e(t)}</h3>${its.filter(it => it.turn === t).map(card).join('')}`).join('') || '<p class="sm">None.</p>'}`;
  },
  // an instrument's fate in a few words: kept on which runs, or where it stopped
  insFate(it) {
    const o = it.outcome || {}, kept = (o.runs || []).filter(r => r.kept).map(r => r.run);
    return o.text ? 'refused before it was built' : it.review && it.review.decision === 'sent_back' ? 'sent back by the supervisor' : o.refused ? 'not run' : o.build && o.build !== 'ok' ? 'did not build'
      : kept.length ? 'kept on ' + kept.join(', ') : (o.runs || []).length ? 'thrown away' : 'not run';
  },
  // an instrument's card: its sentence, its code, the supervisor's two answers, the build and each run's proof
  insCard(it) {
    const e = EV.e, o = it.outcome || {}, rv = it.review, yes = v => v ? 'yes' : 'no';
    const rep = it.reproduces ? `<p class="sm">The known number it must give first: ${e(EV.MEAS_STAT[it.reproduces.stat] || it.reproduces.stat)} <code>${e(it.reproduces.of)}</code> of its record${it.reproduces.where ? ' where ' + e(it.reproduces.where) : ''} = ${e(EV.MEAS_STAT[(it.reproduces.equals || {}).stat] || (it.reproduces.equals || {}).stat)} <code>${e((it.reproduces.equals || {}).of)}</code> of ${e((it.reproduces.equals || {}).record)}${(it.reproduces.equals || {}).where ? ' where ' + e(it.reproduces.equals.where) : ''}</p>`
      : `<p class="sm">No known number: ${e(it.none_because || '–')}</p>`;
    const runs = (o.runs || []).map(r => `<tr><td>${e(r.run)}</td><td>${r.kept ? `kept: ${e(r.rows)} rows, columns ${e((r.columns || []).join(', '))}${r.known ? `; known number ${e(EV.measNum(r.known.its))} against ${e(EV.measNum(r.known.known))}` : ''}` : `not kept: ${e(r.why || '')}`}</td></tr>`).join('');
    return `<div class="ms-c" data-kind="instrument"><p><b>The instrument ${EV.link(it.name)}</b>: ${e(it.says || '')} <span class="sm">· its reading ${EV.link(it.id)}${it.every ? `, a tick every ${e(it.every)} s` : ''}; on ${e((it.runs || []).join(', ') || 'no run')}</span></p>`
      + `<p class="sm"><b>${e(EV.insFate(it))}</b></p>`
      + (rv ? `<p class="sm">The supervisor (${EV.link(rv.id)}): only reads ${yes(rv.only_reads)}, measures what it says ${yes(rv.measures_what_it_says)}: ${e(rv.because || '')}</p>` : '')
      + (o.text ? `<p class="sm">The text check: ${e(o.text)}</p>` : '') + (o.refused ? `<p class="sm">${e(o.refused)}</p>` : '')
      + (o.build && o.build !== 'ok' ? `<details><summary class="sm">What the compiler said</summary><pre class="ms-code">${e(o.build)}</pre></details>` : '')
      + rep + (runs ? `<table class="ms-t"><tbody>${runs}</tbody></table>` : '')
      + `<details><summary class="sm">Its code (${e(String(it.code || '').length)} characters)</summary><pre class="ms-code">${e(it.code || '')}</pre></details></div>`;
  },
  measIcon: () => `<svg class="ms-ic" viewBox="0 0 18 13" width="20" height="15" aria-hidden="true">${EV.measBadge(0.3, 0.5)}</svg>`,
});
