"""Safe ledger reader: never yields records of type 'draft'."""
import os, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
import json
from pathlib import Path
REAL = Path("/home/chunguck.kim/project/sessions")
def ledger(sid):
    out = []
    with open(REAL / sid / "ledger.jsonl") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("type") == "draft":
                continue
            out.append(r)
    return out
def calls_meta(sid):
    """calls.jsonl metadata only: the text fields are dropped at once, only their sizes kept."""
    out = []
    with open(REAL / sid / "calls.jsonl") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            m = {k: r.get(k) for k in ("agent", "at", "finish_reason", "max_tokens", "model", "n", "seconds", "step", "turn", "usage", "thinking_limit")}
            m["user_chars"] = len(r.get("user") or "")
            m["system_chars"] = len(r.get("system") or "")
            del r
            out.append(m)
    return out
