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
- **keep-open (decision 2): acts.** 10 ideas kept open beside their revision, in 6 of 11 sessions.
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
  grammar allows any amount of blank space. There were 37 such cut answers in 3,137 calls since s089, all the researcher's. Until
  s128 a second try always saved the answer. Option 1, a third try when the last turn's second try is cut off too, waits for the
  operator's yes.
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

## 7. Waiting on the operator

1. Lift the pause (`! rm ~/project/checks/autopilot/PAUSE`).
2. Option 1, the third try: yes, or changes to its design.
3. not-yet-run and gap-limit, which show no effect: keep, turn off or rework.
4. close-part closing a main finding on one part: accept, or have the look also say whether the part explains the whole finding.
5. A notice when the runner pauses.
6. The main brief's seed option; points 3 and 5 (B2); the model-comparison prompt (C2).
