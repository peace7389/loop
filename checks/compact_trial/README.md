# Compact record: TRIAL sessions (not scored)

Branch `compact-record-trial` = branch `compact-record` + one commit of trial-only changes. **Never merge this branch.** The build to merge
(when the operator says so) is `compact-record` alone.

The operator, 2026-12-31 ~20:40: "When the compact-record build has passed its own checks, run its first trial session there, against Qwen4
on GPU 7 (port 18001), from its branch. The worker's replay may use that server too. You may make the change this needs without asking me,
if all of this holds: it is only in the branch's copy, the live tree and Muse's sessions are untouched, and the trial is stored and labelled
as a trial, apart from the scored sessions."

## The trial-only changes (this commit)

1. `harness/loop.py`: the model server's address may come from `LOOP_API` (unset: `http://127.0.0.1:18000/v1`, as on main).
2. `checks/model_trial/start_vllm036_one.sh`: the port may come from `PORT` (unset: 18000, as on main).
3. This folder: `run_trial.sh` (starts a trial), `snap_trial.sh` (commits it on this branch every 15 min and at the end).

## Where a trial runs and is stored

- The worktree lies at `/research/silbmark/chunguck.kim/tools/compact_trial/home/project`; `run_trial.sh` sets `HOME` to its parent, so
  the harness's `ROOT` (`Path.home() / "project"`) is this worktree: the session, its runs and its log are written here, never in
  `~/project`.
- Model: Qwen/Qwen4-35B-A3B-FP8 on GPU 7, port 18001 (`PORT=18001 checks/model_trial/start_vllm036_one.sh Qwen/Qwen4-35B-A3B-FP8 7`).
- Ids begin with `trial-` (`run_trial.sh` refuses any other); folders `sessions/trial-*`, logs `checks/sessions/trial-*.log`.
- Not started through a page server: the live page (8600) neither lists a trial nor counts it among its two sessions; it is not in
  `checks/explore_sessions/started.jsonl`, so no scorer (mfscore, f2score, bbscore) and no waiter of the live tree sees it.
- The flags are those every session of rounds 4 and 5 got from the page server (`checks/sessions/s221.log`, `s223.log`, `s224.log` on main:
  identical), with the trial id, a 30-simulation copy of the brief and `--compact-record on`.

## Trials

| id | brief | started | model | ended | note |
|---|---|---|---|---|---|
| trial-compact-1 | long-cable-multi-flow-30 (30 simulations) | 2026-12-31 21:18:07 | Qwen/Qwen4-35B-A3B-FP8, GPU 7, port 18001 (both agents) | (running) | the build as reported ~21:00 (268041df): the supervisor cannot call detail (the operator's open choice); the supervisor's own texts are not compacted |
