// The set-up form of the third kind of system (2026-11-30, the operator: "Go for 2"): an RDMA data-center network, a two-level fat tree,
// simulated by Jakob's ns-3 (RdmaHw, QbbNetDevice, SwitchNode, SwitchMmu). The settings and what each is come from the server
// (GET ../api/rdma, which reads harness/rdma.py: the one list); each setting is fixed or left to the AI, with its range or its choices and the
// line the AI reads. A brief is saved through POST ../api/brief and started through POST ../api/session, as the other two forms do.
// The drawing of the network is EV.rdmaSvg (evidence_system.js), the same one a session's page shows.
const BRIEF_RDMA = {
  ctx: null, node: null, S: null, s: null, was: null,
  async mount(host, ctx) {
    const R = BRIEF_RDMA; R.ctx = ctx;
    if (!R.node) {
      R.node = document.createElement('div'); R.node.className = 'be rd';
      R.node.addEventListener('input', R.input); R.node.addEventListener('change', R.input); R.node.addEventListener('click', R.click);
    }
    if (R.node.parentNode !== host) host.appendChild(R.node);
    if (!R.S) { R.node.innerHTML = '<p class="sm">Loading the settings of the RDMA simulator…</p>'; R.S = await EV.json('../api/rdma'); if (!R.S || !R.S.settings) { R.node.innerHTML = '<p class="sm">The settings of the RDMA simulator could not be read (GET ../api/rdma).</p>'; R.S = null; return; } }
    const from = ctx.from || null;
    if (!R.s || from !== R.was) {
      R.was = from;
      if (from) return R.openFrom(from);
      const saved = (ctx.st || {}).rdma_briefs || [];
      if (saved.length) return R.open(saved.includes('long-cable') ? 'long-cable' : saved[0]);
      R.s = R.fresh(); R.s.ai = {}; return R.draw();
    }
    R.draw();
  },
  // a form with every setting at the simulator's default, nothing left to the AI
  fresh() {
    const R = BRIEF_RDMA, vals = {};
    Object.entries(R.S.settings).forEach(([k, d]) => { vals[k] = String(d.default); });
    return { base: '', orig: '', from: '', id: '', vals, ai: {}, task: '', taskAuto: true, description: '', descAuto: true, holdBefore: false, sizeBefore: false, goal: 'given', measure: 'goodput_frac', dir: 'max', conds: '', tol: '', sims: '12', per: '4', more: false, msg: null, busy: '' };
  },
  fromBrief(b) {
    const R = BRIEF_RDMA, s = R.fresh(), kn = b.knobs || {};
    Object.entries(b.system || {}).forEach(([k, v]) => { if (k in s.vals) s.vals[k] = String(v); });
    // a brief saved before the simulator's fixes (2026-12-02) runs as it did (later_old); open() then sets the fixes for a new session
    s.olds = Object.keys(R.S.later_old || {}).filter(k => k in s.vals && !(k in (b.system || {})) && !(k in kn));
    s.olds.forEach(k => { s.vals[k] = String(R.S.later_old[k]); });
    // settings added later that a saved brief keeps as it ran (later_keep, 2026-12-03): no message, the brief opens unchanged
    Object.keys(R.S.later_keep || {}).forEach(k => { if (k in s.vals && !(k in (b.system || {})) && !(k in kn)) s.vals[k] = String(R.S.later_keep[k]); });
    Object.entries(kn).forEach(([k, q]) => {
      if (!(k in s.vals) || !q || typeof q !== 'object') return;
      s.vals[k] = String(q.default);
      s.ai[k] = { on: true, min: q.min == null ? '' : String(q.min), max: q.max == null ? '' : String(q.max), def: String(q.default), choices: Array.isArray(q.choices) ? q.choices.map(String) : null, meaning: q.meaning || '' };
    });
    const g = b.goal || {};
    s.goal = g.kind === 'given' ? 'given' : 'open';
    if (g.target) { s.measure = g.target.measure || s.measure; s.dir = g.target.direction || 'max'; }
    s.conds = (g.conditions || []).join('\n'); s.tol = g.tolerance == null ? '' : String(g.tolerance);
    s.sims = String((b.limits || {}).simulations || 12); s.per = String((b.limits || {}).simulations_per_experiment || 4);
    s.description = b.description || ''; s.descAuto = !b.description || b.description === R.descText(s);
    // a brief saved before a sentence of the form existed (2026-12-04: selective_repeat's hold, holdBefore; the size of a packet, sizeBefore): it
    // opens as saved, and its description still follows the form without those sentences until the operator adds them (the button beside it)
    if (!s.descAuto) {
      for (const [hb, sb] of [[false, true], [true, false], [true, true]]) {
        if (hb && !R.holdSays(s)) continue;
        s.holdBefore = hb; s.sizeBefore = sb;
        if (b.description === R.descText(s)) { s.descAuto = true; break; }
      }
      if (!s.descAuto) { s.holdBefore = false; s.sizeBefore = false; }
    }
    s.task = b.task || ''; s.taskAuto = !b.task || b.task === EV.taskText(b);
    s.more = Object.keys(kn).some(k => ['dcqcn', 'hpcc'].includes((R.S.settings[k] || {}).group));
    return s;
  },
  async open(id) {
    const R = BRIEF_RDMA, b = await EV.json(`../briefs/${encodeURIComponent(id)}.json?t=${Date.now()}`);
    if (!b || b.program !== 'rdma') { R.s = R.fresh(); R.s.msg = { bad: true, text: `briefs/${id}.json could not be read as a brief of an RDMA network.` }; return R.draw(); }
    R.s = R.fromBrief(b); R.s.base = id; R.s.orig = JSON.stringify(R.toBrief(id));
    if (R.s.olds.length) {
      const was = R.s.olds.map(k => `${k} ${R.S.later_old[k]}`).join(' and '), now = R.s.olds.map(k => `${k} ${R.S.settings[k].default}`).join(' and ');
      R.s.olds.forEach(k => { R.s.vals[k] = String(R.S.settings[k].default); });
      R.s.msg = { text: `${id} was saved before the simulator's fixes (2026-12-02): as saved it runs with ${was}. For a new session the form sets ${now} (a new brief: give it a name); set them back to run ${id} as it was.` };
    }
    R.draw();
  },
  async openFrom(sid) {
    const R = BRIEF_RDMA, m = await EV.json(`../sessions/${encodeURIComponent(sid)}/session.json`), g = m && m.given;
    if (!g || g.program !== 'rdma') { R.s = R.fresh(); R.s.msg = { bad: true, text: `Session ${sid} is not on an RDMA network: it cannot fill this form.` }; return R.draw(); }
    const saved = new Set((R.ctx.st || {}).rdma_briefs || []);
    let id = `${g.id}-again`.slice(0, 56), n = 1; while (saved.has(id)) id = `${g.id}-again`.slice(0, 54) + '-' + (++n);
    R.s = R.fromBrief({ ...g, description: g.description }); R.s.from = sid;
    // a session of the change-fixed mode keeps the task the harness wrote for it, with the mode's clause: the copy gets the harness's sentence again, which names
    // the opened settings only if the copy runs in the mode (2026-12-11: else a copy with the mode off told the researcher it may change fixed settings)
    if (m.flags && m.flags.change_fixed === true && g.task && g.task === EV.taskText(g, false, Object.keys(m.flags.fixed_open || {}))) { R.s.task = ''; R.s.taskAuto = true; } R.s.id = id; R.s.description = ''; R.s.descAuto = true; R.s.holdBefore = false; R.s.sizeBefore = false;
    // the session's run settings too, as the two-host form does (brief_editor.js openFrom): its agents' models, who rules, draft, baseline
    // (2026-12-01: a copy of s073, both agents local, came up with the supervisor's default, DeepSeek V4 Flash)
    const f = m.flags || {}, nw = EV.nw;
    nw.budget = ''; nw.draft = f.draft || 'on'; nw.tokens = f.max_tokens == null ? '' : String(f.max_tokens); nw.temp = f.temperature == null ? '' : String(f.temperature);
    nw.baseline = f.baseline !== false && f.baseline !== 'off'; nw.arm = f.arm === 'supervised' ? 'supervised' : 'hypotheses'; nw.resmodel = EV.resModelOf(f); nw.supmodel = EV.supModelOf(f); nw.norival = true; nw.ideas = true; nw.testlook = f.test_look === true; nw.lookfor = f.look_for === true; nw.shownread = f.shown_by_reading === true; nw.runstart = f.run_start === true; nw.findingsall = f.findings_all === true; nw.closebyidea = f.close_by_idea === true; nw.trim = f.trim === true; nw.onename = f.one_name === true; nw.reptree = f.report_tree === true; nw.records = f.records === true; nw.instruments = f.instruments === true; EV.swFrom(f, nw); nw.notebook = f.notebook === 'on' ? 'on' : 'off'; nw.changefixed = true;   /* every new session (the operator, 2026-12-13: "Switch --change-fixed on for every new session"), as no rival */ nw.picture = f.picture === true;
    R.s.msg = { text: `Filled in from session ${sid} (its brief ${g.id}); it is saved under a new name, with the session's settings of its agents.` }; R.draw();
  },
  // a value as the brief holds it: a whole number, a number, or a text
  num(k, v) { const d = BRIEF_RDMA.S.settings[k]; if (!d) return v; const t = String(v).trim(); if (d.kind === 'int') return /^-?\d+$/.test(t) ? parseInt(t, 10) : t; if (d.kind === 'number') return t !== '' && !isNaN(Number(t)) ? Number(t) : t; return t; },
  // the description the AI reads, written from the form until the operator writes their own; {name} is filled by the harness with the value,
  // or reads "the knob name" for a setting the AI may change (harness/tools.py, check_brief)
  descText(s) {
    const R = BRIEF_RDMA, two = new Set(String(s.vals.leafSites || '')).size > 1;
    return (R.pauseOf(s) === 'on' ? 'A lossless RDMA' : 'An RDMA') + ' data-center network, a two-level fat tree: {spines} spine switches and {leaves} leaf switches, every leaf joined to every spine by one cable, '
      + 'and {hostsPerLeaf} servers under each leaf. A server\'s link carries {hostGbps} Gb/s, a leaf-spine link {fabricGbps} Gb/s. '
      // the size of a packet (2026-12-04, the operator: "add the packet size to the description"): the program's mtu, the data a packet carries
      + (s.sizeBefore ? '' : 'Each packet carries {mtu} bytes of data. ')
      + (two ? 'The switches stand in more than one site: the leaves\' sites are {leafSites} and the spines\' sites {spineSites}, one letter each, the same letter the same site. '
        + 'A leaf-spine cable within a site is {sameSiteKm} km long and one between sites {crossSiteKm} km, so a spine can have both short and long cables; '
        : 'Every leaf-spine cable is {sameSiteKm} km long; ')
      + (String(s.vals.cableKm || '').trim() ? 'some cables have lengths of their own ({cableKm}, in km); ' : '')
      + 'light takes {fiberUsPerKm} us per km of fibre. ' + R.pauseText(s) + 'each switch has {bufferMb} MB of buffer. Routing: {routing}. '
      + (R.mayBe(s, 'routing', 'adaptive_short') ? 'With adaptive_short, each packet takes, of the uplinks on paths at most {shortSlackUs} us longer (one-way delay) than the shortest path from that switch to the destination, the one with the fewest bytes queued. ' : '')
      + 'The servers send long RDMA flows (traffic {traffic}, pairs {trafficScope}, never to a server under its own leaf: {avoidSameLeaf})'
      + (!(s.ai.startSpreadUs && s.ai.startSpreadUs.on) && Number(s.vals.startSpreadUs) === 0 ? ', all starting at time 0. ' : ', each starting at a random time within the first {startSpreadUs} us. ')
      + 'A receiving card that finds a gap: {rtxMode}, with a reorder buffer of {reorderPkts} packets'
      // the loss threshold in use (2026-12-03): where it is written from the routing (lossThresholdEcmpMs above 0: new briefs, long-cable-pairs);
      // a brief saved before keeps its description as it was
      + (String(s.vals.lossRecovery) === 'ours' && Number(s.vals.lossThresholdEcmpMs) > 0 ? ('; it reports a gap as a loss once the gap is {lossThresholdMs} ms old'
        + (R.mayBe(s, 'routing', 'ecmp') ? ', {lossThresholdEcmpMs} ms with ecmp, where a flow\'s packets keep one path' : '')) : '')
      // the sender held to the receiver's buffer (2026-12-04, the operator: "say that under selective_repeat the sender is held to the receiver's
      // reorder buffer"): the program's holdSender, with ours, selective repeat and a buffer above 0 (rdma-queue-pair.cc IsWinBound)
      + (R.holdSays(s) && !s.holdBefore
        ? '. Under selective_repeat a sender is held to the receiver\'s reorder buffer: it never has more packets sent and not yet acknowledged than that buffer holds'
          + (R.mayBe0(s, 'reorderPkts') ? ' (with a buffer above 0)' : '') : '')
      + '. Each sender sets its rate by {ccMode}'
      + (String(s.vals.ownNotice) === 'yes' && R.mayBe(s, 'ccMode', 'dcqcn') ? '; with dcqcn a receiving card sends a congestion notice for a marked packet even when it sends no acknowledgement for it (at most one per 50 us a flow)' : '')
      + '. '
      + 'The network is simulated for {simTimeMs} ms; the measures count from {measureFromMs} ms to the end.';
  },
  // pause frames (2026-12-03, Mark's and Jakob's feedback, item 1): on (as every brief before), off (lossy), off_long, or 'knob' where the AI chooses
  pauseOf(s) { const a = s.ai.pfc; return a && a.on ? 'knob' : String(s.vals.pfc || 'on'); },
  pauseText(s) {
    const p = BRIEF_RDMA.pauseOf(s), hr = 'keeps headroom for what is still on its way (headroom {headroom}, at most {headroomCapKb} KB a port where it is capped, {headroomFixedKb} KB where it is fixed)';
    if (p === 'on') return 'The switches do not drop packets while they have room: a port whose queue grows too long tells the sender at the other end of its cable to pause (PFC) and ' + hr + '; ';
    if (p === 'off') return 'No port sends pause frames (PFC is off): a port keeps no headroom, the whole buffer is shared, and a port whose share of it is full drops packets; ';
    const lossy = 'keep no headroom and drop packets when their share of the buffer is full';
    if (p === 'off_long') return `The ports at both ends of a long leaf-spine cable send no pause frames, ${lossy}; every other port tells the sender at the other end of its cable to pause (PFC) when its queue grows too long and ${hr}; `;
    return `Pause frames (PFC): {pfc}. A port with pause frames tells the sender at the other end of its cable to pause when its queue grows too long and ${hr}; ports without them ${lossy}; `;
  },
  // whether a choice can be used in a simulation of the form: the fixed value, or one of the choices left to the AI
  mayBe(s, k, c) { const a = s.ai[k]; return a && a.on ? (a.choices || []).includes(c) : String(s.vals[k]) === c; },
  // whether the description says that under selective_repeat a sender is held to the receiver's reorder buffer (2026-12-04)
  holdSays(s) { const R = BRIEF_RDMA; return R.fixedIs(s, 'lossRecovery', 'ours') && R.fixedIs(s, 'holdSender', 'yes') && R.mayBe(s, 'rtxMode', 'selective_repeat') && R.mayAbove(s, 'reorderPkts', 0); },
  // a setting fixed (not left to the AI) at this value
  fixedIs(s, k, c) { const a = s.ai[k]; return !(a && a.on) && String(s.vals[k]) === String(c); },
  // whether a number can be above x in a simulation of the form (the fixed value, or a knob's maximum), and whether it can be 0
  mayAbove(s, k, x) { const a = s.ai[k]; return Number(a && a.on ? a.max : s.vals[k]) > x; },
  mayBe0(s, k) { const a = s.ai[k]; return a && a.on ? Number(a.min) <= 0 : Number(s.vals[k]) === 0; },
  toBrief(id) {
    const R = BRIEF_RDMA, s = R.s, system = {}, knobs = {};
    Object.entries(R.S.settings).forEach(([k, d]) => {
      const a = s.ai[k];
      if (a && a.on) knobs[k] = d.kind === 'choice' ? { choices: (a.choices || []).slice().sort(), default: a.def, meaning: a.meaning.trim() }
        : { min: R.num(k, a.min), max: R.num(k, a.max), default: R.num(k, a.def), meaning: a.meaning.trim() };
      else system[k] = R.num(k, s.vals[k]);
    });
    const conds = s.conds.split('\n').map(x => x.trim()).filter(Boolean);
    const goal = s.goal === 'given' ? { kind: 'given', target: { measure: s.measure, direction: s.dir }, conditions: conds, ...(s.tol.trim() ? { tolerance: Number(s.tol) } : {}) } : { kind: 'open' };
    const own = !s.taskAuto && s.task.trim() ? { task: s.task.trim() } : {};
    return { id: id == null ? s.id.trim() : id, program: 'rdma', ...own, description: s.descAuto ? R.descText(s) : s.description, system, knobs, goal,
      limits: { simulations: parseInt(s.sims, 10), simulations_per_experiment: parseInt(s.per, 10) } };
  },
  changed() { const R = BRIEF_RDMA, s = R.s; return !s.base || JSON.stringify(R.toBrief(s.base)) !== s.orig; },
  vals() { const R = BRIEF_RDMA, out = {}; Object.keys(R.S.settings).forEach(k => { const a = R.s.ai[k]; out[k] = R.num(k, a && a.on ? a.def : R.s.vals[k]); }); return out; },

  // what the cables give (2026-12-02): the largest difference in one-way delay between two routes of a pair of leaves, and the longest
  // round trip, from the cable settings; shown beside the loss threshold and the repeat of a report
  cableFigures() {
    const R = BRIEF_RDMA, v = R.s.vals, n = x => Number(x), us = n(v.fiberUsPerKm), ls = String(v.leafSites || ''), ss = String(v.spineSites || '');
    const leaves = parseInt(v.leaves, 10) || 0, spines = parseInt(v.spines, 10) || 0, own = {};
    String(v.cableKm || '').split(',').forEach(t => { const m = t.trim().match(/^L(\d+)-S(\d+)=([\d.]+)$/); if (m) own[`${m[1]}-${m[2]}`] = n(m[3]); });
    const km = (l, sp) => own[`${l}-${sp}`] ?? (ls[l] && ls[l] === ss[sp] ? n(v.sameSiteKm) : n(v.crossSiteKm));
    const host = 2 * n(v.hostCableM) / 1000 * us;
    let diff = 0, longest = 0;
    for (let a = 0; a < leaves; a++) for (let b = 0; b < leaves; b++) {
      if (a === b || !spines) continue;
      const d = []; for (let sp = 0; sp < spines; sp++) d.push((km(a, sp) + km(b, sp)) * us + host);
      diff = Math.max(diff, Math.max(...d) - Math.min(...d)); longest = Math.max(longest, Math.max(...d));
    }
    return { diffMs: diff / 1000, rttMs: 2 * longest / 1000 };
  },
  // what the switches' buffer and headroom give (2026-12-03, Mark's and Jakob's feedback, item 3), from the form's values (a setting left to the
  // AI at its default): the headroom each port gets (the program's rule, as rdma.headroom_problems), the switch with the least buffer left to
  // share, the share one congested port may fill before it pauses (or drops), (buffer - headroom - 4 KB a port) / (2^pfcShift + 1), and how
  // long that lasts at a server's link speed; what a long cable's port needs to be lossless against what it gets
  switchFigures() {
    const R = BRIEF_RDMA, v = R.vals(), n = Number, us = n(v.fiberUsPerKm), L = n(v.leaves), S = n(v.spines), H = n(v.hostsPerLeaf), wire = n(v.mtu) + 80;
    const ls = String(v.leafSites || ''), ss = String(v.spineSites || ''), own = {}, longNs = n(R.S.long_us) * 1000;
    String(v.cableKm || '').split(',').forEach(t => { const m = t.trim().match(/^L(\d+)-S(\d+)=([\d.]+)$/); if (m) own[`${m[1]}-${m[2]}`] = n(m[3]); });
    const km = (l, sp) => own[`${l}-${sp}`] ?? (ls[l] && ls[l] === ss[sp] ? n(v.sameSiteKm) : n(v.crossSiteKm));
    const pfc = String(v.pfc || 'on'), pol = String(v.headroom), cap = n(v.headroomCapKb) * 1024, fixed = n(v.headroomFixedKb) * 1024;
    const need = (gbps, ns) => gbps * ns * 3 / 8 + 4 * wire;   // bytes: 3 x rate x one-way delay, and 4 packets
    const give = (gbps, ns) => (pfc === 'off' || (pfc === 'off_long' && ns > longNs)) ? 0 : pol === 'per_cable_capped' ? Math.min(need(gbps, ns), cap) : pol === 'fixed' ? fixed : need(gbps, ns);
    const hostNs = n(v.hostCableM) / 1000 * us * 1000, fab = n(v.fabricGbps), sw = [];
    let longNeed = 0, longGot = Infinity, hasLong = false, tight = null;
    for (let l = 0; l < L; l++) { const p = Array(H).fill(give(n(v.hostGbps), hostNs)); for (let sp = 0; sp < S; sp++) p.push(give(fab, km(l, sp) * us * 1000)); sw.push([`leaf L${l}`, p]); }
    for (let sp = 0; sp < S; sp++) { const p = []; for (let l = 0; l < L; l++) p.push(give(fab, km(l, sp) * us * 1000)); sw.push([`spine S${sp}`, p]); }
    for (let l = 0; l < L; l++) for (let sp = 0; sp < S; sp++) { const ns = km(l, sp) * us * 1000; if (ns > longNs) { hasLong = true; longNeed = Math.max(longNeed, need(fab, ns)); longGot = Math.min(longGot, give(fab, ns)); } }
    const buf = n(v.bufferMb) * 1048576;
    sw.forEach(([name, p]) => { const shared = buf - p.reduce((a, b) => a + b, 0) - 4096 * p.length; if (!tight || shared < tight.shared) tight = { name, shared }; });
    const share = tight ? Math.max(0, tight.shared) / (2 ** n(v.pfcShift) + 1) : NaN, gbps = n(v.hostGbps);
    return { pfc, tight: tight ? tight.name : '', shareKb: share / 1024, absorbUs: share * 8 / (gbps * 1e3), gbps, hasLong, longNeedKb: longNeed / 1024, longGotKb: hasLong ? longGot / 1024 : NaN,
      kminKb: n(v.kminKb) * gbps / 100, kmaxKb: n(v.kmaxKb) * gbps / 100 };
  },
  size(kb) { return !isFinite(kb) ? '?' : kb >= 10240 ? `${Math.round(kb / 1024).toLocaleString('en-US')} MB` : `${Math.round(kb).toLocaleString('en-US')} KB`; },   // KB as the settings are, up to 10 MB
  // a short note inside a setting's value: the cables' figures, or what a saved brief had
  note(k) {
    const R = BRIEF_RDMA, s = R.s, old = R.S.later_old || {};
    if (k === 'lossThresholdMs' || k === 'repeatMs') {
      const c = R.cableFigures(), f = x => isFinite(x) ? x.toFixed(1) : '?';
      return ` <small class="sm">${k === 'lossThresholdMs' ? `the routes of a pair differ by up to ${f(c.diffMs)} ms` : `the longest round trip is ${f(c.rttMs)} ms`} (from the cables)</small>`;
    }
    if ((s.olds || []).includes(k) && String(s.vals[k]) !== String(old[k])) return ` <small class="sm">as saved: ${EV.e(old[k])}</small>`;
    if ((k === 'rtoUs' || k === 'nackIntervalUs') && R.mayBe(s, 'lossRecovery', 'ours')) return ` <small class="sm">not used with loss recovery ours (${k === 'rtoUs' ? 'sender resend timer' : 'repeat of a report'} instead)</small>`;
    if (!['bufferMb', 'headroom', 'headroomCapKb', 'headroomFixedKb', 'kmaxKb'].includes(k)) return '';
    const f = R.switchFigures(), z = R.size, us = x => isFinite(x) ? `${Math.round(x).toLocaleString('en-US')} µs` : '?', act = f.pfc === 'off' ? 'drops' : 'pauses';
    if (f.pfc === 'off' && k !== 'bufferMb' && k !== 'kmaxKb') return ' <small class="sm">not used: no pause frames</small>';
    if (k === 'bufferMb') return ` <small class="sm" title="(buffer − every port's headroom − 4 KB a port) / (2^pfcShift + 1): the share of the free buffer one congested port may fill before it ${act}, at ${EV.e(f.tight)}, the switch with the least buffer left to share; how long that lasts at a server's ${f.gbps} Gb/s. With several congested ports each gets less.">one congested port ${act} after about ${z(f.shareKb)}: ${us(f.absorbUs)} at ${f.gbps} Gb/s</small>`;
    if (k === 'kmaxKb') return ` <small class="sm" title="kminKb and kmaxKb are given at 100 Gb/s and scaled by a port's speed. Marking slows the senders (ECN, for dcqcn and dctcp); ${f.pfc === 'off' ? 'dropping' : 'pausing'} stops a port. With several congested ports ${f.pfc === 'off' ? 'dropping' : 'pausing'} comes sooner.">at a ${f.gbps} Gb/s port: marking from ${z(f.kminKb)}, every packet from ${z(f.kmaxKb)}; one congested port ${act} at about ${z(f.shareKb)}</small>`;
    if (k === 'headroom' && f.hasLong) return f.pfc === 'off_long' ? ' <small class="sm">the long cables have no pause frames and no headroom</small>'
      : ` <small class="sm" title="to lose nothing, a port must hold what still arrives after it says pause: 3 × its rate × its cable's one-way delay, and 4 packets">a long cable's port needs ${z(f.longNeedKb)} and gets ${z(f.longGotKb)}: ${f.longGotKb >= f.longNeedKb ? 'enough, lossless' : 'not lossless on the long cables'}</small>`;
    return '';
  },
  // a warning beside the reorder buffer: selective repeat with a buffer of 0 under adaptive routing (plans/2026-12-02-simulator-fix-plan.md, check 4)
  // (always a holder in the reorder buffer's row, so input() can refresh it without drawing the form again)
  warn(k) { return k === 'reorderPkts' ? `<span data-rdwarn>${BRIEF_RDMA.warnText()}</span>` : ''; },
  warnText() {
    const R = BRIEF_RDMA, s = R.s, a = s.ai.reorderPkts;
    if (!R.mayBe(s, 'rtxMode', 'selective_repeat') || !(R.mayBe(s, 'routing', 'adaptive') || R.mayBe(s, 'routing', 'adaptive_short'))) return '';
    const zero = a && a.on ? Number(a.min) === 0 : Number(s.vals.reorderPkts) === 0;
    return zero ? ` <small class="sm" title="With selective repeat and a reorder buffer of 0 the receiving card keeps nothing that arrives ahead of a missing packet. Under adaptive routing almost every packet arrives out of order, so almost all are thrown away and resent: 5.9 % of the ideal goodput with all cables short, every flow stopped on long-cable (checks of 2026-12-02). The honest behaviour of that setting, not a fault of the simulator.">⚠ selective repeat with a reorder buffer of 0: under adaptive routing almost every packet is thrown away and resent</small>` : '';
  },

  // ---- drawing
  row(k) {
    const R = BRIEF_RDMA, e = EV.e, d = R.S.settings[k], s = R.s, a = s.ai[k] || { on: false }, only = R.S.fixed_only.includes(k);
    const tip = `${d.says}${d.ns3 ? ` · ns-3: ${d.ns3}` : ''}`;
    const input = (f, v, kind) => d.kind === 'choice' && kind !== 'meaning'
      ? `<select data-rd="${f}" data-k="${k}">${d.rule.map(c => `<option${String(v) === c ? ' selected' : ''}>${e(c)}</option>`).join('')}</select>`
      : `<input type="${(d.kind === 'int' || d.kind === 'number') && kind !== 'meaning' ? 'number' : 'text'}"${d.kind === 'number' ? ' step="any"' : ''} data-rd="${f}" data-k="${k}" value="${e(v)}"${kind === 'meaning' ? ' placeholder="the line the AI reads about it"' : ''}>`;
    const mk = (R.S.mark_of || {})[k], M = mk && (R.S.marks || {})[mk];
    const mark = M ? ` <span class="rd-mark" title="${e(M[1])}">${e(M[0])}</span>` : '';
    const told = a.on && M ? `<small class="sm" title="${e(M[1])}">⚠ ${e(M[2])}</small>` : '';
    const fixed = `<span class="rd-v">${input('val', s.vals[k])}<span data-rdnote="${k}">${R.note(k)}</span>${R.warn(k)}</span>`;
    const free = d.kind === 'choice'
      ? `<span class="rd-v rd-ai">choices: ${d.rule.map(c => `<label><input type="checkbox" data-rd="choice" data-k="${k}" value="${e(c)}"${(a.choices || []).includes(c) ? ' checked' : ''}> ${e(c)}</label>`).join(' ')} · default ${input('def', a.def)}<span data-rdnote="${k}">${R.note(k)}</span>${told}</span>`
      : `<span class="rd-v rd-ai">from ${input('min', a.min)} to ${input('max', a.max)} · default ${input('def', a.def)}<span data-rdnote="${k}">${R.note(k)}</span>${R.warn(k)}${told}</span>`;
    return `<div class="rd-row${a.on ? ' rd-on' : ''}" data-k="${k}"><span class="rd-l" title="${e(tip)}"><b>${e(d.label)}</b>${mark}<small>${e(d.ns3 || k)}</small></span>
      ${a.on ? free : fixed}
      <label class="rd-who" title="${only ? 'the shape of the network: it stays fixed (the measures depend on it)' : 'left to the AI: it chooses a value in each simulation'}"><input type="checkbox" data-rd="ai" data-k="${k}"${a.on ? ' checked' : ''}${only ? ' disabled' : ''}> the AI may change it</label>
      ${a.on ? `<span class="rd-mean">${input('meaning', a.meaning, 'meaning')}</span>` : ''}</div>`;
  },
  // cable presets (2026-12-03, Mark's and Jakob's feedback, item 2): every leaf-spine cable at the within-site length, at the between-site length,
  // or back to the two (mixed); the site letters stay; single cables of their own length are cleared, and come back with mixed
  lens() { const s = BRIEF_RDMA.s, v = s.vals; if (!s.lens || String(v.sameSiteKm) !== String(v.crossSiteKm)) s.lens = { same: v.sameSiteKm, cross: v.crossSiteKm, cableKm: v.cableKm || '' }; return s.lens; },
  presets() {
    const R = BRIEF_RDMA, s = R.s, e = EV.e, v = s.vals, L = R.lens(), ai = ['sameSiteKm', 'crossSiteKm'].some(k => s.ai[k] && s.ai[k].on);
    if (String(L.same) === String(L.cross)) return '';
    const now = String(v.sameSiteKm) !== String(v.crossSiteKm) ? 'mixed' : String(v.sameSiteKm) === String(L.same) ? 'all short' : String(v.sameSiteKm) === String(L.cross) ? 'all long' : '';
    const b = (val, label, tip) => `<button class="cl" data-rd="preset" value="${val}" title="${e(ai ? 'the AI may change a cable length: untick it to use a preset' : tip)}"${ai ? ' disabled' : ''}>${label}</button>`;
    return `<p class="sm">Cables: ${b('short', 'all short', `every leaf-spine cable ${L.same} km (the length within a site); the sites stay; single cables of their own length are cleared`)}
      ${b('mixed', 'mixed', `${L.same} km within a site, ${L.cross} km between sites${L.cableKm ? `, single cables ${L.cableKm}` : ''}`)}
      ${b('long', 'all long', `every leaf-spine cable ${L.cross} km (the length between sites); the sites stay; single cables of their own length are cleared`)}${now ? ` · now: ${now}` : ''}</p>`;
  },
  group(g) { const R = BRIEF_RDMA; return Object.keys(R.S.settings).filter(k => R.S.settings[k].group === g).map(k => R.row(k)).join(''); },
  draw() {
    const R = BRIEF_RDMA, s = R.s, e = EV.e; if (!R.node || !s) return;
    const saved = (R.ctx.st || {}).rdma_briefs || [], G = R.S.groups;
    const opts = `<option value="">a new brief</option>${saved.map(id => `<option${id === s.base ? ' selected' : ''}>${e(id)}</option>`).join('')}`;
    const blk = (n, title, body, cls) => `<div class="st-b${cls ? ' ' + cls : ''}"><h3>${n} · ${title}</h3>${body}</div>`;
    const outs = (R.S.outputs || ['goodput_frac', 'goodput_gbps', 'local_frac', 'cross_site_frac', 'slowest_flow_frac', 'drops', 'resent_frac', 'paused_long_frac', 'paused_short_frac', 'paused_server_frac', 'max_reorder_pkts']).filter(x => x !== 'ideal_gbps');
    const aim = `<div class="rd-aim"><label><input type="radio" name="rd-goal" data-rd="goal" value="given"${s.goal === 'given' ? ' checked' : ''}> a given aim:</label>
        <select data-rd="dir">${['max', 'min'].map(x => `<option value="${x}"${s.dir === x ? ' selected' : ''}>${x === 'max' ? 'the largest' : 'the smallest'}</option>`).join('')}</select>
        <select data-rd="measure">${outs.map(x => `<option${s.measure === x ? ' selected' : ''}>${x}</option>`).join('')}</select>
        <label><input type="radio" name="rd-goal" data-rd="goal" value="open"${s.goal === 'open' ? ' checked' : ''}> open: the AI chooses its own aim</label>
        <label class="rd-wide">conditions, one a line (may be empty)<textarea data-rd="conds" rows="2">${e(s.conds)}</textarea></label>
        <label>tolerance (%)<input type="number" step="any" data-rd="tol" value="${e(s.tol)}" placeholder="1"></label></div>`;
    const lim = `<div class="be-two"><label>Simulations in all<input type="number" min="1" data-rd="sims" value="${e(s.sims)}"></label><label>In one turn<input type="number" min="1" data-rd="per" value="${e(s.per)}"></label></div>
      <p class="sm">The simulations of one turn run at the same time; one simulation of this network takes minutes, not seconds.</p>`;
    const nw = EV.nw, fl = (label, html, note) => `<div><span>${label}</span>${html}<span>${note}</span></div>`;
    const runs = `<div class="kv" id="rd-flags">${fl('draft before the answer', `<select data-ch="nw" data-k="draft"><option${nw.draft === 'on' ? ' selected' : ''}>on</option><option${nw.draft === 'off' ? ' selected' : ''}>off</option></select>`, 'default: on')}
        ${fl('baseline simulation first', `<label style="font-weight:400"><input type="checkbox" data-ch="nw" data-k="baseline"${nw.baseline ? ' checked' : ''}> run it</label>`, 'default: on')}
        ${fl('who rules on the tests', EV.armField(), 'default: a researcher and a supervisor')}
        ${fl('a rival in each test', EV.noRivalField(), 'default: ticked, no rival: the checks decide each ruling · unticked: a rival in each test · only with a supervisor')}
        ${fl('ideas', EV.ideasField(), 'default: ticked, a guess in any turn from any record, a repeat joined, the ideas listed in every turn and in the report · unticked: the chain rule · only with a supervisor')}
        ${fl('untested ideas', EV.untestedListField(), 'default: unticked · ticked (with ideas): each turn lists the open findings whose ideas have no test; a joined guess keeps its own words')}
        ${fl('the supervisor’s look after each test', EV.testLookField(), 'default: unticked · ticked (with no rival and ideas): after each ruling the supervisor says whether the result decides the whole idea, only the prediction or only a part of it; an idea is confirmed or failed only by the whole')}
        ${fl('an idea kept open', EV.keepOpenField(), 'default: unticked · ticked (with the supervisor’s look after each test): a revision does not close an idea whose only failed tests decided only the prediction; it stays open beside the new one')}
        ${fl('closing the finding a held test explains in part', EV.closePartField(), 'default: unticked · ticked (with the supervisor’s look after each test): a held test whose look says it decides only a part of the idea closes the open finding that part explains')}
        ${fl('ending when both agree', EV.bothAgreeField(), 'default: unticked · ticked (with ideas): with 4 or fewer simulations left the supervisor says once what is still missing; while simulations are left, a final report it does not agree to end with is held back with what is missing, at most twice; the report and the session say whether both agreed')}
        ${fl('readings that show an idea', EV.shownReadField(), 'default: unticked · ticked (with ideas): the researcher may name a reading on record that already shows one of its ideas holds, as a passed test would; the supervisor answers yes or no with one sentence in its next look; yes: the idea stands as shown by that reading, with the reading’s id')}
        ${fl('a reading may show an idea of the same answer', EV.shownSameField(), 'default: unticked · ticked (with readings that show an idea): the reading may show an idea given in the same answer, named by the id it is to get')}
        ${fl('the researcher’s notebook', EV.notebookField(), 'default: off · notes of the researcher’s own, shown to it in every later request, never to the supervisor')}
        ${fl('what to look for', EV.lookForField(), 'default: unticked · ticked: the researcher’s instructions say what to look at in each run before explaining a result (over time from its start, by group, by single flow or server, bad events and when) · only with a supervisor')}
        ${fl('the start of each run', EV.runStartField(), 'default: unticked · ticked: the brief’s description, as both agents read it, ends with one sentence: what happens before measuring begins is part of the experiment; the harness refuses to park a finding because it lies before the measured window, and says why')}
        ${fl('the supervisor’s findings', EV.findingsAllField(), 'default: unticked · ticked: each look of the supervisor raises as many findings as it sees, the most important first (the one that concerns the largest part of the result on top), shown to the researcher in that order · unticked: at most 2 a look')}
        ${fl('closing a finding', EV.closeByIdeaField(), 'default: unticked · ticked: only by a decision that names an idea the ideas list shows as confirmed or shown by a reading (else refused, with what is missing); the supervisor confirms each close in its next look, and on a no the finding is due again · unticked: as before')}
        ${fl('the instructions', EV.trimField(), 'default: unticked · ticked: without what each turn or the brief says again, or what only explains how the supervisor works inside (the four-principles review, item f) · unticked: as before')}
        ${fl('the final report', EV.reportTreeField(), 'default: unticked · ticked: the researcher ends with the surprise, the explanation as a tree (2 to 4 ideas with their shares, the records they rest on, one idea ruled out), a prediction and the lesson; the harness adds how each record is known, the sum of the shares and the practical answer · unticked: the final report as before')}
        ${fl('the prediction’s source', EV.predSourceField(), 'default: unticked · ticked (with the final report as a tree): the prediction names the idea its number comes from and how it follows from named records; a number that copies a stored run one setting away is sent back once, then marked')}
        ${fl('numbers in the report', EV.numCtxField(), 'default: unticked · ticked (with the final report as a tree): each record of the tree with its run, congestion control and time window; the surprise’s numbers traced to their records')}
        ${fl('an untested explanation', EV.untestedLabelField(), 'default: unticked · ticked (with the final report as a tree): the report is marked when untested ideas carry more than half of its shares')}
        ${fl('one line per setting compared', EV.reportLinesField(), 'default: unticked · ticked (with the final report as a tree): the report gets one line for each setting the session compared, what it gave and why, with its records')}
        ${fl('one name', EV.oneNameField(), 'default: unticked · ticked: the agents and this page say &quot;idea&quot; for &quot;guess&quot; and &quot;why&quot; (the records keep Y1, Y2) · unticked: as before')}
        ${fl('more records', EV.recordsField(), 'default: unticked · ticked: series and measure also read each flow’s rate over time, a table of the flows and one of the ports; measure takes a statistic over the flows or the ports (min and max say which); the probe has each switch port’s own columns')}
        ${fl('instruments', EV.instrumentsField(), 'default: unticked · ticked (with more records, the arm supervised): the researcher may write its own measuring code, which the supervisor reads and the harness builds, runs in a sandbox and proves before its record is kept')}
        ${fl('instruments explained', EV.instrExampleField(), 'default: unticked · ticked (with instruments): the instrument’s line in plain words, with a short worked example')}
        ${fl('instruments named by a run’s label', EV.runLabelsField(), 'default: unticked · ticked (with instruments): an instrument’s runs may be named by a label or by a setting only one run has; a name that fits no run is left out alone')}
        ${fl('fixed settings', EV.changeFixedField(), `default: ticked (every new session, 2026-12-13) · ticked: ${R.S.safe ? Object.keys(R.S.safe).length + ' settings the brief fixes' : 'settings the brief fixes'} (not the network’s shape) may be changed, each with a one-sentence reason; such a simulation is marked ⚑ beyond the brief · unticked: they stay as the brief fixes them`)}
        ${fl('a check as evidence beyond the brief', EV.evidenceChecksField(), 'default: unticked · ticked (with fixed settings): the report’s runs beyond the brief may name a check as their evidence, read as the simulations of its experiment')}
        ${fl('each simulation’s picture', EV.pictureField(), 'default: unticked · ticked: each simulation runs with the probe, and both agents read its picture under its line (goodput every 25 ms, drops and longest queues before and after measuring, each flow); the supervisor only for the simulations at hand')}
        ${fl('flows finished early', EV.idleNoteField(), 'default: unticked · ticked: a run’s line and each reading say when every flow finished before their window ended')}
        ${fl('settings not run yet', EV.notYetRunField(), 'default: unticked · ticked: each turn lists the brief’s settings no simulation has run yet, at the cable lengths the brief names')}
        ${fl('reorder gaps against the buffer', EV.gapLimitField(), 'default: unticked · ticked: each reorder gap the agents are shown stands beside its run’s reorder buffer, as “29609 of 262144 (11%)”')}
        ${fl('the researcher’s AI model', EV.modelField('res'), 'default: local, the model on this machine · or a model on OpenRouter')}
        ${fl('the supervisor’s AI model', EV.modelField('sup'), 'default: DeepSeek V4 Flash on OpenRouter · or local, the model on this machine · only with a supervisor')}</div>`;
    const taskNow = s.taskAuto ? EV.taskText(R.toBrief('')) : s.task;
    const task = `<label>The task the AI reads<small>written by the harness from the aim and the settings the AI may change, until you change it · a task of your own must name the aim's measure and, for a given aim, the largest or the smallest; any measure it names must be one of this brief's</small>
        <textarea data-rd="task" rows="3">${e(taskNow)}</textarea></label>${s.taskAuto ? '' : ' <button class="cl" data-rd="retask">write it from the form again</button>'}`;
    const desc = `<label>The description the AI reads<small>written from the form until you change it; a setting's name in braces is filled with its value, or reads “the knob …” where the AI may change it</small>
        <textarea data-rd="description" rows="5">${e(s.descAuto ? R.descText(s) : s.description)}</textarea></label>${s.descAuto ? '' : ' <button class="cl" data-rd="redesc">write it from the form again</button>'}${s.descAuto && ((s.holdBefore && R.holdSays(s)) || s.sizeBefore) ? ` <small class="sm">as the form wrote it before 2026-12-04: without the ${[s.sizeBefore ? 'sentence on the size of a packet' : '', s.holdBefore && R.holdSays(s) ? 'sentence that under selective_repeat a sender is held to the receiver’s reorder buffer' : ''].filter(Boolean).join(' and the ')}</small> <button class="cl" data-rd="addhold">${s.sizeBefore && s.holdBefore && R.holdSays(s) ? 'add those sentences' : 'add that sentence'}</button>` : ''}`;
    const unchanged = s.base && !R.changed();
    R.node.innerHTML = `<div class="be-top"><div><label>Start from a saved brief of an RDMA network<small>its content fills the form</small><select data-rd="open">${opts}</select></label></div>
        <label>Name of the new brief<small>needed once the form differs from the saved brief · lower-case letters, digits, - and _</small><input type="text" data-rd="id" value="${e(s.id)}" placeholder="e.g. long-cable-hpcc"></label></div>
      <p class="sm">${Object.values(R.S.marks || {}).map(m => `<span title="${e(m[1])}">${e(m[0])} ${e(m[1].split(':')[0])}</span>`).join(' · ')}: what a marked setting is; a warning shows where the AI may change one.</p>
      <div class="st rd-st">
        ${blk(1, 'the network', `<div id="rd-pic" class="ev-scroll">${EV.rdmaSvg(R.vals())}</div>${R.presets()}${R.group('network')}`, 'st-wide')}
        ${blk(2, 'the traffic', R.group('traffic'))}
        ${blk(3, 'routing and the network card', R.group('routing') + R.group('card'))}
        ${blk(4, 'the switches', R.group('switch'))}
        ${blk(5, 'the simulation', R.group('run'))}
        ${blk(6, 'more settings: DCQCN and HPCC', s.more ? R.group('dcqcn') + R.group('hpcc') : `<p class="sm">${Object.keys(R.S.settings).filter(k => ['dcqcn', 'hpcc'].includes(R.S.settings[k].group)).length} settings of the two congestion controls, at the simulator's defaults.</p>`
          + `<button class="cl" data-rd="more">${s.more ? 'hide them' : 'show them'}</button>`)}
        ${blk(7, 'the aim', aim)}
        ${blk(8, 'the limits', lim)}
        ${blk(9, 'how the AI runs', runs)}
        ${blk(10, 'what the AI is told', task + desc, 'st-wide')}
      </div>
      <p class="rd-go"><button data-rd="save"${s.busy ? ' disabled' : ''}${unchanged ? ' disabled title="the form is the saved brief: start it as it is"' : ''}>Save the brief</button>
        <button data-rd="start"${s.busy ? ' disabled' : ''}>${unchanged ? `Start a session on ${e(s.base)}` : 'Save the brief and start a session'}</button>
        ${s.busy ? `<span class="sm">${s.busy === 'start' ? 'starting…' : 'saving…'}</span>` : ''}</p>
      ${s.msg ? `<p class="${s.msg.bad ? 'rd-bad' : 'sm'}">${e(s.msg.text)}</p>` : ''}`;
    R.css();
  },
  css() {
    if (document.getElementById('rd-css')) return;
    const st = document.createElement('style'); st.id = 'rd-css';
    st.textContent = `.rd .rd-st{display:grid;grid-template-columns:1fr 1fr;gap:10px}.rd .st-wide{grid-column:1/-1}.rd .st-b{border:1px solid var(--line,#ddd);border-radius:8px;padding:8px 10px}
      .rd .st-b h3{margin:0 0 6px;font-size:var(--fs-card,15px)}.rd .rd-row{display:grid;grid-template-columns:minmax(150px,1fr) minmax(150px,1.4fr) auto;gap:4px 8px;align-items:center;padding:3px 0;border-bottom:1px dotted var(--line,#e4e4e4)}
      .rd .rd-row small{display:block;color:var(--muted,#777);font-size:var(--fs-note,12px)}.rd .rd-on{background:var(--hl,#f6f3ff)}.rd .rd-mean{grid-column:1/-1}.rd .rd-mean input{width:100%}
      .rd .rd-v input[type=number]{width:7em}.rd .rd-ai input[type=number]{width:6em}.rd .rd-who{font-weight:400;white-space:nowrap}.rd .rd-aim{display:flex;flex-wrap:wrap;gap:6px 12px;align-items:center}
      .rd .rd-wide{flex-basis:100%}.rd .rd-wide textarea{width:100%}.rd textarea{width:100%}.rd .rd-bad{color:var(--bad,#b00020)}.rd .rd-go{margin-top:10px}.rd .rd-go button{margin-right:8px}
      @media (max-width:700px){.rd .rd-st{grid-template-columns:1fr}.rd .rd-row{grid-template-columns:1fr}}`;
    document.head.appendChild(st);
  },

  // ---- what the reader does
  input(ev) {
    const R = BRIEF_RDMA, t = ev.target, s = R.s, f = t.dataset && t.dataset.rd, k = t.dataset && t.dataset.k; if (!f || !s) return;
    if (f === 'open') { if (ev.type !== 'change') return; return t.value ? R.open(t.value) : (R.s = { ...R.fresh(), ai: {}, msg: null }, R.draw()); }
    if (f === 'val') { s.vals[k] = t.value; }
    else if (f === 'ai') { if (ev.type !== 'change') return; const d = R.S.settings[k];
      s.ai[k] = t.checked ? { on: true, min: d.kind === 'choice' ? '' : String(d.rule[0] <= Number(s.vals[k]) ? d.rule[0] : s.vals[k]), max: d.kind === 'choice' ? '' : String(d.rule[1]), def: s.vals[k], choices: d.kind === 'choice' ? d.rule.slice() : null, meaning: d.says } : { on: false };
      if (!t.checked && s.ai[k]) { delete s.ai[k]; }
      return R.draw(); }
    else if (['min', 'max', 'def', 'meaning'].includes(f)) { s.ai[k][f] = t.value; if (f === 'def') s.vals[k] = t.value; }
    else if (f === 'choice') { const a = s.ai[k], set = new Set(a.choices || []); if (t.checked) set.add(t.value); else set.delete(t.value); a.choices = R.S.settings[k].rule.filter(c => set.has(c));
      const say = ((R.S.choice_says || {})[k] || {})[t.value], line = say ? `${t.value}: ${say}` : '';
      if (line && t.checked && !new RegExp('(^|; )' + t.value + ':').test(a.meaning)) a.meaning = a.meaning.trim() ? `${a.meaning.trim()}; ${line}` : line;
      if (line && !t.checked) a.meaning = a.meaning.split('; ').filter(x => x !== line).join('; ');
      const m = R.node.querySelector(`input[data-rd=meaning][data-k="${k}"]`); if (m) m.value = a.meaning; }
    else if (f === 'goal') { s.goal = t.value; }
    else if (['measure', 'dir', 'conds', 'tol', 'sims', 'per', 'id'].includes(f)) { s[f] = t.value; }
    else if (f === 'description') { s.description = t.value; s.descAuto = false; }
    else if (f === 'task') { s.task = t.value; s.taskAuto = false; }
    if (R.S.settings[k] && R.S.settings[k].group === 'network') { const p = R.node.querySelector('#rd-pic'); if (p) p.innerHTML = EV.rdmaSvg(R.vals()); }
    if (s.descAuto && f !== 'description') { const d = R.node.querySelector('textarea[data-rd=description]'); if (d) d.value = R.descText(s); }
    if (s.taskAuto && f !== 'task') { const x = R.node.querySelector('textarea[data-rd=task]'); if (x) x.value = EV.taskText(R.toBrief('')); }
    const w = R.node.querySelector('[data-rdwarn]'); if (w) w.innerHTML = R.warnText();
    R.node.querySelectorAll('[data-rdnote]').forEach(x => { x.innerHTML = R.note(x.dataset.rdnote); });
    R.paintGo();
  },
  // the two buttons as the form now stands, without drawing the form again (a field keeps its cursor)
  paintGo() {
    const R = BRIEF_RDMA, s = R.s, e = EV.e, unchanged = s.base && !R.changed(), sv = R.node.querySelector('button[data-rd=save]'), st = R.node.querySelector('button[data-rd=start]');
    if (sv) { sv.disabled = !!s.busy || !!unchanged; sv.title = unchanged ? 'the form is the saved brief: start it as it is' : ''; }
    if (st) st.textContent = unchanged ? `Start a session on ${s.base}` : 'Save the brief and start a session';
  },
  click(ev) {
    const R = BRIEF_RDMA, t = ev.target.closest('button[data-rd]'); if (!t) return; const f = t.dataset.rd, s = R.s;
    if (f === 'more') { s.more = !s.more; return R.draw(); }
    if (f === 'preset') { const L = R.lens(), v = s.vals; if (t.value === 'mixed') { v.sameSiteKm = L.same; v.crossSiteKm = L.cross; v.cableKm = L.cableKm; } else { v.sameSiteKm = v.crossSiteKm = t.value === 'short' ? L.same : L.cross; v.cableKm = ''; } return R.draw(); }
    if (f === 'redesc') { s.descAuto = true; s.description = ''; return R.draw(); }
    if (f === 'addhold') { s.holdBefore = false; s.sizeBefore = false; return R.draw(); }
    if (f === 'retask') { s.taskAuto = true; s.task = ''; return R.draw(); }
    if (f === 'save' || f === 'start') return R.save(f === 'start');
  },
  async save(start) {
    const R = BRIEF_RDMA, s = R.s, unchanged = s.base && !R.changed();
    s.busy = start ? 'start' : 'save'; s.msg = null; R.draw();
    try {
      let id = s.base;
      if (!unchanged) { const b = R.toBrief(); if (!b.id) throw new Error('give the new brief a name (lower-case letters, digits, - and _)'); await R.ctx.post('../api/brief', { brief: b }); id = b.id; s.base = id; s.orig = JSON.stringify(R.toBrief(id)); s.id = ''; if (R.ctx.after) await R.ctx.after(); }
      if (!start) { s.busy = ''; s.msg = { text: `Saved as briefs/${id}.json.` }; return R.draw(); }
      // no scheduler in this network: the scheduling policy is not used, and share is the one the loop accepts for it
      const r = await R.ctx.post('../api/session', { brief: id, ...R.ctx.flags(), policy: 'share' }); s.busy = ''; s.msg = { text: `Session ${r.id} started on ${id}.` }; R.draw();
      return R.ctx.started ? R.ctx.started(r.id) : null;
    } catch (x) { s.busy = ''; s.msg = { bad: true, text: `${start ? 'Not started' : 'Not saved'}: ${x.message}` }; R.draw(); }
  },
};
