// Set up and run. "New session" (the address ?tab=new, reached from Home's one button, or from a session's "Start a
// new session from this setup": ?tab=new&from=<session>): the set-up page. On a running session's page: the banner (evidence_live.js) with Stop. Everything goes through control.py's POST endpoints; the page itself writes no file.
// The operator's own simulation and sweep, on the Operator tab, are in evidence_oprun.js.
// ======================================================================================================
Object.assign(EV, {
  nw: { policy: 'share', budget: '', draft: 'on', tokens: '', temp: '', baseline: true, arm: 'supervised', resmodel: '', supmodel: '', notebook: 'off', norival: true, ideas: true, testlook: false, shownread: false, lookfor: false, runstart: false, findingsall: false, closebyidea: false, trim: false, onename: false, reptree: false, records: false, instruments: false, changefixed: true, picture: false, predsource: false, numctx: false, untestedlabel: false, untestedlist: false, idlenote: false, instrexample: false, keepopen: false, shownsame: false, closepart: false, bothagree: false, replines: false, notyetrun: false, gaplimit: false, evchecks: false, runlabels: false },  // blocks 6 and 7 of the set-up page; a researcher and a supervisor is what the form starts with (2026-11-25, the operator)
  briefs: {},  // brief id -> its file (null: it cannot be read), fetched once
  briefOf(id) { if (id && !(id in EV.briefs)) { EV.briefs[id] = undefined; EV.json(`../briefs/${id}.json`).then(b => { EV.briefs[id] = b; EV.draw(); }); } return EV.briefs[id]; },
  // who rules on a test (block 7 of the set-up page): one AI that judges its own tests, or a researcher and a supervisor, a second AI asked apart from it
  armField() { const a = EV.nw.arm || 'supervised'; return `<select data-ch="nw" data-k="arm" id="nw-arm" title="With a supervisor: the researcher proposes and does not rule on its own tests. A second AI, asked apart from it and never shown its reasons, reads each new guess against the records it cites, reviews each test before any simulation is run, and rules on what the checks mean"><option value="supervised"${a === 'supervised' ? ' selected' : ''}>a researcher and a supervisor</option><option value="hypotheses"${a === 'hypotheses' ? ' selected' : ''}>one AI, which judges its own tests</option></select>`; },
  // each agent's AI model (2026-12-01, the operator: "allow users to choose AI for researcher and supervisor, including local one"; the supervisor's
  // since 2026-11-30): the model server's own model on this machine (local) or a model on OpenRouter. The list is the server's (GET ../api/models:
  // OpenRouter's models that keep an answer format and can write a draft, each with its price), fetched once; any other id on OpenRouter can be
  // typed. nw.resmodel / nw.supmodel: empty for the agent's default (the researcher: local; the supervisor: DeepSeek V4 Flash), else the id or local
  MODEL_DEFAULT: { res: 'local', sup: 'deepseek/deepseek-v4-flash' },
  aiModels: null,   // GET ../api/models (EV.models is evidence_compare.js's: the sessions read)
  modelsOf() { if (EV.aiModels === null) { EV.aiModels = undefined; EV.json('../api/models').then(m => { EV.aiModels = m && Array.isArray(m.openrouter) ? m : { local: {}, openrouter: [], error: 'the list of models could not be read' }; EV.paintModels(); }); } return EV.aiModels; },
  paintModels() { document.querySelectorAll('#new-setup .nw-model').forEach(el => { el.outerHTML = EV.modelField(el.dataset.who); }); },
  modelField(who) {
    const e = EV.e, k = who + 'model', dflt = EV.MODEL_DEFAULT[who], v = String(EV.nw[k] || '').trim() || dflt, M = EV.modelsOf() || {}, L = M.local || {}, list = M.openrouter || [];
    const cost = x => x.in != null && x.out != null ? ` · $${x.in} / $${x.out} per million tokens in / out` : '';
    const listed = v === 'local' || list.some(x => x.id === v) || (!list.length && v === EV.MODEL_DEFAULT.sup);
    const opt = (id, text) => `<option value="${e(id)}"${id === v ? ' selected' : ''}>${e(text)}${id === dflt ? ' · the default' : ''}</option>`;
    const local = opt('local', `local: ${L.model ? L.model.split('/').pop() : 'the model server'}${L.up === false ? ' (not answering now)' : ''}`);
    const or = list.length ? list.map(x => opt(x.id, `${x.name}${cost(x)}${x.temp === false ? ' · its own temperature (it takes none)' : ''}`)).join('') : opt(EV.MODEL_DEFAULT.sup, M.openrouter ? 'DeepSeek: DeepSeek V4 Flash' : 'DeepSeek: DeepSeek V4 Flash (loading the list of OpenRouter…)');
    const says = who === 'res' ? 'The model that writes every reply of the researcher (and, with one AI that judges its own tests, judges each hypothesis)' : 'The model that reads, reviews and rules as the supervisor; used only with a supervisor';
    return `<div class="nw-model" data-who="${who}"><select data-ch="nw" data-k="${k}" data-pick="1" id="nw-${k}" title="${e(says)}. local: the model server on this machine. On OpenRouter: through this server's key${M.key === false ? ' (this server has none now: only local can run)' : ''}">`
      + `<optgroup label="on this machine">${local}</optgroup><optgroup label="on OpenRouter${M.error ? ' (' + e(M.error) + ')' : ''}">${or}</optgroup>`
      + `<option value="~other"${listed ? '' : ' selected'}>another model on OpenRouter: type its id…</option></select>`
      + `<input type="text" data-ch="nw" data-k="${k}" value="${listed ? '' : e(v)}" placeholder="maker/model, as on openrouter.ai/models" title="A model id on OpenRouter; checked when the session starts"${listed ? ' hidden' : ''}>`
      + (who === 'res' && M.credit && M.credit.left != null ? `<small class="nw-credit" title="What the OpenRouter key of this server may still spend: a session does not start when one request of an agent on OpenRouter could cost more">OpenRouter key: $${Number(M.credit.left).toFixed(2)} left of $${e(M.credit.limit)}</small>` : '')
      + `</div>`;
  },
  supModelField() { return EV.modelField('sup'); },
  // the no-rival mode (2026-12-10, the operator): with a supervisor only; sent only when ticked (flags). Ticked by default, and when a session's
  // settings are copied, since 2026-12-12 (the operator: "Every new session runs with --no-rival on. And I want to choose from the new session")
  noRivalField() { return `<label style="font-weight:400" title="No test names a rival or a competing guess. The supervisor reviews each test by three questions: does the hypothesis follow from its guess (Follows), can the test fail (Honest), does it test the claim and only it (Consistent). After the run the harness rules from the checks: every rule held, supported; one failed, refuted"><input type="checkbox" data-ch="nw" data-k="norival"${EV.nw.norival ? ' checked' : ''}> no rival</label>`; },
  // ideas free and tracked (2026-12-12, the operator; loop.py --ideas): a new session's choice, ticked by default, only with a supervisor
  ideasField() { return `<label style="font-weight:400" title="Ticked: a guess of why may be written in any turn, from any record or the brief; a guess that says again what an earlier one says is joined to it, not refused; every turn lists the guesses as IDEAS with their standing (not tested; tested, held or failed; given up), and the final report gets them and, beside each claim, the rulings it cites. Testing an idea stays the researcher's choice. Unticked: the chain rule (every later guess starts from a record made since the last guesses)"><input type="checkbox" data-ch="nw" data-k="ideas"${EV.nw.ideas ? ' checked' : ''}> ideas tracked</label>`; },
  // the supervisor's look after each test (2026-12-13, the operator; loop.py --test-look): a new session's choice, unticked unless ticked, only with no rival and ideas
  testLookField() { const can = EV.nw.arm === 'supervised' && EV.nw.norival && EV.nw.ideas; return `<label style="font-weight:400" title="Only with no rival and ideas tracked. Ticked: after the harness rules on each test from its rule, the supervisor answers one question with the result in hand: does it decide the whole idea, only the prediction, or only a part of the idea (which part)? The ideas list shows its answer beside the ruling, and an idea counts as confirmed or failed only when the answer is the whole idea. One supervisor call for each ruling. Unticked: the harness's ruling only, as before"><input type="checkbox" data-ch="nw" data-k="testlook"${EV.nw.testlook && can ? ' checked' : ''}${can ? '' : ' disabled'}> the supervisor says what it decides</label>`; },
  // a reading on record may show an idea holds (2026-12-13, the operator; loop.py --shown-by-reading): a new session's choice, unticked unless ticked, only with ideas
  shownReadField() { const can = EV.nw.arm === 'supervised' && EV.nw.ideas; return `<label style="font-weight:400" title="Only with ideas tracked. Ticked: the researcher may say that a reading on record already shows one of its ideas holds, as a passed test of it would (also when it gives up a hypothesis as already readable). The supervisor answers yes or no, with one sentence, in its look after the next reply (no call of its own); yes: the idea's standing is shown by a reading, with the reading's id. Unticked: as before"><input type="checkbox" data-ch="nw" data-k="shownread"${EV.nw.shownread && can ? ' checked' : ''}${can ? '' : ' disabled'}> the researcher may name it, the supervisor answers</label>`; },
  // the start of a run is part of the experiment (2026-12-13, the operator; loop.py --run-start): a new session's choice, unticked unless ticked
  reportTreeField() { const n = EV.nw, can = n.arm === 'supervised' && n.norival && n.ideas; return `<label style="font-weight:400" title="Only with no rival and the ideas tracked. Ticked: the final report is the surprise (two sentences that name a finding), the explanation as a tree (2 to 4 ideas, each with its share of the result and the records it rests on, and one idea ruled out), a prediction for a case not yet run, and the lesson; the harness adds how each record is known, the sum of the shares, the practical answer and an appendix. Unticked: the final report as before"><input type="checkbox" data-ch="nw" data-k="reptree"${n.reptree && can ? ' checked' : ''}${can ? '' : ' disabled'}> the final report: a tree</label>`; },
  oneNameField() { const n = EV.nw, can = n.arm === 'supervised' && n.ideas; return `<label style="font-weight:400" title="Only with the ideas tracked. Ticked: the agents are sent &quot;idea&quot; wherever they were sent &quot;guess&quot;, &quot;guess of why&quot; or &quot;whys&quot; (their instructions, every request and the answer form), defined once as your proposed cause for a result; this page then says &quot;idea&quot; too. The records keep their names (Y1, Y2). Unticked: the words as before"><input type="checkbox" data-ch="nw" data-k="onename"${n.onename && can ? ' checked' : ''}${can ? '' : ' disabled'}> one name: idea</label>`; },
  trimField() { const n = EV.nw, can = n.arm === 'supervised' && n.norival; return `<label style="font-weight:400" title="Only for the arm supervised without rivals. Ticked: the researcher's instructions leave out what each turn's message or the brief says again, and what only explains how the supervisor works inside (item f of the four-principles review); with the supervisor's look after each test, one sentence says when an idea fails. Unticked: the instructions as before"><input type="checkbox" data-ch="nw" data-k="trim"${n.trim && can ? ' checked' : ''}${can ? '' : ' disabled'}> shorter instructions</label>`; },
  closeByIdeaField() { const n = EV.nw, can = n.arm === 'supervised' && n.ideas && (n.testlook || n.shownread); return `<label style="font-weight:400" title="Only with ideas tracked and with the supervisor's look after each test or readings that show an idea. Ticked: a finding is closed only by a decision that names an idea the ideas list shows as confirmed or shown by a reading; a close that names only readings or runs is refused, with a note that says what is missing. The supervisor confirms each close in its look after the next reply, yes or no with one sentence; on a no the finding is due again. Unticked: as before"><input type="checkbox" data-ch="nw" data-k="closebyidea"${n.closebyidea && can ? ' checked' : ''}${can ? '' : ' disabled'}> only by a tested idea</label>`; },
  findingsAllField() { return `<label style="font-weight:400" title="Ticked: each look of the supervisor raises as many findings as it sees, listed with the most important first (the one that concerns the largest part of the result on top), and the researcher is shown them in that order. Unticked: at most 2 a look, as before"><input type="checkbox" data-ch="nw" data-k="findingsall"${EV.nw.findingsall ? ' checked' : ''}> as many as it sees</label>`; },
  runStartField() { return `<label style="font-weight:400" title="Ticked: the brief's description, as both agents read it, ends with one sentence: “What happens before measuring begins is part of the experiment: the start of each run belongs to the explanation.” A finding parked because it lies before the measured window is refused, and the harness says why. Unticked: as before"><input type="checkbox" data-ch="nw" data-k="runstart"${EV.nw.runstart ? ' checked' : ''}> it belongs to the explanation</label>`; },
  // what to look for (2026-12-13, the operator; loop.py --look-for): a new session's choice, unticked unless ticked, only with a supervisor
  recordsField() { return `<label style="font-weight:400" title="Ticked: series and measure also read each flow's rate over time (flow_rate), a table of the flows and one of the ports (what every simulation writes anyway); measure takes a statistic over the flows or the ports, with a filter, and min and max say which one; the probe has each switch port's own queue, marks, pauses and data sent. Unticked: the tools as before"><input type="checkbox" data-ch="nw" data-k="records"${EV.nw.records ? ' checked' : ''}> open them</label>`; },
  /* s088's review (2026-12-14): six switches, each off by default. NEW_SW: when each can be used, from the form's other boxes; NEW_SW_BODY: its name in the request */
  NEW_SW: {
    predsource: n => n.arm === 'supervised' && !!n.norival && !!n.ideas && !!n.reptree,
    numctx: n => n.arm === 'supervised' && !!n.norival && !!n.ideas && !!n.reptree && EV.setupKind() === 'rdma',
    untestedlabel: n => n.arm === 'supervised' && !!n.norival && !!n.ideas && !!n.reptree,
    untestedlist: n => n.arm === 'supervised' && !!n.ideas,
    idlenote: () => EV.setupKind() === 'rdma',
    instrexample: n => n.arm === 'supervised' && !!n.records && !!n.instruments,
    keepopen: n => n.arm === 'supervised' && !!n.norival && !!n.ideas && !!n.testlook,   /* queue item 2 after s089 (2026-12-15) */
    shownsame: n => n.arm === 'supervised' && !!n.ideas && !!n.shownread,   /* after s089 (2026-12-15) */
    closepart: n => n.arm === 'supervised' && !!n.norival && !!n.ideas && !!n.testlook,   /* the bundle's six (3a-3f of 2026-12-18) */
    bothagree: n => n.arm === 'supervised' && !!n.ideas && EV.setupKind() === 'rdma',   /* build 3 of 2026-12-30: the both-agree ending */
    replines: n => n.arm === 'supervised' && !!n.norival && !!n.ideas && !!n.reptree && EV.setupKind() === 'rdma',
    notyetrun: () => EV.setupKind() === 'rdma',
    gaplimit: () => EV.setupKind() === 'rdma',
    evchecks: n => n.changefixed === true && EV.setupKind() === 'rdma',
    runlabels: n => n.arm === 'supervised' && !!n.records && !!n.instruments },
  NEW_SW_BODY: { predsource: 'prediction_source', numctx: 'number_context', untestedlabel: 'untested_label', untestedlist: 'untested_list', idlenote: 'idle_note', instrexample: 'instrument_example', keepopen: 'keep_open', shownsame: 'shown_same_answer', closepart: 'close_part', bothagree: 'both_agree', replines: 'report_lines', notyetrun: 'not_yet_run', gaplimit: 'gap_limit', evchecks: 'evidence_checks', runlabels: 'run_labels' },
  swFrom(f, nw) { Object.keys(EV.NEW_SW_BODY).forEach(k => { nw[k] = f[EV.NEW_SW_BODY[k]] === true; }); },
  swField(k, title, label) { const can = EV.NEW_SW[k](EV.nw); return `<label style="font-weight:400" title="${title}"><input type="checkbox" data-ch="nw" data-k="${k}"${EV.nw[k] && can ? ' checked' : ''}${can ? '' : ' disabled'}> ${label}</label>`; },
  predSourceField() { return EV.swField('predsource', 'Only with the final report as a tree. Ticked: the prediction also names the idea of the tree its number comes from and says in one sentence how the number follows from records named by their ids; a number within 0.01 of a stored simulation that differs from the predicted case in one setting only is sent back once, then marked for the reader. Unticked: the prediction as before', 'the prediction says where its number comes from'); },
  numCtxField() { return EV.swField('numctx', 'Only with the final report as a tree, for an RDMA network. Ticked: beside each record of the tree the harness adds its run, its congestion control and the time window its number covers, and it traces the surprise’s numbers to the records that hold them. Unticked: as before', 'each number with its algorithm and time window'); },
  untestedLabelField() { return EV.swField('untestedlabel', 'Only with the final report as a tree. Ticked: when ideas never tested carry more than half of the tree’s shares, the report is marked “explanation untested” (a mark only, never a refusal). Unticked: no mark', 'mark an explanation that rests on untested ideas'); },
  untestedListField() { return EV.swField('untestedlist', 'Only with ideas and the arm supervised. Ticked: each turn’s message lists, before the budget, the open findings whose ideas have no test yet, and the ideas list shows each joined guess’s own words. Unticked: as before', 'list the untested ideas behind open findings'); },
  idleNoteField() { return EV.swField('idlenote', 'For an RDMA network. Ticked: a simulation’s line and record, and each reading over time, say when every flow had all its data, when that is before the end of their window (an average over it counts the time with nothing left to send). Unticked: as before', 'say when every flow finished early'); },
  keepOpenField() { return EV.swField('keepopen', 'Only with the supervisor’s look after each test. Ticked: an idea whose only failed tests decided only the prediction (in the supervisor’s look) is not closed when a new idea revises it: the new idea is recorded beside it, the idea stays open, and a note tells the researcher why. Unticked: a revision closes the idea it revises', 'keep an idea open when its tests missed only the number'); },
  shownSameField() { return EV.swField('shownsame', 'Only with readings that show an idea. Ticked: a reading named as showing an idea may name an idea of the same answer by the id it is to get; the claim is checked after that answer’s ideas are sorted out (one not accepted, or joined to another idea, is refused with the reason). Unticked: only ideas already on record', 'a reading may show an idea of the same answer'); },
  closePartField() { return EV.swField('closepart', 'Only with the supervisor’s look after each test. Ticked: when a test holds, the look is also shown the open findings tied to that idea and names the one the result explains; when the look says the result decides only a part of the idea, the harness closes that finding, as its own decision. Unticked: such a look closes nothing', 'close the finding a held test explains in part'); },
  bothAgreeField() { return EV.swField('bothagree', 'Only with ideas and the arm supervised, for an RDMA network. Ticked: at the start of the first turn with 4 or fewer simulations left, the supervisor is asked once what is still missing, from the harness’s lists (the findings still open, the ideas not tested, whether one port or server was read in detail, the numeric settings run at fewer than three values or not at both ends of their range), and the researcher reads its answer in that turn; when the researcher gives its final report, the supervisor is asked whether it agrees to end: while simulations are left, a no holds the report back with what is missing, at most twice; the report and the session say whether both agreed. Unticked: as before', 'end when both agree'); },
  reportLinesField() { return EV.swField('replines', 'Only with the final report as a tree, for an RDMA network. Ticked: the final report gets one line for each setting the session compared: the researcher says why it gave what it gave, and the harness writes the number and the records it comes from; the list of these settings is shown from the turn the simulations are used up. Unticked: the report as before', 'one line per setting compared'); },
  notYetRunField() { return EV.swField('notyetrun', 'For an RDMA network. Ticked: each turn that may still run simulations lists the brief’s settings no simulation has run yet: the defaults and each other choice of a setting with choices, at each cable length the brief names (never every value of a range). Unticked: no such list', 'list the brief’s settings not run yet'); },
  gapLimitField() { return EV.swField('gaplimit', 'For an RDMA network. Ticked: every reorder gap the agents are shown, in packets, stands beside its run’s reorder buffer, for example “29609 of 262144 (11%)”; the records keep their numbers. Unticked: the gap alone', 'show each reorder gap against the buffer'); },
  evidenceChecksField() { return EV.swField('evchecks', 'Only with fixed settings that may change, for an RDMA network. Ticked: the report’s runs beyond the brief may name a check (by its id, such as C11) as their evidence, read as the simulations of its experiment, as an evidence record is. Unticked: a check named there is refused and the report asked for again', 'a check may be the evidence beyond the brief'); },
  runLabelsField() { return EV.swField('runlabels', 'Only with instruments. Ticked: an instrument’s runs may also be named by a label, by a name that holds one run id, or by a setting only one run has; a name that stands for no run, or for several, is left out with the reason and the instrument runs on the others. Unticked: one such name refuses the whole instrument', 'instruments take a run’s label'); },
  instrExampleField() { return EV.swField('instrexample', 'Only with instruments. Ticked: the instrument’s line says plainly that it is the answer’s own field, naming stored runs and costing no simulation, and ends with a short worked example. Unticked: the line as before', 'explain instruments with an example'); },
  instrumentsField() { return `<label style="font-weight:400" title="Ticked (with more records, the arm supervised): the researcher may write its own measuring code, an instrument: C++ that runs inside the simulator while a stored simulation runs again. The supervisor reads it first (does it only read, does it measure what its sentence says); the harness builds it and runs it in a sandbox (time, memory and output limited, no network, no files outside its folder), and keeps its record only if the simulation's own files come out byte for byte as stored and its known number comes out. Unticked: no instrument"><input type="checkbox" data-ch="nw" data-k="instruments"${EV.nw.instruments ? ' checked' : ''}${EV.nw.records && EV.nw.arm === 'supervised' ? '' : ' disabled'}> let it write them</label>`; },
  lookForField() { return `<label style="font-weight:400" title="Ticked: the researcher's instructions get one paragraph after the work's purpose: “Before you explain a result, look at each run in four ways. Over time, from its very start: is it settled or still changing? By group: does the total hide groups that differ? By single flow or server: is one far from the rest? For bad events: when and where, and did any happen before measuring began? Ask for the rows over time, not one number.” The supervisor's texts do not change. Unticked: the instructions as before"><input type="checkbox" data-ch="nw" data-k="lookfor"${EV.nw.lookfor ? ' checked' : ''}> tell the researcher</label>`; },
  // the researcher's notebook (2026-12-10, part B of the notebook sheet; loop.py --notebook): a new session's choice, off unless chosen
  notebookField() { const v = EV.nw.notebook === 'on' ? 'on' : 'off'; return `<select data-ch="nw" data-k="notebook" id="nw-notebook" title="On: the researcher's answer has one more part, its notebook: notes of its own, in its own words, at most 1,200 characters. It is shown to the researcher again in every later request (only the latest) and never to the supervisor; it is never reviewed or refused. Each turn's notebook stands in that turn's work log. Off: the session runs as before."><option${v === 'off' ? ' selected' : ''}>off</option><option${v === 'on' ? ' selected' : ''}>on</option></select>`; },
  // the change-fixed mode (2026-12-11, the operator; loop.py --change-fixed): the RDMA form only, unticked unless ticked; sent only then (flags)
  changeFixedField() { return `<label style="font-weight:400" title="The researcher may change settings the brief fixes (not the network's shape), each within the values it is told and with a one-sentence reason. A simulation that changed one is marked “beyond the brief” on the page, in the records and in the final report; the recommendation stays the settings the AI may change."><input type="checkbox" data-ch="nw" data-k="changefixed" id="nw-changefixed"${EV.nw.changefixed ? ' checked' : ''}> the researcher may change them, with a reason</label>`; },
  // each simulation's picture (2026-12-11, the operator; loop.py --picture): the RDMA form only, unticked unless ticked; sent only then (flags)
  pictureField() { return `<label style="font-weight:400" title="Each simulation runs with the probe (every 1 ms unless its experiment asks for a finer one), and the harness reads its picture from its own files: goodput as a share of its ideal every 25 ms, the packets dropped and the longest queue at each kind of port before and after measuring starts, and each flow's share and largest gap. Both agents read it under the simulation's line without asking; the supervisor only for the simulations at hand."><input type="checkbox" data-ch="nw" data-k="picture" id="nw-picture"${EV.nw.picture ? ' checked' : ''}> both agents read each simulation’s picture</label>`; },
  // what the researcher's model field holds for a session's flags: empty for local, the default (every session before 2026-12-01), else the model's id
  resModelOf(f) { const v = (f || {}).researcher; return v && typeof v === 'object' && v.server_id === 'openrouter' ? v.model || '' : ''; },
  // what the supervisor's model field holds for a session's flags: empty for the default, local for a supervisor on this machine (every session before 2026-11-30)
  supModelOf(f) { const v = (f || {}).supervisor; if (!v || typeof v !== 'object' || f.arm !== 'supervised') return ''; return v.server_id === 'openrouter' ? (v.model === 'deepseek/deepseek-v4-flash' ? '' : v.model || '') : 'local'; },
  flags() {  // the choices of the panel as control.py takes them; a field left empty keeps the loop's default
    const n = EV.nw, o = { policy: n.policy, draft: n.draft, baseline: !!n.baseline, ...(n.arm && n.arm !== 'hypotheses' ? { arm: n.arm } : {}) }, num = (k, to) => { if (String(n[k]).trim()) o[to] = Number(n[k]); };
    num('budget', 'budget'); num('tokens', 'max_tokens'); num('temp', 'temperature');
    if (String(n.resmodel || '').trim()) o.researcher_model = String(n.resmodel).trim();
    if (n.arm === 'supervised' && String(n.supmodel || '').trim()) o.supervisor_model = String(n.supmodel).trim();
    if (n.arm === 'supervised' && n.norival) o.no_rival = true;
    if (n.arm === 'supervised' && n.ideas) o.ideas = true;
    if (n.arm === 'supervised' && n.lookfor === true) o.look_for = true;
    if (n.arm === 'supervised' && n.norival && n.ideas && n.testlook === true) o.test_look = true;
    if (n.arm === 'supervised' && n.ideas && n.shownread === true) o.shown_by_reading = true;
    if (n.runstart === true) o.run_start = true;
    if (n.findingsall === true) o.findings_all = true;
    if (n.arm === 'supervised' && n.norival && n.trim === true) o.trim = true;
    if (n.arm === 'supervised' && n.ideas && n.onename === true) o.one_name = true;
    if (n.arm === 'supervised' && n.norival && n.ideas && n.reptree === true) o.report_tree = true;
    if (n.arm === 'supervised' && n.ideas && (n.testlook || n.shownread) && n.closebyidea === true) o.close_by_idea = true;
    if (n.records === true) o.records = true;
    if (n.arm === 'supervised' && n.records === true && n.instruments === true) o.instruments = true;
    if (n.notebook === 'on') o.notebook = 'on';
    if (n.changefixed === true && EV.setupKind() === 'rdma') o.change_fixed = true;
    if (n.picture === true && EV.setupKind() === 'rdma') o.picture = true;
    Object.keys(EV.NEW_SW_BODY).forEach(k => { if (n[k] === true && EV.NEW_SW[k](n)) o[EV.NEW_SW_BODY[k]] = true; });
    return o;
  },

  // ---- "New session": the set-up page. Its seven blocks, the strip above Start and the two buttons are drawn by
  // brief_editor.js in a node of its own, which is kept when the page is drawn again (nothing typed is lost).
  newTab() {
    const st = EV.st, S = EV.s, running = st.sessions.filter(x => x.running).length;
    return `<div class="ev-card" id="new-setup"><h2>New session <small>one complete attempt by the AI at one ${EV.term('Brief', 'brief')} · ${EV.runningSays() || running + ' running now'}${S.from ? ` · filled from session ${EV.e(S.from)}` : ''}</small></h2>
      <p class="sec-q">What will the network be, what will the AI be asked, and what will it see?</p>${EV.legendBar()}
      <div id="be-kind" class="kind-pick" role="radiogroup" aria-label="The system to set up"><p class="kind-h"><b>The system to set up</b> <span class="sm">choose one</span></p>
        <label class="kind-card${EV.setupKind() === 'two' ? ' on' : ''}"><input type="radio" name="ev-kind" data-ch="kind" value="two"${EV.setupKind() === 'two' ? ' checked' : ''}>
          <svg viewBox="0 0 64 28" width="64" height="28" aria-hidden="true"><rect x="1" y="5" width="18" height="18" rx="4" fill="none" stroke="currentColor" stroke-width="1.6"/><rect x="45" y="5" width="18" height="18" rx="4" fill="none" stroke="currentColor" stroke-width="1.6"/><line x1="19" y1="12" x2="45" y2="12" stroke="var(--series-1)" stroke-width="2.4"/><line x1="19" y1="16" x2="45" y2="16" stroke="var(--series-2)" stroke-width="2.4"/></svg>
          <span><b>The two-host system</b><span class="sm">ready-made: two hosts, one link, a UDP and a TCP flow</span></span></label>
        <label class="kind-card${EV.setupKind() === 'net' ? ' on' : ''}"><input type="radio" name="ev-kind" data-ch="kind" value="net"${EV.setupKind() === 'net' ? ' checked' : ''}>
          <svg viewBox="0 0 64 28" width="64" height="28" aria-hidden="true"><rect x="1" y="1" width="14" height="11" rx="3" fill="none" stroke="currentColor" stroke-width="1.6"/><rect x="1" y="16" width="14" height="11" rx="3" fill="none" stroke="currentColor" stroke-width="1.6"/><rect x="25" y="8.5" width="14" height="11" rx="3" fill="none" stroke="currentColor" stroke-width="1.6"/><rect x="49" y="8.5" width="14" height="11" rx="3" fill="none" stroke="currentColor" stroke-width="1.6" stroke-dasharray="3 2"/><line x1="15" y1="6.5" x2="25" y2="12" stroke="var(--series-1)" stroke-width="2"/><line x1="15" y1="21.5" x2="25" y2="16" stroke="var(--series-2)" stroke-width="2"/><line x1="39" y1="14" x2="49" y2="14" stroke="currentColor" stroke-width="1.6" stroke-dasharray="3 2"/><path d="M56 11.2v5.6M53.2 14h5.6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
          <span><b>A network I build</b><span class="sm">drag and drop: add or remove hosts, links, applications, queues</span></span></label>
        <label class="kind-card${EV.setupKind() === 'rdma' ? ' on' : ''}"><input type="radio" name="ev-kind" data-ch="kind" value="rdma"${EV.setupKind() === 'rdma' ? ' checked' : ''}>
          <svg viewBox="0 0 64 28" width="64" height="28" aria-hidden="true"><rect x="10" y="1" width="12" height="8" rx="2" fill="none" stroke="currentColor" stroke-width="1.5"/><rect x="42" y="1" width="12" height="8" rx="2" fill="none" stroke="currentColor" stroke-width="1.5"/><rect x="4" y="19" width="12" height="8" rx="2" fill="none" stroke="currentColor" stroke-width="1.5"/><rect x="48" y="19" width="12" height="8" rx="2" fill="none" stroke="currentColor" stroke-width="1.5"/><line x1="10" y1="19" x2="16" y2="9" stroke="currentColor" stroke-width="1.2"/><line x1="54" y1="19" x2="48" y2="9" stroke="currentColor" stroke-width="1.2"/><line x1="12" y1="19" x2="46" y2="9" stroke="var(--series-2)" stroke-width="1.8" stroke-dasharray="4 3"/><line x1="52" y1="19" x2="18" y2="9" stroke="var(--series-2)" stroke-width="1.8" stroke-dasharray="4 3"/></svg>
          <span><b>An RDMA data-center network</b><span class="sm">Jakob's simulator: a fat tree, lossless or lossy, cables of any length, the network card and the switches as settings</span></span></label></div>
      <div id="be-host" data-kind="${EV.setupKind()}"></div></div>`;
  },
  // which set-up page is shown: the two-host system's (brief_editor.js) or the builder of a network (brief_net.js); remembered
  setupKind() { let v = null; try { v = localStorage.getItem('ev-kind'); } catch (x) { /* no storage */ } return v === 'net' ? 'net' : v === 'rdma' ? 'rdma' : 'two'; },
  async afterNew() {
    if (!document.getElementById('be-host')) return;
    // "Start a new session from this setup" opens the form of the session's own kind: the RDMA form (2026-11-30), the builder for a network, else the
    // two-host form. Until 2026-12-11 only an RDMA session switched it: a two-host session opened the RDMA form or the builder when that kind had been
    // chosen last, and the page said it was filled from that session (found by the notebook branch's checks)
    if (EV.s.from && EV.rdmaFrom !== EV.s.from) { EV.rdmaFrom = EV.s.from; const m = await EV.json(`../sessions/${encodeURIComponent(EV.s.from)}/session.json`);
      EV.fromMeta = m || null; EV.fromGiven = m && m.given ? m.given : null; const kind = !EV.fromGiven ? null : EV.fromGiven.program === 'rdma' ? 'rdma' : EV.net(EV.fromGiven) ? 'net' : 'two';
      if (kind && EV.setupKind() !== kind) { try { localStorage.setItem('ev-kind', kind); } catch (x) { /* no storage */ } return EV.draw(); } }
    if (EV.setupKind() === 'rdma') {
      if (typeof BRIEF_RDMA === 'undefined') { if (EV.brBusy) return; EV.brBusy = true;
        if (typeof BRIEF_EDITOR === 'undefined') await new Promise(ok => { const s = document.createElement('script'); s.src = 'brief_editor.js?t=' + Date.now(); s.onload = s.onerror = ok; document.head.appendChild(s); });
        await new Promise(ok => { const s = document.createElement('script'); s.src = 'brief_rdma.js?t=' + Date.now(); s.onload = s.onerror = ok; document.head.appendChild(s); }); }
      if (typeof BRIEF_EDITOR !== 'undefined' && !document.getElementById('be-css')) { const st = document.createElement('style'); st.id = 'be-css'; st.textContent = BRIEF_EDITOR.CSS; document.head.appendChild(st); }
      const h = document.getElementById('be-host'); if (!h || typeof BRIEF_RDMA === 'undefined') return;
      return BRIEF_RDMA.mount(h, { get st() { return EV.st; }, post: EV.post, flags: EV.flags, from: EV.s.from || null, after: async () => { EV.sig = ''; EV.briefs = {}; await EV.load(); },
        started: async id => { for (let i = 0; i < 40; i++) { const st = await EV.json('../api/status'); if (st && st.sessions.some(x => x.id === id)) break; await new Promise(ok => setTimeout(ok, 500)); } return EV.go({ view: 'session', sid: id, from: null }); } });
    }
    if (EV.setupKind() === 'net') {
      if (typeof BRIEF_NET === 'undefined') { if (EV.bnBusy) return; EV.bnBusy = true;
        // the builder draws on JointJS (vendor/joint.min.js, open source): the library first, then the drawing surface, then the builder
        for (const f of ['vendor/joint.min.js', 'brief_canvas.js', 'brief_net.js'].filter(f => f !== 'brief_canvas.js' || typeof NETC === 'undefined')) await new Promise(ok => { const s = document.createElement('script'); s.src = f + (f.startsWith('vendor/') ? '' : '?t=' + Date.now()); s.onload = s.onerror = ok; document.head.appendChild(s); }); }
      if (typeof BRIEF_EDITOR === 'undefined' && !EV.beCss) { EV.beCss = true; await new Promise(ok => { const s = document.createElement('script'); s.src = 'brief_editor.js?t=' + Date.now(); s.onload = s.onerror = ok; document.head.appendChild(s); }); }  // the builder uses the form styles of the two-host set-up page
      if (typeof BRIEF_EDITOR !== 'undefined' && !document.getElementById('be-css')) { const st = document.createElement('style'); st.id = 'be-css'; st.textContent = BRIEF_EDITOR.CSS; document.head.appendChild(st); }
      const h = document.getElementById('be-host'); if (!h || typeof BRIEF_NET === 'undefined') return;
      const mounted = BRIEF_NET.mount(h, { get st() { return EV.st; }, post: EV.post, e: EV.e, flags: EV.flags, after: async () => { EV.sig = ''; EV.briefs = {}; await EV.load(); },
        started: async id => { for (let i = 0; i < 40; i++) { const st = await EV.json('../api/status'); if (st && st.sessions.some(x => x.id === id)) break; await new Promise(ok => setTimeout(ok, 500)); } return EV.go({ view: 'session', sid: id, from: null }); } });
      // filled from a network session: its brief in the builder, as a saved brief opens (BRIEF_NET.open), under a new name as in the two-host form
      if (EV.s.from && EV.fromGiven && EV.net(EV.fromGiven) && BRIEF_NET.filledFrom !== EV.s.from) { const N = BRIEF_NET, g = EV.fromGiven, briefs = (EV.st && EV.st.briefs) || [];
        let id = `${g.id}-again`.slice(0, 56), n = 1; while (briefs.includes(id)) id = `${g.id}-again`.slice(0, 54) + '-' + (++n);
        N.filledFrom = EV.s.from; N.s = N.fromBrief(g); N.s.id = id; N.past = []; N.ahead = [];
        // the session's run settings too, as the two-host and the RDMA forms do (brief_rdma.js openFrom)
        const f = (EV.fromMeta && EV.fromMeta.flags) || {}, nw = EV.nw; nw.budget = ''; nw.draft = f.draft || 'on'; nw.tokens = f.max_tokens == null ? '' : String(f.max_tokens); nw.temp = f.temperature == null ? '' : String(f.temperature);
        nw.baseline = f.baseline !== false && f.baseline !== 'off'; nw.arm = f.arm === 'supervised' ? 'supervised' : 'hypotheses'; nw.resmodel = EV.resModelOf(f); nw.supmodel = EV.supModelOf(f); nw.notebook = f.notebook === 'on' ? 'on' : 'off'; nw.norival = true; nw.ideas = true; nw.testlook = f.test_look === true; nw.lookfor = f.look_for === true; nw.shownread = f.shown_by_reading === true; nw.runstart = f.run_start === true; nw.findingsall = f.findings_all === true; nw.closebyidea = f.close_by_idea === true; nw.trim = f.trim === true; nw.onename = f.one_name === true; nw.reptree = f.report_tree === true; nw.records = f.records === true; nw.instruments = f.instruments === true; EV.swFrom(f, nw);
        N.s.msg = { text: `Filled in from session ${EV.s.from} (its brief ${g.id}); it is saved under a new name, with the session's settings of its agents.` }; N.sync(); N.draw(); }
      return mounted;
    }
    if (typeof BRIEF_EDITOR === 'undefined') { if (EV.beBusy) return; EV.beBusy = true;
      await new Promise(ok => { const s = document.createElement('script'); s.src = 'brief_editor.js?t=' + Date.now(); s.onload = s.onerror = ok; document.head.appendChild(s); }); }
    const host = document.getElementById('be-host'); if (!host || typeof BRIEF_EDITOR === 'undefined') return;
    // the two-host form is offered the briefs without a network; one that has a network belongs to the builder (brief_net.js)
    BRIEF_EDITOR.mount(host, { get st() { const st = EV.st, net = new Set([...((st && st.network_briefs) || []), ...((st && st.rdma_briefs) || [])]); return net.size ? { ...st, briefs: st.briefs.filter(b => !net.has(b)) } : st; }, post: EV.post, e: EV.e, from: EV.s.from || null, flags: EV.flags,
      go: o => { Object.assign(EV.s, o); history.replaceState(null, '', EV.address()); },
      after: async () => { EV.sig = ''; await EV.load(); },
      started: async id => { for (let i = 0; i < 40; i++) { const st = await EV.json('../api/status'); if (st && st.sessions.some(x => x.id === id)) break; await new Promise(ok => setTimeout(ok, 500)); }  // until the loop has made its folder
        return EV.go({ view: 'session', sid: id, from: null }); } });
  },

  // ---- a running session: where its work is, what just arrived, and Stop (for a session started from this server): evidence_live.js
  banner() { return EV.liveBanner(); },
});
EV.chg = Object.assign(EV.chg || {}, {
  kind(t) { try { localStorage.setItem('ev-kind', t.value === 'net' ? 'net' : t.value === 'rdma' ? 'rdma' : 'two'); } catch (x) { /* no storage */ } EV.draw(); },
  nw(t) { const n = EV.nw, k = t.dataset.k;
    if (t.dataset.pick) {  // an agent's model chosen from the list: the agent's default is kept as empty; "another model" opens the box for its id
      const box = t.parentNode.querySelector('input[data-k="' + k + '"]'), other = t.value === '~other';
      if (box) { box.hidden = !other; if (other) box.focus(); }
      n[k] = other ? (box ? box.value.trim() : '') : t.value === EV.MODEL_DEFAULT[k.slice(0, 3)] ? '' : t.value; return; }
    n[k] = t.type === 'checkbox' ? t.checked : t.value;  // a field never draws the page again: it would lose the cursor to its neighbour
    if (k === 'draft') { const el = document.querySelector('#new-setup input[data-k=tokens]'); if (el) el.placeholder = n.draft === 'on' ? 32000 : 3000; }
    // the supervisor's look needs no rival, ideas and the arm supervised: its box follows them in place (the page is not drawn again); one that can no longer be used is unticked
    if (k === 'norival' || k === 'ideas' || k === 'arm' || k === 'testlook' || k === 'shownread') { const can = n.arm === 'supervised' && !!n.norival && !!n.ideas; document.querySelectorAll('input[data-k="testlook"]').forEach(b => { b.disabled = !can; if (!can) b.checked = false; }); if (!can) n.testlook = false;
      const can2 = n.arm === 'supervised' && !!n.ideas; document.querySelectorAll('input[data-k="shownread"]').forEach(b => { b.disabled = !can2; if (!can2) b.checked = false; }); if (!can2) n.shownread = false;
      const can3 = n.arm === 'supervised' && !!n.ideas && !!(n.testlook || n.shownread); document.querySelectorAll('input[data-k="closebyidea"]').forEach(b => { b.disabled = !can3; if (!can3) b.checked = false; }); if (!can3) n.closebyidea = false;
      const can4 = n.arm === 'supervised' && !!n.norival; document.querySelectorAll('input[data-k="trim"]').forEach(b => { b.disabled = !can4; if (!can4) b.checked = false; }); if (!can4) n.trim = false;
      const can5 = n.arm === 'supervised' && !!n.ideas; document.querySelectorAll('input[data-k="onename"]').forEach(b => { b.disabled = !can5; if (!can5) b.checked = false; }); if (!can5) n.onename = false;
      const can6 = n.arm === 'supervised' && !!n.norival && !!n.ideas; document.querySelectorAll('input[data-k="reptree"]').forEach(b => { b.disabled = !can6; if (!can6) b.checked = false; }); if (!can6) n.reptree = false; }
    // instruments need more records and the arm supervised: the box follows them in place (the page is not drawn again); one that can no longer be used is unticked
    if (k === 'records' || k === 'arm') { const can = !!n.records && n.arm === 'supervised'; document.querySelectorAll('input[data-k="instruments"]').forEach(b => { b.disabled = !can; if (!can) b.checked = false; }); if (!can) n.instruments = false; }
    Object.keys(EV.NEW_SW).forEach(s => { const can = EV.NEW_SW[s](n); document.querySelectorAll(`input[data-k="${s}"]`).forEach(b => { b.disabled = !can; if (!can) b.checked = false; }); if (!can) n[s] = false; });
  },
});
EV.inp = Object.assign(EV.inp || {}, { nw(t) { EV.chg.nw(t); } });  // as it is typed, so that a value that cannot be used is refused at once
EV.act = Object.assign(EV.act || {}, {
  new() { EV.go({ view: 'new', from: null }); },
  async stop() {
    if (!window.confirm(`Stop session ${EV.s.sid}? It ends where it is, without a final report.`)) return;
    EV.stopping = true; EV.stopMsg = ''; EV.draw();
    try { await EV.post('../api/stop', { session: EV.s.sid }); } catch (x) { EV.stopMsg = x.message; }
    EV.stopping = false; EV.sig = ''; EV.load();
  },
});
