// The experiment panel (the batch: its tests, its simulations, one chart on request) and the result panel of one simulation (settings
// against the control, measurements against the control, the time charts of the run page with their shared time
// marker, PNG / CSV export, a second run to compare). afterDraw draws the Chart.js charts once the HTML is in place.
// ======================================================================================================
Object.assign(EV, {
  series: {},  // "session/run" -> the columns of series.csv, or 'none'
  goal: g => (!g ? 'not recorded' : typeof g !== 'object' ? String(g) : g.target ? `${g.target.direction === 'min' ? 'smallest' : 'largest'} ${g.target.measure}${(g.conditions || []).length ? ' while ' + g.conditions.join(' and ') : ''}${g.tolerance != null ? ` · tolerance ${g.tolerance}%: two results closer than this count as equal` : ''}` : JSON.stringify(g)),
  expBtns: id => `<div class="exp">save <button data-act="export" data-id="${id}" data-x="png">PNG</button> <button data-act="export" data-id="${id}" data-x="csv">CSV</button></div>`,
  chartJs() {  // Chart.js from the CDN, once; the page is drawn again when it arrives
    if (window.Chart) return true; if (EV.cj) return false; EV.cj = 'loading';
    const s = document.createElement('script'); s.src = window.EV_EXPORT ? EV_EXPORT.chart || 'not-in-this-export.js' : TASK_VIEW.CDN;  // an exported copy has its own copy of the library, or none
    s.onload = () => { EV.cj = 'ready'; EV.draw(); }; s.onerror = () => { EV.cj = 'failed'; EV.draw(); }; document.head.appendChild(s); return false;
  },

  canvas(kind, id, wide) {  // the place of a chart that afterDraw draws: of a test, or of a whole experiment
    const cid = `ev-c-${kind}-${id}`;
    return window.Chart ? `<div class="cv" style="height:240px"><canvas id="${cid}" data-chart="${kind}" data-id="${EV.e(id)}"${wide ? ' data-wide="1"' : ''}></canvas></div>${EV.expBtns(cid)}` : (EV.chartJs(), `<p class="sm">${EV.cj === 'failed' ? 'The chart library is not available here, so this chart is not drawn.' : 'Loading the chart library…'}</p>`);
  },
  // an experiment: the batch of simulations planned in one turn, the tests run in it, and all its simulations
  expPanel(id) {
    const M = EV.M, S = EV.s, e = EV.e, x = M.expById[id]; if (!x) return `<p class="sm">${e(id)}: ${EV.nr}</p>`;
    const ctl = x.sims.find(s => s.label === x.control), ts = M.tests.filter(t => t.exp === id), simK = Math.max(0, ...x.sims.map(s => M.recStep[s.id] ?? 0)), n = x.sims.length;
    const diff = s => (ctl && s !== ctl ? Object.keys(s.params).filter(q => JSON.stringify(s.params[q]) !== JSON.stringify(ctl.params[q])).map(q => `${q} ${s.params[q]}`).join(', ') || 'same as the control' : s === ctl ? '<b>the control</b>' : EV.nr);
    const what = x.by === 'harness' ? `The baseline, run by the harness before the first turn: ${e(x.question || 'every setting at its default')}.`
      : ts.length ? `The batch of ${n} simulation${n === 1 ? '' : 's'} the model planned in turn ${x.turn}, for ${ts.length} ${EV.term('Test', ts.length === 1 ? 'test' : 'tests')}. Varied: ${e(x.varied.join(', ') || 'not recorded')}; control: ${e(x.control || 'not recorded')}.`
      : `An exploration: a batch of ${n} simulation${n === 1 ? '' : 's'} with no tests. Its question: ${e(x.question || 'not recorded')} Varied: ${e(x.varied.join(', ') || 'not recorded')}.`;
    const span = (k, html) => `<span data-step="${k}">${html}</span>`, pc = v => (typeof v === 'number' ? (+(100 * v).toPrecision(4)) + ' %' : '–');
    const rows = ts.map(T => { const kc = T.check ? M.recStep[T.check.id] ?? simK : simK, v = T.verdict;
      return `<tr class="pick" data-act="open" data-t="test" data-id="${e(T.id)}"><td>${EV_ICON.test} <b>${e(T.hyp)}</b></td><td>${e(EV.compared(T))}</td><td>${span(kc, T.check ? EV.checkRes(T.check) : T.rule ? 'not checked' : '–')}</td>
        <td>${v ? span(M.recStep[v.id] ?? kc, `${v.id} ${EV.verdictRes(v.result)}${EV.contradicts(v, T.check ? [T.check] : []) ? ' ' + EV.warn('', 'the verdict disagrees with its check') : ''}`) : 'no verdict'}</td></tr>`; }).join('');
    const two = EV.isRdma(M.brief) ? EV.rdmaTwo(M.brief) : EV.net(M.brief) ? EV.netTwo(M.brief) : null;  // a network: the two measures its aim is about, in the place of UDP loss and TCP goodput
    return `<h2>${EV_ICON.experiment} ${EV.term('Experiment', 'Experiment')} ${e(x.id)} <small>turn ${x.turn} · ${e(x.by)} · the container its tests were run in</small></h2><p>${what}</p>
      ${ts.length ? `<h3>The tests in it</h3><table><thead><tr><th>test of</th><th>what was compared</th><th>${EV.term('Check', 'check')}</th><th>${EV.term('Verdict', 'verdict')}</th></tr></thead><tbody>${rows}</tbody></table>` : ''}
      <p class="sm" style="margin-top:8px"><button data-act="xchart" data-id="${e(x.id)}">${S.xchart === x.id ? 'hide the chart' : `show one measure over all ${n} simulations`}</button></p>${S.xchart === x.id ? `<div data-step="${simK}">${EV.canvas('exp', x.id)}</div>` : ''}
      <h3>Its ${EV.term('Simulation', 'simulations')}</h3>
      <table><thead><tr><th>simulation</th><th>label</th><th>settings against the control</th><th>named by the tests of</th>${two ? two.map(k => `<th class="num">${e(TH_DATA.PLAIN[k] || k)}</th>`).join('') : '<th class="num">UDP loss</th><th class="num">TCP goodput</th>'}<th>run</th></tr></thead><tbody>${x.sims.map(s => `<tr class="pick" data-act="open" data-t="sim" data-id="${e(s.id)}" data-step="${M.recStep[s.id] ?? 0}">
        <td>${EV.gkey(s.same_as ? 'sim-returned' : 'sim')}${e(s.id)}${EV.simFlag(s)}</td><td>${e(s.label)}</td><td>${diff(s)}</td><td>${ts.filter(T => T.sims.includes(s)).map(T => e(T.hyp)).join(', ') || '–'}</td>${two ? two.map(k => `<td class="num">${s.metrics && typeof s.metrics[k] === 'number' ? EV.v4(k, s.metrics[k]) : '–'}</td>`).join('') : `<td class="num">${pc((s.metrics || {}).udp_loss_frac)}</td>
        <td class="num">${s.metrics && typeof s.metrics.tcp_goodput_bps === 'number' ? EV.mb(s.metrics.tcp_goodput_bps) + ' Mbps' : '–'}</td>`}<td>${e(s.run || '')}${s.same_as ? ` <span class="sm">= ${e(s.same_as)}</span>` : ''}</td></tr>${EV.isRdma(M.brief) && EV.rdmaSignsRow ? EV.rdmaSignsRow(s, 7, M.recStep[s.id] ?? 0) : ''}`).join('')}</tbody></table>`;
  },

  TIME: [  // the run page's time charts (adrs_view.js), drawn by its TASK_VIEW._time
    { id: 'tput', title: 'Throughput per flow', unit: 'Mbps', lines: S => [['UDP', 1, S.udp.map(v => v / 1e6)], ['TCP', 2, S.tcp.map(v => v / 1e6)]] },
    { id: 'cwnd', title: 'TCP congestion window', unit: 'kB', lines: S => [['TCP window', 2, S.cwnd.map(v => v / 1e3)]] },
    { id: 'd0', title: 'Packets dropped from the UDP queue', unit: 'packets per sample', lines: S => [['UDP queue drops', 1, S.d0]] },
    { id: 'd1', title: 'Packets dropped from the TCP queue', unit: 'packets per sample', lines: S => [['TCP queue drops', 2, S.d1]] },
    { id: 'q', title: 'Packets waiting in each queue', unit: 'packets', need: S => S.q0 && S.q1, lines: S => [['UDP queue', 1, S.q0], ['TCP queue', 2, S.q1]] }],

  // where a simulation's samples over time are: a session's simulation in its runs folder, an operator run under checks/
  srcOf: s => s.src || (s.run ? `../sessions/${EV.M.id}/runs/${s.run}/series.csv` : null),
  // the standard result panel of one simulation: settings against a control, measurements against it, the charts over time
  // o: ctlHead (what the control is, for the heading), ctlName (the column's title), others (simulations to compare with)
  resultPanel(s, ctl, o) {
    const cmp = o.others && o.others.length && EV.cmpOf ? EV.cmpOf(s) : null, mine = !!(EV.s.cmpBy && s.id in EV.s.cmpBy);
    const e = EV.e, m = s.metrics || {}, cm = (ctl && ctl.metrics) || {}, src = EV.srcOf(s), sr = src ? EV.series[src] : null;
    const one = !!(EV.isRdma && EV.isRdma(EV.M && EV.M.brief));   // an RDMA run's charts: one to a row, their legends name up to six lines
    const keys = [...new Set(Object.keys(s.params).concat(ctl ? Object.keys(ctl.params) : []))], diff = q => ctl && q in ctl.params && JSON.stringify(s.params[q]) !== JSON.stringify(ctl.params[q]);
    const meas = Object.keys(m).filter(q => !['link_rate_bps', 'weight_udp'].includes(q)), d = (q) => { if (!ctl || typeof cm[q] !== 'number' || typeof m[q] !== 'number') return '–';
      const [u, f] = EV.unit(q), v = f(m[q]) - f(cm[q]); return (v > 0 ? '+' : v < 0 ? '−' : '±') + (+Math.abs(v).toPrecision(5)).toLocaleString('en-US') + (u ? ' ' + u : ''); };
    const show = (q, v) => { const [u, f] = EV.unit(q); return typeof v !== 'number' ? '–' : (+f(v).toPrecision(7)).toLocaleString('en-US') + (u ? ' ' + u : ''); };
    const charts = !src ? `<p class="sm">charts over time: ${EV.nr} (no run id)</p>` : sr === 'none' ? `<p class="sm">charts over time: ${EV.nr} (the run has no series.csv)</p>` : !sr || !window.Chart ? (EV.chartJs(), `<p class="sm">${EV.cj === 'failed' ? 'The chart library is not available here, so the charts over time are not drawn.' : 'Loading the charts…'}</p>`)
      : `<div class="charts" data-by="simulator"${one ? ' style="grid-template-columns:minmax(0,1fr)"' : ''}>${EV.timeDefs(sr).map(q => `<figure style="margin:0"><div class="cv" style="height:${one ? 240 : 200}px"><canvas id="th-c-${q.id}"></canvas></div>${EV.expBtns(q.id)}</figure>`).join('')}</div>`;
    const kn0 = !ctl && !s.src && EV.M && EV.M.brief ? EV.M.brief.knobs || {} : null, dflt = q => (kn0 && kn0[q] && 'default' in kn0[q] ? kn0[q].default : undefined), off0 = q => dflt(q) !== undefined && JSON.stringify(s.params[q]) !== JSON.stringify(dflt(q));
    // a simulation of a session, no control: the settings the AI may change first, beside the brief's default and the other simulations of the experiment; the fixed ones in a fold
    const peers = (o.peers || []).slice(0, 3), pv = (p, q) => (EV.simVal ? EV.simVal(p, q) : p.params[q]), pdiff = (p, q) => JSON.stringify(pv(p, q)) !== JSON.stringify(s.params[q]);
    const pcols = peers.map(p => `<th>${e(p.id)} “${e(p.label || '')}”</th>`).join(''), pcells = q => peers.map(p => `<td>${e(pv(p, q) ?? '–')}${pdiff(p, q) ? ' <span class="warnc">≠</span>' : ''}</td>`).join('');
    // a fixed setting this simulation changed (the change-fixed mode, 2026-12-11) stands in the main table, marked, beside the brief's value, with the AI's reason
    const cfs = new Map(EV.simFixed ? EV.simFixed(s).map(c => [c.k, c]) : []), cfAt = q => { const c = cfs.get(q); return c ? ` ${EV.simMark(s, true)} <span class="sm">(fixed by the brief at ${e(c.was ?? '–')}${c.why ? ` · <span data-own="model">“${e(c.why)}”</span>` : ''})</span>` : ''; };
    const setTables = () => { const kk = keys.filter(q => dflt(q) !== undefined), fx = keys.filter(q => dflt(q) === undefined && !cfs.has(q)), on = q => off0(q) || peers.some(p => pdiff(p, q));
      const cfr = q => { const c = cfs.get(q), K = EV.cfKind(q); return `<tr class="diff" data-cf="${e(q)}"><td>${e(TH_DATA.KNOB[q] || q)} ${EV.simMark(s, true)}${K ? ` <span title="${e(K[1] + ' · ' + K[2])}">${e(K[0])}</span>` : ''}${c.why ? `<br><span class="sm" data-own="model">“${e(c.why)}”</span>` : ''}</td><td>${e(s.params[q] ?? c.now ?? '–')} <span class="warnc">≠</span></td><td><span class="sm">fixed by the brief at</span> ${e(c.was ?? '–')}</td>${pcells(q)}</tr>`; };
      const tr = (q, d) => `<tr class="${on(q) ? 'diff' : ''}"><td>${e(TH_DATA.KNOB[q] || q)}</td><td>${e(s.params[q] ?? '–')}${off0(q) ? ' <span class="warnc">≠</span>' : ''}</td>${d ? `<td>${e(dflt(q))}</td>` : ''}${pcells(q)}</tr>`;
      return `<table data-set="knobs"><thead><tr><th>setting</th><th>this simulation</th><th>the brief’s default</th>${pcols}</tr></thead><tbody>${kk.map(q => tr(q, true)).join('')}${[...cfs.keys()].map(cfr).join('')}</tbody></table>
        ${fx.length ? `<details class="set-fixed" data-set="fixed"${fx.some(on) ? ' open' : ''}><summary>the ${fx.length} other settings, fixed by the brief: ${EV.cfOn && EV.cfOn() ? 'fixed unless the AI gave a reason' : 'the AI may not change them'}${fx.some(on) ? ' <span class="warnc">some differ</span>' : ''}</summary><table><thead><tr><th>setting</th><th>this simulation</th>${pcols}</tr></thead><tbody>${fx.map(q => tr(q, false)).join('')}</tbody></table></details>` : ''}`; };
    return `${o.chartsOnly ? '' : `<div class="ev-top"><div><h3>Settings${ctl ? ' · against ' + o.ctlHead : ''}</h3>${ctl ? '' : kn0 ? `<p class="sm">first the settings the AI may change, beside the brief’s default${peers.length ? ` and the other simulation${peers.length > 1 ? 's' : ''} of ${e(s.exp)}` : ''}; the fixed ones folded below${cfs.size ? `; ${EV.simMark(s)}: ${cfs.size === 1 ? 'one setting the brief fixes was' : cfs.size + ' settings the brief fixes were'} changed by the AI, with its reason, and stand${cfs.size === 1 ? 's' : ''} with them` : ''}</p>` : `<p class="sm">the experiment's control: ${EV.nr}</p>`}
          ${!ctl && kn0 ? setTables() : `<table><thead><tr><th>setting</th><th>this simulation</th><th>${e(o.ctlName || (kn0 ? 'the brief’s default' : 'control'))}</th></tr></thead><tbody>${keys.map(q => `<tr class="${diff(q) || off0(q) ? 'diff' : ''}"><td>${e(TH_DATA.KNOB[q] || q)}</td><td>${e(s.params[q] ?? '–')}${diff(q) || off0(q) ? ' <span class="warnc">≠</span>' : ''}${cfAt(q)}</td><td>${ctl ? e(ctl.params[q] ?? '–') : dflt(q) !== undefined ? e(dflt(q)) : '<span class="mut" title="fixed by the operator: the AI may not change it">fixed</span>'}</td></tr>`).join('')}</tbody></table>`}</div>
        <div><h3>Measurements${ctl && ctl.metrics ? ' · difference from the control' : ''}</h3><table><thead><tr><th>measure</th><th class="num">value</th>${ctl && ctl.metrics ? '<th class="num">− control</th>' : ''}</tr></thead><tbody>${meas.map(q => `<tr><td>${e(TH_DATA.PLAIN[q] || q)}</td><td class="num">${show(q, m[q])}</td>${ctl && ctl.metrics ? `<td class="num">${s === ctl ? 'the control' : d(q)}</td>` : ''}</tr>`).join('') || `<tr><td colspan="3">${EV.nr}</td></tr>`}</tbody></table>${EV.rdmaSignsBlock ? EV.rdmaSignsBlock(s) : ''}</div></div>`}
      ${o.chartsOnly ? `<div class="sp" data-sp="time"><h3 class="sp-h sp-n"><span class="ch-n">3</span>Over time <span class="sm">a sample every 0.1 s of the whole run</span></h3>` : '<h3>Over time</h3>'}
      ${o.others && o.others.length ? `<p class="sm"><label>Compare with <select data-ch="cmp" data-sim="${e(s.id)}"><option value=""${cmp ? '' : ' selected'}>no second simulation</option>${o.others.map(q => `<option value="${e(q.id)}"${cmp === q ? ' selected' : ''}>${e(`${q.id} · ${q.label || ''} · run ${q.run}`)}</option>`).join('')}</select></label> (drawn dashed${cmp && !mine ? `; ${e(s.exp)} sets this simulation against it` : ''}) · ${EV.flowsSay()}</p>` : `<p class="sm">${EV.flowsSay()}</p>`}${charts}${o.chartsOnly ? '</div>' : ''}`;
  },
  simPanel(id) {
    const M = EV.M, e = EV.e, s = M.simById[id]; if (!s) return `<p class="sm">${e(id)}: ${EV.nr}</p>`;
    const x = M.expById[s.exp], ctl = x && x.sims.find(q => q.label === x.control);
    // how the simulator was started: the program (its name is kept in objects.json, checked against harness/tools.py) and the options this run recorded
    const run = (EV.files.index || []).find(q => q.id === s.run), prog = (EV.OB && EV.OB.program) || null, took = x && x.ts && s.ts && !s.same_as ? Math.round((new Date(s.ts) - new Date(x.ts)) / 1000) : null;
    const cmd = !run || !run.params ? '' : `<details class="sim-cmd" id="sim-cmd"><summary>How ns-3 was started${took != null ? ` <span class="sm">· the simulations of ${e(x.id)} came back ${EV.liveClock(took * 1000)} after the experiment was recorded</span>` : ''}</summary>
      ${EV.isRdma(EV.M.brief) ? `<p><code data-exact="1" id="sim-cmd-line">${e(`ns3.43-longcable-optimized ${Object.entries(run.params).map(([k, v]) => `--${k}=${v}`).join(' ')}`)} --out=&lt;the run's folder&gt;</code></p>
      <p class="sm">Jakob's ns-3.43 (ns3-rdma-ooo), the setup program scratch/longcable, optimized build, with the settings run ${e(s.run)} recorded (its params.json; a choice such as go_back_n reaches the program as the number RdmaHw takes). It writes the measures (metrics.json), the record over time (series.csv) and <a href="../sessions/${e(EV.M.id)}/runs/${e(s.run)}/summary.json" target="_blank" rel="noopener">the simulator's own summary of run ${e(s.run)}</a>: every flow (its paths, delays, rate, resends, reordering) and every kind of cable (pauses, drops, headroom).</p>`
      : EV.M.brief && EV.M.brief.topology ? `<p><code data-exact="1" id="sim-cmd-line">ns3.49-net-optimized --net=&lt;the run's folder&gt;/network.txt --out=&lt;the run's folder&gt;</code></p>
      <p class="sm">ns-3.49, the program scratch/net, optimized build: it builds the network that <a href="../sessions/${e(EV.M.id)}/runs/${e(s.run)}/network.txt" target="_blank" rel="noopener">network.txt of run ${e(s.run)}</a> describes. The harness wrote that file from the brief's network, this simulation's changes to it (if any) and its settings (${e(Object.entries(run.params).map(([k, v]) => `${k}=${v}`).join(', '))}). The program prints nothing while it runs: its results are files, read when it ends. The scheduling policy does not reach the program through its options and is not shown here.</p>`
      : `<p><code data-exact="1" id="sim-cmd-line">${e(`${prog ? prog.name : 'the built program'} ${Object.entries(run.params).map(([k, v]) => `--${k}=${v}`).join(' ')}`)} --out=&lt;the run's folder&gt;</code></p>
      <p class="sm">${prog ? e(prog.says) + '. ' : ''}Rebuilt from the options run ${e(s.run)} recorded (its params.json); the program's name is the one the harness starts today. It prints nothing while it runs: its results are files, read when it ends. The scheduling policy does not reach the program through its options and is not shown here.</p>`}</details>`;
    return `<h2>${EV_ICON.simulation} ${EV.term('Simulation', 'Simulation')} ${e(s.id)}${EV.simFlag(s, true)} <small>label “${e(s.label || '')}” · run ${e(s.run || 'not recorded')} · finished ${EV.time(s.ts)}</small></h2>
      ${EV.simInFrame ? EV.simInFrame(s) : ''}${s.same_as ? `<p class="sm">${EV.gkey('sim-returned')}${x ? `${e(x.id)} asked for this setting again; ` : ''}${EV.link(s.same_as)} had already run it with the same seed, so its result was returned: nothing was run, and it was not counted against the budget.</p>` : ''}
      ${EV.simNew && EV.simNew(s, ctl) ? `<div class="sh td td-top" id="sim-why"><div class="td-l" data-sh="why"><span class="td-k">Why</span><div class="td-v">${EV.simWhy(s)}</div></div></div>${EV.simSetting(s)}${EV.simOutcome(s)}${EV.resultPanel(s, ctl, { chartsOnly: true, others: M.sims.filter(q => q.id !== s.id && q.run && !q.error) })}${EV.simRecords(s, cmd)}`
      : `${s.error ? `<p class="bad">No measurements: ${e(s.error)}</p>` : ''}${EV.simHead ? EV.simHead(s) : ''}${cmd}
      ${EV.resultPanel(s, ctl, { ctlHead: ctl ? `the control ${EV.link(ctl.id)} “${e(ctl.label)}”` : '', others: M.sims.filter(q => q.id !== s.id && q.run && !q.error), peers: EV.simPeers ? EV.simPeers(s) : [] })}`}`;
  },

  async loadSeries(sim) {
    const src = EV.srcOf(sim); if (!src || src in EV.series) return false;
    EV.series[src] = null; const t = await EV.get(src), c = t ? TH_DATA.csv(t) : null;
    EV.series[src] = c && c.t && c.t.length > 1 ? c : 'none'; return true;
  },
  // the charts over time of one simulation (and a second, dashed), once their samples are fetched; true: fetched just now, draw the page again
  async timeCharts(a, b) {
    const T = TASK_VIEW; if (!window.Chart || !a) return false; T._last = [document.getElementById('ev')]; T._P = { kind: 'evidence' };
    if ((await Promise.all([a, b].filter(Boolean).map(EV.loadSeries))).some(Boolean)) return true;
    const rdma = EV.isRdma && EV.isRdma(EV.M.brief), ms = s => (rdma && s.t ? { ...s, t: s.t.map(v => v * 1000) } : s);   // an RDMA run's record: its time in ms (a run lasts some hundred ms)
    const row = q => { const sr = q && EV.series[EV.srcOf(q)]; return sr && sr !== 'none' ? { id: q.run && q.run !== q.id ? `${q.id} (${q.run})` : q.id, series: ms(sr) } : null; };
    const A = row(a), B = row(b), defs = rdma ? EV.rdmaTime(A ? A.series : {}) : null; if (!A || !document.getElementById(`th-c-${defs ? (defs[0] || {}).id : 'tput'}`)) return false;
    T._time(defs || (A.series.cols && !A.series.udp ? EV.netTime(A.series) : EV.TIME.filter(q => !q.need || [A, B].some(r => r && q.need(r.series)))), [A, B].filter(Boolean), B); return false;
  },
  // after the HTML is in place: the charts of what is open, and the series still to be fetched
  async afterDraw() {
    const S = EV.s, M = EV.M, T = TASK_VIEW; Object.values(T._charts).forEach(c => { try { c.destroy(); } catch (q) {} }); T._charts = {};
    if (!S.sel || !window.Chart) return; T._last = [document.getElementById('ev')]; T._P = { kind: 'evidence' };
    document.querySelectorAll('#ev canvas[data-chart]').forEach(c => { const T = c.dataset.chart === 'test' ? M.testById[c.dataset.id] : null, x = M.expById[T ? T.exp : c.dataset.id]; if (!x) return;
      if (T) EV.chart(c.id, { x, sims: c.dataset.wide ? x.sims : T.sims, rules: [{ rule: T.rule, for: T.hyp }], control: c.dataset.wide ? x.control : T.control, test: T.id });
      else EV.chart(c.id, { x, sims: x.sims, rules: x.rules, control: x.control }); });
    const shown = S.sel.t === 'sim' ? M.simById[S.sel.id] : S.sel.t === 'test' && S.inset && document.getElementById('td-inset') ? M.simById[S.inset.id] : null;  // the simulation whose charts over time are on the page: the open one, or the one opened inside a test
    if (shown && await EV.timeCharts(shown, EV.cmpOf ? EV.cmpOf(shown) : null)) EV.draw();
  },
  exportChart(id, kind) { TASK_VIEW._export(id, kind); },
});
