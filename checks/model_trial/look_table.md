# The model look (C), 12-31: three stored calls, one at a time, temperature 0.3, window 131,072

| model | started | s171/80 | s182/71 | s182/72 | reading, tokens/s | writing, tokens/s | requests of 131,072 at once (vLLM) |
|---|---|---|---|---|---|---|---|
| Flash-Next, as stored in the sessions (two GPUs, vLLM 0.32.0, beside other calls) | yes (the sessions' model) | cut at 26,411 written (length, 321 s) | cut at 15,888 written (length, 200 s) | cut at 15,888 written (length, 188 s) | not split | not split | 4.10 (two GPUs, 536,972 tokens) |
| Flash-Next, B two at once (12-31 00:33) | yes | valid (11,767 written, 172 s) | valid (10,708 written, 159 s) | valid (13,493 written, 160 s) | not split | not split | 4.10 (two GPUs, 536,972 tokens) |
| Qwen3.8-27B (12-30 acceptance replay, one GPU) | yes | valid (18,409 written, 729 s) | cut at 15,888 written (length, 694 s) | cut at 15,888 written (length, 684 s) | 2,460 | 24.9 | not kept here |
| Muse-Glimmer-1.5-30B (one GPU, vLLM 0.36.0) | yes, ready after 10 min 25 s | not valid (JSON True, fields False; stop, 4,129 written, 186 s) | not valid (JSON True, fields False; stop, 2,409 written, 124 s) | not valid (JSON True, fields False; stop, 2,349 written, 94 s) | 3,622 | 25.4 | 8.78 (1,151,236 tokens) |
| Qwen4-35B-A3B-FP8 (one GPU, vLLM 0.36.0) | yes, ready after 6 min 13 s | REFUSED by the server: The qwen4 tokenizer mode requires native chat encoding. (parameter=tokenizer_mode) | REFUSED by the server: The qwen4 tokenizer mode requires native chat encoding. (parameter=tokenizer_mode) | REFUSED by the server: The qwen4 tokenizer mode requires native chat encoding. (parameter=tokenizer_mode) | - | - | 9.99 (1,309,741 tokens) |
| Muse-Glimmer-1.5-30B, again (12-31, r2: the same server line and calls; answers, missing fields and the size before the answer kept) (one GPU, vLLM 0.36.0) | yes, ready after 8 min 55 s | not valid (JSON True, fields False; stop, 4,129 written, 184 s; before the answer 7,970 characters, 2,173 tokens) | not valid (JSON True, fields False; stop, 2,409 written, 122 s; before the answer 6,668 characters, 1,758 tokens) | not valid (JSON True, fields False; stop, 2,349 written, 93 s; before the answer 6,344 characters, 1,598 tokens) | 3,624 | 25.7 | 8.78 (1,151,236 tokens) |
| Qwen4-35B-A3B-FP8, again (12-31, r2: served with --trust-remote-code, the one change) (one GPU, vLLM 0.36.0) | yes, ready after 4 min 53 s | valid (7,899 written, 70 s; before the answer 12,028 characters, 4,295 tokens) | cut at 15,913 written (length, 122 s; before the answer 46,137 characters, 14,532 tokens) | valid (8,033 written, 56 s; before the answer 12,867 characters, 4,449 tokens) | 9,021 | 142.8 | 10.91 (1,430,054 tokens) |
| Muse-Glimmer-1.5-30B, try 1 (12-31, B: --reasoning-parser hf in place of muse_glimmer; GPU 7) (one GPU, vLLM 0.36.0) | yes, ready after 2 min 21 s | not valid (empty; stop, 4,069 written, 180 s; before the answer 7,970 characters, 2,173 tokens); full check: not JSON; REASONING KEPT | not valid (empty; stop, 2,461 written, 120 s; before the answer 6,668 characters, 1,758 tokens); full check: not JSON; REASONING KEPT | not valid (empty; stop, 2,383 written, 91 s; before the answer 6,344 characters, 1,598 tokens); full check: not JSON; REASONING KEPT | 3,622 | 26.4 | 8.78 (1,151,236 tokens) |
| Muse-Glimmer-1.5-30B, try 2 (12-31, B: --reasoning-parser-plugin muse_answer_parser.py --reasoning-parser muse_answer; GPU 7) (one GPU, vLLM 0.36.0) | yes, ready after 1 min 31 s | valid (4,056 written, 243 s; before the answer 7,970 characters, 2,173 tokens); full check: holds; REASONING KEPT | valid (2,472 written, 179 s; before the answer 6,668 characters, 1,758 tokens); full check: holds; REASONING KEPT | valid (2,391 written, 149 s; before the answer 6,344 characters, 1,598 tokens); full check: holds; REASONING KEPT | 3,606 | 17.2 | 8.78 (1,151,236 tokens) |

All numbers measured [m] (from results.json, server.log, picks.json, results_2.json); "not split": no prefill and decode seconds were kept for those calls. The first look (05:10-05:45) kept no answers, so its missing fields cannot be listed; its "reasoning 0" is vLLM 0.36.0's count, which the muse_glimmer parser never makes (it returns 0 always); the r2 rows give the size of the part before the answer as the stream gave it.

Required fields missing in the r2 answers and in B's tries (top level, or list[item].field):

- Muse-Glimmer-1.5-30B, s171/80: shown_by_reading, instrument
- Muse-Glimmer-1.5-30B, s182/71: shown_by_reading, instrument
- Muse-Glimmer-1.5-30B, s182/72: shown_by_reading, instrument
- Qwen4-35B-A3B-FP8, s171/80: none missing
- Qwen4-35B-A3B-FP8, s182/72: none missing
- Muse try 2 (plugin), s171/80: none missing
- Muse try 2 (plugin), s182/71: none missing
- Muse try 2 (plugin), s182/72: none missing

The full check of the r2 answers and of B's tries against their answer form (form_check_full.json: jsonschema, where each fault is: the path, the rule broken; anyOf = matches none of its allowed shapes, type = the wrong type):

- Muse-Glimmer-1.5-30B, s171/80: 4 faults: top: required; top: required; observations: type; report: anyOf
- Muse-Glimmer-1.5-30B, s182/71: 3 faults: top: required; top: required; experiment: anyOf
- Muse-Glimmer-1.5-30B, s182/72: 4 faults: top: required; top: required; experiment: anyOf; observations: type
- Qwen4-35B-A3B-FP8, s171/80: holds
- Qwen4-35B-A3B-FP8, s182/71: not JSON
- Qwen4-35B-A3B-FP8, s182/72: holds
- Muse try 1 (hf), s171/80: not JSON
- Muse try 1 (hf), s182/71: not JSON
- Muse try 1 (hf), s182/72: not JSON
- Muse try 2 (plugin), s171/80: holds
- Muse try 2 (plugin), s182/71: holds
- Muse try 2 (plugin), s182/72: holds

Qwen4's s182/71 was cut AT THE WINDOW (115,159 read + 15,913 written = 131,072), as Flash-Next (stored) and Qwen3.8-27B were on the same call; its part before the answer was 14,532 tokens. Muse wrote exactly as many tokens in r2 as at 05:21 on each call (4,129, 2,409, 2,349); the server again reported 0 reasoning tokens for it, while the stream gave 2,173, 1,758 and 1,598 tokens before the answer.

ROUND 2 (the advance GO's rule, applied at 05:45 to the first look only): neither new model had all three answers valid: round 1 again on Flash-Next. The look again (r2) picks no model: after it Flash-Next is back and the pairs go on (the operator, 12-31 ~09:00).
