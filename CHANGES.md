# CHANGES: a record of changes and faults

The operator, 2027-01-02 ~00:27 (in plans/autopilot.md): every change gets a C entry, written in the same push as the change, and every fault
an F entry, written when the fault is found and before its fix. Entries are numbered and listed newest first. They are never rewritten: a
wrong entry gets a line "corrected by <number>".

Every number carries a mark: [measured] (a run or a check produced it), [code] (read from code or a diff) or [reading] (my interpretation).

Numbering: C1 to C299 and F1 to F99 are held for the entries filled in from plans/autopilot.md and the commits, covering 2026-12-20 to
2027-01-02 00:27. Those are being written now. Numbers left over stay empty. The entries written with their change start at C300 and F100.

## Written with the change (from 2027-01-02 ~00:27)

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

## Filled in from the notes and the commits (2026-12-20 to 2027-01-02 00:27)

Being written. It will be added in one push, numbered C1 up and F1 up by date.
