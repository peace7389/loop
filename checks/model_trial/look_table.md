# The model look (C), 12-31: three stored calls, one at a time, temperature 0.3, window 131,072

| model | started | s171/80 | s182/71 | s182/72 | reading, tokens/s | writing, tokens/s | requests of 131,072 at once (vLLM) |
|---|---|---|---|---|---|---|---|
| Flash-Next, as stored in the sessions (two GPUs, vLLM 0.32.0, beside other calls) | yes (the sessions' model) | cut at 26,411 written (length, 321 s) | cut at 15,888 written (length, 200 s) | cut at 15,888 written (length, 188 s) | not split | not split | 4.10 (two GPUs, 536,972 tokens) |
| Flash-Next, B two at once (12-31 00:33) | yes | valid (11,767 written, 172 s) | valid (10,708 written, 159 s) | valid (13,493 written, 160 s) | not split | not split | 4.10 (two GPUs, 536,972 tokens) |
| Qwen3.8-27B (12-30 acceptance replay, one GPU) | yes | valid (18,409 written, 729 s) | cut at 15,888 written (length, 694 s) | cut at 15,888 written (length, 684 s) | 2,460 | 24.9 | not kept here |
| Muse-Glimmer-1.5-30B (one GPU, vLLM 0.36.0) | yes, ready after 10 min 25 s | not valid (JSON True, fields False; stop, 4,129 written, 186 s) | not valid (JSON True, fields False; stop, 2,409 written, 124 s) | not valid (JSON True, fields False; stop, 2,349 written, 94 s) | 3,622 | 25.4 | 8.78 (1,151,236 tokens) |
| Qwen4-35B-A3B-FP8 (one GPU, vLLM 0.36.0) | yes, ready after 6 min 13 s | REFUSED by the server: The qwen4 tokenizer mode requires native chat encoding. (parameter=tokenizer_mode) | REFUSED by the server: The qwen4 tokenizer mode requires native chat encoding. (parameter=tokenizer_mode) | REFUSED by the server: The qwen4 tokenizer mode requires native chat encoding. (parameter=tokenizer_mode) | - | - | 9.99 (1,309,741 tokens) |
| Muse-Glimmer-1.5-30B, again (12-31, r2: the same server line and calls; answers, missing fields and the size before the answer kept) (one GPU, vLLM 0.36.0) | not tried yet | not sent | not sent | not sent | - | - | - |
| Qwen4-35B-A3B-FP8, again (12-31, r2: served with --trust-remote-code, the one change) (one GPU, vLLM 0.36.0) | not tried yet | not sent | not sent | not sent | - | - | - |

All numbers measured [m] (from results.json, server.log, picks.json, results_2.json); "not split": no prefill and decode seconds were kept for those calls. The first look (05:10-05:45) kept no answers, so its missing fields cannot be listed; its "reasoning 0" is vLLM 0.36.0's count, which the muse_glimmer parser never makes (it returns 0 always); the r2 rows give the size of the part before the answer as the stream gave it.

Required fields missing in the r2 answers (top level, or list[item].field):

- (no r2 answers yet)

ROUND 2 (the advance GO's rule, applied at 05:45 to the first look only): neither new model had all three answers valid: round 1 again on Flash-Next. The look again (r2) picks no model: after it Flash-Next is back and the pairs go on (the operator, 12-31 ~09:00).
