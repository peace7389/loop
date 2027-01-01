# Plan only, for one build: blank-ended answers, the prediction rule in long sessions, the server address as a switch

This plan answers the operator's GOs of 2027-01-01: ~20:10 (part 4) and ~20:55 (E). Nothing here is built. Every number is measured [m], with
~/research/tools/loopcheck (blanks.py, recover.py, part3.py). The harness and simulator are unchanged. Every choice below is the operator's.

## (a) The harness repairs an answer that is cut and ends in blanks

**Today.** An answer that ends at the token limit (finish_reason "length"), or does not read as JSON, is refused. The turn is asked again, up
to 3 attempts (THIRD_TRY in the last turn).

**The repair (the operator's rule, nothing else changed).** The harness repairs an attempt only when all of these hold:

1. It ended at the limit.
2. Its tail after the last non-blank character is at least N blanks. The 20 blank loops had 7,712 to 678,283; N is the operator's to set, for
   example 1,000.
3. That tail starts outside a quoted string.
4. The text before the tail, plus one "}", reads as JSON.

The repaired attempt then goes through every check as today. calls.jsonl keeps `repaired: {blank_chars, added: "}"}`, and the page says
"repaired".

**What it would fix.** 17 of the sessions' 20 blank-looped answers; the other 3 are left to today's retry. In the replay, all 22 repaired
turn-28 answers read as JSON. All 22 lack only the last key, instrument (absent = no instrument, as the harness reads it by `.get()`), and 3
were accepted. A choice for the operator: fill that key with null, or leave it absent.

**What it would not fix.** The loop itself still runs to the limit: 32,000 tokens, about 2-5 min per attempt.

**Prevention without a harness change.** The server option `--structured-outputs-config
'{"backend":"xgrammar","disable_any_whitespace":true}'`. On n188 with it, 10 sends gave 0 loops and 10 of 10 in form; as sent, 5 of 10 looped.
A stop sequence of four line breaks gave 4 loops in 10: the loops put spaces between line breaks, so it never matched.

**Checks.**

- The repair function on the 39 looped answers: 36 repaired, 3 not.
- The crash replay of the trial reaches the report check at turn 28.
- Stored sessions replay byte for byte with the switch off.
- The harness checks.

## (b) The rule that a report's prediction is a case not yet run (long sessions)

**The rule** (loop.py ~4314). A prediction is refused when a simulation (fixed settings unchanged) has the same value for every knob it gives.
The researcher is told: "report.prediction: this case was already run (S#): choose one no simulation has run yet".

**What the researcher is told, and when.**

1. Every turn, in the instructions (item 7): "prediction (one case no simulation has run yet: ...)".
2. Every turn, in the answer form: report.prediction.params is a copy of the recommendation's schema (loop.py 4247), with its text "the
   settings you recommend: a value for every knob ... (a knob you leave as it was is stated with the value it has)". This contradicts item 1.
3. Only after a refused report, in the next attempt of the same turn: the refusal above.
4. Never: which cases were run, by knob values. In the trial's last request (221,411 characters, compact record on), S0 (the brief's defaults,
   run by the harness before turn 1) appears only as a record id.

**Measured.**

- 42 answers reached the rule: 34 were refused by it and 8 accepted.
- 24 of the 42 predicted their own recommendation, and all 24 were refused.
- The refusals name S0 in 15 of the 19 repaired ones.
- In sessions s131-s226, 10 sessions met the refusal, each in its last turn, and all 10 then gave an accepted report.
- In a last turn, the refusal costs one attempt, not the report. LAST_TRY keeps the report of the second or third attempt, with a note.
  Checked: the trial's repaired n190 answer, placed at the last attempt (n190), gives report R1 ("report given in the last turn"). The same
  answer at the first attempt is refused on S0 (part 2). There the trial's later attempts were blank loops, so no report came.

**Options (none chosen; each is a harness change).**

- **O1. Fix the form's text:** give prediction.params a text of its own, for example "a case no simulation has run yet". The smallest change.
- **O2. List the run cases:** the report turn lists the cases already run, by knob values, with their S ids.
- **O3. Re-ask only the prediction:** on this refusal, ask again for the prediction alone, with the rest of the report kept. This saves a
  whole answer.
- **O4. Reserve a case:** the researcher names its prediction case when 4 or fewer simulations are left, and experiments may not run it.
- **O5. Accept a run case, labelled:** the report is accepted, with the prediction marked "already run (S#)" and scored as none. This
  changes the scorers' rule.
- **O6. One more attempt** in the last turn, for this refusal only.

**Check.** Replay turn 28 with the 42 answers, and the 10 sessions that met the rule. For O1 to O3, also n188 ×10 on GPU 7.

## (c) The model server's address as a proper switch (two servers at once)

**Today.** The address is fixed: loop.py line 26 (127.0.0.1:18000) and control.py line 638. These also assume 18000: start_two.py (which
checks the served model), the runner, boot.sh, qwen4_guard.py, probe_body.py, start_session.py, and the replay tools (replay_calls.py has
REPLAY_API). The trial branch (never merged) reads LOOP_API from the environment.

**Options (none chosen).**

| Option | What it is | Risks |
|---|---|---|
| S1 | An environment variable, as on the trial branch | The smallest change. It is not recorded, so a session could use another server without a trace, and a continued session could change server. |
| S2 | A start option `--model-server URL`, kept in session.json, with a continued session keeping its own. The page and start_two.py take it only from a fixed list of known servers (18000, 18001). | The page's status, the live view, the one-session-at-a-time rule and the guard assume one server and must learn two. The work grows with every tool that names 18000. |
| S3 | A server per agent (researcher and supervisor), as the OpenRouter models already have (REMOTE) | The most general. It also means the most paths and checks. |
| S4 | A router on 18000 that sends each request by model name, with no harness change | A new process on every call's path. Setting it up means restarting what serves 18000, which stops running sessions. |

**Checks.** With the option absent, stored sessions replay with requests byte for byte as today. An address not on the list is refused at the
start. Two scripted sessions on two ports run at once (the harness checks).
