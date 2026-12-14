# Autopilot (from 2026-12-15)

The operator, 2026-12-15: run research sessions back to back, learn from each, and improve the harness, without waiting. This file is
my memory: read it first on every start, restart or loss of context. The operator's plan is quoted in full at the end; the amendments
below were agreed the same night ("go", after two reviews).

## If I have just (re)started

1. `curl -s http://127.0.0.1:8600/api/status`: is a session running? Its id and pid.
2. If one runs: `tmux ls` must show `snap` (the 15-minute committer, `checks/autopilot/snap.sh SID PID`); start it if missing:
   `tmux new-session -d -s snap ~/project/checks/autopilot/snap.sh SID PID`. Then re-arm the waiter as a Claude Code background task:
   `~/project/checks/autopilot/wait.sh SID PID` (exit 0 ended, 2 no ledger growth for 45 min, 3 a Traceback).
3. If none runs: continue the cycle from "Next" below.
4. The public tunnel (tmux `tunnel`, https://cornell-desert-install-gap.trycloudflare.com): check it answers. The operator, 12-15:
   "The address should remain as it is": never restart, stop or replace it; no watchdog. If it has died, write it here and tell the
   operator; a replacement (new address) only at their word.
- A restart of Claude Code does not stop a session (loop.py is a child of the live server, tmux `control`). Restarting the live server
  would: never while a session runs.

## Current setup

Brief long-cable-compare-3. Start body: `checks/autopilot/body_s089.json` (POST http://127.0.0.1:8600/api/session; the id is given by
the harness). It is s088's command line (trim on) plus --prediction-source, --number-context, --untested-label and --idle-note;
--untested-list and --instrument-example off. Supervisor local (Qwen/Qwen3.8-Flash-Next-FP8 on GPUs 6 and 7).

## Next

- s089 running (started 00:23, pid 3934790). When it ends: file it, score it blind, review it, report the operator's four points
  (prediction sent back and what the researcher did; untested label; idle-tail notes; last-turn safeguard note).
- Then the second run of the same setup starts at once (rule 5: two runs before judging).
- Blind re-score DONE 01:00 (eight scorers, one report each; verdicts in ~/research/tools/autopilot/blind/scores/). The blind scorer is
  stricter than I was by 0.25 a session on average (0.19 with b); it differs from me on 5 of 8 by half a point, in both directions
  (s087 up, the rest down). With blind scores the baselines' mean is 0.83 (1.17 with b); s085, s087, s088: 2.0, 2.5, 2.0 (2.0, 2.5, 2.5).
- Hold-out key check DONE 01:10: the 25 km row (checks/keys/long-cable-length/runs/r008) run again with today's simulator: 9 of 9
  files the same (goodput_frac 0.9186845636 both). The key stands; the hold-out is not paused.
- Hold-out start body ready: checks/autopilot/body_holdout.json (= s089's with brief long-cable-length); the command differs from
  s089's only in --brief, and loop.py accepts it (checks/autopilot/probe_body.py: scratch home, model check stubbed; it now stops its
  whole process group: a first try left one dry-run simulation running, stopped at once).
- After a session: `python3 -I checks/autopilot/four_points.py SID` (the operator's four points, records only).

## The rules (the operator's plan with the agreed amendments)

- **Goal**: raise the key score on long-cable-compare-3 without lowering it on long-cable-length (hold-out); record what each session
  teaches about how the researcher fails.
- **Cycle**: a session ends -> I score and review it -> the next session starts at once -> I build the next change on a branch while it
  runs (worktree; never in ~/project, which the live server runs from) -> merge only after that session ends, when every check passes
  (test_report_tree.py, the instruments size check, my session checks, docker/smoke.py) and no session runs.
- **Changes**: at most one change to how the researcher works per setup, plus any number that only affect the report. Each behind a switch,
  off by default; with every new switch off, instructions and messages byte for byte unchanged (texts_compare + stored-request rebuild).
  Before proposing a fix, check whether it already exists. Every claim in a review verified in the code and records.
- **Judging** (the operator's rule, plans/2026-12-11-baseline-comparison.md lines 344-345): a score difference counts only when it falls
  outside the sessions compared with by at least one whole point. Keep or drop a change mainly on whether the problem it targets
  shrank; the score guards against harm. Each setup runs twice before it is judged; hold-out sessions do not count toward the two. Turn
  a change off, with the reason noted, if two sessions show no effect.
- **Hold-out**: every third session runs the current setup on long-cable-length. Never design a fix from its key. Its first run is its
  baseline (s077 ran an old harness). Before the first one, re-run one key row; if it does not reproduce, pause the hold-out (main brief
  continues) and note it here for the operator. Scored with its own checklist, blind.
- **Blind scoring**: a separate agent per report gets only `KEY.md` (the five points and the operator's scoring rules, word for word)
  and one input built by `checks/autopilot/build_blind.py`: what the researcher wrote in the final report, without every harness
  addition (added, rulings) and without the prediction's from/how; the ideas list (b) with standing; which key points count
  (compare.py). Neutral names (R###); the map is private (~/research/tools/autopilot/blind/map.json, 600). The blind score counts;
  mine is recorded beside it only to show a lean. The old report format (s080-s085) and the tree (s087 on) can be told apart; within
  the tree format the scorer is blind.
- **Limits**: never change briefs, answer keys, the scoring or the rule for closing findings (proposals go below); never show keys or
  scores to the researcher or supervisor; --trim on; instructions within 10,500 characters (9,990 now with B1, about 500 left: changes
  to how the researcher works mostly go into turn messages); instruments as approved for s088; standing rules hold (no drafts read,
  GPUs 6 and 7 only, one session at a time); nothing outside the repo and its server (no GitHub settings, secrets, force-pushes, or
  deleting sessions, branches or history).
- **Stop and wait** (write here why, what I tried, what is needed) if: a check fails and two attempts don't fix it; two sessions in a row
  end without a report or crash; the model server, GPU or disk fails; the main score falls in three sessions in a row (each at least
  one point below the kept setup's mean); the next useful step needs something under Limits; a usage-limit warning (finish and check
  what is open, no half-done merge, write the state here, stop).
- Trouble that is not a stop rule is written here, not sent as a message.

## Sessions

Scores: report only (with b). "Mine" from plans/2026-12-11-baseline-comparison.md; "blind" from the blind scorer.

| session | brief | setup | mine | blind | what changed | what happened |
|---|---|---|---|---|---|---|
| s080-s082 | compare-3 | baselines | 1, 1, 1 (1, 1, 1) | 0.5, 1, 1 (1.5, 1, 1) | | |
| s083, s084 | compare-3 | picture | 1.5 (2.0), 2.0 (2.5) | 1.0 (1.5), 1.5 (2.0) | | |
| s085 | compare-3 | + no-rival, ideas, look-for | 2.5 (2.5) | 2.0 (2.0) | | |
| s086 | compare-3 | s085 + records | no report | | | stopped after 8 calls |
| s087 | compare-3 | 12-14 order | 2.0 (2.5) | 2.5 (2.5) | | |
| s088 | compare-3 | s087 + both 12-14 fixes, trim | 2.5 (3.0) | 2.0 (2.5) | | reviewed: B1-B7 |
| s089 | compare-3 | s088 + B1, B2, B3, B5 | | | autopilot 1 | running |

## Queue of planned changes

- B4 (--untested-list) and B7 (--instrument-example): built and merged, off. Candidates for a later setup, one at a time (B4 changes how
  the researcher works; B7 too).

## Proposals waiting for the operator

(none yet)

## Summaries (every 5 sessions)

(none yet)

## The operator's plan (2026-12-15, verbatim)

> AUTOPILOT: run research sessions back to back, learn from each, and improve the harness, without waiting for me. Keep going until a
> stop rule below applies.
>
> GOAL: Raise the answer-key score on long-cable-compare-3 (main brief) without lowering it on long-cable-length (hold-out), and record
> what each session teaches about how the researcher fails.
>
> STATE: Keep plans/autopilot.md as your memory. Read it first whenever you start, restart or lose context. It holds: the current setup
> (brief, switches), the queue of planned changes, one row per session (id, brief, switches, score and score with b, what changed, what
> happened), proposals waiting for me, and a summary every 5 sessions. Add one HISTORY.md row per session.
>
> THE CYCLE: 1. Start the next session in the background, from the setup in autopilot.md. Before ending any reply, make sure a session
> or check is running in the background, so its completion wakes you. 2. While it runs, work only on branches. Never merge or restart
> the live server while a session runs. 3. When it ends: score it against its key, then review it the way s088 was reviewed. For each
> issue, trace the root cause step by step and verify every claim in the code and records before writing it. Before proposing a fix,
> check whether it already exists. 4. Choose the next change: at most one change to how the researcher works per session, plus any
> number of changes that only affect the report. Build each behind a switch, off by default. Check it on stored sessions, and show that
> with every new switch off the instructions and messages are byte for byte unchanged. Merge only when every check passes
> (report-tree, instruments size, your session checks, docker/smoke.py) and no session is running. 5. Run each new setup twice before
> judging it. Keep a change if the score does not fall and the problem it targets shrinks. Turn it off and note why if two sessions
> show no effect. 6. Every third session, run the current setup on long-cable-length. Never design a fix from its key; use it only to
> check that changes don't hurt there.
>
> LIMITS: Never change briefs, answer keys, the scoring, or the rule for closing findings. Put proposals for them in autopilot.md for
> me. Never show answer keys or scores to the researcher or supervisor. Keep --trim on. Keep the instructions within 10,500
> characters. Instruments stay as approved for s088. Your standing rules hold, including not reading drafts. Nothing outside the repo
> and its server: no GitHub settings, secrets, force-pushes, or deleting sessions, branches or history.
>
> STOP AND WAIT FOR ME IF: a check fails and two attempts don't fix it; two sessions in a row end without a report or crash; the local
> model server, GPU or disk fails; the main score falls in three sessions in a row; the next useful step needs something listed under
> LIMITS. When you stop, write in autopilot.md why, what you tried, and what you need from me.
>
> START: Begin with the setup I approved after s088: s088's switches (trim on) plus --prediction-source, --number-context,
> --untested-label and --idle-note; --untested-list and --instrument-example off.
