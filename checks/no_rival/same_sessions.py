"""The no-rival mode, proof 9.1 (plans/2026-12-10-no-rival-mode-plan.md), the loop itself: a scripted check run once with main's harness (10db5fd)
and once with this tree's, the flag off. Every session it made must be the same: each ledger record, session.json, and what the harness sent
(the researcher's requests and answer format, the supervisor's requests, the steps it announced). Times are left out: the ledger's ts, a
simulation's seconds, session.json's started and ended, and the seconds in the lines of the operator's run log.
    same_sessions.py OLD_SCRATCH NEW_SCRATCH      (the SCRATCH_DIR each run of the check was given; their home/project/sessions are compared)
Only counts and the place of a difference are printed (scripted sessions hold no text of a model)."""
import json, re, sys
from pathlib import Path

TIME_KEYS = {"ts", "seconds", "started", "ended", "wall_seconds", "took"}


def norm(x):
    if isinstance(x, dict):
        return {k: norm(v) for k, v in x.items() if k not in TIME_KEYS}
    if isinstance(x, list):
        return [norm(v) for v in x]
    if isinstance(x, str):
        return re.sub(r"\b20\d\d-\d\d-\d\dT\d\d:\d\d:\d\d\b", "<time>", x)
    return x


def where(a, b, path=""):
    """the first place two values differ"""
    if type(a) is not type(b):
        return path or "(top)"
    if isinstance(a, dict):
        for k in list(a) + [k for k in b if k not in a]:
            if k not in a or k not in b:
                return f"{path}.{k} (only on one side)"
            w = where(a[k], b[k], f"{path}.{k}")
            if w:
                return w
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path} (length {len(a)} against {len(b)})"
        for i, (x, y) in enumerate(zip(a, b)):
            w = where(x, y, f"{path}[{i}]")
            if w:
                return w
        return None
    return None if a == b else path


def load(p):
    if p.name.endswith(".jsonl"):
        return [norm(json.loads(l)) for l in p.read_text().splitlines() if l.strip()]
    return norm(json.loads(p.read_text()))


def compare(old_root, new_root):
    O, N = Path(old_root) / "home/project/sessions", Path(new_root) / "home/project/sessions"
    sessions = sorted({d.name for d in O.iterdir() if d.is_dir()} | {d.name for d in N.iterdir() if d.is_dir()})
    files = same = 0
    bad = []
    for sid in sessions:
        for f in ("ledger.jsonl", "session.json", "users_sent.json", "format_sent.json", "supervisor_sent.json", "stages_sent.json", "supervisor.jsonl"):
            a, b = O / sid / f, N / sid / f
            if not a.exists() and not b.exists():
                continue
            files += 1
            if a.exists() != b.exists():
                bad.append(f"{sid}/{f}: only {'OLD' if a.exists() else 'NEW'} has it")
                continue
            x, y = load(a), load(b)
            w = where(x, y)
            if w:
                bad.append(f"{sid}/{f}: differs at {w}")
            else:
                same += 1
    print(f"{Path(old_root).name} against {Path(new_root).name}: {len(sessions)} sessions, {files} files compared, {same} the same, {len(bad)} different")
    for b in bad:
        print("  ", b)
    return not bad


if __name__ == "__main__":
    sys.exit(0 if compare(sys.argv[1], sys.argv[2]) else 1)
