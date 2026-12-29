# Review request: the plan for the model comparison and the fan-in traffic (2026-12-29, plan only)

**To the reviewer (Claude chat):** you wrote the questions quoted in §1. The terminal session answered them in three replies on
2026-12-29. This file is the whole plan in one place, with the corrections made between the replies already applied (§7 lists them).
Plan only: nothing was built, started or changed for it, and no model was downloaded. The operator's rule for this plan: "Do not
choose for me." Please reply in plain language, and say how sure you are of each answer:

1. **The comparison's design (§3.1, §3.7):** each candidate serves both roles and is compared with the 48 main-brief and 23
   hold-out runs of today's local Qwen model. Is that sound, given what differs besides the model (sampling settings, the
   handling of a reply's two parts, the server's version)? What would you hold fixed?
2. **One GPU (§2.3, §3.3):** "room for one window of 131,072 tokens is enough" rests on the server's log and the call records.
   Is that evidence enough? Could anything else hold memory at the same moment?
3. **The rows marked "on paper" (§3.3, §3.5):** the memory a window needs comes from a formula for the six models to download.
   Against four models measured here it was 5% to 21% low on three and 87% high on one. How should these rows be treated before
   a load test?
4. **Hours per session (§3.4):** the formula assumes a candidate writes as many tokens as today's model. Is there a better
   basis without running anything?
5. **How many runs (§3.8):** five runs show a gap of about 0.65 points. Is two standard errors the right way to size this, for
   scores in half-point steps from 0 to 5?
6. **Fan-in (§4.3, §4.4):** check both variants against the code. Which one matches the professor's direction, or are both
   needed? Is any arithmetic wrong?
7. **The trap (§4.5):** a new traffic choice would be open to the running sessions at once. Is closing it per brief the right fix?
8. Anything wrong, missing, or stated more surely than the evidence supports.

Every number carries a tag: **[m]** measured here (logs, stored records), **[c]** read from the code, **[e]** the terminal
session's estimate, **[w]** read on 2026-12-29 from the model's own page on huggingface.co or its serving recipe. The [w] facts
were collected by a helper; the terminal session re-checked the download sizes of the six models to download, and read Kolibri-1's
page itself.

## Where things are

- **This repository** (public), github.com/peace7389/loop, main. The decisions of 12-29 are in commit 74a05765
  (`plans/autopilot.md`, section "Next"; `plans/2026-12-18-rounds-plan.md` §10).
- **Records in the repository:** `checks/autopilot/counts.jsonl` (one line per session: brief, start, end, scores);
  `sessions/sNNN/calls.jsonl` (one line per model call; only its fields `agent`, `at` (the end time), `seconds` and `usage`
  were used); `sessions/sNNN/runs/rNNN/summary.json` (`wall_seconds`, `data_pkts_sent`); `checks/rescore/bundle_judgement.md`.
- **Code cited:** `harness/loop.py`, `harness/control.py`, `harness/rdma.py`, `checks/autopilot/runner.py`,
  `briefs/long-cable-compare-3.json`, and the simulator's copy `rdma-sim/scratch/longcable/longcable.cc` and `run.py`
  (from the simulator's commit c601985, `rdma-sim/COMMIT`). Line numbers hold for main on 12-29.
- **Not in the repository, so you cannot check it:** the model server's log (`~/research/vllm.log` and the two logs of the
  10-30 two-model run), the server's start script, the model files, and the web pages behind [w].

## 1. The questions, as received

The first message also held decisions; the two the operator had recorded are in `plans/autopilot.md`.

> A. Model comparison. Which local models could replace Qwen as the researcher on GPUs 6 and 7,
>    with the supervisor staying on Qwen? For each: memory needed, whether both fit at once, expected
>    hours per session, and what must be downloaded or set up. Do not choose for me. The comparison
>    prompt follows after I fix the criteria.
> B. Fan-in traffic (the professor's first direction: more flows into the same destination switch
>    from different sources). What is the smallest change to the traffic generator that gives this,
>    which files change, how long would it take, and what would two reference runs (1 km and
>    1,000 km) cost? The simulator stays frozen until I say go.
>
> For every number, say whether it is measured, read from the code, or your estimate.

The second message replaced the condition of A:

> 1. My condition is one model in both roles, not "supervisor stays on Qwen". Redo the table for
>    that: each candidate alone as researcher and supervisor, against the 48 and 23 Qwen runs.
>    Per model: does it fit one GPU with the full 131,072-token window (prompt + thinking + answer)?
>    Hours per session? Can two sessions then run at once, one per GPU?
> 2. The longest prompt since s131 is 116,145 (s183), not 112,787, and one call in s182 stopped at
>    exactly 131,072 in total. Confirm the server's limit from its own settings.
> 3. Kolibri-1 is missing. Say whether it fits.
> 4. Which sessions give 2.77 h? All 71 since s131 give 2.96 h.
> 5. Fan-in: 12 senders into one leaf is 300 Gb/s into four 25 Gb/s spine ports. Which ports
>    overload first, the spine ports or the servers' links, and which sit on long cables? Give one
>    alternative that puts the overload on a server's link instead.
> Mark every number as measured, read from code, or estimated.

The third:

> Plan only, build nothing. You say one full window of room is enough because the supervisor
> calls that run at once are small. The largest supervisor prompt is 103,411 tokens and 166 of
> 2,831 are over 50,000. Show from the server's log the largest number of tokens held at once in
> any session since s131, and redo the "one GPU" column with that number.

## 2. Today's setup, measured

One local Qwen model (Qwen/Qwen3.8-Flash-Next-FP8) serves both roles from one model server on GPUs 6 and 7. The setup has not
changed since 12-20 (s131).

### 2.1 Scores (the baseline a candidate is compared with)

| | Runs | Mean | sd | Range |
|---|---|---|---|---|
| Main brief (long-cable-compare-3), s131 to s202 | 48 [m] | 2.65 of 5 [m] | 0.69 [m] | 1.0 to 4.5 [m] |
| Hold-out (long-cable-length), s131 to s202 | 23 [m] | 4.57 of 7 [m] | 0.57 [m] | 3.5 to 5.5 [m] |

With the ideas list the main-brief mean is 2.75 [m]. One session of this period gave no report (s139, cut off by the machine's
shutdown on 12-21) and is left out, by the operator's rule (a). The setup before 12-18 scored 1.86 over eighteen runs under the old
scorer, 1.81 under the runner's scorer (`checks/rescore/bundle_judgement.md`) [m].

### 2.2 What a session costs in time (all 71 sessions since s131)

| | Mean per session [m] |
|---|---|
| Whole session | 2.96 h (median 2.88, from 1.83 to 4.15); main brief 3.02 h, hold-out 2.83 h |
| Researcher's calls | 61.9 min; 303,088 tokens written, 1,110,049 read |
| Supervisor's calls | 83.9 min; 427,161 tokens written, 792,875 read |
| Simulations and everything else | 31.9 min |
| Both roles together | 730,249 tokens written at 83.5 tokens a second |

Method: a session's length is `ended` minus `started` in `counts.jsonl`; a call's time and tokens are `seconds` and `usage` in
`calls.jsonl`. The figure 2.77 h in the first reply was the mean of only the eleven main-brief sessions s186 to s201.

### 2.3 The window, and the most held at one moment

- **The server's limit is 131,072 tokens** for a call's input and reply together [m]: its start setting
  `--max-model-len 131072`, and its own answer at `/v1/models`.
- **Longest input since s131: 116,145 tokens** (s183, researcher) [m]. Eight calls had an input of 110,000 or more, in six
  sessions [m]. The supervisor's longest is 103,411 [m].
- **Three calls ended at exactly 131,072** [m]: two in s182 (115,184 read + 15,888 written; the second a repeat) and one in
  s171 (104,661 + 26,411). At the longest input, 14,927 tokens remain for the reply, less than the harness's own limit of
  16,000 tokens on the part of a reply before its answer [m]. The window already binds today.
- **Calls side by side:** only the supervisor's, at most three at once [c: `loop.py:1562`; m]. All 594 such calls have small
  inputs: at most 23,965 tokens, median 4,127, none over 50,000 [m]. Every large supervisor input ran alone. They take 5% of
  the model time [m]. Counted here: 2,790 supervisor calls from s131 to s203, of which 161 have an input over 50,000 (the third
  message says 2,831 and 166; the difference was not found and does not change the result).

The server's log writes, every 10 seconds, the share of its memory for inputs that is in use. That memory holds 536,972 tokens
(the server's start line) [m]; the share is one minus the free part [c: the installed server's `block_pool.py`, `get_usage`].
The log covers s140 to s203 (64 sessions): the server wrote no such lines between 11-18 and its restart on 12-21 [m].

| Requests running | Largest share in use [m] | Tokens [m] | When |
|---|---|---|---|
| 1 | 23.4% | 125,651 | s171 (12-25 20:45:17) and s182 (12-27 08:10:40) |
| 2 | 12.4% | 66,585 | 12-22 06:26:19 |
| 3 | 13.7% | 73,565 | s195 (12-28 19:07:55) |

- The peak is one researcher call: the same calls that the harness recorded as ending at 131,072. The two sources agree within
  about 4% (the log gives 125,651 against 131,072 for that call, and 64,974 against 62,921 for a supervisor call three minutes
  earlier) [m]. The plan uses the larger figure, 131,072.
- No request ever waited, and never more than three ran at once [m]. A session's peak is 98,803 tokens at the median [m].
- By the harness's records, the largest total held by calls side by side is 76,298 tokens (s195, three calls) [m], which matches
  the server's 73,565. For s131 to s138, which the log does not cover: largest single call 127,308, largest side-by-side total
  53,724 [m].
- So room for one window of 131,072 tokens covers every moment since s131. What this does not show: today's model has room for
  four windows [m], and whether a model with room for one or two runs slower, because it can keep fewer earlier inputs ready,
  is not measured.

### 2.4 What the two GPUs hold

- Each GPU is an A100 with 80 GiB; at the server's usual setting of 0.90 it uses 72 GiB of each [m].
- Today's model takes 62.77 GiB on each GPU (125.5 GiB in all) and leaves 7.28 GiB on each for inputs [m]. It needs both GPUs,
  and nothing else fits beside it.
- Besides the model and the room for inputs, a server kept 2.0 to 7.1 GiB per GPU for itself in the five cases measured [m].
- Installed server: vLLM 0.32.0 [m]. Free disk for model files: 23 TB [m].

## 3. The model comparison

### 3.1 The operator's condition

One model in both roles, as today. Each candidate alone serves the researcher and the supervisor and is compared with the 48
and 23 runs of §2.1. (The first question's condition, "the supervisor stays on Qwen", is replaced; what was found for it is in
§3.9.)

### 3.2 Two ways to place a candidate

- **Over both GPUs**, as today's model: one session at a time.
- **On one GPU**, if it fits with room for the window: then a second copy can sit on the other GPU and two sessions can run
  at once (§3.6).

### 3.3 The candidates

"One GPU?" asks: do the model and one window of 131,072 tokens fit in 72 GiB.

| Model | Memory for the model | One GPU? | Over both GPUs? | Hours per session | Two sessions at once? | To download; server needed |
|---|---|---|---|---|---|---|
| Today's Qwen3.8-Flash-Next-FP8 (the baseline) | 125.5 GiB [m] | No [m] | Yes [m] | 2.96 [m] | No | on disk; installed |
| Qwen3.8-27B | 50.93 GiB [m] | Yes: room for 181,744 tokens, 50,672 to spare [m] | Yes [m] | 3.65 on one GPU, 2.64 over both [e] | Yes on paper; one copy per GPU ran in the 10-21 test [m] | on disk; installed |
| Qwen3.5-35B-A3B | 64.7 GiB [m] | Marginal on paper: room for about 144,000 to 263,000 tokens [e]; not tried | Yes [m] | 1.50 over both [e]; one GPU not measured | Only if the one-GPU fit holds | on disk; installed; loads in 11 min [m] |
| gpt-oss-120b | 66.14 GiB [m] | No at 0.90: room for 80,097 tokens [m]; about 189,000 at 0.95 [e] | Yes [m] | 2.56 on one GPU [e]; both GPUs not measured | Only with the raised setting | on disk; installed; its own limit is 131,072 [w] |
| Kolibri-1 (§3.5) | 73.4 GiB [w] | No: over 72 GiB before any input | On paper [e] | not known | No | 73.4 GiB; vLLM 0.33.0 or newer [w] |
| Qwen4-35B-A3B-FP8 | 37.0 GiB on the GPU and 20.5 GB of ordinary memory [w] | On paper: about 3.7 GiB a window [e] | On paper | not known | On paper | 56.0 GiB [w]; vLLM 0.36.0 [w] |
| Muse-Glimmer-1.5-30B (Meta) | 55.5 GiB [w] | On paper: about 1.6 GiB a window [e] | On paper | not known | On paper | 55.5 GiB [w]; vLLM 0.36.0 [w] |
| Inkling-2-Mini (Thinking Machines) | 18.8 GiB [w] | On paper: up to 24 GiB a window [e] | On paper | not known | On paper | 18.8 GiB [w]; vLLM 0.35.0 [w] |
| Nemotron-Labs-Cascade-3-30B-A3B (NVIDIA) | 58.8 GiB [w] | On paper: under 1 GiB a window [e] | On paper | not known | On paper | 58.8 GiB [w]; installed version is enough [w] |
| gemma-4-31B-it (Google) | 58.3 GiB [w] | Unknown: a window needs 10 to 109 GiB [e] | Unknown | not known | Unknown | 58.3 GiB [w]; installed version is enough [w] |
| granite-4.2-30b (IBM) | 54.5 GiB [w] | No: about 32 GiB a window [e] | On paper | not known | No | 54.5 GiB [w]; its own limit is 131,072 [w] |
| Nemotron-3.5-Super-VL-120B-A12B (4-bit) | 69.9 GiB [w] | No | On paper | not known | No | 69.9 GiB [w]; installed version is enough [w] |
| Mistral-Small-4-119B | 65.9 GiB (4-bit) or 112.6 GiB (8-bit) [w] | No | On paper | not known | No | 65.9 or 112.6 GiB [w] |
| Qwen3.5-122B-A10B | 73.4 GiB (4-bit) or 118.4 GiB (8-bit) [w] | No | On paper | not known | No | 73.4 or 118.4 GiB [w] |

Notes on the table:
- **Speeds behind the hours [m]:** Qwen3.8-27B wrote 65 tokens a second on one GPU (one request at a time, 4,150 log lines of
  the 10-30 run) and 96 over both GPUs (the 10-21 speed test), both with the model's built-in speed-up head; without that head
  28 on one GPU. Qwen3.5-35B-A3B: 209 over both GPUs (9 log lines, 10-21). gpt-oss-120b: 100 on one GPU (230 log lines, 10-30).
- **Licences [w]:** Apache-2.0 for all but the two NVIDIA models (OpenMDW-1.1) and today's model (Qwen's own licence).
- **Each model's longest window [w]:** 262,144 or more for all but gpt-oss-120b and granite-4.2-30b (131,072 each), and
  gemma-4 and Mistral-Small-4 (256,000 each).
- **The A100 is named as supported** on the pages of Kolibri-1, Inkling-2-Mini, gemma-4, gpt-oss-120b and Nemotron-3.5-Super
  only [w]. For the others, the server's documentation says their weight formats run on this GPU generation [w]; no page shows
  it for the model itself.
- **Too big for both GPUs in any published form [w]:** DeepSeek V4 and V4.1 Flash, GLM-5.3 and 5.4, MiniMax-M3.1-Flash,
  Ling-3.1, Kimi K3 (167 GB and up). One model needs a newer GPU generation than the A100 (Mistral's NemoChonk preview) [w].
- **Published rankings, read by the helper and not re-checked [w]:** Artificial Analysis index v5.1.1: Muse Glimmer 31,
  Qwen4-35B-A3B 24, Inkling-2-Mini 19, Nemotron-3.5-Super 13; it has no score on this version for the four models on disk.
  BenchLM (the table at benchlm.ai/reasoning, 12-29): Inkling-2-Mini 61.7, today's Qwen 60.9, Qwen4-35B-A3B 53.5, Qwen3.8-27B 50.7, Qwen3.5-122B 48.2,
  gemma-4 42.9, gpt-oss-120b 37.6, Qwen3.5-35B-A3B 35.7. The two sources order the models differently, and BenchLM marks several
  of its figures as estimated.
- **Earlier on this machine (ADRS bake-off, 10-21/22, another task) [m]:** today's Qwen was best and most consistent,
  Qwen3.8-27B second, Qwen3.5-35B-A3B last on one of three tasks.

### 3.4 Hours per session: the formula and its limits

Hours = 0.53 (simulations and the rest, §2.2) + 730,249 tokens ÷ the model's speed [e]. It assumes a candidate writes as many
tokens as today's model. That is unknown: one published comparison gives 66,000 to 205,000 written tokens per task for four of
these models, a threefold spread [w]. For the models to download no source gives a speed on an A100 [w]. From the speeds
measured here the bounds are 1.5 h (209 tokens a second) and 7.8 h (28 a second) [e]. A speed test of about 20 minutes per
model, as on 10-21, would replace the estimates with measurements; it needs the GPUs (§3.7).

### 3.5 The memory estimates, and Kolibri-1

- **"On paper" rows:** the memory a window needs is worked out from each model's published shape (layers, heads) [e]. Checked
  against the four models measured here, the same formula gives 7.9 GiB against 10.0 measured for Qwen3.8-27B (21% low), 2.5
  against 2.6 for Qwen3.5-35B-A3B (5% low), about 3 against 3.5 for today's model (15% low) and 8.9 against 4.8 for gpt-oss-120b
  (87% high) [m, e]. So "on paper" can be wrong by tens of percent in either direction; only loading the model settles it.
- **Kolibri-1 [w]:** its publisher, Aleph Alpha, renamed it; the repository is now `Aleph-Alpha/Bienenelfe-1`, and the old name
  still resolves to it. That is why the first survey missed it. 78.1 billion parameters, 3.46 billion active per token; weights
  73.4 GiB (8-bit). One GPU: no; its own page says "Minimum: 2× A100 80 GB". Both GPUs: 73.4 GiB plus 2.5 to 12.5 GiB a window
  [e], of 144. It needs vLLM 0.33.0 or newer; its window is 262,144; its page recommends temperature 1.0. Kolibri-1.1 (72.2 GiB)
  gets the same answers.

### 3.6 Two sessions at once, one per GPU

Possible only for a model that fits one GPU. It needs:
- the operator's one-session rule lifted: `control.py:109` allows one session at a time since 11-17; six ran side by side
  before [c];
- a model address per session: the harness has one (`loop.py:26`) and takes whichever model answers there (`loop.py:6476`) [c];
- the runner starting two (it starts one) [c];
- a second model server, one GPU each, as in the 10-30 run (ports 18000 and 18001) [m].

Simulations are no limit: 16 ran at once without slowing down (12-18) [m]. For Qwen3.8-27B, two at once would give about 45%
more sessions a day than one session over both GPUs (two per 3.65 h against one per 2.64 h) [e].

### 3.7 What every candidate needs, and what differs from the baseline besides the model

- **The GPUs.** The back-to-back sessions fill GPUs 6 and 7 around the clock [m]. Any candidate run, even a speed test, means
  restarting the model server, which pauses them. When they pause is the operator's decision.
- **One session at a time needs no harness change for the model's name:** the start script takes a model name, and the harness
  uses whichever model the server lists first [c].
- **The two parts of a reply.** The harness limits the part before the answer to 16,000 tokens and then asks for the answer
  with a switch in the request that is Qwen's (`loop.py:1368-1374`) [c]. Every other family has its own switch and its own
  server option for splitting the two parts (named on its page [w]), so the harness needs a small change per family [e], and
  none has been tried here except Qwen's. gpt-oss-120b failed an answer format once in the earlier project (ADRS notes).
- **The answer's form.** Every call demands an answer in a fixed JSON form (`response_format`, `loop.py:1368-1369`) [c]; each
  candidate must work with the server's support for that.
- **Sampling.** The baseline ran at temperature 0.3 [m]. Some pages recommend other settings (Kolibri-1: 1.0) [w]. Which to
  use is a criterion for the operator.
- **The server's version.** Four of the models to download (Kolibri-1, Inkling-2-Mini, Qwen4-35B-A3B, Muse-Glimmer) need a newer
  server than the installed 0.32.0 [w]. A second
  installation beside today's keeps the baseline's server untouched [e]. Whether today's model behaves the same on a newer
  version is unknown.
- **The window.** 131,072 for every candidate keeps the comparison like for like; a candidate counts tokens with its own
  tokenizer, so the same text may be longer or shorter for it [e].
- **Downloads.** 19 to 118 GiB each; on 10-21, 67 GB arrived within 30 minutes and 173 GB within three hours [m], so about
  10 minutes to an hour for most, up to two hours for the largest [e].
- **The runner.** It refuses a start file that names a model (`runner.py:57`) [c]; it starts whatever the server serves.

### 3.8 How many runs show a difference

With the main brief's sd of 0.69 [m], five runs of a candidate against the 48 show a gap of about 0.65 points (two standard
errors), ten runs about 0.5 [e]. On the hold-out (sd 0.57 [m]) five runs against the 23 show about 0.55 [e]. For the three
models on disk whose speed is measured (2.6 to 3.7 h a session), five main-brief runs and two hold-outs of one candidate take
about 18 to 26 h one at a time [e].

### 3.9 The replaced condition (the supervisor stays on today's Qwen)

Kept for the record. Nothing fits beside today's model (§2.4). The ways out were: the two models taking turns on the GPUs
(about 36 changes of agent a session [m], each a model start of 2 to 4 minutes [m]: about 4.6 to 5.2 h a session [e], and the
harness has no such step [c]); the supervisor on the smaller Qwen3.8-27B on one GPU with the researcher on the other (changes
the supervisor); or the researcher through OpenRouter, which the page already allows [c] but is not local.

### 3.10 Left to the operator (nothing chosen)

Which candidates; one GPU or both for those that fit one; how many runs each; the sampling settings; whether to install a newer
server; whether a speed test comes first; when the sessions pause for it.

## 4. Fan-in traffic (the professor's first direction)

### 4.1 Today's traffic

Each of the 16 servers sends one flow of 2,000 MB to one other server and receives exactly one ("permutation", never inside one
leaf) [c: `briefs/long-cable-compare-3.json`; m: `flows.txt` of a stored run]. No server's link is ever shared by two flows.

### 4.2 The network [c]

4 leaves, 4 spines, 4 servers per leaf. Every leaf is wired to every spine. All links are 25 Gb/s. Leaves and spines are split
over two sites as AABB. A leaf-spine cable is 1 km inside a site and the long length (1 km or 1,000 km in the brief) between
sites (`longcable.cc:1151`); a server's cable is 10 m. A switch port reserves headroom for what arrives after it says pause:
3 × its rate × the cable's one-way delay, capped at 1,024 KB a port (`harness/rdma.py:426-432`; the brief). On a 1,000 km cable
the need is about 45,780 KB (3 × 25 Gb/s × 5 ms).

### 4.3 Variant A: 12 senders into the four servers of one leaf

The 12 servers outside leaf 0 each send one flow to a server under leaf 0, three per receiver: one from the same site and two
from the other. Offered: 300 Gb/s.

- **The spine ports overload first.** Into leaf 0 lead only its four spine ports, 100 Gb/s together. Each spine can receive up
  to 75 Gb/s for its single 25 Gb/s port to leaf 0: three to one [c, arithmetic].
- **The servers' links do not overload as a whole.** Leaf 0 receives at most 100 Gb/s and has 4 × 25 Gb/s to its servers; one
  server's link fills only if the spines' share happens to favour it [e]. (The first reply said each server's link is
  overloaded threefold. That was wrong.)
- **Long cables.** Two of the four overloaded ports, those of the other site's spines, sit on long cables. So do the inputs each
  spine must pause: at the same-site spines the inputs from the other site's two leaves, at the other site's spines the input
  from leaf 1 [c]. With the 1,024 KB cap against a need of about 45,780 KB, drops would be expected at those inputs at
  1,000 km [e].
- **Before the spines, under ECMP:** each sending leaf puts 4 flows on 4 uplinks by a hash; two flows on one uplink overload it
  [e].
- Nothing was run; all of this is from the wiring and arithmetic.

### 4.4 Variant B: a few senders into one server (the overload on a server's link)

Three senders, one under each other leaf (one in the same site, two in the other), all to one server under leaf 0.

- Its 25 Gb/s link is offered 75 Gb/s: three to one [c, arithmetic].
- The spine ports carry at most 25 Gb/s each if the three flows come over different spines [e]. With routing by load that is
  the expected spread [e]; with ECMP's hash two of the three share a spine port in 62.5% of draws (1 − 4·3·2 ÷ 4³), with two
  senders in 25% [e].
- The full queue then sits at leaf 0's port to the server (a 10 m cable). Leaf 0 pauses its four spine inputs, two of them on
  long cables: the headroom shortfall moves to the leaf's long-cable ports [c, e].
- What the other 12 servers do (idle, or ordinary flows among themselves) is part of the definition.

### 4.5 The smallest change to the traffic generator

- One new value for `--traffic` in `GenerateTraffic()` (`rdma-sim/scratch/longcable/longcable.cc:1198-1262`) [c]: about 20 new
  lines for either variant [e]. The existing limits (`--trafficScope`, never inside a leaf, the seed) keep working through the
  same check [c].
- **Files in the simulator (frozen at the operator's word):** `scratch/longcable/longcable.cc` (the function, the option's
  help text, its error line); `scratch/longcable/run.py` (its own copy of the generator, lines 313-363, and its list of
  choices); `scratch/longcable/README.md` [c].
- **Files in this repository:** `harness/rdma.py:59` (the list of choices; the harness turns every setting into an option by
  itself, `rdma.py:393-399`); two checks that name the traffic choices (`checks/change_fixed/test_change_fixed.py`,
  `checks/change_fixed_page/make_cf1.py`); the published copy `rdma-sim/` [c]. Not part of this: the fan-in brief and its
  key, which wait for the operator's prompt.
- **A trap [c]:** `traffic` is one of the fixed settings a researcher may change today, with all its choices
  (`harness/rdma.py:136`). A new choice would be open to the running sessions at once unless it is closed for them in the same
  change.
- **Time:** 45 to 60 minutes of the terminal session's work including checks [e]: the edit and rebuild about 10 minutes, the
  harness list and closing the trap about 15, the checks the rest (a default run must stay the same byte for byte).

### 4.6 Two reference runs (1 km and 1,000 km)

- One core and about 1 GB each [m, 12-18]. Today's runs take 215 s at 1 km and 178 s at 1,000 km (medians of 25 and 138 runs
  since s186), about 19 s per million packets [m]. Fan-in delivers at most a quarter of the data (4 receiving links instead of
  16), so about 1 to 3 minutes each [e]. No GPU, no money, and safe beside a running session [m].
- **They need no simulator change:** the program takes a hand-written list of flows (`--flows`; `longcable.cc:2364-2366`) [c].
  Twelve lines of text for variant A, three for variant B. This path was read, not tried with the built-in network.
- So the simulator's freeze can hold for the reference runs; only sessions, where the researcher picks the traffic, need the
  generator change.

### 4.7 Left to the operator and the professor (nothing chosen)

Variant A, B or both; which leaf or server receives, or one per site; how many senders per receiver; whether the 16 ordinary
flows keep running beside the fan-in ("multiple flows both within a site and across sites" can be read that way); ECMP or
routing by load for the reference runs.

## 5. How the numbers were obtained

- **Scores, session lengths, tokens, side-by-side calls:** computed on 12-29 from `checks/autopilot/counts.jsonl` and
  `sessions/sNNN/calls.jsonl` for s131 to s202 (s203 where said). A call's time span is its end time `at` minus `seconds`; two
  calls count as side by side when their spans overlap by more than a second.
- **Memory and speeds of the four models on disk:** the model server's log lines "Model loading took", "GPU KV cache size" and
  the 10-second throughput lines with one request running, from the starts of 10-21, 10-30, 11-01 and 12-21.
- **The server's limit and the most held at once:** the running server's start settings, its `/v1/models` answer, and its
  10-second lines from 12-21 20:47 to 12-29 18:10 (55,107 lines inside sessions).
- **Run times of simulations:** `wall_seconds` and `data_pkts_sent` in `sessions/sNNN/runs/rNNN/summary.json`, s186 to s202
  (212 runs of 300 ms).
- **[w]:** the models' pages and file lists on huggingface.co, the serving recipes at recipes.vllm.ai, the server's
  documentation for version 0.32.0, artificialanalysis.ai and benchlm.ai, all read on 12-29.
- The small scripts used were run in the terminal and are not stored.

## 6. Open points the terminal session could not settle

1. The 4% gap between the server's figure and the harness's count for the same call (§2.3).
2. Why the server wrote no usage lines from 11-18 to 12-21.
3. The counts 2,831 and 166 in the third message against 2,790 and 161 here.
4. Whether fewer windows of spare room slow a session (§2.3).
5. Every row marked "on paper" or "not known" in §3.3.
6. Whether a hand-written flow list works with the built-in network exactly as read (§4.6).

## 7. Corrections made between the replies (the operator saw the earlier versions)

1. **The condition of the comparison:** the first reply answered "the supervisor stays on Qwen" (§3.9). The operator's
   condition is one model in both roles (§3.1); the table was redone.
2. **Session length:** 2.77 h was eleven sessions; the basis is now all 71, 2.96 h (§2.2).
3. **Longest input:** 112,787 covered s186 to s201; since s131 it is 116,145 (§2.3).
4. **Calls at the limit:** three, not one (§2.3).
5. **Kolibri-1** was missing from the first survey (§3.5).
6. **Fan-in:** the first reply put the threefold overload on the servers' links; it is at the spine ports (§4.3).
7. **"The calls side by side are small"** was first stated without evidence; §2.3 now shows it from the server's log and the
   call records.
8. **The old setup's score:** 1.86 is the old scorer's figure; under the runner's scorer it is 1.81 (§2.1).
