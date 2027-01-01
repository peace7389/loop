# CHANGES: a record of changes and faults

The operator, 2027-01-02 ~00:27 (in plans/autopilot.md): every change gets a C entry, written in the same push as the change, and every fault
an F entry, written when the fault is found and before its fix. Entries are numbered and listed newest first. They are never rewritten: a
wrong entry gets a line "corrected by <number>".

Every number carries a mark: [measured] (a run or a check produced it), [code] (read from code or a diff) or [reading] (my interpretation).

Numbering: C1 to C299 and F1 to F99 are held for the entries filled in from plans/autopilot.md and the commits, covering 2026-12-20 to
2027-01-02 00:27. Those are being written now. Numbers left over stay empty. The entries written with their change start at C300 and F100.

## Written with the change (from 2027-01-02 ~00:27)

### C300 · 2027-01-02 ~00:50 · new: a model server per agent (S3), trial branch only
- **what:** before: both agents' requests and token counts go to one model server, LOOP_API (else port 18000). After: two options,
  `--researcher-server` and `--supervisor-server`. Each takes one of `http://127.0.0.1:18000/v1` (GPU 6) or `http://127.0.0.1:18001/v1` (GPU 7).
  With them, each local agent's requests go to its own server with its own model. That covers both requests of an ended thinking, the
  token counts (`/tokenize`) and the researcher's request size. The researcher's server becomes the session's model server (API).
  A new session records, in session.json, `flags.<agent>.server_url` and `models.<agent>.server`. A continued session keeps the servers it
  started with, and another option is refused.
  The start check: each named server must answer `/models` with the 131,072 window [code], before the session's folder is made. The model it
  serves must be the agent's model. An agent on OpenRouter with a server option is refused, and so is one model at two servers.
  Without the options nothing changes.
- **why:** the operator's GO of 2027-01-02 ~00:00: "GO for a server per agent (S3), parts 1 to 4 of your plan, on the trial branch only
  ... Without the options everything stays as today. Not part 5." It is what the mixed sessions of A need. No fault.
- **touches:** without the options: nothing. Every request's address, model and body are as before (test S1) [measured]. With them: where
  each agent's requests and counts go, and two new fields in session.json. It needs `--researcher-model local` (the default) and
  `--supervisor-model local` (which run_trial.sh gives). LOOP_API and LOOP_MODEL should name the researcher's server and model, because
  run_trial.sh checks them.
- **assumes:** both servers run on this machine, at ports 18000 and 18001, each with a 131,072-token window. Each server serves its agent's
  model under the same name. Each server's tokenizer counts for its own model.
- **checked by:**
  - checks/s3/test_s3.py S1 to S5: 28 checks PASS [measured]. S5 reads the real servers' `/models`, read only.
  - On the S3 tree: checks/shared_picture/test_shared_picture.py PASS (51 checks) [measured] and test_keep_ran.py PASS (10 checks) [measured].
  - Not checked: a real session with the options (the first will be A's), the page (part 5, not built), and a continued session after a
    server restart.
- **where:** branch s3-servers d8ec0aed, merged into trial-missing 79b8ca1d. Not on main. To undo: leave out the two options, or
  revert 79b8ca1d on trial-missing.
- **live from:** not yet. It goes live with the first session started with the options.

### F100 · 2027-01-02 00:22 · Inkling 2 Mini thinks again in the request that should only answer
- **seen:** s229 and s230, calls.jsonl (usage: draft_ended_at, answer_usage). In the operator's words at ~00:22: "In s229 and s230 every
  empty answer (21) came from the second request after the thinking limit: Inkling 2 Mini thought again there (43 of 43), because it does
  not read enable_thinking." My count at 00:25:
  - s229: 23 of 23 second requests thought again, and its 15 empty answers all came after a second request [measured].
  - s230: 27 of 27 thought again, and its 10 empty answers all came after a second request [measured].
- **root cause:** two things, both confirmed (read from code and counted in the records).
  - Inkling's chat template reads `reasoning_effort` and never `enable_thinking` [code]. Its chat_template.jinja names reasoning_effort
    5 times and enable_thinking 0 times. vllm/renderers/inkling.py reads reasoning_effort from chat_template_kwargs only.
  - Inkling's JSON answer format (a structural tag, vllm/parser/inkling.py) lets any number of thinking blocks come before the answer,
    whatever the switch [code].

  How to switch thinking off is not yet confirmed; the check is running.
- **cost:** 25 empty answers so far: 15 in s229 and 10 in s230 [measured, 00:25]. Nothing was stopped (the operator: "Do not stop them").
- **fixed by:** open. The operator's check of ~00:22 (plan only) tests two ways on three stored requests of s229. Any harness change
  waits for their GO.
- **lesson:** read a model's thinking switch in its own chat template before it serves an agent.

## Filled in from the notes and the commits (2026-12-20 to 2027-01-02 00:27)

Being written. It will be added in one push, numbered C1 up and F1 up by date.
