# A pasted review of what the agents are sent, against the operator's four principles: checked (2026-12-12)

The review (Claude chat, 2026-12-12, repository at 7da6806 = an s083 snapshot; the harness the same as the baselines' with every switch off) read
every request of s080 to s082 (165 calls). Checked here from calls.jsonl's requests and token counts and the ledgers; no thinking was read, so
the review's claims about what the agents named in their thinking are not checked. Nothing was changed: s083 is running, and the operator decides.

## Checked true
- The table of the eight kinds of call: every count, fixed-text size, message size (smallest / middle / largest) and thinking-cut count, exactly.
- The supervisor never gets the task sentence (0 of 103 requests; the researcher's replies 35 of 35) nor the meanings of the fixed settings
  (0 of 103; the researcher's replies 35 of 35). The second is item 1 of the after-baseline list.
- The researcher gets no list of where things stand; the supervisor gets "THE RESEARCHER'S GUESSES SO FAR" and "THE RULINGS SO FAR".
- Approvals in the ledgers: 69 guess approvals (the review: 65) and 29 test approvals (29).

## Corrections and context
1. "One sentence that the measures start at 100 ms": already said three ways (the description: "the measures count from 100 ms to the end";
   measureFromMs: "what comes before is the start-up"; every output's meaning). Missing is a pointer to LOOK at the start-up. The picture (s083,
   running) shows the start-up to both agents (goodput every 25 ms from 0 ms, drops before and after 100 ms): the researcher half of fix 1 is
   in part what s083 tests, and should wait for its result.
2. More thinking room for repairs: tested 2026-12-08 (checks/replay_cut): with 48,000 tokens repairs stopped on their own at a median of
   16,313, the deciding fields changed no more than chance, a repair took 286 s instead of 109 s. "12 of 12 cut" is real; no cost of it is shown.
3. The supervisor's every reading in every call is the operator's decision of 2026-11-22: it lets Honest check that a test does not re-measure a
   value already in any reading. The repeats inside one message (a record under two guesses and in the readings; the guesses listed twice) are
   safe to remove: item (d) of the 2026-12-11 review's order, not done.
4. Approvals as one word: the 2026-12-11 review judged it a small gain (median 288 characters a record); the review's 14 % of the last turn's
   ledger is more than that suggested.
5. The task for the supervisor is a change of role: its instructions say "you do not help it to find anything". With the task it could judge
   whether a finding matters to the question; it could also start to steer.
6. Shortening the old ledger is not the ledger-format-2 the operator declined on 2026-12-10 (that changed the file, not what the agents read).
   Principle 4 found no harm from size, so its gain is unproven; replay first, as the review says.

## Missing from the review
The baselines' scores: all three missed the same three key points (the start-up cut, the drops before 100 ms, the climb), and all three blamed
reordering. That is a failure of what was looked at, not of how much was read: evidence for fix 1 over fixes 2 to 5, and the answer key is the
measure of any change.

## Proposed order (after the picture's session or sessions; one change at a time, each with its check against the baselines)
(a) the supervisor: the fixed settings' meanings, and the task if the operator wants the role changed; (b) the researcher's "what to look
for", only if the picture does not already reach the key points; (c) each record once in a supervisor request, one list of guesses;
(d) shorter approvals in the researcher's ledger; (e) the old ledger as one line a record plus where things stand, replay first;
(f) the fixed instructions' 2,000 characters. Not proposed: more room for repairs (tested 2026-12-08).
