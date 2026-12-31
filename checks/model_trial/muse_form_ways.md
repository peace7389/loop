# Muse-Glimmer-1.5-30B: ways to make vLLM 0.36.0 enforce the answer form, no harness change (B.1, 2026-12-31)

From the code of vLLM 0.36.0 (`/research/silbmark/chunguck.kim/venvs/vllm-0.36.0`) and the checkpoint's files. **[r]** marks my reading of
the code: nothing here has been run yet. B.2's tries measure it (rows in look_table.md).

**Why the form is not enforced today [r]:**
- The structured-output engine constrains tokens only once the reasoning parser says reasoning has ended (`v1/structured_output/__init__.py`,
  `_get_constraint_bounds`).
- `muse_glimmer` (`reasoning/muse_reasoning_parser.py`, `is_reasoning_end`) says so only when a **tool** channel opens, never for the
  answer channel `to=user<|message|>`.
- So the form never applies to Muse's answer. The prompt does not carry it either: vLLM does not hand `response_format` to the chat
  template.

The base line is start_vllm036_one.sh's (GPU 7, port 18001 for the tries): `vllm serve meta-models/Muse-Glimmer-1.5-30B
--tensor-parallel-size 1 --max-model-len 131072 --gpu-memory-utilization 0.90 --enable-prefix-caching --reasoning-parser muse_glimmer
--language-model-only`.

| # | the exact change to the server line | why it can work [r] | what the model loses [r] |
|---|---|---|---|
| 1 | `--reasoning-parser hf` in place of `--reasoning-parser muse_glimmer` | `hf` = `ResponseTemplateReasoningParser` (`parser/response_template.py`). It reads the checkpoint's own `response_template` (tokenizer_config.json: reasoning = `to=self<\|message\|>` … `<\|eom\|>`, answer = `to=user<\|message\|>` … `<\|eot\|>`). Reasoning has ended once the reasoning region closes or the answer region opens (`_reasoning_has_ended`); the form applies from there. | Nothing of its reasoning: it reasons as before, at strength 512. It cannot write its own answer header `<\|start\|>assistant to=user<\|message\|>`: right after `<\|eom\|>` the form forces `{`. Two unknowns from the code: whether `hf` hands that header-less JSON back as the answer, and whether the gate fires when the model opens `to=user` without reasoning first (the streaming check looks only for the reasoning close). |
| 2 | add `--structured-outputs-config '{"enable_in_reasoning": true}'` (muse_glimmer kept) | `_get_constraint_bounds` returns "constrained from the start" when `enable_in_reasoning` is set. | **All of its reasoning.** The first token must already be JSON, while the prompt still asks for "Reasoning strength: 512". With neither `to=self` nor `to=user` in the output, muse_glimmer returns the whole output as the answer. |
| 3 | `--reasoning-parser muse_glimmer` left out (no reasoning parser) | With no reasoner, the engine constrains from the start. | The same as 2, plus the split into reasoning and answer (whatever comes out is the answer). |
| 4 | `--reasoning-parser-plugin …/muse_answer_parser.py --reasoning-parser muse_answer` | A 10-line subclass of muse_glimmer (checks/model_trial/muse_answer_parser.py). Its `is_reasoning_end` is also true once the current turn has opened `to=user<\|message\|>` outside reasoning, so the form applies from the token after the answer header. | Nothing: reasoning and its own framing are kept. The cost is our own code inside the model server (not the harness). Untested: how the streaming parser hands over the answer at that switch (the header could leak into the answer). |

**Switching reasoning off at the server, and the rest:**
- Muse's chat template has no "off" setting. `reasoning_effort` takes only low, medium, high or xhigh (strengths 8, 32, 256, 512); any
  other value raises an error.
- `--default-chat-template-kwargs '{"reasoning_effort": "low"}'` (the option exists in 0.36.0) only shortens the reasoning. With
  muse_glimmer the form still never applies.
- `--reasoning-parser hf --default-chat-template-kwargs '{"enable_thinking": false}'`: the `hf` parser reads `enable_thinking` from the
  merged template arguments, and the server's defaults reach the structured-output gate (`reasoning_parser_kwargs`). It therefore takes
  reasoning as ended at the prompt and applies the form from the first token. The loss is the same as in 2. Muse's template ignores
  `enable_thinking`, so the prompt still asks for 512. That makes two changes where 3 makes one, so it is not tried.
- `--chat-template FILE`: a copy of Muse's template whose generation prompt ends `<|start|>assistant to=user<|message|>`, used with `hf`
  or with no parser. The form applies from the first token and the reasoning is lost: a bigger change than 2 for the same loss.
- `--default-chat-template-kwargs '{"response_format": …}'` (the template writes a schema into the system text): not usable. It holds one
  fixed form for every call, while each call has its own.
- `--reasoning-parser muse` or `musespark` (`parser/muse.py`, `_header_ends_reasoning`): the same tool-only end as muse_glimmer. Only the
  reasoning count changes, and the form is still not applied.

**Order of the tries** (smallest change first, at most four, stop at the first with three valid answers): 1 `hf`, 2 `inreason`,
3 `noparser`, 4 `plugin` (start_muse_try.sh TRY; muse_tries.sh runs them).
