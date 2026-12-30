// A session's page. Everything on it belongs to one of three levels of detail:
//   1 · at a glance   the header strip; the setting (evidence_system.js); what it needed to find out (evidence_find.js),
//                     with its detail, turn by turn (evidence_turns.js), folded under it. Open, at the top, at full width.
//   2 · read          the work, step by step: the notebook (evidence_notebook.js); what it proposes (the final report as one
//                     argument); how it worked as a researcher (evidence_research.js); below level 1, in the left column,
//                     beside the detail pane.
//   3 · inspect       a test's flow chart, the exact decision rule and numbers, a simulation's settings and charts, the
//                     review queue: the detail pane on the right, opened by a click. Nothing of level 3 stands at level
//                     1 or 2 except as something to click.
// A session that is running is shown as it is made (evidence_live.js): the same sections, with empty places that fill.
// The analysis views are folded under "Looking closer" (evidence_closer.js); "How to read this page" is last. The switch
// "Brief / Full" in the header strip opens every folded section at once; the browser remembers it.
// ======================================================================================================
Object.assign(EV, {
  // the lean page (the operator, 2026-11-22: "only 3 parts"): the setting; what it needed to find out, with turn by turn folded at its end; the detail
  // of what is clicked, beside it. Every other section is kept but not drawn; ?page=full in the address draws the page as it was before
  LEAN: !/[?&]page=full(&|$)/.test(location.search),
  // the recommendation against the brief's defaults (the comparison is the page's; both sides are recorded): the knobs
  // that differ, those at the brief's default, and the brief's knobs the report does not name. null: no recommendation by this step
  // the network part of the recommendation (2026-11-23): whether the brief lets the network change, and the changes the report recommends (its stored
  // "structure", as it is), in words. Only where recParts() has a recommendation to show
  recNet(m) { const M = m || EV.M, b = M.brief || {}, st = M.report && Array.isArray(M.report.structure) ? M.report.structure.filter(x => x && typeof x === 'object') : [];
    return { may: !!(b.topology && (b.structure || {}).may_change), edits: st, words: EV.editsAdvise ? EV.editsAdvise(st) : [] }; },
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
  // the drawing of the recommended network, and the line under it; id: the drawing's id (the small one in the page, the large one over it)
  recNetSvg(id, m) { const M = m || EV.M, F = EV.recNetFull(M); if (!F || !EV.netSvg) return null;
    const row = EV.files && EV.files.row, sched = EV.netQueues(F.topo).some(x => x.q.kind === 'scheduler');
    const says = !sched ? '' : EV.s.op && row && row.policy && !row.policy_hidden ? `scheduling policy: ${row.policy} · not told to the AI` : 'how a scheduler divides its device’s rate is not told to the AI';
    const svg = EV.netSvg({ ...M.brief, topology: F.topo }, { pol: says }).replace('id="net-pic"', `id="${id}"`).replace(/ data-act="sysobj"/g, '');
    return { F, svg, says: `drawn as the top of the page draws the brief’s network: the network ${EV.e(F.sim.id)} (${EV.e(F.sim.label)}) ran on, which had exactly these changes, with every value as recommended` }; },
  // in the page the drawing is as wide as its column; a click on it, or on "full size", shows it at full size over the page (2026-11-30, the operator:
  // "we can't just show big new recommended network on small sized frame, but allow user to see the whole big one when they click to see detail")
  recNetPic(m) { const M = m || EV.M, N = EV.recNet(M); if (!N.edits.length || !EV.netSvg) return '';
    const P = EV.recNetSvg('rec-net-pic', M); if (!P) return '<p class="sm mut" id="rec-net-none">No simulation of the session had exactly these changes, so the recommended network is not drawn.</p>';
    return `<div class="rec-pic" data-part="picture"><h4>The recommended network <button class="big-open" data-act="recbig" title="Show the recommended network at full size, over the page; Esc, ✕ or a click beside it closes it">${EV.BIG_ICON}full size</button></h4><div class="ev-scroll rec-small" data-act="recbig" title="Click to see the recommended network at full size">${P.svg}</div><p class="sm">${P.says}</p></div>`; },
  recParts() {
    const M = EV.M, rec = M.report && M.repRec && EV.seen(M.repRec.id) ? M.report.recommendation : M.report && !M.repRec && EV.s.step == null ? M.report.recommendation : null, kn = M.brief && M.brief.knobs;
    if (rec == null) return null; if (typeof rec !== 'object') return { text: String(rec) };
    const same = (a, b) => (typeof a === 'number' || typeof b === 'number' ? Number(a) === Number(b) : EV.knNum(a) === EV.knNum(b) || String(a) === String(b)), all = Object.entries(rec);
    return !kn ? { differ: all, same: [], unnamed: [], known: false } : { differ: all.filter(([k, v]) => !(k in kn) || !same(v, kn[k].default)), same: all.filter(([k, v]) => k in kn && same(v, kn[k].default)), unnamed: Object.keys(kn).filter(k => !(k in rec)), known: true };
  },
  // ---- the header strip: labelled fields on one line, each a small label above its value; only what is recorded by the replay's step
  stripField: (id, label, value, title) => `<div class="hf" data-f="${id}"${title ? ` title="${EV.e(title)}"` : ''}><span>${label}</span><b>${value}</b></div>`,
  strip: (fields, id) => `<div class="ev-head" id="${id}">${fields.map(q => EV.stripField(...q)).join('')}</div>`,  // the same strip, from a list of [field, label, value, hover]: the set-up page shows the one its session will have
  // every agent of a session and its AI model (2026-11-30, the operator: "show all ai models for each agent"): from session.json's models where it
  // has them (since 2026-11-30), else from its flags (the researcher's model; the judge's when on; the supervisor's in the arm supervised)
  agentModels(m) {
    const f = (m && m.flags) || {}, sv = f.supervisor && typeof f.supervisor === 'object' ? f.supervisor : null, k = (m && m.models) || {}, here = 'the model server on this machine', out = [];
    const res = k.researcher || (m && m.model ? { model: m.model, server: here } : null);
    const own = 'its own (the model takes none)', rt = f.researcher && f.researcher.takes_temperature === false ? own : f.temperature;
    if (res) out.push(['researcher', res, rt, f.draft_tokens]);
    if (k.judge || (f.judge === 'on' && m.model)) out.push(['judge', k.judge || { model: m.model, server: here }, 0, null]);
    if (k.supervisor || sv) out.push(['supervisor', k.supervisor || { model: sv.model || m.model, server: sv.server_id === 'openrouter' ? 'OpenRouter' : here }, sv ? (sv.takes_temperature === false ? own : sv.temperature) : null, sv ? sv.draft_tokens : null]);
    return out;
  },
  agentModelsField(m) {
    const e = EV.e, A = EV.agentModels(m); if (!A.length) return EV.nr;
    const short = x => String(x || 'not recorded').split('/').pop();
    const say = A.map(([who, x, t, d]) => `${who}: ${x.model || 'not recorded'}, ${x.server || 'where it ran: not recorded'}${x.providers ? ` (providers ${x.providers})` : ''}${t != null ? `, temperature ${t}` : ''}${d != null ? `, thinking up to ${d} tokens` : ''}`).join('. ');
    return [A.map(([who, x]) => `<span class="sm">${e(who)}</span> ${e(short(x.model))}`).join(' · '), say];
  },
  headStrip() {
    const M = EV.M, S = EV.s, row = EV.files.row || {}, m = M.meta || {}, e = EV.e, seen = EV.seen, live = S.step == null || S.step >= M.steps.length - 1, R = EV.recParts();
    const used = M.sims.filter(q => !q.same_as && q.exp !== 'X0' && seen(q.id)).length;  // the model stands in the session's summary
    const kn = (M.brief && M.brief.knobs) || {}, kv = ([k, v]) => `${EV.label(k, (kn[k] || {}).meaning)} ${e(EV.adjVal(k, v))}`, rec = !R ? null : R.text ? e(R.text) : R.differ.length ? `<span data-exact="1">${R.differ.map(kv).join(', ')}</span>` : R.known ? "every knob at the brief's default" : EV.nr;
    const N = R ? EV.recNet() : null, recAll = rec == null || !N || !(N.may || N.edits.length) ? rec : `${N.edits.length ? e(N.words.join('; ')) : 'the network as given'} · ${rec}`;
    const f = EV.stripField;
    const ended = row.running ? '<span class="pill live">running</span>' : !live ? `<span class="mut">at step ${S.step + 1} of ${M.steps.length}</span>` : m.how ? e(m.how) + (m.agreement ? ` · <span title="${e(m.agreement === 'both agreed' ? 'The supervisor agreed to end with the final report (the both-agree ending)' : 'The session ended without the supervisor’s agreement' + (m.agreement_why ? ': ' + m.agreement_why : ''))}">${e(m.agreement)}</span>` : '') : `ending ${EV.nr}`;
    return `<div class="ev-head" id="ev-head">${f('brief', EV.term('Brief', 'Brief'), M.brief ? EV.briefName(M.brief.id) : EV.nr)}${f('session', EV.term('Session', 'Session'), e(M.id))}${(() => { const am = EV.agentModelsField(m); return Array.isArray(am) ? f('models', 'AI models', am[0], am[1]) : f('models', 'AI models', am); })()}${f('how', 'How it ended', ended, live ? m.how : '')}
      ${f('sims', EV.term('Simulation', 'Simulations'), `${live ? m.simulations ?? (M.old ? M.sims.length : row.simulations ?? used) : used}${row.allowed ? ' of ' + row.allowed : ''}`)}
      ${f('rec', 'Recommends', recAll == null ? `<span class="mut">no recommendation${M.ended && live ? '' : ' yet'}</span>` : recAll, N && N.edits.length ? `Network changes: ${N.words.join('; ')}. Settings: the knobs that differ from the brief's defaults, or all at the defaults` : R && R.known && R.differ.length ? "The knobs of the recommendation that differ from the brief's defaults" : '')}
      ${S.op ? `<span data-by="operator" class="hf-op">${f('policy', '<i class="sw"></i>' + EV.term('Scheduling policy', 'Scheduling policy'), EV.policyText(row))}${f('gap', 'Gap to the best', EV.gapText(row) || '<span class="mut">not scored</span>')}</span>` : ''}
      <div class="hf hf-level noprint" data-f="level" title="Brief: the page as laid out for a first reading. Full: every folded section open."><span>Detail</span><span class="hf-row"><b class="seg"><button data-act="level" data-id="brief" class="${S.full ? '' : 'on'}">Brief</button><button data-act="level" data-id="full" class="${S.full ? 'on' : ''}">Full</button></b>${window.EV_EXPORT ? '' : `<a class="hf-btn" id="hf-agents" href="agents.html?session=${e(M.id)}" target="_blank" rel="noopener" title="Every call of the local model in this session, in order: what each agent (the researcher, the judge, the supervisor) was given, what it wrote before its answer, its answer and its tokens. Opens in a new tab.">Agent transcripts</a>`}</span></div>
      ${EV.LEAN ? '' : `<div class="hf hf-walk noprint" data-f="walk" title="A guided walk for a first reading: one sentence about each section, from this session's own records"><span>Walk</span><b><button data-act="walk" class="${S.walk ? 'on' : ''}">${S.walk ? 'Leave the walk' : 'Walk me through this session'}</button></b></div>`}</div>`;
  },

  // ---- the final report by the replay's step (absent before its step, not greyed), and its expected result as rows:
  // the target first; outputs that only repeat a setting are left out (the full final report in the detail pane shows them)
  repNow() { const M = EV.M; return M.report && (M.repRec ? EV.seen(M.repRec.id) : EV.s.step == null) ? M.report : null; },
  expRows(rep) {
    const M = EV.M, e = EV.e, g = EV.goalOf(M.brief), conds = (M.brief && M.brief.goal && M.brief.goal.conditions) || [], of = k => conds.find(q => new RegExp('^\\s*' + k + '\\b').test(q));
    if (!rep || !rep.expected || typeof rep.expected !== 'object') return null;
    const all = Object.entries(rep.expected).filter(([k]) => !['link_rate_bps', 'weight_udp'].includes(k)).sort(([a], [b]) => (g ? (b === g.target) - (a === g.target) : 0));
    const row = ([k, v]) => `<tr data-k="${e(k)}"><td>${e(TH_DATA.PLAIN[k] || k)} ${of(k) ? `<span class="sm" title="${e(of(k))}">the brief allows ${EV.readHtml(of(k)) || e(of(k))}</span>` : ''}</td><td class="num">${EV.v4(k, v)}</td></tr>`;
    // the short list of the Overview: the goal's target and the measures the brief's conditions name; a brief without a goal: the first three rows
    return { all, top: g ? all.filter(([k]) => k === g.target || of(k)) : all.slice(0, 3), row };
  },

  // ---- section 5, "What it proposes": the final report as one argument, in this order: the aim (and who set it); the
  // proposed adjustment (each recommended setting beside the value the session started from); the expected result in
  // short; because (the claims that support the recommendation, then those that say how the system behaves); but (the
  // claims that say when it would be wrong, then "holds when" and "breaks when"); the explanation, folded. Every line is
  // the model's own text or a recorded value; the page only orders them. A claim's part in the argument is its "role"
  // (supports, background, limits), which the harness requires since READABLE_PAGE.md; a report recorded without roles
  // shows its claims in one list. A session without a final report says so here, with how it ended.
  repTxt: v => (Array.isArray(v) ? v.map(q => EV.e(q)).join(' · ') : EV.e(v ?? 'not recorded')),
  // a claim's role, the part of the argument it stands in, and what that part says. The role "background" (how the system behaves) is shown as the DIAGNOSIS: the
  // word is the page's, for the reader (the operator's choice, 2026-11-15); the record's role keeps its name, and the AI is still told "background"
  ROLES: [['background', 'diagnosis', 'say how the system behaves'], ['supports', 'because', 'give reasons for the recommendation'], ['limits', 'but', 'say when the recommendation would change']],
  claimBtn(q) { const S = EV.s, e = EV.e, n = q.evidence.filter(id => (EV.marks['rec:' + id] || {}).tick).length;
    return `<button class="chip claim${S.claim === q.n ? ' on' : ''}" data-act="claim" data-id="${q.n}" data-kind="${q.kind}" data-role="${q.role || ''}" data-wd="c:${q.n}"><b>claim ${q.n}</b>${EV.claimBeyond && EV.claimBeyond(q).length ? ` <span class="warnc rs" data-beyond="1">${EV.BEYOND}</span>` : ''}<span class="ct" data-own="model">${e(q.text)}</span><span class="sm cl-ev">${EV.claimMarks(q, EV.seen)}${q.evidence.length ? ` · ${q.evidence.length} evidence item${q.evidence.length === 1 ? '' : 's'}` : ''}${n ? ` · ${n} reviewed` : ''}${Array.isArray(q.rulings) ? ` · ${q.rulings.length ? 'cites ' + q.rulings.map(r => `${e(String(r.ruling))} ${e(String(r.result))}, its rule ${(r.rules || []).map(x => e(String(x.outcome))).join(' and ') || 'not recorded'}`).join('; ') : 'cites no ruling'}` : ''}</span></button>`; },
  // the setting a recommended value stands for, in the page's words and without its unit: "ratio 0.5 → 0.30295"
  adjVal: (k, v) => TASK_VIEW._rate(String(v)).replace(/^Tcp/, ''),
  proposesCard() {
    const M = EV.M, S = EV.s, e = EV.e, rep = EV.repNow(), m = M.meta || {}, live = S.step == null || S.step >= M.steps.length - 1, txt = EV.repTxt;
    const head = `<h2>What it proposes</h2><p class="sec-q">What does it recommend, on what evidence, and where does that stop being true?</p>`;
    const open = `<p class="sm noprint" style="margin-top:10px">open on the right: ${rep ? '<a data-act="open" data-t="report" data-id="report">the full final report</a> · ' : ''}<a data-act="open" data-t="brief" data-id="brief">the brief</a> · <a data-act="open" data-t="session" data-id="${e(M.id)}">the session's summary</a></p>`;
    // a running session: the parts of the report as empty places, which the final report fills when it arrives: six, and a seventh ("What limits the
    // result") in a session whose instructions ask the report for it (the harness since 2026-11-15; the session's own prompt says so)
    const asksLimit = typeof m.prompt === 'string' && m.prompt.includes('- limit:');
    const now = EV.liveNow(), due = !!now && now.phase === 'reply', parts = now ? `<div id="pr-slots" data-slot="report">${[['The aim', 'what it set out to find'], ['Recommended configuration', 'the network changes and the settings it recommends, beside where the session started'], ['The expected result', 'what it expects those settings to give'], ...(asksLimit ? [['What limits the result', 'why it is not better, and the settings that made no meaningful difference']] : []), ['Because', 'its claims, each with its evidence'], ['But', 'where the recommendation stops being true'], ['The explanation', 'in its own words']]
      .map(([t, says], i) => `<div class="pr-b pr-slot"><h3><span class="st-n">${i + 1}</span>${t}</h3><p class="sm"><span class="mut">empty</span> · ${says}</p></div>`).join('')}</div>` : '';
    if (!rep) return `<div class="ev-card" id="s-proposes">${head}${live ? `<p id="ov-none"><b>No final report${M.ended ? '' : ' yet'}.</b> ${M.ended ? `The session ended: ${m.how ? e(m.how) : EV.nr}.` : `The session is still running${due ? `: ${now.mode ? 'the final report is due in the reply being written' : 'the reply being written may hold it'}` : ''}.`}</p>${parts}` : '<p id="ov-none" class="sm">No final report by this step.</p>'}${open}${EV.shareBar()}</div>`;
    const R = EV.recParts(), X = EV.expRows(rep), kn = (M.brief && M.brief.knobs) || {}, g = (M.brief && M.brief.goal) || {}, lab = k => EV.label(k, (kn[k] || {}).meaning);
    // 1 · the aim, and who set it: the brief's goal in words when the operator gave one; the goal the AI states in its report when the brief left it open
    const aim = g.kind === 'given' ? `<p id="pr-aim" data-aim="given"><b>Find ${EV.aimWords(g) || 'not recorded'}.</b> <span class="st-by" data-by="operator"><i class="sw"></i>set by the operator</span></p><p class="sm lc4" id="ov-goal" data-own="model" title="The goal as the final report states it">${txt(rep.goal)}</p>`
      : `<p id="pr-aim" data-aim="${g.kind === 'open' ? 'open' : ''}"><span id="ov-goal" class="lc4" data-own="model">${txt(rep.goal)}</span></p><p class="sm"><span class="st-by" data-by="model"><i class="sw"></i>${g.kind === 'open' ? 'chosen by the AI' : 'as the final report states it'}</span>${g.kind === 'open' ? ` · the brief left the aim open, and the AI states its aim here, <b class="aim-end">at the end</b>` : M.brief ? '' : ` · the brief: ${EV.nr}`}</p>`;
    // 2 · the proposed adjustment: each recommended setting that differs, beside the value the session started from (the brief's default)
    const adj = !R ? EV.nr : R.text ? e(R.text) : `<p id="ov-rec" class="pr-adj" data-exact="1">${R.differ.map(([k, v]) => `<span class="rk" data-knob="${e(k)}">${lab(k)} <b>${k in kn ? e(EV.adjVal(k, kn[k].default)) + ' → ' : ''}${e(EV.adjVal(k, v))}</b></span>`).join('<span class="pr-sep">, </span>') || (R.known ? '<span class="sm">no setting differs from where the session started</span>' : EV.nr)}</p>
      ${R.known ? `<p class="sm" id="ov-def" data-exact="1">everything else unchanged${R.same.length || R.unnamed.length ? `: ${[...R.same.map(([k, v]) => `${EV.LABEL[k] || k} ${EV.setVal(k, v)}`), ...R.unnamed.map(k => `${EV.LABEL[k] || k} ${EV.setVal(k, kn[k].default)} (not named in the report)`)].map(e).join(' · ')}` : ''}</p>` : ''}`;
    // the recommended configuration (2026-11-23, the operator): the network changes first, in words, or none; then the settings. A brief whose network cannot change: the settings alone
    const N = R ? EV.recNet() : null, cfg = !N || !(N.may || N.edits.length) ? adj : `<div class="pr-cfg" data-part="net"><h4>Network changes</h4>${N.edits.length ? `<ol class="pr-net" data-exact="1">${EV.recNetWords().map(w => `<li>${e(w).split(String.fromCharCode(10)).join('<br>')}</li>`).join('')}</ol>${EV.recNetPic()}` : '<p class="pr-net-none">none: the network as given</p>'}</div><div class="pr-cfg" data-part="settings"><h4>Settings</h4>${adj}</div>`;
    // 3 · the expected result: the target's measure and those the conditions name
    const left = X ? X.all.length - X.top.length : 0;
    const exp = !X ? `<p class="lc4">${e(String(rep.expected ?? 'not recorded'))}</p>` : `<table class="xr" id="ov-exp-top"><tbody>${X.top.map(X.row).join('')}</tbody></table>${left ? `<p class="sm" id="ov-exp-more"><a data-act="open" data-t="report" data-id="report">${left} more in the final report</a></p>` : ''}`;
    // 4 and 5 · because, and but: the claims by their role; a report recorded without roles: one list
    const roles = M.claims.length > 0 && M.claims.every(q => q.role), of = r => M.claims.filter(q => q.role === r), group = ([r, , says]) => (of(r).length ? `<p class="pr-role sm" data-role="${r}">${EV.term('Claim', 'claims')} that ${says}</p><div class="claims">${of(r).map(EV.claimBtn).join('')}</div>` : '');
    // what limits the result (why it is not better) and the settings whose tested values made no meaningful difference: two parts of a report since
    // 2026-11-15, in the AI's words and by its own list; a report recorded before has neither, and then the page shows no such part
    // the short report of a supervised session (2026-11-18) states its aim, its recommendation, what limits the result, its explanation and its claims: the parts it is
    // not asked for (the expected values, the list of settings that made no difference, when it holds and breaks) have no block here
    const short = !!M.supervised && typeof rep.holds_when === 'string' && !rep.holds_when.trim() && !rep.breaks_when.trim() && !Object.keys(rep.expected || {}).length; let nth = 0; const nx = () => ++nth;
    const nd = short || M.supervised ? null : Array.isArray(rep.no_difference) ? rep.no_difference : null, hasLim = typeof rep.limit === 'string' && rep.limit.trim() !== '';
    const lim = hasLim || nd ? `${hasLim ? `<p id="pr-limit" data-own="model">${txt(rep.limit)}</p>` : ''}${nd ? `<p class="sm" id="pr-nodiff" data-exact="1">${nd.length ? `Made no meaningful difference, by its own list: ${nd.map(k => `<span class="nd-k" data-knob="${e(k)}">${lab(k)}</span>`).join(', ')}` : 'Its list of settings that made no meaningful difference is empty.'}</p>` : ''}` : '';
    const diag = roles && of('background').length ? EV.ROLES.filter(q => q[1] === 'diagnosis').map(group).join('') : '', nb = i => i + (diag ? 1 : 0) + (lim ? 1 : 0);  // the diagnosis: a part of its own, before the reasons
    // the line of the counts, and under it the print button, which is always there (greyed until a claim is chosen): choosing a claim changes no height
    const counts = `<p class="sm" id="pr-counts">${EV.claimCounts(M.claims)}</p><p class="sm noprint" id="pr-print"><button data-act="print" data-id="${S.claim || ''}"${S.claim ? '' : ' disabled title="Choose a claim first"'}>print the evidence sheet${S.claim ? ` of claim ${S.claim}` : ' of a claim'}</button></p>`;
    const mis = EV.moments(M).report, when = `<div class="ov-when"><h4>Holds when</h4><p data-own="model">${txt(rep.holds_when)}</p><h4>Breaks when</h4><p data-own="model">${txt(rep.breaks_when)}</p></div>`;
    const because = !M.claims.length ? '<p class="sm">The report states no claims.</p>' : roles ? (EV.ROLES.filter(q => q[1] === 'because').map(group).join('') || '<p class="sm">No claim is given as a reason.</p>') : `<p class="sm" id="pr-noroles">This report was recorded before claims had roles: its claims in one list.</p><div class="claims">${M.claims.map(EV.claimBtn).join('')}</div>`;
    const but = `${roles ? EV.ROLES.filter(q => q[1] === 'but').map(group).join('') || '<p class="sm">No claim says when the recommendation would change.</p>' : ''}${when}`;
    const blk = (n, key, title, body) => `<div class="pr-b" data-pr="${key}"><h3><span class="st-n">${n}</span>${title}</h3>${body}</div>`, beyond = EV.beyondPart ? EV.beyondPart() : '';   // beyond: the report's part beyond the brief (the change-fixed mode, 2026-12-11)
    return `<div class="ev-card" id="s-proposes">${head}<div id="s-report" data-by="model">
        ${blk(nx(), 'aim', 'The aim', aim)}${blk(nx(), 'adjust', 'Recommended configuration', cfg + EV.confirmBlock())}${short ? '' : blk(nx(), 'expected', 'The expected result', exp)}
        ${lim ? blk(nx(), 'limit', 'What limits the result', lim) : ''}${diag ? `<div class="pr-b" data-pr="diagnosis"><h3><span class="st-n">${nx()}</span>${EV.term('Diagnosis', 'Its diagnosis')}</h3>${diag}</div>` : ''}${blk(nx(), 'because', roles || !M.claims.length ? 'Because' : 'Its claims', because + counts)}${short ? '' : blk(nx(), 'but', 'But', but)}${Array.isArray(rep.ideas) ? blk(nx(), 'ideas', 'Its ideas', EV.ideasBrief(rep.ideas)) : ''}${beyond ? blk(nx(), 'beyond', 'Beyond the brief', beyond) : ''}
        <details class="pr-b" data-pr="explanation" id="pr-expl"${S.more || S.full ? ' open' : ''}><summary><h3 style="display:inline"><span class="st-n">${nx()}</span>The explanation</h3> <span class="sm">folded · the model's own words</span></summary><div id="ov-expl" data-own="model">${txt(rep.explanation)}</div></details>
        ${mis ? `<p class="sm" data-step="${mis.step}">${EV.warn('a number in the report differs from its measurement', `It wrote “${mis.rows[0].written}”; measured ${mis.rows[0].measured}`)} · <a data-act="open" data-t="report" data-id="report">the report's numbers against the measurements</a></p>` : ''}</div>${open}${EV.shareBar()}</div>`;
  },

  // ---- how to read this page: open on a reader's first visit, closed afterwards
  howTo() {
    return `<details class="ev-card" id="s-how"${EV.s.how || EV.s.full ? ' open' : ''}><summary><b class="how-h">How to read this page</b> <span class="sec-q">What is a turn, a test, a check?</span></summary>
      <div class="ev-top" style="margin-top:10px"><div><h3>How a session is built<span class="sm"> · this session's counts; click a box to go to that part</span></h3>${EV.structureMap()}</div>
        <div><h3>Who produced it</h3>${EV.legend()}<h3>The turn loop</h3>${EV.turnLoop()}</div></div>
      <h3>The words</h3><table><tbody>${Object.entries(EV_DEF).map(([k, v]) => `<tr><td style="white-space:nowrap"><b>${EV.e(k)}</b></td><td>${EV.e(v)}</td></tr>`).join('')}</tbody></table>
      <h3>Using the page</h3><ul class="sm" id="how-use" style="margin:0;padding-left:18px">
        <li>A record's name is a letter and a number: <b>H</b> hypothesis, <b>X</b> experiment, <b>S</b> simulation, <b>E</b> result table, <b>C</b> check, <b>V</b> verdict, <b>N</b> note of the harness, <b>Q</b> request to a tool, <b>T</b> tool result, <b>R</b> final report. The number is its order in the session.</li>
        <li>Whatever can be clicked shows the pointer and a change of background under it. A click never moves the page: what is chosen opens in the pane on the right.</li>
        <li>A few clicks do move the page. A row of “What it needed to find out” brings its notebook card into view.</li>
        <li>A box of “How a session is built” goes to its part of the page. So does a line of “How it worked as a researcher” that names a section. The guided walk goes from section to section.</li>
        <li>“What it needed to find out”: the board shows each hypothesis in the column of its turn; an arrow leads to a hypothesis that follows from it, in the colour of the result that led onward. Point at a box to read why it matters, what it follows from and what was found; click it to open its test. Under the board, folded: the same test by test, and turn by turn who did what (every record of a turn in the column of whoever made it, with what it says and on what ground).</li>
        <li>A test's detail: a box of its picture opens what it stands for directly under the picture (a simulation, the verdict, the hypothesis that followed); the test stays in view.</li>
        <li>“The same, test by test”, under the board: click a row to go to its card in the notebook. The notebook: click a card to open its test; a number in “Result” opens its simulation.</li>
        <li>“Looking closer”: click a line to open that view. Best so far, and the simulations of each turn: click a dot to open that simulation.</li>
        <li>“The system”: click an object to see its settings beside the picture. “What this session is made of”: click a mark to open it; point at a mark to read what it is.</li>
        <li>The session flow, the tree and the tests list: click an item or a row to open it. The session's summary: click any item on the left to open it there.</li>
        <li>An experiment's panel: click a test or a simulation to open it. A simulation's charts over time: point at a chart, and the same moment is marked in all of them.</li>
        <li>The Operator tab, the sweep: click a numbered circle to open that simulation; a dark circle stands for several at one place, and a click lists them under the map.</li>
        <li>A session that is running: the banner at the top says where the work is, and for how long. A dashed square, or the word “empty”, is a place whose record is not there yet; a pulsing dot marks the places the work can fill next.</li>
        <li>The page reads new records by itself and marks them for half a minute. It never moves by itself: what you are reading stays where it is, and when a new turn begins a small note under the banner says so (its button takes you there). A place that is never filled stays drawn empty after the session ended.</li>
        <li>A word with a dotted line under it is a setting, a measure or a part of the network. Point at it, or reach it with the Tab key, and a small box says what it is; the text itself is never changed.</li>
        <li>Point at a part of the picture in “The setting”, and its settings and the measures taken there are set off wherever they stand on the page. Point at a marked word, and its part of the picture is set off.</li>
        <li>Home: click a row to open that session; click a column title to sort. Compare sessions: tick two or more to see them side by side; click a first test that held to open it in its session.</li></ul>
      <p class="sm">“Work log”: the sequence of the model's steps and its stated reasons. “Operator columns”: anything operator-only, shown when the switch at the top is on.</p></details>`;
  },

  // "Two agents" (EV.agentsCard) and "The session at a glance" (EV.glance) are kept but not drawn (the operator, 2026-11-22: the page showed too much);
  // "Turn by turn: who did what" is the folded detail of "What it needed to find out" (EV.turnsFold, drawn by EV.findCard)
  sessionTab() {
    if (EV.LEAN) return `${EV.headStrip()}${EV.legendBar()}${EV.banner ? EV.banner() : ''}${EV.settingCard()}
      <div class="ev-main ev-lean"><div>${EV.findCard()}</div>
        <div class="ev-side"><div class="ev-card" id="p-detail">${EV.paneTabs()}${EV.s.pane === 'queue' ? EV.queueView() : ''}${EV.detail()}</div></div></div>`;
    return `${EV.headStrip()}${EV.legendBar()}${EV.banner ? EV.banner() : ''}${EV.settingCard()}${EV.findCard()}
      <div class="ev-main"><div>${EV.notebookCard()}${EV.proposesCard()}${EV.researchCard()}${EV.closerCard()}</div>
        <div class="ev-side"><div class="ev-card" id="p-detail">${EV.paneTabs()}${EV.s.pane === 'queue' ? EV.queueView() : ''}${EV.detail()}</div></div></div>${EV.howTo()}`;
  },
});
EV.act = Object.assign(EV.act || {}, { more() { EV.s.more = !EV.s.more; EV.draw(); } });
// ---- a drawing at full size, over the page (2026-11-30): a layer of its own outside #ev, so the page's redrawing every few seconds leaves it open; the page
// under it keeps its place (nothing scrolls it, the scroll bar stays); Esc, the ✕ or a click beside the drawing closes it, and the key or button that opened
// it has the focus again. While it is open the page's keys (the replay's arrows) do nothing
EV.BIG_ICON = '<svg class="big-ic" viewBox="0 0 16 16" width="13" height="13" aria-hidden="true"><path d="M9.5 2.5h4v4M13.5 2.5 9 7M6.5 13.5h-4v-4M2.5 13.5 7 9" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';
EV.bigShow = (title, svg, under, from) => {
  EV.bigHide(); const L = document.createElement('div'), w = (svg.match(/viewBox="0 0 ([\d.]+) /) || [])[1];
  L.className = 'ev ev-big'; L.id = 'ev-big'; L.setAttribute('role', 'dialog'); L.setAttribute('aria-modal', 'true'); L.setAttribute('aria-label', title);
  L.innerHTML = `<div class="big-panel"><div class="big-head"><h4>${title}</h4><span class="sm mut">full size · Esc, ✕ or a click beside it closes it</span><button class="big-x" data-big="close" title="Close (Esc)" aria-label="Close">✕</button></div>`
    + `<div class="big-body"${w ? ` style="--big-w:${w}px"` : ''}>${svg}</div>${under ? `<p class="sm big-under">${under}</p>` : ''}</div>`;
  L.addEventListener('click', ev => { if (ev.target === L || ev.target.closest('[data-big=close]')) EV.bigHide(); });
  L.addEventListener('wheel', ev => { const b = L.querySelector('.big-body'); if (!b || !b.contains(ev.target) || (b.scrollHeight <= b.clientHeight && b.scrollWidth <= b.clientWidth)) ev.preventDefault(); }, { passive: false });
  document.body.appendChild(L); EV.bigFrom = from || null; L.querySelector('.big-x').focus({ preventScroll: true });
  const B = L.querySelector('.big-body'); if (B.scrollWidth > B.clientWidth + 1) B.insertAdjacentHTML('beforebegin', '<p class="sm mut big-more">wider than the screen: it scrolls sideways</p>');   // as the board says when it is wider than its card
};
EV.bigHide = () => { const L = document.getElementById('ev-big'); if (!L) return; L.remove(); const f = EV.bigFrom; EV.bigFrom = null;
  if (f && document.contains(f) && f.focus) f.focus({ preventScroll: true }); };
window.addEventListener('keydown', ev => { if (!document.getElementById('ev-big')) return; if (ev.key === 'Escape') { EV.bigHide(); ev.preventDefault(); } if (ev.key !== 'Tab') ev.stopImmediatePropagation(); }, true);
EV.act = Object.assign(EV.act || {}, { recbig(id, t) { const P = EV.recNetSvg('rec-net-big'); if (P) EV.bigShow('The recommended network', P.svg, P.says, t); } });
