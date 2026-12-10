# Plan (2) of the notebook sheet: the forced restatement (2026-12-10 sheet; written 2026-12-11)

The sheet's plan (2), "removing the forced rival and the forced restatement", is a plan with its risks, not built
(`plans/2026-12-10-notebook-replay-plan.md`). The operator's corrections of 2026-12-10: plan (1) (a separate call that
lists ideas) is dropped. The forced rival is the no-rival mode, which is built on its own branch `no-rival` (decision 3 of 2026-12-10;
`plans/2026-12-10-no-rival-mode-plan.md`, whose item 7 leaves the restatement to this plan). **This plan covers the
forced restatement only. No code was changed for it.** Line numbers are those of main 10db5fd.

## 1. What happens now

Only the arm "supervised" restates guesses (`RESTATE_GUESSES = True`, `loop.py` L1329). The comment at L2435 says why:
"2026-11-22, the operator, after s050 and s051: a refused guess took its hypotheses and the test down with it".

- `sort_out` asks `why_problem` (L2362) of each new guess what keeps it out, and who says so:
  - **the harness**: a part missing (result, guess); `worth` neither verify nor set_aside; `about` naming no record (or
    naming a guess); the chain rule (no record made since the researcher's earlier guesses is cited, unless the guess
    competes with one whose records it cites); `competes_with` or `revises` naming no live guess;
  - **the supervisor** (gate 0): its reading of the records the guess cites ends in a defect. `not_from_what_was_learned`
    is only a warning (`GROUND_WARNINGS`, L1327): that guess is accepted.
- A guess kept out comes back **once, in the same turn** (L2434): `restate_fn` (L3699) sends a short request to the
  researcher (`RESTATE_SYSTEM` L1330; the reason, the guess as stated, what was learned since its last guess, what was
  measured; with the notebook on, its latest notebook; the guess's own format; at most 12,000 tokens,
  `SHORT_CALL_TOKENS`).
- The restated guess is checked again: by the supervisor only when the supervisor refused it first, otherwise by the
  harness's checks alone. If it still fails, it is accepted all the same, as **contested** (`made_whole`, L2405, fills
  what is missing from the first statement). Its hypotheses and its test go ahead, so nothing falls with it.
- The record keeps `restated` (by whom, the reason, the guess as first stated) and `contested`. The LEDGER line says
  "[restated in the same turn: first not accepted by the <harness or supervisor>: <reason>; accepted as contested:
  <reason>]" (L624).
- A second attempt of the same turn gets the same restatement (`restated_cache`). A test whose guess was restated in
  that turn is reviewed again, on its own (`restated_since`, L1863). The figures are in `session_figures.guess_reviews`.

How often, in the 30 supervised sessions s044 to s078 (counted from the ledgers' `why` records):
- 564 guesses were stated;
- **119 were restated**: 71 after a refusal by the harness, 48 after one by the supervisor;
- 16 were still contested after the restatement (1 of them because the restatement could not be read).
- In s078: 28 guesses, 7 restated (3 by the harness, 4 by the supervisor), 1 contested.

So the restatement fixes most of what it is asked to fix: 103 of 119 passed the second check.

## 2. What to change: three options

**A (recommended): contested at once.** A guess kept out is accepted at once as contested, with its reason, and no
request is sent. This is what happens now to a restatement that still fails.
- Its hypotheses and its test go ahead.
- The reason stays in its record and in the LEDGER line: "[not accepted by the ...: <reason>; accepted as contested]".
- The supervisor's reading of it is a `review` record, as now.
- In its next turn the researcher reads both. It may then write a guess that `revises` it, or drop the hypotheses.

**B: refused for good**, as before 2026-11-22. Not proposed: it brings back the cascade of s050 and s051.

**C: restate only what is form.** Keep the restatement for the harness's form checks (a part missing, `worth`, `about`,
`revises`, `competes_with`), where one more request mends a slip. Accept at once, as in A, what concerns the content: the chain
rule and the supervisor's defects.

The change goes behind a switch, as the notebook and the no-rival mode do:
- `--restate on|off`, default on (as now);
- a new session starts with it, and `session.json` says `"restate": "off"` only when it is off;
- a continued session keeps what it started with.

What changes in each part, with the switch off (A):
- `sort_out` L2434: a branch beside the one that calls `restate` takes `made_whole(w, w)` with
  `"contested": [reason]` and `"contested_at_once": {by, reason}`. Nothing is sent. `made_whole` mends what it mends
  now (`worth`, `about`, `revises`). A guess with no result or no guess text is still refused, as it is now.
- The researcher's instructions, `LEAN_PROMPT` L2713: "A guess it does not accept comes back to you once, in the same
  turn, to restate;" becomes "A guess it does not accept is kept as contested, with its reason, which you read in your
  next turn;".
  - The chain sentence: the competitors version (as deployed) does not say "refused" and stays. The version without
    competitors says "is refused" and would say "is kept as contested".
- `RESTATE_SYSTEM` and `restate_fn` are not used in such a session.
- The supervisor:
  - its gate-0 request is unchanged;
  - no second reading of a guess, because there is no restatement;
  - `restated_since` finds nothing, so no test is reviewed again alone.
- The page: a guess's card and its hover box say "contested at once: <reason>" instead of "restated in the same turn";
  `guess_reviews` counts it apart.
- With the switch on, nothing changes. This is proved as for the notebook (`checks/notebook_off/notebook_off.py`): the
  texts of every brief in every arm, the LEDGER part of every stored session at every length, and scripted sessions
  with the old and the new harness, byte for byte.

## 3. Risks

1. **More flawed guesses stay.** Of the 119 restated, 103 passed when restated. With A, all 119 would have been
   contested, and their tests would run on a premise the harness or the supervisor had found wrong. The ruling of such a
   test then speaks about a guess that was never stated well. C keeps the cheap repairs of form.
2. **The chain rule loses its force within the turn.** A later guess that cites only old records would be kept
   (contested) instead of being sent back at once. s047 (five guesses in four turns, each from the baseline again) is
   what the rule was made for. Mitigations:
   - the next turn's request shows each such guess as contested, with its reason, in the LEDGER part;
   - C treats the chain rule as content, so it does not help here. If the chain rule matters most, C' (C, and the chain
     rule's refusals restated as well) keeps it in force: such a guess is mended by naming a newer record.
3. **The reason may go unread.** Now the researcher must answer it at once. With A it stands in the LEDGER among
   everything else. With the notebook on, the researcher can keep it in view by itself, but nothing makes it.
4. **Fewer requests.** Saved per guess kept out: one short request (up to 12,000 tokens) and, after a refusal by the
   supervisor, its second reading. In s078 that is 7 restatements and 4 second readings. Time and cost fall.
5. **Comparability.** The figures of sessions with and without the switch differ: restated against contested at once.
   Every figure and the page must say which mode a session ran in; the switch in `session.json` carries it.
6. **Interplay with the no-rival mode.** That mode keeps `competes_with` on guesses as an optional mark, so the chain
   rule's exception stays (decision 3). A guess that competes with another and cites one of its records is therefore
   not refused by the chain rule, with or without this switch. A session with no rival and no restatement has the fewest forced steps. It is also
   the least checked: test the two together before such a session.
7. **What a contested guess means later.** In main, a guess's `contested` is only recorded and shown (L624, L4332).
   The rulings' `contested` is about tests (L4075, L4087). So a contested guess is refuted like any other: a fair test
   of a hypothesis that follows from it fails, or the supervisor finds it does not fit a fair result. With A many more
   guesses would be contested. Should a ruling on a contested guess's test refute it, or only say "contested"? This
   needs the operator's choice before building.

## 4. If it is built

Tests:
- off/on byte for byte, as above;
- scripted sessions, one for each kind of refusal (a part missing, `worth`, `about`, the chain rule, `competes_with`,
  `revises`, a supervisor's defect, the warning-only defect), under A or C:
  - accepted, contested at once, with the reason;
  - no restatement request and no second reading (`calls.jsonl` steps);
  - the hypotheses and the test go ahead, and the next turn's request shows the reason;
  - the page shows "contested at once".

To check before building: `made_whole` leaves an invalid `competes_with` as it is. Today only a restatement that still
fails can carry one into the ledger; with A every such guess would. L2475 handles one case: a guess that competes with
a later guess of the same answer that was not accepted. Check the other cases, in the ledger and on the page.

Questions for the operator:
1. A, B or C (or C' with the chain rule)?
2. Should a ruling on a contested guess's test refute it (risk 7)?
3. Should the instructions keep saying that a guess may be kept as contested (A changes one sentence)?
4. Is `--restate on|off` the right name and default?
