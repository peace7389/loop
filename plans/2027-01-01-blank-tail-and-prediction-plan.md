# Plan only: blank-ended answers and the prediction rule (the operator's GO of 2027-01-01 ~20:10, part 4)

Nothing here is built. Every number is measured [m] with the tools in ~/research/tools/loopcheck (blanks.py, recover.py, part3.py). The harness
and simulator are unchanged. The choices are the operator's.

## (a) The harness repairs an answer that is cut and ends in blanks

**Today.** An answer that ends at the token limit (finish_reason "length") or does not read as JSON is refused. The same turn is asked again,
up to 3 attempts (THIRD_TRY in the last turn).

**The repair (the operator's rule, nothing else changed).** The harness would repair an attempt only when all of these hold:

1. It ended at the limit.
2. Its tail after the last non-blank character is at least N blank characters. The 20 blank loops had 7,712 to 678,283 blank characters; N
   is the operator's to set, for example 1,000.
3. That tail starts outside a quoted string.
4. The text before the tail, plus one "}", reads as JSON.

The repaired attempt then goes through every check as today. calls.jsonl would keep `repaired: {blank_chars, added: "}"}` beside
finish_reason "length", and the page would say "repaired".

**What it would fix.** 17 of the 20 blank-looped session answers. The other 3 are left to today's retry: s217 t3 ends after a comma, and the
trial's t23 n158 and t27 n186 end after a key's colon with 4 brackets open. In the replay, all 22 repaired answers (the trial's three at
turn 28, and my test's 19) read as JSON. All 22 lack only their last required key, instrument: the blanks start just before it. The harness
reads that key by `.get()`, so a missing key means no instrument, and 3 such answers were accepted. One choice is whether to fill it with
null, the form's own value, or leave it absent.

**What it would not fix.** The loop still runs to the limit: 32,000 tokens, about 2-5 min per attempt on Qwen4. Only the retry is saved.

**Prevention without a harness change (part 3).** vLLM 0.36.0's server option
`--structured-outputs-config '{"backend":"xgrammar","disable_any_whitespace":true}'`. On n188, 10 sends gave 0 loops, 10 of 10 ended by
themselves and all 10 kept their form; as sent, 5 of 10 looped. It changes how the model server starts (boot.sh, lanes' servers): the
operator's go. The stop-sequence results are in the plan's "Next" entry.

**Checks before a merge.**

- The repair function on the 39 looped answers (the sessions' 20 and the test's 19): 36 repaired, 3 not.
- The crash replay of the trial with the stored answers: turn 28 reaches the report check.
- The harness checks.

## (b) The rule that a report's prediction must be a case not yet run

**The rule** (loop.py ~4314). A prediction is refused when a simulation in the ledger (one whose fixed settings were not changed) has the
same value for every knob the prediction gives. The refusal reads: "report.prediction: this case was already run (S#): choose one no
simulation has run yet".

**What the researcher is told, and when.**

1. **Every turn, in the instructions (item 7):** "prediction (one case no simulation has run yet: params (a value for every knob), output
   ..., value ...)".
2. **Every turn, in the answer form.** report.prediction.params is a copy of the recommendation's schema (loop.py 4247), and so carries the
   recommendation's text: "the settings you recommend: a value for every knob of the brief ... (a knob you leave as it was is stated with the
   value it has)". This contradicts item 1.
3. **Only after a refused report,** in the next attempt of the same turn: the refusal sentence above.
4. **Nowhere:** which cases were run, in the knobs' terms. In the trial's last request (221,411 characters, compact record on), S0 (the
   brief's defaults, run by the harness before turn 1) appears only as a record id in "about" lists.

**Measured.**

- 42 answers reached the rule: the 22 repaired, and 20 of the 19:12 test's 21 that ended by themselves (the other stopped at an
  earlier check, beyond_brief). 34 were refused by it and 8 accepted.
- 24 of the 42 gave their own recommendation as the prediction, and all 24 were refused. The other 10 refused predicted another case
  already run. Every one of the 8 accepted answers predicted a case different from its recommendation.
- The refusals name S0 (the defaults) in 15 of the 19 repaired ones.
- In sessions s131-s226, 10 sessions met this refusal, each in its last turn, and all 10 then gave an accepted report. The trial's three
  turn-28 attempts all looped, so it never met the rule; repaired, all three are refused on S0.

**Options for long sessions (none chosen; each is a harness change).**

- **O1. Fix the form's text:** give prediction.params a text of its own, for example "a case no simulation has run yet: not your
  recommendation if you ran it". This is the smallest change.
- **O2. List the run cases:** the report turn's request lists the cases already run, by knob values and their S ids (one short line each).
- **O3. Re-ask only the prediction:** on this refusal, ask again for the prediction alone, with the rest of the report kept (like the
  supervisor's short follow-up question). This saves a full answer per refusal.
- **O4. Reserve a case:** at the turn that starts with 4 or fewer simulations left, the researcher names its prediction case, and the
  harness refuses experiments that would run it.
- **O5. Accept a run case, labelled:** the report is accepted with its prediction marked "already run (S#): not a prediction", and scored
  as none. This changes the scorers' rule.
- **O6. One more attempt** in the last turn, for this refusal only.

**Check for any option:** replay the trial's turn 28 with the 42 answers, and the 10 sessions that met the refusal (crash replay, stored
answers). Only O1 and O2 can be judged that way without a model, and only as text shown. Whether answers change needs sends on GPU 7
(n188 ×10, as in part 3).
