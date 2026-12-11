# The baseline sessions: what will be compared (2026-12-11)

The operator, 2026-12-11: "start the three baseline sessions, one after another, on long-cable-compare-3, every switch off. Record the
commit they run on. ... Before starting, write to plans/ what will be compared across sessions: the recommendation, goodput at the
recommendation, rulings by kind, approved tests later ruled unfair, hypotheses never tested, calls and minutes." The baseline includes fix 1
(the supervisor is told the measures' and the probe columns' meanings), merged before it. Then one switch at a time.

## The runs

- Three sessions on `long-cable-compare-3`, started one after another (the next when the last has ended), every switch off: no notebook,
  no no-rival, no change-fixed, no picture. The run settings of s078: arm supervised, draft on, policy share, baseline on, max_tokens
  32000, temperature 0.3; the researcher the local Qwen model (GPUs 6 and 7), the supervisor DeepSeek V4 Flash on OpenRouter (its pinned
  providers). Budget as the brief gives it (12 simulations).
- The commit they run on is written below when the first starts. Until all three have ended: no merge into the harness, no server
  restart, no deploy.

## What is compared, and how each is counted

Counted from each session's own records (session.json, ledger.jsonl, runs/); no draft is read. A script does it the same way for every
session (`compare.py SID ...`, kept with the results); s078 is shown for orientation only: it ran on an older harness (2026-12-07).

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

## The baseline sessions

(filled in as they start)

| session | commit | started | ended | how |
|---|---|---|---|---|
