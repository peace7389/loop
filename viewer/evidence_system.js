// The system a session investigates, as one picture at the top of its page: the two computers of the brief, each an
// outline that holds its ns-3 objects in the order a packet passes them (applications, internet stack, traffic control,
// net device), and the link between the two devices. The objects and their settings come from viewer/objects.json
// (hand-kept, checked against the scenario); the values come from this session: its brief's fixed settings and each
// knob's default, or the settings of the simulation the reader opened last. A click on an object shows it beside the
// picture, inside this card: its settings, what the model may change (and what this session tried), what is measured
// there. The object chosen is not the session's selection: the item open in the detail pane stays open.
// The scheduling policy is operator-only: it is shown only with the operator columns on, from control.py's session list.
// The card is not printed (the page prints four parts, and this is not one).
// ======================================================================================================
Object.assign(EV, {
  OB: undefined,  // objects.json: undefined = not asked for yet, null = on its way, false = could not be read
  sysLoad() { if (EV.OB !== undefined) return; EV.OB = null; EV.json('objects.json').then(o => { EV.OB = o && o.hosts ? o : false; EV.draw(); }); },
  sysId(host, layer, name) { const H = EV.OB.hosts.find(h => h.key === host), i = H ? (H[layer] || []).findIndex(o => o.name === name) : -1; return i < 0 ? null : `${host}-${layer}-${i}`; },
  sysFind(id) {  // an object by its id: "link", "around-<n>", or "<host>-<layer>-<n>"
    const O = EV.OB, [a, b, i] = String(id || '').split('-'); if (!O) return null;
    if (id === 'link') return { o: O.channel, where: 'between the two net devices', role: 'carries the bits of both flows from one device to the other' };
    if (a === 'around') return (O.around || [])[+b] ? { o: O.around[+b], where: 'part of every simulation, not in the path of a packet', role: '' } : null;
    const H = O.hosts.find(h => h.key === a), L = O.layers.find(l => l.key === b), o = H && L && (H[b] || [])[+i];
    return o ? { o, where: `${H.title} (ns-3 ${H.node}, ${H.sub}) › ${L.name}`, role: (L.roles || {})[H.key] || '' } : null;
  },
  // the settings the picture and the cards show, and which of them are knobs of this session's brief
  sysVals() {
    const M = EV.M, S = EV.s, b = M.brief || {}, kn = b.knobs || {}, q = S.sysSim && S.sysSim.sid === M.id ? M.simById[S.sysSim.id] : null, sim = q && EV.seen(q.id) ? q : null;
    const v = { ...(b.system || {}), ...Object.fromEntries(Object.entries(kn).map(([n, o]) => [n, o.default])), ...(sim ? sim.params : {}) };
    EV.sysDerive(v); const key = n => EV.sysOwn(n, k => k in kn || k in (b.system || {}));
    return { v, sim, key, knob: n => key(n) in kn, fixed: n => key(n) in (b.system || {}), range: n => { const o = kn[key(n)] || {}; return o.choices ? o.choices.map(c => String(c).replace(/^Tcp/, '')).join(', ') : key(n) === 'tcpBufBytes' ? `${EV.setVal('tcpBufBytes', o.min)} to ${EV.setVal('tcpBufBytes', o.max)}${o.step != null ? ', in steps of ' + o.step + ' bytes' : ''}` : `${o.min} to ${TASK_VIEW._rate(o.max)}${o.step != null ? ', in steps of ' + o.step : ''}`; } };
  },
  // the values a picture shows beside the settings themselves, and the setting each of them comes from
  sysDerive(v) { Object.entries(EV.SYS_OWN).forEach(([k, common]) => { if (v[k] == null && v[common] != null) v[k] = v[common]; }); if (typeof v.mtu === 'number') v.segment = v.mtu - 52; if (typeof v.weightUdp === 'number') v.tcpShare = +(1 - v.weightUdp).toFixed(6); if (v.tcpVariant) v.tcpVariantPlain = String(v.tcpVariant).replace(/^Tcp/, '');
    // the settings of builds 6 and 7, as the program has them when a brief does not give them: ns-3's first window of 10 segments, buffers of 1 MB, a device queue of 10 packets
    const size = n => (n % (1 << 20) === 0 ? `${n >> 20} MB` : n % (1 << 10) === 0 ? `${n >> 10} kB` : `${n} bytes`); if (v.tcpInitCwnd == null) v.tcpInitCwnd = 10; if (v.devQueuePkts == null) v.devQueuePkts = 10; v.tcpBufPlain = size(v.tcpBufBytes ?? 1048576); return v; },
  sysKey: n => ({ tcpShare: 'weightUdp', tcpVariantPlain: 'tcpVariant', segment: 'mtu', tcpBufPlain: 'tcpBufBytes' }[n] || n),
  // a setting a brief may leave out, and the setting whose value it then has: each queue's own length, else the common queue length
  SYS_OWN: { queuePktsUdp: 'queuePkts', queuePktsTcp: 'queuePkts' },
  // the setting a shown value comes from. given(k): whether the brief (or the form) sets k itself
  sysOwn(n, given) { const k = EV.sysKey(n); return EV.SYS_OWN[k] && !given(k) ? EV.SYS_OWN[k] : k; },
  // one legend for the two kinds of value: a setting the brief opens to the model (marked ✦, heavier), a setting it fixes
  sysLegend: () => `<span><b>✦</b> before a value: the AI may change it</span><span>every other value: fixed by the operator</span>`,
  sysFill: (text, v) => TASK_VIEW._rate(String(text).replace(/\{(\w+)\}/g, (m, k) => (v[k] != null ? v[k] : 'not recorded'))),

  // the picture itself, for a session's card and for the brief editor. o: { v: the values shown, knob(name) and fixed(name): whether the brief opens that
  // setting to the model or fixes it (the two colours), on: the chosen object's id, act: what a click on an object does, pol: the policy's mark }
  sysSvg(o) {
    const e = EV.e, O = EV.OB, v = o.v, on = o.on, pol = o.pol || '';
    // ---- the pieces: a text, an object (a clickable group with its ns-3 class as the tooltip), a box, a queue, a computer
    const R = t => (t == null ? '' : TASK_VIEW._rate(t)), J = (...a) => a.filter(Boolean).join(' · '), T = (x, y, s, cls, anchor) => `<text x="${x}" y="${y}" class="${cls || ''}" text-anchor="${anchor || 'middle'}">${e(s)}</text>`;
    const val = (x, y, s, k, anchor) => T(x, y, s && o.knob(k) ? '✦ ' + s : s, o.knob(k) ? 'sk' : o.fixed(k) ? 'sf' : 'sv', anchor);
    const obj = (id, inner) => { const f = id && EV.sysFind(id); return f ? `<g data-act="${o.act}" data-id="${id}"${on === id ? ' class="osel"' : ''}><title>${e(`${f.o.name} · ns-3 ${EV.sysFill(f.o.cls, v)}`)}</title>${inner}</g>` : ''; };
    const box = (id, x, y, w, h, l1, l2, o = {}) => obj(id, `<rect class="bx${o.cls || ''}" x="${x}" y="${y}" width="${w}" height="${h}" rx="${o.rx || 5}"/>${T(x + w / 2, y + h / 2 + (l2 ? -2 : 4), l1, o.lc || 'sn')}${l2 ? val(x + w / 2, y + h / 2 + 11, l2[0], l2[1]) : ''}`.replace(/(y=")(\d+(?:\.\d+)?)(" class="sn")/, (m, a, yy, c) => (l2 && !l2[0] ? a + (+yy + 6) + c : m)));
    const queue = (id, x, y, name, col, k) => obj(id, `<path class="bx" d="M${x},${y} H${x + 104} V${y + 30} H${x}"/>${[0, 1, 2].map(i => `<rect x="${x + 94 - i * 9}" y="${y + 4}" width="6" height="22" rx="1.5" fill="var(${col})" opacity="${0.75 - i * 0.2}"/>`).join('')}
      ${T(x + 5, y + 13, name, 'sn', 'start')}${val(x + 5, y + 25, v[k] == null ? '' : `${v[k]} packets`, k, 'start')}`);
    const pc = (x, w, H) => `<rect class="pc" x="${x}" y="2" width="${w}" height="166" rx="12"/><path class="pi" d="M${x + 14},11 h17 v11 h-17 z M${x + 19},26 h7 M${x + 22.5},22 v4"/>
      ${T(x + 40, 22, H.title, 'sn st', 'start')}${T(x + 40 + H.title.length * 9.4 + 10, 22, `ns-3 ${H.node} · ${H.sub}`, 'sc', 'start')}`;
    const cap = (x, s) => T(x, 50, s, 'sc'), id = EV.sysId, Y = { u: 67, t: 117 }, w = typeof v.weightUdp === 'number' ? Math.min(0.999, Math.max(0.001, v.weightUdp)) : null;
    // the scheduler: a circle divided as the ratio divides the link, the UDP part on the side the UDP queue enters
    const at = d => [432 + 22 * Math.cos(d * Math.PI / 180), 107 + 22 * Math.sin(d * Math.PI / 180)].map(n => n.toFixed(1)).join(','), cut = w == null ? '' : `<path d="M432,107 L${at(-90 - 180 * w)} A22,22 0 ${w > 0.5 ? 1 : 0},1 ${at(-90 + 180 * w)} Z" fill="var(--series-1)"/>`;
    const sched = obj(id('sender', 'tc', 'Scheduler'), `<circle cx="432" cy="107" r="22" fill="var(${w == null ? '--surface-1' : '--series-2'})"/>${cut}<circle class="bx" cx="432" cy="107" r="22" style="fill:none"/>${T(432, 77, 'scheduler', 'sn')}
      ${val(432, 148, w == null ? '' : `${v.weightUdp} : ${v.tcpShare}`, 'weightUdp')}${pol}`);
    const X = 678, flows = `<path class="fu" d="M122,82 H388 C408,82 408,94 416,96.5 M454,105.4 H${X + 100} M${X + 138},82 H${X + 238}"/><path class="ft" d="M122,132 H388 C408,132 408,120 416,117.5 M454,108.6 H${X + 100} M${X + 138},132 H${X + 238}"/>`;
    const wire = obj('link', `<rect x="594" y="66" width="82" height="62" fill="transparent"/><path class="wa" d="M630,101.5 l9,5.5 l-9,5.5 z"/>${T(635, 80, 'link', 'sn')}<text x="635" y="93" class="sv" text-anchor="middle">${['linkRate', 'linkDelay'].filter(k => v[k] != null).map(k => `<tspan data-k="${k}" class="${o.knob(k) ? 'sk' : o.fixed(k) ? 'sf' : 'sv'}">${o.knob(k) ? '✦ ' : ''}${e(R(v[k]))}</tspan>`).join(' · ')}</text>`);
    return `<svg class="sy" viewBox="0 0 1000 170" width="100%" style="max-width:1100px" role="img" aria-label="The system: a sender and a receiver, each one computer holding its ns-3 objects, joined by one link">
      ${pc(2, 590, O.hosts[0])}${pc(X - 2, 322, O.hosts[1])}${cap(68, 'applications')}${cap(203, 'internet stack')}${cap(366, 'traffic control')}${cap(528, 'net device')}${cap(X + 46, 'net device')}${cap(X + 154, 'internet stack')}${cap(X + 273, 'applications')}${flows}
      ${box(id('sender', 'apps', 'UDP source'), 10, Y.u, 112, 30, 'UDP source', [v.udpRate == null ? 'constant rate' : `${R(v.udpRate)}, constant`, 'udpRate'], { rx: 15 })}${box(id('sender', 'apps', 'TCP source'), 14, Y.t, 108, 30, 'TCP source', ['always has data', ''], { rx: 15 })}
      ${box(id('sender', 'stack', 'UDP socket'), 140, Y.u, 72, 30, 'UDP socket')}${box(id('sender', 'stack', 'TCP socket'), 140, Y.t, 72, 30, 'TCP socket', [v.tcpVariantPlain || '', 'tcpVariant'])}${box(id('sender', 'stack', 'IPv4'), 228, 67, 38, 80, 'IPv4')}
      ${queue(id('sender', 'tc', 'UDP queue'), 284, Y.u, 'UDP queue', '--series-1', 'queuePktsUdp')}${queue(id('sender', 'tc', 'TCP queue'), 284, Y.t, 'TCP queue', '--series-2', 'queuePktsTcp')}${sched}
      ${box(id('sender', 'dev', 'Point-to-point device'), 470, 85, 116, 44, 'device', [J(R(v.linkRate), `queue ${v.devQueuePkts}`), 'linkRate'])}${wire}
      ${box(id('receiver', 'dev', 'Point-to-point device'), X + 10, 85, 72, 44, 'device', [R(v.linkRate), 'linkRate'])}${box(id('receiver', 'tc', 'Return queue'), X + 10, 138, 72, 22, 'return queue', null, { cls: ' dash', lc: 'sv' })}
      ${box(id('receiver', 'stack', 'IPv4'), X + 100, 67, 38, 80, 'IPv4')}${box(id('receiver', 'stack', 'UDP socket'), X + 154, Y.u, 70, 30, 'UDP socket')}${box(id('receiver', 'stack', 'TCP socket'), X + 154, Y.t, 70, 30, 'TCP socket')}
      ${box(id('receiver', 'apps', 'UDP sink'), X + 238, Y.u, 70, 30, 'UDP sink', null, { rx: 15 })}${box(id('receiver', 'apps', 'TCP sink'), X + 238, Y.t, 70, 30, 'TCP sink', null, { rx: 15 })}</svg>`;
  },

  systemCard() {
    const M = EV.M, S = EV.s, e = EV.e; EV.sysLoad();
    if (S.sel && S.sel.t === 'sim' && M.simById[S.sel.id] && S.sel !== S.sysFrom) { S.sysSim = { sid: M.id, id: S.sel.id }; S.sysFrom = S.sel; }  // the picture follows the simulation opened last (every opening is a new selection)
    const fold = !S.full && EV.store('ev-sys') === '1', V = EV.sysVals(), v = V.v, O = EV.OB, on = !O ? null : EV.sysFind(S.sysObj) ? S.sysObj : EV.sysId('sender', 'tc', 'Scheduler') || 'link';
    const shown = V.sim ? `the settings of ${EV_ICON.simulation} ${EV.term('Simulation', 'simulation')} ${e(V.sim.id)} “${e(V.sim.label || '')}”${fold ? '' : ' <button class="cl" data-act="sysdef">show the brief\'s defaults</button>'}`
      : M.brief ? `the settings shown are the ${EV.term('Brief', 'brief')}'s defaults, as in the baseline` : `the brief of this session: ${EV.nr}`;
    const head = `<h2>The setting <small>two computers and one link · ${shown}</small> ${S.full ? '' : `<button class="cl noprint" data-act="sysfold" style="float:right">${fold ? 'unfold' : 'fold'}</button>`}</h2><p class="sec-q">What is this network, what was the AI asked, and what could it see?</p>`;
    if (fold || !O) return `<div class="ev-card noprint" id="s-system">${head}${fold ? '' : `<p class="sm">${O === false ? 'viewer/objects.json, the list of the ns-3 objects, could not be read.' : 'Loading the ns-3 objects…'}</p>`}</div>`;
    const pol = S.op && EV.files.row && EV.files.row.policy && !EV.files.row.policy_hidden ? `<text x="398" y="162" text-anchor="start" class="sv">policy (operator-only): ${e(EV.files.row.policy)}</text>` : '';
    const svg = EV.sysSvg({ v, knob: V.knob, fixed: V.fixed, on, act: 'sysobj', pol });
    const around = (O.around || []).map((o, i) => `<a data-act="sysobj" data-id="around-${i}"${on === 'around-' + i ? ' style="font-weight:700"' : ''}>${e(o.name.toLowerCase())}</a>`).join(', ');
    return `<div class="ev-card noprint" id="s-system">${head}<div class="sy-row"><div><div class="ev-scroll">${svg}</div>
      <p class="sm gl-key"><span><i class="sw" style="background:var(--series-1)"></i>UDP</span><span><i class="sw" style="background:var(--series-2)"></i>TCP</span>${M.brief ? EV.sysLegend() : ''}${around ? `<span>outside a packet's path: ${around}</span>` : ''}</p></div><div class="sy-det">${EV.objCard(on)}</div></div></div>`;
  },

  // ---- the chosen object, beside the picture: its settings, what the model may change and what this session tried, what is measured there
  objCard(id) {
    const M = EV.M, S = EV.s, e = EV.e, f = EV.sysFind(id); if (!f) return '';
    const V = EV.sysVals(), o = f.o, sim = V.sim, keysOf = t => [...String(t).matchAll(/\{(\w+)\}/g)].map(m => m[1]), short = x => TASK_VIEW._rate(String(x).replace(/^Tcp/, ''));
    const tried = k => { const sz = x => (k === 'tcpBufBytes' ? EV.setVal(k, x) : x);  // a buffer's size as a person says it
      const vs = [...new Set(M.sims.filter(q => EV.seen(q.id) && q.params && q.params[k] != null).map(q => q.params[k]))], num = vs.every(x => typeof x === 'number');  // the values this session's simulations used
      return !vs.length ? '' : ` · this session tried ${vs.length === 1 ? 'one value, ' + (k === 'tcpBufBytes' ? sz(vs[0]) : short(vs[0])) : num ? `${vs.length} values, ${sz(Math.min(...vs))} to ${sz(Math.max(...vs))}` : vs.map(short).join(', ')}`; };
    const rows = o.rows.map(([k, text, flag]) => { const kn = keysOf(text).find(V.knob), fx = kn ? null : keysOf(text).find(V.fixed);
      const shown = flag === 'op' ? (S.op ? `<span data-by="operator"><i class="sw"></i>${EV.policyText(EV.files.row)}</span>` : '<span class="mut" title="Shown with the operator columns on">operator-only</span>') : e(EV.sysFill(text, V.v));
      const note = kn ? `<span data-by="model" data-set="knob"><i class="sw"></i>the AI may change it</span>: ${e(V.range(kn) + tried(V.key(kn)))}` : fx && flag !== 'op' ? '<span data-by="operator" data-set="fixed"><i class="sw"></i>fixed by the operator</span>' : flag === 'ns3' ? 'an ns-3 default' : flag === 'op' ? 'chosen by the operator, not told to the model' : '';
      // the TCP type shown is a word with a box: the card keeps one height, so the type's plain line stands in the setting's box (pointing at the type opens it)
      const tcp = /\{tcpVariantPlain\}/.test(text) && V.v.tcpVariant && EV.tcpSays(V.v.tcpVariant), word = tcp ? `<span class="wd tcp-word" data-wd="k:tcpVariant" data-tcp="${e(tcp.name)}" tabindex="0">${shown}</span>` : shown;
      return `<tr data-k="${e(kn ? V.key(kn) : fx ? V.key(fx) : '')}"><td class="oc-k">${e(k)}</td><td class="oc-v"><span class="oc-val"${kn ? ' data-knob="1"' : ''}>${word}</span>${note ? ` <span class="sm oc-note">· ${note}</span>` : ''}</td></tr>`; }).join('');
    // A part's card: its name with its ns-3 class on a chip; where it stands, small; then its rows, the NAME of each small and grey on a shaded ground, its VALUE
    // dark and heavy beside it, a note about the value (who decides it, its range) small after it; last, what is measured here, as a note.
    const ms = o.measured || [], names = ms.map(k => TH_DATA.PLAIN[k] || k), measured = !ms.length ? '' : sim && sim.metrics ? `<tr class="oc-meas" data-k=""><td class="oc-k">Measured here</td><td class="oc-v">${ms.map((k, i) => `<span class="oc-val">${e(names[i])} ${e(EV.val(k, sim.metrics[k]))}</span>`).join(' · ')} <span class="sm oc-note">· in ${EV.link(sim.id)}</span></td></tr>`
      : `<tr class="oc-meas" data-k=""><td class="oc-k">Measured here</td><td class="oc-v"><span class="oc-val">${e(names.join(', '))}</span> <span class="sm oc-note">· in every simulation: open one and its value stands here</span></td></tr>`;  // a row like the others: its name, then its value
    return `<p class="oc-h"><b>${e(o.name)}</b><span class="oc-cls">ns-3 <code>${e(EV.sysFill(o.cls, V.v))}</code></span></p>
      <p class="sm oc-where">${e(f.where)} · ${o.flow === 'udp' ? '<i class="sw" style="background:var(--series-1)"></i>handles UDP' : o.flow === 'tcp' ? '<i class="sw" style="background:var(--series-2)"></i>handles TCP' : id === 'link' ? 'carries both flows' : id.startsWith('around') ? 'the same for both flows' : 'shared by both flows'}${f.role ? ' · ' + e(f.role) : ''}</p>
      <table class="oc-t" data-exact="1"><tbody>${rows}${measured}</tbody></table>`;
  },
});
EV.act = Object.assign(EV.act || {}, {
  sysdef() { EV.s.sysSim = null; EV.draw(); },
  sysobj(id) { EV.s.sysObj = EV.s.sysObj === id ? '' : id; EV.draw(); },  // a second click on the same part closes its card
  sysfold() { EV.store('ev-sys', EV.store('ev-sys') === '1' ? '0' : '1'); EV.draw(); },
});

// ---- the third kind of system (2026-11-30, the operator): an RDMA data-center network on Jakob's simulator (harness/rdma.py).
// Its settings (labels, what each is, the ns-3 object it sets) come from GET ../api/rdma once; the labels join EV.LABEL where that has no
// label of its own, so that every view names an RDMA setting in words. EV.rdmaSvg draws the fat tree from a brief's or a simulation's values,
// for the set-up form (brief_rdma.js) and for a session's page (EV.rdmaPic).
Object.assign(EV, {
  rdmaLoad() {
    if (EV.RDMA !== undefined) return; EV.RDMA = null;
    EV.json('../api/rdma').then(r => {
      if (!r || !r.settings) return;
      EV.RDMA = r;
      // the page's own table of labels (evidence_setting.js) is made after this file: the RDMA labels join it once it exists
      const join = () => { if (!EV.LABEL) return setTimeout(join, 200);
        Object.entries(r.settings).forEach(([k, s]) => {
          if (!(k in EV.LABEL)) EV.LABEL[k] = s.label;
          if (EV.SET_SAYS && !(k in EV.SET_SAYS)) EV.SET_SAYS[k] = s.says + (s.ns3 ? ` (ns-3: ${s.ns3})` : '');
        });
        if (EV.M && EV.M.brief && EV.M.brief.program === 'rdma' && EV.draw) EV.draw(); };
      join();
    });
  },
  isRdma(b) { return !!(b && b.program === 'rdma'); },
  // the two measures a list of simulations shows for an RDMA network: its aim's (or goodput_frac), and the share resent
  rdmaTwo(b) { const g = (b && b.goal) || {}, t = g.kind === 'given' && g.target ? g.target.measure : 'goodput_frac'; return t === 'resent_frac' ? ['goodput_frac', t] : [t, 'resent_frac']; },
  // ---- signs that a simulation of the RDMA network needs a second look before its result is trusted (2026-12-02, plans/2026-12-02-rdma-
  // feedback-controls-review.md, item 6): read from the run's summary.json (each flow's goodput against its own fair share, the drops of
  // the whole run, the settings it ran with) and its measures. For a person only: no agent reads summary.json.
  RDMA_CAP: 8192,   // packets a receiving card is likely to hold out of order: a placeholder until Jakob confirms a figure
  rdmaChk: {},      // "session/run" -> 'loading', null (no summary.json) or the list of signs
  rdmaSigns(s) {
    const M = EV.M; if (!M || !EV.isRdma(M.brief) || !s || !s.run || s.src || s.error) return null;
    const key = `${M.id}/${s.run}`; if (!(key in EV.rdmaChk)) EV.rdmaChkLoad(M);
    return EV.rdmaChk[key];
  },
  // the summaries of every run of the session not read yet, at once, and the page drawn again when they are in
  rdmaChkLoad(M) {
    const want = [...new Set(M.sims.filter(q => q.run && !q.src && !q.error).map(q => q.run))].filter(r => !(`${M.id}/${r}` in EV.rdmaChk));
    if (!want.length) return;
    want.forEach(r => { EV.rdmaChk[`${M.id}/${r}`] = 'loading'; });
    Promise.all(want.map(r => EV.json(`../sessions/${encodeURIComponent(M.id)}/runs/${encodeURIComponent(r)}/summary.json`).then(sum => [r, sum], () => [r, null]))).then(all => {
      all.forEach(([r, sum]) => { const q = M.sims.find(x => x.run === r) || {}; EV.rdmaChk[`${M.id}/${r}`] = sum && Array.isArray(sum.per_flow) ? EV.rdmaSignsOf(sum, q.metrics || {}) : null; });
      if (EV.M && EV.M.id === M.id) EV.draw();
    });
  },
  // the signs of one run: some flows starved (the slowest flow got under 1 % of what the median flow got), the whole run collapsed (the median
  // flow got under 10 % of its fair share), the reorder buffer full, more packets held out of order than a card is likely to hold, drops
  // before the measured part (the measure drops counts the measured part only)
  rdmaSignsOf(sum, m) {
    const fr = sum.per_flow.filter(f => Number(f.ideal_gbps) > 0).map(f => Number(f.goodput_gbps) / Number(f.ideal_gbps)).sort((a, b) => a - b);
    const mid = !fr.length ? null : fr.length % 2 ? fr[(fr.length - 1) / 2] : (fr[fr.length / 2 - 1] + fr[fr.length / 2]) / 2, lo = fr.length ? fr[0] : null;
    const set = Number((sum.settings || {}).reorderPkts) || 0, held = typeof m.max_reorder_pkts === 'number' ? m.max_reorder_pkts : Math.max(0, ...sum.per_flow.map(f => Number(f.max_reorder_pkts) || 0));
    const whole = Number(sum.drops_pkts) || 0, meas = Number(m.drops) || 0, pc = v => `${+(100 * v).toPrecision(2)} %`, n = v => Number(v).toLocaleString('en-US'), out = [];
    if (mid != null && mid < 0.1) out.push({ k: 'collapsed', word: 'run collapsed', says: `the median flow got ${pc(mid)} of its fair share (under 10 %): nearly the whole network stopped` });
    if (mid != null && mid > 0 && lo < 0.01 * mid) out.push({ k: 'starved', word: 'flows starved', says: `the slowest flow got ${pc(lo / mid)} of what the median flow got (under 1 %): some flows nearly stopped, which a fault of the simulator can cause` });
    if (set > 0 && held >= set) out.push({ k: 'full', word: 'reorder buffer full', says: `a receiving card held ${n(held)} packets out of order: all of its reorder buffer (${n(set)} packets)` });
    if (held > EV.RDMA_CAP) out.push({ k: 'big', word: `held over ${n(EV.RDMA_CAP)}`, says: `a receiving card held up to ${n(held)} packets out of order, more than a card is likely to hold (${n(EV.RDMA_CAP)} packets: a placeholder until Jakob confirms a figure)` });
    if (whole > meas) out.push({ k: 'drops', word: 'drops before measuring', says: `the switches dropped ${n(whole)} packets in the whole run, ${n(meas)} of them in the measured part: the measure drops does not show the rest` });
    return out;
  },
  // the signs as one mark, the warning sign and their words; its box (kind w) says each in full. plain: the words only, for a place that is a box itself
  rdmaSignsHtml(s, plain) {
    const g = EV.rdmaSigns(s), e = EV.e; if (g == null) return plain ? '' : '<span class="sm mut">–</span>';
    if (g === 'loading') return '<span class="sm mut">…</span>';
    if (!g.length) return '<span class="sm mut">no sign</span>';
    return `<span class="warnc"${plain ? '' : ` data-wd="w:${e(s.id)}"`}>${EV.gkey('warn')}${e(g.map(x => x.word).join(' · '))}</span>`;
  },
  // a row of its own under a simulation's row of an experiment's table, across the table, so that the table is no wider than before; only
  // where the simulation has a sign (a click on it opens the simulation, as its row does)
  rdmaSignsRow(s, cols, step) {
    const g = EV.rdmaSigns(s); if (!Array.isArray(g) || !g.length) return '';
    return `<tr class="pick" data-act="open" data-t="sim" data-id="${EV.e(s.id)}" data-step="${step}"><td colspan="${cols}" class="sm" style="padding-top:0">check realism: ${EV.rdmaSignsHtml(s)}</td></tr>`;
  },
  rdmaSignsPop(id) {
    const M = EV.M, e = EV.e, s = M && M.simById[id], g = s ? EV.rdmaSigns(s) : null; if (!Array.isArray(g) || !g.length) return '';
    return `<p class="wd-h"><b>Check realism: ${e(id)}</b><span class="wd-kind">run ${e(s.run)}</span></p><p class="wd-lead">Signs that this result may come from a fault of the simulator or from something a real network may not have. Look before trusting it.</p>
      <dl class="wd-kv">${g.map(x => `<dt>${e(x.word)}</dt><dd>${e(x.says)}</dd>`).join('')}</dl><p class="wd-foot">read from the run's <code>summary.json</code> and its measures</p>`;
  },
  // a simulation's own panel: the signs in full, or that there is none
  rdmaSignsBlock(s) {
    const g = EV.rdmaSigns(s), e = EV.e; if (g == null) return '';
    return `<h3>Check realism</h3>${g === 'loading' ? '<p class="sm mut">reading the run’s summary…</p>' : !g.length ? `<p class="sm">No sign: no flow starved, the run did not collapse, the reorder buffer was not full and held at most ${Number(EV.RDMA_CAP).toLocaleString('en-US')} packets, no drop before the measured part.</p>`
      : g.map(x => `<p class="sm" style="margin:2px 0">${EV.gkey('warn')}<b>${e(x.word)}</b>: ${e(x.says)}</p>`).join('')}<p class="sm mut">Read from the run's <a href="../sessions/${e(EV.M.id)}/runs/${e(s.run)}/summary.json" target="_blank" rel="noopener">summary.json</a> (each flow's goodput against its own fair share) and its measures; no agent reads it.</p>`;
  },
  // a dot of "Best so far": the share resent and the signs, in its title
  rdmaDotSays(s) {
    if (!EV.M || !EV.isRdma(EV.M.brief)) return ''; const g = EV.rdmaSigns(s), r = (s.metrics || {}).resent_frac;
    return ` · resent_frac ${typeof r === 'number' ? +r.toPrecision(3) : '–'}${Array.isArray(g) && g.length ? ` · check realism: ${g.map(x => x.word).join(', ')}` : ''}${EV.simFixed(s).length ? ' · ' + EV.BEYOND + ': ' + EV.simFixed(s).map(c => EV.cfSay(c)).join(', ') : ''}`;
  },
  // the answer: what was measured at the settings it recommends, with the signs
  rdmaAnswerMeasured() {
    const M = EV.M, d = EV.bestData(M), p = d && d.rec; if (!p) return '';
    const s = p.s, m = s.metrics || {};
    return `<div class="ap-stats">${EV.rdmaTwo(M.brief).map(k => `<span class="ap-stat"><span class="ap-sn">${EV.e(TH_DATA.PLAIN[k] || k)}</span><b>${EV.v4(k, m[k])}</b></span>`).join('')}</div><span class="sm">${EV.e(s.id)}${EV.simFixed(s).length ? ` <span class="warnc rs" data-beyond="1">(${EV.BEYOND}: ${EV.e(EV.simFixed(s).map(c => EV.cfSay(c)).join(', '))})</span>` : ''}, the simulation at these settings · check realism: ${EV.rdmaSignsHtml(s, true)}</span>`;
  },
  rdmaSvg(v) {
    const e = EV.e, n = x => { const y = Number(x); return isFinite(y) ? y : 0; };
    const S = Math.max(1, Math.min(16, Math.round(n(v.spines)))), L = Math.max(1, Math.min(16, Math.round(n(v.leaves)))), H = Math.max(0, Math.round(n(v.hostsPerLeaf)));
    const ls = String(v.leafSites || ''), ss = String(v.spineSites || ''), perKm = n(v.fiberUsPerKm) || 5, longUs = (EV.RDMA && EV.RDMA.long_us) || 100;
    const over = {}; String(v.cableKm || '').split(',').forEach(x => { const m = /^L(\d+)-S(\d+)=([\d.]+)$/.exec(x.trim()); if (m) over[`${m[1]}-${m[2]}`] = Number(m[3]); });
    const km = (l, s) => over[`${l}-${s}`] != null ? over[`${l}-${s}`] : (ls[l] && ss[s] && ls[l] !== ss[s] ? n(v.crossSiteKm) : n(v.sameSiteKm));
    const W = Math.max(660, 78 * Math.max(S, L) + 80), xs = (i, k) => 40 + (W - 80) * (k === 1 ? 0.5 : i / (k - 1)), yS = 34, yL = 128, yH = 196;
    let g = '';
    for (let l = 0; l < L; l++) for (let s = 0; s < S; s++) {
      const k = km(l, s), us = k * perKm, long = us > longUs;
      g += `<line x1="${xs(l, L)}" y1="${yL - 12}" x2="${xs(s, S)}" y2="${yS + 12}" stroke="${long ? 'var(--series-2,#c0392b)' : 'var(--muted,#888)'}" stroke-width="${long ? 2.2 : 1.1}"${long ? ' stroke-dasharray="6 4"' : ''}><title>leaf L${l} to spine S${s}: ${e(k)} km, ${e(Math.round(us * 10) / 10)} us one way (${long ? 'long' : 'short'})</title></line>`;
    }
    const box = (x, y, name, site, what) => `<g><rect x="${x - 24}" y="${y - 12}" width="48" height="24" rx="5" fill="var(--card,#fff)" stroke="currentColor" stroke-width="1.3"/><text x="${x}" y="${y + 4}" text-anchor="middle">${e(name)}</text>${site ? `<text x="${x + 27}" y="${y - 6}" fill="var(--muted,#777)">${e(site)}</text>` : ''}<title>${e(what)}</title></g>`;
    for (let s = 0; s < S; s++) g += box(xs(s, S), yS, `S${s}`, ss[s] || '', `spine switch S${s}${ss[s] ? `, site ${ss[s]}` : ''}`);
    for (let l = 0; l < L; l++) {
      const x = xs(l, L);
      g += box(x, yL, `L${l}`, ls[l] || '', `leaf switch L${l}${ls[l] ? `, site ${ls[l]}` : ''}, ${H} servers`);
      if (H <= 6) for (let h = 0; h < H; h++) { const hx = x + (h - (H - 1) / 2) * 12; g += `<line x1="${x}" y1="${yL + 12}" x2="${hx}" y2="${yH - 5}" stroke="var(--muted,#999)" stroke-width="0.8"/><circle cx="${hx}" cy="${yH}" r="4.5" fill="var(--card,#fff)" stroke="currentColor"><title>a server under L${l}: ${e(v.hostGbps)} Gb/s</title></circle>`; }
      else g += `<line x1="${x}" y1="${yL + 12}" x2="${x}" y2="${yH - 8}" stroke="var(--muted,#999)"/><text x="${x}" y="${yH + 4}" text-anchor="middle">${H} servers</text>`;
    }
    const kinds = new Set(); for (let l = 0; l < L; l++) for (let s = 0; s < S; s++) kinds.add(km(l, s) * perKm > longUs ? `long:${km(l, s)}` : `short:${km(l, s)}`);
    const say = [...kinds].sort().map(x => { const [w, k] = x.split(':'); return `${w === 'long' ? '- - -' : '———'} ${w} cable, ${k} km`; }).join(' · ');
    return `<svg viewBox="0 0 ${W} 222" width="${W}" height="222" role="img" aria-label="the fat tree: ${S} spines, ${L} leaves, ${H} servers per leaf"><g>${g}</g><text x="8" y="218" fill="var(--muted,#666)">${e(say)} · servers ${e(v.hostGbps)} Gb/s, leaf-spine ${e(v.fabricGbps)} Gb/s</text></svg>`;
  },
  // a session's picture of its RDMA network: the fat tree at the brief's defaults or at the open simulation's values, and every setting by group,
  // fixed (its value) or left to the AI (its range or choices), with the ns-3 object it sets
  rdmaPic(b, sim) {
    const e = EV.e, R = EV.RDMA; EV.rdmaLoad();
    const kn = b.knobs || {}, v = { ...(b.system || {}), ...Object.fromEntries(Object.entries(kn).map(([k, q]) => [k, q.default])), ...((sim && sim.params) || {}) };
    if (!R) return `<div class="ev-scroll">${EV.rdmaSvg(v)}</div><p class="sm">Loading the settings of the RDMA simulator…</p>`;
    // a brief written before a setting existed ran with its old value (LATER_OLD) or its default (2026-12-03: these rows were empty)
    const before = new Set((R.later || []).filter(k => !(k in (b.system || {})) && !kn[k] && !(sim && sim.params && k in sim.params) && R.settings[k]));
    before.forEach(k => { v[k] = k in (R.later_old || {}) ? R.later_old[k] : R.settings[k].default; });
    // the change-fixed mode (2026-12-11): a fixed setting the open simulation changed reads "changed by the AI", with the brief's value and the AI's reason;
    // one the session opened reads "fixed unless the AI gave a reason", with the values it may take
    const cf = new Map((sim && EV.simFixed ? EV.simFixed(sim) : []).map(c => [c.k, c])), open = EV.cfOpen ? EV.cfOpen() : {};
    const groups = Object.keys(R.groups).map(g => {
      const ks = Object.keys(R.settings).filter(k => R.settings[k].group === g); if (!ks.length) return '';
      const rows = ks.map(k => { const d = R.settings[k], q = kn[k], c = cf.get(k);
        // the four kinds of marks (2026-12-03, as on the set-up form): what the setting is, and a warning where the AI could change it
        const M = (R.marks || {})[(R.mark_of || {})[k]], mark = M ? ` <span title="${e(M[1])}">${e(M[0])}</span>` : '';
        const who = q ? `<td data-own="model">the AI may change it: ${q.choices ? e(q.choices.join(', ')) : `${e(q.min)} to ${e(q.max)}`} (default ${e(q.default)})${M ? `<br><span class="sm" title="${e(M[2])}">⚠ ${e(M[2].split(':')[0])}</span>` : ''}</td>`
          : c ? `<td data-own="model" data-cf="${e(k)}">changed by the AI ${EV.simMark(sim, true)} <span class="sm">(the brief: ${e(c.was ?? '–')})</span>${c.why ? `<br><span class="sm">“${e(c.why)}”</span>` : ''}${M ? `<br><span class="sm" title="${e(M[2].replace(/^the AI may change/, 'the AI changed'))}">⚠ ${e(M[2].replace(/^the AI may change/, 'the AI changed').split(':')[0])}</span>` : ''}</td>`
          : k in open ? `<td class="sm" data-cf-open="${e(k)}" title="${e(`the AI may change it with a one-sentence reason: ${open[k]}`)}">fixed unless the AI gave a reason</td>` : '<td class="sm">fixed</td>';
        const val = before.has(k) ? `<b title="${e(`this brief was written before “${d.label}” was a setting: it ran with ${v[k]}`)}">${e(v[k])}</b>` : `<b>${e(v[k])}</b>`;
        return `<tr title="${e(d.says)}"><td>${e(d.label)}${mark}</td><td>${val}</td>${who}<td class="sm">${e(d.ns3 || '')}</td></tr>`; }).join('');
      const unfold = ks.some(k => kn[k] || cf.has(k)) || !['dcqcn', 'hpcc'].includes(g);
      return `<details class="rd-g"${unfold ? ' open' : ''}><summary>${e(R.groups[g])}</summary><table class="st-flags" style="width:100%">${rows}</table></details>`; }).join('');
    // the drawing first, then every setting in cards of their group side by side under it (a narrow side column made the table unreadable)
    return `<div class="rd-sess"><div class="ev-scroll">${EV.rdmaSvg(v)}</div><p class="sm">An RDMA data-center network on Jakob's simulator (ns-3.43: RdmaHw, QbbNetDevice, SwitchNode, SwitchMmu)${sim ? `, at the values of ${EV.e(sim.id)}${EV.simFlag(sim, true)}` : ', at the brief’s defaults'}. Hover a cable for its length.</p>
      <div class="rd-groups" style="display:grid;grid-template-columns:repeat(auto-fill,minmax(400px,1fr));gap:8px 14px;align-items:start">${groups}</div></div>`;
  },
});

// ---- the mode in which the researcher may change settings the brief fixes, each with a one-sentence reason (2026-12-11, RDMA briefs only;
// plans/2026-12-11-change-fixed-settings-plan.md, 2.G). A session that ran in it has "change_fixed": true and "fixed_open" ({name: the values it
// may take}) in its flags. A simulation that changed a fixed setting has fixed_changed ({name: [the brief's value, the value used]}) and why
// ({name: its sentence}) in its record (evidence_data.js keeps them as fixedChanged and fixedWhy), and a design of an experiment its list fixed
// ([{setting, value, why}]). Such a simulation is "beyond the brief": one mark (⚑) with its box wherever its result appears. Every session
// without the mode, and every simulation that changed nothing the brief fixes, is drawn as before: each helper gives nothing for them.
Object.assign(EV, {
  BEYOND: '⚑ beyond the brief',
  cfOn() { const f = EV.M && EV.M.meta && EV.M.meta.flags; return !!(f && f.change_fixed === true); },
  // the settings the session opened, with the values each may take; {} for every other session
  cfOpen() { const m = (EV.M && EV.M.meta) || {}, f = m.flags || {}; if (!EV.cfOn()) return {}; const o = f.fixed_open || m.fixed_open; return o && typeof o === 'object' ? o : {}; },
  cfSys() { return (EV.M && EV.M.brief && EV.M.brief.system) || {}; },
  // the fixed settings a simulation changed, in the record's order: [{ k, was, now, why }]; [] for every other simulation
  simFixed(s) { const f = s && s.fixedChanged; if (!f || typeof f !== 'object') return []; const w = s.fixedWhy || {};
    return Object.keys(f).map(k => ({ k, was: Array.isArray(f[k]) ? f[k][0] : EV.cfSys()[k], now: Array.isArray(f[k]) ? f[k][1] : (s.params || {})[k], why: String(w[k] || '') })); },
  // the same for a design of an experiment (runs[i].fixed), before its simulation is recorded
  runFixed(r) { return r && Array.isArray(r.fixed) ? r.fixed.filter(q => q && q.setting).map(q => ({ k: String(q.setting), was: EV.cfSys()[q.setting], now: q.value, why: String(q.why || '') })) : []; },
  // a design's settings with its fixed changes over its knobs (what the harness runs); its own params where it changed none
  runParams(r) { const f = EV.runFixed(r); return !f.length ? r && r.params : { ...(r.params || {}), ...Object.fromEntries(f.map(q => [q.k, q.now])) }; },
  // the designs of an experiment, each with every fixed setting any of them changed (at the brief's value where it did not): the same array where none did
  cfRuns(runs) { const all = runs || [], ks = [...new Set(all.flatMap(r => EV.runFixed(r).map(q => q.k)))]; if (!ks.length) return all; const sys = EV.cfSys();
    return all.map(r => ({ ...r, params: { ...Object.fromEntries(ks.map(k => [k, sys[k]])), ...(r.params || {}), ...Object.fromEntries(EV.runFixed(r).map(q => [q.k, q.now])) } })); },
  // the kind of a setting (rdma.py MARKS): [icon, what the kind is, its warning said of a change made]; null for a setting without a mark
  cfKind(k) { const R = EV.RDMA, M = R && (R.marks || {})[(R.mark_of || {})[k]]; return M ? [M[0], M[1], String(M[2]).replace(/^the AI may change/, 'the AI changed')] : null; },
  cfName(k) { return (EV.LABEL && EV.LABEL[k]) || k; },
  cfVal(k, v) { return v === undefined ? 'not recorded' : EV.setVal ? EV.setVal(k, v) : String(v); },
  // one change in words: "buffer per switch (MB) 12 (the brief: 6)"; with its reason
  cfSay(c, why) { return `${EV.cfName(c.k)} ${EV.cfVal(c.k, c.now)} (the brief: ${EV.cfVal(c.k, c.was)})${why && c.why ? ' · because: ' + c.why : ''}`; },
  // the mark, with its box (the page's box of objects, data-wd "g:"): short is the flag alone, for a table's cell
  cfMark(key, pop, short) { EV.OBJ_SAYS[key] = { title: EV.BEYOND, ...pop }; return `<span class="wd warnc rs" data-wd="g:${EV.e(key)}" data-beyond="1" tabindex="0">${short ? '⚑' : EV.BEYOND}</span>`; },
  // the kinds of the changes (each once): "▤ the AI changed a resource: its answer may rest on more memory than a real switch or card has"
  cfKinds(cs) { const seen = new Set(); return cs.map(c => EV.cfKind(c.k)).filter(q => q && !seen.has(q[0]) && seen.add(q[0])).map(q => `${q[0]} ${q[2]}`); },
  simMark(s, short) { const cs = EV.simFixed(s); if (!cs.length) return '';
    return EV.cfMark(`beyond|${s.id}`, { what: `simulation ${s.id}`, lead: `This simulation changed ${cs.length === 1 ? 'a setting' : cs.length + ' settings'} the brief fixes, as the session allowed, each with a one-sentence reason of the AI. Its result is not one of the network the brief gives: read it with that in mind.`,
      facts: [...cs.map(c => [`${(EV.cfKind(c.k) || [''])[0]} ${EV.cfName(c.k)}`.trim(), `${EV.cfVal(c.k, c.now)} (the brief: ${EV.cfVal(c.k, c.was)})${c.why ? ' · the AI: “' + c.why + '”' : ''}`]), ...EV.cfKinds(cs).map(w => ['Warning', w])] }, short); },
  // the flag after a simulation's id, with a space before it; '' for a simulation that changed nothing the brief fixes
  simFlag(s, full) { const m = EV.simMark ? EV.simMark(s, !full) : ''; return m ? ' ' + m : ''; },
  // the simulations a claim of the final report rests on that are beyond the brief: as the harness recorded them (the claim's beyond_brief), else
  // worked out from its evidence: those it cites, those of the tests whose check or verdict it cites, those of an evidence table it cites
  claimBeyond(c) { const M = EV.M; if (!M || !c) return []; if (Array.isArray(c.beyond)) return [...new Set(c.beyond.map(id => M.simById[id]).filter(Boolean))];
    if (!M.sims.some(s => EV.simFixed(s).length)) return [];
    const sims = [...(c.evidence || []).map(id => M.simById[id]).filter(Boolean), ...(c.tests || []).flatMap(t => (M.testById[t] || {}).sims || []),
      ...(c.evidence || []).filter(id => (M.byId[id] || {}).type === 'evidence').flatMap(id => { const r = M.byId[id], x = M.expById[(r.body || {}).experiment || r.parent]; return x ? x.sims : []; })];
    return [...new Set(sims)].filter(s => EV.simFixed(s).length); },
  claimMark(c, short) { const ss = EV.claimBeyond(c); if (!ss.length) return '';
    return EV.cfMark(`beyond|claim|${c.n}`, { what: `claim ${c.n}`, lead: `This claim cites ${ss.length === 1 ? 'a simulation' : ss.length + ' simulations'} that changed settings the brief fixes: it rests in part on a network the brief does not give.`,
      facts: ss.map(s => [s.id, EV.simFixed(s).map(q => EV.cfSay(q)).join(' · ')]) }, short); },
  // the final report's part "beyond the brief": the fixed settings the AI would change, each with its sentence and the simulations that show it (never scored)
  beyondPart() {
    const M = EV.M, e = EV.e, rep = M && M.report, list = rep && Array.isArray(rep.beyond_brief) ? rep.beyond_brief.filter(q => q && q.setting) : []; if (!list.length) return '';
    const mark = EV.cfMark('beyond|report', { what: 'part of the final report', lead: 'Settings the brief fixes that the AI would change, each with its sentence and the simulations that show it. The recommended configuration is the settings the AI may change only; this part is never scored.' });
    return `<div class="rp-beyond" data-beyond-part="${list.length}"><p class="sm">${mark} what the AI would change beyond the brief: the recommended configuration does not include it, and it is never scored</p><table class="st-flags" data-exact="1"><tbody>${list.map(q => { const k = String(q.setting), ev = Array.isArray(q.evidence) ? q.evidence : [];
      return `<tr data-k="${e(k)}"><td>${e(EV.cfName(k))}</td><td><b>${e(EV.cfVal(k, q.value))}</b> <span class="sm">(the brief: ${e(EV.cfVal(k, EV.cfSys()[k]))})</span></td><td><span data-own="model">${e(q.why || '')}</span>${ev.length ? `<br><span class="sm">shown by ${ev.map(id => `${EV.link(String(id))}${M.simById[id] ? ' ' + EV.simMark(M.simById[id], true) : ''}`).join(', ')}</span>` : ''}</td></tr>`; }).join('')}</tbody></table></div>`;
  },
});
setTimeout(() => { if (typeof EV !== 'undefined' && EV.rdmaLoad) EV.rdmaLoad(); }, 0);
