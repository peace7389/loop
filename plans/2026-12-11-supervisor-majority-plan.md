# Plan: ask the supervisor more than once and take the majority (2026-12-11; plan only, no code)

The operator, 2026-12-11: "Plan only, no code: asking the supervisor more than once and taking the majority. What it would cost and how to
test it."

## Why

The fix-1 replay sent s078's 51 supervisor requests again exactly as recorded, twice (DeepSeek V4 Flash, temperature 0, the same provider
every time). Comparing the session's answer and the two replays, three pairs per request, the final outcome changed:

| outcome | changed |
|---|---|
| a test: approved or not | 20 of 75 (27%) |
| a guess: approved or sent back | 18 of 87 (21%) |
| a ruling: supported, refuted or inconclusive | 6 of 27 (22%) |
| a look: a finding raised or not | 8 of 30 (27%) |
| all | 52 of 222 (23%) |

Between the two replays alone (same script, same day): 13 of 74 (18%). So about one decision in five depends on the draw, not on the
request. That is larger than what fix 1 changed, and it may explain part of "approved, then ruled unfair" (4 of 9 tests in s078).

## What would change

- **What is voted on: the final outcome, not the single boxes.** For a test: approved or not (sent back or held follows from the round, as
  now). For a guess: approved or sent back. For a ruling: supported, refuted or inconclusive. For a look: whether a finding is raised (and
  which records it is about, by majority). For an appeal: its result.
- **How many.** Two schemes, to be chosen by the test below:
  - (a) always three, in parallel; with three outcomes (a ruling) a 1-1-1 split asks two more, and if still no majority the ruling is
    inconclusive;
  - (b) two first; a third only when they differ. With about 80% agreement this averages about 2.2 calls a decision.
- **Which answer speaks.** The harness needs one answer's boxes, reasons and feedback (the feedback goes to the researcher). It takes the
  first answer whose outcome is the majority's. The other answers are kept in the record, so the page can show "2 of 3 approved".
- **Where.** Every supervisor request that decides something: the design review, the ground review, the batched first review (a vote per
  guess and per test inside it), the ruling, the look, the appeal. The re-ask after a contradiction (Correct against the two predictions)
  stays per answer, before the vote. In the no-rival mode the rulings are the harness's own: the vote covers the reviews only.
- **A switch**, off by default (`--supervisor-votes 1|3`): off is byte for byte today's harness, as for the other switches.

## Cost

s078's supervisor: 51 calls, 706,354 prompt tokens, 139,491 completion tokens, 1,146 s of its calls (19 of the session's 138 minutes).

| | money (OpenRouter list price for deepseek/deepseek-v4-flash: $0.09 per million prompt tokens, $0.18 per million completion tokens) | time |
|---|---|---|
| today, one answer | about $0.09 a session | 19 min of the session |
| (a) three answers | about $0.27 a session | in parallel the slowest of three: about +5 to +10 min a session (sequential would be +38 min) |
| (b) two, a third when they differ | about $0.20 a session | about +3 to +6 min a session |

The price the pinned providers charge may differ from the list price; at these sums it does not matter. The researcher's time (64 minutes
of s078) and the simulations are unchanged.

## How to test it, before any code

1. **Offline, from more replays of the same requests** (the replay tool exists: `checks/replay_meanings`, condition "same"). Send each of
   s078's 51 requests 7 more times: 357 calls, about $0.60 and 10 minutes, OpenRouter only (no GPU). From the 9 answers per request
   (the session's, the two replays, the 7 new):
   - how often two single answers disagree on the outcome (now about 1 in 5);
   - how often two independent majorities of three disagree (disjoint triples from the 9). That is the noise the vote leaves;
   - scheme (b): its disagreement and its average number of calls;
   - how many of s078's own decisions the majority would have reversed, and which. In particular, for the 4 tests approved and later ruled
     unfair: does the majority approve them, and does the majority of their rulings still find them unfair?
2. **What would justify building it.** The vote should at least halve the outcome changes (from about 20% to 10% or less) at about three
   times the supervisor's calls. If the majority of three still disagrees with another majority of three often, the noise is not in the
   draw, and more answers will not fix it.
3. **Then, if built:** the switch, the proof that off is unchanged, a scripted test (votes, ties, the speaking answer, the batch's votes per
   item), and sessions with the switch as one more step of "one switch at a time", compared with the baseline
   (plans/2026-12-11-baseline-comparison.md).

## Unsure

- At temperature 0 the answers are not independent draws; the majority helps only as far as they vary. Step 1 measures that.
- A majority makes decisions steadier, not more correct: a request that misleads the supervisor misleads all three answers. Steadiness is what
  this plan can show; correctness needs another yardstick (for example, whether approved tests are later ruled fair).
- Two of three answers may approve for different reasons. Only the speaking answer's reasons reach the researcher.

## Result of step 1 (2026-12-11 21:35; partial: the OpenRouter key's limit was reached)

Run: `checks/replay_meanings/replay_meanings.py --cond same --repeat 7`, analysis `analyze_majority.py` (summary in
`checks/replay_meanings/majority/summary.txt`). 225 of the 357 calls were answered; the other 132 were refused with "Key limit exceeded"
(the key's total limit is $1; its use reached $0.9997). So each request has 7 or 8 answers (the session's, run1, run2, and 4 or 5 new), not 9.

| | single answers, two compared | majority of three against another majority of three |
|---|---|---|
| a test approved or not | 25% differ | 22.9% |
| a guess approved or sent back | 20% | 12.3% |
| a ruling | 20% | 19.0% |
| a look raises a finding or not | 32% | 35.5% |
| all | 23% | 19.7% |

- Two answers and a third only when they differ: 17.5% differ, 2.23 calls a decision.
- How split the 74 decided items are: 35 all the same, 5 with one answer in eight or fewer different, 19 with up to a third different, 15 close
  to even. The vote cannot steady the close-to-even items: there the request itself is on the edge, not the draw.
- The bar set above (at least halving the changes, to 10% or less) is not met: 23% falls to about 20%.
- The four tests approved in s078 and later ruled unfair: H2's approval was a 1-in-8 answer (the majority would have sent it back); H5's design
  review splits 4 to 4; H7 and H12 are approved by the majority too, and their rulings are inconclusive by the majority as well. So the vote
  would have changed one of the four, perhaps two.
- The session's own outcome against the majority of the replays: 13 of 74 items reversed.

So, on this evidence, asking three times does not make the supervisor's decisions steady enough to be worth three times the calls. What
varies is mostly a set of requests on which the supervisor is close to even, whatever the number of answers. The 132 missing calls would
add one or two answers per request; they are unlikely to change this, and can be sent when the key allows.
