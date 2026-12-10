# The notebook replay (part A of the notebook sheet, 2026-12-10)

The operator, 2026-12-10: "Yes, run part A with your corrections. First write the corrected test plan to plans/ so it
survives compaction." The plan is `plans/2026-12-10-notebook-replay-plan.md`.

## The question

In s078 the researcher's next call saw only the ledger: ideas it had weighed before its answer, and not written into
the answer, were not carried over.

Would a short notebook that carries such ideas forward change the next answer? A control block of the same length
says whether any change comes from these ideas or just from more text.

## What is sent

- **The request:** line 3 of `sessions/s078/calls.jsonl` (call 3: turn 1, the researcher's second reply).
- **Sent as recorded:**
  - the instructions (10,178 characters) and the request;
  - the model (the local Qwen model, Qwen/Qwen3.8-Flash-Next-FP8);
  - temperature 0.3 and max_tokens 32,000;
  - the thinking limit of 16,000, sent as the model server's own `thinking_token_budget`, as s078's code sent it.
- **No "YOUR ROOM" line:** the recorded request has none.
- **The answer format:** `calls.jsonl` does not keep it, so it is rebuilt with the harness s078 ran (git commit
  802e33a), unpacked into a temporary folder. Nothing in `harness/` is used or changed. The instructions that harness
  builds equal the recorded ones byte for byte; the script checks this and sends nothing otherwise.

## The conditions

There are three conditions, 10 samples each. They alternate, 8 requests at a time:

| condition | the request |
|---|---|
| recorded | as recorded |
| notebook | the notebook block of the sheet (613 characters), word for word, on its own lines right after the one line that starts "turn 1 your observations:" |
| control | a block of 634 characters under the same header, in the same place, that only restates the turn-1 result and the guesses Y1, Y2 and Y3 |

The two blocks are in `notebook_replay.py` (NOTEBOOK, CONTROL).

## The measures

All measures are read from the answer, except the last group:

- every hypothesis about ECMP and its direction (from its decision rule; by hand where the rule does not say);
- the 1 km run: a test, a plain look, or absent, and the rival its rule names;
- a request for `local_gbps` or `cross_site_gbps`, or a series starting before 0.1 s;
- a guess on flows still climbing or recovering (keyword candidates, settled by reading the guess);
- the reading T2 cited, sent_gbps named;
- a run at a cable length between 1 and 1000 km;
- from the thinking, only three counts:
  - "Need" per 1,000 characters;
  - the thinking tokens;
  - whether the thinking reached its limit.

What the model wrote before its answer is kept in `texts.jsonl` but is not quoted or retold in any summary.

## Files

- `notebook_replay.py`: builds, checks, sends, measures (`--dry` builds and checks only; `--measure` measures again
  from `texts.jsonl` and `labels.json`).
- `run1/texts.jsonl`:
  - the three requests, once each, with their hashes;
  - then every reply word for word, with its usage, finish reason and seconds.
- `run1/labels.json`: the labels set by hand after reading the answers (the ECMP direction where the rule does not
  say it, and the climbing guesses).
- `run1/results.json`: the measures per sample, and s078's own answer measured the same way.
- `run1/summary.txt`: one page, a table by condition.
- `run1/run.log`: the run's own lines (counts only).

## Running it

```
python3 checks/notebook_replay/notebook_replay.py checks/notebook_replay/run1      # about 20 minutes on the model server
python3 checks/notebook_replay/notebook_replay.py checks/notebook_replay/run1 --measure
```

New requests wait while a session runs (a `loop.py` of this user).
