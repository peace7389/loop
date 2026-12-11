# A mode in which the researcher may change fixed settings: the plan (2026-12-11)

The operator, 2026-12-11: "I want a mode in which the researcher may change settings the brief fixes, when it has a
reason. RDMA briefs only. Do not change code yet; write a plan in plans/." Then six requirements: a switch, default off,
byte for byte when off; any setting of the brief's "system" list except the network's shape; one sentence per changed
setting, stored and shown; the researcher told each setting's meaning and allowed values, with a safe range proposed for
each and the unsure ones marked; such a simulation marked in the ledger text, on the page and in the final report; the
existing realism check still run. "The plan must list every place that assumes a simulation changes only the brief's
knobs ... Say how long the researcher's instructions become, against the 10,500 limit. Say what you are unsure about.
Work on its own branch later; do not start a session."

No code was changed for this plan.

## How it was made

- A reader agent listed the places in harness/ and viewer/ that treat a simulation's settings as the knobs only. It
  opened no session data.
- I checked the claims the plan rests on against the code (marked ✓). Line numbers are those of main at cbfdaca (after
  the notebook and no-rival merges); the ones without ✓ are the reader's, and the viewer's may be off by a line or two.
- The sizes in section 4 were measured with `text_audit.py` and with `rdma.SETTINGS` on long-cable-compare-3.

## 0. The facts that shape the plan

- **Today a fixed setting can never reach the simulator.** `tools.clamp` (tools.py:310 ✓) keeps only the brief's knobs.
  A system key with another value is dropped and noted as [asked, used]. With the brief's own value it is dropped
  silently. `run_many` clamps again. The answer format (`answer_format`, loop.py:2734 ✓) lists only the knobs, with
  `additionalProperties: false`, so the model server cannot even send one.
- **The simulation record already holds every setting.** Its `params` is the run's params.json: brief values, knob
  defaults and the design's knobs (`tools.options`, tools.py:358 ✓). The experiment record's `runs[].params` holds the
  knobs only. So code that reads simulation records sees changed fixed settings for free; code that reads
  `runs[].params` does not.
- **Reuse already keys on every setting.** `design_key` (loop.py:188 ✓) is `tools.same(tools.options(clean))` plus the
  network key. Once `clean` carries the fixed changes, an identical earlier simulation is found and a different one is
  not. Nothing to change there.
- **The list of measures is worked out from the brief's own values** (rdma.py:210-269 ✓). `trafficScope` decides
  whether `local_frac`, `cross_site_frac` and the two gap measures exist. `pfc` and the long cables (sameSiteKm,
  crossSiteKm, fiberUsPerKm) decide the pause measures. The program writes 0 for a measure a simulation cannot have,
  which reads as a collapse (Claude chat's finding c, 2026-12-03). rdma.py already handles this for a setting that is a
  KNOB: it lists the measures for every choice the AI has. The same rule can widen the list for the fixed settings the
  mode opens.
- **The pre-run check already merges the simulation's values over the brief's** (loop.py:2182 ✓,
  `rdma.problems({**rdma.values(brief), **clean})`). Once `clean` carries the fixed changes, it checks them as well:
  headroom in the buffer, startSpreadUs within measureFromMs, measureFromMs below simTimeMs.
- **"The existing realism check" is the page's "Check realism"** (evidence_system.js:162 `rdmaSignsOf` ✓). It reads
  the run's own summary.json, so it already judges each simulation on its own values (a flow starved, a collapse, a
  card holding more than 8,192 packets out of order). The harness has no realism check of its own beyond the pre-run
  check above. Both keep running in the mode.
- **rdma.py's meanings and ranges never reach an agent today.** They go only to the page (/api/rdma). Every turn the
  researcher sees the brief as JSON: the values of the fixed settings, with no meanings and no ranges.

## 1. What the mode is

- **The switch.** `loop.py --change-fixed on|off`, default off, for a new session of an RDMA brief only (refused for
  any other brief, as `--no-rival on` is refused outside the arm supervised). A continued session keeps its own.
  `session.json` flags: `"change_fixed": true` only when on, so every older session.json reads as before. The New
  session page: one more tick in the RDMA form only, "fixed settings: the researcher may change them, with a reason",
  unticked. control.py passes it like `no_rival`. It works with every arm and with the notebook and no-rival switches.
- **What opens.** The 52 settings of long-cable-compare-3's system list that are not the network's shape (section 3).
  Closed: `rdma.FIXED_ONLY` (spines, leaves, leafSites, spineSites, cableKm, hostCableM, fiberUsPerKm) and hostsPerLeaf.
  hostsPerLeaf is not in FIXED_ONLY, but it sets how many servers there are and the probe's columns, so I count it as
  shape. The knobs stay knobs.
- **How a simulation changes one.** Each design gets one optional list, `fixed`:
  `[{"setting": <name>, "value": <value>, "why": <one sentence>}]`. The answer format gives `setting` an enum of the
  open settings, so a closed or unknown name cannot be sent. `why` is required in each item, so a change without a
  sentence cannot be sent either. A design still states every knob, as now. The value is checked by the harness
  against section 3's safe range. A value outside it is refused with the range, as a knob's value is clamped today. I
  propose to REFUSE rather than clamp: clamping a fixed setting silently would run a simulation the researcher did not
  ask for and give it a reason it did not write.
- **What is stored.** The experiment record's `runs[]` keeps the list as sent (`fixed`). The simulation record keeps
  `params` as now (it already holds the used values) plus `fixed_changed: {name: [brief value, used value]}` and
  `why: {name: sentence}`. A simulation that changed nothing has neither key.

## 2. Every place that assumes a simulation changes only the knobs

Each with what the mode needs. ✓ = read in the code by me.

**A. Accepted, checked, clamped**
1. `answer_format` (loop.py:2734 ✓): params = the knobs, `additionalProperties: false`. Mode: add the `fixed` list to
   each design. Same for the repair's format, which reuses it.
2. `tools.clamp` (tools.py:310 ✓): drops system keys. Mode: a second function `fixed_ok(changes, brief)` returns the
   checked changes or the refusals; clamp itself unchanged (it is the off path).
3. `run_many` (tools.py:390) clamps again: it must pass the checked changes through.
4. Other callers of clamp: `plan` (loop.py:496), `trim` (2262), `as_run` (2925), the design checks near 2182, and
   control.py's operator runs. Each takes the fixed changes beside the knobs. Operator runs stay as they are.
5. `experiment_problem` (loop.py:2159 ✓): refuses keys outside knobs and system. Mode: the `fixed` items are checked
   here (name open, value in range, `why` one non-empty sentence).
6. The pre-run check (loop.py:2182 ✓): works once `clean` carries the changes. Add the combinations rdma.problems does
   not check yet and that only matter once these settings move: kminKb ≤ kmaxKb; kmaxKb within bufferMb;
   minRateMbps below the link speed; headroomFixedKb / headroomCapKb within bufferMb.
7. `_from_s` (loop.py:1840 ✓) takes measureFromMs from the brief. Mode: from the simulation's params.

**B. "The two simulations differ in one setting"**
8. `needs_problem` (loop.py:271 ✓) compares the knobs only, so a pair that also differs in a fixed setting passes
   today's check. Mode: compare knobs + fixed changes; a fixed change counts as one changed setting.
9. `varies` / `varied` (schema enum at loop.py:2742 ✓; `varied_of` 2933; `lean_needs` 2972; the check near 2208):
   knobs only. Mode: the enum gains the open settings.
10. `still_varied` (2896) and trim's check work on any key: nothing to do.
11. The supervisor's Consistent ("one setting changed"): `review_design` (loop.py:1532 ✓) shows the supervisor the
    knob params only. Mode: it shows the fixed changes and their sentences too, so Consistent can count them.

**C. Measures**
12. `rdma.outputs`, `flow_kinds`, `has_long` (rdma.py:210-269 ✓) and through them `tools.shown`, the answer format's
    measure enums and `cols_of` (loop.py:141). Mode: work the list out over the open ranges, as rdma.py does for a
    knob, so every measure any simulation can have is listed. A measure a simulation cannot have (cross_site_frac
    with trafficScope same_site) is shown as "none: this simulation has no such flows", never 0. See unsure item 1.

**D. The ledger text the researcher sees**
13. The evidence line (loop.py:565 ✓): `v != brief["knobs"][k]["default"]` raises KeyError for a key that is not a
    knob. It would stop the session at the first changed fixed setting. Mode: knobs as now, then
    "beyond the brief: bufferMb=12 (the brief: 6), because <sentence>".
14. The experiment line (loop.py:635 ✓): prints `[k: asked a, used u]` for a refused system value. Mode: the fixed
    changes in the same words as 13.
15. `record_line` (loop.py:1624) prints the full params: unchanged, it already shows the used values.
16. The repair request shows the raw params and "THE KNOBS": it gets the fixed changes and the open settings' table.

**E. The final report**
17. The recommendation must be every knob and nothing else (loop.py:2132-2138 ✓; schema.json). See unsure item 2.
18. `no_difference` must name knobs (loop.py:2108-2112 ✓): the open settings join the enum.
19. session_figures (290-297), confirm.py (52-56), score.py (71-77) rebuild the recommendation from the knobs. With a
    knob-only recommendation they stay as they are; the score says when the session's evidence rested on simulations
    beyond the brief.
20. Mode: every claim whose evidence names a simulation beyond the brief carries the mark in the report's text and on
    the page (requirement 5), worked out by the harness from the evidence ids, not left to the researcher.

**F. The researcher's and the supervisor's instructions**
21. prompt.txt lines 7, 19, 21, 22, 30, 32 ("a setting the brief fixes cannot be changed (the brief's value is used)",
    "cannot be recommended"); LEAN_PROMPT; the short format; HOW_TO_RUN; schema.json descriptions. Off: untouched.
    On: these sentences are contradicted, so the mode's text must say which rule replaces them (section 4).
22. `tools.task_text` (tools.py:105 ✓): "You may change N settings (...); every other setting is fixed." On: one more
    clause naming the open settings and the shape that stays fixed. The page's mirror `EV.taskText` follows.
23. `_system_for_supervisor` (loop.py:1490) and `judge_link` (1205) list the knobs and their ranges: they gain a line that
    the session may change fixed settings with a reason.

**G. The page**
24. `resultPanel` (evidence_panels.js:52-69 ✓): knobs in the main table; everything else in a fold headed "fixed by the
    brief: the AI may not change them". On: a changed fixed setting moves to the main table with its mark, the brief's
    value beside it and the sentence.
25. `simHead` and the board's facts (evidence_chain.js:290, 377-381) say "every other setting at its default";
    `simAtDefault` (340) is knob-only, so `simRef` can choose the wrong reference. On: they count the fixed changes.
26. `simSays` (evidence_read.js:89-98), `namePop` (evidence_find.js:89-95), `nbPlan1` (evidence_notebook.js:31-36)
    read `x.runs` keys = knobs. On: they say the fixed changes too.
27. `tilePlan` / `tilePlanDone` (evidence_tiles.js:30-41) predict "reused" from the knobs only: a simulation that
    changes only a fixed setting would be predicted as reused. On: key on the same full settings as `design_key`.
28. `bestData` (evidence_best.js:25) matches the recommendation on knob keys only, so the realism box's "answer
    measured" could pick a simulation beyond the brief. On: it prefers a simulation without fixed changes.
29. The MARKS warnings (rdma.py:117-130: resource, physics, question, measurement) show only for knobs
    (evidence_system.js:244-247, brief_rdma.js:233-239). On: a changed fixed setting shows its mark's icon and
    warning on the simulation ("the AI changed a resource: ...").
30. `rdmaPic` (evidence_system.js:235-249) labels every system value "fixed". On: "changed by the AI" where it was.
31. The session's settings table (evidence_setting.js FLAGS): a row "fixed settings open: on", only for a session that
    ran with it, as the no_rival row.
32. Lists of what is fixed by the operator (evidence_setting.js:72-80, 105; evidence_cards.js:135-148;
    evidence_words.js:74-79; evidence_walk.js:30): on, they say "fixed unless the AI gave a reason"; counts and
    pickers of knobs (evidence_research.js:65-67, evidence_knob.js, evidence_page.js:26-27, 70) stay knob-only.

## 3. The open settings: meaning, the brief's value, the proposed safe range

The meanings are rdma.py's (`SETTINGS[k][4]`), sent as they are. "rdma" is the range the program accepts today; "safe"
is what I propose the researcher be allowed. **?** = I am not sure of the range; it needs Mark's or Jakob's figure.
Mark = rdma.py's kind of change (resource ▤, physics ∿, question ⇄, measurement ⏱).

| setting | brief | rdma | proposed safe | mark | note |
|---|---|---|---|---|---|
| hostGbps | 25 | 1–800 | 10, 25, 40, 50, 100, 200, 400 | ∿ | real card speeds; **?** simulated time per run grows with speed |
| fabricGbps | 25 | 1–800 | 10, 25, 40, 50, 100, 200, 400 | ∿ | as above |
| sameSiteKm | 1 | 0.001–20000 | 0.001–10, and below crossSiteKm | ∿ | **?** upper end; a site of 10 km is already large |
| traffic | permutation | all_to_all, permutation | both | ⇄ | |
| trafficScope | any | any, cross_site, same_site | **?** keep fixed (see unsure 1) | ⇄ | decides which measures exist |
| avoidSameLeaf | yes | no, yes | both | ⇄ | |
| flowSizeMb | 2000 | 0.001–3999 | 1–3999 | ⇄ | **?** below ~10 MB flows end inside the measured time and the measure changes meaning |
| startSpreadUs | 10000 | 0–1e6 | 0 to measureFromMs×1000 | ⇄ | already checked together |
| trafficSeed | 1 | 1–1e6 | 1–1e6 | ⏱ | |
| feedbackRouting | data | data, hash, short | all three | | |
| shortSlackUs | 100 | 0–1e6 | 0–5000 | | **?** |
| rtxMode | selective_repeat | go_back_n, selective_repeat | both | | |
| reorderPkts | 262144 | 0–1e6 | 0–262144 | ▤ | the realism check flags above 8,192 (**?** that figure is still a placeholder) |
| rtoUs | 2000 | 1–1e6 | 100–100000 | | **?** |
| nackIntervalUs | 500 | 1–1e6 | 10–10000 | | **?** |
| lossRecovery | ours | as_received, ours | both | | |
| senderTimerMs | 67.1 | 0.001–1e5 | 1–1000 | | **?** |
| lossThresholdMs | 20 | 0.001–1e5 | 0.1–1000 | | **?** |
| lossThresholdEcmpMs | 0.001 | 0–1e5 | 0–1000 | | **?** |
| repeatMs | 20 | 0.001–1e5 | 0.1–1000 | | **?** |
| holdSender | yes | no, yes | both | | |
| mtu | 1000 | 256–9000 | 256–4096 | | RoCE's largest MTU is 4096; **?** whether 1000 vs 1024 matters to the program |
| ownNotice | yes | no, yes | both | | |
| window | auto | auto, bdp, off | all three | | |
| pfc | on | off, off_long, on | all three | | changes which pause measures exist: widened as in 2.C |
| bufferMb | 6 | 1–4000 | 1–64 | ▤ | shallow-buffer switches; **?** allow deep-buffer values (GBs) at all |
| headroom | per_cable_capped | fixed, per_cable, per_cable_capped | all three | ▤ | |
| headroomCapKb | 1024 | 1–2e6 | 64–bufferMb | ▤ | **?** |
| headroomFixedKb | 512 | 1–2e6 | 64–bufferMb | ▤ | **?** |
| pfcShift | 3 | 0–10 | 0–8 | | **?** |
| ecn | auto | auto, off, on | all three | | |
| kminKb | 400 | 1–1e6 | 5–kmaxKb | | new combination check |
| kmaxKb | 1600 | 1–1e6 | kminKb–bufferMb | | new combination check |
| pmax | 0.2 | 0–1 | 0–1 | | |
| rateAiMbps | 5 | 0.001–1e5 | 1–1000 | | DCQCN only; **?** |
| rateHaiMbps | 50 | 0.001–1e5 | 1–5000 | | **?** |
| minRateMbps | 100 | 0.001–1e5 | 1 to the link speed | | new combination check |
| rpTimerUs | 1500 | 1–1e7 | 10–10000 | | **?** |
| alphaResumeUs | 55 | 1–1e7 | 1–1000 | | **?** |
| ewmaGain | 0.0625 | 0.0001–1 | 0.0039–0.5 | | 1/256 to 1/2 |
| rateDecreaseUs | 4 | 1–1e7 | 1–1000 | | **?** |
| fastRecoveryTimes | 5 | 0–100 | 1–20 | | **?** |
| clampTargetRate | no | no, yes | both | | |
| rateOnFirstCnp | 1 | 0.01–1 | 0.01–1 | | |
| targetUtil | 0.95 | 0.1–1 | 0.5–1 | | HPCC only |
| miThresh | 5 | 0–100 | 0–20 | | **?** |
| fastReact | yes | no, yes | both | | |
| multiRate | yes | no, yes | both | | |
| sampleFeedback | no | no, yes | both | | |
| simTimeMs | 300 | 2–5000 | 100–1000 | ⏱ | **?** cost: a run of 1000 ms should take about 3× as long as one of 300 ms (not measured) |
| measureFromMs | 100 | 0–4999 | 10 to simTimeMs − 100 | ⏱ | already checked together |
| seed | 1 | 1–1e6 | 1–1e6 | ⏱ | |

The ranges live in one table in rdma.py beside SETTINGS (a seventh field, or a dict `SAFE`), so the page, the request
and the check read the same figures. A brief could later narrow them; not in this plan.

## 4. How long the researcher's texts become

Measured on long-cable-compare-3 at cbfdaca: the instructions are 10,407 characters as deployed (supervised, with
competing guesses) and 9,764 with no rival; the limit is 10,500. The table of section 3 written out for the researcher
(name, the brief's value, rdma.py's meaning, the allowed values: one line each) is **about 9,000 characters** for the 52
settings (measured: 9,040, 173 a line). The mode's rule (what may change, one sentence each, refused outside the range,
the mark, the report's part) is about 700 characters.

| where the mode's text goes | instructions, deployed | instructions, no rival |
|---|---|---|
| rule and table in the instructions | ≈ 20,100 (over by ≈ 9,600) | ≈ 19,500 (over by ≈ 9,000) |
| rule in the instructions, table in each request | ≈ 11,100 (over by ≈ 600) | ≈ 10,460 (under by ≈ 40) |
| **rule and table in each request (proposed)** | **10,407, unchanged** | **9,764, unchanged** |

Proposed: the instructions stay byte for byte as they are, also with the switch on. Each request to the researcher
gets one part after the brief, "FIXED SETTINGS YOU MAY CHANGE, WITH A REASON", holding the rule and the table (about
9,700 characters, about 2,500 tokens; over a session of 8 turns about 20,000 tokens, of a context of 131,072). The
request's JSON of the brief stays as it is. The answer format grows by the `fixed` list (its descriptions about 300
characters; the setting enum about 800 characters of names, not counted as descriptions).

## 5. Off means byte for byte

The same proofs as the notebook and no-rival branches, against main at the branch's start:
- every brief in every arm: instructions and format the same (text_audit / notebook_off TEXTS);
- every stored session: the LEDGER part at every length, the requests and ledger texts rebuilt (same_texts, run_same);
- test_stage5 and test_supervised: every file of every scripted session the same (same_sessions);
- session_figures of every stored session the same (same_figures);
- the page of every stored session the same, part by part (same_page), and the RDMA form without the tick unchanged.
Then the mode's own scripted sessions: a change refused without a sentence, outside its range, on a closed setting, on
a two-host brief; a change run and stored; the one-setting check counting a fixed change; reuse found and not found;
the KeyError of 2.13 gone; the marks in the ledger, the report and the page; the measures widened (no 0 for a measure a
simulation cannot have); the realism box on a simulation beyond the brief.

## 6. Stages on the branch (one commit each, "Done when" = its proof)

1. The switch: loop.py, control.py, session.json, the RDMA form's tick and the settings row.
2. rdma.py's safe table; `fixed_ok`; the answer format's `fixed`; experiment_problem; the pre-run combinations; storing.
3. The request's part (rule + table), task_text's clause, the supervisor's line; review_design shows the changes.
4. The one-setting check, varies/varied, the widened measures, `_from_s`.
5. The ledger text (2.13, 2.14, 2.16) and the report's marks.
6. The page (2.G).
7. The proofs of section 5, the HISTORY row, the spec section.

## 7. What I am unsure about

1. **trafficScope, pfc and the cable lengths change which measures exist.** Widening the list (2.C) keeps every
   measure available, but then a simulation without cross-site flows has a cross_site_frac of "none", and a rule
   naming it cannot be checked on that simulation. I propose to keep **trafficScope** closed (it defines whose flows
   the brief measures, which is close to the network's shape) and open pfc and sameSiteKm with the widened list. Your
   call.
2. **The final report's recommendation.** Requirement 5 says the report marks such simulations; it does not say
   whether the researcher may RECOMMEND a changed fixed setting. I propose: the recommendation stays the knobs (the
   brief's question, and the answer key and score.py compare only that), plus an optional part `beyond_brief`: the
   fixed settings it would change, each with its sentence and the simulation that shows it, marked, never scored.
3. **Refuse or clamp an out-of-range value.** I propose refuse (1, "How a simulation changes one"). The knobs clamp.
4. **The safe ranges marked ? in section 3.** Most timer and DCQCN figures are my estimates around the brief's values,
   not figures from the program's authors. The reorder figure 8,192 is still a placeholder on the page.
5. **Whether the supervisor should judge the sentence.** I propose it sees the changes and their sentences and counts
   them under Consistent, with no new box (a new box would change the review's texts in every mode).
6. **Cost.** simTimeMs up to 1000 and link speeds up to 400 Gb/s make some simulations several times longer; the budget
   counts simulations, not time. A cap on simulated time per session may be needed.
7. **Rule in the request, not the instructions.** It keeps the instructions under the limit, but I do not know whether
   the model weighs a rule given in the request as firmly as one in the instructions. A scripted session cannot tell;
   only a real one can.
8. **Other RDMA briefs.** The table is long-cable-compare-3's. A brief that already makes one of these a knob keeps it a
   knob; a brief with another shape opens the same 52 minus its knobs. I have not measured every RDMA brief's sizes.

## 8. The operator's decisions (2026-12-11, on this plan)

"The plan is approved with two changes: 1. First version: open only the settings whose safe range has no question
mark, plus reorderPkts (0 to 262144) and simTimeMs (100 to 1000). The others stay closed. List them for me with your
estimated ranges in one table I can send to Jakob. 2. The table in each request covers only the opened settings.
Report its length. Your four proposals: agreed (trafficScope closed; recommendation is the knobs only, with a separate
marked part; the supervisor sees the sentences, no new question; refuse, not clamp). Build on its own branch. Do not
merge, do not start a session."

- **Opened in the first version: 28 settings.** traffic, avoidSameLeaf, startSpreadUs, trafficSeed, feedbackRouting,
  rtxMode, reorderPkts (0–262144), lossRecovery, holdSender, ownNotice, window, pfc, headroom, ecn, kminKb, kmaxKb,
  pmax, minRateMbps, ewmaGain, clampTargetRate, rateOnFirstCnp, targetUtil, fastReact, multiRate, sampleFeedback,
  simTimeMs (100–1000), measureFromMs, seed. Ranges as in section 3.
- **Closed: 24.** The 23 with a question mark (table for Jakob: `plans/2026-12-11-ranges-for-jakob.md`) and
  trafficScope. fabricGbps has no "?" of its own in section 3, but its note is "as above" (hostGbps's "?"), so it
  stays closed with hostGbps; one link speed open and the other closed would be odd.
- **The request's part for the 28** (rule + table, written as section 4 proposes): measured 6,419 characters (rule
  766, table 5,652), about 1,600 tokens per request. The instructions stay unchanged: 10,407 deployed, 9,764 with no
  rival.
- Since trafficScope and the cables stay closed, only **pfc** among the opened settings changes which measures exist;
  the list is widened for it as for a knob (rdma.outputs already keeps every pause measure when pfc is a knob).
