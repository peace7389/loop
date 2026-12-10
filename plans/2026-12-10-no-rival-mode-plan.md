# A mode with no rival: the plan (2026-12-10)

The operator, 2026-12-10: "In harness/loop.py, the "supervised" arm makes every test name a rival (competes_with /
rival, rival_predicts) and the supervisor judges it. I want a mode with no rival at all. Do not change code yet; write
a plan. ... Keep: Follows, Honest, the rest of Consistent (one setting changed, the measure can see it), and the
harness's checks that need no rival. A ruling becomes: rule held = supported, rule failed = refuted. Old sessions must
still open as they were recorded. Make it a flag that a new session starts with, default off. Say what you are unsure
about."

No code was changed for this plan.

## How it was made

- A reader agent read the harness code (loop.py and the six other harness files that mention a rival). It did not
  open any session data.
- I read the viewer and the checks myself.
- I checked the claims below that the plan rests on against the code. Each is marked ✓ where it appears.
- Line numbers are those of main at cf71472.

## 0. The facts that shape the plan

- **Today no supervised session can run without a rival.** `COMPETITORS = True` (loop.py:1363 ✓) is a constant, not
  a flag. A new supervised session always gets competing guesses (L3598-3599 ✓). A continued session keeps what it
  started with (`flags.competitors`).
- **The "hypotheses" arm needs a rival too.** It has a free-text rival, checked by `rival_problem` from
  `experiment_problem` (L2138-2142 ✓). Only the plain arm has no rival, and it has no tests.
- **The cleanest shape is a second switch beside the first.**
  - Keep `COMP["on"] = True`. That keeps the boxes path: the three-box review `_review3`, the "cannot tell" fallback,
    the ground review's competitor version, and the rule that a test failing Consistent is held.
  - Add `COMP["rival"] = False` for the new mode. Every branch that is about the competing guess tests both.
- **Byte-for-byte when off.** Every existing text and constant stays exactly as it is. The no-rival texts are new
  constants, and every new parameter is a keyword whose default is "rival on". The checks that rebuild recorded texts
  (replay_cut, room_real, v2/replay_s063, notebook_replay) assert equality with these constants, so none of them may
  change. That covers QUESTIONS, QUESTIONS_AFTER, QUESTIONS_ASK, REVIEW3_SCHEMA, AGAIN3_SCHEMA, RULING3_SCHEMA,
  RULING3_ASK, LEAN_PROMPT, COMP_LEAN, REPAIR_SYSTEM(_COMP), SUPERVISOR and DEFECTS.
- **Two traps for a record without a rival:**
  - `shown()` L679 ✓ formats "Honest {honest}, Consistent {consistent}, Correct {correct}." from the review's body.
    A review without `correct` raises KeyError. `render()` runs every turn, so the session would stop with a harness
    error.
  - `shown()` L674 and L683 would print "your rival: None; under it: NONE".
- **A trap in the rulings.** `rule_on` gets the last test review only `if competitors` (L4075 and L4087 ✓). If the
  new mode turned that local off, rulings would lose `follows`. `guess_refutations` (L393-419 ✓) treats a missing
  Follows as a pass, so a guess could then be refuted through a hypothesis that did not follow from it.

## 1. The flag

- **loop.py:** `--no-rival on|off`, default off, in the style of `--draft` and `--judge` (argument parser L3554-3573).
  Resolved at L3594-3599:
  - a new session takes it from the argument, and a continued session from its flags, where absent means off;
  - a continued session refuses a different value, as `--arm` does (L3595-3596);
  - it is refused for any arm but "supervised", cleaning up the new folder as `refuse()` does (note that `refuse` is
    defined after L3599).
- **session.json:**
  - `"no_rival": true` is written only when the flag is on, so a default session's file stays as it is today;
  - "questions" becomes "follows, honest, consistent". Today's string omits Follows, which is a small fault of its
    own (section 10).
- **control.py `start_session` (L679-744):** a field `no_rival` for a new supervised session only. It is passed as
  `--no-rival on` (L727) and listed in the docstring at L17.
- **The New session form (viewer/evidence_run.js 6, 10, 40-43):** a switch "No rival: tests are judged on Follows,
  Honest and Consistent only", shown only for the arm "supervised", default off. It is sent only when on.
- **A session's page (evidence_setting.js 34, `FLAGS`):** one line for the switch, default "off".

## 2. The researcher's instructions and answer format

The no-rival text is a new tuple of replacements beside COMP_LEAN (L3407-3422). It goes through `limits_filled`
(L3437-3439) and the found-exactly-once check of `supervised_prompt` (L3446-3449).

| Place | Today | No-rival |
|---|---|---|
| LEAN_PROMPT L2712 (competitors: COMP_LEAN #1, L3408) | "your decision rule and its rival" | "your decision rule" |
| L2714 (#2, L3409-3411) | the four questions, Correct included | "by three questions: Follows, Honest, Consistent" |
| L2715 (#3, L3412) | "a guess is refuted when a fair test … fails, or when the supervisor finds that it does not fit a fair test's result" | without the fits clause; the rest follows the ruling decision (section 5) |
| L2722 (not in COMP_LEAN, so it stands in every supervised session) | "…if your guess were wrong and the nearest other explanation were right; a test whose outcome every explanation shares is sent back" | "…if your guess were wrong." No box checks the rest any more |
| L2728 (#8, L3421-3422) | the fields rival / competes_with and rival_predicts ("held is refused") | the rule's fields `for` and `decision_rule` only |
| L2729 | objections to a ruling | depends on section 5 (gone if the ruling is mechanical) |
| COMP_LEAN #4, #5 (L3413-3416) | shortenings with no rival content | the same, so that the two texts differ in rival content only |
| #6 (L3417-3418) | guesses get `competes_with`, and "A guess that something makes no difference names its cause." | that sentence stays; `competes_with` goes (but see question 4) |
| #7 (L3419-3420) | the chain sentence ends "…or competes with an earlier guess" | without that clause |
| the turn's text L4207-4208 (every mode) | "NEW IDS … (in from_why, competes_with, revises, …)" | without "competes_with, " |

The format:

- `supervised_format` L2746-2751 adds `competes_with` to the rules (pattern `^Y[0-9]+$`), rewords `rival_predicts`,
  adds `competes_with` to guesses, and makes every guess field required. In the no-rival mode none of this happens.
- L2752 keeps `["for", "decision_rule", "competes_with"|"rival", "rival_predicts"]`. In the no-rival mode it keeps
  `["for", "decision_rule"]`.
- schema.json L364-386 (the rival fields) stays as it is: `keep()` drops them.

Repair and restatement:

- `REPAIR_SYSTEM` L1336-1338 ("…the strongest rival you can think of…"), `REPAIR_SYSTEM_COMP` L1339-1341, chosen at
  L3997: a third text, "repair the rule, and the simulations only if they must change".
- `repair_schema` L3605-3608 requires `[decision_rule, rival|competes_with, rival_predicts, runs]`. In the no-rival
  mode: `[decision_rule, runs]`.
- `repair_user`:
  - L3953, the rule lines: the decision rule only;
  - L3967, the list of live guesses: none;
  - L3970, "a repair changes the rule, the guess it competes with and the simulations", written in every mode: "the
    rule and the simulations";
  - L3973-3975, the field sentences: dropped.
- A restated guess: `why_schema` (L3604) follows the format. `restate_fn` L3708 and L3712, and `sort_out` L2440, add
  or keep `competes_with` when `COMP["on"]`: they test the rival switch instead.

## 3. The harness's own checks

**Not called in the no-rival mode:**

- `competitor_problem` L435-461 (callers L1646, L3665, L3849, L3924). It refuses a rule whose competing guess is
  missing, not a guess, revised, refuted, the test's own guess, or paired with a missing or "held" prediction.
- `rival_problem` L2161-2170 at L3665, L3849 and L3924. The "hypotheses" arm keeps it at L2140.
- In `why_problem` (inside `sort_out`):
  - L2378, the refusal "A guess this one explains otherwise goes in competes_with";
  - L2382-2383, the chain exception for a declared competitor;
  - L2389, the "competitor" sentence;
  - L2390-2392, "competes_with must name a live guess".
- `ground_of` L1775-1779 and L1795: the competitor's own paragraph, and its dropped defect.
- `record_round` L3818: held when `missing` is set.
- L4329-4330: `from_feedback`.

**Kept, because they need no rival:**

- `rule_size_problem` L2153-2158;
- `lean_needs` L2875-2893: the simulations one rule compares differ in one setting only;
- `experiment_problem` with `lean=True` (L2077-2151): "the measure exists in every simulation the rule names"
  (L2135-2137);
- `trim` L2172-2245: "a rule naming only known results cannot fail" (L2217-2229);
- `bad_labels` L1346-1353;
- `measurement_problem` L129, `needs_problem` L271, `decided_by_little` L510, `values_before` L1874-1909.

## 4. The supervisor's review of a test

**The questions it keeps.**

- Follows: unchanged.
- Honest: unchanged.
- Consistent, today's text (QUESTIONS L1267 ✓): "does the rule test what the hypothesis claims, and only that? Pass
  only if the simulations it compares differ only in what the claim is about, its measure can see it, and the
  competing guess is about the same result; otherwise fail".
  - The no-rival text drops the rival clause: "…differ only in what the claim is about and its measure can see it;
    otherwise fail".
  - The same cut applies to the schema's `consistent_why` (L1284: drop ", and is the competing guess about the same
    result?") and to `consistent` (L1285: drop ", against a guess about the same result").

**What goes, all of it:**

- Correct: QUESTIONS L1268 ✓ ("HELD if the tested guess is true, FAILED if the competing guess is true"),
  QUESTIONS_AFTER L1271, REVIEW_QS and RULING_QS L1272, the schema's `if_tested`, `if_competitor`, `correct_why` and
  `correct` (L1286-1289) with the required list (L1277), AGAIN3_SCHEMA L1292-1296 (the follow-up question on a
  contradiction), QUESTIONS_ASK L1622-1624, and `clash_of` with its follow-up in `_review3` (L1698-1726).
- `missing`: the schema L1290, QUESTIONS_ASK L1624, the list of all guesses that exists for it (`guesses_text`
  L1630-1639, called at L1540 and L1841-1845), `review_or_cannot` L1680, `_review3` L1694, held at L3818,
  `held_note` L3835-3836, and the round's note L1541.
- The free-text rival boxes (`rival_is_weak`, `stronger_rival`, `under_rival`, `rival_outcome`, `doubt_if`) belong
  to the oldest path and are never reached. Old ledgers read them back (L680, L688, L1614, L1806-1808), so they stay.

**The new review.**

- A new three-question ask (Follows, Honest, Consistent) that keeps the feedback rules of L1624-1627.
- A new schema: a deep copy without `if_tested`, `if_competitor`, `correct_why`, `correct` and `missing`, with
  Consistent cut as above.
- `_review3`: questions (follows, honest, consistent); no `if_*`, `missing`, `competes_with` or `rival` keys; no
  follow-up question.
- The "cannot tell" fallback stays. Its prefilled answer (L1680) drops the `if_*` and `missing` fields.

**Decisions:**

- Approved when the three boxes pass. Today all four must pass and no Correct contradiction may remain (L1727).
- Sent back otherwise, for up to three rounds.
- In the last round: held if Consistent does not pass, contested otherwise. Held through `missing` cannot happen.

## 5. The ruling after a run: the main open question

Today (`_rule3` L1958-1989):
- the supervisor answers Honest, Consistent and Correct again with the result in hand;
- the test is fair only if all three pass;
- its result is accepted only where it matches the checks, otherwise it is inconclusive with `changed_by_harness`;
- it also says whether each guess fits the result (`fits`). This is how a competing guess is refuted "through a
  rival" (`guess_refutations` path A, L405-410 ✓).

"A ruling becomes: rule held = supported, rule failed = refuted" can be read two ways:

**(i) Mechanical: the harness writes the ruling from the check, with no supervisor call.** This is the plain reading,
and my recommendation. It needs:
- a ruling record written by the harness: `{for, experiment, result, checks}`, with `by: "harness"`;
- `standing_ruling` (L382) and the objection list (`ruled`, L2258) to accept it, otherwise no guess is ever refuted;
- objections switched off in this mode: the instruction (L2729) and the format (L2755-2757). There is nothing to
  object to;
- a decision on the cases where the check gives no plain held or failed (question 2).

What it loses: the supervisor's after-run reading ("the numbers show", "a fair test would…").

**(ii) The supervisor still answers Honest and Consistent after the run.** The result is supported or refuted only
if both pass, and inconclusive otherwise. This is today's rule without Correct, and the smaller change. But a held
rule can then end inconclusive, which is not "held = supported".

Either way:
- no `fits` and no `competes_with` in the ruling;
- a guess is refuted only through path B: every hypothesis from it was refuted, and the review found that it follows
  from the guess;
- the last test review reaches the ruling in every mode, which fixes the trap at L4075 and L4087;
- the objection answer's text at L2003 ("a rival that passes the rule too…") is reworded.

For (ii) only: RULING3_SCHEMA is changed in place when loop.py loads (L2995-3000 ✓), so a two-box ruling schema must
be built after that point.

## 6. The ledger text the models are shown

- `shown()` reads the session's mode, not the record's keys, so that old sessions get the same bytes. It must change
  at L674 and L679 (Correct, the KeyError) and at L683. L621's clause ", and no guess or test may name it as a
  competitor" tests the rival switch.
- These stay as they are: L622 "competes with Y", L637, L642-647, L654 (the fits sentence), L680 and L688 (old
  records). Without rival keys they print nothing.
- `render` (L729-734) needs no change.
- Records the harness writes in the no-rival mode:
  - the check record (L605) leaves out `rival` and `rival_predicts`, which it writes as null today;
  - `record_round` (L3821) stores `decision_rule` only;
  - L3825 drops the review's `rival: ""` (L1741);
  - the repair record (L4006) is `{for, round, decision_rule, runs}`.
- The supervisor's requests change at L1523, L1531, L1540-1541, L1841-1845, L1775-1779, L1932 and L1938-1940, in
  RULING3_ASK (if (ii)), and at L2003.
- The researcher's short calls: `restate_fn`, `repair_user` and REPAIR_SYSTEM (section 2), the refusal notes at
  L2378, L2389 and L2391, and the turn's text at L4208.

## 7. The viewer

The page reads the raw ledger. A no-rival session simply has none of `rival`, `rival_predicts`, `competes_with`,
`correct`, `missing`, `if_tested`, `if_competitor` and `fits`. Most places draw nothing when a field is absent. The
places that would say something false need a guard or a sentence that knows the mode. Old sessions keep every line
they have today: each change adds a branch for records without these fields, or reads the session's flag.

| Place | Today | In a no-rival session | Change |
|---|---|---|---|
| evidence_data.js 57, 65, 71, 104, 108 | each test carries `rival`, `rival_predicts`, `competes` | null | none |
| evidence_test.js 36, 44 (test pane), evidence_notebook.js 133 (notebook card), evidence_find.js 70 (lean detail), evidence_cards.js 119 (the test's line in a turn's record) | "Rival: …", or "competes with the guess Yn · under it the rule would have …" | guarded by `T.rival ?` and `T.competes ?` ✓: nothing drawn | none |
| evidence_notebook.js 95 (`supRounds`: the review rounds in the test pane, lean and full page) | "competes with the guess Yn" or "its rival: …", then "(the rule would hold or fail under it, it says)" | **would print "its rival: (the rule would fail under it, it says)"**: not guarded ✓ | draw that part only when the round's rule names a competitor or a rival |
| evidence_notebook.js 96-98, and the round line of a turn's record (evidence_cards.js, live since today) | the boxes; "the rule gives … under …"; "a competing cause that is none of its guesses"; "a stronger rival" | `EV.threeQ` skips a box the record lacks, so Correct is simply absent; the rest is guarded | none |
| evidence_cards.js 95 (the oldest review's line) | "its rival: …" | reached only by reviews without rounds, which a new session does not write | none |
| the ruling: evidence_cards.js (a turn's record), evidence_test.js 46 (test pane), evidence_notebook.js `supRuling` | the supervisor's ruling with "its three questions…" | (i): a ruling by the harness, so it is not the supervisor's | say in words "the rule held, so supported: this session has no rival", and check every verdict reader for a harness verdict in a supervised session |
| evidence_test.js 47, 131; evidence_notebook.js 208, 229-236 (`fitSpared`, `fitsRead`); evidence_chain.js 144 | what a ruling means for the two guesses; a guess refuted through `fits` | no `fits`: nothing drawn | none |
| evidence_test.js 60-69 (test pane) | the competing guess beside the tested one | not drawn | none |
| evidence_turns.js 44 | "the rival it weighed" | empty rows are dropped ✓ | none |
| evidence_research.js 11-53, 92-93 (research card, Compare tab) | "Makes predictions that could fail": n of N decision rules name a rival | **would say "this session was recorded before decision rules named a rival"**: false | read the flag: "this session ran without rivals (the operator's choice)" |
| evidence_run.js; evidence_setting.js 34 | the New session form; a session's switches | | the switch (section 1) |
| adrs_view.js 478, 620 (old pages) | the rival in their rule tables | guarded | none |

The search also matched "arrival" (adrs_view_full.js 826, 875, 967; brief_net.js 346; evidence.js 87). Those are
not rival uses.

## 8. Other files

- **session_figures.py:**
  - `competitor_figures` (L193-229) would run for a no-rival session, because its reviews have Honest. It would
    report a Correct row of 0 of 0, `refuted_by_competition`, `from_feedback` and `misses`.
  - Fix: list only the questions the reviews hold, and leave the competitor figures out where no review has Correct.
    Old sessions always have Correct, so their figures stay identical.
  - The docstring at L162 gets new wording.
- **text_audit.py** (L89-113): a fourth entry, with its own label so that its keys do not collide with the supervised
  arm's. It sets and resets the new switch.
- **fairness.py** L39 follows session_figures. export_session.py and check_objects.py need no change.
- **Checks:**
  - the scripted session's default supervisor answers (harness_checks/scripted.py L49-74) are chosen by the schema's
    required fields, so the new schemas need their own;
  - research_recount.py (29, 48, 73) and ev_readable.py (397-408) count the research card's rival row, so they need
    a no-rival case;
  - ev_supervised.py (7, 48, 51) holds old phrases of its scripted session.

## 9. Old sessions, and how to prove nothing changed for them

1. **Texts byte for byte with the flag off.**
   - Build every brief in every arm before and after, and compare the instructions and the format, as was done for
     A3.
   - Rebuild the requests of stored sessions (replay_cut, room_real, v2/replay_s063, notebook_replay). Each must
     equal its recording.
2. **The page.**
   - A probe of every turn's record and every test pane of the 30 supervised sessions, with identical HTML before and
     after.
   - The page checks: home, page, lean and supervised.
3. **Figures.** session_figures for every old session, identical before and after.
4. **The new mode, on a scripted session.**
   - A test approved, one sent back, one held on Consistent.
   - A rule that held and one that failed, with the rulings that follow.
   - A guess refuted through path B.
   - No KeyError in `shown()`.
   - Its page has no "its rival:", no "recorded before decision rules named a rival" and no "undefined".
5. **Length.** The reader's sketch of the no-rival instructions comes to about 9,689 characters, against 10,407
   today (two-hosts-open). The 10,500 limit lives only in the checks (test_supervised.py L32 ✓, test_stage5.py L548).

## 10. Order of the work, once the operator says go

The work is done on a branch `no-rival`, one commit per stage, pushed (the standing rule). Nothing is deployed and no
session is started without the operator's word.

| stage | what | checks |
|---|---|---|
| 1 | the flag: loop.py, session.json, control.py, the form, the page's list of switches; `COMP["rival"]`; no behaviour yet | 9.1 |
| 2 | the researcher's texts and format, repair and restatement; the rival checks off in the mode | 9.1, text_audit, 9.5 |
| 3 | the three-box review and its decisions; `shown()` by mode | 9.1, 9.4 (reviews) |
| 4 | the ruling ((i) or (ii)); refutation through path B only; the review always passed to the ruling | 9.1, 9.4 (rulings, refutation) |
| 5 | the page, session_figures, the checks | 9.2, 9.3, 9.4 (page) |

## 11. What I am unsure about (for the operator)

1. **The ruling: mechanical (i) or two boxes (ii)?** I recommend (i), the plain reading of "rule held = supported,
   rule failed = refuted".
2. **Under (i), the cases without a plain held or failed:**
   - a rule the harness could not check ("not checked", L600-604 ✓: a simulation it names gave no value): today the
     ruling can then only be inconclusive (supported needs every check held, refuted needs a failed one; `_rule3`
     L1973-1974). Proposed: inconclusive, written by the harness;
   - several rules for one hypothesis: proposed supported if every rule held, refuted if any failed, and inconclusive
     otherwise, as the harness already requires of the supervisor's result today;
   - a rule decided within the tolerance (L606): it follows its check, held or failed;
   - a test run "contested", that is with Follows or Honest still failing in round 3: proposed "inconclusive
     (contested)", because "supported" would rest on a test the supervisor did not pass.
3. **fits:** the operator named `fits_competitor`. If `fits_tested` stayed, a guess whose rule held could still be
   refuted, against "held = supported". I propose to drop `fits` entirely.
4. **`competes_with` on guesses:** dropping it is the plain "no rival at all", but it also removes the chain
   exception (L2382-2389, `ground_of` L1775-1795). A second explanation of an earlier result would then need a newer
   record to cite, or its ground review fails it ("not from what was learned"). The alternative keeps the field on
   guesses, as "another explanation of the same result", with no test naming it. I lean to dropping it, and I am not
   sure.
5. **The L2722 sentence** ("the nearest other explanation"): it is not in the operator's list. I counted it as rival
   content.
6. **Supervised arm only:** the "hypotheses" arm keeps its free-text rival.
7. **Overlap with the notebook sheet's plan (2)** ("removing the forced rival and the forced restatement"): this plan
   covers the rival half. The forced restatement stays here, and can be the other half of plan (2).
8. **The freed room:** the no-rival instructions are about 700 characters shorter. The operator decides the limit
   after part A, so this plan does not spend it.

## 12. Seen on the way, not fixed (no code change was asked for)

From the reader's report; I have not checked these myself:
- L2001 shows the supervisor "Defect: ." for a boxes ruling, in the objection request;
- session.json's "questions" string omits Follows;
- session_figures L170 counts `held_note` notes as `refused_by_harness`.
