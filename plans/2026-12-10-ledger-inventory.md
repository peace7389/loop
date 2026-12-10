# Ledger inventory: stage 0 of the ledger-format-2 sheet (2026-12-10)

The operator, 2026-12-10: "Ledger sheet: do stage 0 (the inventory) only. Hold the rest until the notebook test is
done."

Stage 0 asks, for every record type and field:
- where it is written;
- every place that reads it;
- whether the AIs' text uses it.

No code was changed for this file.

Line numbers are of main at f34dedb. The ledger is `sessions/<id>/ledger.jsonl`, one record per line, written by
`append()` (loop.py:342).

## How it was made, and what it may miss

- **Counts:**
  - every ledger on this machine: 77 sessions, of which 30 are in the arm "supervised", 3 in "plain", and 44 are older
    sessions with no arm flag (the arm "hypotheses" and the formats before it);
  - records of type draft and scratch were skipped unread, and drafts.jsonl was not opened.
- **Writers:** every `append()` call in harness/loop.py.
- **The AIs' text:**
  - loop.py, read by hand: render, shown, reading, findings_block, record_line, and the supervisor's request builders;
  - an ast scan of the field names each function reads;
  - a scan of what the AIs were actually sent: the request texts in every calls.jsonl, never the replies.
- **Other readers:**
  - four read-only passes: the harness's other files with checks/; the page's JS in two halves; the page checks in
    ~/research/tools/evidence_checks;
  - each claim of theirs that changes the plan was checked by hand (marked ✓).
- **Limits:**
  - a reader that reaches a field through an unusual variable name can be missed in the long JS files;
  - Claude chat reads the ledgers on GitHub, and that reader cannot be listed.

## 1. The envelope: keys of every record

| key | written | read |
|---|---|---|
| `id` | loop.py:344. See below. | Everywhere. In the AIs' text every record line starts with `[id]`. |
| `turn` | append() | render: "turn N"; `since`, `learned_since`; page turns; checks |
| `type` | append() | everywhere |
| `by` | append(); `BY` default per type (loop.py:48), checked against SOURCES | render (a model note), `standing_ruling`, the page's author marks, findings ("raised by you / the supervisor") |
| `parent` | append() | reading(): the request's arguments in the head of a reading; page links (evidence_exch.js, evidence_cards.js link) |
| `body` | append() | see the types |
| `ts` | append() | page time lines (evidence_live.js turnTimes), control.py:292 (session row); checks ev_live, research_recount |

How `id` is formed: the type's letter (`PREFIX`, loop.py:41), plus the count of that type so far, plus 1. The harness's
own first experiment is X0, S0, E0.

**So removing a record renumbers every later record of its type**, and the ids stand in the AIs' text. See S4 below.

`render()` (loop.py:719) writes one line, "[id] turn N type …", for every record whose type is not in HIDDEN
(loop.py:50):

- HIDDEN: draft, scratch, simulation, request, result, turn, judge, finding, decision, findings_end;
- a result is shown as its reading;
- a finding is shown in the findings list at the top of the turn.

**The page reads the file raw:**
- evidence.js:77 fetches `sessions/<id>/ledger.jsonl` through `EV.liveGet` ✓; evidence_compare.js:13 fetches other
  sessions' ledgers;
- control.py serves the file byte for byte (`send_head`, control.py:804-831), and `export_session.py:28` copies the raw
  lines into export_data.js;
- the page's model is built in evidence_data.js:41-199 (`EV_DATA.build`).

**So every format change reaches the page's JS** unless the server expands the records before serving them.

## 2. Record types

Sizes are over all ledgers.

- R = in the researcher's text, through `render` and `shown`.
- S = in a supervisor request, or in a short call of the researcher, through `record_line` and the request builders.

| type | records / sessions / KB | written (loop.py) | R | S | other readers |
|---|---|---|---|---|---|
| simulation | 2175 / 76 / 1,499 | 584, in `experiment()`: new run 573, reused run 569 (copies params and metrics), own measures 575-583 | hidden; its numbers reach R through the evidence lines | `record_line` 1604-1605 when cited: **every setting and every measure**; seen in requests of 9 sessions (s056-s075) ✓ | see S3 and S4 |
| review | 924 / 27 / 1,176 | 3817 (a round of a test's review), 4269 (a guess sent back), 4334 (a guess's ground) | `shown` 665-688; a test round prints **"The test: …" from `body.test`** | `record_line` 1608-1609, `_test_terms` 1795 | session_figures 156-229; page data L95/L116 (whole body), `supRounds` (evidence_notebook.js 92-99: the test copy; lean pane through evidence_test.js:72), cards supLine; checks ev_supervised, ev_v2 |
| why | 619 / 33 / 833 | 4328, plus the review copy `ground` 4329-4335 | `shown` 619-624: about, result, guess, unseen, matters, reason, revises, competes_with, restated, contested | `_case` 1502 (unseen), `guesses_text`, `competitor_text`, `ground_of` 1750, `restated_since` | page data L93 (whole body); `supGround`, `nbCard`, `nbWhys`, `transView` (evidence_notebook.js 82, 126, 252, 315: ground; full page); checks ev_chain |
| experiment | 446 / 77 / 762 | 530 | `shown` 631-638: kind, tests, question, varied and control (**indexed**, `b["control"]`), runs (label, params, clamped), decision_rules | through the reviewed test | page data L55-65, chain, cards, flow; audit.py 51-63; checks |
| result | 860 / 56 / 713 | 4283 | `reading` 699-708: every reading in full up to CAP | `_looked` 1487: the same readings | page meas |
| verdict | 706 / 66 / 704 | 4088 (ruling), 4303 (model, arm hypotheses), 4310 (after an objection) | `shown` 652-663 | `record_line` 1610; `rule_on`, `answer_objection` | `states`, `guess_refutations`; page; checks |
| evidence | 446 / 77 / 547 | 595 | `shown` 639-640: every line | `_measured` 1479 (last 60 lines), `record_line` 1602 | page live, more; checks |
| check | 793 / 67 / 486 | 605 | `shown` 641-651 | `record_line` 1606; `rule_on` 1918 | page data L55-65, margin; checks (void detection) |
| hypothesis | 832 / 70 / 471 | 4337 | `shown` 626-629: text, from_why, prediction, question, why | `_case` 1501 (text) | page data L78-90, find, marks, more; checks |
| note | 863 / 75 / 370 | 587 (a reused run: text, simulation, same_as), 3138 (a refused part), about 30 harness notes {text}, 4290 and 4414 (the model's observations) | render 739-742 (observations); `shown` 693-696: **any harness note prints its whole body as JSON** | – | control.py:112 (budget), :305; fairness.py:30; adrs_view.py:353; page refusals |
| report | 62 / 62 / 246 | 4416, after `check_report` 2013 | `shown`: the body as JSON | – | page; checks |
| request | 860 / 56 / 182 | 4282 | hidden; its args appear in its reading's head | – | page meas, steps |
| turn | 497 / 70 / 160 | 4154 | hidden | – | page turns, live, glance; checks |
| decision | 494 / 23 / 94 | 3193, 3198 | hidden; **`finding_states` → `findings_block` 3061: a parked finding's reason in every turn's text** | – | fairness.py:27; session_figures 126; page findings L30/L113 |
| finding | 215 / 24 / 82 | 3156 (researcher), 3377 (supervisor) | hidden as a record; `findings_block` lists it (id, by, turn, status, text, about) | `findings_for_supervisor` 3342 | page findings; cards supLine (see the end of this file); checks ev_evidence |
| drop | 104 / 32 / 59 | 3838 (harness), 4317 (model) | `shown`: for, why | – | page data |
| repair | 87 / 20 / 50 | 4003 | `shown` 689-691 | the review of the repaired test | page |
| findings_end | 24 / 24 / 36 | 3332 | hidden | – | session_figures 126; page findings |
| judge | 42 / 5 / 27 | 4321 (arm hypotheses) | hidden | – | page data L97 |
| malformed | 17 / 9 / 23 | 4250 | `shown`: error | – | page cards; adrs_view.py |
| rethink | 41 / 5 / 19 | 4323 (arm hypotheses) | `shown` 625 | – | `why_states`; checks ev_chain |
| objection | 1 / 1 / 1 | 4306 | `shown`: to, because | `answer_objection` 1989 | page data |
| draft, scratch | not opened | 4215 (draft: counts only since 12-04; the text is in drafts.jsonl) | hidden | – | control.py:223 (counts); move_drafts.py |

The body fields of every type, with how often each is present and filled, are in the appendix.

## 3. The fields stages 2 to 5 touch, and every reader

### S2: the nine fields "never filled"

They are never filled in s078, and in the supervised arm since s047, except `decision.reason`. The older and plain arms
still exist in the code and fill them.

| field | filled in | AIs' text | other readers |
|---|---|---|---|
| why.unseen, .matters, .reason | 6 older sessions (s041-s049); supervised only s044, s046 | `shown` (.get); `_case` and `ground_of` (unseen, .get) | ev_chain.py:59, :88 **index them: KeyError** if absent ✓ |
| hypothesis.question, .why, .prediction | prediction 43 older sessions, question 24, why 16; supervised only s044, s046 | `shown` (.get) | page: fallbacks (find L45 says "sessions before 14 November were not asked", already wrong for supervised); adrs_view.py:274, :340 (prediction "" becomes null); checks ev_readable 282/396, ev_notebook 96, ev_why 30 **index them** |
| **decision.reason** | **every parked finding: s056, s065, s069, s070** ✓ | **yes: `findings_block` prints "parked in turn N (reason)"** ✓ | fairness.py:27/62; page findings L30/L113 |
| experiment.control | 41 older sessions and the 3 plain ones; never in supervised | **`shown` indexes `b["control"]`: KeyError** if not written; `.get` keeps the text the same ✓ | page cards L109, chain L341/L356, flow L23/53/96 (all fall back) |
| check.rival | 40 older sessions; supervised only s052, s053 (before the competing guesses) | `shown` (.get) | page data L65; adrs_view.js 478, 620 (guarded) |

Two page readers would change wording:
- evidence_research.js:41 tests whether the key `question` exists. Once no hypothesis carries the key, a supervised
  session would read "not recorded: this session was recorded before hypotheses had a plain wording", which is false.
  This reaches researchCard, the Compare tab and walkSay.
- evidence_notebook.js:125 prints unseen and matters unguarded in a hover box of the full page, so it would show
  "undefined".

### S3: a simulation stores only the settings that differ

Readers that need every setting:

- **loop.py:505-506 (`experiment()`).** It finds an earlier run with the same settings by
  `tools.same(q.body.params)`. `tools.same` (tools.py:367-375) keys on exactly the settings it is given ✓. With fewer
  settings stored, no earlier run matches, and **the simulation is run again**. That changes behaviour and the budget,
  not only text.
- **loop.py:1605 (`record_line`).** It prints every setting of a cited simulation in the supervisor's requests and in
  a repair request. This happened in 9 sessions; the line in s075 is 1,041 characters ✓.
- **loop.py:2031-2033 (`check_report`).** It counts the values each knob took over all simulations before it accepts
  `report.no_difference`. A knob moved only between its default and one other value would count one value, so a
  correct report would be refused.
- **audit.py:28-32, :58** ("None" values). **confirm.py:111-114** is safe while params stays a dict and a missing
  setting means "as given".
- **The page:**
  - evidence_data.js:53-54 builds `M.sims` params;
  - the readers that would show missing or wrong settings: best L25 (the recommended run is no longer found), cards
    L89, chain L112-129 and L197-203, flow L86-87, heat L49, knob L19/34-35/86, net L242, more L59/81/146;
  - the settings table of a simulation's pane (evidence_panels.js `setTables`, built today, 2026-12-10) compares each
    setting with the default and with the experiment's other simulations;
  - the lean page's panes: resultPanel 56-72 (the settings shrink to the changed keys, and "fixed by the brief"
    becomes empty), expPanel 23, testBody (evidence_test.js 18-43), hypSims (88-103);
  - nbPlan1 (evidence_notebook.js 30-41, reached through find 69 and words 89), research "beyond" (65-67), words
    "Tried here" (145), objCard (evidence_system.js 92-94);
  - robust, because they merge params over the defaults: tiles, sysVals, the network picture, rdmaPic, simSays. This
    holds only if the fixed settings are exactly the brief's system settings plus the knob defaults;
  - the marks of the settings tables use `EV.simVal`, which falls back to the knob defaults only, not to the brief's
    system settings.
- **Checks:**
  - ev_stepc 84/136/160 fails;
  - ev_views 332 raises KeyError, and 141/178 change;
  - ev_page 26, research_recount 59, ev_words 64 and ev_settings 102 change.

### S4: a reused run as one short record

- **The note of a reused run is in the researcher's text** ✓:
  - `shown` prints a harness note's whole body as JSON, for example:
    `[N3] turn 1 note {"text": "simulation default of X1 has the same settings and seed as S0 (run r001): …", "simulation": "S1", "same_as": "S0"}`;
  - in s078, 16 of the researcher's requests carry such lines;
  - removing these notes also **renumbers every later note**: s078 has 20 notes, 7 of them reuse notes, and the other
    11 after the first reuse note would get new N ids in every later request ✓.
  - So S4 as written breaks hard rule 1, unless the notes stay or are rebuilt with their ids.
- **The short record must keep these keys:**
  - type simulation, label and parent;
  - `run_id`: `_ref_kinds` (3130) and `sort_out` (2304) map a run id to the last simulation that has it, and a void
    check (two labels on one run) is found by run id in session_figures, audit, the page (data L62-63) and about ten
    checks;
  - `same_as`: the budget count (3787), control.py:290, and about twenty page and check readers;
  - `structure` and `topology` where present: page chain L76/111/123;
  - `own` with its own measures (575-583): these are measured anew, not copied.
- **Metrics:**
  - `values_before` (1888) and `decided_by_little` (517) also find the original record, so they are unchanged;
  - most of the page reads them through evidence_data.js:53-54, so resolving `same_as` there covers them;
  - the page readers that would show a reused run as unmeasured: the rule texts, bars and close calls in
    evidence_read.js (51-54, 122, 154, 188, 210, 224, 256), which feed the board, testBody and nbCard; also test 23,
    46, 48, 101, panels 37-38, 54-72 and 113-115 (the measurements table and the charts), notebook 108, words 95, walk
    23, system 103, 155, 200, and index_full.html 104-112;
  - without `run_id`, `srcOf` (panels 49) finds no series file;
  - raw readers need their own fix: meas L23/29-31, more L59/81/147;
  - checks: ev_usable 221 and ev_readable 553 raise KeyError; ev_evidence 110-112 gets None.

### S5: the review copy in a guess, the test copy in a review

- **why.ground is not in the AIs' text.**
  - The guess's ground review is a record of its own (gate "ground", `for` = the guess), and that record is what
    `shown` prints.
  - Readers of the copy, all on the full page: `supGround` (evidence_notebook.js 82-83), nbCard 126, nbWhys 252, and
    transView 315-316, which would show "guess: not read" for every guess. The check ev_replay 24 counts the copy's
    words as the model's own (a quirk).
  - It can go once the page reads the gate-ground review whose `for` is the guess. That review already carries
    records_show, because, nearest_earlier, defect and warning.
- **review.test is in the researcher's text** ✓.
  - `shown` (674) prints "The test: …" from `body.test.decision_rules` for every round of a test's review: in s078, 16
    of the researcher's requests carry it.
  - When a test was held or sent back in round 1 and never run, this copy is the only record of the test.
    s078's G9 is the only place H3's test exists ✓.
  - The page reads it too: `supRounds` (evidence_notebook.js 92-99) shows each round's rule and rival ✓. It is on the
    lean page through testPanel (evidence_test.js:72), and on the full page through nbCard.
  - So the copy stays until the proposed test has a record of its own, and "The test: …" can be rebuilt from that
    record byte for byte, in the harness and in the page.

## 4. What this changes in the sheet

1. **decision.reason stays.** It is in the researcher's text and filled for every parked finding.
2. **S2 applies to the supervised arm only.** The arm "hypotheses" and the plain arm still fill those fields.
   experiment.control first needs `.get` in `shown`, and the checks that index the fields need `.get` too.
3. **S3 needs one helper for the full settings**, used by `experiment()`, `record_line`, `check_report`, audit, the
   page's model and its raw readers, and the checks. Without it a reused run is run again.
4. **S4 as written breaks hard rule 1:**
   - the reuse note is AI text, and removing it renumbers later notes;
   - workable: keep the note and shorten only the simulation record (no copied params or metrics; keep label,
     run_id, same_as, parent and own).
5. **S5 can remove why.ground, but not review.test yet:** that copy holds tests found nowhere else.
6. **The page and the export read the raw file.** One change in evidence_data.js covers most of the page, but the raw
   readers and about twenty page checks need their own changes.

## 5. The plan for stages 1 to 5 (for the operator's decision)

Sizes are for s078, whose ledger is 314,956 bytes today.

| stage | what | gain in s078 | risk |
|---|---|---|---|
| 1 | `"ledger_format": 2` in session.json; one reader module (harness/ledger_view.py: full settings, a reused run resolved, a test as it stood in a round) and its twin in evidence_data.js; no writer change yet | 0 | low: everything still reads format 1 |
| 2 | supervised arm only: stop writing why.unseen/matters/reason, hypothesis.question/why/prediction, experiment.control (after `.get` in `shown`), check.rival; **keep decision.reason** | 2.1 KB | low |
| 3 | settings that differ from the session's full settings (session.json "given" plus the knob defaults); every reader through the helper | about 23.8 KB | **high**: reuse, report check, supervisor text |
| 4 | the reused run's record without copied params and metrics; **the note stays** | about 2.7 KB beyond stage 3 | medium |
| 5 | why.ground removed, the page reads the ground review; review.test kept | 14.9 KB | low |

- **All stages:** about 43.5 KB, 14 % of s078's ledger. The sheet's full set would save about 54 KB (17 %), but it
  breaks rule 1 (S4's notes) and loses data (S5's tests).
- **What the AIs gain:** nothing. Their text stays the same by rule 1, so the gain is the file's size and its
  regularity only.

### Checks after every stage

The operator's text, completed:

- A converter from format 1 to format 2 that works on a copy in a scratch folder. Convert s078 and at least five other
  sessions from different weeks and arms.
- For each, at every turn boundary, build the AIs' text from the original ledger and from the converted one; they must
  be identical. The texts:
  - for the researcher: `render` and `findings_block`;
  - for the supervisor and the short calls: `record_line` of every record, `_measured`, `_looked`, `guesses_text`,
    and `_case` and `competitor_text` per hypothesis, `ground_of` per guess.
- The page's data for each converted session must equal that of the original: `EV.M` built by evidence_data.js in the
  headless browser the page checks use.
- Run any existing check scripts: harness_checks/, and the page checks through ev_all.sh on a scratch copy.

## Noticed on the way, not part of the sheet

- **The page's turn log has a bug.** In evidence_cards.js supLine (L98-103), every supervisor record that is not a
  ruling or a ground review falls into the "the test of … reviewed before any simulation" branch. That includes the
  supervisor's own findings (196 records), so a supervised turn with such a finding should show a broken line. Being
  checked and fixed apart from this sheet.
- **A wrong page sentence.** evidence_find.js L45 says the hypothesis's "why" was "not recorded: sessions before
  14 November 2026 were not asked for it". The supervised arm is not asked for it either.
- **Fixed on 2026-12-10, apart from this sheet.** The supervisor's part of a turn's record drew its findings and its
  review rounds as empty old-style test reviews. The harness read the supervisor's streamed answers on OpenRouter as
  Latin-1, which mangled every non-ASCII character of them in s069, s070, s077 and s078. See HISTORY.md.
- **The old pages read draft records.** By the JS reader agent's report (not opened by me): adrs_view.js 770-792,
  adrs_view_full.js 746-767 and index_old.html 56 read the bodies of draft and scratch records, and the parsers of
  index_runs.html 59 and index_full.html 91 keep them.

## Appendix: the body fields of every type

Over all ledgers: present / filled, then KB.

- **simulation:** label 2175/2175, run_id 2175/2175, params 2175/2175 (483.5 KB), metrics 2175/2175 (497.4 KB),
  same_as 560, structure 132, topology 132, own 107/91.
- **review:**
  - common: for 924/863, decision 924, defect 924, gate 879, because 637 (167.5 KB), records_show 549 (116.0 KB),
    nearest_earlier 549, warning 434;
  - older forms: rules 375, simulations 375, rival 341/46, reads 296;
  - test rounds: round 330, test 330 (172.7 KB), feedback 330/143, the questions honest, consistent, correct and their
    "why" 287 each, if_tested 287, if_competitor 287, missing 287/19, competes_with 287, follows 193, follows_why 193;
  - a guess sent back: result 61, guess 61, about 61;
  - rare: rival_outcome 54, doubt_if 54, cannot_tell 45, follows_part 29, stronger_rival 9, rival_is_weak 9,
    under_rival 9, after_restatement 9, cut 2, again 1.
- **why:** about 619, result 619, guess 619, unseen 619/74, matters 619/74, worth 619, reason 619/74, ground 488
  (278.2 KB), competes_with 230, observations 172, revises 151, restated 119 (114.6 KB), contested 16, from_feedback 13.
- **experiment:**
  - kind 441, tests 441/332, question 441/206, varied 441/331, control 441/163, runs 441 (282.4 KB),
    decision_rules 436/329 (273.2 KB), needs 169, measurements 43, observations 25/20;
  - format 1 of the oldest sessions: params, clamped, metrics, pass_if, rules 5 each.
- **result:** tool 860, result 860 (587.8 KB).
- **verdict:** for 706, result 706, because 706, next 706/538, fair 213, defect 213, checks 213, shows 212,
  experiment 212, questions 195 (151.2 KB), fits 195, competes_with 195, observations 175, follows 124, changed 22,
  doubt_if 17, cannot_tell 14, contested 8, misses 3, fits_again 1, after 1, stands 1, answer 1.
- **evidence:** experiment 441, lines 441 (479.3 KB). Format 1 (5 each): run_id, pass_if and the measured values.
- **check:** for 793, experiment 793, with_numbers 793, result 793, decision_rule 783, rival 783/573, rival_predicts
  783/768, competes_with 195, tolerance 41, within_tolerance 41, rule 10.
- **hypothesis:** text 832, prediction 832/555, follows_from 761, question 543/266, why 463/186, from_why 339,
  observations 63, judge 42.
- **note:** text 844, simulation 560, same_as 560, part 260, reason 260, refused 41, observations 19, requests 17, why 1.
- **report:** goal, recommendation, explanation, claims 62 each; expected 62/41, holds_when 62/41, breaks_when 62/41,
  open_questions 62/50, no_difference 35/12, limit 35, observations 20, structure 12/10.
- **request:** tool 860, args 860/859.
- **turn:** simulations_left, open_hypotheses, added 497 each; last_turn 497/29.
- **decision:** for, action and refs 494 each (refs filled 484); reason 494/8; auto 6.
- **finding:** about 215, text 215, name 212, from 196.
- **drop:** for 104, why 104, observations 64.
- **repair:** for 87, round 87, decision_rule 87, rival_predicts 87, runs 87/77, competes_with 77, rival 10/6.
- **findings_end:** findings 24.
- **judge:** guess, hypothesis, follows, because 42 each.
- **malformed:** error 17, content 17/10, refused 5.
- **rethink:** for, in_light_of, now, because 41 each; observations 1.
- **objection:** to, for, because, observations 1 each.
