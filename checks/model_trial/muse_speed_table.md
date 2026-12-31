# Muse-Glimmer-1.5-30B, 12-31: the same three stored calls (s171/80, s182/71, s182/72), one at a time, vLLM 0.36.0, 131,072

| run | server change | started | valid answers | form holds (full check) | seconds per call | written per call | before the answer (tokens) | writing, tokens/s | reading, tokens/s | drafter |
|---|---|---|---|---|---|---|---|---|---|---|
| first look (05:21, GPU 6) | muse_glimmer parser (vLLM's own) | yes, ready after 10 min 25 s | 0 of 3 | not checked (answers not kept) | 186 / 124 / 94 | 4,129 / 2,409 / 2,349 | not kept / not kept / not kept | 25.4 | 3,622 | - |
| r2 (10:27, GPU 6) | muse_glimmer parser (vLLM's own), the same line | yes, ready after 8 min 55 s | 0 of 3 | 0 of 3 | 184 / 122 / 93 | 4,129 / 2,409 / 2,349 | 2,173 / 1,758 / 1,598 | 25.7 | 3,624 | - |
| try a (14:54, GPU 7) | --reasoning-parser hf | yes, ready after 2 min 21 s | 0 of 3 | 0 of 3 | 180 / 120 / 91 | 4,069 / 2,461 / 2,383 | 2,173 / 1,758 / 1,598 | 26.4 | 3,622 | - |
| try d (15:03, GPU 7) | plugin muse_answer_parser.py, FIRST version | yes, ready after 1 min 31 s | 3 of 3 | 3 of 3 | 243 / 179 / 149 | 4,056 / 2,472 / 2,391 | 2,173 / 1,758 / 1,598 | 17.2 | 3,606 | - |
| speed 1 (tonight, GPU 7) | plugin muse_answer_parser.py, REPAIRED | yes, ready after 3 min 42 s | 3 of 3 | 3 of 3 | 179 / 120 / 91 | 4,056 / 2,472 / 2,391 | 2,173 / 1,758 / 1,598 | 26.4 | 3,619 | - |
| speed 2, first start (19:32, GPU 7) | REPAIRED plugin + drafter: dflash, Muse-Glimmer-1.5-30B-assistant, 15 tokens | NO: pydantic_core._pydantic_core.ValidationError: 1 validation error for SpeculativeConfig / Value error, Invalid repository ID or local directory specified: 'meta-models/Muse-Glimmer-1.5-30B-assistant'. | - | - | - | - | - | - | - | - |
| speed 2 (tonight, GPU 7) | REPAIRED plugin + drafter: dflash, Muse-Glimmer-1.5-30B-assistant, 15 tokens | NO: KeyError: "Reasoning parser 'muse_answer' not found. Available parsers: ... (the list left out)" | - | - | - | - | - | - | - | - |
| speed 3 = way 1 (tonight, GPU 7) | vLLM's own muse_glimmer parser + the same drafter (speed only) | NO: torch.AcceleratorError: CUDA error: device-side assert triggered / the kernel's message (48 times, in the drafter head's compiled code): Assertion `index out of bounds: 0 <= tl.broadcast_to(tmp29, [XBLOCK, R0_BLOCK]) < 1048576` failed. | - | - | - | - | - | - | - | - |
| speed 4 = way 2 (tonight, GPU 7) | REPAIRED plugin + the same drafter + startup file muse_site/sitecustomize.py (this server only) | not run | - | - | - | - | - | - | - | - |
| speed 5 = way 1 + --enforce-eager (tonight, GPU 7) | as speed 3, with --enforce-eager added (speed only) | NO: torch.AcceleratorError: CUDA error: an illegal memory access was encountered | - | - | - | - | - | - | - | - |
| speed 6 = way 2 + --enforce-eager (tonight, GPU 7) | as speed 4, with --enforce-eager added (only if speed 5 wrote faster than 26.4) | not run | - | - | - | - | - | - | - | - |

All figures measured [m] from the folders named in muse_speed_table.py. "before the answer": the tokens the stream gave before the answer (the server's own count is 0 for Muse); not kept in the first look.

speed 2's first start failed by my mistake, not the A100: the drafter was downloaded at a fixed revision, so the cache had no refs/main, and the server runs offline (HF_HUB_OFFLINE=1); refs/main written with the same revision, then started again.

speed 2 did not start, and not because of the A100: the drafter never reached the GPU. Loading it, vLLM 0.36.0 builds the drafter's own config, which looks up the reasoning parser by name (dflash/utils.py load_dflash_model -> config/vllm.py __post_init__ -> reasoning.py initialize_token_ids); in the engine process the plugin file is imported only later, by the structured-output manager (v1/structured_output/__init__.py), so 'muse_answer' is not registered yet: KeyError. Stopped there (the operator's rule 3).

speed 3 (way 1) did not start: the drafter loaded (weights 1 s; vLLM resolved its architecture as DFlash2DraftModel, as its config.json declares, model_type qwen3) and was compiled (backbone, dflash_head, dflash2_candidate_selector), then the server's start-up warm-up (KV-cache sizing, a mixed prefill and decode step) hit a device-side assert in the compiled code of the dflash_head: an index out of bounds (< 1,048,576). Whether this is the A100 or vLLM 0.36.0's DFlash2 path for this drafter is not known. Stopped there (the operator's rule 3); way 2 not run.

speed 5 (way 1 with --enforce-eager, the operator's last drafter try) did not start either: no torch.compile, no CUDA graphs; the drafter loaded as before (12.55 GiB for the KV cache), then the same start-up warm-up step (KV-cache sizing, mixed prefill and decode) ended with an illegal memory access, where the compiled code had asserted an index out of bounds. Speed 6 not run. No further drafter tries (the operator).
