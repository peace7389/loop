> Written 12-18 21:12 by a helper from the operator's decisions in plans/autopilot.md (rounds design, attention guards A1-A7, answers 1-8 with
> the accepted adjustments and changes); REVIEWED by Claude Code 12-19 (§6); the operator DECIDED D1-D6 on 12-19 (§7, verbatim, applied
> in place); the "same" tolerance is measured by seed runs whose rule was fixed and committed before they ran (§8). Nothing else is built.
> 12-20: rule (a) for lost reports (§4, decided); removals after the replay of the 13 closes, five proposals NOT DECIDED (§9).
> 12-29: the professor's rule on when a session stops, written in as NOT YET DECIDED (§10).
> Marks: **[Dn]** = a part first proposed beyond the operator's earlier decisions, decided as Dn on 12-19.

# The rounds mode: plan (2026-12-18)

Design only. Nothing is built before the bundle is judged and the model comparison is done (the operator's order of work, C1-C3).
Sources: the rounds design (12-18 ~20:05, items 1-7), the attention guards A1-A7, B1, the answers 1-8 (~20:25), the final changes (~20:40)
and the adjustments accepted unchanged; plans/2026-12-18-review-s101-s116.md; the bundle's code (fda9b6f4); the stored sessions.
"Today" means the 18 baseline sessions of the kept setup (s088 ... s116). Every number was computed from stored files (scripts: §5).

## 1. The design, as decided (the parts marked [Dn] were decided on 12-19, §7)

### 1.1 Rounds (items 1, 2)
- A session is R = 6 rounds (D6), then one report turn. In turn k the researcher designs round k; the harness runs its new
  simulations all at once at lower priority (nice 10); the supervisor's single call reviews them; turn k+1 shows the rows and the review.
- At most 16 new simulations a round. Measured here: a 300 ms run takes 1 core and about 1 GB; 16 at once take 223-240 s each, as one alone.
- The model chooses every simulation: no harness grid, no baseline run (today's X0 off; the setup's `baseline: true` is refused with
  --rounds), nothing run in the background. A run equal to an earlier one is not run again; its row is shown again at no cost. A turn whose
  answer has no question runs nothing and still uses a round. A probe (a listening re-run, level 2) counts against the round's 16.

### 1.2 Questions (item 3, answer 6, adjustment 4)
- **[D1]** The answer part `questions` replaces today's hypotheses, tests and experiments. Each question: `q` (one sentence), `idea` (the Y id it
  tests, or null), `facts` (the F ids it works on), `base` (the comparison run: a run id or `defaults`), `vary` (each setting to change and
  its values; each combination is one run, with the base's other settings), `measure` (D1: the share its direction is about:
  goodput_frac, the default, local_frac, cross_site_frac or slowest_flow_frac), `expect` (up, down or same).
- Example: `{"base": "r001", "vary": {"ccMode": ["dctcp", "hpcc", "timely"]}, "expect": "down"}` is three runs. A fixed setting may be
  varied under --change-fixed's rules, with its reason.
- No run is on record before round 1, so `base: "defaults"` is allowed in any round: if the brief's defaults have not run yet, that run is
  added to the round (it counts in the 16) and its own row has no change column.
- The direction is about the question's `measure` (D1, which replaces "always the task's measure" in adjustment 4; goodput_frac, the
  task's measure in both briefs, when none is named). The operator's reason: in s116, dctcp against r001 moves local down (0.784 -> 0.771)
  and cross-site up (0.733 -> 0.821) while the total rises (0.758 -> 0.796). up = above the base by more than the tolerance, down = below
  it by more than the tolerance, same = within it. The tolerance is per brief, per measure and per routing, measured by the seed runs of
  §8 (0.01 only until they are done); a comparison uses the larger of its two runs' tolerances. The harness reads each run's direction. A question passes when every run went as expected, fails
  when none did, and is mixed otherwise. No decision rules, pass marks or harness rulings.
- Checks before running are mechanical only: settings valid, base on record or `defaults`, at most 16 new runs in all. A faulty part is refused with a
  note, and the turn's second attempt can fix it, as today.

### 1.3 Order and flags (A1, answers 5 and 6, change "your 2")
- Each question gets one line: its base's values, its expectation, how many runs went against it. Rows against their expectation come
  first, marked `!`, the largest change against the base first (on the question's measure); then the others, largest change first. A run
  in two questions shows under each.
- Every row against its expectation is a flagged row: a candidate fact (answer 5). At most 3 flagged rows a round go to the supervisor with
  their detail (waiting ones first, then by size of change); the rest wait in order and are never discarded (change "your 2"). A waiting row
  whose run a fact already cites stays in the queue and is sent with that fact's id beside it, so the supervisor can answer "no, F3 has it".
  The call after the last round rules on every flagged row still waiting (rows only; detail for the first 3): no row ends unruled.
  A counter that went from zero shows in "unusual" but does not flag its row (against r001 that would flag 129 of the 216 runs, not "a few").
- The rows of earlier rounds stay in a compact table, one row each, so any run can serve as a base.

### 1.4 Details on request (item 5)
- Level 1, a new tool `detail(run)`: per flow (kind, share of its ideal, delivered, done at, largest gap against reorderPkts) and per kind
  of port (pauses, time paused, drops, headroom given and needed), with the picture's longest queues before and after measuring; read from
  the run's own files (summary.json, flows.csv, ports.csv). About 2,500-3,500 characters.
- Level 2: its series over time (the tool series: goodput every 25 ms from 0 ms and the other columns; probe: a listening re-run, as today; measure) or an
  instrument (under the operator's limits, with its own review before any code runs).
- Up to 6 requests a turn; a reply with only requests gets its answers at once and another call, at most twice a turn (LOOKS, CONTINUES).

### 1.5 The supervisor's single call (item 6, A4, answers 1, 3 and 5, change "your 5")
- One call a round (adjustment 7), **[D4]** when its simulations end and before the next turn's message. It is shown: the round's questions with their rows and
  bases; the reply that designed the round (new facts, ideas, reading claims, removal proposals); the flagged rows sent this round, each with
  its level-1 detail and its base's; every removal question; the facts list (open, parked, waiting) and the ideas list.
- It answers in one JSON object:
  1. each question: `shows` (one sentence) and, when it names an idea, `decides`: the whole idea, a part (which), or only the expectation
     (today's test_look, per question). An idea is confirmed or failed only when a question decides the whole of it (today's rule);
  2. each reading claim: agree, yes or no (shown_by_reading, as today);
  3. each flagged row: a fact, yes or no; on yes, its text (what is unexplained, with numbers) and its name;
  4. each removal: yes or no with one sentence, to a concrete question the harness writes, e.g. "Does the result of Q7 (r031, r032: ...)
     explain F3 (...)?";
  5. new facts it sees that nothing on record explains (they queue after the researcher's, §1.6);
  6. `reopen`: one parked fact or none; never one the cap parked, and a given fact once at most;
  7. **[D2]** each new idea of the reply: today's gate 0 (ground_of: do the records it cites show what it starts from; is it an earlier
     idea said again, then joined to it), in this same call. The round has already run, so a defect is kept as a note on the idea in the ideas
     list, not a refusal; a repeat is joined as today. The helper's draft dropped gate 0; kept (D2), without a call of its own.
- A removal is proposed by: a passed question that names the fact; a reading claim the supervisor agrees with that names it; a confirmed
  idea (its facts go only where the supervisor names them); the researcher's own `remove` (id, refs, reason; also "same as F2"). Only a yes
  removes.

### 1.6 Facts (A2, A3, answers 1, 2, 7 and 8, change "your 2", adjustments 1 and 3)
- A fact is today's finding: the same `finding` records and F ids, with about, text and name as today. States: open (on the list), parked
  (off the list, still owed in the report), removed (proposed, and the supervisor said yes).
- Either agent adds facts. Facts enter when a turn's message is built, at most 3: the researcher's from its last reply (in its order), then
  the supervisor's yes on flagged rows, then its other new facts; the rest wait in that order. A fact gets its F id when written, so
  references stay stable; a waiting fact is not open and does not count against the cap. At the report turn every waiting fact enters, parked
  (so it is owed in the report: "not discarded", change "your 2"). Consequence: the inflow limit delays facts but does not shorten the
  report's list; only removals do.
- At most 8 open. The researcher should park one when its new fact would make 9; otherwise the harness parks the oldest open fact that no
  question of the latest round names ("parked by the cap"). If every open fact is named, the new fact waits.
- The researcher parks alone (id, reason). No decision is ever due; the cap supplies the pressure. A re-open counts as a new fact (inflow
  and cap). The supervisor re-opens at most one a round; only the researcher re-opens a fact the cap parked, with the reply's `reopen`
  (ids; the draft gave the researcher no way to re-open, so a fact parked by the cap could never come back).
- The list stands at the end of every turn's message: open facts in full (about 250 characters each), then one line each for parked (ids
  and names), waiting (how many) and removed (ids and what removed them).

### 1.7 The report (A5, answer 4, adjustment 9)
- Today's form (--report-tree). Each line names the F ids it accounts for (a list is allowed): a tree reason (`facts`) explains them; a line
  of open_questions lists them as unexplained. Every open or parked fact must be accounted for at least once; only a missing fact is
  sent back (a fact named twice is not a fault). A fact named both by a reason and by a line of open_questions counts as unexplained.
- The harness sends the report back once, naming the facts it leaves out (the turn's second attempt). Any still missing are added to
  open_questions as today, marked "added by the harness". The measure counts only what the researcher wrote.
- The last-turn safeguard holds (LAST_REPORT, LAST_TRY): a refused report is asked for once more and the second attempt's report is kept,
  with a note. The send-back uses that same second attempt, so it never costs a turn or the report.
- The last round (item 7): the answer that designs round R names `main_reasons`, the two to four ideas the report will rest on. Each question
  of round R must name one of them, or it is refused. A tree reason not among them is labelled "not tested in the last round" (no refusal).

### 1.8 A session, in order
Turn k (1 ... R): the message (from turn 2: round k-1's rows and review, earlier rows, ideas, readings, the facts list last) -> the reply
(facts, parks, re-opens, removals, claims, requests answered within the turn, round k's questions) -> round k runs -> the call on round k. Then the
report turn: the same message after round R -> the report (sent back once if facts are missing).

### 1.9 One list, not two (A7): what each part of today's harness becomes

| today | in the rounds mode |
|---|---|
| findings (type finding, F ids, record_findings, --findings-first) | kept as facts: same records and ids, recorded before the answer's ideas |
| states open, working, parked, closed, same_as | open, parked, removed (working -> open; closed and same_as -> removed) |
| decisions work/park/close/same_as, due every PARK_TURNS (s101-s116: 1,139 of 1,194 decisions "work"; "no decision ... due" refused 140 times) | gone: park (alone), remove (a proposal and the supervisor's yes), reopen; a question's `facts` replaces "work" |
| findings_block at the top of each turn; findings_for_supervisor; --untested-list | the facts list at the end of each turn, and the same list in the single call |
| the per-run look after each reply (8.2 calls a session; the supervisor raised 79% of all findings) | the single call: flagged rows ruled fact or not, and its own new facts, through the inflow |
| --findings-all (the look raises all it sees, most important first) | the inflow queue, its order kept |
| park review (--run-start's PARK_ASK, the "before the window" refusal) | gone, as answer 1 (the researcher parks alone) implies: a parked fact stays owed in the report; --run-start keeps its sentence. This guard was aimed at the drops before 100 ms (§4c) |
| close rules (--close-by-idea, CLOSE_ASK) and --close-part | removal proposals with a yes or no; a passed question naming a fact is --close-part's case |
| test_look (one call per ruling; 11.5 a session) | `decides` in each question's review |
| --keep-open | kept: an idea whose failed questions decided only the expectation stays open beside its revision (today it needs --test-look, which --rounds refuses: the build lets it act on a question's `decides`, §5) |
| hypotheses, decision rules, measurements, checks, rulings, the design review and its repairs, same-claim pairs, --prediction-source | **[D1]** replaced by questions and their mechanical direction on the question's measure |
| the idea gate (ground) and its restatement, --ground-restated | **[D2]** gate 0 kept inside the single call (§1.5 item 7): a defect as a note, a repeat joined; --ground-restated off |
| FINDING_HOLDS (a report held for findings never looked at) | the one send-back naming the missing facts |
| findings_in_report (missing ones added, marked) | kept, after the send-back |
| untested_in_report (hypotheses never tested) | gone; --untested-label still labels a tree resting on untested ideas |
| --shown-by-reading, --shown-same-answer | kept; a claim may name facts, and an agreed claim proposes their removal |
| --picture | its numbers feed detail and level 2; the per-run picture leaves the message (the row replaces it) |
| --look-for paragraph (the operator's words of 12-13) | **[D3]** kept, the operator's words, with only its last sentence changed to "Ask for a run's series over time, not one number." (in the rounds mode "row" means a run's one-line result; the instructions call the tool series) |
| --evidence-checks | a Q id in beyond_brief's evidence is read as its question's runs |
| --not-yet-run, --report-lines, --run-labels, --gap-limit, --change-fixed, --records, --instruments, --idle-note, --number-context, --report-tree, --trim, --one-name, --ideas, --no-rival | kept |
| budget: 12 simulations, 4 an experiment, FREE_TURNS 2, then the report | R rounds of at most 16, then the report turn |

### 1.10 The instructions (limit 10,500; 9,959 with the bundle on)
Written by replacing whole blocks of the instructions as sent (s116's switches plus the bundle's eight), each block found once:

| block | today | rounds |
|---|---|---|
| FINDINGS and decisions -> FACTS | 1,715 | 1,170 |
| items 4-6: hypotheses, drop, experiment, measurements, decision rules -> questions, drop, main_reasons, rows | 3,199 | 1,016 |
| the supervisor's gates and rulings -> the single call | 919 | 455 |
| look-for paragraph ([D3]: kept, last sentence changed) | 347 | about 360 |
| budget line -> rounds line | 156 | 109 |
| open_questions, reasons, observations, shown_by_reading, requests (small edits) | 453 | 483 |
| all of the instructions | 9,959 | 6,403 in the draft; with look-for kept, `reopen` and `measure` about 7,000 (3,500 below the limit) |

The facts text as proposed (1,170 characters; about 1,250 with `reopen`), replacing today's findings and decisions text (answer 8):
> FACTS. A fact is one measured result that nothing on record explains yet. The list at the end of every turn shows the open facts (at most 8)
> and names the parked ones. - facts: each new one, once: about (the ids of the records it rests on), text (one sentence with its numbers) and
> name (at most 5 words). The harness numbers them F1, F2, ... The supervisor adds facts too. At most 3 new facts enter in a turn; the others
> wait, in order, for the next. - park: facts you set aside for now (id, reason). A parked fact is still owed in the report. When a new fact
> would make more than 8 open, park one; if you do not, the harness parks the oldest open fact that no question of the latest round names.
> - reopen: parked facts to put back on the list (ids); each counts as a new fact.
> - remove: id, refs (what explains it: a question that passed, a reading, a confirmed idea) and reason. The supervisor answers yes or no;
> only a yes removes it. A passed question that names a fact, a reading the supervisor agrees with, and a confirmed idea propose removal by
> themselves. - In the report, account for every open or parked fact: in a reason of the tree that explains it, or in a line of
> open_questions that leaves it unexplained, each naming its F ids.

Left for the build: two "hypothesis" and two "ledger" remain in kept sentences; a word check like PLAIN_WORDS keeps them out.

## 2. The result row (item 4)

Columns, separated by `|`; one legend line a message explains them:
1. `!` when the run went against its question's expectation; 2. run id, question id, expectation; 3. the settings whose values differ from
the base (knobs and fixed settings alike; `as r001` for a repeat); 4. goodput_frac and its change against the base; 5. local_frac,
cross_site_frac, slowest_flow_frac, the question's own measure with its change in brackets when it is one of these (D1; for example
`0.771 0.821(+0.088) 0.711`), so rows stay near 100 characters; 6. the shape, one word; 7. unusual. Numbers: 3 decimals (trailing zeros dropped); below 0.01, 4
decimals; whole numbers and values from 100 up without decimals.

**Unusual, the mechanical rule.** Candidates: the brief's outputs not already in the row (rdma.outputs without goodput_gbps, ideal_gbps
and the four shares: drops, resent, the three paused shares, reorder, gap_local, gap_cross), plus early_drops, the series' running drop
count at measureFromMs (the measured drops output leaves those out). First, each counter that is 0 in the base and not 0 here, in a fixed
order (early_drops, drops, resent, paused_long, paused_short, paused_server), as `name 0→value`. Then every other candidate that changed by
a factor of 2 or more either way (values below 1 packet, or 0.001 for shares, are raised to that floor), the largest factor first, as `name
base→value`. Items are shown while the column stays within 50 characters (at least one), then `+N` for the rest; detail shows all. No list
of known problems and no key is used; the rule was fixed before the rows below were computed.
Checked in review (12-19): the candidates other than early_drops are exactly the run's own outputs (metrics.json's keys) that the row does
not already show. early_drops is not taken from the key: it is the number today's picture prints for every run ("packets dropped: N before
100 ms, M after", harness/picture.py, on in all 18 baseline sessions), and the operator's look-for of 12-13 asks "did any happen before
measuring began?". The row keeps what the baseline's messages showed; it shows it more prominently when it jumps from zero (§4c).

**Shape, the mechanical rule.** The run's goodput series (series.csv, 1 ms rows) averaged over 25 ms steps (the picture's), over the
measured part only, as a share of ideal_gbps. q = a quarter of the steps (at least one); a = mean of the first q, b = mean of the last q.
collapsed if b < 0.1; else climbing if b - a >= 0.1; else falling if a - b >= 0.1; else steady. Over the 234 stored runs of the 18
sessions: steady 126, climbing 55, collapsed 52, falling 1.

**Three stored runs of s116**, each against s116's default at 1,000 km, r001 (0.758 | 0.784 0.733 0.631 | steady), with questions as a
researcher might pose them: Q1 "does the long cable cost goodput?" (base r001, vary crossSiteKm [1], expect up); Q2 "does another rate
control beat dcqcn at 1,000 km?" (base r001, vary ccMode [dctcp, hpcc, timely], expect down). In the order shown:

| run | row | characters |
|---|---|---|
| DCTCP (against: flagged, first) | `! r006 Q2 down\|ccMode dctcp\|0.796 +0.038\|0.771 0.821 0.711\|climbing\|gap_cross 98→201` | 84 |
| HPCC collapse | `r004 Q2 down\|ccMode hpcc\|0.0007 -0.758\|0.0004 0.0010 0.0001\|collapsed\|early_drops 0→73558, resent 0→0.071, +3` | 109 |
| healthy (1 km) | `r002 Q1 up\|crossSiteKm 1\|0.951 +0.193\|0.954 0.948 0.933\|steady\|gap_local 29609→146, reorder 29609→159` | 101 |

(`\|` is a table escape; the row has a plain `|`.) r004's `+3`: gap_cross 98→31285, reorder and gap_local 29609→62505. r006's goodput
share went from 0.60 in its first quarter to 0.89 in its last. Over all 216 non-default runs of the 18 sessions against their r001: mean
104 characters, median 109, 90% within 128, longest 160.

## 3. Estimates

Today (session.json, ledger times, calls.jsonl durations and token counts only):
- a session: 10,564 s on average (2.9 h; 1.9-3.9 h), 11.1 turns, 13 simulations (the baseline and 12 chosen). Simulations 2,094 s; model
  calls 8,579 s: the researcher 3,664 s (24.1 calls), the supervisor 4,915 s (38.2 calls; 57% of model time).
- the researcher's reply: 198 s (90% within 240 s), 1.40 replies a turn, about 80 tokens written a second; size matters little (166 s under
  30k tokens, 220 s over 80k). The supervisor's batched review: 182 s; its look: 206 s (90% within 242 s). Simulations: 300 ms runs 178 s
  (dcqcn adaptive 233 s, longest 403 s); 600 ms 537 s; 1,000 ms 607 s (up to 746 s); 20 of 234 runs were longer than 300 ms.

**Session length.** r = 1.40 x 198 = 277 s a design turn, g = a round's longest run, s = 206 s the single call (as a look), report turn
2 x 198 = 396 s (a reply and one send-back). T = R (r + g + s) + 396.
- R = 6, all runs 300 ms (g = 228): 6 x 711 + 396 = 4,662 s = 78 min. If the call writes as much as 1.5 looks (s = 300): 87 min.
- R = 6, a 600 ms run in every round (g = 540): 6 x 1,023 + 396 = 6,534 s = 109 min. R = 8 (g = 228): 6,084 s = 101 min.
- So 1.3-1.8 h a session instead of 2.9 h, up to 96 simulations instead of 13, about 16 model calls instead of 62. The five baseline runs
  with a hold-out every third (about 7 sessions) take about 9-13 h instead of about 20 h.

**The longest message**: the report turn of R = 6 (96 rows). Today = each session's largest researcher request, mean of the 18 (sizes by
the harness's own headings; readings recomputed with its reading_forms from the ledger):

| part | today (characters) | rounds (estimate) |
|---|---|---|
| instructions | 9,847 | 6,400 |
| brief, settings, fixed settings | 35,770 | 36,000 |
| findings list / facts list | 6,213 | 3,200 (8 open x 250, other lines 1,200) |
| ideas | 11,914 | 12,000 |
| budget, tolerance, tool results, new ids, notes | 1,257 | 1,000 |
| readings as shown (in full up to 40,000, then older long ones cut) | 39,790 (31,109-51,851; 60 readings) | 40,000 (same rule) |
| other ledger records (13 pictures, hypotheses, rulings, reviews, decisions, observations) | 117,354 | gone |
| round R: legend, 6 question lines, 16 rows | - | 3,500 |
| earlier rounds: 80 rows, 30 question lines | - | 12,900 |
| the review of round R, notes | - | 6,000 |
| total | 222,146 = 81,480 tokens (largest of all: 105,784) | about 121,000 = 39,000-44,000 tokens |

Tokens: today's largest requests run 2.73 characters a token, first turns 3.10; the range uses both. The 16 rows alone are about 1,700
characters (600 tokens); 96 pictures would be about 136,000. The single call: the brief and settings (36,000), round R (3,500), the reply
(5,000), three flagged runs' details with their bases' (18,000), removal questions (2,000), facts and ideas (15,000): about 80,000
characters, about 38,000 tokens at the review's 2.12 a token. Today's batched review: 66,765 (32,298 tokens) on average, 121,004 (71,202)
at most; the context is 131,072.

**Decided (D6):** 6 rounds of at most 16 new simulations (at most 96 a session): five open rounds and one to test the main reasons. About 1.3-1.8 h
a session; the inflow (3 facts a turn) still admits 18 facts in 6 turns, near today's 20.8 raised; the earlier rows stay under 13,000
characters. 8 rounds would add about 24 min a session.

## 4. Measures for the rounds baseline

**The judge stays decision 1 (D5, the operator 12-19):** the blind score with the ideas list (same key, same scorer prompt) and the direct
counts below. "Explained" counts what a report claims, right or wrong, so (a), (b) and (d) describe the sessions; they do not judge the
rounds mode.

**Lost reports (rule (a), the operator 12-20, "in every case"):** a session without a report is left out of every mean and every
per-report count; every mean is shown with its count of lost reports beside it; a lost run is made up with one more session of its
brief, so a judgement has its planned number of reports. Session counts (turns, simulations, blank runs) keep every session.

**(a) A6, a description: the share of facts open or parked at the end that the researcher's own report lines account for.** The operator's first check:
do the 18 reports name F ids in the researcher's own lines? Yes, in open_questions: they name 339 of the 359 findings open, working or
parked at the end (94.4%; per session 83-100%, mean 94.9%); the harness added the other 20. No tree reason names an F id in any of the 18;
the surprise lines name 21. So the F-id count is a fair baseline for "listed as unexplained", but not for "explained": reasons cite records
(E, S, T ids). Counted both ways:
- by F id: accounted 339/359 = 94.4%; explained 21/359 = 5.8% (all through the surprise).
- by matching: a finding counts when an own line names its F id or cites one of its records (its about ids, each S id's run, and for an E id
  of a one-simulation experiment that S id and run). Accounted 349/359 = 97.2% (per session 87-100%, mean 97.5%); explained by the tree or
  the surprise 155/359 = 43.2% (per session 9-71%; the tree alone 147 = 40.9%). The match is loose: a line citing the default run matches
  every finding resting only on it. Stricter (review, 12-19; checks/rounds_plan/strict.py): with the default run (r001, its S ids, and the
  experiment and evidence ids that hold only it) left out of the keys, accounted 348/359 = 96.9%, explained 118/359 = 32.9%.
- "Accounted" has little room (94% today) and serves as a guard. "Explained" can move: count it in the rounds baseline by F id (the new
  form) and by the same two matching rules (loose 43.2%, strict 32.9% today), so a gain cannot come from the format alone. All three
  counts are reported as descriptions (D5).
- Added (D5): facts explained by a reason that a last-round question tested and that passed: a fact named by F id by a tree reason
  whose idea every last-round question naming it passed (at least one such question). Rounds sessions only: today's have no last round,
  so it has no baseline. Beside it: how many of those passes the supervisor ruled decide the whole idea or a part.

**(b) Facts raised per session.** Today 20.8 (sd 4.1, 13-28): 16.5 by the supervisor (79%), 4.3 by the researcher. In the rounds baseline,
count every fact recorded (entered or still waiting; all enter by the report turn), by source, and the flagged rows (sent, ruled a fact,
still waiting). The inflow delays facts but drops none; a call gets at most 3 flagged rows with their detail a round, and the call after the last round rules on all rows still waiting. A fall
below about 13 a session (today's mean minus two sd) means the single call misses things.

| session | raised (sup/res) | open or parked at end | own lines, by F id | by matching | explained, by matching |
|---|---|---|---|---|---|
| s088 | 24 (18/6) | 23 | 20 | 20 | 7 |
| s092 | 22 (18/4) | 19 | 17 | 18 | 10 |
| s093 | 19 (15/4) | 16 | 16 | 16 | 7 |
| s095 | 16 (14/2) | 15 | 14 | 15 | 10 |
| s096 | 26 (20/6) | 24 | 20 | 23 | 16 |
| s098 | 21 (20/1) | 21 | 21 | 21 | 9 |
| s099 | 27 (20/7) | 27 | 26 | 26 | 9 |
| s101 | 13 (10/3) | 13 | 13 | 13 | 6 |
| s102 | 28 (24/4) | 28 | 24 | 26 | 13 |
| s104 | 15 (6/9) | 14 | 14 | 14 | 10 |
| s105 | 17 (13/4) | 17 | 17 | 17 | 7 |
| s107 | 23 (18/5) | 22 | 22 | 22 | 2 |
| s108 | 24 (23/1) | 24 | 24 | 24 | 9 |
| s110 | 19 (15/4) | 18 | 16 | 17 | 3 |
| s111 | 18 (14/4) | 18 | 18 | 18 | 6 |
| s113 | 21 (18/3) | 21 | 21 | 21 | 11 |
| s114 | 22 (16/6) | 19 | 16 | 18 | 9 |
| s116 | 20 (15/5) | 20 | 20 | 20 | 11 |
| all | 375 (297/78) | 359 | 339 | 349 | 155 |

**(c) The briefs.** long-cable-compare-4 and long-cable-length-2 (lossless only while headroom lasts, capped at 1,024 KB a port; a packet
that arrives when it is full is dropped) start together with the rounds mode. Three changes bear on the drops before 100 ms at once: the
corrected sentence; the row, which puts a jump of early_drops from zero in its "unusual" column (today's picture printed the same number
for every run, less prominently); and the end of --run-start's park review (answer 1), which refused parking a finding because it lies
before measuring. So a change in "reports naming the drops" cannot be credited to the rounds mode alone (the operator, change "your 10"),
nor to any one of the three.

**(d) Each job of the single call against today's rate** (the 18 baseline sessions; record types named so they can be recounted):
- ideas noted or joined: today 40 objections in 506 ideas read at gate 0 (`review` records with `gate` "ground": `decision` sent_back 33
  and contested 7, of 506) and 41 ideas joined (`note` records with a `joined` field, all by the supervisor's ruling). The supervisor
  ruled 72 ideas repeats (`review`, `gate` "ground", `defect` "repeats"); 31 of them stood as ideas of their own, because the harness
  joins only to an idea still standing (joined_to in loop.py). So 40 + 41 = 81 of 506 today.
- reading claims agreed: 14 of 93 (`review` records with a `reading` field, `answer` yes).
- questions ruled the whole idea, a part, or only the expectation: today's looks after a test, 0, 72 and 135 of 207 (`review` records with a
  `decides` field: part 72, prediction 135).
- flagged rows ruled facts: no equivalent today; the supervisor's look after each run raised 297 findings (16.5 a session).
- removals granted: 16 of 375 findings: 8 closed (11 closes proposed by the researcher, 3 refused and reopened by the harness) and 8
  merged ("same as"); `decision` records, `action` close, same_as, reopen.

**Also count** the direct counts of decision 1 (autopilot.md, baseline list): reports naming the drops before 100 ms (12 of 18), reports
explaining ECMP (8 of 18; a full yes 0), predictions equal to another run's number (11 of 18), sessions that ran ECMP and DCTCP at 1 km
(0 and 0 of 18), findings closed (12 of 585), instruments that gave data (1 of 8); also facts removed and flagged rows ruled facts, per
session. "Tests failed only on their pass mark" no longer applies (questions have no pass marks).

## 5. What the build needs

- **Switch** `--rounds on|off` in loop.py, default off, recorded in session.json's flags. Needs the arm supervised, an RDMA brief, --ideas,
  --no-rival and --report-tree. Refuses at start --test-look, --close-by-idea, --close-part, --findings-all, --untested-list,
  --prediction-source, --ground-restated and `baseline: true`, so a session's flags never name what does not happen. --look-for stays
  (D3); with --rounds, LOOK_FOR_TEXT's last sentence reads "Ask for a run's series over time, not one number." --keep-open's start check ("needs --test-look on") must accept --rounds instead: with --rounds it acts on a question's
  `decides`; without this the rounds setup (which keeps --keep-open) cannot start. Constants: ROUNDS 6, ROUND_SIZE 16,
  FACTS_OPEN 8, FACTS_IN 3, FLAGS_IN 3, the tolerance table of §8 (per brief, measure and routing; 0.01 before it), UNUSUAL_ROOM 50, the shape's 25 ms and 0.1, nice 10. The brief's limits (12 and 4) give
  way to the rounds; the budget line says so.
- **Files.** harness/rows.py (new: row, shape, unusual, legend; pure functions of a run's files). loop.py: the answer format (questions,
  facts, park, reopen, remove, main_reasons; a base of `defaults` run in the round when not on record), sort_out for questions, a round as one experiment record, records `question` (Q ids), the facts' states
  and inflow on the `finding` records, the turn message (rows, facts list last), the single call (request, schema, taking its answers),
  ideas' standing from question reviews, the report's send-back, the instruction blocks. tools.py: `detail`, and nice for a round's runs in
  run_many. rdma.py: detail in tools_told.
- **Plumbing**, as for every switch: control.py field `rounds`, the runner's SWITCHES and check_body, common.FLAG_SWITCH, a box on the New
  session page, and the session page for questions, rows and facts (one place per destination, hover boxes).
- **Briefs and filing.** runner.py and file_session.py: MAIN, HOLDOUT = long-cable-compare-4, long-cable-length-2 from the rounds baseline
  on; build_blind.py and file_session.py choose the hold-out and the scorer key by brief id (compare-4: the same key; length-2: its own, as
  the operator decided ~20:25). The keys (the operator 12-19): copy checks/keys/long-cable-compare-3.json and its folder
  checks/keys/long-cable-compare-3/ to long-cable-compare-4(.json, /), and long-cable-length.json and its folder to long-cable-length-2,
  unchanged and without opening them (cp -r). The blind scorer's KEY.md and KEY_length.md are not copied: the filer picks them by brief id.
  The tolerances of §8 hold for compare-4 and length-2 too (same networks, same settings).
- **The trial** (the operator 12-19): the first live rounds session is a trial, on the main brief, and the runner pauses after it. It counts
  in the baseline only if it ends cleanly (the runner's rule: a report given, no harness or model-server error) and nothing a session runs
  changes after it (the harness, the briefs, the instructions, the setup; changes to the page, the filer or the checks do not count).
- **Checks on stored sessions** (checks/after_rounds/, like checks/after_s089/test_keep_open.py and checks/after_s116/test_close_part.py):
  off = byte-for-byte texts and reports for s101-s116; the three rows above exactly; the shape counts (126/55/52/1) and row lengths over
  the 234 runs; the facts rules on built ledgers (cap and auto-park skipping named facts, inflow order, one re-open a round, never a
  cap-parked one, removal only on a yes, waiting facts parked at the report turn, the researcher's reopen, every waiting flagged row ruled
  in the last call, round 1 with base `defaults`); --keep-open on with --rounds; the send-back, then the marked additions; instructions
  within 10,500 with the whole rounds setup on; the single call's size against the context; §4's counts reproduced by a committed script
  (committed 12-19 in checks/rounds_plan/: fids.py, match.py, strict.py; rows.py; timing.py, steps.py; parts.py, readings_shown.py;
  rounds_text.py with instructions_bundle.txt and instructions_rounds_draft.txt; run with python3 -I; they print counts and sizes only).
- **Crash replay with the switch on.** Stored answers are in today's form, so checks/after_s116/crash_replay.py cannot drive it: a scripted
  replay instead, with rounds answers built from real stored runs (two main-brief sessions such as s116, two hold-out such as s112, which
  has instruments), simulations served from the stored runs, scripted supervisor answers; six rounds and the report, every switch of the
  rounds setup on, no error, the report kept. The four-session replay must still pass with the switch off.

## 6. Review (Claude Code, 12-19)

**Checked**: §1-§5 against the rounds design (items 1-7), A1-A7, B1, the answers 1-8, the changes of ~20:40 and the accepted adjustments
(1, 3, 4, 6, 9), and against the code the plan relies on (loop.py's start checks, picture.py, both briefs, a run's metrics.json); the
baseline's matching count recomputed. In line with the decisions: rounds of at most 16 at lower priority; the model chooses every run; the
vary form; one mechanical row per run; two detail levels; the supervisor reviews each question in one call; the last round for the main
reasons; facts = today's findings with their F ids in three states; parking alone; one re-open by the supervisor; no decision due; the cap
of 8 with auto-park skipping named facts; the inflow of 3 with the rest waiting; the four removal proposals; the one send-back, then marked
additions; F ids on report lines (lists allowed); A6 on the researcher's own lines; facts raised against 20.8; the F-id check (§4a); the
brief confound (§4c).

**Corrected in place** (faults of the draft):
1. --keep-open could not start: it needs --test-look, which --rounds refuses. §5 now has its start check accept --rounds.
2. The researcher had no way to re-open, so a fact parked by the cap could never come back: `reopen` in the reply and the facts text.
3. Round 1 had no valid base ("base on record", and no baseline run): `defaults` is allowed and runs in the round, inside the 16.
4. Flagged rows still waiting at the end were never ruled, and a rule dropped waiting rows that a fact cited: now no row leaves the queue,
   rows a fact cites go with that fact's id, and the call after the last round rules on every row still waiting. How many rows get
   flagged is unknown until a session runs: count them per round (§4b); if the queue keeps growing, the limit of 3 needs another look.
5. "Account for every fact once" could have refused a report for naming a fact twice: at least once; only a missing fact is sent back.
6. "Explained" by matching was inflated by the default run: strict count added (§4a): 32.9%, against 43.2% loose and 5.8% by F id.
7. early_drops: its source is stated (today's picture prints it for every run; the operator's look-for asks for it), so it is not taken
   from the key; §4c now names all three changes that bear on the drops before 100 ms.
8. A probe counts in the round's 16; the setup's `baseline: true` is refused with --rounds.
9. The scripts behind every number were only in the scratchpad (lost on a reboot): committed in checks/rounds_plan/.

The draft's open questions 2, 6, 8 and 9 follow from decisions already taken and are now in the design: 2 from adjustment 4, now D1 (an
idea about one group of flows is tested on its share, local_frac, cross_site_frac or slowest_flow_frac; one about reordering or drops
through a share, for example a larger reorder buffer expected up, or shown by a reading); 6 from answer 1
(§1.9, with its cost for point 3 in §4c); 8 from answers 5 and 6 (§1.3); 9 is a note: an idea is confirmed only by a question that decides
the whole of it (0 of 342 looks so far), while removing a fact does not need that.

**Decisions asked** (my recommendation first). ANSWERED 12-19 (§7): D1 yes, with the question's measure; D2, D3 (last sentence changed),
D4 and D6 yes; D5 no: the judge stays decision 1.
- D1. Questions as the only tests (§1.2, §1.9). The draft drops hypotheses, decision rules, numeric pass marks, the supervisor's review of
  a design before it runs (with its repairs), same-claim pairs and --prediction-source; a question's direction against its base is its
  expectation. Recommended: yes. It is the reading under which items 3 and 6 and answers 3 and 6 fit together (a passed test = a question
  whose runs all went as expected); it ends "failed only on its pass mark" (47% of failed tests today) by construction; and it keeps one
  supervisor call a round. Cost: no numeric prediction inside the session (the report's prediction stays), and no check of a design before
  it runs (a poor question costs part of one round, about 4 minutes of machine time).
- D2. The idea gate (gate 0). The draft drops it. Recommended: keep it inside the single call (§1.5 item 7), a defect kept as a note on
  the idea and a repeat joined as today; no call of its own.
- D3. The look-for paragraph (the operator's words of 12-13). The draft cuts it. Recommended: keep it (347 characters; 4,097 to spare).
  The row answers its four ways of looking; the paragraph is what tells the model to use them.
- D4. Where the call sits. Recommended: after each round, so each turn's rows arrive with their review. The other order (after the reply,
  with the next round running meanwhile) saves about 17 minutes a session but shows each review a turn late.
- D5. What A6 judges on. "Accounted" is 94-97% today, so it can only guard. Recommended: report all three counts and judge on
  "explained" by matching (loose and strict), with "accounted" as the guard.
- D6. Size and order. Recommended: 6 rounds of 16 (78-109 minutes a session, up to 96 runs; 8 rounds add about 24 minutes), and the
  inflow in the order the facts were written (the researcher's from its reply, then the supervisor's from the call).

## 7. The operator's answers (12-19, verbatim) and what they set

First answers (sent as "Review this"; reviewed, then confirmed below):
> Rounds plan: my answers. Write them into the plan; build nothing.
> D1: yes, with one change. A question names the measure its direction is about: goodput_frac (default), local_frac, cross_site_frac or
> slowest_flow_frac. This replaces "always the task's measure" in adjustment 4. In s116, dctcp against r001 moves local down and cross-site
> up while the total rises.
> D2: yes. D3: yes, keep it. D4: yes, after each round. D6: yes, 6 rounds of 16, inflow in written order.
> D5: no. "Explained" counts what the report claims, right or wrong. The judge stays decision 1: the blind score with the ideas list (same
> key, same scorer prompt) and the direct counts. Say so in §4. Report accounted and explained (all three counts) as descriptions, and add:
> facts explained by a reason that a last-round question tested and that passed.
> Also add to the plan:
> The "same" tolerance: measure it before fixing it. Run the default at 1,000 km and at 1 km with 8 seeds each (seed and trafficSeed),
> outside any session, at low priority, and report the spread of each share. Propose the tolerance from that.
> A count for each job of the single call, against today's rate: ideas noted or joined (40 objections in 506 today), reading claims agreed,
> questions ruled whole, part or expectation, flagged rows ruled facts, removals granted.
> The first live rounds session is a trial. It counts in the baseline only if it ends cleanly and no code changes after it.
> The keys for long-cable-compare-4 and long-cable-length-2: copy the existing keys unchanged, without opening them.

Second (sent as "Review this"; reviewed, then confirmed below):
> Yes, write everything in with your six additions. Correct three things as you do:
> Removals granted today: 8 closed (11 proposed, 3 refused and reopened) plus 8 merged, 16 of 375.
> The 72 ideas joined as repeats: name the record you counted, so it can be recounted.
> Seeds: 116 stored runs have a seed other than 1, among them s110 r013 and s106 r011. Add what those two show.
> D3: change only the last sentence, to "Ask for a run's series over time, not one number." The instructions call the tool series, not
> timeline.
> Seed runs: now, at the lowest priority, at most 16 at once. Write the rule into the plan before starting them:
> Main brief: default at 1,000 km, default at 1 km, ECMP at 1,000 km, 8 seeds each (seed and trafficSeed changed together).
> Hold-out brief: its default at 1,000 km and at 1 km, 8 seeds each.
> Tolerance per brief, per measure and per routing: twice the larger spread of that routing's configurations, rounded up to 0.005. A
> routing not measured takes the brief's largest. A comparison uses the larger of its two runs' tolerances.
> Report the spread of each share, the paired differences, and how many of the 228 stored main-brief runs fall within the new tolerance of
> their session's default (5 are within 0.01 today).
> Commit the script and the results in checks/rounds_plan/.
> Build nothing else.

Third:
> Go ahead: write everything into the plan, commit the rule, then start the runs. Points 1, 2 and 4 as you wrote them.
> Point 3: the hold-out brief has no ECMP. Its routings are adaptive and adaptive_short. Add 8 hold-out runs with adaptive_short at 1,000
> km, seeds 1 to 8, taken from a stored run as the others are. That makes 48 runs. Remove the ECMP case from the hold-out's rule;
> adaptive_short gets its own tolerance there.
> Report as planned, plus adaptive_short minus the default at 1,000 km for each seed. In the summary, show each tolerance beside the 0.01 it
> replaces, and say for D1's example (s116, dctcp against r001) what each of the four measures reads under the new tolerances.
> Build nothing else.

Points 1, 2 and 4 (mine, accepted): the spread is the standard deviation over the 8 seeds; a tolerance is at least 0.005; the run folders
stay outside the repo, and checks/rounds_plan/ gets the script, each run's settings and outputs, and the summary. The six additions
(accepted): the row's change for the question's measure (§2); the definition of the new count (§4a); the seed runs (§8); the jobs'
counts with today's rates (§4d); the trial (§5); the keys with their folders (§5).

Corrections the operator made to my numbers, checked against the records: removals granted today are 16 of 375, not 19 (3 of the 11
closes were refused and reopened); the 72 were the supervisor's "repeats" rulings, of which 41 ideas were joined (§4d names both
records); of the 116 stored runs with a seed other than 1, 114 come from the old two-hosts briefs and two are long-cable runs (§8). The
228 runs: the 12 chosen runs of the 18 baseline sessions and s117; the five within 0.01 of their default on goodput_frac are s092 r008,
s095 r010, s095 r012, s110 r013 and s117 r008.

## 8. The "same" tolerance: seed runs (the rule, fixed and committed 12-19 before the runs)

Outside any session, at the lowest priority (nice 19), at most 16 at once. Each configuration copies a stored run's settings and changes
only seed and trafficSeed, together: seed = trafficSeed = 1 ... 8. 6 configurations x 8 seeds = 48 runs.

| brief | configuration | routing | copied from |
|---|---|---|---|
| main (long-cable-compare-3) | default at 1,000 km | adaptive | s116 r001 |
| main | default at 1 km | adaptive | s116 r002 |
| main | ECMP at 1,000 km | ecmp | s116 r003 |
| hold-out (long-cable-length) | default at 1,000 km | adaptive | s118 r001 |
| hold-out | default at 1 km | adaptive | s118 r002 |
| hold-out | adaptive_short at 1,000 km | adaptive_short | s118 r007 |

Each copied run differs from its brief's default only in the setting its row names (checked on params.json; each brief's default is
identical in every session: 32 main, 11 hold-out). Seed 1 must reproduce the copied run's stored outputs exactly; if it does not, the
results are reported but no tolerance is proposed from them.

**The rule.**
- Spread: the standard deviation over the 8 seeds (n - 1), per configuration and per measure (goodput_frac, local_frac, cross_site_frac,
  slowest_flow_frac).
- Tolerance, per brief, per measure and per routing: twice the larger spread among that routing's configurations in that brief, rounded up
  to the next multiple of 0.005, and at least 0.005. Main brief: adaptive (1,000 km and 1 km), ecmp (1,000 km). Hold-out brief: adaptive
  (1,000 km and 1 km), adaptive_short (1,000 km); it has no ECMP.
- A routing not measured takes the brief's largest for that measure. A comparison uses the larger of its two runs' tolerances.

**Reported** (checks/rounds_plan/seed_summary.md): the spread of each share for each configuration; the paired differences for each seed,
with their mean and spread: main 1,000 km minus 1 km, main ECMP minus the default at 1,000 km, hold-out 1,000 km minus 1 km, hold-out
adaptive_short minus the default at 1,000 km; each tolerance beside the 0.01 it replaces; how many of the 228 stored main-brief runs fall
within the new tolerance of their session's default, per measure (within 0.01 today, on goodput_frac: 5); what D1's example (s116 r006,
dctcp, against r001) reads on each of the four measures under the new tolerances; and, as checks, the two stored long-cable runs with
another seed, each its session's default with only `seed` changed (`trafficSeed` 1):

| run | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac |
|---|---|---|---|---|
| s110 r013 (main, seed 7) | 0.758 -> 0.755 (-0.0027) | 0.784 -> 0.747 (-0.0370) | 0.733 -> 0.764 (+0.0315) | 0.631 -> 0.617 (-0.0139) |
| s106 r011 (hold-out, seed 2) | 0.471 -> 0.482 (+0.0114) | 0.216 -> 0.208 (-0.0078) | 0.726 -> 0.756 (+0.0307) | 0.205 -> 0.197 (-0.0076) |

They show that the simulator's seed alone, on the same traffic, moves the split between local and cross-site flows by 0.03-0.04, and
the hold-out's total by more than 0.01. s110 r013 is the default with another seed, so it should fall within the new tolerance on
every measure.

Files: checks/rounds_plan/seed_runs.py (the runs and the summary), checks/rounds_plan/seed_runs.json (each run's settings and outputs),
checks/rounds_plan/seed_summary.md; the run folders under ~/research/tools/rounds_plan/seed_runs/ (outside the repo).

**Results** (12-19 01:57; checks/rounds_plan/seed_summary.md and seed_runs.json; 48 of 48 runs, none failed; seed 1 reproduced all six
copied runs exactly, so the rule's tolerances stand as computed):
- At 1 km the seeds hardly matter: goodput_frac 0.945-0.951 in both briefs. At 1,000 km they matter a great deal: the main default
  0.488-0.758 (mean 0.679; seed 1, the seed of every session, gives the highest), ECMP 0.176-0.422, the hold-out default 0.471-0.639
  (seed 1 gives the lowest), the hold-out's adaptive_short 0.470-0.717.
- On seeds 4, 7 and 8 the main default at 1,000 km has a flow at 0 (slowest_flow_frac 0.000) and a reorder gap at the buffer's full size
  (262,143 of 262,144); on seed 1 the largest gap is 29,609. Drops are 0 on all eight.
- The rule's tolerances (goodput / local / cross-site / slowest flow; each replaces 0.01): main adaptive 0.175 / 0.190 / 0.205 / 0.525,
  main ecmp 0.170 / 0.295 / 0.175 / 0.115; hold-out adaptive 0.110 / 0.020 / 0.095 / 0.030, hold-out adaptive_short 0.155 / 0.085 /
  0.240 / 0.270.
- Under them, of the 228 stored main-brief runs, these read "same" as their session's default: goodput 110 (within 0.01: 5), local 137
  (9), cross-site 117 (2), slowest flow 131 (0). D1's example (s116 r006, dctcp, against r001) reads "same" on all four measures; at 0.01
  it read up, down, up, up. The two stored seed runs (s110 r013, s106 r011) fall within on every measure, as they should.
- Paired differences: 1,000 km is below 1 km on every seed in both briefs (main goodput -0.19 to -0.46, hold-out -0.31 to -0.48); ECMP
  is below the default at 1,000 km on every seed (-0.23 to -0.52); in the hold-out, adaptive_short raises the local share on every seed
  (+0.28 to +0.41) but the total on 6 of 8 only (seed 1 +0.14; seeds 2 and 4 -0.13 and -0.03).
- Reading: the rule measures how much one configuration varies between seeds; inside a session every run uses seed 1 and repeats exactly.
  Its tolerances are 2 to 50 times 0.01, and under them most comparisons would read "same". Whether to adopt them is the operator's
  decision (open, 12-19).

**Split** (the operator 12-19, after the results; written here before the runs): which seed moves the outcome. For the main default at
1,000 km (s116 r001's settings) and the hold-out default at 1,000 km (s118 r001's): seeds 2 to 8 with trafficSeed 1 (only seed changed),
and trafficSeed 2 to 8 with seed 1 (only trafficSeed changed): 28 runs, nice 19, at most 16 at once, outside any session. Each spread is
over 8 runs (with seed 1 and trafficSeed 1, the copied run). Reported: the spread of each share with only seed changed and with only
trafficSeed changed, beside the spread with both; and the same rule (twice the spread, rounded up to a multiple of 0.005, at least 0.005)
applied to the seed-only spread, beside 0.01. No tolerance and no option is adopted, and the keys of the new briefs are not copied (the
operator). Files: checks/rounds_plan/split_seed_runs.py, split_seed_runs.json, split_seed_summary.md; run folders under
~/research/tools/rounds_plan/split_seed_runs/.

**Split results** (12-19 02:16; checks/rounds_plan/split_seed_summary.md and split_seed_runs.json; 28 of 28 runs, none failed; the runs
with seed 7 (main) and seed 2 (hold-out), trafficSeed 1, reproduce the stored s110 r013 and s106 r011 exactly). Spread of goodput_frac
(standard deviation over 8 runs; lowest to highest):

| brief, default at 1,000 km | only seed changed | only trafficSeed changed | both changed |
|---|---|---|---|
| main | 0.121 (0.503-0.842) | 0.053 (0.662-0.805) | 0.087 (0.488-0.758) |
| hold-out | 0.015 (0.465-0.508) | 0.067 (0.471-0.638) | 0.053 (0.471-0.639) |

- Main brief: the simulator's own random numbers move the outcome most. With the same traffic, goodput runs from 0.503 to 0.842, and on
  seeds 3 and 6 a flow stops (slowest_flow_frac 0.000; seed 3's local share 0.283). Seed 7, the stored s110 r013, happened to sit close to
  seed 1 (0.755 against 0.758); seeds 3 and 6 do not (0.503, 0.578).
- Hold-out brief: the traffic pattern moves it most; with the same traffic, goodput stays within 0.465-0.508 and the local share within
  0.208-0.217.
- The rule of §8 applied to the seed-only spread (goodput / local / cross-site / slowest flow; each beside 0.01): main 0.245 / 0.370 /
  0.195 / 0.585; hold-out 0.030 / 0.010 / 0.060 / 0.020. Nothing adopted (the operator).

**Decided 12-19 (the operator):** hold-out brief: option 2. Seed 1 stays, and each routing gets the seed-only tolerance of the rule: twice
its larger seed-only spread across 1 km and 1,000 km (and 300 km, added at my proposal: the steep part, 240-400 km, where its sessions
compare most), rounded up to 0.005, at least 0.005. adaptive_short gets its own, from its runs at 1,000 km. The values: below, once measured.
Main brief: not decided.

**Seed only, per setting** (the operator 12-19 ~16:00; written here before the runs): only `seed` changes, trafficSeed stays 1; nice 19, at
most 16 at once, outside any session. Hold-out: its default at 1 km and adaptive_short at 1,000 km, seeds 2-8; its default at 300 km, seeds
1-8 (with the split runs' default at 1,000 km: 22 runs). Main: its eight settings (adaptive and ecmp x dcqcn, dctcp, hpcc, timely) at 1,000
km and at 1 km, seeds 1-8 (adaptive + dcqcn at 1,000 km from the split runs: 120 runs). Seed 1 is checked against a stored run of the same
settings where one exists (ecmp + hpcc and ecmp + timely at 1 km have none). Reported: per setting the mean, spread and range of the four
shares; the order of the eight settings by goodput on each seed; and the main key's five rows checked on every seed, by criteria fixed
before the runs and each checked on the key's own seed-1 runs (s078's): CRITERIA in checks/rounds_plan/seed_only_runs.py. Two of my
first drafts failed on seed 1 and were changed before any run (the start-up cut measured over 10 ms, not as 0.95; the ECMP flows' shares
are shown, not judged). Point 2's marks at the server ports cannot be checked (no run records marks by port without a probe). The key and
the briefs are not changed. Files: checks/rounds_plan/seed_only_runs.py, seed_only_runs.json, seed_only_summary.md; run folders under
~/research/tools/rounds_plan/seed_only_runs/.

**Seed-only results** (12-19 16:28; checks/rounds_plan/seed_only_summary.md and seed_only_runs.json; 142 of 142 runs, none failed; seed 1
reproduced all 14 stored runs it could be checked against; the hold-out default at 1 km gives the same outputs as the main default at 1 km
on every seed):

The hold-out's tolerances (decided: option 2; each replaces 0.01; in brackets the configuration whose spread sets it):

| routing | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac |
|---|---|---|---|---|
| adaptive | 0.045 (300 km) | 0.040 (300 km) | 0.060 (1,000 km) | 0.085 (300 km) |
| adaptive_short | 0.045 | 0.035 | 0.100 | 0.080 |

- At 300 km the default spreads most on three of the four shares (goodput sd 0.021, local 0.019, slowest flow 0.040); from 1,000 km alone
  the tolerances were 0.030 / 0.010 / 0.060 / 0.020.
- Main brief (not decided), at 1 km: every setting is steady (goodput sd at most 0.005): adaptive + dcqcn 0.95, adaptive + hpcc, dctcp and
  timely 0.88, the four ECMP settings 0.51-0.54; 26 of 28 pairs keep their order on every seed. DCTCP at 1 km gives 0.879 on every seed.
  ECMP + HPCC and ECMP + TIMELY at 1 km, never run before: 0.528 and 0.511.
- At 1,000 km: the ECMP settings hardly move with the seed (goodput sd at most 0.005), and adaptive + hpcc and adaptive + timely collapse on
  every seed (at most 0.135). Adaptive + dcqcn and adaptive + dctcp move a lot (sd 0.121 each; 0.503-0.842 and 0.504-0.834). 24 of 28 pairs
  keep their order on every seed. Adaptive + dcqcn against adaptive + dctcp does not: DCTCP is ahead on seeds 1, 3 and 6, DCQCN on the other
  five (means 0.717 and 0.656). The sessions' usual recommendation (DCTCP 0.796 over DCQCN 0.758) is seed 1's order, and 5 of 8 seeds
  reverse it.
- The main key's rows on every seed (criteria fixed before the runs): point 4 (DCTCP's climb) and point 5 (ECMP) hold on all 8 seeds.
  - Point 1 holds on 5. On seeds 3 and 6 reordering reaches the buffer (262,143 of 262,144) and packets drop (1,689 and 2,511). On seed 8 the
    start-up cut is 0.29, just under the 0.3 mark.
  - Point 2 holds on 6. On seeds 5 and 7 the cross-site share swings over 0.20 and 0.16, under the 0.2 mark; on no seed does it climb.
  - Point 3 holds on 5. HPCC and TIMELY collapse on every seed, but adaptive + hpcc also drops after 100 ms on seeds 2 and 5 (18,302 and
    14,825), and adaptive + timely drops nothing at all on seed 6 yet still collapses (0.004).
- Nothing adopted for the main brief; the key and the briefs are unchanged.

## 9. Removals, after the replay of today's 13 closes (12-20; design only: nothing decided, nothing built)

The operator, 12-20 ~15:50: "Add to the rounds plan: today's control (the same look asked twice closed 7 of 13) and the literal reading
of 'the whole finding'. Say what they mean for removals in rounds mode, where the supervisor answers the same kind of question. Design
only." Then, ~16:20: "The ideas note: in. Write your five proposals into the rounds plan as not decided."

**What was measured** (checks/close_part_whole/replay_13.py and result.md, on branch close-part-whole, 03135c0e; 12-20 14:38-14:52,
during s129, two requests at a time). The 13 findings that --close-part closed in s118-s128: each one's stored look was sent again to the
local model (Qwen/Qwen3.8-Flash-Next-FP8, as the harness sends a look: thinking on, temperature 0, 9,000 tokens), twice: once exactly as
stored, and once asking whether the part explains "the whole of that measured result".
- **The control.** Asked again with the identical request, 7 of the 13 closes came back, each naming the same finding; the other 6
  named no finding. Only looks that had closed were asked again, so this measures how often a yes repeats (7 of 13), not how often a no
  would turn into a yes. Temperature 0 did not make the answers repeat (the likely cause: the server batches requests, which changes
  the arithmetic slightly, and a long reply carries a small early difference a long way).
- **The literal reading.** With "the whole of that measured result", 1 of the 13 closed (s120 F3). The supervisor read "the whole" as
  every number the finding quotes. In s118 F1 the part held (the gap passes the reorder buffer), but "not why the default local gap
  reaches 28482 packets and the exact fractions"; s124 F1 and s127 F1 went the same way. The three main-finding closes stayed open, as
  intended, but so did 9 of the 10 that the test had plainly explained.

**What they mean for removals (§1.5).** A fact is removed on one yes from the single call, to a question the harness writes ("Does the
result of Q7 (r031, r032: ...) explain F3 (...)?"). That is today's close-part question without "the whole", so expect today's
behaviour:
- about half of the removals would rest on how one answer happens to come out (the control: 7 of 13);
- some would remove a fact that the result explains only in part, a session's main fact included (3 of today's 13 closes);
- adding "the whole" would stop nearly all removals (1 of 13). Every removal needs the supervisor's yes, the researcher's own `remove`
  included, so the list would then shrink only by parking.

**Five proposals (NOT DECIDED; for the operator; nothing built):**
1. **A second ask before a removal.** A yes removes a fact only if a second, separate call with the same removal question also says
   yes. A no is never asked again: keeping a fact is the safe error (a kept fact stays owed in the report). If the two answers differ,
   the fact stays open, marked "removal split" in the facts list and in the report. Cost: one short call per yes, after the single call
   (65 s each in today's replay, two at a time; a look inside a session takes 206 s on average). On today's 13 closes: 7 removed, 6 left
   open.
2. **No "whole"; ask what is left.** The removal question does not say "the whole". Its answer gives `left`: what of the fact the
   result does not explain, in one sentence, or "nothing". "nothing" (and the second ask's yes) removes the fact. Anything else narrows
   it: the fact's text becomes the `left` sentence under the same F id (the old text stays in its record), so a partial explanation
   shortens the fact, rather than removing it or leaving it as it was. Under the literal reading, `left` will often name a number (for
   example, why the default local gap reaches 28,482 packets); that becomes the narrower fact, a fair open question, not a flat no.
3. **One unexplained thing per fact.** A fact's text starts with one sentence saying what is unexplained; its numbers follow as
   context. The removal question quotes that sentence only, so "explain" has one thing to cover. Today's findings mix several numbers
   and claims in one text, and that mix is what the literal reading counts.
4. **A replay before the trial session.** The 13 stored looks again with the rounds removal question and its `left` field (proposal 2;
   proposal 3 cannot be replayed, since it changes how facts are written, and the stored findings stay as written), each asked twice:
   52 requests, about 30 minutes two at a time during a session, no session changed. Counted: how often a yes repeats (today 7 of 13),
   whether the three main findings are removed, narrowed or kept (today: all three closed on one ask), and the `left` sentences.
5. **Measures (§4).** Per rounds session: removals proposed, removed (two yeses), split, narrowed, each by what proposed it (a passed
   question, an agreed reading claim, a confirmed idea, the researcher's `remove`); and what became of the main fact (removed, narrowed,
   open), counted beside the score.

**A note on ideas (the operator: "The ideas note: in"; not a removal, nothing proposed).** The same literal reading fits a count
already in this plan: 0 of 342 looks ruled that a result decides the whole of an idea (§6, open question 9). In rounds mode an idea is
confirmed or failed only when a question decides the whole of it (§1.5, item 1), so expect no idea to be confirmed or failed there
either. If the operator wants that addressed, proposal 2's remedy applies: ask what of the idea the question leaves undecided.

## 10. The professor's rule on when a session stops (12-29; NOT YET DECIDED: nothing decided, nothing built)

From the operator's notes of the 12-23 meeting with the professor, written here at the operator's word (12-29: "Rounds mode: no build
this week. Write the professor's rule into the plan as not yet decided"). The rule, in the operator's words:

> both agents do not stop until both agree they know enough, meaning no finding without an explanation, no idea without verification,
> and the detailed behaviour of a specific component in the network checked.

Where the plan as it stands differs (nothing above is changed by this section):
- §1.1: a session is R = 6 rounds and then one report turn (D6): a fixed length, not an agreement of the two agents.
- §1.7: a fact may be accounted for by a line of open_questions, listed as unexplained; the rule asks for no finding without an explanation.
- §1.7: a reason of the report that the last round did not test is labelled "not tested in the last round" and not refused; the rule
  asks for no idea without verification.
- §1.4: details of a run or a component are given on request; the rule asks that one component's detailed behaviour is checked.

### 10a. A fourth condition, from the same meeting (added 12-30 at the operator's word; NOT YET DECIDED: nothing decided, nothing built)

The operator, 12-30 ~20:10: "Add to the rounds plan, section 10, still NOT YET DECIDED, one condition from the same meeting: when the AI
finds something at one value of a setting, it should also test other values, including the extremes, to find what happens there and why."

The four conditions as candidates (none is a rule yet): 1. no finding without an explanation; 2. no idea without verification; 3. one
component's detailed behaviour checked; 4. no finding at a single value: for each setting a session changed, how many values it ran, and
whether both ends of the allowed range were among them.

What the records allow to count, sessions s131-s212 with an end of their own (81; s139 and s213 stopped from outside are left out), by
checks/explore_counts/count_conditions.py (reads only; counts.json beside it). [m] measured from stored files, [c] read from code, [e] estimated.
- How they ended [m]: 70 by the budget (12 simulations used, then 2 free turns and a report-only turn), 8 by the model's done in a free turn
  after the budget was used, 3 by the model's done with budget left. None by the ledger limit, none by the window.
- 1 [m]: the harness records every finding (finding) and, at the end, each one's state (findings_end): 1,504 findings (1,198 the
  supervisor's, 306 the researcher's); at the end 110 closed by an idea, 10 the same as another, 235 parked, 1,149 still open (working or
  unresolved). Open at the end per session: median 14 (0 to 28); 3 of 81 sessions ended with none open. Not recorded: whether a closing idea
  was itself tested (a close may rest on an untested idea), and whether "parked" is an explanation.
- 2 [m]: the final report's ideas list (the harness's, with --ideas on) gives each idea's standing: 498 tested, 787 not tested, 564 given up,
  42 shown by a reading, 6 contradicted by a reading. Not tested per report: median 9 (3 to 22); 0 of 81 reports had none. The report's
  explanation (added.reasons) rests on 145 tested reasons, 62 not tested, 12 shown by a reading, 2 given up; the harness's untested share of the
  explanation: median 0.033, 0 in 34 of 81 reports. Not recorded: nothing missing for a count; "verified" would need a definition (tested,
  or shown by a reading too).
- 3 [m]: the records hold each reading of one part's own record: probe requests (each switch port's and server's own columns with --records
  on) in 79 of 81 sessions (median 5), the probe's series in 56, model-written instruments in 29 (52 answered without an error), readings shown
  (shown_by_reading) in 81 (403). Not recorded: which component a reading was about as a field of its own (it is in the request's columns), and
  whether a test about one component held or failed; "checked" has no record. A count would need a definition (e.g. a hypothesis whose rule
  reads one named part's own record, with a ruling).
- 4 [m]: 549 settings changed against each session's first run (per session median 7, 2 to 10); of 326 numbers, 248 were run at only two
  values (the first run's and one other), 99 at both ends of the range the session may use (a knob's from the brief, a fixed setting's from
  rdma.SAFE), 101 at the high end only, 36 at the low end only, 90 at neither; of 223 choices, 161 with every choice run. The main brief's
  crossSiteKm was run at both ends in 55 of 55 sessions, but at a median of 2 values (1 and 1,000 km); the hold-out's at a median of 7 values;
  the hold-out's reorderPkts at both ends in 0 of 24. Not recorded: which finding a setting's values belong to (a count per finding needs the
  finding's setting, which a finding does not name as a field).
- The window [m]: the researcher's largest request per session median 94,269 tokens (71.9% of 131,072), max 116,145 (88.6%); the
  supervisor's median 58,554 (44.7%), max 103,411 (78.9%). The request grows by about 5,500 tokens per simulation used and 6,500 per turn
  (pooled line: 21,208 + 5,469 per simulation) [m]. At that rate it reaches 99,072 tokens, where the room for the answer falls below the
  32,000 asked, at about 14 simulations; 115,072, below the 16,000 allowed for the part before the answer, at about 17; the window at about 20
  [e]. The ledger limit of 100,000 tokens (the rendered ledger, the bulk of the request) falls at about 16-17 [e]. Under today's budget of 12
  the budget ends the session first; a rule that asks for more simulations runs into the window and the ledger limit at about 14-17.

How a session ends today [c] (harness/loop.py): the researcher ends it by giving the final report with done = true, in any turn; otherwise
the harness ends it: after the 12th simulation, 2 free turns and one turn that takes only the report; also after 3 turns in a row without a
usable answer, a rendered ledger over 100,000 tokens, or an error. The harness may hold a report back once per session (WAIT: a tested
hypothesis without a ruling, tested guesses not looked at again, guesses marked worth verifying without a hypothesis), then takes it as it
comes. The supervisor has no part in the ending: it is not asked whether the session may end and cannot hold a report back; near the end it
only answers A4 (whether a ruling settles an open question the report names as the same claim), and its open findings go to the report's
appendix.

The smallest change asked for (the operator, 12-30: "the smallest change that makes a session end only when the researcher and the
supervisor both agree that the four conditions of part C hold, and that makes the report name openly what fails them"): a design only,
nothing built, in the reply of 12-30 and the criteria-page plan (plans/2026-12-30-criteria-page-plan.md).
