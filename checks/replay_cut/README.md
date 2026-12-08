# The thinking-limit replay (2026-12-08)

The question (the operator, 2026-12-07): half of the local researcher's calls reach the limit on their thinking. Does that cut change
what it decides? Every request of the local researcher in s075-s078 whose thinking reached its limit (47: 21 replies at 16,000 tokens,
13 restatements and 13 repairs at 6,000) was sent again exactly as recorded, twice: with room to think up to 48,000 tokens ("room"),
and at the limit it had ("same": a fresh sample, to see what chance alone changes).

- `replay_cut.py`: the replay (`python3 replay_cut.py OUT_DIR`; it waits while a session runs). Run 2026-12-08 10:59-11:48, 8 requests at once.
- `analyze.py run1`: the numbers in `run1/summary.txt`.
- `run1/results.json`: per request, where the thinking stopped, why the call ended, the seconds, and the deciding fields of the answer
  (in the session, at the old limit again, with room). `run1/texts.jsonl`: what the model wrote (its thinking and its answer).

Note: for s075 and s076 the answer format was rebuilt from the harness of 2026-12-08 (the instructions sent are the recorded ones);
it differs from theirs only in the report's line on "same claim as", which none of these requests used.
