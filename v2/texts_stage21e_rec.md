# stage 21e, the page (2026-11-29): the recommended configuration in full, with the recommended network drawn
Every text changed in this stage, before and after (exact). `why` names the item of the audit or of the plan.

## (page) the recommended network in full: words and picture

`viewer/evidence_page.js`

before:

```
words: EV.editsAdvise ? EV.editsAdvise(st) : [] }; },
```

after:

```
words: EV.editsAdvise ? EV.editsAdvise(st) : [] }; },
  // the recommended network in full (2026-11-29, the operator: "much more specific ... not just 'with a scheduler' but with specific type ... show the recommended
  // topology schema"): the simulation of this session whose changes are exactly the report's holds the network it ran on; the values as recommended
  recVals(m) { const M = m || EV.M, kn = (M.brief || {}).knobs || {}, rec = M.report && M.report.recommendation && typeof M.report.recommendation === 'object' ? M.report.recommendation : {};
    return { ...Object.fromEntries(Object.entries(kn).map(([k, q]) => [k, q.default])), ...rec }; },
  recNetFull(m) { const M = m || EV.M, b = M.brief || {}, N = EV.recNet(M); if (!b.topology || !N.edits.length) return null;
    const one = x => JSON.stringify(Object.fromEntries(Object.entries(x).filter(([, v]) => v !== '' && v != null).sort())), key = es => (es || []).map(one).join('|');
    const sim = (M.sims || []).find(s => s.topology && Array.isArray(s.structure) && key(s.structure) === key(N.edits)) || null;
    return sim ? { sim, topo: EV.netWith(sim.topology, EV.recVals(M)) } : null; },
  recNetWords(m) {
    const M = m || EV.M, b = M.brief || {}, N = EV.recNet(M), F = EV.recNetFull(M), kn = b.knobs || {}; if (!b.topology || !N.edits.length) return N.words;
    const T0 = EV.netWith(b.topology, Object.fromEntries(Object.entries(kn).map(([k, q]) => [k, q.default]))), T1 = F ? F.topo : null, vals = EV.recVals(M);
    const linkOf = (t, id) => (t.links || []).find(l => l.id === id), qAt = (t, id, h) => { const l = linkOf(t, id); return l ? (EV.netEnds(l)[h] || {}).queue || null : null; };
    const hostOf = (t, id) => { const l = linkOf(t, id); return l ? l.between.find(h => (EV.netEnds(l)[h] || {}).queue) || l.between[0] : ''; };
    const row = EV.files && EV.files.row, pol = EV.s.op && row && row.policy && !row.policy_hidden ? row.policy : null;
    const POL = { share: 'served by deficit round robin in proportion to the parts, so a flow may use what the others leave unused', cap: 'each queue held to its part of the device’s rate, even when the others send less', prio: 'served by strict priority in the order of the parts (the parts are not used)' };
    const R = v => TASK_VIEW._rate(String(v));
    const qWords = (q, fresh) => { if (!q) return 'the plain queue of 100 packets that stands where none is described (ns-3 FifoQueueDisc, first in, first out)';
      const [name, cls, does] = EV.netDisc(q.kind), len = q.length == null ? 100 : q.length;
      if (q.kind !== 'scheduler') return `${fresh ? 'a' : 'the'} ${name} (ns-3 ${cls}: ${does}) of ${len} packets`;
      const parts = Object.entries(q.parts || {}), who = f => { const w = EV.netMembers(q, f); return w.length === 1 && w[0] === f ? f : `${f} (${w.join(' and ')}, which share it)`; };
      const lr = Object.entries(q.largest_rate || {});
      return `${fresh ? 'the' : 'the'} scheduler (this project’s own queue disc, FlowQueueDisc, not one of ns-3’s): ${parts.length ? (parts.length === 1 ? `one queue, for ${who(parts[0][0])}` : `a queue of its own for ${parts.map(([f]) => who(f)).join(' and for ')}`) : 'a queue for each flow that passes it'}, ${len} packets each`
        + `${parts.length > 1 ? `, in the parts ${parts.map(([f, v]) => `${f} ${v}`).join(' : ')} (divided by their sum)` : ''}${lr.length ? `, at most ${lr.map(([f, v]) => `${R(v)} for ${f}`).join(' and ')}` : ''}`
        + `; ${pol ? `${POL[pol] || pol} (scheduling policy ${pol}, not told to the AI)` : 'served as the operator’s scheduling policy says (not told to the AI)'}; acknowledgements and other packets that belong to no queue go first`; };
    const where = (id, h) => { const l = linkOf(T0, id) || linkOf(T1 || T0, id); return `in host ${h}, in front of its device (network card) on link ${id}${l ? `, which sends towards ${l.between.find(x => x !== h)}` : ''}`; };
    const after = (id, h, kind) => (T1 ? qAt(T1, id, h) : { kind, length: vals[`${id}.queue.length`] ?? 100 });
    const out = [], es = N.edits;
    for (let i = 0; i < es.length; i++) { const x = es[i], n = es[i + 1];
      if (x.do === 'remove' && x.kind === 'queue' && n && n.do === 'add_queue' && n.id === x.id && (!x.on || x.on === n.on)) {
        out.push(`Where: ${where(n.id, n.on)}\nTake out: ${qWords(qAt(T0, n.id, n.on))}\nPut in its place: ${qWords(after(n.id, n.on, n.kind), true)}`); i++; continue; }
      if (x.do === 'add_queue') { out.push(`Where: ${where(x.id, x.on)}\nPut: ${qWords(after(x.id, x.on, x.kind), true)}`); continue; }
      if (x.do === 'remove' && x.kind === 'queue') { const h = x.on || hostOf(T0, x.id); out.push(`Where: ${where(x.id, h)}\nTake out: ${qWords(qAt(T0, x.id, h))}\nIn its place: the plain queue of 100 packets (ns-3 FifoQueueDisc)`); continue; }
      out.push(...EV.editsAdvise([x]).map(w => w.charAt(0).toUpperCase() + w.slice(1) + '.')); }
    return out; },
  recNetPic(m) { const M = m || EV.M, N = EV.recNet(M); if (!N.edits.length || !EV.netSvg) return '';
    const F = EV.recNetFull(M); if (!F) return '<p class="sm mut" id="rec-net-none">No simulation of the session had exactly these changes, so the recommended network is not drawn.</p>';
    const row = EV.files && EV.files.row, sched = EV.netQueues(F.topo).some(x => x.q.kind === 'scheduler');
    const says = !sched ? '' : EV.s.op && row && row.policy && !row.policy_hidden ? `scheduling policy: ${row.policy} · not told to the AI` : 'how a scheduler divides its device’s rate is not told to the AI';
    const svg = EV.netSvg({ ...M.brief, topology: F.topo }, { pol: says }).replace('id="net-pic"', 'id="rec-net-pic"').replace(/ data-act="sysobj"/g, '');
    return `<div class="rec-pic" data-part="picture"><h4>The recommended network</h4><div class="ev-scroll">${svg}</div><p class="sm">drawn as the top of the page draws the brief’s network: the network ${EV.e(F.sim.id)} (${EV.e(F.sim.label)}) ran on, which had exactly these changes, with every value as recommended</p></div>`; },
```

## (page, lean) the network changes in full, and the recommended network

`viewer/evidence_page.js`

before:

```
<div class="pr-cfg" data-part="net"><h4>Network changes</h4>${N.edits.length ? `<ol class="pr-net" data-exact="1">${N.words.map(w => `<li>${e(w)}</li>`).join('')}</ol>` : '<p class="pr-net-none">none: the network as given</p>'}</div>
```

after:

```
<div class="pr-cfg" data-part="net"><h4>Network changes</h4>${N.edits.length ? `<ol class="pr-net" data-exact="1">${EV.recNetWords().map(w => `<li>${e(w).split(String.fromCharCode(10)).join('<br>')}</li>`).join('')}</ol>${EV.recNetPic()}` : '<p class="pr-net-none">none: the network as given</p>'}</div>
```

## (page, full) the same

`viewer/evidence_more.js`

before:

```
<div class="rp-cfg" data-part="net"><h4>Network changes</h4>${N.edits.length ? `<ol class="rp-net" data-exact="1">${N.words.map(w => `<li>${e(w)}</li>`).join('')}</ol>` : '<p class="rp-net-none">none: the network as given</p>'}</div>
```

after:

```
<div class="rp-cfg" data-part="net"><h4>Network changes</h4>${N.edits.length ? `<ol class="rp-net" data-exact="1">${EV.recNetWords().map(w => `<li>${e(w).split(String.fromCharCode(10)).join('<br>')}</li>`).join('')}</ol>${EV.recNetPic()}` : '<p class="rp-net-none">none: the network as given</p>'}</div>
```

## (page) the short words of a change name the queue disc's type

`viewer/evidence_net.js`

before:

```
disc = k => (k === 'fifo' ? 'plain queue' : EV.netDisc(k || 'scheduler')[0]);
```

after:

```
disc = k => `${k === 'fifo' ? 'plain queue' : EV.netDisc(k || 'scheduler')[0]} (${EV.netDisc(k || 'scheduler')[1]})`;
```
