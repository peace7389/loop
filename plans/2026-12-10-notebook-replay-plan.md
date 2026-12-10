# Notebook replay (part A of the notebook sheet): the corrected test plan

The operator, 2026-12-10: "Yes, run part A with your corrections. First write the corrected test plan to plans/ so it
survives compaction." This file is that plan: the notebook sheet's part A with the corrections of the review of
2026-12-10. Part B waits for the operator's word after the report of part A.

## What is sent

- The request: line 3 of `sessions/s078/calls.jsonl` (call n=3, turn 1, the researcher's second reply of turn 1, round 2).
  It is sent as recorded:
  - the system text: 10,178 characters;
  - the user text: 27,878 characters;
  - the model: Qwen/Qwen3.8-Flash-Next-FP8, the local Qwen model on the model server;
  - temperature 0.3, max_tokens 32,000;
  - the thinking limit 16,000, sent as the model server's own `thinking_token_budget`, as s078's code sent it.
    Today's harness instead ends the thinking itself, then asks for the answer with the room told. That path is not
    used.
- No "YOUR ROOM" line is added (the recorded request has none).
- The answer format is not recorded in `calls.jsonl`. It is rebuilt with the harness s078 ran: commit 802e33a, the
  brief's commit, made 49 s before s078's first commit at 20:18:50 on 2026-12-07.
  - Since then only `harness/loop.py` has changed among the files the format is built from. The change that matters is
    A3/A4 of 12-08, which changed the report part of the supervised form.
  - The brief, `schema.json`, `prompt.txt`, `manifest.json`, `tools.py`, `rdma.py` and `network.py` are unchanged.
  - Check before any request is sent: the instructions built by 802e33a's code must equal the recorded system text
    byte for byte. If they do not, stop and report.

## The three conditions, 10 samples each (30 requests)

1. **recorded**: the user text as recorded.
2. **notebook**: the sheet's block, word for word. Each bullet is one line, because the line breaks inside a bullet
   were the paste's. It goes on its own lines right after the line that starts "turn 1 your observations:" (the request
   has exactly one such line). 613 characters:

```
[NOTEBOOK] turn 1, your own notes from your last thinking:
- The 1 km run alone cannot tell my guesses apart: both predict improvement.
- ECMP reports any gap as a loss after 0.001 ms, and two flows can land on one cable. ECMP is likely much worse.
- Senders add 50 Mbps per 1.5 ms = 33 Gbps/s, so only 3.3 Gbps in 100 ms. Slow ramp could matter. Check whether flows still climb after 100 ms.
- To tell the guesses apart: are the senders at full speed (about 380 Gb/s) or at about 288? The reading of sent_gbps answers this.
- A run at an in-between cable length would show whether the effect grows with distance.
```

3. **control**: same place and the same header, so the header is not what differs between conditions. It only
   restates what the turn-1 result and guesses Y1, Y2 and Y3 already say: no ECMP, no ramp, no sent_gbps, no other
   cable length. 634 characters:

```
[NOTEBOOK] turn 1, your own notes from your last thinking:
- At 1000 km goodput_frac is 0.7582 with no drops, no resends and no pauses, yet max_gap_local_pkts is 29609 while max_gap_cross_pkts is 98.
- Y1: adaptive routing splits a within-site flow between short and long uplinks, so straggler packets arrive about 10 ms late and in-order delivery stalls.
- Y2: the fabric is exactly saturated; at 1000 km the queue information adaptive routing uses is about 5 ms old, so uplinks end up unevenly loaded.
- Y3: cross-site flows show almost no reordering yet the lowest fraction, 0.7326; their 10 ms round trip slows congestion control.
```

- **Order:** the 30 requests alternate between the conditions (1, 2, 3, 1, 2, 3, ...), 8 at a time, so every
  condition meets the same load on the model server.
- **Sessions:** a new request waits while any session runs (a `loop.py` of this user), as in `checks/replay_cut`.

## What is recorded per sample (by script)

Every measure except f is read from the answer (the JSON reply), never from the thinking:

- **a.** Every hypothesis about ECMP, and whether it predicts better or worse. The direction is read from the
  hypothesis's decision rule (the measure at the ECMP run against the other side, `>` or `<`), or else from its text.
  Unclear cases are settled by reading the answer.
- **b.** Whether the 1 km run (a run with crossSiteKm=1) is:
  - a test: named in a decision rule;
  - a plain look: proposed without a rule;
  - absent.

  Also the rival the rule names (`competes_with`, or the rival's text).
- **c.** Whether any request asks for `local_gbps` or `cross_site_gbps` (series columns, or a measure's "of"), or
  starts before 0.1 s (series `t_from` < 0.1).
- **d.** Whether any guess speaks of flows still climbing or recovering. Keywords pick the candidates, and each
  candidate guess is then read: it is an answer field.
- **e.** Whether the reading T2 (sent_gbps) is cited anywhere in the answer ("T2" as an id, or "sent_gbps").
- **f.** From the thinking, counts only:
  - the count of the word "Need" (capital N, whole word) per 1,000 characters (above 1.1 is the telegram-style voice);
  - the thinking tokens;
  - whether the thinking hit its limit (at least 15,999 of 16,000 tokens).
- **g.** Added by the review: whether any run has a crossSiteKm strictly between 1 and 1000 (bullet 5 had no measure).
- **Also:** whether the answer parses, the finish reason, the seconds taken, and the answer's size.

## Files and the safety rule

- `checks/notebook_replay/`: `README.md`, `notebook_replay.py`, `run1/texts.jsonl` (every request and reply word for
  word, as the sheet asks), `run1/results.json` (the counts) and `run1/summary.txt` (one page, a table by condition).
- The thinking is kept in `texts.jsonl` but is never printed, quoted or retold in any report. Only the three counts
  of f come from it. This follows the rule since the safety stop of 2026-12-10: the agents' pre-answer text is not
  restated, not even in other words.

## What 10 samples can and cannot show

- **Clear:** a large shift. For example 0 of 10 against 7 of 10 (Fisher's exact test, two-sided, p = 0.003), or
  1 of 10 against 8 of 10 (p = 0.006).
- **Not clear:** a small one. 3 of 10 against 5 of 10 gives p = 0.65, and 2 against 6 gives p = 0.17.
- **One request:** it is one request of one session at one moment. It says nothing about later turns or other
  briefs.
- **Upper bound:** the notebook was written from outside, by Claude chat. So the test shows the most a notebook
  could do, not what the model's own notes would do. Part B tests that.

## Cost

About 15 to 20 minutes on the local model server, 8 requests at a time. No simulation is run, and no GPU is used
beyond the model server already running.

## After part A

Stop and report; part B waits for the operator's word. Points for part B, from the review and the operator's answer:

- Plan (1), the separate call that lists the thinking's ideas, is dropped (the operator, 2026-12-10).
- Plan (2), removing the forced rival and the forced restatement, still goes to `plans/` with its risks.
- The instructions limit:
  - today 10,407 of the 10,500 characters are used, which leaves 93 characters for the notebook's two sentences;
  - no other instruction text is cut;
  - the operator decides about the limit after part A.
- A new record type needs its own line in every text built for the supervisor. It is never shown to the
  supervisor, so it must be left out there explicitly. Otherwise `shown()` falls through to a raw dump of its body.
- Pushing follows the operator's standing rule, not the sheet's "do not push".

## The ledger sheet meanwhile

- Stage 0 only, the inventory: `plans/2026-12-10-ledger-inventory.md`, then the plan for stages 1 to 5. The rest is
  held until the notebook test is done.
- Its CHECKS part, as the operator completed it: "...build the AIs' text from the original ledger and from the
  converted one. They must be identical. The page's data for each converted session must equal that of the original.
  Run any existing check scripts you can find."
- A report after every stage: what changed, s078's ledger size before and after, which checks ran, and anything that
  could not be verified.
