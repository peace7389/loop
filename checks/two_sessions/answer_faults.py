"""Every answer of a session that came back empty or could not be used, researcher and supervisor, and how many a retry in the same turn put
right (the operator, 2026-12-31 ~14:50, for each Qwen4 session's report; and ~14:45: "count the both-agree answers that were not usable").
Reads only calls.jsonl (each call's answer, how it ended and its request: never the part before the answer) and ledger.jsonl (no draft
records). Per call:
  empty     the answer is blank
  cut       it ended at its token limit (finish_reason length)
  not JSON  the answer is not a JSON object (the supervisor's: also not as the harness's findings_cut saves it)
  refused   researcher only: JSON, but the harness could not use it: the next attempt of that turn was told "YOUR ANSWER TO THIS TURN
            COULD NOT BE USED", or the turn ended in a malformed record
A fault was put right by a retry when a later call of the same turn, agent and step (and the same subject: about, round) was not faulty.
Both-agree (--both-agree on): still_missing records with an error, agreement records with usable false (the harness's own records).
    python3 -I answer_faults.py SID [SID ...]
"""
import json, re, sys
from pathlib import Path

P = Path(__file__).resolve().parents[2]
MARK = "YOUR ANSWER TO THIS TURN COULD NOT BE USED"


def is_obj(text, agent):
    try:
        return isinstance(json.loads(text), dict)
    except ValueError:
        if agent == "supervisor":   # the harness's findings_cut: what stands before a cut-off findings list
            m = re.search(r',\s*"findings"\s*:', text)
            if m:
                try:
                    return isinstance(json.loads(text[:m.start()] + "}"), dict)
                except ValueError:
                    return False
        return False


def faults(sid):
    calls = [json.loads(l) for l in (P / "sessions" / sid / "calls.jsonl").read_text().splitlines() if l.strip()]
    ledger = [r for r in (json.loads(l) for l in (P / "sessions" / sid / "ledger.jsonl").read_text().splitlines() if l.strip())
              if r.get("type") != "draft"]
    malformed_turns = {r["turn"] for r in ledger if r.get("type") == "malformed"}
    rows = []
    for i, c in enumerate(calls):
        st = c.get("step") or {}
        key = (c["turn"], c["agent"], st.get("step"), st.get("about"), st.get("round"))
        ans = c.get("answer") or ""
        kind = None
        if not ans.strip():
            kind = "empty"
        elif c.get("finish_reason") == "length":
            kind = "cut"
        elif not is_obj(ans, c["agent"]):
            kind = "not JSON"
        elif c["agent"] == "researcher" and st.get("step") == "reply":
            nxt = next((d for d in calls[i + 1:] if d["agent"] == "researcher" and d["turn"] == c["turn"] and (d.get("step") or {}).get("step") == "reply"), None)
            if (nxt is not None and MARK in (nxt.get("user") or "")) or (nxt is None and c["turn"] in malformed_turns):
                kind = "refused"
        rows.append((key, kind))
    out = {"calls": len(calls)}
    for agent in ("researcher", "supervisor"):
        mine = [(k, f) for k, f in rows if k[1] == agent]
        bad = [(i, k, f) for i, (k, f) in enumerate(rows) if k[1] == agent and f]
        fixed = sum(1 for i, k, f in bad if any(k2 == k and f2 is None for k2, f2 in rows[i + 1:]))
        kinds = {}
        for _, _, f in bad:
            kinds[f] = kinds.get(f, 0) + 1
        out[agent] = {"calls": len(mine), "faulty": len(bad), "kinds": kinds, "put right by a retry in the same turn": fixed,
                      "steps": sorted({f"{k[2]}" for _, k, _ in bad})}
    sm = [r for r in ledger if r.get("type") == "still_missing"]
    ag = [r for r in ledger if r.get("type") == "agreement"]
    out["both-agree"] = {"still_missing": len(sm), "still_missing not usable": sum(1 for r in sm if "error" in (r.get("body") or {})),
                         "agreement": len(ag), "agreement not usable": sum(1 for r in ag if (r.get("body") or {}).get("usable") is False)}
    out["malformed turns"] = sorted(malformed_turns)
    return out


if __name__ == "__main__":
    for sid in sys.argv[1:]:
        print(sid, json.dumps(faults(sid)))
