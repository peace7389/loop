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

**Tonight (the operator, 01-01 ~22:14 and ~22:27, built):** `--keep-run-prediction on`: a final report whose only fault is this rule is
kept, the refusal noted in the ledger (branch shared-picture 78cbf790; tests K1-K3: on s227, its turn-13 report, refused by this rule alone,
is kept with the note). Only this rule: the report is checked again without it; any other fault still refuses it.

**Decided for tomorrow's build (the operator, ~22:14: "the prediction and the recommendation may name the fixed settings the session
changed, and 'already run' compares those too"; ~22:27: "Plan the proper fix of the report form (settings outside the four main ones).
Build nothing for it").** Why (the operator's reading of the trial): its three final reports all predicted the four knobs at their defaults
with goodput_frac 0.55 to 0.63, a case run first and measured at 0.008, and recommended the same four defaults; their real result was a
fixed setting, reorderPkts 6144, which the report's prediction and recommendation cannot name. What the build would change:
1. **The form.** report.prediction.params and report.recommendation get, beside the knobs, `fixed`: the fixed settings the session changed
   (those of its simulations with fixed_changed, under --change-fixed on), each with a value in its allowed range. A fixed setting no
   simulation of the session changed is refused, so the report cannot name one it never tried.
2. **"Already run".** A simulation is the predicted case when its knobs and the fixed settings the prediction names are equal, and every
   fixed setting it does not name is at the brief's value. Today a simulation with fixed_changed is never the same case (loop.py tree_fault).
3. **The texts.** Item 7 of the instructions and the form's text for prediction.params say the same (O1 above): "a case no simulation has
   run yet", and that fixed settings the session changed may be named. Within 10,500 characters.
4. **Around it.** run_prediction.py (the practical answer's check) runs the predicted case with its fixed settings; the report's page shows
   them. The blind scorers' input: whether it shows the recommendation's fixed settings is a scoring question, the operator's (LIMITS).
5. **Checks.** With it off, stored sessions byte for byte (off-check). On: the trial's three final reports; s227's; a report naming a fixed
   setting the session never changed is refused; one naming reorderPkts 6144 when the session ran it is checked against that run.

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

### S3, a server per agent (the operator, 01-01 ~21:55: "I lean to option S3 ... because I want to give the researcher and the supervisor
### different local models, one on each GPU"). Plan only; nothing built.

**What S3 needs for two local models.**
1. **Start options:** `--researcher-server URL` and `--supervisor-server URL`, each from the fixed list (18000 on GPU 6, 18001 on GPU 7), kept
   in session.json beside each agent's model; a continued session keeps its own. Without them: 18000 for both, as today (byte for byte).
2. **The call path:** loop.py's one API (line 26) becomes one per agent; `called()` picks it by agent, as it already picks OpenRouter for a
   REMOTE supervisor. "--supervisor-model local" then means the supervisor's own server.
3. **Per server, per model:** the thinking limits (LOCAL_DRAFT, the room lines), the token counts (draft_count asks the server's tokenizer),
   the window (131,072 for both), and whether the server ends thinking (thinking_cut) are read from that agent's server.
4. **At the start:** both servers must answer with the model named for their agent and the 131,072 window, or the session does not start.
5. **Around the harness:** the page's New session form (a local model per agent maps to its server), its status and live view (two
   servers), the one-session-at-a-time rule (per server), start_two.py and lanes.py (a pair of servers), the guard (qwen4_guard.py, per
   server), resend.py (to the agent's own server), boot.sh (both servers after a reboot), the replay tools (the agent's server).

**What changes for two sessions at once.** With one model per GPU, every session uses both GPUs: each server carries one agent's calls of
both sessions. Today each GPU serves both agents of its own sessions. Last night's trial (trial-compact-1, 28 turns, 190 calls) spent
6,719 s in researcher calls and 12,013 s in supervisor calls, so the supervisor's server carries about two thirds of the busy time. The
shared picture's capped look lowers that (19 looks at a median of 90 s), but card, review, ground and test_look remain. Requests at once:
the supervisor's calls of one turn can go together (supervise_ahead), so a server may see several at once from each session; Qwen4 holds
10.91 requests of 131,072 at once on one GPU, Inkling 2 Mini 6.40. Each server's prefix cache then holds one agent's long requests only.

**A first mixed pair (Qwen4 and Inkling 2 Mini, each in both roles).** Two sessions at once, crossed:
- M1: researcher Qwen4 (GPU 6, 18000), supervisor Inkling 2 Mini (GPU 7, 18001);
- M2: researcher Inkling 2 Mini (GPU 7), supervisor Qwen4 (GPU 6).
Each GPU then carries one researcher and one supervisor stream, so the load is even. The brief is the operator's choice: both sessions on one
brief (the swap of roles is then the only difference), or the pair's two briefs (long-cable-multi-flow and long-cable-explore), crossed and
then mirrored (four sessions). Compared with: Qwen4 in both roles (s215-s228) and Inkling in both roles (tonight's pair on GPU 6). It needs
GPU 7 free of the long trial, S3 built and checked, and the page's choices for a local model per agent.
