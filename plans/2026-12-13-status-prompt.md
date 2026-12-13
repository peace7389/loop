# Where the work stands (2026-12-13, 22:15) and the plan: for a check in Claude chat

Context: the two-hosts / RDMA research harness (github.com/peace7389/loop). A researcher agent and a supervisor agent, both on
the local model Qwen/Qwen3.8-Flash-Next-FP8 (the OpenRouter key has $0 left), run ns-3 simulations of a lossless RDMA fat tree
with 1 km and 1000 km cables (brief long-cable-compare-3, 12 simulations). Each session is scored against a fixed answer key
(5 points). Every new behaviour sits behind a switch; with the switches off, every stored request rebuilds byte for byte.

## 1. What happened today

- s085 (picture, no rival, ideas, what-to-look-for) ended 21:12. Score 2.5 of 5 (2.5 also counting the ideas list, "b"); +0.5
  over s084, inside the noise.
- A + B (more records: per-flow rates, flow and port tables, statistics over flows or ports) merged into main and live 21:23.
  s086 = s085's line + records, started 21:23.
- 21:57: s086 stopped on the operator's order (it ran without the fixed settings opened): 3 turns, 8 simulations, no report,
  not scored.
- Built today on their own branches, not merged yet: test-look (the supervisor's second look), instruments (the researcher's own
  measuring code; its limits on time, memory and output were shown to work on stored states), ideas-lane (the page: one row per
  idea under the board, its standing at each step), four (the four changes below), one-name (not started).

## 2. The four changes (branch four), as of 22:15

1. The supervisor's second look, without rivals: after the harness rules on a test from its rule, the supervisor says whether
   the result decides the whole idea, only the prediction, or only a part (which part). An idea counts as confirmed or failed
   only on "the whole idea"; the ideas list and the report show the answer beside the ruling. Built; its scripted check
   passes on the combined tree (main + ideas lane + four).
2. Change-fixed on for every new session: the form's default is now ticked; the change-fixed scripted check passes on today's
   main; the history row that said "not merged" is corrected (it was merged 12-11 20:47). The budget stays 12 simulations.
3. A direct reading counts as a test (--shown-by-reading): the researcher names a guess and a reading on record
   (shown_by_reading); the supervisor answers yes or no with one sentence in its look after the next reply (no new call); yes:
   the idea stands as "shown by a reading", with the reading's id. In s085, Y3's only hypothesis was given up as "already
   readable from T5", which left Y3 "not tested"; this is the case it is for. Built; its scripted check passes (51 lines,
   with a scripted session on real ns-3 runs: a claim in turn 2 answered yes in that turn's look, the idea listed as shown by
   the reading in turn 3 and in the report).
4. The start of a run is part of the experiment (--run-start): one sentence at the end of the brief's description, read by
   both agents ("What happens before measuring begins is part of the experiment: the start of each run belongs to the
   explanation."); a park whose reason puts a finding before the measured window is refused with a note that says why. Of the
   8 parks on record in s080 to s086, the rule catches only s085's F18 ("before the measured window (measureFromMs=100 ms)").
   Built; its scripted check passes (13 lines, with a session switched on and the same script switched off).

With every switch off, the stored requests of s080 to s086 rebuild byte for byte (s086's last 2 ledger records differ only
because it was stopped in the middle of turn 3).

Instruction length (limit 10,500 characters): the next session's line (no rival, ideas, look-for, records) has 10,373;
change 3's sentence as first written brings it to 10,613, over the limit. I am cutting the sentence to 127 characters or
fewer and moving the rest into the answer format's description of the field, which the limit does not count.

## 3. The plan (the operator's order of 21:55, in this order)

1. Stop s086. Done, 21:57.
2. The ideas lane live: page checks (words, board, polish, lean) are running on the lane alone and on the combined tree;
   then merge into main and restart the page server.
3. A new session on long-cable-compare-3 with picture, ideas, no-rival, look-for, records and change-fixed, plus each of the
   second look, shown-by-reading and run-start whose checks pass by then. Supervisor local, temperature 0.3, budget 12.
4. While it runs, each on its own branch with a scripted check, merged when it passes:
   a. the ideas lane learns the new standings (confirmed or failed by the second look, shown by a reading), so that the page
      and the harness agree during the session;
   b. the new final report: the surprise, the tree of reasons with their shares and evidence, a ruled-out branch, one
      prediction, the lesson; the harness adds how each piece of evidence is known, a check of the sum, the practical answer
      from the runs, an appendix; then s085's report rebuilt in the new form from its ledger;
   c. one name, "idea", for guesses (with --ideas on, renamed where the texts are written; stored records keep "why" and Y ids);
   d. instruments merged, off by default (no model-written code runs until a session turns it on).
5. When the session ends: score it as before; say which fixed settings it changed, how often the second look said "only the
   prediction" or "only a part", which ideas were shown by a reading, and whether a park was refused.

## 4. Where I am unsure (please check)

1. Change 3: I read "a reading decides an idea" as "shows that it holds". A reading that shows a guess wrong is handled as
   now: the researcher gives the guess up. Should a reading also be able to show an idea failed?
2. Change 3: the answer comes in the supervisor's look after a reply, as asked ("a call it already makes"). A claim made in a
   turn without that look (2 of 12 turns in s085) waits for the next one, and a claim in the very last turn may never be
   answered. Acceptable, or should the last turn get its own short call?
3. Change 4: the refusal matches the park's reason against a text pattern. It can miss a paraphrase, or catch a reason that
   mentions the window only in passing. Alternatives: a fixed list of park reasons to choose from, or the supervisor judging
   parks in its look.
4. Change 4: only the description changes; the measures still count from measureFromMs. Is the sentence enough for the
   researcher to read the start of each run (the picture shows the first 100 ms), or should the tools also offer the
   unmeasured start directly?
5. The new report: shares "in the measure's unit" need not add up when reasons interact (the harness only shows the sum, as
   asked); the ruled-out branch needs an idea refuted or given up with evidence; the prediction (one case not yet run) cannot
   be checked inside the session (the operator's confirmation tool could run it afterwards). Is "partly" for a key point
   found only in the appendix right?
6. The instructions are near the 10,500 limit; one name and the new report will add text. Which text should give way, or
   should the limit move?
