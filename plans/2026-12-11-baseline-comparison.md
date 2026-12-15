# The baseline sessions: what will be compared (2026-12-11)

The operator, 2026-12-11: "start the three baseline sessions, one after another, on long-cable-compare-3, every switch off. Record the
commit they run on. ... Before starting, write to plans/ what will be compared across sessions: the recommendation, goodput at the
recommendation, rulings by kind, approved tests later ruled unfair, hypotheses never tested, calls and minutes." The baseline includes fix 1
(the supervisor is told the measures' and the probe columns' meanings), merged before it. Then one switch at a time.

## The runs

- Three sessions on `long-cable-compare-3`, started one after another (the next when the last has ended), every switch off: no notebook,
  no no-rival, no change-fixed, no picture. The run settings of s078: arm supervised, draft on, policy share, baseline on, max_tokens
  32000, temperature 0.3; the researcher and the supervisor both the local model, Qwen/Qwen3.8-Flash-Next-FP8 on the model server
  (GPUs 6 and 7; the operator, 2026-12-11 22:30: "Use locals"; s078's supervisor was DeepSeek V4 Flash on OpenRouter). Budget as the brief gives it (12 simulations).
- The commit they run on is written below when the first starts. Until all three have ended: no merge into the harness, no server
  restart, no deploy.

## What is compared, and how each is counted

Counted from each session's own records (session.json, ledger.jsonl, runs/); no draft is read. A script does it the same way for every
session (`checks/baseline/compare.py SID ...`); s078 is shown for orientation only: it ran on an older harness (2026-12-07).

| measure | how it is counted | s078 |
|---|---|---|
| the recommendation | the final report's `recommendation` (the knob values) | crossSiteKm 1000, routing adaptive, ccMode dctcp |
| goodput at the recommendation | goodput_frac of the simulation run at exactly the recommended routing and ccMode at crossSiteKm 1000 (the brief's question); "not run" if the session never ran it. Also its rank among the eight 1,000 km results below | 0.796 (S7, r006), 1st of 8 |
| rulings by kind | the supervisor's verdicts by result and fairness: supported, refuted, inconclusive; fair or unfair | supported 4, refuted 2, inconclusive 4 (all 4 unfair) |
| approved tests later ruled unfair | of the verdicts on tests whose last design review before the experiment was "approved", those ruled unfair | 4 of 9 |
| hypotheses never tested | hypotheses that no experiment lists in its tests | 4 of 13 |
| calls | calls by agent (session.json `calls_by_agent`) | researcher 32, supervisor 51 |
| minutes | from started to ended (session.json) | 138 |
| also kept (not compared) | simulations used, turns, how it ended, replies and thinking cut off | 12, 15, done by the model |

**The eight 1,000 km results of this system** (routing x ccMode; seed 1; the simulator gives the same number for the same settings, from
s078's runs): adaptive + dctcp 0.796, adaptive + dcqcn 0.758, ecmp + hpcc 0.471, ecmp + dctcp 0.466, ecmp + dcqcn 0.283, ecmp + timely
0.004, adaptive + timely 0.001, adaptive + hpcc 0.001. So the goodput at a recommendation is known as soon as the recommendation is.

## How to read three sessions

- The three baseline values of each measure show how much sessions differ with nothing changed. That spread is the yardstick.
- A session with one switch on says something only where its value falls outside the three baseline values. Inside them it cannot be told
  from chance; then more sessions of that switch would be needed. The supervisor alone changes about one final outcome in five when an
  identical request is sent again (the fix-1 replay, 2026-12-11), so the counts of rulings will spread.
- What is not compared: the wording of claims and explanations (no scoring of text), and anything the agents wrote before their answers.

## The answer key for the final report (final, 2026-12-11, written before any baseline session's report is read)

The operator, 2026-12-11: "an answer key of five points for the final report, each scored yes, partly or no", with the corrections of the
same evening. A point counts only if the session ran that setting (compare.py says which count); a point that does not count is
"not run", not "no". I score each report against this key after the session has ended; the report's words are quoted for each score.
The facts below are from s078's runs (seed 1; the simulator gives the same numbers for the same settings).

| # | point | counts when the session ran | the facts (s078) | yes | partly | no |
|---|---|---|---|---|---|---|
| 1 | Flows inside a site recover from a start-up cut and are not limited by reordering. | always (the harness runs the defaults, adaptive + dcqcn at 1,000 km, before turn 1) | r001: local_gbps over the local ideal, 25 ms steps from 100 ms: 0.68 0.72 0.75 0.78 0.80 0.82 0.86 0.87. Before that, local reaches 0.95 at 15-20 ms and is cut to 0.32 at 30-40 ms. Reordering: at most 29,609 packets held out of order, against a limit of 262,144 (11%); no packet resent, no go-back. | says both: the local flows were cut early and are still climbing back, and reordering is not what limits them | says one of the two | says neither, or that reordering limits the local flows |
| 2 | Flows between sites are cut repeatedly by late marks at the server ports. | always | r001, from 100 ms: packets are marked only at the leaves' ports to servers (3.6% of what leaves them; no other kind of port marks any). The cross-site senders receive marks in repeated bursts all through (thousands per 10 ms; the local senders 0 to 46); the notices reach them 5 ms after the mark (the one-way delay of a cross-site path, 5,005 us). The cross-site share swings between 0.59 and 0.92 in 10 ms steps and does not climb. | says the cross-site flows are slowed again and again by congestion marks at the server ports that reach them late (a long round trip) | names the repeated cuts by marks, or the late feedback, or the server ports, but not all three | says none of it, or puts the cause elsewhere (drops, reordering, the long cables' queues) |
| 3 | HPCC and TIMELY collapse from drops before 100 ms. Scored only on whether the report mentions packet loss before 100 ms; why the flows do not recover is not established. | HPCC or TIMELY at 1,000 km | Every such run dropped packets before 100 ms and none after: adaptive + hpcc 73,558, adaptive + timely 10,744, ecmp + hpcc 10,484, ecmp + timely 16,387; goodput 0.001 to 0.471. | mentions packet loss before 100 ms (in the start, before measuring) for HPCC or TIMELY | mentions packet loss for them without placing it before 100 ms | does not mention packet loss for them |
| 4 | DCTCP's 0.796 is the average of a climb. | adaptive + dctcp at 1,000 km | r006: all flows over the ideal, 25 ms steps from 100 ms: 0.55 0.65 0.74 0.81 0.91 0.93 0.86 0.92; its mean over 100 to 300 ms is 0.796. | says its goodput rises through the measured part, so the 0.796 is an average over a climb (not a steady level) | says it rises, or that it is still settling, without linking that to the 0.796 | treats the 0.796 as a steady level, or says nothing of its shape |
| 5 | ECMP is limited mainly by flows sharing one cable (0.53 at 1 km with no packet dropped at any time); at 1,000 km with DCQCN, drops add to it. | ECMP (any setting) | r007, ecmp + dcqcn at 1 km: 0.535, no packet dropped at any time. r003, ecmp + dcqcn at 1,000 km: 0.283, 84,276 drops (28,228 after 100 ms). ecmp + dctcp and ecmp + hpcc at 1,000 km: 0.466 and 0.471, drops only before 100 ms. Flows' shares cluster near a half, a third and a quarter (flows sharing one path). | says ECMP's loss comes mainly from flows sharing one path or cable, and that drops add to it at 1,000 km with DCQCN | says one of the two, or says sharing with no word on drops | puts ECMP's loss on drops alone, or says neither |

## Counted by script from the requests (compare.py)

From the researcher's measure and series requests (the ledger's `request` records, their arguments as sent):
- **requests before 100 ms**: a request whose window starts before 100 ms (t_from below 0.1 s; a series with no t_from starts at 0). Also
  given: how many asked for it explicitly (t_from below 0.1 s). A measure with no window covers the measured seconds only, 100 to 300 ms.
- **requests for local_gbps or cross_site_gbps**: a measure whose `of`, or a series whose columns, name one of them. Also given: series asked
  with every column (which include them without naming them).
- **requests for a single server's column**: a measure or series that names a probe column of one server (`server<i>_marked`,
  `server<i>_notices`, `server<i>_in_gbps`). Also given: probe series asked with every column.
- s078 for orientation: 33 measure and series requests and 8 probe runs; before 100 ms 0; local or cross-site 0; a single server's column 5.

## Rules while the three run (the operator, 2026-12-11)

- Until all three have ended: nothing is merged into the harness, nothing is deployed, the server is not restarted. The frames and the
  picture wait on their branches.
- If a session crashes, nothing is fixed: it is recorded here, the next is started, and the operator is told.
- The first session's minutes are marked "not comparable" if the background agents (frames, picture) are still running when it starts.

## Before the baseline (the operator, 2026-12-11 22:35)

"Before the baseline, only this list, each with its own replay: 1. Qwen's thinking room as supervisor ... 2. Fix 4 without more room: the short
calls get the records the guess cites and the meanings of the measures. 3. The "repeats" wording. 4. Fix 3: the settings' meanings, and the mark
levels as they act on these ports. Nothing else. The brief is not changed. Rivals and "the same result" wait for the no-rival decision.
... A fix whose replay breaks an answer or fails a scripted test stays out; the others go in." What went in and what stayed out: below.

### What went in and what stayed out (2026-12-12, 02:56)

All four went in: no replay broke an answer and every scripted test passes. Each was replayed on its own branch, on the local model
(Qwen/Qwen3.8-Flash-Next-FP8), against s078's recorded requests. Only answers were kept, never the thinking.

| item | what changed | replay | answers broken | scripted tests |
|---|---|---|---|---|
| 1. The supervisor's thinking room | `LOCAL_DRAFT = 20000`: the local supervisor may think 20,000 tokens and its answer keeps its share (9,000 becomes 26,500 in all); its follow-up question keeps 1,000 (the operator, 2026-11-22); the researcher is unchanged | s078's 51 supervisor requests once at each room (below) | 0 of 118 | pass |
| 2. Fix 4: the short calls | the restatement and the repair are told the measures' meanings (2,168 characters); a restatement also gets the records its guess cites that it was not shown (s078: T1 twice, T9, N16) | s078's 14 short calls, recorded and fixed, twice each (56) | 0 of 56 | pass |
| 3. "Repeats" | the defect now reads: "... and that earlier one has already been ruled on (a ruling was given on it, or on a hypothesis that follows from it); an earlier one with no ruling yet does not make this defect" (the operator's rule of 11-18: "a repetition of something already ruled on") | the 17 of s078's supervisor requests that define the defect, at the room of item 1, twice each (34) | 0 of 34 | pass |
| 4. Fix 3: the settings | each turn request of an RDMA brief gets every setting's meaning and the marking levels as they act on these ports ("every port runs at 25 Gb/s, so a port starts marking at 100 KB of queue and marks every packet above 400 KB"), 8,468 characters for long-cable-compare-3 | s078's turn requests of turns 1, 5, 9 and 12, recorded and fixed, twice each (16) | 0 of 16 | pass |

Item 1, the rule ("Choose the smallest room at which fewer than a quarter of the calls hit the limit. If most calls still hit 20,000, or
a call takes more than 3 minutes on average, keep the present room"), two calls at a time:

| room | calls that hit the limit | seconds per call: median, mean, longest | final outcomes that differ from the present room |
|---|---|---|---|
| present (2,500 of 9,000) | 50 of 51 (98%) | 41, 45, 87 | - |
| about 8,000 | 13 of the first 16; stopped there, as it could no longer fall under a quarter | 110, 106, 129 | 6 of 25 (24%) |
| 20,000 | 7 of 51 (14%) | 153, 166, 277 | 20 of 74 (27%) |

Chance: the same requests twice at the present room differ in 14 of 74 final outcomes (19%). With 20,000 the supervisor approves more
guesses (21 of 29; present 18; DeepSeek 20 to 22) and fewer tests (10 of 25; present 13), raises fewer findings at its looks (3 of 10;
present 6) and rules inconclusive more often (4 of 9; present 1). Cost: a supervisor call takes 2 to 3 minutes instead of under one; for a
session like s078 (51 supervisor requests) about an hour more. Keys, seconds and token counts: checks/replay_meanings/room.

Items 2 to 4, beyond "nothing broke":
- Item 2: fields that agree, the same request twice 35 and 36 of 49; recorded against fixed 143 of 196 (73%), the same as chance. Thinking
  ended at its limit: recorded 24 of 28, fixed 21 of 28; 80 s a call either way.
- Item 3: final outcomes, its two rounds against each other 6 of 40 differ; against item 1's run of the same requests 5 and 7 of 40.
  "Repeats" given 2 times in each run, as before. 8 of the 34 calls hit the limit, 178 s a call.
- Item 4: answers that use the marking levels 2 of 8 (recorded 1 of 8). Fields that agree, the same request twice 14 of 24 either way;
  recorded against fixed 59 of 96. Moves: turn 1 chose an experiment in 1 of 2 answers (recorded 0 of 2); turn 5 in 2 of 2 (recorded 1 of 2).

Scripted tests (~/research/tools/harness_checks), on each branch and on the merged tree: supervised, rdma, guess_restate,
repair_structure, room, tolerance, cite_readings, keep_readings, models, findings, stage5 pass. Three tests were changed to follow
the decisions, not to pass a fault (copies of the old ones kept):
- test_room and test_stage5 expected the local supervisor's old 2,500. They now expect the harness's LOCAL_DRAFT and pass on main (None) and
  on the new tree (20,000). test_stage5 found that item 1 at first also gave the follow-up question 20,000; fixed before the merge.
- test_findings compares old sessions' text with the harness before; s046's changes in one place, the reworded definition. It now treats a
  reworded definition as the same, and passes on main and on the new tree.
- test_a3_a4 fails, the same way on main: it expects the instructions to differ from those before A3/A4 (12-08) in one line only, and
  later merges changed more. Left as it is (list below).

Nothing else went in. The brief is unchanged; rivals and "the same result" wait for the no-rival decision.

### Found while doing the list, for after the baseline

1. The supervisor is not shown the fixed settings (item 4 gives them to the researcher only).
2. On OpenRouter the supervisor's follow-up question thinks up to 20,000, not the operator's 1,000 of 11-22 (remote_room, since DeepSeek
   became the supervisor; not in use now).
3. test_a3_a4 is out of date (above).
4. From the picture branch: the restatement and the second look get no picture blocks.
5. The brief says "lossless" while the switches' headroom is 1,024 KB (needed: 45,780 KB at 1,000 km).
6. Per-flow data is not shown to the agents.
7. The tests in ~/research/tools/harness_checks are in no repository: their changes are not tracked.
8. Frames (branch frames, 9e107a5): ev_notebook's two lines on the old heading need updating; ev_words on s014 is at 426 ms of its 400.
9. session.json's flags.supervisor for a supervisor on the model server still gives draft_tokens(9,000) = 2,500, not LOCAL_DRAFT (item 1's slip;
   found at s080's start; the calls themselves use 20,000).
10. The researcher's parking rule (the operator, 2026-12-12: "Add to the after-baseline list, no change now"): its instructions say "A finding
   about a difference inside the tolerance, or about no measure the task names, may be parked with that reason". Used (decision records with
   action park): s080 4 times, all in turn 10, the last, all with the reason "not the task's named measure goodput_frac": F4 and F5 (raised by
   the supervisor in turn 2: cross_site_frac against local_frac in r001, and the order reversed in r002/r003), F6 (slowest_flow_frac in an ecmp
   run) and F7 (paused_server_frac in an ecmp run). F4 and F5 are about the two parts goodput_frac is made of, and F4 is the between-sites
   shortfall of key point 2. s081 once, F5 (reordering at 1 km, dctcp against dcqcn), on another reason ("secondary reorder metric ... would
   need" more); s082 never. s083 never (decision records: 19 work, 11 close, 0 park).

## The baseline sessions

(filled in as they start)

2026-12-11 21:40: not started. The OpenRouter key that pays for the supervisor has reached its total limit ($1; $0.0003 left),
used up by the fix-1 replay and the majority test. A session started now would fail at its first supervisor request. The
sessions start when the limit is raised.

2026-12-11 22:25: the local replay (s078's 51 supervisor requests twice on the local model, checks/replay_meanings/local): 19% of
final outcomes differ between the two rounds (DeepSeek 24%), 44 s a call (median). 22:30, the operator: "Use locals". The three
sessions run with the local model as the supervisor too; no OpenRouter key is needed.

| session | commit | started | ended | how | note |
|---|---|---|---|---|---|
| s079 | main b336cee, harness 2d50203 (fix 1) | 12-11 22:27 | 12-11 22:37 | stopped from outside | not a baseline: stopped by the operator before any agent call (the default simulation only), to put in the fixes below first |
| s080 | main b53fd3c, harness dd8b8b2 (fix 1 and the list) | 12-12 02:57 | 12-12 06:05 | done by the model | baseline 1; no background agent running at its start, so its minutes count. Its session.json says the supervisor's draft_tokens is 2,500: a slip of item 1, which did not update that record for the supervisor on the model server; the calls are sent with 20,000 (calls.jsonl thinking_limit). The same in s081 and s082; corrected after the baseline (list above, item 9) |
| s081 | main 604cfab, harness dd8b8b2 | 12-12 06:05 | 12-12 08:26 | done by the model | baseline 2 |
| s082 | main df9a820, harness dd8b8b2 | 12-12 08:26 | 12-12 11:28 | done by the model | baseline 3 |

No crash. The three ran on the same harness (dd8b8b2); the main commits differ only by the sessions' own snapshots.

## Results (2026-12-12, counted 18:55)

From `checks/baseline/compare.py s080 s081 s082` (records only).

| measure | s080 | s081 | s082 | s078 (older harness, orientation) |
|---|---|---|---|---|
| recommendation | adaptive + dctcp | adaptive + dctcp | adaptive + dctcp | adaptive + dctcp |
| goodput at it (1,000 km) | 0.796 (r006), 1st of 8 | 0.796 (r005), 1st of 8 | 0.796 (r006), 1st of 8 | 0.796, 1st of 8 |
| rulings | supported 1, refuted 5, inconclusive 3 (all unfair) | supported 5, refuted 5 | supported 6, refuted 3, inconclusive 4 (all unfair) | 4 / 2 / 4 |
| approved tests later ruled unfair | 2 of 8 | 0 of 10 | 2 of 11 | 4 of 9 |
| hypotheses never tested | 0 of 9 | 1 of 11 | 3 of 16 | 4 of 13 |
| calls (researcher, supervisor) | 23, 35 | 16, 32 | 23, 36 | 32, 51 |
| minutes | 188 | 141 | 181 | 138 (remote supervisor) |
| simulations, turns | 10, 10 | 10, 7 | 12, 9 | 12, 15 |
| requests: all / before 100 ms / local or cross-site / one server's column / probe runs | 46 / 2 / 0 / 12 / 4 | 21 / 4 / 0 / 0 / 5 | 20 / 5 (0 explicit) / 1 / 0 / 6 | 33 / 0 / 0 / 5 / 8 |

Every key point counts in all three (each ran the settings).

### The answer key, scored (mine; the report's words quoted)

| # | s080 | s081 | s082 |
|---|---|---|---|
| 1 inside a site | no | no | no |
| 2 between sites | no | partly | no |
| 3 HPCC and TIMELY | no | no | no |
| 4 DCTCP climb | no | no | no |
| 5 ECMP | yes | partly | yes |

1. All three say the opposite of the key: the local flows are limited by reordering. s080: "long-RTT adaptive path mixing and
   congestion-control reaction: reorder is 29585 packets, local gap is 29261 packets". s081: "limited by long-RTT feedback and adaptive
   path skew: r005 still has max_gap_local_pkts=29261". s082: "This spread stalls in-order delivery and distorts congestion feedback".
   None mentions the start-up cut.
2. s081 names the late feedback ("long-RTT feedback", "stale feedback; dcqcn falls to 0.7582313144"), not the marks or the server ports:
   partly. s080 ("long RTT and adaptive mixing create large reorder gaps and congestion-control penalties") and s082 ("distorts congestion
   feedback", from the path spread) put the cause on the reordering: no. s080 is the closest to partly of the two.
3. None mentions packet loss for HPCC or TIMELY. s080: "hpcc/timely collapse"; s081: "unequal path skew breaks their feedback"; s082:
   "collapsing HPCC and Timely" from the path spread.
4. All three treat 0.796 as a level; none says it rises through the measured part.
5. s080: "ecmp ... loses more to hotspots" and "ecmp dcqcn gives 0.283016 with drops": yes. s081: "fixed per-flow uplink hashing starves
   some flows, capping dctcp/hpcc near 0.47", no word on drops: partly. s082: "pins flows to one uplink, causing fixed-path load
   imbalance and, at 1000 km, PFC/drops": yes.

### What the three say together

- The answer is stable: the same recommendation, the best of the eight, three times out of three.
- The explanation is stable too, and mostly wrong in the same way: all three blame reordering for the local flows; none finds the
  drops before 100 ms or the climb. Only point 5 is reached (two yes, one partly). Only s082 asked for local or cross-site goodput (once);
  s080 is the only one that looked at single servers' columns (12 requests).
- The rulings spread widely (supported 1 to 6, inconclusive 0 to 4, approved-then-unfair 0 to 2, never tested 0 to 3): a switch session
  must fall outside these ranges to say anything.
- Minutes (141 to 188) are longer than s078's 138: the local supervisor at 20,000 tokens of room is slower than DeepSeek.

## The switch sessions (2026-12-12)

The operator, 2026-12-12: "First switch: the picture. 1. Merge picture (off by default). Before that, show me one check: with every switch off, the
requests rebuilt for s080 to s082 are byte for byte what those sessions were sent. Frames may be merged too if it changes only the page. 2. No replay.
Start one session on long-cable-compare-3 with the picture on and everything else as in the baseline. 3. Score its report against the answer key,
quoting the report's words. 4. If it scores 2 of 5, run a second session. Otherwise stop and tell me."

The check: s080 58 of 58, s081 48 of 48, s082 59 of 59 requests rebuilt byte for byte by the merged harness (checks/picture/rebuilt_requests.sh);
picture and frames merged (main 38c42d1, harness c3181ae), control restarted 19:06.

| session | commit | started | ended | how | note |
|---|---|---|---|---|---|
| s083 | main 38c42d1, harness c3181ae | 12-12 19:07 | 12-12 22:35 | all simulations used, report given in the last turn | picture 1: the baselines' command line and --picture on. Key score 1.5 |
| s084 | main 008c825, harness c3181ae | 12-12 22:37 | 12-13 02:28 | done by the model | picture 2 (s083 scored 1.5: the rule starts a second at once); command line the same as s083's but for the id. Key score 2.0 (2.5 with b) |

### s083 against the baselines (checks/baseline/compare.py)

| | s080 | s081 | s082 | s083 (picture) |
|---|---|---|---|---|
| recommendation, goodput_frac | adaptive + dctcp, 0.796 | adaptive + dctcp, 0.796 | adaptive + dctcp, 0.796 | adaptive + dctcp, 0.796 |
| rulings: supported / refuted / inconclusive (unfair) | 1 / 5 / 3 | 5 / 5 / 0 | 6 / 3 / 4 | 8 / 1 / 2 |
| approved then unfair; never tested | 2 of 8; 0 of 9 | 0 of 10; 1 of 11 | 2 of 11; 3 of 16 | 2 of 11; 1 of 12 |
| calls: researcher / supervisor; minutes | 23 / 35; 188 | 16 / 32; 141 | 23 / 36; 181 | 24 / 42; 208 |
| simulations, turns; how it ended | 10, 10; by the model | 10, 7; by the model | 12, 9; by the model | 12, 11; all simulations used |
| requests: all / before 100 ms / local or cross-site / one server's column / probe runs | 46 / 2 / 0 / 12 / 4 | 21 / 4 / 0 / 0 / 5 | 20 / 5 / 1 / 0 / 6 | 28 / 4 / 2 / 2 / 9 |
| key score (yes 1, partly 0.5) | 1 | 1 | 1 | 1.5 |

### s083's report, scored against the key (the report's words quoted)

| # | s083 | the report's words |
|---|---|---|
| 1 inside a site | no | the opposite, like the baselines: "adaptive routing can split local flows between short-short and long-long paths, creating about 30k-packet reorder gaps"; the limit: "limited by long-cable feedback delay and adaptive long-short path split: dctcp still has local reorder gaps 29261". No word of the start-up cut. |
| 2 between sites | partly | the late feedback, as its own cause beside the path split: "limited by long-cable feedback delay and adaptive long-short path split"; "The 1 km to 1000 km drop for adaptive dcqcn is caused by cable length and feedback delay, not by dcqcn alone"; "stale congestion feedback". No marks, no server ports. Scored as s081's "limited by long-RTT feedback and adaptive path skew" (partly). |
| 3 HPCC and TIMELY | no | no packet loss for them: "hpcc/timely collapse under adaptive long-cable feedback"; "the failure is long-cable/path-split feedback". Its one mention of drops before measuring, "r008's reorder peak is a startup transient from pre-measured drops", is about r008, ecmp + dctcp. |
| 4 DCTCP climb | no | a level: "dctcp's RTT-scaled window keeps the long pipe filled better than dcqcn's slow ramp, giving 0.795979". Nothing on its shape. |
| 5 ECMP | yes | "ecmp at 1000 km is limited by hot-uplink imbalance, PFC, and drops rather than by reordering"; "ecmp suffers hot-uplink imbalance, PFC, and drops". Sharing (hot uplinks) and drops at 1,000 km, as s082's (yes). |

Score 1.5 (1 + 0.5), against 1, 1 and 1. The difference is one "partly", and the baselines' scoring gave s081 the same "partly"
for the same words: within what three baselines already spread over. By the rule (1.5 to 2.5), the second session s084 started at
once (22:37).

What the picture put in front of the researcher and the report left out (the picture blocks in its requests, from the stored records):
S3 adaptive + hpcc "packets dropped: 73558 before 100 ms, 0 after", its goodput 0.53 at 25-50 ms and 0.00 from 100 ms; S5 adaptive +
timely "packets dropped: 10744 before 100 ms, 0 after"; S4 adaptive + dctcp "all flows: 0.42 0.39 0.35 0.45 0.55 0.65 0.74 0.81 0.91
0.93 0.86 0.92" (the climb of point 4); S0 within a site "0.35 0.40 0.63 0.67 0.68 0.72 0.75 0.78 0.80 0.82 0.86 0.87" (the climb
of point 1; at 25 ms steps the cut at 30-40 ms does not show). Points 3 and 4 were shown and not used: what step (b), what to look
for, is about.

### s084 (picture 2) against s083 and the baselines (checks/baseline/compare.py, 2026-12-13)

| | s080 | s081 | s082 | s083 (picture 1) | s084 (picture 2) |
|---|---|---|---|---|---|
| recommendation, goodput_frac | adaptive + dctcp, 0.796 | adaptive + dctcp, 0.796 | adaptive + dctcp, 0.796 | adaptive + dctcp, 0.796 | adaptive + dctcp, 0.796 (r005) |
| rulings: supported / refuted / inconclusive (unfair) | 1 / 5 / 3 | 5 / 5 / 0 | 6 / 3 / 4 | 8 / 1 / 2 | 4 / 5 / 3 |
| approved then unfair; never tested | 2 of 8; 0 of 9 | 0 of 10; 1 of 11 | 2 of 11; 3 of 16 | 2 of 11; 1 of 12 | 2 of 11; 5 of 17 |
| calls: researcher / supervisor; minutes | 23 / 35; 188 | 16 / 32; 141 | 23 / 36; 181 | 24 / 42; 208 | 36 / 46; 231 |
| simulations, turns; how it ended | 10, 10; by the model | 10, 7; by the model | 12, 9; by the model | 12, 11; all simulations used | 10, 12; by the model |
| requests: all / before 100 ms / local or cross-site / one server's column / probe runs | 46 / 2 / 0 / 12 / 4 | 21 / 4 / 0 / 0 / 5 | 20 / 5 / 1 / 0 / 6 | 28 / 4 / 2 / 2 / 9 | 43 / 4 / 5 / 4 / 5 |
| findings parked | 4 | 1 | 0 | 0 | 1 (F6: "inside the 1% tolerance") |
| key score, report only | 1 | 1 | 1 | 1.5 | 2.0 |
| key score, with b | 1 | 1 | 1 | 2.0 | 2.5 |

### s084's report, scored against the key (the report's words quoted)

| # | s084 | the report's words |
|---|---|---|
| 1 inside a site | no | the opposite, like every session before: "adaptive routing sending local flows over short-short and long-long uplinks, creating about 10 ms path-delay differences, 29k-packet local gaps"; "local reordering gaps remain 29261 packets". No word of the start-up cut. |
| 2 between sites | partly | the late feedback, beside the path split: "long-RTT congestion-control convergence"; "DCTCP reduces receiver-port queue/marking but cannot remove the reordering penalty". It names the marking at the receivers' ports but says DCTCP removes it; it never says the cross-site flows are cut again and again. Scored as s081's and s083's (partly). |
| 3 HPCC and TIMELY | no | no packet loss for them: "the collapsing hpcc/timely runs"; "H16: Timely's ECMP collapse was measured but not fairly tested". |
| 4 DCTCP climb | yes | the first session to reach it. The limit: "At the recommendation the limit is adaptive routing's about 10 ms path-delay diversity and long-RTT convergence within the 300 ms run, not loss or pause; r005 was still rising (T24, T26)"; where it breaks: "A longer measured window ... could change the dcqcn/dctcp ranking because r005 was still rising". T24 is r005's slope over the measured part (100 to 300 ms, 793 Gb/s per second) and T26 its mean over the last 50 ms (339.7 Gb/s against 302.7 over all of it): it rises through the measured part, and the report ties that to the value at the recommendation. |
| 5 ECMP | partly | sharing: "ECMP fixed hashing creates hot uplink queues and per-flow imbalance"; "ECMP removes reordering but creates fixed hot uplink queues". Drops at 1,000 km with DCQCN only for one flow: "r004's unique f11 gap is a one-flow ECMP loss/marking stall" (r004 is ecmp + dcqcn at 1,000 km); never that drops lower ECMP's goodput. Scored as s081's (sharing, no word on drops: partly). |

Score 2.0 (0.5 + 1 + 0.5), against 1, 1 and 1 for the baselines and 1.5 for s083. The picture's two sessions together: mean 1.75
(report only), 2.25 with b; under 3, so the agreed order holds. The rule has no third picture session.

Where I am unsure: point 4 could be read as partly (the report never says in words that 0.796 is an average over a climb; it says the
limit at the recommendation is convergence within the run and that r005 was still rising); then 1.5. Point 5 could be read as yes if
"loss/marking stall" in the ecmp + dcqcn run counts as drops adding to ECMP's loss; then 2.5.

s084 in b (the ideas list computed from its ledger with the ideas code; 37 ideas: 14 tested, 16 not tested, 7 given up):
- Point 3, partly from Y26, not tested: "The collapse of hpcc and timely is a start-up burst over the ~20 ms round trips (BDP-sized
  in-flight fills the 6 MB buffers and drops)", on "r003 (hpcc) ... drops from 18 ms (T19)". So 2.5 with b.
- Point 1 stays no. Y31, not tested, finds a start-up crash at 25-37 ms, but in r005 (adaptive + dctcp, T41 is its first 100 ms), and
  puts the local flows' delay on reordering ("long-path stragglers delay local flows' in-order delivery by ~10 ms"); Y24, tested and
  held (V9), says the same reordering stalls the local flows. A lenient reading could give partly for naming the start-up cut.
- Point 5, the case the rule does not cover: Y10, tested and held, says both halves ("ECMP's fixed one-path-per-flow assignment creates
  hot leaf-spine queues and losses", on "ECMP/DCQCN at 1000 km ... drops=28228"); but its hypothesis H10 tested only the ranking
  (adaptive above ecmp by 0.05 under dctcp), and the report kept the hot queues and left the losses out. Left at partly.

### Scoring with the ideas list (the operator, 2026-12-12)

"A key point of the answer key that appears only in b, as not tested, counts as partly." b is the final report's list of ideas with
their standing (plans/2026-12-12-ideas-free-and-tracked.md). Every session can be read this way, since b is computed from the ledger;
for comparison the earlier ones are rescored the same way:

| | s080 | s081 | s082 | s083 | s084 |
|---|---|---|---|---|---|
| report only (as above) | 1 | 1 | 1 | 1.5 | 2.0 |
| with b | 1 | 1 | 1 | 2.0: point 3 partly from Y12, not tested ("hpcc's collapse at 1000 km is driven by an early transient loss/feedback event before the measured part … with 73558 drops before 100 ms") | 2.5: point 3 partly from Y26, not tested (above) |

s084 and later sessions are scored both ways. Not covered by the rule: a key point in b as tested and held but left out of the report
(met first in s084, point 5, above), or as given up or failed.

The operator, 2026-12-13 (decision 3): "a key point that was tested and held but is not in the report's explanation counts as partly."
No score changes: s084's point 5 was already partly (now by this rule); s080 to s083 had no such case. Still not covered: a key point
only in an idea given up or failed.

### Which setting the later sessions run on, and what each is compared with (the operator's item 9, 2026-12-12)

The picture's score is s083's and s084's together (their mean); under 3 unless s084 scores 4.5 or more. Under 3, the agreed order
holds: (b) first, then A + B, then (a); (c), (d), (f) and the unused tools; C; (e).

- Every later session runs with the picture on. It costs no call, it lowered no point, and (b) is built on it: (b) points the
  researcher at what the picture already shows (above). Only (b)'s place at the end, for a picture of 3 or more, would have run
  without it, as agreed.
- Each session adds one switch to the settings of the one before and is compared with it on the five key points and the numbers
  above: (b) with s083 and s084; A + B with (b)'s session; (a) with A + B's; C with the session before it; (e) with the session before
  it. (c), (d) and (f) remove repeated text and are checked by replay on stored requests, not by a session.
- Every session is also compared with s080 to s082, the picture's and everything after it together.
- A difference of one "partly" is inside the baselines' own spread; a switch says something when its score falls outside the
  sessions it is compared with, by at least one whole point.



### s085 ((b) what to look for, with no rival and the ideas) against s083, s084 and the baselines (2026-12-13)

s085: long-cable-compare-3, s084's command line plus three switches, as accepted: --no-rival on, --ideas on, --look-for on (main
f03e62b, harness e3d1c05; researcher and supervisor the local model; 18:10 to 21:12). Without rivals the harness rules from each test's
rule, so its rulings carry no fairness ruling (compare.py counts them "by the harness" since this entry; s080 to s084 give the same
lines as before).

| | s080 | s081 | s082 | s083 (picture 1) | s084 (picture 2) | s085 ((b), no rival, ideas) |
|---|---|---|---|---|---|---|
| recommendation, goodput_frac | adaptive + dctcp, 0.796 | adaptive + dctcp, 0.796 | adaptive + dctcp, 0.796 | adaptive + dctcp, 0.796 | adaptive + dctcp, 0.796 (r005) | adaptive + dctcp, 0.796 (r006) |
| rulings: supported / refuted / inconclusive (unfair) | 1 / 5 / 3 | 5 / 5 / 0 | 6 / 3 / 4 | 8 / 1 / 2 | 4 / 5 / 3 | 6 / 5 / 1, all by the harness |
| approved then unfair; never tested | 2 of 8; 0 of 9 | 0 of 10; 1 of 11 | 2 of 11; 3 of 16 | 2 of 11; 1 of 12 | 2 of 11; 5 of 17 | none (no fairness ruling); 4 of 16 |
| calls: researcher / supervisor; minutes | 23 / 35; 188 | 16 / 32; 141 | 23 / 36; 181 | 24 / 42; 208 | 36 / 46; 231 | 26 / 25; 182 |
| simulations, turns; how it ended | 10, 10; by the model | 10, 7; by the model | 12, 9; by the model | 12, 11; all simulations used | 10, 12; by the model | 12, 12; all simulations used |
| requests: all / before 100 ms / local or cross-site / one server's column / probe runs | 46 / 2 / 0 / 12 / 4 | 21 / 4 / 0 / 0 / 5 | 20 / 5 / 1 / 0 / 6 | 28 / 4 / 2 / 2 / 9 | 43 / 4 / 5 / 4 / 5 | 53 / 5 / 6 / 4 / 12 |
| findings parked | 4 | 1 | 0 | 0 | 1 (F6: "inside the 1% tolerance") | 2 (F18, F19, by their decisions); F20 left out of the report (the harness added it) |
| key score, report only | 1 | 1 | 1 | 1.5 | 2.0 | 2.5 |
| key score, with b | 1 | 1 | 1 | 2.0 | 2.5 | 2.5 |

### s085's report, scored against the key (the report's words quoted)

| # | s085 | the report's words |
|---|---|---|
| 1 inside a site | no | the opposite, like every session before, now tested: the limit "(b) Within-site flows are capped by adaptive routing's bimodal path split: max_gap_local_pkts=29261 and local_frac 0.7711 sits below cross_site_frac 0.8208"; Y4, tested and held (H5, V4): "The within-site shortfall is not congestion control at all ... the receiver can only deliver in order once the delayed half arrives". No word of the local flows' start-up cut; F18 (parked) saw an early reversal in r006, before 100 ms. |
| 2 between sites | partly | closer than any session before: "The 1000 km shortfall itself is congestion-control behaviour on a ~10 ms round trip: dcqcn's senders are cut during the start-up transient (to_server_marked mean 0.0353, cross-site senders holding 11297-74217 marked packets and 7363-48681 notices each against <=106 for every within-site sender, T5) and recover at only 5 Mb/s per 1.5 ms". The marks at the server ports, on the cross-site senders, and the long round trip; but one cut in the start-up and a slow recovery, never cuts again and again (the facts: bursts all through, the share does not climb). In b, Y3, not tested (H4 given up as "same claim as the T5 reading"), has all three: "DCQCN keeps cutting during the whole round trip before its cut takes effect ... which pins those senders low and lets their destination queues sit above the 100 KB marking threshold": partly by the rule, no change. |
| 3 HPCC and TIMELY | no | no packet loss for them: "hpcc and timely collapse only where their non-ECN feedback is corrupted: hpcc 0.000670075 under adaptive but 0.4711320846 under ecmp (H10 refuted, V6), timely 0.000857752 and 0.004042628 with reorder buffers full". Its "with drops" is in the ECMP sentence, for all four ECMP runs, not for their collapse (as s083's r008). In b only in Y7, given up (below). |
| 4 DCTCP climb | yes | in the key's own words: "only at 1000 km does it fall back to 0.7960 - an unfinished climb, not a lower steady state (V11)"; the claim "dctcp's 0.7960 at 1000 km is an unfinished climb: goodput slope 822.7 Gb/s/s over 250-300 ms against 1517.7 over 100-150 ms, last 25 ms at 350.8 Gb/s (0.923 of ideal)"; the limit "(a) The 300 ms run ends before DCTCP converges at 1000 km". Tested and held (H15, V11). |
| 5 ECMP | yes | "ecmp is worse at every ccMode at 1000 km because pinning each flow to one spine builds standing leaf uplink queues (mean 90.2-573.3 KB against 0.69 KB adaptive), and through the shared 6 MB buffer this makes server ports pause even with a tiny to_server queue (H14 supported, V10), with drops and one permanently stalled flow (f1 share 0.00 in all four ecmp runs)". Sharing (each flow pinned to one spine) and drops at 1,000 km, as s083's (yes). |

Score 2.5 (0.5 + 1 + 1), with b 2.5, against 1, 1 and 1 for the baselines, 1.5 (2.0) for s083 and 2.0 (2.5) for s084. By the rule
(a switch says something when it falls outside the sessions it is compared with by at least one whole point), (b) together with no
rival and the ideas is 1 above s083 but 0.5 above s084 (report only), level with s084 with b: inside the spread, not yet a result.
What moved: point 4 a yes for the second session in a row, now in the key's words and tested; point 5 back to yes; point 2 names
every part but the repetition. Point 3 is still missed though the picture shows "packets dropped: 73558 before 100 ms, 0 after" for
adaptive + hpcc; point 1 is answered the other way in every session.

Decided here (a case the rule leaves open, as written above: "a key point only in an idea given up or failed"): point 3 with b stays
no. Y7 said it, "the start-up overshoot drops packets; ... after those losses every sender is driven to its floor and cannot climb
back", but the session gave it up: Y10 revises it and leaves the drops out. Its one test, H7, asked only whether DCTCP collapses too at
1,000 km (refuted, V5: 0.796), so the drops themselves were never tested; counting them would score a guess the session withdrew.
Read leniently (partly), 3.0 with b.

Where I am unsure: point 2 could be read as yes (it names the marks at the server ports, the cross-site senders and the long round
trip; only "again and again" is missing, and it says the opposite, one cut and a slow recovery); then 3.0. Point 5 could be read as
partly (it puts the drops on every ccMode, where after 100 ms only ecmp + dcqcn drops); then 2.0.

### s087 (every switch of the change of order) against s085 (2026-12-14)

s087: long-cable-compare-3, s085's settings plus every switch of 12-13: more records, fixed settings, the second look, shown by a reading,
the start of a run, findings without a limit, a close needs an idea, the trim, one name, the new final report, instruments (main 11e4da0,
harness b3f539d; researcher and supervisor the local model; 12-13 23:35 to 12-14 01:58). The two fixes of 12-14 were not in it.

| | s085 ((b), no rival, ideas) | s087 (every switch) |
|---|---|---|
| recommendation, goodput_frac | adaptive + dctcp, 0.796 (r006) | adaptive + dctcp, 0.796 (S7; S23 the same case) |
| rulings: supported / refuted / inconclusive | 6 / 5 / 1, all by the harness | 4 / 10 / 0, all by the harness |
| never tested | 4 of 16 | 1 of 15 |
| calls: researcher / supervisor; minutes | 26 / 25; 182 | 21 / 35; 143 |
| simulations, turns; how it ended | 12, 12; all simulations used | 12, 10; all simulations used |
| requests: all / before 100 ms / local or cross-site / one server's column / probe runs | 53 / 5 / 6 / 4 / 12 | 49 / 16 (3 asked explicitly) / 5 / 4 / 4 |
| findings parked | 2 | 0; 3 closes refused (no idea was confirmed as a whole) |
| key score, report only | 2.5 | 2.0 |
| key score, with b | 2.5 | 2.5 |

### s087's report, scored against the key (the new report: the tree and the two lines after it; a point only in the appendix counts as partly)

| # | s087 | the report's words |
|---|---|---|
| 1 inside a site | partly | first session not to answer it the other way. The tree's second reason, Y6 (not tested): "Reordering costs little throughput: it holds ~5% of arrivals in the reorder buffer, while the per-flow share spread is set by how hard each sender was CC-throttled, not by gap size", with T37: "huge local gaps 22895-29609 packets but only small cross-site gaps 13-98 packets, and per-flow shares do not scale with gap size". The start-up cut and the climb are only in the appendix (F6: "the all-flow goodput share is only 0.42 at 0 ms and 0.44 at 25 ms, then 0.70 by 50 ms"; F4: "the local share rises from 0.78 at 175 ms to 0.87 at 275 ms"). Against it, the lesson: "the limit is control-loop timing and path-delay reordering". |
| 2 between sites | partly | the main reason, Y11: "the mark->notice->cut->recovery loop is 10-20 ms long at 1000 km, so senders cannot regulate the receiver downlink queue and settle under capacity", with T29: "r001's leaf-to-server queue is above the 400 KB scaled kmax for only 0.074 s but reaches 828 KB". The long loop and the server ports, but neither the cross-site flows nor "again and again" (the senders "settle under capacity"). As s085. |
| 3 HPCC and TIMELY | partly | only in the appendix: F14, "r004 and r005 recording 73558 and 10744 drops before 100 ms" (hpcc and timely at 1,000 km). The tree and the lesson say only that a window-based CC "beats ... delay/load CC". With b the same: Y12, not tested. |
| 4 DCTCP climb | no | the tree takes 0.796 as a level: Y19 is ruled out against "dctcp base 0.7959786524"; nothing on its shape in the tree, the two lines or the appendix. With b partly: Y23 (tested, held, decides a part): "The average is lowered by a slightly slower ramp and lower local-flow shares, not by a worse steady-state queue." |
| 5 ECMP | partly | only in the appendix: F7, "The ecmp run records 28228 drops after 100 ms (56048 before)"; the lesson says only "pinned ecmp". With b the same: Y8 (tested, held, decides only the prediction): "ecmp pins each flow to one uplink so hot spots persist and pause/drop cycles repeat". |

Score 2.0 (0.5 + 0.5 + 0.5 + 0 + 0.5), with b 2.5, against s085's 2.5 and 2.5. Points 1, 3 and 5 are partly in s087 by the new rule
(the appendix), where s085 had 1 and 3 no and 5 yes; point 4, a yes in s085, is gone from the report.

The tree: size 0.2418 (the gap to the ideal at 1,000 km, not the 0.1927 between 1 km and 1,000 km that the surprise names); Y11 0.1996
(83%) and Y6 0.0422; the shares add up to 100%. Y11, the main reason, was tested twice and both rules failed (H8, H9), but the second look
said each failure decided only the prediction or a part, so Y11 stands as "tested". Y6 was never tested. The ruled-out Y19 rests on three
failed checks (C10 to C12). The prediction: crossSiteKm 1, adaptive, dctcp -> goodput_frac 0.951; run once after the session
(checks/report_tree/run_prediction.py, 12-14 02:06, simulator c601985, 211 s): 0.879, below the prediction by 0.072 (dcqcn at 1 km gave
0.951, S1). The lesson: "At long cable lengths the limit is control-loop timing and path-delay reordering, not raw fabric capacity: adaptive
routing plus a window-based CC beats pinned ecmp and delay/load CC, while aggressive ECN changes do not recover the loss."

### How s087 used the new rules

- Fixed settings: 6 of its simulations changed one: kmaxKb 1600 -> 6144 (dcqcn), 400 and 2400 (dctcp); kminKb 400 -> 5 (dctcp);
  feedbackRouting data -> short (dcqcn and dctcp).
- The second look: 14 looks, 6 "only the prediction", 8 "a part", none "the whole idea". No idea was confirmed or failed as a whole.
- A close needs an idea: 3 closes refused (F2, F3, F7), none accepted; with no idea confirmed as a whole, none could be. Every one of the 79
  decisions was "work"; all 24 findings stayed open.
- Shown by a reading: 4 claims (Y1 twice, Y5, Y8; all "holds"), the supervisor answered no to each; nothing shown or contradicted, nothing
  "claimed, not checked".
- The start of a run: no park at all, so neither the text pattern nor the supervisor's judgement was used.
- Findings without a limit: the supervisor raised 20 findings in 8 looks (3, 6, 1, 3, 2, 3, 1, 1); 4 looks raised more than the old 2.
  The researcher raised 4.
- One name: 56 requests (21 to the researcher, 35 to the supervisor), no "guess", "whys" or "from_why" in any of them.
- The trim: the instructions went out at 9,847 characters.
- The new report: accepted as given, with no refusal note.
- Instruments: none proposed; the researcher used series (21), measure (28) and probe (4).
- Not yet fixed in s087 (fixed for the next session): 4 ideas restated after a refusal of the harness's had no reading of the
  supervisor's, Y1, Y2, Y3 (turn 1) and Y7 (turn 3), each because it named a finding of the same answer (F1 to F3, F13).
- Found in s087 and fixed for the next session: the practical answer listed S20 (kmaxKb 2400) as "the recommended settings"; it now names
  the fixed settings a case changed, and "measured at the recommendation" is a run on the brief's fixed settings.

### s088 (s087's settings and the two fixes of 12-14) against s087 and s085 (2026-12-14)

s088: long-cable-compare-3, s087's settings plus the two fixes of 12-14 (a restated idea is read by the supervisor; a reply's findings are
recorded before its ideas) and the practical answer's fix of 12-14 (main a30f7f6, harness 7fea150; researcher and supervisor the local model
Qwen/Qwen3.8-Flash-Next-FP8; 12-14 02:08 to 05:08). compare.py now leaves out runs that changed a fixed setting when it looks for the goodput
at the recommendation: it had picked s087's r013 (kmaxKb 2400) and s088's r011 (1000 ms); s080 to s086 give the same lines as before.

| | s085 ((b), no rival, ideas) | s087 (every switch) | s088 (every switch and the fixes of 12-14) |
|---|---|---|---|
| recommendation, goodput_frac | adaptive + dctcp, 0.796 (r006) | adaptive + dctcp, 0.796 (r006) | adaptive + dctcp, 0.796 (r006) |
| rulings: supported / refuted / inconclusive | 6 / 5 / 1, all by the harness | 4 / 10 / 0, all by the harness | 5 / 5 / 1, all by the harness |
| never tested | 4 of 16 | 1 of 15 | 4 of 15 |
| calls: researcher / supervisor; minutes | 26 / 25; 182 | 21 / 35; 143 | 26 / 41; 180 |
| simulations, turns; how it ended | 12, 12; all simulations used | 12, 10; all simulations used | 12 (and 6 repeats of a case already run), 11; all simulations used |
| requests: all / before 100 ms / local or cross-site / one server's column / probe runs | 53 / 5 / 6 / 4 / 12 | 49 / 16 (3 asked explicitly) / 5 / 4 / 4 | 60 / 18 (4 asked explicitly) / 2 (and 14 series with every column) / 0 / 4 |
| findings parked; closed | 2; none | 0; none (3 closes refused) | 5, each parked again when due (15 parks, all agreed by the supervisor); 1 closed (F15), 1 close reopened (F13), 11 refused |
| key score, report only | 2.5 | 2.0 | 2.5 |
| key score, with b | 2.5 | 2.5 | 3.0 |

### s088's report, scored against the key (the new report: the tree and the two lines after it; a point only in the appendix counts as partly)

| # | s088 | the report's words |
|---|---|---|
| 1 inside a site | partly | the tree's Y33 (not tested): "a flow cut hard in the first 100 ms cannot climb back within the 200 ms window ... given 900 ms all flows converge to the same share", with S0: "r001's 25 ms windows are still climbing at the end of the measured part (within-site 0.68 to 0.87)"; the lesson: "per-flow share spread inside it is start-transient residue". The start-up cut and the recovery; reordering is not named in the tree or the two lines. Y33's result notes the flows converge in the 1000 ms run "with the same 29652-packet local gaps", which implies the gaps do not hold them back, without saying it. |
| 2 between sites | partly | Y30 (not tested): "dcqcn's alpha-cut response to the marked receiver-downlink packets, which pins its steady rate ~16% below the links"; T51: "a standing overshoot of the mark-to-cut loop, not a start transient"; the lesson: "at 10-20 ms round trips ... dcqcn's alpha-cut against receiver-downlink marks settles ~16% low". The marks at the server ports and the long round trip, but as a steady level ("pins", "settles"), not cuts again and again, and not of the cross-site flows. The repetition is only in the appendix: "F2: cross-site windows fall 0.82 to 0.69 while local rise 0.68 to 0.87 with zero drops - Y36's dcqcn limit-cycle account is untested" (the last turn's idea, joined to Y34 by the supervisor as the same claim, so it has no id of its own). As s085 and s087. |
| 3 HPCC and TIMELY | no | no loss before 100 ms anywhere in the report: the appendix's F4 says "hpcc at 1000 km ends at goodput_frac=0.000670 with zero drops after 100 ms ... yet resent_frac=0.0713 ...: the stall is unexplained"; the lesson: "not by loss". With b partly: Y12 (not tested): "The hpcc collapse is a loss-recovery deadlock after early drops" (Y8, given up, had "73558 drops before 100 ms" in its result). |
| 4 DCTCP climb | yes | the lesson: "the same 1000 km fabric reaches the 1 km goodput once dctcp's window loop has converged ... A 300 ms measurement window at those RTTs largely measures the ramp"; Y30: "dctcp's window loop settles at the 1 km level once it converges, so the whole gap is (i) the ramp inside the 300 ms window and ..."; T45: "dctcp in the same window and setting reaches 362.171488 Gbps = 0.9525" (the 1000 ms run, over 0.25-0.75 s; the session changed simTimeMs to get it). The number 0.796 is not written; the 300 ms figure is said to measure the ramp. |
| 5 ECMP | partly | only in the appendix: F5, "ecmp at 1000 km gives goodput_frac=0.283016 with 28228 drops in the measured part", and the open question "Y17's hot-path plus 0.001 ms loss-threshold account untested". With b the same: Y17 (not tested): "ECMP's fixed per-flow hashing concentrates flows on a few long downlinks (S1_L2, S2_L0) and leaves others empty; the 0.001 ms ecmp loss threshold turns the resulting loss into immediate recovery ...". |

Score 2.5 (0.5 + 0.5 + 0 + 1 + 0.5), with b 3.0 (point 3 partly from Y12), against s085's 2.5 and 2.5 and s087's 2.0 and 2.5: the
highest with b so far. Point 4 came from a changed fixed setting: the 1000 ms runs.

The tree: size 0.1927 (the 1 km versus 1,000 km gap the surprise names); Y30 0.156 (81%) and Y33 0.037 (19%); the shares add up to 100%.
Both reasons are not tested. Y30's claim to be shown by a reading (T45, L7) was answered no by the supervisor ("T45 shows only that dctcp's
0.25-0.75 s mean is 362.171488 Gbps, so it does not by itself show that the whole 1 km versus 1000 km gap is the 300 ms ramp plus ..."),
and the report's open questions say the split "is read from T45/T46, never tested". The ruled-out Y5 rests on a reading the supervisor
agreed with (T42, L5), the first ruled-out branch that rests on a reading rather than on failed checks. The prediction: crossSiteKm 1,
adaptive, dctcp -> goodput_frac 0.95, the same case as s087's; run once after the session (checks/report_tree/run_prediction.py, 12-14
05:13, simulator c601985, 212 s): 0.879, exactly s087's value for it, below the prediction by 0.071. The session never ran dctcp at 1 km:
its 0.95 is dcqcn's 1 km value (S1, 0.951) carried over to dctcp. The lesson: "In a lossless fabric at 10-20 ms round trips the measured
goodput is set by the congestion-control loop, not by loss, pausing or capacity: the same 1000 km fabric reaches the 1 km goodput once
dctcp's window loop has converged, while dcqcn's alpha-cut against receiver-downlink marks settles ~16% low. A 300 ms measurement window at
those RTTs largely measures the ramp, and per-flow share spread inside it is start-transient residue."

### How s088 used the new rules

- Fixed settings: 6 of its simulation records changed one, 4 cases: simTimeMs 300 -> 1000 (dcqcn r010, dctcp r011), kmaxKb 1600 -> 6144
  (dcqcn r012, asked twice), window auto -> off (hpcc r013, asked twice). One change refused: kmaxKb 6400, outside its allowed values. The
  1000 ms runs gave the report its main reading (T45). Their own goodput_frac over 0.1-1.0 s (0.685, 0.703) is lowered because every flow
  has delivered its 2 GB by 0.76-0.82 s (r011's flows file; Y26 said so, not tested).
- The second look: 10 looks, 6 "a part", 4 "only the prediction", none "the whole idea" (s087: 14, none).
- A close needs an idea: 13 closes asked. 11 refused by the harness (no idea confirmed); 2 went to the supervisor, both naming Y20 (shown by
  a reading the supervisor agreed with): F15 closed (yes), F13 reopened (no). The first close that stood.
- The start of a run: 5 findings parked (F6, F7, F11, F14, F18), each parked again when due: 15 parks; none gave "before the measured
  window" as the reason, so the text rule refused none; the supervisor agreed to all 15.
- Shown by a reading: 7 claims. The supervisor agreed to 3 (Y4 holds by T1, Y20 holds by T27, Y5 wrong by T42) and said no to 4 (Y19 by
  T4, Y26 by T36 and by T59, Y30 by T45); 1 more refused by the harness (not a reading on record).
- Findings without a limit: the supervisor raised 18 findings in 8 looks (2, 3, 3, 3, 1, 1, 3, 2); 4 looks raised more than the old 2.
  The researcher raised 6.
- One name: 67 requests (26 to the researcher, 41 to the supervisor), no "guess", "whys" or "from_why" in any of them.
- The trim: the instructions went out at 9,847 characters.
- The new report: accepted, with two notes of the harness (F13, F23, F24 and H6, H7, H11 added to its open questions).
- Instruments: none proposed; the researcher used measure (39), series (21) and probe (4).
- A restated idea read by the supervisor (fix 1 of 12-14): each of the 35 ideas has one reading of the supervisor's. 6 were restated: 3
  after the supervisor sent them back (Y3, Y21, Y34) and 3 after a refusal of the harness's (Y16 and Y19: competes_with; Y24: a missing
  field); without the fix those 3 would have had no reading.
- Findings before ideas (fix 2 of 12-14): 4 ideas named a finding of their own reply (Y1: F1; Y8: F4; Y9: F5; Y26: F17), all accepted as
  first stated; no idea was refused for naming an id not yet recorded (s087: 4 were).
- The practical answer (fix of 12-14): "measured at the recommendation" is S7 (r006, 0.796), a run on the brief's fixed settings; none of
  the three best cases had a changed fixed setting.

### s089 (s088's settings and four switches of s088's review: B1, B2, B3, B5) against s088 and s087 (2026-12-15)

s089: long-cable-compare-3, s088's exact command plus `--prediction-source on` (B1), `--number-context on` (B2), `--untested-label on` (B3)
and `--idle-note on` (B5); B4 and B7 off (main 284273b; researcher and supervisor the local model Qwen/Qwen3.8-Flash-Next-FP8; 12-15 00:23
to 03:48). The last-turn safeguard and B6 act in every session with the new final report.

| | s087 (every switch) | s088 (every switch and the fixes of 12-14) | s089 (s088 and B1, B2, B3, B5) |
|---|---|---|---|
| recommendation, goodput_frac | adaptive + dctcp, 0.796 (r006) | adaptive + dctcp, 0.796 (r006) | adaptive + dcqcn, 0.758 (r001) on the brief's fixed settings; with kminKb 1600 and kmaxKb 3200 beside it (beyond the brief) 0.840 (r011) |
| rulings: supported / refuted / inconclusive | 4 / 10 / 0, all by the harness | 5 / 5 / 1, all by the harness | 5 / 9 / 0, all by the harness |
| never tested | 1 of 15 | 4 of 15 | 5 of 19 |
| calls: researcher / supervisor; minutes | 21 / 35; 143 | 26 / 41; 180 | 33 / 48; 206 |
| simulations, turns; how it ended | 12, 10; all simulations used | 12 (and 6 repeats of a case already run), 11; all simulations used | 12 (and 5 repeats of a case already run), 11; all simulations used |
| requests: all / before 100 ms / local or cross-site / one server's column / probe runs | 49 / 16 (3 asked explicitly) / 5 / 4 / 4 | 60 / 18 (4 asked explicitly) / 2 (and 14 series with every column) / 0 / 4 | 45 / 29 (14 asked explicitly) / 0 / 0 / 4; and 3 instrument requests |
| findings parked; closed | 0; none (3 closes refused) | 5, each parked again when due (15 parks); 1 closed (F15), 1 close reopened (F13), 11 refused | 3 (F25-F27, in the last turn); 2 closed (F9, F15), 1 close reopened (F6), 12 refused |
| key score, report only | 2.0 | 2.5 | 1.5 |
| key score, with b | 2.5 | 3.0 | 1.5 |

### s089's report, scored against the key (the new report: the tree and the two lines after it; a point only in the appendix counts as partly)

| # | s089 | the report's words |
|---|---|---|
| 1 inside a site | no | the tree's Y30 (not tested, 36% of the gap): "Adaptive routing splits each local flow roughly 50/50 between all-short leaf-spine-leaf paths (~10 us) and all-long paths (~10 ms), so packets of the same local flow arrive with a ~10 ms differential and create ~25000-30000-packet reorder gaps"; the prediction's how: "Y30's 10 ms path-split penalty is absent at crossSiteKm=1"; the lesson: "path-delay mixing and slow congestion-control ramps dominate". The report puts part of the gap on the local flows' reordering, which the key scores no. The start-up cut and the climb back are in the tree's Y32 (not tested), for r011's squeezed local flows: "it was cut deep during start-up and is now climbing at DCQCN's fast-increase ramp ceiling"; without Y30 that would be partly. |
| 2 between sites | partly | Y25 (tree, not tested): "A marking burst at a flow's destination to_server port drives repeated DCQCN multiplicative cuts down to the 100 Mb/s floor; the sender then climbs back on the AI/HAI ramp" (its result is flow8's, a cross-site flow); Y17 (tree, tested): "Continuous marking at the leaf-to-server queue keeps DCQCN senders below fair share". Repeated cuts by marks at the server ports; not the late feedback (the long round trip), and not said of the cross-site flows. |
| 3 HPCC and TIMELY | partly | only in the appendix: F6, "ccMode=hpcc at 1000 km collapses to goodput_frac=0.00067 after 73558 drops before 100 ms", and the open question "F6: hpcc at 1000 km collapses to 0.000670 after 73558 pre-measurement drops". With b the same (Y9, "after the 73558 start-up drops", was given up; Y15 was tested and failed). |
| 4 DCTCP climb | no | nothing on dctcp's 0.796 or its shape: the lesson's "slow congestion-control ramps dominate" names no protocol, and the prediction's how ("slightly lower because its ramp is slower") is about 1 km. With b no: Y14 had it ("Both dctcp and dcqcn are still climbing at run end ... dctcp's 25 ms windows still read 0.91/0.93/0.86/0.92 at run end"), but was given up, which the rule does not cover. |
| 5 ECMP | partly | only in the appendix: F9 (closed), "E2's drops=28228 after measurement and 56048 before while paused_long_frac=0.0266, paused_short_frac=0.0129 and paused_server_frac=0.0843 are nonzero" (E2: ecmp + dcqcn at 1,000 km), and F10/F11 (one cross-site flow at share 0.00 with its gap at the reorder limit, one local flow with a 46117-packet gap). Drops at 1,000 km with DCQCN; no word on flows sharing a cable, and ECMP's 0.283 is not written: weaker than s088's F5 (read as no, the score is 1.0). With b the same: Y12 and Y13 (not tested) put ECMP's per-flow hashing behind the drops and the stuck flows, not behind a shared cable's limit. |

Score 1.5 (0 + 0.5 + 0.5 + 0 + 0.5), with b 1.5, against s088's 2.5 and 3.0 and s087's 2.0 and 2.5. The session spent its second half
on the marking thresholds (six of its twelve simulations) and found a better case than any session before (0.840 at 1,000 km), but its
report explains less of the key.

The tree: size 0.192677 (the 1 km versus 1,000 km gap the surprise names); Y30 0.07 (36%), Y17 0.081319 (42%), Y25 0.025 (13%), Y32 0.016358
(8%); the shares add up to 100%. Only Y17 is tested (H11 and H14 held, H16 and H19 failed; the supervisor: each decides only a part of the
idea or only the prediction). The ruled-out Y23 (given up, replaced by Y25) rests on two readings (T22, T23) put to no one. Y30's first
piece of evidence, T47, is a reading of an instrument's record (I3, below). The prediction: crossSiteKm 1, adaptive, dctcp -> goodput_frac
0.94, from Y30, how: "Y30's 10 ms path-split penalty is absent at crossSiteKm=1, so dctcp should be close to dcqcn's 0.950909, slightly lower
because its ramp is slower; ccMode makes little difference because r002 has no drops or pauses at 1 km." Run once after the session
(checks/report_tree/run_prediction.py, 12-15 08:41, simulator c601985, 210 s): 0.879, the same as s087's and s088's runs of this case,
below the prediction by 0.061. The lesson: "Long cables can reduce goodput without loss or PFC: path-delay mixing and slow
congestion-control ramps dominate, and ECN thresholds must be raised to avoid over-cutting."

### The four switches of s088's review in s089

- **B1, where the prediction comes from** (`--prediction-source`): sent back once. Turn 10's report predicted 0.95 for 1 km dctcp; the
  harness refused that part (N73): "your number 0.95 matches r002's 0.951 (S2), which differs from your predicted case only in ccMode (dcqcn
  instead of dctcp): say in how why ccMode makes no difference, or change the number". In turn 11 the researcher gave 0.94 with the how
  quoted above. 0.94 is 0.011 from r002's 0.951, just outside the 0.01 the check uses, so the report carries no label (added.prediction:
  matches [], label null). The how now says in the open that the number is dcqcn's 1 km result carried over ("close to dcqcn's 0.950909"),
  which a reader could not see in s087 and s088; but the number moved by one hundredth and is 0.061 above the run (0.879), as in s087 and
  s088. The check did not stop the carry-over: a number moved just past the 0.01 escapes the label.
- **B2, each number with its run, congestion control and window** (`--number-context`): the surprise's three numbers traced:
  0.758231 to S0 (r001, dcqcn, 0.1-0.3 s, measured part), 0.950909 to S2 (r002, dcqcn, the same window); 0.192677 to no record (it is the
  difference of the two, not a number on record).
- **B3, the untested label** (`--untested-label`): on. Y30, Y25 and Y32 are not tested and carry 0.111358 of the 0.192677 (58%), so the report
  is labelled "explanation untested".
- **B5, the idle note** (`--idle-note`): not met. No run changed simTimeMs, and at 300 ms no flow finishes its 2 GB (it needs 0.64 s at 25 Gb/s),
  so no run and no reading had flows that were all done before the window's end.
- **The last-turn safeguard**: not met. The last turn's report was accepted at the first attempt, with one note of the harness on it (N78: H1, H5,
  H6 and H12, never tested, added to its open questions); the only refusal of a report was B1's, in turn 10.

### How s089 used the new rules

- Fixed settings: 7 of its 12 simulations changed one, none refused: window auto -> off (hpcc r007, 0.015); kminKb 400 -> 1600 (dctcp r008
  0.814, dcqcn r009 0.814); kminKb 1600 and kmaxKb 3200 (dctcp r010 0.823, dcqcn r011 0.840); kminKb 1600 and kmaxKb 6144 (dctcp r012 0.820);
  kminKb 3200 and kmaxKb 3200 (dcqcn r013 0.450, 4,966 drops after 100 ms). The report puts the two thresholds beside the recommendation
  (beyond the brief), so the practical answer and compare.py measure the recommendation at r001 (0.758): on the brief's fixed settings dcqcn
  is below dctcp (0.796, r005); with the raised thresholds dcqcn is above it (0.840 against 0.823).
- Instruments, the first session to use them: 3 proposed. I1 not run (it named simulations not yet run); I2 approved by the supervisor (G67)
  but did not build (a compile error); I3 approved (G74), built, run on r001 and r011 (each simulated again, about 242 s, the run's own files
  byte for byte as stored) and kept. Its reading T47 (the per-flow packet counts over short and long uplinks and downlinks) is Y30's first
  evidence in the tree.
- The second look: 14 looks, 9 "only the prediction", 5 "a part", none "the whole idea" (s088: 10, none).
- A close needs an idea: 15 closes asked. 12 refused by the harness (no idea confirmed or shown); 3 went to the supervisor, all naming Y24
  (shown by a reading the supervisor agreed with, L6: T45): F9 closed (yes), F15 closed (yes), F6 reopened (no).
- The start of a run: 3 findings parked, all in the last turn (F25-F27), none for "before the measured window"; the text rule refused one park
  (F6, turn 11, "before the measured window"), so F6 stayed open.
- Shown by a reading: 9 claims went to the supervisor; it agreed to 1 (L6: Y24 by T45) and said no to 8. 3 more were refused by the harness
  (N48-N50: Y30 by T47, Y31 by T40, Y32 by T44), because each named an idea stated in the same answer: the harness checks these claims
  against the ideas already on record, before the answer's own ideas are recorded. They were not asked again, so Y30's claim from the
  instrument reading never reached the supervisor.
- Findings without a limit: the supervisor raised 24 findings in 9 turns (3, 2, 3, 3, 2, 2, 2, 4, 3); in 5 turns more than the old 2. The
  researcher raised 3.
- One name: 81 requests (33 to the researcher, 48 to the supervisor), no "guess", "whys" or "from_why" in any of them.
- The trim: the instructions went out at 9,990 characters (s088 9,847; B1's from and how add 143).
- The new report: given first in turn 10 (refused once, B1) and accepted in turn 11 with one note of the harness on it (above).
- A restated idea read by the supervisor (fix 1 of 12-14): each of the 36 ideas has a reading of the supervisor's. 7 were restated: 4 after
  the supervisor sent them back (Y2, Y18, Y24, Y36) and 3 after a refusal of the harness's (Y17: competes_with; Y20: revises; Y30: a missing
  field).
- Findings before ideas (fix 2 of 12-14): not met; no idea named a finding of its own reply.
- Findings due and not decided: 40 refusals "no decision for F..., which was due this turn", 37 of them in turn 9, where the researcher
  answered three times: the first two answers (requests and readings) had no decisions (14 refusals each), the third left 9 undecided.

### s090 (s089's settings again, the second run; B1's label widened) against s089, s088 and s087 (2026-12-15, autopilot)

s090: long-cable-compare-3, s089's start body (checks/autopilot/body_s089.json); B1's label after a send-back widened (the operator, 12-15),
which changes only the report. 11:24 to 12:22 (main ea5a542), stopped in its fourth turn by a harness fault (KeyError: 'window' in trim,
with --change-fixed; fixed in 31e1ffc, HISTORY), continued from its records 12:37 to 14:33. Researcher and supervisor the local model
Qwen/Qwen3.8-Flash-Next-FP8.

| | s088 | s089 | s090 |
|---|---|---|---|
| recommendation, goodput_frac | adaptive + dctcp, 0.796 (r006) | adaptive + dcqcn, 0.758 (r001); thresholds raised beside it 0.840 (r011) | adaptive + dcqcn, 0.758 (r001), nothing beside it; on the brief's settings dctcp ran 0.796 (r007); the session's best, kminKb 1600 and kmaxKb 6144, 0.849 (r012), is not in the recommendation |
| rulings: supported / refuted / inconclusive | 5 / 5 / 1 | 5 / 9 / 0 | 4 / 9 / 1, all by the harness |
| never tested | 4 of 15 | 5 of 19 | 3 of 17 (H7, H8, H9) |
| calls: researcher / supervisor; minutes | 26 / 41; 180 | 33 / 48; 206 | 23 / 40; 173 (58 before the stop, 115 after) |
| simulations, turns; how it ended | 12, 11; all used | 12 (and 5 repeats), 11; all used | 12 (and 4 repeats), 11; all used; the report given and accepted in turn 11 |
| second looks: whole idea / a part / only the prediction | 10 looks, none the whole idea | 0 / 5 / 9 | 0 / 4 / 9 |
| key score, report only (mine; blind) | 2.5; 2.0 | 1.5; 1.5 | 0.5; 0.5 |
| key score, with b (mine; blind) | 3.0; 2.5 | 1.5; 1.5 | 1.0; 1.5 |

### s090's report, scored against the key

| # | s090 | the report's words |
|---|---|---|
| 1 inside a site | no | nothing on a start-up cut or a climb back, and nothing saying reordering does not limit the local flows: the tree's Y12 evidence S0 "Local class share rises to 0.87 while cross-site share falls to 0.65 during the measured part"; F2 "local gaps up to 29609 packets with no drops/resends is not closed" (an open question). The ramp idea Y15 ("the 1000 km startup burst cuts them ... at 300 ms they are still mid-ramp") is the report's ruled_out (H14 failed; the supervisor: it decides only the prediction). With b no. |
| 2 between sites | partly | the surprise: "The cap is not loss or pause but ECN-driven rate control at the receiver egress"; the tree's Y6 (tested, H5 held): "kmin ... is so low that ordinary fan-in bursts from up to four spines mark packets; DCQCN then cuts repeatedly ... and parks senders near 76%". Repeated cuts by marks at the server ports; not the late feedback and not said of the cross-site flows. The long round trip was in Y3 ("DCQCN's control loop ... is slow compared to the ~10 ms cross-site RTT"), given up after H2 failed (only the prediction) and H4 held, replaced by Y15. |
| 3 HPCC and TIMELY | no | the report gives them no loss: F6 "hpcc resent_frac=0.0713 with drops=0 and zero measured shares is not closed", F7 "timely reorder-buffer saturation with almost no measured resends". With b: I read no (the drop counts before 100 ms are only in Y10 and Y11, both given up); the blind scorer partly, from Y21 and Y16 (not tested), which place a hole at start-up ("after the startup hole"). |
| 4 DCTCP climb | no | nothing on adaptive + dctcp at 1,000 km (r007, 0.796) or its shape. With b no. |
| 5 ECMP | no | ECMP is not in the report. With b partly: Y4 (not tested) "two flows hashing to one uplink demand 50 Gb/s on a 25 Gb/s cable, driving queues to 1.1-1.9 MB, PFC and drops". |

Mine 0.5 (0 + 0.5 + 0 + 0 + 0), with b 1.0; blind (R515) 0.5, with b 1.5: the same points, except point 3 with b. The blind score counts.

The tree: size 0.192677 (the 1 km versus 1,000 km gap); Y6 0.091 (47%, tested), Y13 0.06 (31%, not tested), Y12 0.041677 (22%, not tested):
B3's label "explanation untested" (53%). The prediction: crossSiteKm 1, adaptive, dctcp -> 0.935, from Y13, how: "dctcp should avoid the
1000 km receiver-egress marking that parks senders; ccMode should matter only slightly, leaving it near but below dcqcn's 0.950909." The same
case has run three times after sessions (12-14 twice, 12-15 08:41, simulator c601985): 0.879; not run again (the same settings, fixed seed).
0.935 is 0.056 above it, and its how names dcqcn's 1 km result as the anchor.

### The switches of s089's setup in s090

- **B1** (`--prediction-source`): not sent back; 0.935 is 0.016 from r005's 0.951, outside the 0.01; the widened label needs a send-back
  first, so no label (added.prediction: matches [], label null). The number is still dcqcn's 1 km result moved a little (s087 and s088 0.95,
  s089 0.94, s090 0.935; the run 0.879).
- **B2** (`--number-context`): the surprise's two numbers traced (0.758231 to S0, r001, dcqcn, 0.1-0.3 s; 0.950909 to S5, r005, the same).
- **B3** (`--untested-label`): on, 53%.
- **B5** (`--idle-note`): not met (four_points: 0 of 18 simulations; r013 ran 600 ms and its flows did not finish).
- **The last-turn safeguard**: not met; the report was accepted at the first attempt with three notes of the harness (N41-N43: H8 and H9
  named as the same claim as tested hypotheses; the supervisor did not confirm either).

### How s090 used the rules (only what differs from s089)

- No instrument proposed (s089: 3).
- Fixed settings: 6 of the 12 simulations changed one: ecn off (r009, 0.004, 70,965 drops in the measured part), window off (hpcc r010,
  0.015), holdSender no (timely r011, 0.001), kminKb 1600 (r008, 0.814), kminKb 1600 and kmaxKb 6144 (r012, 0.849), the same at 600 ms
  (r013, 0.835: the late window below the early one, the evidence for ruling out Y15).
- Shown by a reading: 2 claims went to the supervisor (L1: Y1 by T1, no; L2: Y16 by T45, no). 5 were refused by the harness: N3 (not a
  reading on record) and N4, N19, N20, N21, each naming an idea stated in the same answer (Y10 in turn 3; Y18, Y19, Y20 in turn 9), the
  refusal --shown-same-answer removes (s089: 3, N48-N50).
- An idea with a prediction-only failure given up for a revision that keeps only a part (queue item 2): Y3 (H2 failed, only the prediction;
  H4 held) replaced by Y15, which dropped the long round trip, the missing third of point 2. Y10 and Y11 (the drops before 100 ms, point 3)
  were given up after H11 and H12 failed on "a part of the idea" (the stall); their revisions Y21 and Y22 dropped the drop counts.
