"""The thinking budget told, and no abrupt end (the operator, 2026-12-07 22:12: "We should not cut off abruptly AI agents when limit is reached.
We should tell them how much tokens they are given, and have to tell me why we cut them"; go 2026-12-08: "budget change first").
  1. Every request of every agent ends with a line that says its room: how many tokens it may think, and how many thinking and answer together.
  2. On the model server the harness ends the thinking at its limit itself (no thinking_token_budget, which ended it mid-sentence with nothing
     said), and asks for the answer in a second request: the thinking given back as the model's own message, then "Your thinking has reached its
     limit of N tokens. Write the answer now, in the answer format." (the way of ask_remote since 2026-11-30, now naming the limit).
  3. calls.jsonl says where a thinking was ended and what the model was then sent; the page shows it, with why there is a limit.
python3 v2/s_budget.py"""
from patchlib import sub, done

L = "harness/loop.py"

sub(L, '''SUP_DRAFT = 0.55   # the supervisor's draft: this share of half its limit (2026-11-29)
''', '''SUP_DRAFT = 0.55   # the supervisor's draft: this share of half its limit (2026-11-29)


def room(model, system, draft, max_tokens):
    """(most tokens of the request, the thinking's limit; 0: thinking off) of one call as it is sent: the supervisor on OpenRouter thinks up to
    REMOTE_DRAFT (remote_room), every other call up to draft_tokens."""
    if not draft:
        return max_tokens, 0
    if model in REMOTE and system == SUPERVISOR:
        return remote_room(max_tokens)
    return max_tokens, draft_tokens(max_tokens, system == SUPERVISOR)


def room_text(model, system, draft, max_tokens):
    """The line that ends every request of every agent (2026-12-08, the operator: "We should tell them how much tokens they are given"): its room
    in this request, as room() gives it, and what happens at the thinking's limit (end_gently)."""
    most, limit = room(model, system, draft, max_tokens)
    if not limit:
        return f"\\n\\nYOUR ROOM: your answer may be up to {most:,} tokens long."
    return (f"\\n\\nYOUR ROOM: you may think for up to {limit:,} tokens before your answer, and your thinking and your answer together may be up to "
            f"{most:,} tokens. Thinking that reaches {limit:,} tokens is ended there, and you are then asked to write your answer at once.")
''', "1: the room told: room(), room_text()")

sub(L, '''    if not draft:
        return None
    if isinstance(usage, dict) and "provider" in usage:
        return usage.get("draft_limit") or None
    return draft_tokens(max_tokens, system == SUPERVISOR) if THINK["limit"] else None''',
'''    if not draft:
        return None
    if isinstance(usage, dict) and ("provider" in usage or "draft_limit" in usage):   # the limit the harness kept (OpenRouter; the model server since 2026-12-08)
        return usage.get("draft_limit") or None
    return draft_tokens(max_tokens, system == SUPERVISOR) if THINK["limit"] else None''', "3: think_limit reads the kept limit of a call on the model server too")

sub(L, '''DRAFT_ENDED = "The draft has reached its length limit. Write the answer now, in the answer format."''',
'''DRAFT_ENDED = "Your thinking has reached its limit of {limit:,} tokens. Write the answer now, in the answer format."   # end_gently; until 2026-12-08 "The draft has reached its length limit. Write ..." (OpenRouter only)''',
    "2: the line sent at the thinking's limit names the limit")

sub(L, '''def ask_remote(model, system, user, schema, draft, temperature, max_tokens):''',
'''def end_gently(send, body, limit, off):
    """A request whose thinking may run to limit tokens, ended without a cut in mid-thought (2026-12-08, the operator: "We should not cut off
    abruptly AI agents when limit is reached"). send(body, limit, before) streams it (post_stream) and ends it once the thinking has limit tokens
    (0: never); then a second request gives the thinking back as the model's own message, says DRAFT_ENDED (the limit named) and asks for the answer
    at once, thinking off (off: the request's way to say so), with the rest of the tokens. The way of ask_remote since 2026-11-30 (11 of 11 answers
    in the answer format); on the model server, before 2026-12-08, thinking_token_budget ended the thinking where it was and the model went on to its
    answer with nothing said. Returns (content, reasoning, finish_reason, usage, [what each request returned]); usage says, for an ended thinking,
    where it was ended (draft_ended_at, also as reasoning_tokens), what the model was then sent (ended_with) and the second request's own counts."""
    r = send(body, limit, "")
    if not r["cut"]:
        ch = r["choices"][0]
        return ch["message"].get("content") or "", ch["message"].get("reasoning") or "", ch.get("finish_reason"), dict(r.get("usage") or {}), [r]
    drafted, ended = r["choices"][0]["message"]["reasoning"], DRAFT_ENDED.format(limit=limit)
    r2 = send({**body, **off, "messages": body["messages"] + [{"role": "assistant", "content": drafted}, {"role": "user", "content": ended}],
               "max_tokens": max(256, body["max_tokens"] - r["cut"])}, 0, drafted)
    u, ch = r2.get("usage") or {}, r2["choices"][0]
    return ch["message"].get("content") or "", drafted, ch.get("finish_reason"), {
        "prompt_tokens": u.get("prompt_tokens"), "completion_tokens": r["cut"] + (u.get("completion_tokens") or 0), "completion_tokens_details": {"reasoning_tokens": r["cut"]},
        "draft_ended_at": r["cut"], "ended_with": ended, "answer_usage": u}, [r, r2]


def ask_remote(model, system, user, schema, draft, temperature, max_tokens):''', "2: end_gently, one way for both servers")

sub(L, '''    So the draft is counted as it comes in; at its limit the request is ended and a second one asks for the answer at once, the draft so far given
    back as the model's own message and no new draft, as the model server ends a draft at its limit and the model goes on to its answer
    (2026-11-30: 11 of 11 such answers in the answer format)."""''',
'''    So the draft is counted as it comes in; at its limit the request is ended and a second one asks for the answer at once, the draft so far given
    back as the model's own message and no new draft (end_gently; 2026-11-30: 11 of 11 such answers in the answer format)."""''', "2: ask_remote's docstring")

sub(L, '''    limit = draft_tokens(max_tokens, system == SUPERVISOR) if draft else 0
    if draft and system == SUPERVISOR:   # the supervisor on OpenRouter: a safety net, not a tight limit (REMOTE_DRAFT)
        max_tokens, limit = remote_room(max_tokens)
        body["max_tokens"] = max_tokens
    r = remote_post(url, body, head, limit)
    with SUP_LOCK:
        who["served_by"][r["provider"]] = who["served_by"].get(r["provider"], 0) + 1
    if not r["cut"]:
        ch = r["choices"][0]
        return ch["message"].get("content") or "", ch["message"].get("reasoning") or "", ch.get("finish_reason"), {**(r.get("usage") or {}), "provider": r["provider"], "max_tokens_sent": max_tokens, "draft_limit": limit}
    drafted = r["choices"][0]["message"]["reasoning"]
    r2 = remote_post(url, {**body, "messages": msgs + [{"role": "assistant", "content": drafted}, {"role": "user", "content": DRAFT_ENDED}],
                           "max_tokens": max(256, max_tokens - r["cut"]), "reasoning": {"enabled": False}}, head, 0, drafted)
    with SUP_LOCK:
        who["served_by"][r2["provider"]] = who["served_by"].get(r2["provider"], 0) + 1
    u = r2.get("usage") or {}
    ch = r2["choices"][0]
    return ch["message"].get("content") or "", drafted, ch.get("finish_reason"), {"prompt_tokens": u.get("prompt_tokens"), "completion_tokens": r["cut"] + (u.get("completion_tokens") or 0),
                                                                                  "draft_ended_at": r["cut"], "provider": [r["provider"], r2["provider"]], "answer_usage": u, "max_tokens_sent": max_tokens, "draft_limit": limit}''',
'''    max_tokens, limit = room(model, system, draft, max_tokens)   # the supervisor: a safety net, not a tight limit (REMOTE_DRAFT); others draft_tokens
    body["max_tokens"] = max_tokens
    content, reasoning, finish, usage, rs = end_gently(lambda b, lim, before: remote_post(url, b, head, lim, before), body, limit, {"reasoning": {"enabled": False}})
    with SUP_LOCK:
        for r in rs:
            who["served_by"][r["provider"]] = who["served_by"].get(r["provider"], 0) + 1
    return content, reasoning, finish, {**usage, "provider": rs[0]["provider"] if len(rs) == 1 else [r["provider"] for r in rs], "max_tokens_sent": max_tokens, "draft_limit": limit}''',
    "2: ask_remote through end_gently")

sub(L, '''    if not draft:
        body["chat_template_kwargs"] = {"enable_thinking": False}
    elif THINK["limit"]:
        body["thinking_token_budget"] = draft_tokens(max_tokens, system == SUPERVISOR)
    try:
        r = post_stream(API + "/chat/completions", body, 1800)
    except ModelServerError as e:  # a model server that cannot limit the draft says so: asked once more without the limit, and not asked for it again
        if "thinking_token_budget" not in body or "thinking_token_budget" not in str(e):
            raise
        THINK["limit"] = False
        del body["thinking_token_budget"]
        r = post_stream(API + "/chat/completions", body, 1800)
    ch = r["choices"][0]
    return ch["message"].get("content") or "", ch["message"].get("reasoning") or "", ch.get("finish_reason"), r.get("usage", {})''',
'''    if not draft:
        body["chat_template_kwargs"] = {"enable_thinking": False}
    # the thinking's limit is kept by the harness (end_gently, 2026-12-08), no longer by the model server's thinking_token_budget
    limit = room(model, system, draft, max_tokens)[1]
    content, reasoning, finish, usage, _rs = end_gently(lambda b, lim, before: post_stream(API + "/chat/completions", b, 1800, None, lim, before), body, limit,
                                                        {"chat_template_kwargs": {"enable_thinking": False}})
    return content, reasoning, finish, {**usage, "max_tokens_sent": max_tokens, "draft_limit": limit} if draft else usage''',
    "2: the model server: the harness ends the thinking (end_gently)")

sub(L, '''    try:
        content, reasoning, finish_reason, usage = ask(model, system, user, schema, draft, temperature, max_tokens)
    except Exception as e:''',
'''    user = user + room_text(model, system, draft, max_tokens)   # every request says its room (2026-12-08); calls.jsonl keeps the request as sent
    try:
        content, reasoning, finish_reason, usage = ask(model, system, user, schema, draft, temperature, max_tokens)
    except Exception as e:''', "1: called() sends the room")

sub(L, '''    if not specs:
        return []
    first = specs[0]''',
'''    if not specs:
        return []
    specs = [(s[0], s[1], s[2], s[3] + room_text(s[1], s[2], s[5], s[7]), *s[4:]) for s in specs]   # every request says its room (2026-12-08)
    first = specs[0]''', "1: called_together() sends the room")

sub(L, '''**({"draft_tokens": draft_tokens(a.max_tokens)} if a.draft == "on" else {}), "temperature": a.temperature,''',
'''**({"draft_tokens": draft_tokens(a.max_tokens)} if a.draft == "on" else {}), "room": "told in every request; the harness ends a thinking at its limit and asks for the answer (2026-12-08)", "temperature": a.temperature,''',
    "3: session.json flags.room")

T = "harness/thinking_cut.py"
sub(T, '''A call's thinking (what the model writes before its answer) may use at most a set number of tokens. At that number the model server ends it and
the model goes on to its answer (loop.draft_tokens); for a model on OpenRouter the harness ends it and asks for the answer (loop.ask_remote).''',
'''A call's thinking (what the model writes before its answer) may use at most a set number of tokens. At that number the harness ends it and asks
for the answer (loop.end_gently: on OpenRouter since 2026-11-30, on the model server since 2026-12-08); before 2026-12-08 the model server ended
it and the model went on to its answer (loop.draft_tokens).''', "3: thinking_cut's docstring")
sub(T, '''    u = c.get("usage") or {}
    if "provider" in u:''', '''    u = c.get("usage") or {}
    if "draft_ended_at" in u and "provider" not in u:   # the harness ended it on the model server (2026-12-08)
        return c.get("thinking_limit") or u.get("draft_limit"), True
    if "provider" in u:''', "3: thinking_cut counts a thinking the harness ended on the model server")

done("budget", "The thinking budget told, and no abrupt end (2026-12-08)")
