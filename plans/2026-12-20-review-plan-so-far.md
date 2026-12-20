# Review: the plan so far (2026-12-20)

Asked by the operator 12-20 ~12:35: a thorough review of how the plan has been carried out so far. Scope: the order of work C of
12-18 ~20:10 (C1 the bundle, C2 the model comparison, C3 the rounds mode, C4 the fan-in brief); the decisions of 12-18 ~19:05 (1-6)
and the go-live conditions of ~19:35 (1-3); A and B of ~20:10; the rounds plan (D1-D6, §8). Checked against the code on main, the
sessions' ledgers (non-draft records only), the runner's log, counts.jsonl and the scorer's files. The counts in section 2 come from
checks/plan_review/switch_counts.py (python3 -I, from the repo root; it prints counts only).

## 1. Where each part stands

| Part | The plan | State |
|---|---|---|
| Decision 3 (3a-3f) | build each behind a switch, checked on stored sessions | built and merged; live since 12-18 20:59 (main 07ad47cc). All eight switches are on in every session s118-s128 (session.json flags). |
| Decision 2 | merge the two waiting branches | merged with the bundle |
| Go-live 1 | crash replay with every switch on | met 12-18 20:30: s104, s111, s106 and s112 replayed, no error, every report kept |
| Go-live 2 | pause after one session with a harness error or no report | built; fired for real at s128 (12-20 02:39) |
| Go-live 3 | not-yet-run lists only the brief's named values | built; the turn messages of s120, s125 and s126 list only crossSiteKm=1 |
| Decision 4 | five main-brief runs as one bundle, hold-out every third | s119, s120, s122, s123, s125; hold-outs s118, s121, s124; then s126, s127 (filed) and s128 (no report) |
| Decision 5 | the runner scores and files each session | s117-s127 filed by the runner, 4-9 minutes after each end |
| Decision 1 | judge on five runs: the score with the ideas list and direct counts | judged 12-19 17:50; two errors corrected below (section 3) |
| B1 | the corrected "lossless" wording as new briefs | long-cable-compare-4 and long-cable-length-2 made 12-18 (ec64555c); only `id` and `description` differ from compare-3 and length; for the rounds baseline on. Their keys are not copied yet, as the operator said. |
| B2 | report points 3 and 5 after the five runs; the operator decides then | reported 12-19 (point 3 yes 5 of 5; point 5 partly or yes 3 of 5, a full yes 0); the decision is open |
| C2 | the model comparison | not started: waits for the operator's prompt |
| C3 | the rounds mode | the design is decided (D1-D6); nothing built, as the order says; tolerances: hold-out decided, main brief open |
| C4 | the fan-in brief | after C3 |

## 2. The bundle's switches on real sessions

Each switch against the count of the problem it was built for. Numbers are totals, with the sessions where they occur in brackets.

| Count | kept setup, main (18) | kept setup, hold-out (8) | bundle, main (7) | bundle, hold-out (4) |
|---|---|---|---|---|
| shown-same-answer: readings refused "guess must be one of your guesses on record" | 20 (12 of 18) | 15 (8 of 8) | 0 (0 of 7) | 0 (0 of 4) |
| keep-open: ideas kept open beside their revision | 0 | 0 | 8 (5 of 7) | 2 (1 of 4) |
| close-part: findings closed by the harness | 0 | 0 | 8 (6 of 7) | 5 (4 of 4) |
| findings closed by the agents | 11 (7 of 18) | 2 (1 of 8) | 10 (6 of 7) | 0 |
| report-lines: `compared` lines in the report | 0 | 0 | 48 (6 of 7) | 18 (4 of 4) |
| report-lines: `compared` lines with no why | 0 | 0 | 0 | 0 |
| not-yet-run: runs of ECMP at 1 km | 0 | 0 | 0 | 0 |
| not-yet-run: runs of DCTCP at 1 km | 0 | 0 | 0 | 0 |
| evidence-checks: evidence ids refused as not simulations | 0 | 1 (1 of 8) | 0 | 0 |
| run-labels: instruments asked for | 7 (5 of 18) | 3 (2 of 8) | 4 (2 of 7) | 0 |
| run-labels: instrument results kept | 2 (2 of 18) | 0 | 2 (2 of 7) | 0 |
| all refused parts | 470 (26.1 a session) | 181 (22.6) | 96 (13.7) | 52 (13.0) |

- **3a report-lines: works.** 66 `compared` lines in the 10 reports (s128 gave none), each with the researcher's own why. Point 4
  (DCTCP's climb) went from 1 of 17 to 3 of 5. In all three reports scored yes, the researcher's why on the DCTCP line says the share
  climbs; in s122 and s125 nothing else in the report says so. The numbers on the lines are the harness's, by design. So the caveat of
  12-18 (the harness's numbers reach the scorer) does not explain point 4; for the other points it was not checked.
- **3b not-yet-run: no effect.** The line reached the researcher in 8 to 12 calls a session (ECMP, DCTCP, HPCC and TIMELY at 1 km, after
  the 1,000 km settings had run), and no session ran ECMP or DCTCP at 1 km (0 of 7, as 0 of 18 before).
- **3c gap-limit: no effect seen.** Point 1 (the local flows) partly or yes: 0 of 6 bundle reports, against 6 of 18. The scorer's
  reasons for s119-s125 say all five reports blame reordering or path-delay mixing. Six reports cannot tell whether showing the gap
  beside its limit makes reordering more prominent.
- **3d evidence-checks: too rare to judge.** The refusal it removes happened once in 26 earlier sessions (s106 N62) and in none of 11.
- **3e run-labels: small.** One instrument ran through a label (s122: dctcp1000 -> r007). Instruments that gave data: 2 of 4 against 2
  of 10 before.
- **3f close-part: works as built; 3 closures need a look.** 13 findings closed in 10 of 11 sessions. In 10, the part the test decided
  plainly explains the finding. In 3 (s119 F1, s125 F1, s126 F1), the closed finding is the session's main one (goodput low with no
  drops), and the decided part covers one contributor; in s119 the supervisor's own look says the part does not decide whether marking
  is the cause. The supervisor names the finding in its look, so these are its rulings, carried out as designed. But a closed finding is
  no longer owed in the report.
- **shown-same-answer (decision 2): works.** Its refusal fell from 35 in 20 of 26 sessions to 0 in 11.
- **keep-open (decision 2): acts.** 10 ideas kept open beside their revision, in 6 of 11 sessions. But only 1 of the 10 was tested
  again after it was kept (section 8, point 1): it keeps ideas open in the records, and the researcher rarely goes back to them.
- Refused parts per session fell by about half (26.1 to 13.7 on the main brief, 22.6 to 13.0 on the hold-out). This is not credited
  to any one switch.

## 3. Corrections to the judgement of 12-19 17:50

1. **Wrong:** "a prediction equal to another run's number: 3 of 5 against 11 of 18, so --shown-same-answer did not move it". That
   switch never targeted predictions. It removes the refusal of a reading on a guess of the same answer, and that refusal went from 35
   to 0. No part of the bundle targets copied predictions. --prediction-source did, and was turned off on 12-15 after no effect in two
   runs. 3 of 5 bundle reports still copy one.
2. **Missing:** keep-open was not judged. It acts (section 2).
3. **Answered:** point 4's gain rests on the researcher's own words (section 2, 3a).

So the reading becomes: two parts show no effect on their targets, not-yet-run and gap-limit. The recommendation, keep the bundle,
stands. With s126, the main brief's score with the ideas list is 2.67 over six runs (s128 gave no report); the hold-out's is 4.38 over
four (s118 4.0, s121 4.0, s124 5.0, s127 4.5). The correction is appended to checks/rescore/bundle_judgement.md.

## 4. The runner and the filer

- **Filing works.** All 11 sessions with a report (s117-s127) were filed by the runner, 4-9 minutes after their end. Scorer calls took
  144-351 s and cost $0.48-0.97, $7.79 in all, and no read was refused.
- **The pause rule works.** s128 ended without a report at 02:39 and the runner paused, as go-live condition 2 asks.
- **Problem: nobody was told.** I saw the pause at 11:05, and it was still on at 12:33: about 10 hours with nothing running. Since 12-20
  11:10 the auto-mode check refuses my deleting PAUSE, so every pause now waits for the operator. A notice when the runner pauses would
  close this gap.
- **Problem: s128's report was lost to the model.** Both tries of the last reply put out blank characters inside the JSON until the
  32,000-token cap: 48,703 and 63,042 blank characters after 11,141 and 8,827 characters of the report. The model server's JSON
  grammar allows any amount of blank space. There were 37 such blank runs in s089-s128: 37 of the researcher's 925 replies and 6 of
  its 53 last-turn replies; the supervisor's 1,496 had none (2,421 calls in all: I first wrote 3,137, wrong). One more reply was cut
  at the token cap without a blank run (s101 turn 4), so 38 cut. Until s128 a second try always saved the answer. Option 1, a third
  try when the last turn's second try is cut off: built on branch third-try (section 9), not merged.
- **Watch:** the researcher's largest request reached 105,962 tokens in s128 (108,600 in s117), with 32,000 asked for the reply,
  against a context of 131,072. The server accepted these calls. A request whose prompt alone exceeded the context would fail, and the
  runner would pause. The rounds mode's estimate for its longest message is 39,000-44,000 tokens.

## 5. The rounds plan (C3) so far

- **Followed:**
  - design only, nothing built before the bundle is judged and the model comparison is done;
  - the operator's answers written in verbatim (§7);
  - the rule of every batch of seed runs written and committed before the runs;
  - each batch's checks against stored runs passed: 6 of 6, 2 of 2, 14 of 14.
- **Errors, caught before anything was adopted:**
  - The operator caught one of mine (12-19): I compared the hold-out's 1 km spread itself, instead of twice the spread, with the
    tolerance. The 1 km runs were added.
  - Two of my criteria drafts failed on the key's own seed-1 runs and were changed before any run (§8).
- **Open:**
  - The main brief's seed option.
  - What the runs showed bears on the main brief itself. At 1,000 km, the sessions' usual recommendation (DCTCP over DCQCN) is
    seed 1's order, and 5 of 8 seeds reverse it. The key's points 1, 2 and 3 hold on 5, 6 and 5 of 8 seeds.
- **Not done yet, as the order says:**
  - the keys for compare-4 and length-2;
  - the tolerance table in code;
  - the rounds switch with its files, plumbing, checks and crash replay;
  - the trial session.

## 6. Fixed while reviewing

- plans/autopilot.md: the boxes that still said open now say what happened: decision 2's merge, 3c, 3e, item 4, go-live conditions 1-3,
  and the rounds design marked PENDING. The judged line is corrected.
- checks/rescore/bundle_judgement.md: the correction is appended; the 12-19 text is kept as written.

- HISTORY.md: the row for s128 (12-20, written by hand; the runner files only sessions with a report).
- The figure of 3,137 calls (section 4) corrected to 2,421 here and in plans/autopilot.md.

## 7. Waiting on the operator

As written 12-20 ~13:00, with the operator's answers of ~14:05 (verbatim in plans/autopilot.md):
1. Lift the pause: done 12:43.
2. Option 1, the third try: yes, built on a branch (section 9).
3. not-yet-run and gap-limit: leave both on, no rework (the rounds mode replaces this way of working).
4. close-part: build the proposal on a branch and show what it would have done to the 13 closes (section 9).
5. A notice when the runner pauses: not answered; I send one (PushNotification) when I see a pause.
6. Seeds: compare-3 keeps seed 1; compare-4's key is not copied (the operator decides it from the eight-seed table); the hold-out keeps
   seed 1 with its tolerances, its key may be copied (at the rounds build). Points 3 and 5 (B2): open. The model-comparison prompt (C2):
   follows from the operator.
Still open: how a session without a report counts in a judgement (section 8, point 3); the merges of the three branches.

## 8. Added 12-20 ~14:05: the operator's five points, checked

1. **Only 1 of the 10 ideas kept open was tested again: right.** After it was kept open, s122's Y4 got two new hypotheses (H4, H7),
   tested in X2 and X4 (both refuted). A looser count gives 2: s128's Y2 had a hypothesis written before the keep (H4, turn 2) that was
   tested after it (X2, turn 3, supported). The other 8 were never tested again. Their revisions were tested in 3 of the 10 (s119 Y9,
   s124 Y14, s126 Y5). (Ledger: why records with `beside`; hypotheses by from_why; experiments and rulings after the keep.)
2. **s119's report was refused because COMPARED is not shown before the budget is used up (N12): right.** The list is shown only in the
   turns after the budget is used up (lines_part: modes free, budget, report). s119 ended "done by the model" at turn 9, before that,
   so no researcher request of s119 held the list. Its turn-8 report had no line for 6 of its 7 settings and two for crossSiteKm, and
   was refused (N12). The refusal named the 7 settings, and the turn-9 report gave all 7 and was accepted. Cost: one turn. In the other
   10 bundle sessions the list was shown before the report (s125 also ended by the model, at turn 10, its budget's first free turn).
3. **s128 has no row, and no rule says how a session without a report counts: right.** HISTORY.md had no row: the runner files only
   sessions with a report (s097's row was written by hand, "ended without a report: a harness gap"). Written now. Decision 1 judges "five
   main-brief runs by the score with the ideas list", and a session without a report has no score. So far, s097 (a hold-out) was left
   out of the mean without a word, and s128 the same in section 3. Two possible rules, for the operator: (a) a session without a report
   is left out of the score's mean, counted on a line of its own (reports lost: kept setup 1 of 27, s097; bundle 1 of 12, s128), and
   made up by the next session of its brief; (b) it counts as a score of 0. I would take (a) when the cause is outside what the setup
   changes (a harness gap, the model's blank run), and (b) when the setup causes it.
4. **test_bundle_form.py fails on main: right, 10 of its checks.** The test, not the harness: it reads checks/autopilot/current_setup.json
   as the kept setup, and since go-live (32a3e297) that file is the bundle, all eight switches on. Fixed on branch test-bundle-form-fix
   (e91b1a0d): the kept setup is current_setup.json with the eight off; RESULT PASS. Not merged.
5. **Blank runs are 37 of the researcher's 925 replies and 6 of its 53 last-turn replies: right** (s089-s128). That is 4% of replies,
   and 11% in last turns, where the replies (the report) are the longest. Two corrections of mine in section 4: the calls are 2,421,
   not 3,137, and one more reply was cut without a blank run (38 cut).

## 9. Built 12-20 on branches (none merged: "Merge nothing until I say")

- **third-try** (efb5ad0f, 98c8d7a0): THIRD_TRY in harness/loop.py. In a last turn (modes budget and report) whose second attempt was
  cut off (empty, or finish_reason "length"), the same request goes a third time; an ordinary turn keeps two. Nothing new reaches
  either agent; a third attempt counts as a second one (LAST_TRY keeps its report). checks/after_s128/test_third_try.py, 13 ok against
  main: s128 replayed with its stored cut replies asks three times and ends as stored (no report); s110 with its last turn's cut reply
  given twice keeps its own report (main: no report); ordinary turns keep two attempts (s128 turn 2, s106 turn 9); the four sessions of
  go-live condition 1 with every switch on give main's table. The crash replay learned --stored-finish and --cut-twice for this.
- **close-part-whole** (f46c4d89): the look at a held ruling also answers whole_finding (yes or no): does the part explain the whole of
  the finding's measured result; only yes closes. test_close_part.py updated, 34 ok. What it would have done to the 13 closes
  (checks/close_part_whole/replay_13.py and result.md, 03135c0e; each stored look asked again, as stored and with the new question):
  **1 of 13 would close** (s120 F3). The three main-finding closes stay open, as intended, but so do 9 of the 10 I had read as plainly
  explained: the supervisor reads "the whole of that measured result" as every number the finding names. And the control, the
  stored request asked again, closes only 7 of 13: about half of the closes were the luck of one answer.
- **test-bundle-form-fix** (e91b1a0d): point 4 above.

## 10. Ending a blank run early (the operator asked whether it can be done, and what it would take)

Yes. The harness already reads every reply as it comes (post_stream) and already ends a request early when a draft reaches its limit:
it closes the connection, and the model server drops a request whose client has gone (vLLM's chat endpoint is cancelled on disconnect).
The same place can end a reply once its text ends in a long blank run.
- **Where the line is:** the longest blank run in any reply that was not cut is 29 characters (researcher) and 9 (supervisor) in
  s089-s128. Ending at 2,000 blank characters in a row touches no stored good reply and catches every one of the 37 runs.
- **What it saves:** the 37 blank-run calls took 14,075 s (3.9 h, about 380 s each); 62% of it came after the thinking, almost all of
  it the blank run (median 4,571 characters of text before it). So about 4 minutes a blank run, and a third try becomes cheap. A reply
  ended this way is still a failed try: it is asked again, as now.
- **What it would take:** about 15 lines in post_stream (keep the length of the blank run at the end of the text; at 2,000, end the
  request with finish_reason "blank_run"), the reply loop treating that like "length", and session.json's cut-off count. Checks: a
  stand-in streaming server (a normal reply passes byte for byte; a blank run is ended there); the stored replies (none ended); the
  crash replay unchanged; one live request in a gap. About an hour and a half. For both agents, though only the researcher's replies
  have had it.
- **Not a fixed stop string:** vLLM's `stop` needs fixed text, and the runs differ: newlines and spaces mixed, s117's all carriage
  returns, s098's spaces and carriage returns.
- **Preventing instead of ending:** the server's xgrammar 0.2.8 can cap blank characters between JSON parts (max_whitespace_cnt), but
  vLLM 0.32 does not take it from a request; the harness would have to send a grammar built from the schema in place of the schema. That
  changes how every answer is constrained, like option 2, which the operator holds back.

## 11. Answered 12-20 ~16:20 (the operator; verbatim in plans/autopilot.md)

- **close-part:** option 1, it stays as it runs; close-part-whole is not merged and the branch stays (section 9).
- **A session without a report (section 8, point 3): rule (a) in every case.** It is left out of every mean and of every per-report
  count, every mean is shown with its count of lost reports beside it, and a lost run is made up with one more session of its brief.
  Session counts (turns, simulations, blank runs) keep every session. So far: the bundle's main brief 2.64 with the ideas list over 7
  reports (s119-s129), 1 lost (s128); its hold-out 4.38 over 4 (s118-s127), 0 lost; the judgement's baseline: the kept setup's main
  brief 2.33 over 18, 0 lost, its hold-outs 4.88 over 8, 1 lost (s097). checks/rescore/rescore.py's judgement table now prints the
  count beside each mean; the stored judgement keeps its 12-19 tables, with the counts added below them.
- **Merges:** third-try and test-bundle-form-fix, in the gap after s130, under PAUSE; the checks on the merged tree decide the lift
  (plans/autopilot.md). Ending a blank run early: not taken up (not built).
- **The rounds plan:** the control and the literal reading, what they mean for removals, five proposals (not decided) and the note on
  ideas: plans/2026-12-18-rounds-plan.md, section 9 (rule (a) in its section 4).
