# after stage 19 (2026-11-29): the supervisor's main requests draft at most 55 % of half their limit
Every text changed in this stage, before and after (exact). `why` names the item of the audit or of the plan.

## (code) draft_tokens knows whether the supervisor asks

`harness/loop.py`

before:

```
def draft_tokens(max_tokens):
```

after:

```
def draft_tokens(max_tokens, supervisor=False):
```

## (code) the supervisor's main requests draft at most 55 % of half their limit

`harness/loop.py`

before:

```
    that reason). The model server ends the draft at that length and the model goes on to its answer."""
    return max(128, max_tokens // 2)
```

after:

```
    that reason). The model server ends the draft at that length and the model goes on to its answer.
    supervisor: the supervisor's main requests (more tokens than its follow-up question) draft at most SUP_DRAFT of that, rounded to hundreds
    (2026-11-29: the operator's choice after the test of 2026-11-27, every request of s067 asked again: its decisions as often the same as with
    the whole half, 50 of 64 against 49 of 64, and 40 % less time; a third of it gave 42 of 64)."""
    if supervisor and max_tokens > AGAIN_TOKENS:
        return max(128, int(round(max_tokens // 2 * SUP_DRAFT, -2)))
    return max(128, max_tokens // 2)


SUP_DRAFT = 0.55   # the supervisor's draft: this share of half its limit (2026-11-29)
```

## (code) the supervisor's call is known by its instructions

`harness/loop.py`

before:

```
        body["thinking_token_budget"] = draft_tokens(max_tokens)
```

after:

```
        body["thinking_token_budget"] = draft_tokens(max_tokens, system == SUPERVISOR)
```

## (code) session.json states the supervisor's new draft limit

`harness/loop.py`

before:

```
"draft_tokens": draft_tokens(9000), "follow_up_tokens"
```

after:

```
"draft_tokens": draft_tokens(9000, True), "follow_up_tokens"
```

## (spec) the supervisor's draft limit

`HARNESS_SPEC.md`

before:

```
`thinking_token_budget = draft_tokens(max_tokens)`, half of the limit (16,000 for the researcher, 4,500 for the
supervisor):
```

after:

```
`thinking_token_budget = draft_tokens(max_tokens)`, half of the limit (16,000 for the researcher; for the supervisor
4,500 until 2026-11-29, since then 55 % of that, rounded to hundreds: 2,500 for a single request, 3,000 for a batched
review of two items, its follow-up question still 1,000; the operator's choice after every request of s067 was asked
again at three limits, `v2work/think_exp_s067.json`: the same decision 49, 50 and 42 times of 64 at the whole half,
55 % and a third, 91, 55 and 36 seconds a call):
```
