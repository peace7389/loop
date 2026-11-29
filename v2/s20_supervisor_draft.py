"""After stage 19 (2026-11-29, the operator: "yes" to a shorter draft for the supervisor, after the test of 2026-11-27). Every request the
supervisor was sent in s067 was asked again, twice, with the draft limit as it is (half of the answer's limit), at 55 % of it and at a third
(`v2work/think_exp.py` -> `think_exp_s067.json`, 192 calls). The decision was the same as in the session in 49 of 64 askings as it is,
50 of 64 at 55 %, 42 of 64 at a third; a call took 91, 55 and 36 seconds on average. So the supervisor's main requests (9,000 tokens and more)
now draft at most 55 % of half their limit, rounded to hundreds, exactly as tested: 2,500 for a single request (was 4,500), 3,000 for the
batched review of two items (was 5,500), and so on. Not changed: its follow-up question (2,000 tokens, its draft 1,000, the operator's number
of 2026-11-22, not tested here), the researcher, the judge, and every text either agent is sent.
  - `draft_tokens(max_tokens, supervisor=False)`: the supervisor's share for its main requests.
  - `ask`: the supervisor's call is known by its instructions (SUPERVISOR).
  - `session.json`: the supervisor's `draft_tokens` states the new number."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from patchlib import sub, done

sub("harness/loop.py",
    '''def draft_tokens(max_tokens):''',
    '''def draft_tokens(max_tokens, supervisor=False):''',
    "(code) draft_tokens knows whether the supervisor asks")
sub("harness/loop.py",
    '''    that reason). The model server ends the draft at that length and the model goes on to its answer."""
    return max(128, max_tokens // 2)''',
    '''    that reason). The model server ends the draft at that length and the model goes on to its answer.
    supervisor: the supervisor's main requests (more tokens than its follow-up question) draft at most SUP_DRAFT of that, rounded to hundreds
    (2026-11-29: the operator's choice after the test of 2026-11-27, every request of s067 asked again: its decisions as often the same as with
    the whole half, 50 of 64 against 49 of 64, and 40 % less time; a third of it gave 42 of 64)."""
    if supervisor and max_tokens > AGAIN_TOKENS:
        return max(128, int(round(max_tokens // 2 * SUP_DRAFT, -2)))
    return max(128, max_tokens // 2)


SUP_DRAFT = 0.55   # the supervisor's draft: this share of half its limit (2026-11-29)''',
    "(code) the supervisor's main requests draft at most 55 % of half their limit")
sub("harness/loop.py",
    '''        body["thinking_token_budget"] = draft_tokens(max_tokens)''',
    '''        body["thinking_token_budget"] = draft_tokens(max_tokens, system == SUPERVISOR)''',
    "(code) the supervisor's call is known by its instructions")
sub("harness/loop.py",
    '''"draft_tokens": draft_tokens(9000), "follow_up_tokens"''',
    '''"draft_tokens": draft_tokens(9000, True), "follow_up_tokens"''',
    "(code) session.json states the supervisor's new draft limit")
sub("HARNESS_SPEC.md",
    '''`thinking_token_budget = draft_tokens(max_tokens)`, half of the limit (16,000 for the researcher, 4,500 for the
supervisor):''',
    '''`thinking_token_budget = draft_tokens(max_tokens)`, half of the limit (16,000 for the researcher; for the supervisor
4,500 until 2026-11-29, since then 55 % of that, rounded to hundreds: 2,500 for a single request, 3,000 for a batched
review of two items, its follow-up question still 1,000; the operator's choice after every request of s067 was asked
again at three limits, `v2work/think_exp_s067.json`: the same decision 49, 50 and 42 times of 64 at the whole half,
55 % and a third, 91, 55 and 36 seconds a call):''',
    "(spec) the supervisor's draft limit")
done("stage20_supervisor_draft", "after stage 19 (2026-11-29): the supervisor's main requests draft at most 55 % of half their limit")
