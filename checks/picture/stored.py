"""A stored session as --picture on would have recorded it: its ledger (draft and scratch records skipped by their type, unread) with each fresh
simulation's picture read from its run folder (probe.csv when the session has one: a run without one reads "longest queue: not recorded").
Used by lengths.py and replay_picture.py. COPY is a copy of the session folder (never the session itself): session.json, ledger.jsonl,
runs/<run>/{params.json, summary.json, series.csv, probe.csv}."""
import json, sys
from pathlib import Path


def load(harness):
    sys.path.insert(0, str(Path(harness).resolve()))
    import loop, picture, tools  # noqa: F401
    return loop


def session(loop, copy):
    """(meta, ledger with pictures) of the copied session; sets the loop up as the session started (its brief, competitors)."""
    copy = Path(copy)
    meta = json.loads((copy / "session.json").read_text())
    L = []
    for line in (copy / "ledger.jsonl").read_text().splitlines():
        if not line.strip() or '"type": "draft"' in line[:200] or '"type": "scratch"' in line[:200]:
            continue
        r = json.loads(line)
        if r.get("type") in ("draft", "scratch"):
            continue
        if r["type"] == "simulation" and "metrics" in r["body"] and not r["body"].get("same_as"):
            d = copy / "runs" / r["body"]["run_id"]
            r = {**r, "body": {**r["body"], "picture": loop.picture.of_run(d, d / "probe.csv" if (d / "probe.csv").is_file() else None)}}
        L.append(r)
    f = meta.get("flags") or {}
    loop.COMP["on"], loop.COMP["rival"] = f.get("arm") == "supervised" and bool(f.get("competitors")), not f.get("no_rival")
    loop.tools.BRIEF = meta.get("given")
    return meta, L


def evidence_swap(loop, L, user):
    """The researcher's request (a turn's reply) with the picture blocks put where render puts them with the switch on: each evidence record whose
    text stands in it is replaced by the same record with the pictures (render's own functions, its seen growing in ledger order). Returns (the new
    request, how many evidence records were changed); raises if a record's text does not stand in the request exactly once."""
    on, n, seen = loop.PICTURE["on"], 0, set()
    try:
        for r in L:
            if r["type"] != "evidence":
                continue
            loop.PICTURE["on"] = False
            off = f"[{r['id']}] turn {r['turn']} evidence " + loop.shown(r, {})[:loop.CAP]
            if user.count(off + "\n") + user.endswith(off) == 0:
                continue
            if user.count(off) != 1:
                raise ValueError(f"{r['id']}: its text stands {user.count(off)} times in the request")
            loop.PICTURE["on"] = True
            user = user.replace(off, f"[{r['id']}] turn {r['turn']} evidence " + loop.evidence_pictured(r, L, seen))
            n += 1
    finally:
        loop.PICTURE["on"] = on
    return user, n
