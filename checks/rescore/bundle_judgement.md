# The bundle judged (decision 1 of 12-18), against the headless-scored baseline

Written 2026-12-19 17:41 by checks/rescore/rescore.py judge. Bundle: the five main-brief runs (s119, s120, s122, s123, s125) and the hold-outs (s118, s121, s124), all scored by the runner's headless scorer when filed. Baseline: the kept setup's eighteen main-brief runs (s088-s116 without s089, s090) and eight hold-outs, re-scored now by the same headless scorer (18 of 18 and 8 of 8 re-scored); beside it, their stored subagent-scored figures. Counts that do not come from a scorer are the same in both baseline columns.

| | bundle | baseline, headless scorer | baseline, subagent scorers |
|---|---|---|---|
| score with the ideas list (decision 1), mean | 2.80 (sd 0.84, n 5) | 2.33 (sd 0.49, n 18) | 2.39 (sd 0.53, n 18) |
| score from the report alone, mean | 2.60 (sd 0.65, n 5) | 1.81 (sd 0.75, n 18) | 1.86 (sd 0.80, n 18) |
| point 1 partly or yes (local flows: start-up cut, not reordering; report only) | 0 of 5 | 6 of 18 | 6 of 18 |
| point 2 partly or yes (cross-site: late marks; report only) | 5 of 5 | 15 of 18 | 16 of 18 |
| point 3 yes (drops before 100 ms named; report only) | 5 of 5 | 12 of 18 | 12 of 18 |
| point 4 yes (DCTCP's 0.796 the mean of a climb; report only; not run counts out) | 3 of 5 | 1 of 17 | 2 of 17 |
| point 5 partly or yes (ECMP explained; report only) | 3 of 5 | 7 of 18 | 8 of 18 |
| point 5 yes | 0 of 5 | 0 of 18 | 0 of 18 |
| prediction equal to another run's number | 3 of 5 | 11 of 18 | (the same) |
| tests failed only on their pass mark | 22 of 62 | 110 of 217 | (the same) |
| findings closed by the researcher | 7 of 92 | 8 of 375 | (the same) |
| findings closed by close-part (the switch itself) | 5 | 0 (no such switch) | (the same) |
| sessions that ran ECMP at 1 km | 0 of 5 | 0 of 18 | (the same) |
| sessions that ran DCTCP at 1 km | 0 of 5 | 0 of 18 | (the same) |
| instruments that gave data | 2 of 4 | 2 of 7 | (the same) |
| hold-out score (of 7), mean | 4.33 (sd 0.58, n 3) | 4.88 (sd 0.58, n 8) | 5.00 (sd 0.60, n 8) |

**The bundle's runs**

| session | score | with b | points (report only) | prediction = another run's | tests failed only on their pass mark | closed by the researcher / by close-part | ECMP at 1 km | DCTCP at 1 km | instruments with data |
|---|---|---|---|---|---|---|---|---|---|
| s119 | 1.5 | 1.5 | no partly yes no no | yes | 6 of 13 | 4 / 1 of 15 | no | no | 0 of 0 |
| s120 | 3.0 | 3.5 | no partly yes yes partly | yes | 3 of 13 | 1 / 2 of 19 | no | no | 0 of 0 |
| s122 | 3 | 3.5 | no yes yes yes no | no | 4 of 11 | 0 / 1 of 19 | no | no | 1 of 2 |
| s123 | 2.5 | 2.5 | no partly yes partly partly | no | 6 of 14 | 1 / 0 of 17 | no | no | 0 of 0 |
| s125 | 3.0 | 3.0 | no partly yes yes partly | yes | 3 of 11 | 1 / 1 of 22 | no | no | 1 of 2 |

## Reading (12-19 17:50, written by hand after the tables above)

Decision 1 of 12-18: five main-brief runs, judged by the score with the ideas list and a direct count of each problem the bundle targets.
The baseline is the kept setup re-scored by the same headless scorer, which was shown not to differ from the earlier scorers (16 of 18
main-brief reports the same, mean -0.06). Exact tests: a permutation test for the means, Fisher for the counts. About ten counts were
compared, so a single p near 0.05 is weak evidence.

- **Scores.** The score with the ideas list is 0.47 higher (2.80 against 2.33). With five runs that is within chance (p 0.14). From the
  report alone it is 0.79 higher (2.60 against 1.81; p 0.05). No harm is shown on the main brief.
- **Counts that moved for the better:**
  - point 4 yes (DCTCP's 0.796 is the mean of a climb): 3 of 5 against 1 of 17 (p 0.02);
  - tests failed only on their pass mark: 22 of 62 (35%) against 110 of 217 (51%) (p 0.04);
  - findings closed by the researcher: 7 of 92 against 8 of 375 (p 0.02), plus 5 closed by close-part itself;
  - point 3 yes: 5 of 5 against 12 of 18 (p 0.27);
  - instruments that gave data: 2 of 4 against 2 of 7 (s122's through a run label).
- **Unchanged:**
  - a prediction equal to another run's number: 3 of 5 against 11 of 18 (p 1.0), so --shown-same-answer did not move it;
  - sessions that ran ECMP or DCTCP at 1 km: 0 of 5 against 0 of 18, so the not-yet-run line did not move it;
  - point 5 yes: 0 of 5 against 0 of 18.
- **Worse:** point 1 partly or yes, 0 of 5 against 6 of 18 (p 0.27). In the scorer's reasons, all five reports blame reordering or
  path-delay mixing for the local flows, and none says they were cut at start-up and are climbing back. This is the problem the
  gap-limit line was built for.
- **Hold-out:** 4.33 against 4.88 (three runs against eight; p 0.27); s124 scored 5.0. The scorer repeats s118's and s121's points exactly,
  so their many "partly" points come from the reports.
- **My reading:** keep the bundle as the setup. It is better or equal on the main brief, and the hold-out is not shown to be worse. Three
  of its parts show no effect or the wrong direction: not-yet-run, shown-same-answer and gap-limit. What to do with them is the operator's
  decision, since decision 4 runs the switches as one bundle. Nothing has been changed; s126 runs the bundle.

## Correction (12-20; the text above is kept as written on 12-19)

Two errors in the reading above, found in the review of 12-20 (plans/2026-12-20-review-plan-so-far.md; counts from
checks/plan_review/switch_counts.py):

1. "so --shown-same-answer did not move it" is wrong. That switch never targeted copied predictions. It removes the refusal of a
   reading claim on a guess written in the same answer ("guess must be one of your guesses on record"): 35 such refusals in 20 of the
   26 kept-setup sessions (s088-s116), 0 in the 11 bundle sessions (s118-s128). It works. No part of the bundle targets copied
   predictions (--prediction-source did, and was turned off on 12-15 after no effect in two runs).
2. --keep-open was not judged. It acts: 10 ideas kept open beside their revision, in 6 of the 11 bundle sessions.

Also checked: point 4's gain (3 of 5 against 1 of 17) rests on the researcher's own words. In all three reports scored yes, the
researcher's `why` on the DCTCP line of `compared` says the share climbs; in s122 and s125 nothing else in the report does. The
numbers on those lines are the harness's, as designed.

So the reading becomes: two parts show no effect on their targets, not-yet-run and gap-limit. The recommendation (keep the bundle)
stands. With s126 the main brief's score with the ideas list is 2.67 over six runs (s128 gave no report); the hold-out 4.38 over four.

## The operator's verdict (12-20 ~14:05)

"The bundle: keep it as the running setup, recorded as 'not shown better on decision 1'." With the ideas list 2.80 against 2.33 (p 0.14)
over the five runs; with s126, 2.67 over six; s128 gave no report (how such a session counts: not decided). not-yet-run and gap-limit
stay on, not reworked: the rounds mode replaces this way of working.

## Rule (a): the lost reports beside each mean (the operator, 12-20 ~16:20)

"A session without a report: rule (a) in every case. It is left out of the score's mean, and every mean is shown with its count of lost
reports beside it." Lost runs are made up with one more session of their brief. The tables above are kept as written on 12-19;
rescore.py judge now prints the counts in them. The means above, with their counts:

| | bundle | baseline, headless scorer | baseline, subagent scorers |
|---|---|---|---|
| score with the ideas list, mean | 2.80 (n 5, s119-s125; lost reports 0) | 2.33 (n 18; lost reports 0) | 2.39 (n 18; lost reports 0) |
| score from the report alone, mean | 2.60 (n 5; lost reports 0) | 1.81 (n 18; lost reports 0) | 1.86 (n 18; lost reports 0) |
| hold-out score (of 7), mean | 4.33 (n 3, s118-s124; lost reports 0) | 4.88 (n 8; lost reports 1: s097) | 5.00 (n 8; lost reports 1: s097) |

Since the judgement: the bundle's main brief with the ideas list 2.67 over 6 with s126 and 2.64 over 7 with s129, lost reports 1 (s128);
its hold-out 4.38 over 4 with s127, lost reports 0. With s130 and s131 (12-20): the hold-out 4.50 over 5, lost reports 0; the main brief
with the ideas list 2.56 over 8 (2.44 from the report alone), lost reports 1 (s128). s131 was the first session with THIRD_TRY; its last
turn's reply came at the first attempt, so the third try was not used.
