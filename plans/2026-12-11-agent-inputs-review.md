# What the two agents are given: a pasted review, checked claim by claim (2026-12-11)

The operator pasted a review on 2026-12-11 ("Review very thoroughly to find out what researcher and supervisor given for working are good and
enough, clear, not redundant"). It was written outside this repository, from s078's 83 requests. Every claim below was checked against s078:
calls.jsonl (only what each agent was sent, `system` and `user`, and its answers), ledger.jsonl (draft records skipped), session.json, runs/,
and the harness's code. The researcher is the local Qwen model (Qwen3.8-Flash-Next-FP8), the supervisor DeepSeek V4 Flash on OpenRouter.

**In short.** Most of the review's counts reproduce exactly, and its main point holds: the supervisor judges measures it is never told the meaning
of, and the researcher's short calls lack the meanings and some cited records. Five claims are wrong or off: the window, `local_frac`, the
notes count, the probe's size, and the cost of fix 1. One proposal would undo an operator decision of 2026-11-22: fix 2, send only the cited
readings. The review missed the worst finding: the wrong "2 s" text made the supervisor send a test back three times. That is fixed (a223947).

## 1. The claims

✓ reproduces · ≈ right in substance, numbers differ · ✗ wrong · ? could not be checked

| # | Claim | | What the records show |
|---|---|---|---|
| R1 | 18 of the researcher's 32 requests have garbled characters | ✓ | 18 of 32. The cause, the supervisor's answers read as Latin-1, was fixed on 2026-12-10 (cf71472); the page shows them repaired (1ef9edb) |
| R2 | brief "window: auto", but the run's record says "window off" | ✗ | Not a contradiction. `auto` means "a window for dctcp and hpcc, none otherwise" (harness/rdma.py). All 13 runs follow it: run_info.txt gives window off for dcqcn and timely, bdp for dctcp and hpcc. No request contains "window off". The real gap is R4: the meaning of `auto` is not sent |
| R3 | brief mark levels 400/1,600 KB, really 100/400 KB | ≈ | The brief's values are right as configured: "KB at 100 Gb/s, scaled by the port's speed" (rdma.py; longcable.cc L1944 `scale = rate / 100e9`). Every port is 25 Gb/s, so marking really happens at 100 and 400 KB. Not a wrong fact: a missing meaning (R4) |
| R4 | 60 fixed settings as bare names and numbers; the harness holds a meaning for each | ✓ | 60 settings, raw JSON in the brief. rdma.py has a meaning for all 60 (7,334 characters together). The brief's prose describes a few (headroom, buffer, the notice) |
| R5 | none of the 14 restatement and repair requests has the measures' meanings | ✓ | 0 of the 14 measure meanings in any of them. All 18 replies carry all 14 |
| R6 | in 3 of 7 restatements a cited reading was not shown | ✓ | T1 (n=5), T1 (n=22), T9 (n=51). A fourth (n=71) lacked a cited note, N16 |
| R7 | nothing asks it to leave notes, and there is no place for them | ≈ | The observations "stay in the ledger", so a place exists, but they are framed as "what you read this turn", and nothing asks for notes for later. The notebook (part B, branch `notebook`) is this place |
| R8 | 84 sentences, 2 on the purpose, about 82% on the form | ≈ | Not reproduced: by my split, 62 sentences, 3 on the purpose (paragraph 2), 39 (63%) on the answer format, 8 on the supervisor's checks. The direction holds |
| R9 | 16 of 18 harness notes shown as raw text in braces | ≈ | 18 of 18 (`[N1] turn 1 note {"text": …, "part": …, "reason": …}`) |
| R10 | "whys" in the form, "guess" in the explanation | ✓ | True, but the same sentence defines it: "whys: your guesses of why…" (and each item has a field `guess`). Low risk |
| R11 | the request grows from 13,000 to 125,000 characters | ✓ | 13,177 to 125,017; the ledger is 111,172 of the last |
| R12 | the supervisor's reviews are 29% of the ledger text | ✓ | 30% (its review lines [G..]); with its rulings 37% |
| R13 | one decision rule appears 8 times in the last request | ✓ | H12's rule, the one sent back for the wrong "2 s" (S1) |
| S1 | 8 supervisor requests say "from 2 s to the end"; a run lasts 0.3 s | ✓, and worse | Also 7 of the researcher's requests, and 6 sessions in all (s069, s070, s073-s075, s078). In s078 it changed a decision (§2). Fixed |
| S2 | 8 supervisor requests have garbled characters | ✓ | 8 of 51; fixed as R1 |
| S3 | none of the 51 explains any measure | ✓ | 0 of the 14 meanings in any of the 51 |
| S4 | in turn 1 it guessed `local_frac`'s meaning wrongly | ? ✗ | Not in its answers: every turn-1 sentence of its answers that uses `local_frac` fits the real meaning (the goodput fraction of the flows within a site). If the claim rests on other text of the agent, it was not checked here: only answers are read |
| S5 | no explanation of the probe's column names | ✓ | The probe's text with its columns (2,306 characters) is in 0 of 51 |
| S6 | not told which rivals the harness allows, so it asked for refused ones | ✓ | n=13 suggested "Y1 or Y2" for the test of Y5's hypothesis. Y5 revises Y1 and Y4 revises Y2, and `competitor_problem` refuses a guess a later one revised. The researcher's repair request lists the allowed guesses; the supervisor's lists all |
| S7 | "repeats … and that one has its ruling" read two ways in one turn | ✓ | Turn 1: n=4 called a restatement of Y1 a repetition before any ruling existed; n=6 said "Since Y1 has not been ruled, this is a refinement rather than a repetition" |
| S8 | "about the same result" undefined; most refusals rest on it | ✓ | Used 3 times in the design request, defined nowhere; 7 of the 11 rounds not approved failed Consistent on it |
| S9 | Consistent bundles three checks | ✓ | one setting differs; the measure can see it; the competing guess is about the same result |
| S10 | the look step's sentence; nothing in 6 of 10 looks | ✓ count | 6 of 10 empty. The sentence ("a result that one of the guesses above is about is not unexplained in this sense") does what it was written for; no case is shown where it hid a finding that mattered |
| S11 | 55% of its text is readings, sent in full every time | ≈ | 49% by my count (the part "EVERY READING OF THE SESSION"), 50% with the cited records |
| S12 | the first probe result, about 6,000 characters, in 49 of 51 | ≈ | 49 of 51 ✓; about 10,800 characters (in n=4) |
| S13 | in first reviews the readings appear twice | ✓ | n=4, 6, 21, 23, 29 (the first reviews and ground reviews) |

## 2. What the review missed

- **The "2 s" text cost a test.** In turn 11 the supervisor sent the test of H12 back three times (n=65, 67, 69): "Honest fails because the
  measurement interval 'from 2 s to the end' is not within the 300 ms simulation". The test was then held. The harness computed the
  measurement right (tools.py: from measureFromMs, 0.1 s); only the words were wrong. They are now right: `_from_s`, a223947.
- **Every short call ran out of room.** All 7 repairs and 4 of the 7 restatements used their whole room before answering (6,000 tokens); so did
  5 of the 18 replies (16,000). The supervisor never did. The 2026-12-08 replay (checks/replay_cut) already tested more room. Given 48,000,
  restatements stopped on their own at a median of 6,540 and repairs at 16,313. The deciding fields changed no more than chance changes them.
  So "more room" (fix 4) is tested; the missing inputs are not.
- **Fix 2 undoes an operator decision.** Since 2026-11-22 the supervisor is given every reading the researcher is given (loop.py `_looked`).
  Before, it saw a cut selection. Honest asks whether "every value its rule compares … is already in the records you are shown". Sent only the
  cited readings, it would pass a test whose value already stands in an uncited reading.
- **The no-rival mode changes the list** (branch `no-rival`). S6 and S8 disappear, S9 shrinks to two checks, and the 9 ruling requests go
  (mechanical ruling). The notebook (branch `notebook`) answers R7.

## 3. The review's fixes, judged

| Fix | Judgement |
|---|---|
| 1. the supervisor gets the measures' and the probe columns' meanings | Agree, first. Costs about 4,400 characters (2,110 + 2,306), not 2,000 |
| 2. only the readings an item cites | Not as stated (§2). Safe saving: drop the second copy in first reviews (S13). A shorter form for the readings would need a replay first |
| 3. correct the wrong facts | "2 s" fixed (a223947), garbled characters fixed (cf71472, page 1ef9edb). Window and mark levels are right: send their meaning or effective value instead, e.g. each simulation's window, ECN and marking levels as run_info.txt has them |
| 4. feed the short calls | Agree for the cited records (R6) and the measures' meanings (R5, 2,110 characters). Room: tested 2026-12-08, no change in decisions; a repair took 286 s instead of 109 s |
| 5. the allowed rivals for the supervisor | Agree if rivals stay; moot in the no-rival mode. Cheap: the researcher's list exists |
| 6. tidy the researcher's ledger text | Notes as sentences (18 of 18) and each rule once: agree. One line per passed review: small gain, they are already short (median 288 characters, against 664 for the others). After the two branches: both change this text |
| 7. rewrite the four rules | "repeats": agree, needed in both modes. "Same result" and Consistent: after the no-rival decision. The look sentence: no evidence of harm |

Proposed order: (a) the supervisor's meanings (fix 1); (b) the short calls' cited records and meanings (fix 4, without room); (c) the settings'
meaning or effective values (fix 3, rest); (d) one copy of the readings in first reviews; (e) "repeats"; (f) after the branches are decided:
allowed rivals, "same result", the ledger's tidying. Each changes what an agent reads: replay stored requests before a session, one change at
a time (the local Qwen model on GPUs 6 and 7; the supervisor's replays are OpenRouter calls).

Done on 2026-12-11 while checking: the "2 s" text (a223947). Not done: every change in the proposed order; they are design changes to what
the agents read, and would mix into the tests of the two branches.
