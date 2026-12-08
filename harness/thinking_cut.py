"""How often each AI agent's thinking ran to its limit in a session (2026-12-07, the operator: "Each session's summary and its page show,
per agent, 'thinking cut off at its limit: N of M calls', beside 'replies cut off'. For old sessions too. Change no behaviour and no limit.").

A call's thinking (what the model writes before its answer) may use at most a set number of tokens. At that number the harness ends it and asks
for the answer (loop.end_gently: on OpenRouter since 2026-11-30, on the model server since 2026-12-08); before 2026-12-08 the model server ended
it and the model went on to its answer (loop.draft_tokens).
Counted from the numbers of sessions/<id>/calls.jsonl only (agent, draft, max_tokens, thinking_limit, usage); no text of a call is used.

  * a call on OpenRouter (usage names its provider): cut when the harness ended its thinking (usage.draft_ended_at); its limit usage.draft_limit
    (s069, before that was recorded: the model server's limit, below).
  * a call on the model server: cut when its thinking tokens (usage.completion_tokens_details.reasoning_tokens) reached the limit. The model
    server counts a thinking it ended as one token less than the limit (s049 to s077: every such call, none above it). The limit is the call's
    own record (thinking_limit, since 2026-12-07); an older call's is the one loop.draft_tokens gave when its session started: half of the
    call's most tokens, and from v2.3 (2026-11-29 17:19) for the supervisor's main requests 55 % of that half, rounded to hundreds.
Calls with thinking off (the judge of s049) are counted apart. Before 2026-11-22 no session kept its calls: nothing can be counted for them.

    python3 harness/thinking_cut.py [SESSION ...]   adds thinking_cut_off to each ended session's session.json (every ended session with a
                                                    calls.jsonl when none is named); nothing else in the file changes
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
V23 = "2026-11-29T17:19:43"   # loop.SUP_DRAFT from this commit on (ed23fe9, tag v2.3): the supervisor's main requests 55 % of half their most tokens
AGAIN_TOKENS = 2000           # loop.AGAIN_TOKENS: the supervisor's follow-up question, whose limit stayed half its most tokens
ORDER = ("researcher", "judge", "supervisor")


def old_limit(agent, max_tokens, started):
    """The limit of a call on the model server that did not record its own: loop.draft_tokens as it was when the session started."""
    if agent == "supervisor" and max_tokens > AGAIN_TOKENS and (started or "") >= V23:
        return max(128, int(round(max_tokens // 2 * 0.55, -2)))
    return max(128, max_tokens // 2)


def one(c, started):
    """(limit, cut) of one line of calls.jsonl; None for a call with thinking off. limit None: a model server that could not limit it."""
    if not c.get("draft"):
        return None
    u = c.get("usage") or {}
    if "draft_ended_at" in u and "provider" not in u:   # the harness ended it on the model server (2026-12-08)
        return c.get("thinking_limit") or u.get("draft_limit"), True
    if "provider" in u:   # before usage.draft_limit (s069, 2026-11-30): the harness held it to the model server's limit
        return c.get("thinking_limit") or u.get("draft_limit") or old_limit(c.get("agent"), c.get("max_tokens") or 0, started), "draft_ended_at" in u
    lim = c["thinking_limit"] if "thinking_limit" in c else old_limit(c.get("agent"), c.get("max_tokens") or 0, started)
    rt = (u.get("completion_tokens_details") or {}).get("reasoning_tokens")
    return lim, bool(lim) and rt is not None and rt >= lim - 1


def count(calls, started=None):
    """{agent: {"cut": n, "calls": m, "by_limit": {limit: [cut, calls]}, "off": k}} of a calls.jsonl, agents in the order of ORDER; None when there
    is no such file. calls: those with thinking on; off: those with thinking off (only where there were any)."""
    p = Path(calls)
    if not p.is_file():
        return None
    out = {}
    with p.open() as f:
        for line in f:
            try:
                c = json.loads(line)
            except ValueError:
                continue
            a = out.setdefault(c.get("agent") or "not recorded", {"cut": 0, "calls": 0, "by_limit": {}})
            r = one(c, started)
            if r is None:
                a["off"] = a.get("off", 0) + 1
                continue
            lim, cut = r
            a["calls"] += 1
            a["cut"] += cut
            if lim:
                b = a["by_limit"].setdefault(str(lim), [0, 0])
                b[0] += cut
                b[1] += 1
    for a in out.values():
        a["by_limit"] = dict(sorted(a["by_limit"].items(), key=lambda kv: int(kv[0])))
    rank = lambda k: ORDER.index(k) if k in ORDER else len(ORDER)
    return {k: out[k] for k in sorted(out, key=rank)}


def main(names):
    sessions = ROOT / "sessions"
    dirs = [sessions / n for n in names] if names else sorted(d for d in sessions.iterdir() if d.is_dir())
    for d in dirs:
        meta = d / "session.json"
        if not meta.is_file():
            continue
        text = meta.read_text()
        m = json.loads(text)
        if "how" not in m:
            print(f"{d.name}: not ended (running, or stopped before its end was written): left as it is")
            continue
        t = count(d / "calls.jsonl", m.get("started"))
        if t is None:
            if names:
                print(f"{d.name}: no calls.jsonl, nothing counted")
            continue
        m["thinking_cut_off"] = t
        if '"thinking_cut_off"' not in text:   # counted now, not at the session's end: said beside it (a second run keeps the first date)
            m["thinking_cut_off_counted"] = f"{time.strftime('%Y-%m-%d')}, after the session, from its calls.jsonl (harness/thinking_cut.py)"
        meta.write_text(json.dumps(m, indent=1) + "\n")
        print(f"{d.name}: " + "; ".join(f"{k} {v['cut']} of {v['calls']}" + (f" (thinking off in {v['off']})" if v.get("off") else "") for k, v in t.items()))


if __name__ == "__main__":
    main(sys.argv[1:])
