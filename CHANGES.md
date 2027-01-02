# CHANGES: a record of changes and faults

The operator, 2027-01-02 ~00:27 (in plans/autopilot.md): every change gets a C entry, written in the same push as the change, and every fault
an F entry, written when the fault is found and before its fix. Entries are numbered and listed newest first. They are never rewritten: a
wrong entry gets a line "corrected by <number>".

Every number carries a mark: [measured] (a run or a check produced it), [code] (read from code or a diff) or [reading] (my interpretation).

Numbering: the entries filled in from plans/autopilot.md and the commits (2026-12-20 to 2027-01-02 00:25, before the rule arrived at
00:25:14) are C1 to C81 and F1 to F42, filled in 2027-01-02 01:31. C82 to C299 and F43 to F99 stay empty. The entries written with their
change start at C300 and F100.

## Written with the change (from 2027-01-02 ~00:27)

### C308 · 2027-01-02 21:14 · setting: lanes.py's STOP (WAITING 4, option (iv)), at the operator's GO of 21:11:31
- **what:** checks/two_sessions/STOP, absent -> present (written 21:12:59, one line that names the GO). lanes.py (pid 2294571) saw it at
  21:13:18, logged "STOP is there: nothing more starts (running sessions are left to end)" and ended [measured: lanes.log, ps].
  s241 (pid 3360568) and s242 (pid 3360799) run on: their parent is the page server (control.py, pid 725926), not lanes.py [measured].
- **why:** the operator's GO of 21:11:31, item 1: "Set STOP first. Let currently running sessions finish normally. Confirm that no
  further automatic pair will start." Its base (plans/2027-01-02-analysis-go-review.md) answers WAITING 4 with "option iv for now" and
  replaces the instruction to keep GPU 6 occupied.
- **touches:** lanes.py only. The file is untracked (as chain.py's STOP). GPU 6's server stays up and stands idle once s241 and s242
  end; GPU 7's server stays up too.
- **assumes:** nothing else starts a session [code and measured]: the runner is held by checks/autopilot/PAUSE (since 2026-12-30
  19:33); chain.py by checks/explore_sessions/STOP; after_pair.sh, trial30*.sh and start_A.sh do not run (process list, 21:13); cron
  holds only boot.sh at reboot (the model server, the live server and the runner; no lanes) and the watchdog. lanes.py, started again,
  refuses while STOP exists (its main()).
- **checked by:** lanes.log 21:13:18 and the process list at 21:13:24. **Not checked:** a reboot itself (only boot.sh was read).
- **where:** this machine, checks/two_sessions/STOP. **live from:** 21:13:18. **undo:** delete STOP (the operator's word only), then
  start lanes.py with its command of 2027-01-01 20:47.

### F111 · 2027-01-02 19:27 · s240 lost both free last turns at the window; its report came on the second try of its budget turn with 1,791 tokens to spare
- **seen:** 19:25:09, lanes.log: "ENDED s240 (long-cable-explore; all simulations used, report given in the last turn; 206 min after
  its start)". Turns 15 and 16, its two free last turns, end in M1 and M2, each "empty content or finish_reason=length". The session
  had 17 turns, 14 of 14 simulations, 34 findings and its report (R1, 19:25:02) [measured].
- **root cause:** F104's. Evidence from calls.jsonl, numbers only [measured]:
  - Turn 14 (1 simulation left): n85 was sent at 112,217 tokens. It spent 16,052 tokens before the answer, the most allowed, so the
    harness asked for the answer in a request of 128,269 tokens, which left 2,803. The window cut it. Its retry, n86, ended normally
    at 129,072.
  - Turn 15: n92 and n93 each read 117,822 tokens and were cut at 131,072 (13,250 written each).
  - Turn 16: n94 and n95 each read 118,018 tokens and were cut at 131,072 (13,054 written each). n94 spent all 13,054 before any
    answer.
  - Turn 17, the budget turn: n96 read 117,728 tokens and was cut at the window (13,344 written). The second try, n97, read 117,728,
    wrote 11,553 (7,424 before the answer) and ended normally at 129,281 tokens, with the report (11,324 characters).
  - No blank run: the longest run of blank characters in any of s240's answers is 137 (a count). Confirmed from the sizes.
- **cost:**
  - Two free last turns, and six cut calls, 680 s of GPU 6 [measured].
  - The report came with 1,791 tokens (1.4% of the window) to spare.
- **fixed by:** open (question 4 in WAITING, plans/autopilot.md).
- **lesson:** F104's. Every session lanes started since s233 lost turns at the window or its report. Of the eight, four have no report,
  and three of the other four (s237, s239, s240) gave it with under 2% of the window to spare [measured: F104 to F111].

### C307 · 2027-01-02 19:12 · fix (of this record): the time of F110
- **what:** F110's time, "19:12" -> 19:11. Its commit 75b1b0d8 is at 19:11:06 [measured: the commit].
- **why:** F101's fault again. I wrote F110's time ahead of its commit, by estimate, against C305's rule: an entry's time comes from the
  clock, by the command that commits it.
- **touches:** only this record, and in the same push the notes' three "19:12" labels (plans/autopilot.md, not part of this record).
  **assumes:** nothing. **checked by:** `git log` of 75b1b0d8. **where:** main, this commit. **live from:** now.

### F110 · 2027-01-02 19:12 · s239 lost turn 6 to blank runs and its second free last turn at the window; its report came on the third try with 2,223 tokens to spare
- **seen:** 19:05:57, lanes.log: "ENDED s239 (long-cable-multi-flow; all simulations used, report given in the last turn; 187 min after
  its start)". Turns 6 and 17 end in M1 and M2, each "empty content or finish_reason=length". The session had 18 turns, 14 of 14
  simulations, 45 findings and its report (R1, 19:05:52) [measured].
- **root cause:** F1's in turn 6, F104's in turns 15, 17 and 18. Evidence from calls.jsonl, numbers only [measured]:
  - Turn 6 (9 simulations left): n30 and n31 each read 57,617 tokens and wrote 32,000, the most a reply may write (max_tokens). Their
    answers were 80,323 and 84,454 characters, 95% blank, with one run of 75,703 and 79,387 blank characters. These are F1's blank
    runs: GPU 6's server runs without the no-blanks option.
  - Turn 15: n74 read 120,544 tokens and was cut at 131,072 (10,528 written). Its retry, n75, ended normally at 127,447.
  - Turn 17, the second free last turn: n88 and n89 each read 120,955 tokens and were cut at 131,072 (10,117 written each). n89 spent
    all 10,117 before any answer.
  - Turn 18, the budget turn:
    - n90 ended normally (120,682 read, 8,792 written), but the harness refused its report. Its note in the next request: "report.
      prediction: this case was already run (S9): choose one no simulation has run yet".
    - n91 read 120,735 tokens and was cut at the window (10,337 written).
    - The third try (C2), n92, read 120,735 tokens and wrote 8,114, of which 4,293 came before the answer. It ended normally at
      128,849 tokens, with the report (11,087 characters).
  - No call of turns 15 to 18 had a blank run (a count). Confirmed from the sizes. A program counted the blank characters and printed
    only counts.
- **cost:**
  - Two turns: turn 6 and turn 17 (one of the two free last turns). No simulation was lost: turn 7 began with the same 9 left.
  - Six cut calls: 535 s for the two blank ones, 359 s for the four at the window, 15 min of GPU 6 in all [measured].
  - The report came on the last try the harness gives, with 2,223 tokens (1.7% of the window) to spare.
- **fixed by:** open (question 4 in WAITING, plans/autopilot.md; its option (v) would end the blank runs).
- **lesson:** a report that a check refuses uses one of the three tries. Near the window the next try is cut, so the last try decides
  [reading].
- corrected by C307 (its time)

### F109 · 2027-01-02 15:59 · s237 lost both free last turns at the window; its report came on the third try with 1,251 tokens to spare
- **seen:** 15:57:47, lanes.log: "ENDED s237 (long-cable-multi-flow; all simulations used, report given in the last turn; 181 min after
  its start)". Turns 14 and 15, its two free last turns, end in M1 and M2, each "empty content or finish_reason=length" [measured].
- **root cause:** F104's. Evidence from calls.jsonl, numbers only [measured]:
  - n87 to n90 (turns 14 and 15) each read 122,540 or 122,541 tokens and wrote 8,531 or 8,532: 131,072 each.
  - In turn 16, the budget turn, n91 and n92 read 122,227 and were cut the same way.
  - The third try (C2), n93, read 122,227 tokens and wrote 7,594, of which 3,895 came before the answer. It ended normally at 129,821
    tokens, with the report (10,629 characters).
  - No blank run in these calls (a count). Confirmed from the sizes.
- **cost:**
  - Two free last turns (the turns after the simulations, before the budget turn), and six cut calls, 399 s of GPU 6 [measured].
  - The report came by 1,251 tokens, on the last try the harness gives.
- **fixed by:** open (question 4 in WAITING, plans/autopilot.md).
- **lesson:** F104's. A report that comes on the last try, with 1% of the window to spare, was close to lost.

### F108 · 2027-01-02 15:48 · s238 ended with no report: its last two turns were cut at the window, two replies in blank runs (F104's and F1's causes)
- **seen:** 15:46:41, lanes.log: "ENDED s238 (long-cable-explore; all simulations used, no usable report; 170 min after its start)".
  Turns 14 (the last free turn) and 15 (the budget turn) end in M1 and M2, each "empty content or finish_reason=length". The session
  had 15 turns, 14 of 14 simulations, 29 findings and no report [measured].
- **root cause:** F104's and F1's together. Evidence from calls.jsonl, numbers only [measured]:
  - Each of the five calls of turns 14 and 15 (n64 to n68) read 115,982 or 115,839 tokens and ended at the window: 131,072 each, with
    15,090 or 15,233 written.
  - n64's answer was 60,315 characters, 98% blank, with one run of 58,998 blank characters. n67's was 18,809 characters, with one run of
    8,326. These are F1's blank runs: GPU 6's server runs without the no-blanks option (C71 put it on the trial server only).
  - n65 and n68 spent nearly all their room before the answer (15,090 of 15,090 and 15,082 of 15,233 tokens). n66 had begun an answer
    with no blank run (10,011 characters) when the window ended.
  - Confirmed from the sizes. A program counted the blank characters and printed only counts.
- **cost:**
  - s238's report: 2 h 50 min of GPU 6 for 29 findings and no report. A session with no report is not scored.
  - Of lanes' last five sessions, four have no score (s233, s234, s235, s238), and one ran three simulations short (s236).
- **fixed by:** open (question 4 in WAITING, plans/autopilot.md). The blank runs would end with C71's option on GPU 6's server, a server
  change.
- **lesson:** near the window the two faults add up. A blank run takes the last room a reply had.

### F107 · 2027-01-02 12:57 · s235 ended with no report: the ledger limit again (F105's cause)
- **seen:** 12:55:57, lanes.log: "ENDED s235 (long-cable-multi-flow; ledger too large; 190 min after its start)". Its note N79
  (12:55:43) says "loop stopped by the harness: the rendered ledger is 102287 tokens, over the limit of 100000". The session had 16
  turns, 13 of 14 simulations, 24 findings and no report [measured].
- **root cause:** F105's. Its last researcher call (n92, turn 16) read 120,059 tokens and ended normally. Four of its 95 calls ended at
  length (n67, n76, n86, n91) [measured]. Confirmed.
- **cost:**
  - s235's report. The multi-flow scorer skips it (score_mf.log 12:56:59): 3 h 10 min of GPU 6 for 24 findings and no report.
  - Of lanes' last four sessions, three have no score (s233, s234, s235). The fourth ran three simulations short (s236, F106).
  - lanes.py started s237 and s238 at 12:57:00/01 with the same setup [measured].
- **fixed by:** open (question 4 in WAITING, plans/autopilot.md).
- **lesson:** before s233 neither limit had cost a report; now three of four sessions in a row lost one. The record's size at the end
  varies within one setup, and these four all came near the limits.

### F106 · 2027-01-02 12:41 · s236 lost three turns in a row at the window (F104's cause), then gave its report in the report turn
- **seen:** 12:39:48, lanes.log: "ENDED s236 (long-cable-explore; 3 turns in a row without a usable answer, report given in the last
  turn; 174 min after its start)". Turns 14, 15 and 16 each end in a harness record "empty content or finish_reason=length" (M1 to
  M3). Turn 17, in report mode, gave the report [measured].
- **root cause:** F104's. Evidence [measured]:
  - Each of the six calls of turns 14 to 16 (n72 to n77) read 118,207 to 118,239 tokens and wrote 12,833 to 12,865 before the window
    ended: 131,072 each. n76 had begun the answer (871 characters).
  - The report turn's call n78 read 118,374 tokens, wrote 7,077 and ended normally.

  Confirmed from the sizes.
- **cost:**
  - Three turns and three simulations: s236 used 11 of its 14 simulations, and its last turn could give only the report.
  - The supervisor said no ("it said no in a last turn, which takes only the final report").
  - The six cut calls took 636 s of GPU 6 [measured].
  - Its score, when it comes, is for a session cut short by three simulations.
- **fixed by:** open (question 4 in WAITING, plans/autopilot.md).
- **lesson:** the same cause costs turns before it costs the report. A turn cut twice is lost whole, though the next request is no
  smaller.

### F105 · 2027-01-02 09:52 · s234 ended with no report: the harness's ledger limit stopped it before its last simulation
- **seen:** 09:44:33, lanes.log: "ENDED s234 (long-cable-explore; ledger too large; 176 min after its start)". The ledger's note N75
  (09:44:14) says "loop stopped by the harness: the rendered ledger is 100808 tokens, over the limit of 100000". The session had 12
  turns, 13 of 14 simulations, 28 findings and no report [measured].
- **root cause:** F17's growth, met here by the harness's own limit.
  - `LEDGER_TOKENS = 100_000` (loop.py line 36) is checked before each turn. When the ledger is over it, the loop ends with "ledger too
    large" and asks for no report [code: loop.py near line 8190; HARNESS_SPEC.md lines 1255 and 1774].
  - The limit dates from the first snapshot (e10e6912, 2026-11-11). s234 is the first session of s002 to s234 that it stopped
    [measured: every ledger]. Confirmed.
  - The limit counts the ledger alone. s233's requests read 116k to 120k tokens in turns 15 and 16, yet the limit did not stop it before
    turn 16. So the rest of such a request is about 19k tokens or more [reading, from the sizes in F104].
- **cost:** s234's report. The explore scorer skips it (score_f2.log 09:45:29, "s234: no report, so nothing to score"): 2 h 56 min of GPU
  6 for 28 findings and no report. With s233 (F104), both sessions of the pair are lost.
- **fixed by:** open, the operator's choice (question 4 in WAITING, plans/autopilot.md).
- **lesson:** neither limit, the window or LEDGER_TOKENS, leaves room for the report, so each ends a long session with none. A limit
  that ends a session should leave it its report, and should count the whole request, not the ledger alone.

### F104 · 2027-01-02 09:43 · s233 ended with no report: its last two turns were cut at the 131,072 window (F17's cause, now a lost report)
- **seen:** 09:39:30, lanes.log: "ENDED s233 (long-cable-multi-flow; all simulations used, no usable report; 171 min after its start)".
  The ledger's last two turns end in the harness records M1 (turn 15) and M2 (turn 16), each "empty content or finish_reason=length".
  There is no report and no agreement record [measured].
- **root cause:** F17's. The researcher's requests grow with the record and leave too little room to write. Evidence from calls.jsonl,
  numbers only [measured]:
  - Turn 15, the last free turn. n76 read 116,324 tokens and wrote 14,748, all thinking: 131,072 in all. Its retry n77 ended normally
    (11,684 written). In round 2, n78 and n79 each read 119,644 and wrote 11,428, all thinking: 131,072 each.
  - Turn 16, the budget turn, asked three times (THIRD_TRY, C2). n80, n81 and n82 each read 119,365 and wrote 11,707: 131,072 each.
    n80 and n81 had begun the answer (5,473 and 12,800 characters).
  - The thinking limit is 16,000 tokens (draft_limit in each call's usage), and the harness's "write the answer now" comes only at that
    limit. After reading, 11,428 to 14,748 tokens were left, so the window ended first and no answer was finished.
  - A retry sends the same request, so the third try cannot make room. Confirmed from the sizes.
- **cost:**
  - s233's report. The multi-flow scorer skips it (score_mf.log 09:40:27, "s233: no report, so nothing to score"), so s233 is a lost run:
    2 h 51 min of GPU 6 for 23 findings and no report.
  - It is the first of s200 to s233 to lose its report this way [measured: each session's stop line in checks/sessions/].
    Other researcher calls cut at the window: s217 2, s221 1, s224 1, s228 1; each of those sessions gave its report.
  - s234 (long-cable-explore) came close to the same. At turn 12, with 2 simulations left, its n68 thought 16,006 tokens, and the answer
    request then read 128,852 with 2,220 tokens left, so it was cut. Its retry n69 read 112,807 and ended normally [measured]. s234 then
    ended at 09:44:14 with no report, by another limit (F105).
- **fixed by:** open, the operator's choice (question 4 in WAITING, plans/autopilot.md). C46 (--compact-record, merged, off by default)
  keeps requests under 99,072 tokens as first sent. lanes.py's sessions run with it off.
- **lesson:** a request must leave room for the thinking limit and the answer together. A retry of the same request cannot make that room.

### F103 · 2027-01-02 03:41 · start_A.sh counts calls a second apart as made at once, so its "requests at once" are too high
- **seen:** 03:38, `start_A.sh --dry` (read-only, before after_pair.sh runs it): "requests at once, measured: researcher 2, supervisor 5,
  a session 5". The supervisor's 5 comes from trial-picture-ts30-2.
- **root cause:** calls.jsonl's "at" is a call's end written to the whole second (`time.strftime("%Y-%m-%dT%H:%M:%S")` in loop.py's
  ask and called_together), while "seconds" has tenths [code]. start_A.sh takes a call's start as at minus seconds, so a call sent just
  after another ended can seem to start up to a second before that one ended. Evidence [measured]: ts30-2's peak of 5 is n94 (a look,
  alone, ended "02:48:13") with n95 to n98 (four cards made together, computed starts 02:48:12.5 to 02:48:12.8). Counting only overlaps
  longer than a second: researcher 1 (not 2), supervisor 4 (not 5), a session 4 (not 5); in trial-picture-ts30-1 the supervisor 1 (not
  2). The calls' own "together" field gives the same: researcher 1, supervisor 4. Confirmed.
- **cost:** the numbers told at 00:41 (researcher 2, supervisor 3, a session 3) had the researcher's 2 wrong: it is 1 [measured].
  Tonight's decision is not changed [measured: the corrected numbers]: two of A's sessions would put 12 requests on GPU 7 (the running
  sessions 3 and 4, then A's 1 and 4), which holds 10.91; as start_A.sh counts, 15. So A starts none either way, and after_pair.sh takes
  the operator's fallback for a failed start (answer 3 of ~00:05). Question 3 in WAITING.
- **fixed by:** open. start_A.sh stays as it is: after_pair.sh runs it within minutes. The fix (count only overlaps longer than a second,
  or the "together" field) waits for A's next start, if the operator wants one.
- **lesson:** a time written to the whole second cannot order two events less than a second apart: count only overlaps longer than the
  rounding, or use the record's own count.

### F102 · 2027-01-02 01:31 · a snapshot commit left a file staged in the trial worktree, so git refused the S3 merge
- **written late:** the fault was found at 00:36, after the rule (00:25:14), and this entry comes after its workaround, against the rule.
- **seen:** 00:36, merging s3-servers into trial-missing: "error: Your local changes to the following files would be overwritten by
  merge: sessions/trial-picture-mf30-2/live_call.json".
- **root cause:** the trial worktree's index held a staged version of that file, and git merge refuses any staged change [code: git's
  rule]. Why it was staged is not confirmed. My reading: snap_trial.sh runs `git add` and then `git commit -- path`, and the file
  changes between the two.
- **cost:** one failed merge. Under the lock, the file's index entry was reset to HEAD (the file itself untouched), and the merge went
  through a minute later (79b8ca1d).
- **fixed by:** open. snap_trial.sh is unchanged, so the next merge into a worktree with a running committer may meet it again.
- **lesson:** under the lock, check `git diff --cached` before merging into a worktree where a committer runs.

### C306 · 2027-01-02 00:50 · fix (of this record): the operator's messages that entries cite, with their real arrival times
- **what:** the entries cite the operator's messages by their labels in plans/autopilot.md. Those labels were my estimates. The real
  arrival times, read from the session's transcript [measured], are:
  - "~00:00" (the GO for S3 and A/B/C; cited by C300, C301, C302): 2027-01-01 23:54:14.
  - "~00:05" (the answers to the three questions; cited by C303): 2027-01-01 23:57:43.
  - "~00:22" (the Inkling check; cited by F100): 2027-01-02 00:19:46.
  - "~00:27" (the record rule; cited by the header): 2027-01-02 00:25:14.

  The notes keep the labels as the messages' names, with the arrival time now beside each.
- **why:** the same fault as F101: times written from estimates.
- **touches:** only this record and the notes' labels. **checked by:** the transcript's queue times of each message. **where:** main,
  this commit. **live from:** now.

### C305 · 2027-01-02 00:48 · fix (of this record): the time of C304
- **what:** C304's time, "00:50" -> 00:48. Its commit 523a5005 is at 00:48:06 [measured: the commit].
- **why:** F101 again: C304 itself was written with an estimated time. From this entry on, an entry's time is filled in from the clock by
  the command that commits it, the moment before the commit.
- **touches:** only this record. **assumes:** nothing. **checked by:** `git log` of 523a5005. **where:** main, this commit.
  **live from:** now.

### C304 · 2027-01-02 00:50 · fix (of this record): the times of C300, C301 and C303
- corrected by C305 (its time)
- **what:** the times, before -> after:
  - C300: "~00:50" -> 00:37. The S3 commit d8ec0aed is at 00:36:24 and the merge 79b8ca1d at 00:37:03 [measured: the commits].
  - C301: "00:35" -> 00:38. The file trial30s3.sh was written 00:38:33 [measured: the file].
  - C303: "00:50" -> 00:45. The first push 602afc9b was at 00:45:42 and the commit 3ed17efa at 00:47:06 [measured: the log and the
    commit].
- **why:** F101.
- **touches:** only this record. **assumes:** nothing. **checked by:** `git log` and `ls` of each. **where:** main, this commit.
  **live from:** now.

### F101 · 2027-01-02 00:48 · CHANGES.md: three entries' times were wrong
- **seen:** 00:48, when the commit times were read against C300, C301 and C303.
- **root cause:** I wrote each time from my estimate before the push, instead of reading it from the commit or the file afterwards.
  Confirmed (the commits' and the file's times).
- **cost:** none beyond the three times, which C304 states.
- **fixed by:** C304.
- **lesson:** read a time from the commit or the file, never estimate it.

### C303 · 2027-01-02 00:50 · new: the watchdog (cron every 15 min; status on branch `status`; at most one wake per 30 min)
- corrected by C306 (the time of the operator's message it cites)
- corrected by C304 (its time)
- **what:** before: nothing watched while the operator is away. After: `checks/autopilot/watchdog.py`, run by cron every 15 min
  (`*/15 * * * * .../python3 -I /home/chunguck.kim/project/checks/autopilot/watchdog.py >> ~/research/tools/watchdog/cron.log 2>&1`).
  - Each run writes a status line: what runs on GPUs 6 and 7 and since when, the minutes since each running session's ledger grew, the
    minutes since Claude's last finished reply, and the open questions (the numbered ones in WAITING FOR THE OPERATOR).
  - The line goes into STATUS.md (newest first, the last 100 kept) on branch `status`. That branch holds only this file, is
    force-pushed, and gets one orphan commit each time, so there are no commits to main.
  - It types one fixed line into tmux cc when all of these hold: Claude's transcript ends with a finished reply (only the entries'
    kinds and times are read); that reply is 30 min or more old; a milestone line appeared in a watched log after it, or a session
    running at the last run has ended; tmux cc runs claude; and no wake came in the last 30 min. Every wake is logged in
    ~/research/tools/watchdog/wakes.log.
- **why:** the operator's away rules of 2027-01-01 ~23:45, items 4 and 5, with the changes (a), (b) and (c) approved 2027-01-02 ~00:05.
- **touches:** nothing of the sessions, the servers or main. It writes only ~/research/tools/watchdog/ and branch `status`, plus the
  typed line.
- **assumes:**
  - the newest .jsonl in ~/.claude/projects/-home-chunguck-kim is this Claude session's transcript;
  - the watched logs start their lines with a local time;
  - the SSH key pushes without an agent (checked).
- **checked by:**
  - a dry run: the status line was right on both GPUs and for four sessions [measured]. A first version read the session's tree one
    folder too high ("None min"); fixed before use.
  - a run under `env -i`, as cron runs it: pushed 602afc9b to branch `status` (exit 0) [measured].
  - the typed line sent to a scratch tmux pane arrived intact [measured].
  - Not checked: a real wake into tmux cc (it would type into this session while it works).
- **where:** main, this commit. To undo: remove the crontab line (`crontab -e`) and delete branch `status`.
- **live from:** 00:45 (its first push). Cron from the next quarter hour.

### C302 · 2027-01-02 00:40 · script outside the repo: start_A.sh and S3_READY (A's start, and its rule for "hold")
- corrected by C306 (the time of the operator's message it cites)
- **what:** before: after_pair.sh's DECISION A had no script to run, so it would have chosen B. After:
  - `~/research/tools/long30/start_A.sh` starts A's three long-cable-multi-flow-30 sessions:
    - trial-s3-q4-ink-mf30-1: researcher Qwen4 on port 18001, supervisor Inkling 2 Mini on 18000;
    - trial-s3-ink-q4-mf30-1: the reverse;
    - trial-s3-ink-ink-mf30-1: Inkling in both roles, on 18000.
  - Each session runs through trial30s3.sh (C301), in its own tmux (ts3-1 to ts3-3), with
    `--flows-per-server on --researcher-server URL --supervisor-server URL` after the GPU 7 sessions' switches.
  - It pushes the restart's notes to checks/two_sessions/restart_2027-01-02.md: the commit, the switches, and each server's full start
    line, GPU and vLLM version.
  - `S3_READY` beside it is the sign after_pair.sh waits for before choosing A.
- **why:** the operator's GO of 2027-01-02 ~00:00, 3A: "If the two servers cannot hold all three beside the GPU 7 sessions, leave out
  the third and tell me."
- **the rule for "hold", fixed before the start:** a server holds the sessions if the requests they may put on it at once are at most
  vLLM's "Maximum concurrency for 131,072 tokens per request" in its log.
  - Requests at once are measured on the long trial sessions' calls: researcher 2, supervisor 3, a whole session 3 [measured].
  - An agent alone on a server counts its own peak, and both agents of a session on one server count the session's peak.
  - A GPU 7 session already running counts its own peak: 3 and 2 [measured].
- **touches:** only A's sessions. trial30.sh, B and C are unchanged.
- **assumes:** the peaks measured on the Qwen4 trial sessions hold for Inkling's agents too, because the harness sets how many calls go
  at once [reading]. It also assumes the servers' logs hold the current server's line last.
- **checked by:** `bash -n`, and `start_A.sh --dry` at 00:38. Three sessions would put GPU 6 at 8 requests at once, where it holds
  6.4 [measured], and GPU 7 at 10, where it holds 10.91 [measured]. So it would start two [measured]. Not checked: a real start, which
  comes at DECISION A.
- **where:** ~/research/tools/long30/start_A.sh and S3_READY, outside the repo. To undo: delete S3_READY before DECISION A, and
  after_pair.sh chooses B.
- **live from:** A's first session, if DECISION A comes.

### C301 · 2027-01-02 00:35 · script outside the repo: trial30s3.sh (trial30.sh with storing and scoring settable)
- corrected by C306 (the time of the operator's message it cites)
- corrected by C304 (its time)
- **what:** before: trial30.sh writes every session's row to checks/compact_trial/started.jsonl and scores it in tmux trialscore
  (blind_trial30). After: a copy, trial30s3.sh, where six settings pick where a session is stored and scored. They are TRIAL_STARTED,
  TRIAL_SCORER, TRIAL_BLIND, TRIAL_OUT, TRIAL_LABEL and TRIAL_ROW. A session with `--researcher-server` gets "s3" among its switches.
  Without the settings it behaves exactly like trial30.sh.
- **why:** A's sessions are "stored and scored apart" (the operator, 2027-01-02 ~00:00, 3A). It is a copy because trial30.sh is running
  (tmux trial30) and bash reads a running script as it goes.
- **touches:** only the sessions started through it, which means A's. trial30.sh is unchanged.
- **assumes:** score_30.py takes its folders and its list of started sessions from SCORE30_* [code].
- **checked by:** `bash -n`, and the diff against trial30.sh (only the settings). Not checked: a real start.
- **where:** ~/research/tools/long30/trial30s3.sh, outside the repo. To undo: delete it. start_A.sh needs it.
- **live from:** A's first session.

### C300 · 2027-01-02 ~00:50 · new: a model server per agent (S3), trial branch only
- corrected by C306 (the time of the operator's message it cites)
- corrected by C304 (its time)
- **what:** before: both agents' requests and token counts go to one model server, LOOP_API (else port 18000). After: two options,
  `--researcher-server` and `--supervisor-server`. Each takes one of `http://127.0.0.1:18000/v1` (GPU 6) or `http://127.0.0.1:18001/v1` (GPU 7).
  With them, each local agent's requests go to its own server with its own model. That covers both requests of an ended thinking, the
  token counts (`/tokenize`) and the researcher's request size. The researcher's server becomes the session's model server (API).
  A new session records, in session.json, `flags.<agent>.server_url` and `models.<agent>.server`. A continued session keeps the servers it
  started with, and another option is refused.
  The start check: each named server must answer `/models` with the 131,072 window [code], before the session's folder is made. The model it
  serves must be the agent's model. An agent on OpenRouter with a server option is refused, and so is one model at two servers.
  Without the options nothing changes.
- **why:** the operator's GO of 2027-01-02 ~00:00: "GO for a server per agent (S3), parts 1 to 4 of your plan, on the trial branch only
  ... Without the options everything stays as today. Not part 5." It is what the mixed sessions of A need. No fault.
- **touches:** without the options: nothing. Every request's address, model and body are as before (test S1) [measured]. With them: where
  each agent's requests and counts go, and two new fields in session.json. It needs `--researcher-model local` (the default) and
  `--supervisor-model local` (which run_trial.sh gives). LOOP_API and LOOP_MODEL should name the researcher's server and model, because
  run_trial.sh checks them.
- **assumes:** both servers run on this machine, at ports 18000 and 18001, each with a 131,072-token window. Each server serves its agent's
  model under the same name. Each server's tokenizer counts for its own model.
- **checked by:**
  - checks/s3/test_s3.py S1 to S5: 28 checks PASS [measured]. S5 reads the real servers' `/models`, read only.
  - On the S3 tree: checks/shared_picture/test_shared_picture.py PASS (51 checks) [measured] and test_keep_ran.py PASS (10 checks) [measured].
  - Not checked: a real session with the options (the first will be A's), the page (part 5, not built), and a continued session after a
    server restart.
- **where:** branch s3-servers d8ec0aed, merged into trial-missing 79b8ca1d. Not on main. To undo: leave out the two options, or
  revert 79b8ca1d on trial-missing.
- **live from:** not yet. It goes live with the first session started with the options.

### F100 · 2027-01-02 00:22 · Inkling 2 Mini thinks again in the request that should only answer
- corrected by C306 (the time of the operator's message it cites)
- **seen:** s229 and s230, calls.jsonl (usage: draft_ended_at, answer_usage). In the operator's words at ~00:22: "In s229 and s230 every
  empty answer (21) came from the second request after the thinking limit: Inkling 2 Mini thought again there (43 of 43), because it does
  not read enable_thinking." My count at 00:25:
  - s229: 23 of 23 second requests thought again, and its 15 empty answers all came after a second request [measured].
  - s230: 27 of 27 thought again, and its 10 empty answers all came after a second request [measured].
- **root cause:** two things, both confirmed (read from code and counted in the records).
  - Inkling's chat template reads `reasoning_effort` and never `enable_thinking` [code]. Its chat_template.jinja names reasoning_effort
    5 times and enable_thinking 0 times. vllm/renderers/inkling.py reads reasoning_effort from chat_template_kwargs only.
  - Inkling's JSON answer format (a structural tag, vllm/parser/inkling.py) lets any number of thinking blocks come before the answer,
    whatever the switch [code].

  How to switch thinking off is not yet confirmed; the check is running.
- **cost:** 25 empty answers so far: 15 in s229 and 10 in s230 [measured, 00:25]. Nothing was stopped (the operator: "Do not stop them").
- **fixed by:** open. The operator's check of ~00:22 (plan only) tests two ways on three stored requests of s229. Any harness change
  waits for their GO.
- **lesson:** read a model's thinking switch in its own chat template before it serves an agent.

## Filled in from the notes and the commits (2026-12-20 00:00 to 2027-01-02 00:25)

How to read this part:
- C1 to C81 and F1 to F42 are numbered oldest first and listed newest first, C and F entries together by time. C1 to C75 and F1 to
  F40 (to 2027-01-01 23:42) were drafted by a helper from the notes and the commits, and I checked them. C76 to C81 and F41 to F42
  (2027-01-01 23:53 to 2027-01-02 00:25) are mine, from the commits, the files' times and my own record of the night.
- An entry's time is the time of the commit that made the change. For a change outside the repo (a server, a file, tmux), it is
  the time the notes give. One exception: C63 uses its re-arm time, 22:00:17, because its commit came later, at 22:06.
- The operator's messages are cited by the labels the notes give them: "the operator ~20:55 (C)" means item C of the message labelled
  ~20:55. These labels are estimates (see C306). Where a commit message uses a different label, the entry names both.
- [m] marks a step the notes record as mine (the agent's own decision), not the operator's.
- Every figure has a mark: [measured], [code] or [reading]. Some things carry no mark: identifiers (dates, clock times, commit ids, session,
  turn, run, pid, GPU and port numbers, versions, and the names of models, briefs and switches) and numbers inside a quotation.
- The text of keys and the results of reference runs are not copied here. They stay where no session's tools reach; each entry says
  where in the notes to find them.
- Some things get no entry: plan-only commits, the snapshots of running sessions, score rows, and read-only check and measurement tools.
  These are listed in the last section, item 1.

### C81 · 2027-01-02 00:10 · setting (trial only): run_trial.sh's LOOP_MODEL
- **what:** before: run_trial.sh started a trial session only if LOOP_API served Qwen/Qwen4-35B-A3B-FP8. After: LOOP_MODEL names the
  model LOOP_API must serve, with Qwen4 as the default [code].
- **why:** the Inkling sessions of B (and A) on GPU 6. The operator's message labelled ~00:00 (arrived 2027-01-01 23:54:14), item 3.
- **touches:** only trial sessions started with LOOP_MODEL set. **assumes:** the harness takes the served model as the researcher's.
- **checked by:** not recorded. **where:** trial-missing 2fa2145d (00:10:30). To undo: revert 2fa2145d.
- **live from:** not yet: A's or B's first session whose researcher is Inkling.

### C80 · 2027-01-02 00:10 · new: after_pair.sh, GPU 6 after s229 and s230
- **what:** before: inkling_pair.sh (tmux inkpair, closed 2027-01-01 23:54:47; s229 and s230 untouched) was to handle GPU 6 after the
  pair. After: checks/two_sessions/after_pair.sh, armed in tmux afterpair at 00:07:46. It runs these steps in order:
  - waits for s229 and s230 to end, then for the page to list no running session (20 min at most), then 60 s;
  - Gemma 4 26B's test, 30 min at most from its start with the loading included, through send_calls.py (C77). If its server does not
    come up, the test is skipped and the log says so;
  - agreed_finding.py (C78) on the two GPU 7 sessions;
  - with an agreed finding: Inkling is restarted with the no-blanks option (C79) and sent its look test's three calls. It is kept if
    3 of 3 are valid, else served as before. Then A (start_A.sh, C302, if S3_READY exists) or B (two trial sessions, Inkling in both
    roles, through trial30.sh, C76);
  - without one: C (Inkling as before, and lanes until two starts);
  - a failed start: the fallback of ~21:58 (Qwen4 on GPU 6 and its lanes), said in the log.
- **why:** the operator's messages labelled ~00:00 (arrived 2027-01-01 23:54:14) and ~00:05 (arrived 2027-01-01 23:57:43).
- **touches:** GPU 6 from the pair's end, and which sessions start on it.
- **assumes:**
  - the page's /api/status lists running sessions;
  - the tools it calls exist when it reaches them (start_A.sh and S3_READY were made at 00:39-00:40);
  - it is never edited while it runs, because bash reads a running script as it goes.
- **checked by:** its tools one by one (C77, C78). Not run end to end before it was armed [reading].
- **where:** main 0fbf0dd8 (00:10:14). To undo: stop tmux afterpair before s229 and s230 end.
- **live from:** 00:07:46 (armed).

### C79 · 2027-01-02 00:10 · server: start_vllm036_one.sh's NO_BLANKS and THINK, and Gemma 4's parser
- **what:** before: Inkling got the no-blanks option only if a file INKLING_NO_BLANKS existed, and google/gemma-4-26B-A4B-it had no
  parser case. After [code]:
  - `NO_BLANKS=1` adds `--structured-outputs-config {"backend":"xgrammar","disable_any_whitespace":true}`;
  - `THINK=1` adds `--default-chat-template-kwargs {"enable_thinking": true}`;
  - Gemma 4 gets `--reasoning-parser gemma4`.

  Without them every model is served as before.
- **why:** the operator's message labelled ~00:00, item 2 (Gemma "thinking on, the no-blanks option on"), and the answers labelled
  ~00:05, item 2 (Inkling restarted with the no-blanks option).
- **touches:** GPU 6's server start line when after_pair.sh passes them.
- **assumes:** vLLM 0.36.0 takes both options. The no-blanks one runs on GPU 7's server [measured: its start line]; the thinking one
  does not yet.
- **checked by:** not recorded. The first real start is the Gemma test. **where:** main 0fbf0dd8 (00:10:14). To undo: leave the
  settings out.
- **live from:** the Gemma test, after s229 and s230.

### C78 · 2027-01-02 00:08 · script outside the repo: agreed_finding.py, after_pair's choice between A or B and C
- **what:** new. It prints `SID:F1,F2,...` for each named trial session whose shared picture holds findings. It reads them with the trial
  tree's own code, so both agents have agreed to each finding [reading]. after_pair.sh (C80) chooses A or B if it prints any, else C.
- **why:** the operator's message labelled ~00:00 (arrived 2027-01-01 23:54:14), item 3: "If a long session on GPU 7 has an agreed
  finding in its shared picture". Also F41.
- **touches:** which of A, B or C starts.
- **assumes:** the trial tree's picture state holds only agreed findings [reading].
- **checked by:** on the live sessions it printed trial-picture-mf30-2:F1,F2,F3 and trial-picture-ts30-2:F1 [measured]. On the stopped
  trials it printed none [measured].
- **where:** ~/research/tools/long30/agreed_finding.py, outside the repo. **live from:** after_pair's decision.

### F41 · 2027-01-02 ~00:07 · agreed_finding.py printed no finding where there were three
- **seen:** when I ran it on the two GPU 7 sessions before arming after_pair. It printed nothing, though trial-picture-mf30-2's picture
  held F1 to F3 (the time is not recorded more exactly).
- **root cause:** common.setup() replaces sys.argv, and the script read its arguments after calling it. Confirmed: read first, it prints
  the findings.
- **cost:** none; it was found before its first use. Unfixed, after_pair.sh would have chosen C.
- **fixed by:** C78. **lesson:** read a script's arguments before any setup that may replace them.

### C77 · 2027-01-02 00:05 · script outside the repo: send_calls.py, the tool of Gemma's test
- **what:** new. It picks a session's two largest researcher requests and its latest review. It takes their answer forms from the
  session's own crash replay and sends each through the tree's own ask() to a server. It reports per request: tokens read, thinking
  tokens (as reported and as counted), and whether the answer is valid. No reply text is printed.
- **why:** the operator's message labelled ~00:00, item 2: "three stored requests of trial-picture-mf30-2 (its two largest researcher
  requests and its latest review)". Also F42.
- **touches:** no session. It reads calls.jsonl's numbers and the harness's request text, and writes its own folder.
- **assumes:** the crash replay answers the session's forms.
- **checked by:** its picks and forms on trial-picture-mf30-2 without a server: 3 of 3 forms found [measured]. Not checked: a send.
- **where:** ~/research/tools/long30/send_calls.py, outside the repo. **live from:** the Gemma test.

### F42 · 2027-01-02 ~00:04 · send_calls.py found 0 of 3 forms in a running session
- **seen:** its forms step on trial-picture-mf30-2 found no form. The crash replay gave an empty answer to every turn.
- **root cause:** a running session's session.json has turns None, so the replay counts every turn as past the stored ones.
  Confirmed: with turns set in the tool's scratch copy it finds 3 of 3.
- **cost:** none; it was found before its first use.
- **fixed by:** C77. **lesson:** a replay of a running session needs its turn count set in the copy.

### C76 · 2027-01-01 23:53 · script outside the repo: trial30.sh takes another server and model, and more switches
- **what:** before: trial30.sh always used Qwen4 on GPU 7 (port 18001). After [code]:
  - TRIAL_API and TRIAL_MODEL name another server and its model. They are used only if that server already serves the model with the
    131,072 window, and the script never starts it.
  - TRIAL_MORE adds switches (that night: `--flows-per-server on`).
- **why:** B's Inkling sessions on GPU 6. The operator's messages labelled ~23:49 (arrived 23:47:08) and ~00:00 (arrived 23:54:14).
  The script's own comment says "~23:55", also an estimate.
- **touches:** only the sessions started with those settings. Without them, as before.
- **checked by:** not recorded. **where:** ~/research/tools/long30/trial30.sh, outside the repo, running since 23:46 (tmux trial30).
  Its copy for A is trial30s3.sh (C301).
- **live from:** not yet (B's sessions).

### C75 · 2027-01-01 23:42 · new (trial only): --flows-per-server, the flows per server open to the researcher
- **what:**
  - Before: in traffic multi_flow, flowsInSite and flowsCrossSite are fixed at 2 and 2 [code].
  - After, with `--flows-per-server on` (default off): both join the fixed settings the researcher may change, each 1 to 8, a whole
    number (rdma.FLOWS_SAFE) [code]. One sentence is added to the researcher's fixed part (FLOWS_RULE). beyond_brief refuses both, and
    the page marks them "question". The task text stays word for word.
- **why:** the operator's GO ~23:33 and the dialog ~23:37 ("Range 1 to 8"; "Refuse them (Recommended)"). The commit message labels
  them ~23:35 and ~23:38.
- **touches:** the trial's multi-flow sessions: the researcher's requests and the settings it may run. Nothing changes with the switch
  off. It needs `--change-fixed on` and traffic multi_flow [code].
- **assumes:** a run at either end of the range ends well within 15 minutes, the bound the notes check against [reading].
- **checked by:**
  - Runs at the range's two ends, on long-cable-multi-flow-30's defaults (1 + 1, and 8 + 8 with crossSiteReceivers 1), took 144 s and
    89 s [measured]. Their results are outside the repo; the notes give the path.
  - The off-check with the switch off: 93 comparisons of 40 sessions, and 812 of 812 stored requests byte for byte [measured].
  - Not checked: not recorded.
- **where:** branch flows-per-server 7acd15bf, merged into trial-missing as 121b7082 (23:45); not on main. To undo: leave the switch off
  (TRIAL_MORE in trial30.sh).
- **live from:** trial-picture-mf30-2 and trial-picture-ts30-2 (23:46:02 and 23:46:03).

### C74 · 2027-01-01 23:32 · fix (trial only): the shared picture's form fix
- **what:** all of it is behind `--shared-picture on`:
  - report.surprise may name one of the picture's findings by its id. This fixes F39.
  - A proposal may build on an earlier proposal of the same answer, naming a new theme by its title. It takes effect only after its
    base is agreed. If the base is refused, the proposal is closed unapplied, with a note to both agents. Within one answer, the base
    is processed first.
  - The supervisor is shown each of its proposals that was not kept, with the reason.
  - One form per kind (anyOf, 10 forms [code]), with minLength on a raise's title and text and on a case's text. Both agents are shown
    each kind's fields, and one sentence: a theme is made only together with its first finding.
  - 3b's sentence, given where proposals are asked for. 3c's note, which names the empty field.
  - R2: a reply whose only usable parts are picture fields no longer counts as unusable.
  - R3: a turn whose only usable part is a held report counts as unusable. Three such turns in a row lead to the last turn [code].
  - Part 7's sentence; a reopened theme shows no case; the last turn's text.
- **why:** F39 and F40. The operator's GOs ~22:50 (with its 2d deleted) and ~23:00, the dialog ~23:10, and the GO ~23:18 (received
  23:18:44).
- **touches:** with the switch on: both agents' forms and requests, the picture records, and which reports are accepted. Nothing
  changes with it off.
- **assumes:** C62 and C69 are in place, and the model server enforces the per-kind form.
- **checked by:**
  - The 16 stored first-review proposals, run through the new code: 6 kept, where 3 were kept before [measured].
  - s223's stored last-turn report, replayed with the switch on and a picture holding one agreed finding: accepted, and the
    agreement question was asked [measured].
  - Unit tests P1 to P6 (51 parts [measured]) and K1 to K3: PASS. The off-check: PASS.
  - The server took the per-kind form and enforced minLength [measured].
  - Not checked (the notes): the per-kind form cannot act on stored answers. Where the model would leave a field empty it now writes
    filler, which 3c's note cannot name.
- **where:** branch shared-picture 4bb6e581, merged into trial-missing as 121b7082; not on main. To undo: switch it off, or revert
  4bb6e581 on trial-missing.
- **live from:** trial-picture-mf30-2 and trial-picture-ts30-2 (23:46:02 and 23:46:03).
  - After the span (2027-01-02 00:10): in mf30-2, the researcher made 8 raises and 8 were kept; the supervisor made 3 and 3 were kept
    [measured].

### F40 · 2027-01-01 ~23:00 · shared picture: the picture does not fill
- **seen:** the operator's GO ~23:00, "FAULT 1: the picture does not fill".
  - In the first reviews of trial-picture-mf30-1 and trial-picture-ts30-1, 16 proposals were made and 3 were kept [measured].
  - Of the rest: 7 were refused because they built on a theme the same answer was only proposing; 5 were raises with an empty title
    and text; 1 named no theme [measured].
  - The supervisor was not shown that its proposals were not kept.
- **root cause:**
  - Confirmed [code]: the form had no way to build on another proposal of the same answer, and it showed the supervisor no refusals.
  - Not confirmed: the cause of the empty raises. The independent review (23:05) reads it as this: the researcher is shown only the
    picture fields' names, while the supervisor is shown their meaning (SUP_FIELDS).
- **cost:** the picture work of both sessions' first turns. Both sessions were stopped for F39 at 22:54:41.
- **fixed by:** C74.
- **lesson:** show every agent what each form field means, and which of its proposals were not kept.

### F39 · 2027-01-01 ~22:50 · shared picture: no report can be accepted
- **seen:** the operator's GO ~22:50: "with --shared-picture on, no record of type "finding" is ever made, but tree_fault still requires
  report.surprise to name one. So every report is refused for its form before the last turn".
- **root cause:** as the GO reads it [code]. Confirmed: after C74, s223's report is accepted when it names a picture finding, and the
  replay holds no finding record.
- **cost:** both long sessions were stopped at 22:54:41, as the GO asked [measured]:
  - trial-picture-mf30-1 in turn 3, with 2 of 30 simulations used [measured];
  - trial-picture-ts30-1 in turn 2.

  GPU 7 was idle until 23:46.
- **fixed by:** C74.
- **lesson:** before a long session, replay a whole report path under any switch that replaces a record type; unit tests are not enough.

### F38 · 2027-01-01 22:48 · a score commit's message names less than the commit carried
- **seen:** 22:48, commit 5bbfe24d. Its message says "the b table also gains its uncommitted s224 and s226 rows". The notes: "Its message
  names only s224 and s226: wrong."
- **root cause:** the commit also carried the second way's whole table, checks/autopilot/bb_scores.md. That table covers 54 sessions
  [measured]; tmux bbscore had been writing it since 12-31 and it was never committed. I did not see it when I wrote the message.
  Confirmed by the commit's stat.
- **cost:** none to the scores. The table's figures reached main without a message of their own:
  - the 55, report only: 2.618 -> 2.664; with b: 2.736 -> 2.782 [measured];
  - 14 reports changed, 10 of them scorer noise [measured].
- **fixed by:** no C entry, since a pushed message is not rewritten. The notes state what the commit carried.
- **lesson:** read the list of staged files before writing the message.

### F37 · 2027-01-01 22:48 · the scratch folder held 17 GB, not about 8
- **seen:** 22:48:28, when deleting ~/research/tools/loopcheck/out/scratch (C73): it held 17 GB [measured]. The operator's message said
  "about 8 GB", which was my earlier figure.
- **root cause:** my figure was out of date (the notes). Confirmed.
- **cost:** none.
- **fixed by:** no C entry. The notes give 17 GB [measured].
- **lesson:** measure a size again just before it is used for a decision.

### C73 · 2027-01-01 22:48 · removed (outside the repo): the loop check's scratch folder
- **what:** ~/research/tools/loopcheck/out/scratch was deleted at 22:48:28, and nothing else. It held 17 GB [measured] (see F37). Its
  results table had been committed first, in d1df8836: part 4, 19 of 40 looped and 5 accepted [measured].
- **why:** the operator ~22:47 (1): "Delete the loop-check scratch folder ... and nothing else. First confirm that its results table is
  committed."
- **touches:** nothing in the repo or in any session. The scratch copies of the loop check are gone.
- **assumes:** no running program used the folder. Only my own shell was in it.
- **checked by:** the table's commit, before the deletion.
- **where:** outside the repo, the path above. To undo: not possible; the loop check can be run again.
- **live from:** 22:48:28.

### C72 · 2027-01-01 22:35 · fix (outside the repo): trial30.sh's watch loop
- **what:**
  - Before: the watch loop tested an empty associative array under `set -u`, and ended at once (F36).
  - After: the loop uses a counter. A watch-only mode (trial30.sh --watch, tmux trial30w) runs from 22:35:02. At each session's end it
    makes the cost table (checks/compact_trial/costs/, trial_costs.py). If a session ends without a report, it re-sends the last
    request once.
- **why:** F36. Mine [m].
- **touches:** the trial's cost tables and the one re-send; not the running sessions.
- **assumes:** the watcher is stopped before anyone stops a session by hand. It was, at 22:54:25.
- **checked by:** not recorded.
- **where:** outside the repo, ~/research/tools/long30/trial30.sh. To undo: stop tmux trial30w.
- **live from:** 22:35:02, on trial-picture-mf30-1 and trial-picture-ts30-1.

### F36 · 2027-01-01 22:33 · trial30.sh's watch loop never ran
- **seen:** at 22:33:58, one second after trial30.sh started both trial sessions, it logged "its sessions have ended".
- **root cause:** under `set -u`, bash 5.2 takes an empty associative array as unset, so the loop's test failed at once. Confirmed.
- **cost:** none. The sessions run in their own tmux and were not touched.
- **fixed by:** C72.
- **lesson:** watch a watcher take its first look on a live start before leaving it.

### C71 · 2027-01-01 22:33 · server (trial): Qwen4 on GPU 7 with the no-blanks option
- **what:**
  - Before: the trial's sessions ran on Qwen4 without this option (trial-compact-1; see C48).
  - After: Qwen/Qwen4-35B-A3B-FP8 on GPU 7, port 18001 (tmux trial7q, up at 22:33:56), started with
    `--structured-outputs-config {"backend":"xgrammar","disable_any_whitespace":true}`. It holds 10.91 requests of 131,072 at once
    [measured].
- **why:** F1 and F29: answers that end in blank runs. The operator ~20:40 (A), ~20:55 (C) and ~22:33 (2).
- **touches:** every answer in the trial's sessions: no blanks between JSON parts. GPU 6's server is not affected.
- **assumes:** no answer needs blank characters between its JSON parts.
- **checked by:** part 3 of the loop check: the trial's request n188 was sent 10 times; 0 looped and 10 of 10 were in the form
  [measured]. Not checked: the effect on what the answers say.
- **where:** outside the repo. ~/research/tools/long30/trial30.sh starts it with checks/model_trial/start_vllm036_one.sh (PORT on the
  trial branches). To undo: start the server without the option.
- **live from:** trial-picture-mf30-1 and trial-picture-ts30-1 (22:33:57).

### C70 · 2027-01-01 22:26 · scenario (trial only): five words removed from long-cable-two-sites-30's task
- **what:** in the task text only, the words ", and every server also receives four" were removed, and nothing was added (ecc70438).
- **why:** those words are true only with crossSiteReceivers at 8, which I asked about at C68. The operator ~22:30 (1) and ~22:33 (1);
  the commit labels it ~22:30.
- **touches:** the researcher's task in that brief.
- **assumes:** nothing.
- **checked by:** not recorded.
- **where:** trial-missing ecc70438; not on main. To undo: revert ecc70438.
- **live from:** trial-picture-ts30-1 (22:33:57).

### C69 · 2027-01-01 22:23 · new (trial only): the shared picture's rules 3a and 3b
- **what:** behind `--shared-picture on`:
  - 3a: while simulations are left and it is not a last turn, a report is not sent to the supervisor if a board theme is not done or
    the board is empty. A note names the themes that are not done.
  - 3b: a finding raised or moved into a done theme makes that theme not done again.
- **why:** the operator ~22:27 (3) and ~22:30 (2).
- **touches:** which reports reach the supervisor in the trial. It needs C62.
- **assumes:** not recorded.
- **checked by:** test P6: PASS. The off-check passes with both switches off. Not checked: not recorded.
- **where:** branch shared-picture ceb53c70, merged into trial-missing as 14b7b5ac (22:23); not on main. To undo: revert ceb53c70.
- **live from:** trial-picture-mf30-1 and trial-picture-ts30-1 (22:33:57).

### C68 · 2027-01-01 22:18 · scenario (trial only): long-cable-two-sites-30
- **what:** a copy of long-cable-multi-flow-30 in which crossSiteReceivers starts at 4, not 8 [code] (bbd23b43). It has a neutral id,
  since the researcher sees the brief's id.
- **why:** it replaces C65's hint sentence. The operator ~22:14 (1) and ~22:27 (2).
- **touches:** the trial's second session. It is not scored until the operator gives its key.
- **assumes:** the dial of C24 and C30.
- **checked by:** not recorded. Its start was held at first, because its task said every server also receives four, which is true only
  at 8. I asked; see C70.
- **where:** trial-missing bbd23b43; not on main. To undo: revert bbd23b43.
- **live from:** trial-picture-ts30-1 (22:33:57).

### C67 · 2027-01-01 22:18 · withdrawn (trial only): long-cable-receivers-30
- **what:** C65's brief was removed (9003bdcc).
- **why:** the operator ~22:14 (1): "It gives the AI the direction of the answer, and no hint goes into the task". Repeated at ~22:27 (1).
- **touches:** nothing, since no session ran on it.
- **assumes:** nothing.
- **checked by:** the check that no session had started on it.
- **where:** trial-missing 9003bdcc. To undo: revert 9003bdcc.
- **live from:** 22:18.

### C66 · 2027-01-01 22:17 · new (trial only): --keep-run-prediction
- **what:**
  - Before: a final report is refused if its prediction names a case already run ("report.prediction: this case was already run")
    [code].
  - After, with `--keep-run-prediction on`: a final report whose only fault is this rule is kept, and the refusal is noted in the
    ledger (KEEP_RAN). The report is checked again without the rule, so any other fault still refuses it.
- **why:** F29 and F32. In the loop check, this rule refused 15 of the 21 reports that ended by themselves [measured]. The operator
  ~22:14 (2) ("For tonight") and ~22:27 (4); the commit labels it ~22:12.
- **touches:** which final reports are kept in the trial. It needs `--report-tree on` [code].
- **assumes:** not recorded.
- **checked by:** tests K1 to K3: PASS. s227's turn-13 report, refused by this rule alone, is kept with the note.
- **where:** branch shared-picture 78cbf790, merged into trial-missing as 86357c75 (22:18); not on main. To undo: switch it off.
- **live from:** trial-picture-mf30-1 and trial-picture-ts30-1 (22:33:57).

### F35 · 2027-01-01 ~22:14 · a report cannot name the fixed settings its session changed
- **seen:** the operator ~22:14 (2), reading the trial's three final reports: their prediction and recommendation cannot name a fixed
  setting. The operator's words are in the notes.
- **root cause:** confirmed in code. report.prediction.params and report.recommendation hold only the knobs [code]. A simulation with
  fixed_changed is never "the same case" in tree_fault [code].
- **cost:** in sessions with --change-fixed on, a report cannot state a result that rests on a fixed setting.
- **fixed by:** open. The build is decided for 2027-01-02 (plans/2027-01-01-blank-tail-and-prediction-plan.md, (b)); the operator said
  "Build nothing for it" for that night.
- **lesson:** a report's form must be able to name everything the session may change.

### C65 · 2027-01-01 22:08 · scenario (trial only): long-cable-receivers-30 (withdrawn by C67)
- **what:** a copy of long-cable-multi-flow-30 with its own id, and one sentence from the operator added after the 1 km / 1,000 km
  comparison (c5584d89).
- **why:** the operator ~22:12 (1); the commit labels it ~22:08.
- **touches:** nothing, since no session ran on it.
- **assumes:** the key is extended before any scoring.
- **checked by:** not recorded.
- **where:** trial-missing c5584d89. To undo: done by C67.
- **live from:** never.

### F34 · 2027-01-01 ~22:05 · the off-check: s225 and s224 hold stored requests that a replay on main does not make
- **seen:** ~22:05, in the shared-picture off-check with the switch off, against main 71685d64. s225 holds 3 stored requests and s224
  holds 2 that main does not make in a replay [measured]. b2e5261c: "s224/s225 not compared with their stored requests (the base
  itself stops at turn 13)".
- **root cause:** not confirmed. The notes' reading: "most likely today's rule that keeps a report in the last try, merged after s225
  started". In `git log`, though, no commit on main touches harness/ between s225's start (2026-12-31 21:16) and 71685d64, except the
  compact-record merge 2dd387c5, whose switch is off by default.
- **cost:** the off-check covers those 40 sessions [measured] without these requests.
- **fixed by:** open.
- **lesson:** explain a replay difference before passing over it.

### C64 · 2027-01-01 22:01 · model: Inkling-2-Mini on GPU 6
- **what:**
  - Before: Qwen4 on GPU 6, port 18000.
  - After: Inkling-2-Mini with vLLM 0.36.0 on one GPU, window 131,072 [code], `--reasoning-parser inkling`, and no structured-outputs
    option.
  - Qwen4 stopped at 22:01:18; Inkling had loaded by 22:03:16.
- **why:** the operator ~21:35 and ~21:36.
- **touches:** the model both agents use in the sessions on GPU 6.
- **assumes:** the parser handles the model's thinking. See F100, found on 2027-01-02.
- **checked by:** its look test: 3 of 3 valid, 129.7 tok/s, 6.40 requests of 131,072 at once [measured]. Not checked: a whole session,
  before s229 and s230.
- **where:** started by checks/two_sessions/inkling_pair.sh (C61, C63). To undo: serve Qwen4 again; inkling_pair.sh does this after
  the pair.
- **live from:** s229 and s230 (22:04:30).

### C63 · 2027-01-01 22:00 · fix: inkling_pair.sh falls back by itself
- **what:**
  - Before: when a step failed, it stopped and left GPU 6 for a person.
  - After, it falls back by itself when Inkling does not start, serves the wrong model or window, cannot fit two full requests, does not
    start its pair within 30 min, or the page server keeps listing a session [code]. It first waits for any running Inkling session,
    then serves Qwen4 on GPU 6 again and restarts its lanes. A person is needed only if Qwen4 fails to start twice.
- **why:** the operator ~21:58: "GPU 6 must not stand idle tonight".
- **touches:** GPU 6's server and lanes after a failure.
- **assumes:** Qwen4's start line works as before.
- **checked by:** not recorded.
- **where:** main 16d71ed0 (22:06); re-armed at 22:00:17. To undo: revert 16d71ed0.
- **live from:** 22:00:17. The pair started at 22:04:30, so no fallback was taken in the span.

### C62 · 2027-01-01 21:59 · new (trial only): --shared-picture
- **what:** with `--shared-picture on` (default off), both agents keep one picture of findings grouped into themes. A change takes
  effect only when both agree.
  - Proposal kinds: raise, drop, edit_finding, move, merge, split, edit_theme, rank, case, done.
  - Held reports: "a case still to try" needs a new simulation first; "the report itself" may be corrected twice in a row.
  - Limits: PICTURE_BOARD 5, PICTURE_DRAFT 6000, PICTURE_PROPOSALS_MOST 8, REPORT_FIX_MOST 2 [code].
  - The look's thinking limit applies only above AGAIN_TOKENS (1ada4e80).
  - The picture's section was shortened so the instructions stay within 10,500 characters [code]: 10,342 with the trial's switches and 9,959
    with the switch off [measured] (b2e5261c).
- **why:** the operator ~20:55 (A), the answers ~21:35, ~21:36 ("Build as this says"), and ~21:50 (the review's cost wishes 1 and 2).
- **touches:** with the switch on: both agents' requests, the records, and how a session ends. Nothing changes with it off. The trial
  uses it with --both-agree and --compact-record.
- **assumes:** tree_fault accepts picture findings. It did not: see F39.
- **checked by:** unit tests P1 to P5: PASS. The off-check: byte for byte on 40 sessions [measured], but s224 and s225 were not compared
  (F34). Not checked: a whole session's report path (F39).
- **where:** branch shared-picture (b65a456a, 1ada4e80, b2e5261c), merged into trial-missing by 86357c75 (22:18); not on main. To undo:
  switch it off.
- **live from:** trial-picture-mf30-1 and trial-picture-ts30-1 (22:33:57).

### C61 · 2027-01-01 21:42 · new: inkling_pair.sh, Inkling's first pair on GPU 6
- **what:** checks/two_sessions/inkling_pair.sh (tmux inkpair) replaces the waiting lanes.py. Once s227 and s228 end, it:
  1. serves Inkling-2-Mini on GPU 6 as for its look test;
  2. starts one pair by lanes;
  3. then serves Qwen4 again and restarts the Qwen4 lanes.

  start_vllm036_one.sh (PARSER=inkling) and start_two.py (MODELS) now accept Inkling's name.
- **why:** the operator ~21:35 and ~21:36.
- **touches:** GPU 6's model, and session starts.
- **assumes:** two full requests fit on GPU 6 with Inkling.
- **checked by:** not recorded.
- **where:** main 71685d64. To undo: stop tmux inkpair and restart lanes.
- **live from:** armed at 21:42; it acted at 22:01 (C64).

### F33 · 2027-01-01 21:40 · the notes' times had been written 30 min ahead
- **seen:** the notes' state line of 21:38: "the times above corrected at 21:41; they had been written 30 min ahead". The fix is in
  commit c25b78c3 (21:40).
- **root cause:** not recorded.
- **cost:** for a while, the operator's messages of the evening carried wrong labels.
- **fixed by:** no C entry; corrected in c25b78c3.
- **lesson:** read a time from the clock; never carry one forward.

### C60 · 2027-01-01 21:20 · script outside the repo: trial30.sh, the long trial's starter
- **what:** ~/research/tools/long30/trial30.sh, prepared by 21:20 (the notes' state line). It starts:
  - Qwen4 on GPU 7 with the no-blanks option (C71);
  - the two 30-simulation trial sessions in the trial worktree, with the night's switches;
  - their committers and the scorer.

  If a session ends without a report, it re-sends the last request once (resend.py).
- **why:** the operator ~20:55 (C), then ~22:30 (3) and ~22:33 (2).
- **touches:** GPU 7 and the trial's sessions.
- **assumes:** C62 is built and checked before the start.
- **checked by:** resend.py, run dry on trial-compact-1: n190 as the last attempt gives report R1, which is accepted. The watch loop was
  not checked (F36).
- **where:** outside the repo, the path above. To undo: stop its tmux sessions.
- **live from:** trial-picture-mf30-1 and trial-picture-ts30-1 (22:33:57).

### C59 · 2027-01-01 20:58 · key or scoring (trial only): the trial's 30-simulation sessions scored apart (TRIAL_REAL)
- **what:** with TRIAL_REAL set, score_30.py and build_blind read the trial worktree's sessions. Their scores are stored apart and
  labelled trial (22abc420). snap_trial.sh works on either trial branch, and run_trial.sh takes the night's extra flags.
- **why:** the operator ~20:40 (A) and ~20:55 (C) ("stored and scored apart, labelled trial").
- **touches:** only the trial's scores.
- **assumes:** C53.
- **checked by:** score_30.py --check: PASS on a separate tree.
- **where:** branch trial-missing 22abc420, never merged. To undo: unset TRIAL_REAL.
- **live from:** none in the span: no trial session ended with a report.

### C58 · 2027-01-01 20:42 · setting: guard4 off
- **what:** qwen4_guard.py (tmux guard4) was stopped at 20:42:49, together with lanes. Lanes was re-armed at 20:47:04 without the guard.
  GPU 6's server was not touched.
- **why:** the operator ~20:40 (C): "The guard's fallback to Flash-Next is off tonight", since the trial holds GPU 7. Lanes: ~20:55 (D).
- **touches:** if Qwen4 fails, nothing falls back to Flash-Next.
- **assumes:** Qwen4 stays up on GPU 6.
- **checked by:** the lines in lanes.log and guard4.log. s227 and s228 were not touched.
- **where:** tmux only. To undo: start tmux guard4.
- **live from:** 20:42:49.

### F32 · 2027-01-01 20:39 · the form's text for report.prediction contradicts the instructions
- **seen:** 20:39, while writing plans/2027-01-01-blank-tail-and-prediction-plan.md (b800f703). Item 7 of the instructions asks for "one
  case no simulation has run yet". The answer form's report.prediction.params is a copy of the recommendation's schema, whose text says
  "the settings you recommend" [code].
- **root cause:** prediction.params copies the recommendation's schema (loop.py; the plan cites line 4247) [code]. Confirmed in code.
  - Its trace: 42 answers reached the rule; 34 were refused by it and 8 accepted [measured].
  - 24 of the 42 predicted their own recommendation, and all 24 were refused [measured].
- **cost:** one attempt per refusal. In s131 to s226, 10 sessions met the refusal in their last turn, and all 10 then gave an accepted
  report [measured]. Together with the looping, it was part of trial-compact-1's loss (F29).
- **fixed by:** open: option O1 is in the build decided for 2027-01-02. C66 keeps such reports, on the trial branch only.
- **lesson:** a form field's text must say what the instructions say about that field.

### C57 · 2027-01-01 20:14 · removed (outside the repo): the old Ollama model qwen3.8:27b-q8_0
- **what:** deleted: 29.98 GB. Models in all went from 629.6 to 599.6 GB [measured].
- **why:** the operator ~20:13: "Delete the old Ollama model, and only that."
- **touches:** nothing in the repo or in any session.
- **assumes:** nothing uses it. Checked: it was not running and had no open files.
- **checked by:** the sizes before and after.
- **where:** outside the repo (Ollama's store). To undo: pull it again.
- **live from:** 20:14.

### C56 · 2027-01-01 20:00 · removed (outside the repo): extra copies of model files and three unused models
- **what:** deleted the second and third copies of model files (under /research and in home), plus Qwen3.5-35B-A3B, gpt-oss-120b and
  the Muse drafter: 484 files in 9 model folders, 762.2 GB [measured]. The total went from 1,391.8 to 629.6 GB [measured]. Each kept model
  is now only on /raid.
- **why:** the operator ~19:45: "Delete only what I list, and nothing a running server or session reads."
- **touches:** disk only. No running server's files.
- **assumes:** every start reads the /raid copy (checked first: both running servers and every planned start read /raid).
- **checked by:** 352 of 352 deleted files of Flash-Next and the 27B matched their /raid copy in size and sha256 [measured]. No file
  to delete was one that a kept model points at: 0 problems [measured]. The kept models were whole afterwards.
- **where:** outside the repo. To undo: download again.
- **live from:** 20:00.

### C55 · 2027-01-01 19:00 · setting: the Claude session runs inside tmux, and no silent STOP on lanes
- **what:**
  - Before: the Claude session ran straight under the operator's ssh login (pts/6).
  - After: it runs inside tmux (session cc, checked at 19:00). The first thing in every session is to check that it is inside tmux, and
    to say at once if it is not. Lanes is never held with STOP while the next step depends on me alone, unless the operator is told
    first.
- **why:** F31. The operator ~19:00 (5).
- **touches:** whether work goes on after the operator's login ends.
- **assumes:** the tmux server outlives the login.
- **checked by:** $TMUX, checked at 19:00.
- **where:** outside the repo; the working rule is in the notes.
- **live from:** 2027-01-01 19:00.

### F31 · 2027-01-01 18:50 · nothing ran from 04:07 to 18:50
- **seen:** found at 18:50 and told to the operator. Item 3 of the ~22:05 GO (merge, deploy, round 7) was not done and no round
  started. GPU 6 held Qwen4 idle, and GPU 7 stayed empty, for about 14.7 h [measured].
- **root cause:** confirmed.
  - The Claude session ran straight under the operator's ssh login (pts/6, not tmux). The login ended at 04:14:53 (`last`), and the
    session's record stops at 04:14:51, in the middle of a request.
  - My STOP (C50) held lanes, so nothing else could go on.
  - The Claude sessions of 12-31 had ended the same way: their logins ended at 06:00:01 and 17:58:55.
- **cost:** about 14.7 h of both GPUs [measured]. Round 7 started only at 19:01:47.
- **fixed by:** C55.
- **lesson:** run the session inside tmux, and never leave a hold that only I can lift.

### C54 · 2027-01-01 04:03 · model: Qwen4 back on GPU 6
- **what:** Muse stopped; Qwen/Qwen4-35B-A3B-FP8 served on GPU 6, port 18000 (tmux vllm), as in rounds 4 and 5.
- **why:** the operator ~22:05 (2026-12-31), the advance GO: its items 3 and 4 both serve Qwen4 on GPU 6.
- **touches:** GPU 6's model.
- **assumes:** C33.
- **checked by:** not recorded.
- **where:** checks/model_trial/start_vllm036_one.sh. To undo: serve another model.
- **live from:** s227 and s228 (2027-01-01 19:01:47, under the operator's ~19:00 (3)).

### F30 · 2027-01-01 03:10 · f2score took s226 up about 31 min late
- **seen:** s226 ended at 02:40, but f2score took it up only at 03:10:53. Until then the page server listed it as running (the notes:
  "nothing else wrong: the watcher was running the same code").
- **root cause:** why the page server kept listing s226 is not recorded. Not confirmed.
- **cost:** about 31 min of delay in scoring [measured].
- **fixed by:** open.
- **lesson:** a watcher should not rest on a single signal that a session has ended.

### F29 · 2027-01-01 03:07 · trial-compact-1 ended without a usable report
- **seen:** 03:07: "all simulations used, no usable report, 30 simulations, 28 turns" (2026-12-31 21:18 to 03:07, no Traceback).
- **root cause:** confirmed from sizes and forms, with no answer text read.
  - In the last turn (28), the researcher's three replies each ran to the 32,000-token limit [code] repeating themselves: 68%, 88% and 86%
    of their 200-character pieces were repeats [measured].
  - The loop check later found that 20 of 21 such loops repeat only blanks [measured].
  - The same looping appears in s221 turns 4 and 7, s222 turn 7, s224 turn 14 and s219 turn 5. Each of those was put right by a retry
    in the same turn.
  - The notes: "the trial's lost report had two causes, the looping and that rule" (the prediction rule, F32).
- **cost:** GPU 7 from 2026-12-31 21:18 to 03:07 with no score. score_trial.py found no report (03:08:35).
- **fixed by:** on the trial only, C71 (the no-blanks option) and C66. Open on main; see the 2027-01-01 plan, (a) and (b).
- **lesson:** a long session needs a guard against a looping last answer, not only a retry.

### C53 · 2027-01-01 00:24 · key or scoring: score_30.py for the 30-simulation sessions
- **what:** checks/compact_record/score_30.py scores round 7's 30-simulation sessions with their briefs' scorer and key. The scores are
  stored apart (blind_30, blind_30_bb) and labelled "-30, compact record" (f96936b5).
- **why:** it closes a gap I found between 00:05 and 00:25 [m]: no scorer took the 30-simulation sessions. It is choice 5, confirmed by
  the operator on 2026-12-31 ~22:20.
- **touches:** only those scores.
- **assumes:** the 30-simulation briefs are scored with the keys of their 14-simulation briefs.
- **checked by:** --check: PASS.
- **where:** main f96936b5. To undo: stop tmux score30.
- **live from:** no 30-simulation session ran on main in the span; round 7 ran the 14-simulation briefs. It is used for the trial
  through C59.

### C52 · 2026-12-31 23:57 · key or scoring (trial only): score_trial.py
- **what:** scores the trial's report with the multi-flow scorer and key. The score is stored apart (blind_trial/) and labelled trial
  (40a470d3; as 37fea7e1 on trial-missing).
- **why:** the operator ~23:45.
- **touches:** only the trial's score.
- **assumes:** C38.
- **checked by:** its check: PASS for s223, s221 and s219.
- **where:** branch compact-record-trial 40a470d3, never merged; 37fea7e1 on trial-missing. To undo: not needed (it scores apart).
- **live from:** trial-compact-1 had no report, so nothing was scored (2027-01-01 03:08:35).

### F28 · 2026-12-31 22:55 · pre-merge page check "usable": 12 of 13
- **seen:** 22:55, item 6 of the pre-merge check, on the rehearsal merge a631e851: 12 of 13 passed. The trial's 15-character id made
  the home table 1,418 px wide in a 1,366 px window [measured].
- **root cause:** the session picked for the check (a trial id), not the page. Confirmed by the rerun.
- **cost:** one rerun of 1,675 s [measured].
- **fixed by:** no C entry. The rerun with s900 as the switch-on session passed 13 of 13 at 23:17 [measured].
- **lesson:** check the page with a session id of the usual shape.

### C51 · 2026-12-31 22:10 · setting: compact_record in the runner's switch list; start_two takes the 30-simulation briefs
- **what:** runner SWITCHES += compact_record; start_two.py BRIEFS += long-cable-multi-flow-30 and long-cable-explore-30 (d03121d5).
  Not the page's tick box.
- **why:** the operator ~22:05 (1); choice 1 was confirmed at ~22:20.
- **touches:** which switches the runner and start_two.py may pass.
- **assumes:** C46.
- **checked by:** R14c in test_runner; check_two A, with 3 new cases [measured].
- **where:** branch compact-record d03121d5, merged into main as 2dd387c5 (2027-01-01 19:00). To undo: revert d03121d5.
- **live from:** not used in the span. Round 7 ran without compact_record.

### C50 · 2026-12-31 22:06 · setting: lanes held by STOP (no Muse round 7)
- **what:** checks/two_sessions/STOP was made at 22:06, and lanes exited at 22:06:11. s225 and s226 ran on.
- **why:** the operator ~22:05 (2): "When s225 and s226 have both ended, score them as usual and do not start a Muse round 7."
- **touches:** no new pair on GPU 6 until STOP is removed.
- **assumes:** I carry out item 3 or 4 of the same GO after s225 and s226 end. I did not: see F31.
- **checked by:** lanes.log.
- **where:** the STOP file. To undo: remove it.
- **live from:** 22:06:11. STOP was removed at 2027-01-01 19:01:44, under the operator's ~19:00 (3).

### C49 · 2026-12-31 21:08 · model: Muse on GPU 6 with the plugin parser
- **what:**
  - Before: Qwen4 on GPU 6.
  - After: meta-models/Muse-Glimmer-1.5-30B with vLLM 0.36.0 on one GPU, window 131,072 [code], and MUSE_PARSER=plugin
    (`--reasoning-parser muse_answer --reasoning-parser-plugin muse_answer_parser.py`; 3d941eb8).
  - Qwen4 stopped at 21:08:28 and Muse started at 21:08:56. Both servers answered at 21:16:21; the start took 7.5 min [measured].
  - Lanes was held by my STOP from the preparation (3d941eb8, 20:07) until 21:16:48.
- **why:** the operator ~20:00.
- **touches:** the model both agents use in round 6.
- **assumes:** C35 and C44.
- **checked by:** step 1: Muse answered the 16 both-agree questions, 16 of 16 usable (21:06) [measured].
- **where:** main 3d941eb8. To undo: serve Qwen4 (done 2027-01-01 04:03, C54).
- **live from:** s225 and s226 (21:16:49 and 21:16:50).

### C48 · 2026-12-31 21:05 · new (trial only): LOOP_API and PORT, a second model server for the trial
- **what:**
  - LOOP_API in harness/loop.py, and PORT in checks/model_trial/start_vllm036_one.sh. When unset, both behave as on main.
  - checks/compact_trial/ (README.md, run_trial.sh, snap_trial.sh), and the trial worktree outside ~/project.
  - Qwen4 on GPU 7, port 18001 (tmux qwen7), from 21:08:56.
- **why:** the operator ~20:40 (2): "You may make the change this needs without asking me, if ...".
- **touches:** only the sessions in the trial worktree.
- **assumes:** the trial's HOME points to its worktree.
- **checked by:**
  - With HOME set to its parent, the harness's ROOT and sessions/ are that worktree.
  - The API is 18001 with LOOP_API and 18000 without.
  - run_trial.sh's flags equal s223's byte for byte, plus --compact-record on.
- **where:** branch compact-record-trial 4b35c73f, never merged; on trial-missing as 89eb98da (2027-01-01 20:56). To undo: unset both.
- **live from:** trial-compact-1 (21:18).

### C47 · 2026-12-31 20:21 · scenario: the two 30-simulation briefs
- **what:** briefs long-cable-multi-flow-30 and long-cable-explore-30: copies of long-cable-multi-flow and long-cable-explore with 30
  simulations (in 1e525859).
- **why:** the operator ~14:46 (rule 6).
- **touches:** the trial's sessions and the 30-simulation scorers.
- **assumes:** C46 keeps the requests within the window at 30 simulations.
- **checked by:** not recorded.
- **where:** branch compact-record 1e525859, merged into main as 2dd387c5. To undo: remove both briefs.
- **live from:** trial-compact-1 (long-cable-multi-flow-30, 21:18).

### C46 · 2026-12-31 20:21 · new: --compact-record (merged, off by default)
- **what:** with `--compact-record on` (default off):
  - runs older than the last 3 new runs are shown as cards (COMPACT_KEEP 3, CARD_CHARS 400, CARD_TOKENS 9000 [code]), with outcome
    lines;
  - the full detail of a run stays until an accepted answer has had it in view;
  - requests are kept under 99,072 tokens as first sent (COMPACT_LIMIT = 131,072 - 32,000 [code]);
  - the card check; spec 8.14.

  Commits: 1e525859, bd41d79c, ef111db1, 268041df, 1d310259.
- **why:** F17, requests at the window. The operator ~14:46 (rules 1 to 6), 17:07 (2), 17:17 (2), ~19:50 (A: C c2, D, F), ~21:30
  ("option 3, nothing for now"; "The worker's 14 decisions: confirmed"; "No merge yet") and ~22:05 (3). Merged under the operator's
  ~19:00 (2) of 2027-01-01.
- **touches:** with the switch on: what both agents' requests show of the record, and the records. Nothing changes with it off.
- **assumes:** a card keeps what the agents need. The card check tests this.
- **checked by:**
  - off_check: 37 sessions, 84 comparisons, 5,616 requests and 36,406 records byte for byte; 756 of 756 stored requests [measured].
  - test_compact: 46 of 46. The card check: 8 of 8 valid on Qwen4 [measured].
  - On the rehearsal merge a631e851: pre-merge check items 1 to 7 PASS, and page checks 13 of 13 [measured].
  - Not checked: a main session with the switch on.
- **where:** branch compact-record, merged into main as 2dd387c5 (2027-01-01 19:00:13). The page server was restarted at 19:00:41. To
  undo: leave it off, or revert 2dd387c5.
- **live from:** trial-compact-1 (2026-12-31 21:18, in the trial worktree). No main session used it in the span.

### C45 · 2026-12-31 19:52 · key (outside the repo): a rule line under point 5 of the multi-flow key
- **what:** one line was added under point 5's rule in KEY_multi_flow.md at 19:52:01, word for word from the operator's words of ~19:50
  (B), which are in the notes. Nothing else changed, and mode 644 was kept.
- **why:** the operator ~19:50 (B), about s221's point 5.
- **touches:** multi-flow scores made after 19:52:01.
- **assumes:** the scorer reads only the key.
- **checked by:** s221 stays 4.0 [measured]. s223's scorer started at 19:51:59, 2 s before the line; the notes say its verdict does not
  touch the line's subject.
- **where:** outside the repo, in the key's folder beside KEY.md. To undo: the copy of the key from before, kept in my scratch.
- **live from:** the first multi-flow score after 19:52:01: s225 (2027-01-01 04:06).

### F27 · 2026-12-31 19:45 · the Muse drafter: a device-side assert, then an illegal memory access
- **seen:**
  - 19:45, way 1: "torch.AcceleratorError: CUDA error: device-side assert triggered", and an "index out of bounds" assertion 48 times
    [measured] in a compiled kernel of the drafter's head.
  - 19:52, with --enforce-eager: "an illegal memory access was encountered".
- **root cause:** not known. Not confirmed.
- **cost:** no speed-up for Muse. GPU 7 was busy until 19:52:43.
- **fixed by:** open. The operator: no further drafter tries.
- **lesson:** none drawn; the cause is unknown.

### C44 · 2026-12-31 19:37 · fix: the Muse answer parser repaired
- **what:**
  - Before: the plugin decoded the whole text twice for every written token.
  - After: it decodes once and checks only the last 48 tokens per written token; the full check runs only at markers [code].
  - Time per token went from 55.1 ms to 0.51 ms, and writing reached 26.4 tok/s [measured].
- **why:** F21. The operator ~19:05 (1).
- **touches:** Muse's server speed.
- **assumes:** the markers fall within the last 48 tokens checked [code].
- **checked by:** 132 of 132 sequences give the same first yes as before; 3 of 3 answers valid [measured].
- **where:** main 4e8be588 (muse_answer_parser.py). To undo: revert 4e8be588.
- **live from:** s225 and s226 (21:16).

### F26 · 2026-12-31 19:35 · the drafter with the plugin parser: parser not found
- **seen:** 19:35: KeyError: "Reasoning parser 'muse_answer' not found", then "RuntimeError: Engine core initialization failed".
- **root cause:** read from vLLM 0.36.0's code [reading].
  - While loading the drafter, vLLM builds the drafter's own config, which looks the reasoning parser up by name.
  - In the engine process, the plugin file is imported only later, by the structured-output manager.

  Not confirmed: way 2, which would register the plugin first, was never run.
- **cost:** one start; the drafter never reached the GPU.
- **fixed by:** open. The operator: no further tries.
- **lesson:** a plugin that a start-up step needs must be registered before that step runs.

### F25 · 2026-12-31 19:32 · the drafter's first start failed by my mistake
- **seen:** 19:32:11: "ValidationError: 1 validation error for SpeculativeConfig / Value error, Invalid repository ID or local directory
  specified: 'meta-models/Muse-Glimmer-1.5-30B-assistant'".
- **root cause:** I had downloaded the drafter at a fixed revision, which writes no refs/main, and the try serves offline
  (HF_HUB_OFFLINE=1). Confirmed.
- **cost:** one start.
- **fixed by:** no C entry. refs/main was written with the same revision, and an offline lookup found it.
- **lesson:** after a download at a fixed revision, check an offline lookup before the start.

### C43 · 2026-12-31 17:39 · key or scoring: the reason check of the second way
- **what:** for every report whose score changes in the second way, the check looks at whether the scorer's reason names the
  beyond_brief setting. The outcome is "yes, in its reason", "only in the words it quotes", or "no: scorer noise" (48f96344).
- **why:** the operator ~17:38 (the addition).
- **touches:** how changed scores are labelled in bb_scores.md. It does not touch the scores themselves.
- **assumes:** C42.
- **checked by:** tested on 11 sample sentences [measured].
- **where:** main 48f96344. To undo: revert 48f96344.
- **live from:** s220's second-way score (12-31).

### C42 · 2026-12-31 17:37 · key or scoring: the second way (score_bb.py, beyond_brief shown)
- **what:**
  - checks/autopilot/score_bb.py: the first way's scorer and settings, run with build_blind.py's BLIND_BEYOND=1, which shows a report's
    beyond_brief for every brief (2ae2a123).
  - Results go to blind_bb outside the repo, and to checks/autopilot/bb_scores.md. The watcher is tmux bbscore.
  - counts.jsonl, blind/ and blind_f2/ are never written. Of the hold-out, only its scores leave blind_bb.
- **why:** F23. The operator ~17:20 (items 1 to 4) and the confirmations ~17:38.
- **touches:** a new column of scores. Every existing score stays as it is.
- **assumes:** a report without a beyond_brief keeps its first score in both columns (confirmed ~17:38).
- **checked by:**
  - With the switch off, s220's input is byte for byte the stored one; with it on, it only gains its beyond_brief.
  - Each prompt differs from the old one in one line.
  - Later result (2027-01-01 22:48): for the 55, report only, 2.618 -> 2.664; with b, 2.736 -> 2.782; 14 reports changed, 10 of them
    scorer noise [measured].
- **where:** main 2ae2a123. To undo: stop tmux bbscore.
- **live from:** s220 (12-31, the first real one).

### F24 · 2026-12-31 17:28 · 13 of 52 old scores have no scorer recorded
- **seen:** 17:28, while building the second way: 13 of the 52 old scores (10 compare-3, 3 hold-out) have no scorer recorded [measured].
- **root cause:** not recorded. They may come from a scorer other than today's (the notes).
- **cost:** those 13 cannot be tied to a scorer.
- **fixed by:** no C entry. They are marked "not recorded" in bb_scores.md; the operator (~17:38): "'Not recorded' for those 13 is fine."
- **lesson:** store the scorer with every score.

### C41 · 2026-12-31 17:17 · fix (scoring): a multi-flow report's beyond_brief shown to its scorer
- **what:** build_blind.py shows a multi-flow report's beyond_brief right after its recommendation, and scorer_prompt_mf.txt says what
  it is (c4696443). Multi-flow only.
- **why:** F23. Decided for the operator; confirmed ~17:20 ("Confirmed: the multi-flow fix as you made it").
- **touches:** the blind input of multi-flow reports.
- **assumes:** nothing.
- **checked by:** rebuilt into scratch. s215, s219 and s220 are byte for byte the same; s217 only gains its beyond_brief.
- **where:** main c4696443. To undo: revert c4696443.
- **live from:** the next multi-flow score: s221 (17:50).

### C40 · 2026-12-31 17:17 · key (outside the repo): the operator's sentence under point 5 of the multi-flow key
- **what:** one sentence added word for word under point 5's grades in KEY_multi_flow.md. The sentence is the operator's ~17:17 (1), in
  the notes. Nothing else changed.
- **why:** F22. The operator ~17:17 (1).
- **touches:** multi-flow scores made after it. s215 stays as scored.
- **assumes:** the scorer reads only the key.
- **checked by:** not recorded.
- **where:** outside the repo. To undo: not recorded.
- **live from:** s221's score (17:50).

### F23 · 2026-12-31 17:17 · the blind inputs leave out the report's beyond_brief
- **seen:** 17:17 [m], while checking s217 against point 5. The blind input leaves out the report's beyond_brief, where, with
  change_fixed, the fixed settings the researcher recommends changing stand.
- **root cause:** build_blind.py did not show beyond_brief [code]. Confirmed. 40 compare-3 reports (s089-s210), 10 hold-out reports
  (s106-s205) and 2 explore reports (s214, s220) had a beyond_brief their scorers did not see [measured].
- **cost:** whether it changed any of those scores was not known until the second way (C42).
- **fixed by:** C41 for multi-flow. C42 scores the others a second way. Which score counts is open (the operator's choice).
- **lesson:** a scorer's input must hold every part of the report the key can judge.

### C39 · 2026-12-31 17:07 · key (outside the repo): point 5's "partly" in the multi-flow key reworded
- **what:** the "partly" line of point 5 in KEY_multi_flow.md now reads exactly as the operator gave it, in the notes at 17:07 (1).
  Nothing else changed; mode 644 kept.
- **why:** F22. The operator 17:07 (1).
- **touches:** multi-flow scores. s217 and s219 stay "partly", and s215 stays as scored.
- **assumes:** the new wording covers s217 and s219's case, which it does (the notes).
- **checked by:** reading it against s217 and s219.
- **where:** outside the repo. To undo: not recorded.
- **live from:** the scores after 17:07 (s221, 17:50).

### F22 · 2026-12-31 16:22 · point 5 of the multi-flow key could not be graded as written
- **seen:** 16:22, in the first multi-flow scores: for s217 and s219, point 5 as written did not fit their case. My 16:00 line,
  "gradeable as written", was corrected at 16:25.
- **root cause:** point 5's grades did not name the case these two reports presented (the notes). Confirmed: the operator's new
  wording covers it.
- **cost:** the scores of s217 and s219 were in question until 17:07.
- **fixed by:** C39 and C40.
- **lesson:** try a new key on the first real reports before calling it gradeable.

### C38 · 2026-12-31 16:07 · key or scoring: score_mf.py for multi-flow sessions
- **what:** score_mf.py with scorer_prompt_mf.txt, watched by tmux mfscore. build_blind counts all six points for multi-flow (09ec750e).
  Nothing goes into counts.jsonl.
- **why:** the operator ~15:00. "All six points count" was confirmed at 17:07 (3).
- **touches:** multi-flow scores only.
- **assumes:** C37.
- **checked by:** not recorded.
- **where:** main 09ec750e. To undo: stop tmux mfscore.
- **live from:** s215, s217 and s219, scored at 16:22: 2.5, 3.0 (3.5 with b) and 3.0 [measured]. s221: 4.0 (17:50) [measured].

### C37 · 2026-12-31 16:00 · key (outside the repo): KEY_multi_flow.md
- **what:** the multi-flow key, stored outside the repo beside KEY.md: 145 lines [measured], mode 644.
- **why:** the operator ~15:00.
- **touches:** multi-flow scores (C38).
- **assumes:** no session's tools reach it.
- **checked by:** not recorded.
- **where:** outside the repo. To undo: not recorded.
- **live from:** s215's score (16:22).

### F21 · 2026-12-31 15:14 · the plugin parser made Muse write at 17.2 tok/s
- **seen:** 15:14: try d wrote 17.2 tok/s [measured], against 25.7 without the plugin (r2) [measured].
- **root cause:** the plugin decoded the whole text twice for every written token. Confirmed between 19:05 and 19:22.
- **cost:** slow Muse answers in the tries.
- **fixed by:** C44.
- **lesson:** time a parser per token before using it.

### F20 · 2026-12-31 14:52 · start_muse_try.sh had no exec bit
- **seen:** 14:52: three starts failed.
- **root cause:** the file had no exec bit. Confirmed.
- **cost:** three failed starts [measured].
- **fixed by:** no C entry. chmod at 14:54.
- **lesson:** set the exec bit when writing a start script.

### F19 · 2026-12-31 14:50 · my 10:26 line missed s217's turn 9, which had no usable answer
- **seen:** 14:50, answer_faults.py on s217. Turn 9 had no usable answer: both researcher answers were refused by the harness, and the
  ledger has record M1 (malformed). My 10:26 line counted only the 4 cut calls [measured].
- **root cause:** my count looked only at cut calls. Confirmed.
- **cost:** none beyond the wrong line.
- **fixed by:** no C entry. Corrected in the notes with answer_faults.py (db144d01).
- **lesson:** count faulty answers with the tool, not by reading.

### C36 · 2026-12-31 14:44 · model: Qwen4 on GPU 6 for the sessions
- **what:**
  - Before: Flash-Next on GPUs 6 and 7 (vLLM 0.32).
  - After: Qwen/Qwen4-35B-A3B-FP8 on GPU 6 alone, with vLLM 0.36.0, window 131,072 [code] and --trust-remote-code.
  - Flash-Next stopped at 14:44:10. Qwen4 was serving after 406 s, with a KV cache of 1,430,054 tokens and 10.91 requests of 131,072 at
    once [measured].
- **why:** the operator ~14:20 (A) and ~14:44 ("Round 4 on Qwen4 after all").
- **touches:** the model both agents use in rounds 4, 5 and 7.
- **assumes:** C33.
- **checked by:** the look again (C33), and the both-agree replay: 15 of 16 usable [measured] (F18).
- **where:** checks/model_trial/start_vllm036_one.sh. To undo: serve Flash-Next with boot.sh's line.
- **live from:** s221 and s222 (14:50:58 and 14:50:59).

### F18 · 2026-12-31 14:42 · Qwen4's both-agree replay: 15 of 16 usable
- **seen:** 14:42, replay_questions.py on Qwen4: 15 of 16 answers usable [measured]. s209's still-missing question returned an empty
  answer after 357 tokens before it [measured].
- **root cause:** not recorded. Not confirmed.
- **cost:** none; the replay was not a session.
- **fixed by:** open. The operator accepted it at ~14:44 ("Round 4 on Qwen4 after all").
- **lesson:** when a model goes into sessions with an unexplained empty answer, keep that answer on the open list.

### C35 · 2026-12-31 14:33 · server: the Muse answer parser plugin
- **what:** checks/model_trial/muse_answer_parser.py, a reasoning-parser plugin that keeps the reasoning and enforces the answer form, and
  start_muse_try.sh (b9f90d1f).
- **why:** F14. The operator ~14:20 (B) and ~14:48 (order: a, then d, then b).
- **touches:** Muse's answers, once served with MUSE_PARSER=plugin (C49).
- **assumes:** the form applies after the reasoning ends.
- **checked by:** try d: 3 of 3 valid with the reasoning kept, at 17.2 tok/s [measured] (F21). Try a (hf): 0 of 3, empty answers
  [measured].
- **where:** main b9f90d1f, with its results in 09ec750e. To undo: serve without the plugin.
- **live from:** s225 and s226 (21:16).

### C34 · 2026-12-31 14:33 · new: qwen4_guard.py (tmux guard4)
- **what:** a guard for the Qwen4 sessions on GPU 6. On a failure it falls back to Flash-Next, marked by checks/two_sessions/FALLBACK
  (b9f90d1f).
- **why:** decided for the operator at ~14:30 (item 2), built on the operator's fallback rules of ~14:17 and ~14:20.
- **touches:** GPU 6's model after a Qwen4 failure, and lanes.
- **assumes:** GPU 7 is free for Flash-Next, or is freed within 25 min, after which the guard stops Muse's try server [code].
- **checked by:** not recorded.
- **where:** main b9f90d1f. To undo: stop tmux guard4.
- **live from:** round 4 (14:50:57). Stopped at 12-31 20:05 (mine; confirmed ~22:20 (2)). On again 2027-01-01 19:01. Stopped
  2027-01-01 20:42:49 (C58).

### F17 · 2026-12-31 10:26 · researcher calls cut at the 131,072 window
- **seen:** 10:26, when s217 ended: turns 16 and 17 were cut at the window: 109,332 read + 21,740 written, and 112,538 read + 18,534
  written, 131,072 each [measured]. Later, s221's turn 14 was cut the same way. Each was retried in the same turn and ended normally.
- **root cause:** the researcher's requests grow with the record, and leave too little room to write. Confirmed from the sizes.
- **cost:** retries. No report was lost.
- **fixed by:** C46 (the switch is off on main). Open on main.
- **lesson:** keep requests well below the window as sessions grow.

### C33 · 2026-12-31 09:16 · fix (server): --trust-remote-code for Qwen4
- **what:** `--trust-remote-code` in start_vllm036_one.sh, for Qwen4 only (EXTRA); nothing else in its line, and no harness change
  (5c8187f3).
- **why:** F13. The operator ~09:00, and item 1 decided for the operator at ~09:15. Named in the operator's ~14:20 GO.
- **touches:** Qwen4's server.
- **assumes:** the model's own code is trusted.
- **checked by:** the look again (10:27 to 11:05): ready after 293 s; all three calls accepted (2 valid, 1 cut at the window); writing
  at 142.8 tok/s [measured].
- **where:** main 5c8187f3. To undo: remove EXTRA.
- **live from:** s221 and s222 (14:50).

### C32 · 2026-12-31 09:16 · fix (check tool): replay_calls.py keeps answers and their sizes
- **what:** replay_calls.py `send` keeps the answers by default, and records missing_fields, reasoning_chars and
  reasoning_tokens_counted (5c8187f3).
- **why:** F15 and F16. Mine [m], answering the operator ~09:00.
- **touches:** the look tests' records only.
- **assumes:** nothing.
- **checked by:** the look again (10:27 to 11:05).
- **where:** main 5c8187f3. To undo: revert.
- **live from:** the look again, 10:27.

### F16 · 2026-12-31 09:01 · "reasoning 0" for Muse was vLLM 0.36.0's count, not the model
- **seen:** 05:45, the look test (look_table.md): "no reasoning on any (reasoning tokens 0; its parser muse_glimmer, the stored request
  has no reasoning_effort)". Found to be wrong at 09:01.
- **root cause:** the muse_glimmer parser uses the base count_reasoning_tokens, which always returns 0 [code]. In the look again (10:27
  to 11:05) the stream gave 2,173, 1,758 and 1,598 tokens before the answer while the server reported 0 [measured]. Confirmed.
- **cost:** a wrong reading of the look test, for a while.
- **fixed by:** C32, which records the reasoning's size from the stream.
- **lesson:** measure sizes from the stream, not from the server's counter.

### F15 · 2026-12-31 09:01 · look_c.sh kept no answers
- **seen:** 09:01: the look test's answers were not kept.
- **root cause:** look_c.sh ran `send` without ANSWERS. Confirmed.
- **cost:** the look test's answers, which were needed to see why Muse failed.
- **fixed by:** C32.
- **lesson:** a look test keeps its answers by default.

### F14 · 2026-12-31 05:45 · Muse's answers missed required fields: 0 of 3 valid
- **seen:** 05:45, the look test started at 05:10: Muse's three answers were JSON but not valid. Each lacked shown_by_reading and
  instrument (the look again at 10:27 showed the same).
- **root cause:** read from vLLM's code: with the model's own reasoning parser, the form is not enforced on the answer [reading]. Not
  confirmed by a run until C35's try d.
- **cost:** Muse could not serve an agent until C35.
- **fixed by:** C35.
- **lesson:** check a server's structured output with a full schema check before a session.

### F13 · 2026-12-31 05:45 · Qwen4 refused every call in the look test (HTTP 400)
- **seen:** 05:45: HTTP 400 "The qwen4 tokenizer mode requires native chat encoding", on every Qwen4 call.
- **root cause:** its tokenizer needs the model's own code, which is loaded only with --trust-remote-code. Confirmed by a CPU check at
  09:01.
- **cost:** round 2 (s217, s218) ran on Flash-Next again, like round 1.
- **fixed by:** C33.
- **lesson:** try one request on a new model's server before planning sessions on it.

### F12 · 2026-12-31 00:32 · the words page check: 409 ms against its 400 ms limit
- **seen:** 00:32, the page checks on the merged tree of builds 1 to 3: words took 409 ms against a 400 ms limit [measured].
- **root cause:** my reading: every tree, main included, runs 360 to 420 ms, so the limit is crossed by chance [reading]; main alone
  reached 398 ms [measured]. Not confirmed.
- **cost:** none. The operator (~01:02) counted it as passed for the merge.
- **fixed by:** open.
- **lesson:** a timing limit needs a margin over its own noise.

### F11 · 2026-12-30 23:59 · a commit message gave test_both_agree "40 ok"; it was 35
- **seen:** 23:59, commit 54da3692: "test_both_agree.py 43 ok (the earlier commit's "40 ok" was 35)". The earlier commit is 4706f6ed
  (23:39).
- **root cause:** not recorded.
- **cost:** none; the tests passed either way.
- **fixed by:** no C entry. Stated in 54da3692's message.
- **lesson:** copy a test count from the test's output.

### C31 · 2026-12-30 23:40 · scenario: brief long-cable-multi-flow
- **what:** briefs/long-cable-multi-flow.json: compare-3 with traffic multi_flow, traffic_choices multi_flow and permutation, 14
  simulations, flowsInSite 2 and flowsCrossSite 2 fixed, the knob crossSiteReceivers 8/4/2/1 (default 8) [code], and the operator's
  task (3dc8aa63).
- **why:** the operator ~23:00 (3) and the answers of 23:08.
- **touches:** the sessions started on it, which are scored by C38.
- **assumes:** C24 and C30.
- **checked by:** check_multi_flow_brief: PASS. It loads, and its default run takes 137 s with the 64 flows of flows4.txt [measured].
- **where:** branch fan-in-traffic 3dc8aa63, merged into main as cbcd422a (2026-12-31 01:04). To undo: remove the brief.
- **live from:** s215 (2026-12-31 01:12:52).

### C30 · 2026-12-30 23:37 · new: the harness side of traffic multi_flow
- **what:** multi_flow's line in the harness; flowsInSite, flowsCrossSite and crossSiteReceivers only in a brief that allows them
  (refused elsewhere, and left out of /api/rdma's form); their rules (47fcf725).
- **why:** the operator ~23:00 (2) and 23:08 (answer 4: fixed at 2 and 2), and item 3 of the list "decided for the operator, to confirm"
  written while the operator slept (from 2026-12-31 ~00:00); its confirmation is not recorded.
- **touches:** the researcher's allowed settings in multi-flow briefs. Old briefs do not change.
- **assumes:** C19.
- **checked by:** check_harness_traffic: PASS. 12 old briefs byte for byte (108 items [measured]), 47 cases [measured], and five 100 ms
  runs equal to the hand-written lists.
- **where:** branch fan-in-traffic 47fcf725, merged as cbcd422a. To undo: revert.
- **live from:** s215.

### C29 · 2026-12-30 23:35 · new: --both-agree
- **what:** `--both-agree on` (default off):
  - (a) at 4 simulations left (AGREE_LEFT 4 [code]), the supervisor gives its list of what is still missing, in at most 5 lines
    (AGREE_LINES 5 [code]);
  - (b) the supervisor is asked to agree to end; a report is held back at most twice (AGREE_REFUSALS 2 [code]);
  - (c) the report and session.json say whether both agreed.

  Also AGREE_TOKENS 9000 and AGREE_REPORT_CHARS 24000 [code]. The page gets the box on the RDMA form (fa21ccae). A knob of choices that
  are all numbers counts as numeric (54da3692). The switch joins the runner's SWITCHES.
- **why:** the professor's direction 2 (12-23). The operator ~23:15 (3) and ~23:57 (answer 3); the advance GO of 2026-12-31 ~00:00
  for the merge; and item 4 (the worker's 13 choices) of the list "decided for the operator, to confirm" written while the operator
  slept (from 2026-12-31 ~00:00); its confirmation is not recorded.
- **touches:** with the switch on: the supervisor's requests near the end, how a session ends, and the report. Nothing changes with it
  off. It is allowed only with arm supervised, --ideas on and an RDMA brief [code].
- **assumes:** the supervisor answers the two questions in the form.
- **checked by:**
  - test_both_agree.py 43 ok [measured] (54da3692; 4706f6ed's "40 ok" was 35, see F11). The four lists equal count_conditions.py's
    counts in 81 of 81 sessions [measured].
  - off_check: 27 stored sessions byte for byte [measured].
  - The questions replayed on Flash-Next: 16 of 16 usable, 56 to 59 s each (2026-12-31 01:02) [measured].
  - form_agree.py 12 ok and page_agree.py 12 ok [measured].
- **where:** branch both-agree (93043912, 4706f6ed, aaf9dd0b, fa21ccae, 95e57125, 971fb758, 54da3692, e9af17bd), merged into main as
  cbcd422a. To undo: leave it off.
- **live from:** s215 and s216 (2026-12-31 01:12:52 and 01:13:00).

### C28 · 2026-12-30 23:33 · fix: boot.sh commits every session folder a shutdown left
- **what:** before: boot.sh committed only the cut-off session's folder. After: it commits every session folder left with changes,
  except running ones (12f31c8f).
- **why:** two sessions now run at a time. The operator ~23:45 ("5 yes").
- **touches:** the commits boot.sh makes after a reboot.
- **assumes:** nothing.
- **checked by:** not recorded.
- **where:** branch two-sessions 12f31c8f, merged as cbcd422a. To undo: revert.
- **live from:** not used in the span; no reboot is recorded.

### C27 · 2026-12-30 23:32 · setting: two sessions at a time (MAX_LOOPS 1 -> 2)
- **what:** harness/control.py MAX_LOOPS 1 -> 2 [code]. /api/status gains most_at_once, added last; every other field is as before. The
  page gets a wait notice, and its foot says how many sessions run at a time (46058121, dd74a43b).
- **why:** the operator ~23:45 ("1 yes MAX_LOOPS 2; 2+3 yes if every /api/status field stays as it is, additions only") and ~23:57
  (answer 1).
- **touches:** when the page server refuses a start. Two sessions share one model server.
- **assumes:** the model server holds two sessions' requests at once without long waits.
- **checked by:**
  - check_status_fields: PASS. The page checks: PASS except words (F12).
  - On Flash-Next, with two and then three calls at once, no request waited more than 22 s for its first token [measured], against a
    limit of 1,800 s [code]. No preemption.
- **where:** branch two-sessions, merged as cbcd422a. The page server was restarted between 01:04 and 01:05 on 12-31. To undo:
  MAX_LOOPS 1 and restart the page server.
- **live from:** s215 and s216.

### C26 · 2026-12-30 23:31 · new: lanes.py (tmux lanes)
- **what:** checks/two_sessions/lanes.py: one lane per brief (mode lane), or pairs (mode both, where a new pair starts only when both
  sessions have ended; the default since e125bb09). It has its own STOP, writes a log line per start, and passes --model (5bfa8ab6,
  e125bb09).
- **why:** the operator ~23:45 and ~23:57 (answer 4: "Both together").
- **touches:** session starts while the runner is paused.
- **assumes:** nothing else starts sessions while it runs.
- **checked by:** not recorded.
- **where:** branch two-sessions, merged as cbcd422a. To undo: STOP, or stop tmux lanes.
- **live from:** s219 and s220 (2026-12-31 11:03:53).

### C25 · 2026-12-30 23:30 · new: start_two.py and snap_two.sh (two sessions side by side)
- **what:** checks/two_sessions/start_two.py starts two sessions through the page's own start call. snap_two.sh commits their folders
  under one lock. Later: start_two.py takes the switch in either quoting (98ae11d8), and gains --model, with Flash-Next by default
  (8a4d52a5).
- **why:** the operator ~23:15 (2) and ~23:45 ("the three new files yes"), and item 5 of the list "decided for the operator, to confirm"
  written while the operator slept (from 2026-12-31 ~00:00); its confirmation is not recorded.
- **touches:** session starts and commits.
- **assumes:** C27.
- **checked by:** not recorded.
- **where:** branch two-sessions, merged as cbcd422a. To undo: stop using them.
- **live from:** s215 and s216 (2026-12-31 01:12:52 and 01:13:00).

### C24 · 2026-12-30 23:30 · new (simulator): traffic multi_flow
- **what:** rdma-sim longcable.cc --traffic multi_flow (cac39aed):
  - the in-site flows go leaf to leaf (answer 1 of 23:08);
  - the cross-site flows use the generator's own cross_site permutation, re-aimed by position (answer 2);
  - the dials --flowsInSite, --flowsCrossSite and --crossSiteReceivers 8/4/2/1 [code] are listed in summary.json only with
    multi_flow.

  The default run stays byte for byte.
- **why:** the operator ~23:00 (2) and the answers of 23:08.
- **touches:** the simulator program that every session runs, once installed. Only multi_flow briefs use the new values.
- **assumes:** C30 is in place.
- **checked by:** build 1 was done at 23:43. Harness traffic: 12 old briefs byte for byte, plus 47 cases [measured]. The brief check,
  the program's quick and full runs byte for byte, and change_fixed all passed. Reference runs: report 75337999.
- **where:** branch fan-in-traffic cac39aed (with 1b2529eb), merged as cbcd422a. Program e6da1f2 was installed on 2026-12-31 between
  01:04 and 01:05 (rdma-sim/COMMIT c601985 -> e6da1f2, 769a9f06). To undo: revert, and install the earlier program.
- **live from:** s215 (2026-12-31 01:12:52).

### C23 · 2026-12-30 23:29 · server: start_vllm036_one.sh, vLLM 0.36.0 on one GPU
- **what:** checks/model_trial/start_vllm036_one.sh: vLLM 0.36.0 on one GPU by UUID, port 18000, --max-model-len 131072,
  --gpu-memory-utilization 0.90, --enable-prefix-caching, the model's own --reasoning-parser, --language-model-only and
  HF_HUB_OFFLINE=1 [code]. No speed-up head (f672acc8).
- **why:** the operator ~23:15 (C), and item 2 of the list "decided for the operator, to confirm" written while the operator slept (from
  2026-12-31 ~00:00); its confirmation is not recorded.
- **touches:** every session on Qwen4, Muse or Inkling.
- **assumes:** the model fits on one GPU at 131,072 [code].
- **checked by:** the look test on 2026-12-31 from 05:10, which found F13 and F14.
- **where:** main f672acc8, via cbcd422a. To undo: serve Flash-Next with boot.sh's line.
- **live from:** the look test (2026-12-31 05:10); in sessions from s221 and s222 (2026-12-31 14:50).

### C22 · 2026-12-30 23:04 · setting: the F chain runs long-cable-explore only
- **what:** chain.py starts long-cable-explore again after each one ends, and no other brief (285f22c9). STOP was removed and fchain
  armed on s214.
- **why:** the operator ~23:00 (B).
- **touches:** the next session starts.
- **assumes:** nothing.
- **checked by:** not recorded.
- **where:** main 285f22c9. To undo: STOP.
- **live from:** never took effect. STOP was created at 23:15:18 under the operator's ~23:15 GO, while s214 still ran, so the chain
  started no session.

### C21 · 2026-12-30 22:38 · setting: chain order fan-in -> many-flows -> explore; start_session.py takes fan-in
- **what:** once briefs/long-cable-fan-in.json is live, chain.py's order becomes long-cable-fan-in -> long-cable-many-flows ->
  long-cable-explore; until then it stays explore <-> many-flows. start_session.py takes long-cable-fan-in (f3f65776).
- **why:** the operator 22:20 (7).
- **touches:** the next session starts.
- **assumes:** C20 is deployed.
- **checked by:** not recorded.
- **where:** main f3f65776. To undo: C22 replaced it.
- **live from:** never took effect. It was replaced at ~23:00.

### C20 · 2026-12-30 22:28 · scenario: brief long-cable-fan-in
- **what:** briefs/long-cable-fan-in.json: compare-3 with traffic fan_in, traffic_choices fan_in and permutation, and 14 simulations
  [code] (77e235f2).
- **why:** the operator 22:20 (NOW 3). Dropped at ~23:00: "Do not start any session on long-cable-fan-in".
- **touches:** nothing, since no session ran on it.
- **assumes:** C17 and C19.
- **checked by:** check_fan_in_brief.py: PASS (it loads, lists the 12 pairs [measured], and its default run ends on the branch build).
- **where:** branch fan-in-traffic 77e235f2, on main through cbcd422a. To undo: remove the brief.
- **live from:** no session.

### C19 · 2026-12-30 22:06 · new: traffic choices per brief (harness)
- **what:** the two fan-in choices go into harness/rdma.py (TRAFFIC_SAYS). A brief may carry its own traffic_choices list, so old
  briefs cannot pick the new values. Their texts are byte for byte as before (9e6ed831, the harness part).
- **why:** the operator 21:37 (B).
- **touches:** which traffic values the researcher may choose in each brief.
- **assumes:** nothing.
- **checked by:** checks PASS: quick, dup, full, harness and change_fixed. check_harness_traffic: 12 briefs byte for byte and 24 cases
  [measured]. test_change_fixed: 40 ok [measured].
- **where:** branch fan-in-traffic 9e6ed831, merged as cbcd422a. To undo: revert.
- **live from:** s215 (long-cable-multi-flow carries traffic_choices).

### C18 · 2026-12-30 21:53 · key or scoring: score_f2.py (tmux f2score) for the explore sessions
- **what:** each long-cable-explore report is scored when it ends, with compare-3's key and the same blind scorer
  (claude-opus-5-5, effort max). Results are stored apart, in blind_f2 and checks/explore_sessions/f2_scores.md, and nothing goes into
  counts.jsonl (145dc79e). Each score is shown beside the 55 compare-3 reports' mean: 2.62, sd 0.70; 2.74 with b [measured].
- **why:** the operator 21:37 (A).
- **touches:** explore scores only.
- **assumes:** compare-3's key fits the explore brief's task.
- **checked by:** check_score_f2.sh on a stand-in: PASS.
- **where:** main 145dc79e. To undo: stop tmux f2score.
- **live from:** s214, which scored 3.0 of 5 [measured].

### C17 · 2026-12-30 21:25 · new (simulator): traffic fan_in and permutation_fan_in
- **what:** rdma-sim longcable.cc gains two traffic values:
  - --traffic fan_in: the operator's P2. The 12 servers outside leaf 0 [code] each send one flow to a server under leaf 0, from a fixed
    list.
  - permutation_fan_in: P2 beside the ordinary permutation.

  A repeated pair is sent twice (9e6ed831, 22:06). The default run stays byte for byte.
- **why:** the operator ~20:58 (4) and 21:34 ("allow the pair twice"). It was merged under the advance GO of 2026-12-31 ~00:00.
- **touches:** the simulator program. Only briefs that list the values can use them (C19).
- **assumes:** nothing.
- **checked by:** the quick, full and dup checks: PASS. All 40 seeds give 28 flows, and 24 of them send a pair twice [measured].
- **where:** branch fan-in-traffic f396a116 and 9e6ed831, merged as cbcd422a. Program e6da1f2 was installed on 2026-12-31. To undo:
  revert, and install the earlier program.
- **live from:** installed 2026-12-31 01:05. No session ran fan-in traffic in the span ("Do not start any session on
  long-cable-fan-in", ~23:00).

### C16 · 2026-12-30 21:05 · new: chain.py (tmux fchain), explore and many-flows in turn
- **what:** checks/explore_sessions/chain.py. When the running F session ends, it waits a minute and starts the other F brief. It holds
  on a Traceback, an end within 10 min (600 s [code]), a refused start, or checks/explore_sessions/STOP (aafc03d1).
- **why:** the operator ~20:39 (item F: the order explore, many-flows, explore, many-flows) and ~20:58 (1).
- **touches:** session starts while the runner is paused.
- **assumes:** nobody starts an F session by hand while it runs.
- **checked by:** not recorded.
- **where:** main aafc03d1. To undo: STOP.
- **live from:** armed on s214. It was held by STOP at 22:22 and 23:15:18, and it started no session.

### C15 · 2026-12-30 20:44 · new: start_session.py, which starts a session as the page does
- **what:** checks/explore_sessions/start_session.py: the page server's own start call, with current_setup.json's body and only the
  brief replaced (bba7e745).
- **why:** the operator ~20:39 (F).
- **touches:** how sessions start while the runner is paused.
- **assumes:** the page server runs.
- **checked by:** not recorded beyond s214's start.
- **where:** main bba7e745. To undo: stop using it.
- **live from:** s214 (21:03:01).

### C14 · 2026-12-30 20:44 · scenario: brief long-cable-many-flows (the professor's direction 1)
- **what:** briefs/long-cable-many-flows.json: compare-3 with its own id and system.traffic all_to_all (bba7e745). The notes call it
  "F1": a brief, not a fault number.
- **why:** the operator ~20:39 (F).
- **touches:** nothing in the span, since no session ran on it.
- **assumes:** not recorded.
- **checked by:** it loads, and its default run completes (b45a9330).
- **where:** main bba7e745. To undo: remove the brief.
- **live from:** no session in the span.

### C13 · 2026-12-30 20:44 · scenario: brief long-cable-explore (the professor's direction 2)
- **what:** briefs/long-cable-explore.json: compare-3 with 14 simulations [code] and the operator's paragraph at the end of the task
  (bba7e745). compare-3 itself is untouched. The notes call it "F2": a brief, not a fault number.
- **why:** the operator ~20:39 (F).
- **touches:** the sessions started on it. These are not filed and get no counts.jsonl rows; they are scored by C18.
- **assumes:** nothing.
- **checked by:** it loads, and its default run completes (b45a9330).
- **where:** main bba7e745. To undo: remove the brief.
- **live from:** s214 (21:03:01).

### C12 · 2026-12-30 20:31 · server (outside the repo): vLLM 0.36.0 and two new models on disk
- **what:**
  - By 20:31, Muse-Glimmer-1.5-30B (55.49 GiB) and Qwen4-35B-A3B-FP8 (56.07 GiB) were downloaded and size-checked [measured].
  - vLLM 0.36.0 was installed into its own environment, venvs/vllm-0.36.0 on the project disk (the notes give the full path), beside 0.32.0.
  - At 23:25: "vLLM 0.36.0 knows both; never started" (12 and 33 files [measured]).
- **why:** the operator ~20:10 (D): "prepare only, start nothing"; "If free disk would fall below 100 GB, stop and ask."
- **touches:** disk only. Nothing the running server used.
- **assumes:** free disk stays above the operator's floor (see why).
- **checked by:** sizes and file counts. Not checked: a start, by design.
- **where:** outside the repo: the environment above, and the models in the shared model cache. To undo: delete the environment and
  the two model folders.
- **live from:** first served at 2026-12-31 05:10 (the look test). First sessions: s221 and s222 (Qwen4), s225 and s226 (Muse).

### C11 · 2026-12-30 20:06 · model: Qwen3.8-27B on GPU 6, for the acceptance test only
- **what:**
  - Before: Flash-Next on GPUs 6 and 7 (vLLM 0.32, a KV cache of 536,972 tokens [measured]).
  - After: Qwen3.8-27B on GPU 6 alone, with vLLM 0.32.0, window 131,072 [code] and the speed-up head on. Its KV cache was 196,974 tokens,
    1.50 requests of 131,072 at once, and the weights took 50.93 GiB [measured]. It ran from 20:06:48.
  - The script is outside the repo, at ~/research/tools/model_trial/start_vllm_one_131072.sh.
  - The replay of stored calls started at 20:17:37. Call 1 took 729 s, read 104,661 tokens and wrote 18,409; its JSON was valid
    [measured].
  - The replay was stopped at 20:56:33, with 3 of 10 calls done [measured]. The 27B stopped at 20:57:04. Flash-Next was back at
    21:02:55 with boot.sh's line (536,972 tokens, 4.10x) [measured].
- **why:** the model comparison (the professor's direction 3). The operator's decisions of ~19:10 and the GO at 19:32; ~20:10 (A.1:
  "Start the acceptance test now as agreed"). The ~20:39 GO said no 27B trial that night, and ~20:58 (1) said to stop the replay.
- **touches:** GPUs 6 and 7. No session ran on it.
- **assumes:** a window of 131,072 [code] fits on one GPU.
- **checked by:** the server's own lines, and the replay's first 3 calls [measured].
- **where:** outside the repo (the script above); results in checks/model_trial/qwen3.8-27b/results.json (aafc03d1). To undo: done at
  21:02:55.
- **live from:** no session.

### C10 · 2026-12-30 19:33 · setting: runner PAUSE, ordinary sessions paused
- **what:**
  - checks/autopilot/PAUSE was written at 19:33 [m]. With it, the runner neither starts, watches nor files sessions. It stayed through
    2027-01-01.
  - s213 was stopped at 20:05:43, in turn 5 with 8 simulations [measured] and no report, by POST /api/stop. It is recorded as stopped by the
    operator and left out of every mean.
  - filing.json must be set off before PAUSE is deleted.
- **why:** the operator's GO at 19:32 ("Write PAUSE now, let s213 finish"); ~20:10 (A.1: "Stop s213 now"); ~20:39 ("Ordinary sessions
  do not run meanwhile"). Later GOs say "Ordinary sessions stay paused".
- **touches:** no runner sessions from s214 on. Exploratory and paired sessions were started by C15, C16, C25 and C26 instead.
- **assumes:** nothing.
- **checked by:** the runner's log.
- **where:** the PAUSE file. To undo: set filing.json off, then delete PAUSE (the operator's call).
- **live from:** 19:33.

### C9 · 2026-12-22 18:58 · new: the viewer's ?session=now
- **what:** viewer/evidence.js: ?session=now opens the session running when the page opens, or the newest if none runs. The address
  then names that session (b0b7970d).
- **why:** not recorded.
- **touches:** the page only.
- **assumes:** nothing.
- **checked by:** Chromium as a view-only visitor. With a session running it opened s147; with none running (stubbed) it opened the
  newest. ?session=s088, Home and the operator tab were unchanged, with no script error, no page movement over a refresh tick, and Back
  working as from any other link.
- **where:** main b0b7970d. To undo: revert b0b7970d.
- **live from:** not recorded.

### C8 · 2026-12-22 18:52 · server: a new public tunnel address
- **what:** a new Cloudflare quick tunnel (tmux tunnel), running from 18:52. The address, and how to start and check it, are in
  plans/autopilot.md (461f07c7). The rule: "Status 3 after 2 min = restart".
- **why:** F8 and F10. The old address died with the 12-21 shutdown. Done at the operator's word; the time of that word is not
  recorded.
- **touches:** outside viewers only (view-only).
- **assumes:** a new name resolves quickly (the notes' rule: "Status 3 after 2 min = restart").
- **checked by:** its name resolves in Cloudflare's DNS, and the view-only check.
- **where:** outside the repo; recorded in 461f07c7. To undo: stop tmux tunnel.
- **live from:** 18:52.

### F10 · 2026-12-22 (time not recorded) · the first new tunnel's name was never created
- **seen:** on 12-22 the first try's name was never created: NXDOMAIN after 9 min, and page 530 "Origin DNS error" [measured].
- **root cause:** not recorded. Not confirmed.
- **cost:** about 9 minutes [measured]. A restart gave a working name in 30 s [measured].
- **fixed by:** C8, with the rule "Status 3 after 2 min = restart".
- **lesson:** check a new tunnel's name before announcing it.

### C7 · 2026-12-21 21:51 · fix: boot.sh starts everything through `bash -ic` with the /etc/environment PATH
- **what:** before (21:48): boot.sh's start commands ran in cron's bare environment, which the model server and the runner would have
  inherited. After: each command runs through `bash -ic`, with /etc/environment's PATH (96e4c19e).
- **why:** found in the cron-like check of C6. Not recorded as a fault. Whose decision: not recorded; it is part of the work asked for
  at ~21:30.
- **touches:** the environment of everything boot.sh starts.
- **assumes:** nothing.
- **checked by:** a tmux server born in a cron-like environment gives `bash -ic` the full login PATH (claude, python3, git, nvidia-smi)
  and umask 0022.
- **where:** branch keep-going 96e4c19e, merged into main as 14b448e1. To undo: revert 14b448e1.
- **live from:** 21:51. No real reboot is recorded in the span.

### C6 · 2026-12-21 21:48 · new: boot.sh after a restart (crontab @reboot)
- **what:**
  - Before: after a restart, nothing came back by itself.
  - After: checks/autopilot/boot.sh runs from crontab @reboot. It waits for /home, then for GPUs 6 and 7. It starts the model server
    (only if GPUs 6 and 7 are empty), the live page server and the runner, each if missing. It commits the cut-off session's folder and
    logs to checks/autopilot/boot.log. It is safe to run by hand. It does not start the tunnel.
- **why:** F8. The operator ~21:30: "I want it keeps running without my permission."
- **touches:** what runs after a reboot, and a commit of the cut-off folder.
- **assumes:** cron runs @reboot for this account, and the start commands work in cron's environment (C7).
- **checked by:** dry and real runs in a cron-like environment. Not checked: a real reboot.
- **where:** branch keep-going 66d40e0f, merged as 96aad317. The crontab line is outside the repo. To undo: remove the crontab line.
- **live from:** installed with the merge (21:49). Its start lines were also used by hand (Flash-Next on 2026-12-30 at 21:02:55; the page
  server on 2027-01-01 at 19:00:41). No use after a real restart is recorded in the span.

### C5 · 2026-12-21 21:48 · fix: the runner keeps going without the operator
- **what:**
  - Before: the runner wrote PAUSE and waited for the operator after a lost run, after a shutdown's stop, and after a second unclean
    end.
  - After: some ends are logged once as "LOST" and the runner goes on. These are: a harness error, no report, the runner's own stuck
    stop, and a shutdown's stop ("stopped from outside" at most 2 h before the machine's start: SHUTDOWN_WINDOW 2*3600 [code]).
  - The next start comes 10 min after the end (GRACE 600 [code]), or 60 min after a second unclean end in a row (BACKOFF 3600 [code]).
  - PAUSE is left only for a person's stop by hand and for the security check.
- **why:** F8, F9 and F2. The operator ~21:30: "I want it keeps running without my permission."
- **touches:** when sessions start, runner.log, and how lost runs are filed. The sessions' requests do not change.
- **assumes:** the machine's start time can be read, to tell a shutdown from a person's stop.
- **checked by:** test_runner: 71 of 71 [measured], including R26, the shutdown cases, with the real s139.
- **where:** branch keep-going 66d40e0f, merged into main as 96aad317 (21:49). The runner was restarted at 21:49:53. To undo: revert
  96aad317 and restart the runner.
- **live from:** the runner's restart at 21:49:53. The first session it started was s141 (2026-12-21 23:00).

### F9 · 2026-12-21 20:34 · the runner paused on s139, reading the shutdown as a stop by hand
- **seen:** 20:34:52: the runner wrote PAUSE because s139's session.json said "stopped from outside".
- **root cause:** the runner could not tell a shutdown's stop from a person's stop [code]. Confirmed.
- **cost:** no session until s140 started at 20:43:53. Who deleted PAUSE is not recorded; the notes say deleting it is the operator's
  call.
- **fixed by:** C5 (SHUTDOWN_WINDOW).
- **lesson:** a stop has more than one cause; read the machine's start time before calling it a person's stop.

### F8 · 2026-12-21 20:03 · the lab machine shut down: s139 lost and every service down
- **seen:** 20:03 (wtmp: shutdown from 20:03 to 20:17). s139 (the hold-out, started 19:36) stopped at 20:03:52 in turn 2, with runs r002
  and r003 done. Its session.json says "stopped from outside".
- **root cause:** the cluster admins' maintenance: configuration changes at 19:56:40, then a clean shutdown at 20:03:51. The kernel,
  driver and packages were unchanged. Confirmed from records; the system logs need the adm group.
- **cost:**
  - s139 was lost: left out of every mean and made up later.
  - Every service went down. They were back between 20:32 and 20:37, after the operator's go-ahead at 20:30.
  - The public tunnel's address was gone.
  - A check at 21:10 found everything the same as before: of s140's first 8 runs, the 5 with twins in s120 to s138 matched all 65
    twins result for result [measured].
- **fixed by:** C6 (restart), C5 (the runner's shutdown rule) and C8 (a new tunnel).
- **lesson:** everything must come back by itself after a restart.

### C4 · 2026-12-20 16:21 · key or scoring: rule (a) for a session without a report
- **what:**
  - Before: there was no rule. s097 had been left out of the mean without a word.
  - After: a session without a report is left out of every mean and of every per-report count. Each mean shows, beside it, how many
    reports were lost, and a lost run is made up by the next session of its brief.
  - rescore.py judge prints the counts, and checks/rescore/bundle_judgement.md follows the rule (4ee8dcf0). Figures with s130 and s131
    are in f1d823cb.
- **why:** F5. The operator ~15:50 and ~16:20 (rule (a) "in every case"; "Make up lost runs: yes").
- **touches:** every judged mean, and the HISTORY rows of lost runs.
- **assumes:** nothing; the operator chose it for every cause.
- **checked by:** not recorded.
- **where:** main 4ee8dcf0. To undo: revert 4ee8dcf0.
- **live from:** the bundle judgement of 2026-12-20, with s128 left out. Later s139, and s213 under C10.

### F7 · 2026-12-20 14:40 · my call count was wrong: 3,137 for 2,421, and 37 cut for 38
- **seen:** 14:40 (644934f2), the review's section 8, point 5. The calls in s089 to s128 are 2,421, not 3,137. One more reply was cut
  without a blank run (s101, turn 4), so 38 were cut, not 37 [measured].
- **root cause:** not recorded.
- **cost:** none; it was corrected before anyone used it.
- **fixed by:** no C entry. Corrected in the review and in the notes.
- **lesson:** count from the ledgers, and count again before quoting.

### C3 · 2026-12-20 14:38 · new (not merged): close-part-whole
- **what:** the look at a held ruling also answers whole_finding (yes or no): does the part explain the whole of the finding's measured
  result? Only yes closes the finding (f46c4d89, 03135c0e). On main, a part closes it.
- **why:** the operator ~14:05 (point 4: build it on a branch and show what it would have done to the 13 closes [measured]). Then at
  ~15:50 and ~16:20: not merged, the branch stays.
- **touches:** nothing on main. On the branch: the supervisor's look request, and which findings close.
- **assumes:** --close-part on.
- **checked by:** test_close_part.py: 34 ok [measured]. The 13 stored closes, asked again: 1 of 13 closes with whole_finding, while
  the control (the stored request asked again) closes 7 of 13 [measured].
- **where:** branch close-part-whole (f46c4d89, 03135c0e), not merged. To undo: not needed.
- **live from:** never ran.

### C2 · 2026-12-20 14:33 · fix: THIRD_TRY, a third try for a last turn whose second try was cut off
- **what:**
  - Before: every turn asks at most twice [code].
  - After: in a last turn (modes budget and report), if the second attempt was cut off (empty, or finish_reason "length"), the same
    request goes a third time. In code, `for _attempt in range(3)` holds `if _attempt == 2 and not third_try(mode, was_cut): break`
    [code].
  - Ordinary turns keep two attempts. Nothing new reaches either agent, and there is no switch. HARNESS_SPEC says so (98c8d7a0).
- **why:** F1. The operator ~14:05 ("Third try (option 1): yes"); merged at ~15:50 and ~16:20.
- **touches:** the researcher's last-turn requests (a third copy), the ledger's attempts, and whether a session ends with a report. The
  crash replay gained --stored-finish and --cut-twice.
- **assumes:** a blank run is not certain on a third try.
- **checked by:**
  - checks/after_s128/test_third_try.py: 13 ok against main [measured]. s128, replayed with its stored cut replies, asks three times and
    ends as stored. s110, with its last reply cut twice, keeps its own report. Ordinary turns keep two attempts.
  - On the merged tree, from 18:54:53 to 18:56:55 (122 s): 13, 33, 21 and 33 ok [measured].
  - Not checked: not recorded.
- **where:** branch third-try (efb5ad0f, 98c8d7a0), merged into main as 025c3263 (18:54). This was done under PAUSE, from 16:16:51 to
  18:57:19. To undo: revert 025c3263.
- **live from:** s131 (18:57:24).

### C1 · 2026-12-20 14:23 · fix (check): test_bundle_form.py takes the kept setup with the bundle's switches off
- **what:** before: the test read checks/autopilot/current_setup.json as the kept setup. After: the kept setup is current_setup.json with
  the eight bundle switches off (e91b1a0d).
- **why:** F6. The operator ~14:05 (point 4); merged at ~15:50 and ~16:20.
- **touches:** only this test's result. Nothing a session uses.
- **assumes:** current_setup.json stays the bundle.
- **checked by:** test_bundle_form.py: 33 ok, on the branch and on the merged tree [measured].
- **where:** branch test-bundle-form-fix e91b1a0d, merged into main as 86f49c1a (18:54). To undo: revert 86f49c1a.
- **live from:** the merge at 18:54. This is a check; no session uses it.

### F6 · 2026-12-20 ~14:05 · test_bundle_form.py failed 10 checks on main since go-live
- **seen:** the operator's five points of ~14:05, point 4: test_bundle_form.py fails 10 of its checks on main [measured]. Checked right
  by 14:40.
- **root cause:** the test reads checks/autopilot/current_setup.json as the kept setup, but since go-live (32a3e297) that file is the
  bundle, with all eight switches on [code]. It was the test that failed, not the harness. Confirmed.
- **cost:** a failing check on main from go-live until the fix.
- **fixed by:** C1.
- **lesson:** when a setup file changes meaning, run the tests that read it.

### F5 · 2026-12-20 ~14:05 · no rule for a session without a report; s128 had no HISTORY row
- **seen:** the operator's five points of ~14:05, point 3. Checked right by 14:40.
- **root cause:** the runner files only sessions with a report [code], and no rule said how a session without one counts. s097 had been
  left out of the mean without a word. Confirmed.
- **cost:** judgements made without a stated rule (s097, s128).
- **fixed by:** C4. s128's row was written by hand (644934f2).
- **lesson:** decide how a missing result counts before judging.

### F4 · 2026-12-20 ~14:05 · s119's report refused: COMPARED is shown only after the budget is used up
- **seen:** the operator's five points of ~14:05, point 2. Checked right by 14:40.
- **root cause:** COMPARED is shown only in the turns after the budget is used up (lines_part: modes free, budget, report) [code].
  s119 ended "done by the model" at turn 9, before that. Its turn-8 report had no line for 6 of its 7 settings, and was refused (N12)
  [measured]. Confirmed.
- **cost:** one turn. The turn-9 report gave all 7 [measured] and was accepted.
- **fixed by:** open; no fix is recorded in the span.
- **lesson:** a rule the report must meet must be visible before the report can be given.

### F3 · 2026-12-20 12:41 · the bundle judgement of 12-19 17:50 was wrong on two switches
- **seen:** 12:41, in my review of the plan so far (section 3; 6e47bcfc).
- **root cause:** confirmed with checks/plan_review/switch_counts.py.
  - I had judged --shown-same-answer against a target it never had (copied predictions). It removes the refusal of a reading claim
    on a guess written in the same answer. That refusal went from 35, in 20 of the 26 kept-setup sessions, to 0 in the 11 bundle
    sessions [measured].
  - I had not judged --keep-open at all. It kept 10 ideas open, in 6 of the 11 bundle sessions [measured].
- **cost:** none recorded. The operator's verdict (~14:05) came after the correction, and the recommendation (keep the bundle) stood.
- **fixed by:** no C entry. The correction was appended to checks/rescore/bundle_judgement.md, and the 12-19 text kept as written.
- **lesson:** judge each switch by the refusal or record it targets, read from the code.

### F2 · 2026-12-20 11:05 · the runner's pause reached nobody for about 10 hours
- **seen:** 11:05. I saw the runner's PAUSE of 02:39 (after s128, F1), and it was still on at 12:33.
- **root cause:** the runner pauses without telling anyone, and from 11:10 the auto-mode check refused my deleting PAUSE, so every pause
  waited for the operator. Confirmed.
- **cost:** nothing ran from 02:39 until the operator's command lifted the pause at 12:43, about 10 h [measured].
- **fixed by:** C5 in part: far fewer pauses. A notice to a person stays open: the operator did not answer point 5 of the review's
  section 7. I send a notice when I see a pause.
- **lesson:** a stop that waits for a person must reach that person.

### F1 · 2026-12-20 02:39 · s128 ended without a report: both last-turn tries were cut in a blank run
- **seen:** 02:39, s128: "all simulations used, no usable report" (14 turns, 12 simulations [measured]).
- **root cause:** both tries of the last reply put out blank characters inside the JSON until the 32,000-token cap [code]. They wrote 48,703
  and 63,042 blank characters, after 11,141 and 8,827 characters of the report [measured]. The model server's JSON grammar allows any
  amount of blank space. Confirmed from sizes.
  - In s089 to s128 there were 37 such blank runs: 37 of the researcher's 925 replies, and 6 of its 53 last-turn replies [measured].
  - Until s128, a second try had always saved the answer.
- **cost:** s128's report was lost. It is left out under rule (a) (C4), and the runner paused (F2).
- **fixed by:** C2 in part (a third try). The blank runs themselves are fixed only on the trial server, by C71. Open on main; see the
  2027-01-01 plan, (a).
- **lesson:** a constrained JSON answer can still fill its budget with blanks; cap or end blank runs.


## Uncertain or not on record

0. **For C76 to C81 and F41 to F42 (mine).**
   - The seed-spread reference runs (from 00:18) and inkling_off.py (the Inkling check, 00:24) get no entry, by item 1's rule.
   - C79, C80 and C81's "checked by" is not recorded in full.
   - F41 and F42's times are only known to the minute before after_pair was armed (00:07:46).

1. **No entry, on purpose.** These changed no request, record, check or score that a session uses:
   - read-only check and measurement tools: switch_counts.py, the 32/64/128-at-once timing script (dc6db4c9), count_conditions.py,
     answer_faults.py (db144d01), beside_55.py, turn2_watch.py, together.py (f672acc8), replay_questions.py and REPLAY_API,
     look_c.sh and look_r2.sh, muse_tries.sh, muse_speed.sh with muse_speed_table.py, the GPU 7 start helpers, the loop check in
     ~/research/tools/loopcheck (count_loops, blanks, recover, part3), trial_report.py, trial_costs.py, page_checks.sh, off_check.py
     (aaf9dd0b, e9af17bd), check_two, raises.py, and the merge3 rehearsal scripts;
   - the reference runs for fan-in and multi-flow (0d40da79, 84976f9d, c56bf7ff, 75337999);
   - the look tests of Inkling-2-Mini and gemma-4-26B-A4B-it, and their downloads (75c629da), and the Gemma 4 thinking-on test
     (16d71ed0);
   - handover.sh (armed 01-01 20:42, stopped 20:46 before acting), muse_site/sitecustomize.py (way 2, never run), and
     start_vllm_head_on.sh (never run);
   - plan-only commits: 74a05765, 581c4959, 2959ab71, 1f6fc731, b800f703, ad350b9f, the summaries 75f6b6df, 6a6cf484, e08d0c77 and
     a4583eed, and the review of 12-20 (6e47bcfc, 644934f2, 749b5ea7, 149cab28);
   - the snapshots of running sessions, and score rows.
2. **Model servers restarted with the same settings get no entry:** Flash-Next stopped and started around the look tests on 12-31, and
   the look-test servers on GPU 7. The model in sessions did not change.
3. **A reporting note with no entry:** on 12-29 (74a05765), "(1.81 under the runner's scorer)" was written beside the kept setup's mean
   of 1.86. No score changed; whether this corrects a fault is not recorded.
4. **Working rules, not changes, with no entry:** the operator's advance GO of 2026-12-31 ~00:00 (stop only for compare-3's brief, key
   or scores, the hold-out key, deleting anything, or merging something whose check failed), and the rules for while the operator is
   away (2027-01-01 ~23:45). The list "decided for the operator, to confirm" written from 2026-12-31 ~00:00 (items 1 to 10) has no
   recorded confirmation item by item. C23, C25, C29 and C30 cite it. The later list of five choices was confirmed at 12-31 ~22:20.
5. **Operator message labels that do not match the records.** The labels are estimates (C306), and the span's real arrival times are not
   in the notes. An entry cites the notes' label and names the commit's:
   - 78cbf790 says ~22:12; the notes give ~22:14 (2) and ~22:27 (4) (C66);
   - 7acd15bf says ~23:35 and ~23:38; the notes give ~23:33 and ~23:37 (C75);
   - c5584d89 says ~22:08; the notes give ~22:12 (C65);
   - ceb53c70 was committed at 22:23:16 under the label ~22:27 (C69);
   - ecc70438 was committed at 22:26:34 under the label ~22:30 (C70);
   - the replay was stopped at 20:56:33 on the word labelled ~20:58 (C11);
   - s213 was stopped at 20:05:43 on the word labelled ~20:10, while its Sessions row says "~20:00" (C10);
   - the ~21:00 paste as summarised in the notes gives the long sessions letter B, while the verbatim ~20:55 gives them C. The entries use
     ~20:55's letters (C59, C60, C71).
6. **Whose decision or when, not recorded:** C7 (whose decision); C8 (the time of the operator's word); C9 (whose decision; live from).
7. **Root cause not recorded:** F7, F10, F11, F18, F24, F30, F33. **Not known:** F27.
8. **Two readings, not resolved:** F34. The notes read the stored requests as the last-try rule merged after s225 started. In `git log`,
   no commit on main touched harness/ in that time except the compact-record merge, whose switch is off.
9. **Cause read from code or from another agent, not confirmed by a run:** F12 (my reading of timing noise); F14 (from vLLM's code, until
   C35); F26 (from vLLM 0.36.0's code); F40's empty raises (the independent review's reading); F22 (my reading of why the key did not
   fit).
10. **"checked by" not recorded:** C4, C16, C21, C22, C25, C26, C28, C34, C37, C38, C40, C47, C54, C61, C63, C65, C68, C70, C72. C15 only
    beyond s214's start.
11. **"not checked" not recorded:** C2, C69, C75.
12. **"assumes" not recorded:** C14, C66, C69.
13. **"to undo" not recorded:** C37, C39 and C40, the keys outside the repo. C45's undo is a copy of the key kept in my scratch.
14. **Other gaps:**
    - F9: who deleted PAUSE before s140 started at 2026-12-21 20:43:53 is not recorded.
    - F10: the time of day on 12-22 is not recorded.
    - C6, C7 and C28: no real reboot is recorded in the span, so their behaviour after a restart is not recorded.
    - C12: vLLM 0.36.0 finished installing between 20:31 and 23:25; the exact time is not recorded.
15. **Built but not used in the span:** C51, C53 and C59 (round 7 ran the 14-simulation briefs without compact_record, and no trial
    session ended with a report). C14 and C20 are briefs on main that never ran. C21 and C22 never started a session. C65 was withdrawn
    before use (C67).
16. **Slips given no F entry:**
    - 12-31 00:42: together.py's arguments in the wrong order; usage was printed and nothing was sent.
    - s223's scorer started 2 s before the 19:52 key line; the notes say it had no effect.
    - 12-20: stale status boxes in the notes, fixed during that day's review (section 6).
17. **Nicknames.** In the notes, "F1" and "F2" on 12-30 also name the briefs long-cable-many-flows and long-cable-explore. Here they are
    written as the briefs' names, so that F numbers mean faults only.
18. **Left out for privacy:** the public tunnel's addresses and the machine's address (C8, F10). The notes hold them.
