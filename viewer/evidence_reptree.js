/* The new final report (--report-tree, 2026-12-13, the operator): the explanation drawn as one tree. The surprise on top with its size; under it the
   reasons, each an idea with its share and its standing (a label in words and colour), and the records that show it, each with how it is known; the
   ruled-out branch apart; the sum of the shares (said, never refused); then the prediction and the lesson, the recommendation in one line beside the
   best measured settings, and the appendix. A click on a record opens it, as everywhere on the page. A report of the old form: reportBody as before. */
(function () {
  const ST = { 'confirmed': ['ok', 'a result decided the whole idea, and it held'], 'shown by a reading': ['ok', 'a reading on record shows it holds, as the supervisor agreed'],
    'failed': ['no', 'a result decided the whole idea, and it failed'], 'contradicted by a reading': ['no', 'a reading on record shows it is wrong, as the supervisor agreed'],
    'tested': ['mid', 'tested, but no result decided the whole idea'], 'not tested': ['none', 'no test or reading decided it'], 'given up': ['none', 'the researcher gave it up'] };
  const css = `.rt{--rt-ok:#1d7a46;--rt-no:#b3261e;--rt-mid:#9a6700;--rt-none:#6b6b6b}
.rt-top{border:2px solid #555;border-radius:8px;padding:10px 14px;margin:8px 0 6px;background:rgba(127,127,127,.06)}
.rt-top h3,.rt-two h3{margin:0 0 4px}.rt-size{font-weight:600}
.rt-kids{display:flex;gap:10px;align-items:stretch;flex-wrap:wrap;margin:0;padding:14px 0 0;border-top:2px solid #999;position:relative}
.rt-r{flex:1 1 240px;border:1px solid #888;border-radius:8px;padding:8px 10px;position:relative}
.rt-r:before{content:'';position:absolute;top:-16px;left:50%;height:14px;border-left:2px solid #999}
.rt-out{border:1px dashed #999;border-radius:8px;padding:8px 10px;margin-top:12px;opacity:.9}
.rt-rh{display:flex;gap:6px;align-items:baseline;flex-wrap:wrap}.rt-share{font-weight:600}
.rt-lab{font-size:var(--f-note);padding:1px 6px;border-radius:9px;border:1px solid currentColor}
.rt-lab[data-c=ok]{color:var(--rt-ok)}.rt-lab[data-c=no]{color:var(--rt-no)}.rt-lab[data-c=mid]{color:var(--rt-mid)}.rt-lab[data-c=none]{color:var(--rt-none)}
.rt-ns{font-size:var(--f-note);color:var(--rt-no);font-weight:600}
.rt-ev{margin:6px 0 0;padding-left:18px}.rt-ev li{margin:3px 0}.rt-known{font-size:var(--f-note);opacity:.8}
.rt-two{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:10px}.rt-two>div{border:1px solid #bbb;border-radius:8px;padding:8px 10px}
.rt-rec{margin-top:10px}.rt-app{margin-top:10px}`;
  const fmt = v => typeof v === 'number' ? String(+v.toPrecision(4)) : String(v);
  EV.treeReport = () => {
    const M = EV.M, e = EV.e, rep = M.report, A = rep.added || {}, t = rep.tree || {}, brief = M.brief || {}, kn = brief.knobs || {}, g = (brief.goal || {}).target || {};
    if (!document.getElementById('rt-css')) { const s = document.createElement('style'); s.id = 'rt-css'; s.textContent = css; document.head.appendChild(s); }
    const ids = s => e(String(s || '')).replace(/\b([FYHSETVCGR]\d+)\b/g, (m) => M.byId[m] ? EV.link(m) : m);
    const unit = g.measure ? ` ${e(g.measure)}` : '', size = Number(t.size) || 0;
    const lab = (st) => { const [c, w] = ST[st] || ['none', st]; return `<span class="rt-lab" data-c="${c}" title="${e(`Its standing in the ledger: ${st}. ${w}.`)}">${e(st)}</span>`; };
    const why = y => { const w = (M.whys || []).find(q => q.id === y); return w ? `<p class="sm" data-own="model">${EV.hl(w.guess || w.body && w.body.guess || '')}</p>` : ''; };
    const runW = r => `${r.run}${r.cc ? ' ' + r.cc : ''}${r.window ? `, ${fmt(r.window[0])}–${fmt(r.window[1])} s${r.part === 'measured part' ? ' (its measured part)' : ''}` : ''}`;
    const runsOf = x => (x.runs || []).length ? ` <span class="rt-known" title="The run each number of this record comes from, with its congestion control and the time window the number covers (added by the harness, --number-context)">· ${e(x.runs.map(runW).join('; '))}</span>` : '';
    const leaves = (b, a) => !(b.evidence || []).length ? `<p class="rt-ns" title="No record is named under this branch: the harness marks it not supported">not supported: no record named</p>`
      : `<ul class="rt-ev">${b.evidence.map((x, i) => { const k = ((a.evidence || [])[i] || {}).known || ''; return `<li data-leaf="${e(x.record)}">${EV.link(x.record)} <span data-own="model">${EV.hl(x.says)}</span>${k ? ` <span class="rt-known" title="How this record is known, from the ledger (added by the harness)">· ${e(k)}</span>` : ''}${runsOf((a.evidence || [])[i] || {})}</li>`; }).join('')}</ul>`;
    const branch = (b, a, i) => `<div class="rt-r" data-rt="reason" data-idea="${e(b.idea)}"><div class="rt-rh"><b>${EV.link(b.idea)}</b>
        <span class="rt-share" title="${e('The part of the surprise this reason explains, as the researcher states it, in the unit of the size')}">${fmt(b.share)}${unit}${size ? ` (${Math.round(100 * b.share / size)}%)` : ''}</span>${lab(a.standing || 'not tested')}</div>${why(b.idea)}${leaves(b, a)}</div>`;
    const R = (t.reasons || []).map((b, i) => branch(b, (A.reasons || [])[i] || {}, i)).join('');
    const out = t.ruled_out ? `<div class="rt-out" data-rt="ruled_out"><div class="rt-rh"><b title="The idea the researcher says the records ruled out">Ruled out:</b> <b>${EV.link(t.ruled_out.idea)}</b>${lab((A.ruled_out || {}).standing || 'not tested')}</div>${why(t.ruled_out.idea)}${leaves(t.ruled_out, A.ruled_out || {})}</div>` : '';
    const sm = A.sum || {}, sum = `<p class="sm rt-sum" title="Added by the harness: the shares need not add up to the size; the sum is shown, never refused">The shares add up to <b>${fmt(sm.shares)}</b>${unit} of the size ${fmt(sm.size)}${sm.per_cent != null ? ` (<b>${sm.per_cent}%</b>)` : ''}.</p>`;
    const AX = A.explanation || {}, untested = AX.label ? `<p class="sm" data-rt="untested" title="Added by the harness: the reasons whose ideas were never tested carry more than half of the shares (--untested-label; a label, never a refusal)"><span aria-hidden="true">⚠</span> <b>Explanation untested</b>: ${AX.per_cent}% of the shares rest on ${AX.untested.map(EV.link).join(', ')}, never tested.</p>` : '';
    const p = rep.prediction || {}, rec = rep.recommendation || {}, diff = o => Object.keys(o || {}).filter(k => String(o[k]) !== String(rec[k])), pr = (EV.files || {}).prediction;
    const pk = diff(p.params), pw = (pk.length ? pk : Object.keys(p.params || {})).map(k => `${EV.label(k, (kn[k] || {}).meaning)} ${e(fmt(p.params[k]))}`).join(', ');
    const AP = A.prediction || {}, src = (p.from || p.how ? `<p class="sm" title="Where the researcher says the number comes from (--prediction-source)">From ${p.from ? `<b>${EV.link(p.from)}</b>` : 'no idea named'}: <span data-own="model">${EV.hl(p.how || '')}</span></p>` : '')
      + (AP.label ? `<p class="sm" data-rt="prediction-label" title="Added by the harness: the predicted number matches a stored simulation that differs from the predicted case in one setting only (--prediction-source)"><span aria-hidden="true">⚠</span> ${EV.hl(p.how ? AP.label.split(" The researcher's how:")[0] + ' (its how is the line above)' : AP.label)}</p>` : '');
    const pred = `<div data-rt="prediction"><h3>The prediction</h3><p>${pw}${pk.length ? ' <span class="sm">(the rest as recommended)</span>' : ''}: <b>${e(p.output || '')} ${e(fmt(p.value))}</b></p>${src}
      <p class="sm">${pr ? `Run once after the session: <b>${e(fmt(pr.value))}</b> (${e(pr.run || '')})` : 'Not run yet: the operator runs it once after the session and puts the result here.'}</p></div>`;
    const les = `<div data-rt="lesson"><h3>The lesson</h3><p data-own="model">${EV.hl(rep.lesson || '')}</p></div>`;
    const P = A.practical || {}, line = o => Object.keys(o || {}).map(k => `${EV.label(k, (kn[k] || {}).meaning)} ${e(fmt(o[k]))}`).join(', ');
    const atRec = P.at_recommendation ? `measured at these settings: <b>${e(fmt(P.at_recommendation.value))}</b> ${e(P.measure || '')} (${EV.link(P.at_recommendation.simulation)})` : 'never run at exactly these settings';
    const best = (P.best || []).map(b => { const fx = Object.keys(b.fixed_changed || {}), fxs = fx.length ? ` · with ${fx.length === 1 ? 'a fixed setting' : 'fixed settings'} changed: ${line(b.fixed_changed)}` : '';
      return `<li>${EV.link(b.simulation)}: <b>${e(fmt(b.value))}</b>${Object.keys(b.differs || {}).length ? ` · differs from the recommendation in ${line(b.differs)}` : fx.length ? ' · the recommended knobs' : ' · the recommended settings'}${fxs}</li>`; }).join('');
    const recB = `<div class="rt-rec" data-rt="recommendation"><h3>Recommended</h3><p>${line(rec)} <span class="sm">· ${atRec}</span></p>
      ${best ? `<p class="sm" title="Added by the harness, from the simulations">The best measured ${e(P.measure || '')} in this session:</p><ul class="sm">${best}</ul>` : ''}</div>`;
    // --report-lines (12-18): a line for each setting compared; what it gave and its records are the harness's, the why the researcher's
    const setting = s => String(s || '').split(/,\s*/).map(p => { const [k, ...v] = p.split('='); return `${EV.label(k.trim(), (kn[k.trim()] || {}).meaning)}${v.length ? ' ' + e(v.join('=')) : ''}`; }).join(', ');
    const cmp = Array.isArray(rep.compared) && rep.compared.length ? `<div class="rt-rec" data-rt="compared"><h3 title="One line for each setting the session compared: what it gave, with its records, is written by the harness from the records; why it gave that is the researcher’s sentence">Settings compared</h3><ul class="sm">${rep.compared.map(c => `<li><b>${setting((c || {}).setting)}</b>${(c || {}).gave ? `: ${ids(c.gave)}` : ''}${(c || {}).why ? ` · <span data-own="model">${EV.hl(c.why)}</span>` : ''}</li>`).join('')}</ul></div>` : '';
    const ap = A.appendix || {}, fl = (ap.findings || []).map(f => `<li>${EV.link(f.id)} <span class="sm">(${e(f.status)})</span> ${EV.hl(f.text || '')}</li>`).join('');
    const app = `<details class="rt-app" data-rt="appendix"><summary><b>Appendix</b> · ${(ap.findings || []).length} other findings · ${(rep.ideas || []).length} ideas · ${(ap.open_questions || []).length} open questions</summary>
      <h4>Other findings</h4>${fl ? `<ul class="sm">${fl}</ul>` : '<p class="sm mut">none</p>'}
      <h4>Every idea, with its standing</h4>${Array.isArray(rep.ideas) && EV.ideasList ? EV.ideasList(rep.ideas) || '' : ''}
      <h4>Open questions</h4>${(ap.open_questions || []).length ? `<ul class="sm">${ap.open_questions.map(q => `<li>${ids(q)}</li>`).join('')}</ul>` : '<p class="sm mut">none</p>'}</details>`;
    return `<div class="rp rt" id="rp"><h2>${EV_ICON.report} ${EV.term('Final report', 'Final report')} <small>turn ${M.repRec ? M.repRec.turn : EV.nr} · ${EV.link((M.repRec || {}).id || '')}</small></h2>
      <div class="rt-top" data-rt="surprise"><h3>The surprise</h3><p data-own="model">${ids(rep.surprise)}</p>${(A.surprise_numbers || []).some(x => x.records.length) ? `<p class="sm" data-rt="surprise-numbers" title="Each number of the surprise with the records that hold it, their run, congestion control and time window (added by the harness, --number-context)">Its numbers: ${A.surprise_numbers.filter(x => x.records.length).map(x => `<b>${e(x.number)}</b> ${x.records.map(r => `${EV.link(r.record)} (${e(runW(r))})`).join(', ')}`).join(' · ')}</p>` : ''}<p class="sm">Its size: <span class="rt-size">${fmt(t.size)}${unit}</span></p></div>
      <div class="rt-kids">${R}</div>${out}${sum}${untested}<div class="rt-two">${pred}${les}</div>${recB}${cmp}${app}</div>`;
  };
})();
