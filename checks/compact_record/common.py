"""Shared by the compact-record measurement (checks/compact_record): the harness's own code from this worktree (harness/loop.py, imported, never
changed), the stored sessions read only, and safe readers: no record of type "draft" is kept, and of calls.jsonl only the request ("system",
"user"), its usage and its place are kept; the "reasoning" and "answer" fields are dropped as each line is read. Nothing here writes into a
session folder: tools.SESSION points to a scratch folder whose runs/ is a link to the stored runs, read only."""
import json, os, sys, tempfile
from pathlib import Path
WT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WT / "harness"))
import loop, tools, records   # noqa: E402  (the worktree's copies: identical to the live tree's harness/ when this was written)
REAL = Path("/home/chunguck.kim/project/sessions")
SIDS = "s214 s215 s216 s217 s218 s219 s220".split()
SCRATCH = Path(os.environ.get("COMPACT_SCRATCH") or tempfile.mkdtemp(prefix="compact_record_"))

# session.json flag -> the harness's switch (main() sets the same from the same flags for a continued session)
SWITCHES = {"picture": "PICTURE", "idle_note": "IDLE_NOTE", "evidence_checks": "EVIDENCE_CHECKS", "ideas": "IDEAS", "look_for": "LOOK_FOR",
            "test_look": "TEST_LOOK", "shown_by_reading": "SHOWN", "run_start": "RUN_START", "findings_all": "FINDINGS_ALL",
            "ground_restated": "GROUND_RESTATED", "findings_first": "FINDINGS_FIRST", "shown_same_answer": "SHOWN_SAME", "keep_open": "KEEP_OPEN",
            "not_yet_run": "NOT_RUN", "gap_limit": "GAP_LIMIT", "close_part": "CLOSE_PART", "both_agree": "BOTH_AGREE", "close_by_idea": "CLOSE_BY_IDEA",
            "trim": "TRIM", "one_name": "ONE_NAME", "report_tree": "REPORT_TREE", "prediction_source": "PRED_SOURCE", "number_context": "NUMBER_CONTEXT",
            "untested_label": "UNTESTED_LABEL", "report_lines": "REPORT_LINES", "untested_list": "UNTESTED_LIST", "instruments": "INSTRUMENTS",
            "run_labels": "RUN_LABELS"}


def ledger(sid):
    out = []
    with open(REAL / sid / "ledger.jsonl") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                if r.get("type") != "draft":
                    out.append(r)
    return out


def researcher_calls(sid, steps=("reply",)):
    """The researcher's requests of the given steps: n, turn, step, round, at, seconds, system, user, usage (reasoning and answer dropped at once)."""
    out = []
    with open(REAL / sid / "calls.jsonl") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            st = r.get("step") if isinstance(r.get("step"), dict) else {"step": r.get("step")}
            keep = r.get("agent") == "researcher" and st.get("step") in steps
            m = {k: r.get(k) for k in ("n", "turn", "at", "seconds", "system", "user", "usage")} if keep else None
            r = None   # the reasoning and the answer are not kept
            if keep:
                m.update(step=st.get("step"), round=st.get("round"))
                out.append(m)
    return out


def setup(sid):
    """The harness's switches as the session ran with them; returns (session.json, brief)."""
    meta = json.loads((REAL / sid / "session.json").read_text())
    fl = meta.get("flags", {})
    for k, name in SWITCHES.items():
        getattr(loop, name)["on"] = bool(fl.get(k, False))
    loop.FIXED.update(on=bool(fl.get("change_fixed")), **({"open": dict(fl["fixed_open"])} if isinstance(fl.get("fixed_open"), dict) else {}))
    tools.OPEN = tuple(loop.FIXED.get("open") or ()) if fl.get("change_fixed") else ()
    records.ON["on"] = bool(fl.get("records"))
    if records.ON["on"]:
        tools.TOOLS = tools.TOOLS_RECORDS
    arm = fl.get("arm", "hypotheses")
    loop.COMP["on"] = arm == "supervised" and bool(fl.get("competitors", False))
    loop.COMP["rival"] = not bool(fl.get("no_rival", False))
    loop.NOTEBOOK["on"] = fl.get("notebook") == "on"
    brief = meta["given"]
    tol_given = type((brief.get("goal") or {}).get("tolerance")) in (int, float)
    loop.TOLERANCE = float(brief["goal"]["tolerance"]) if tol_given else loop.DEFAULT_TOLERANCE
    d = SCRATCH / sid
    d.mkdir(parents=True, exist_ok=True)
    if not (d / "runs").exists():
        (d / "runs").symlink_to(REAL / sid / "runs")
    (d / "session.json").write_text(json.dumps(meta))
    tools.SESSION, tools.BRIEF = d, brief
    loop.SID = sid
    return meta, brief, tol_given


def ledger_text(L, sid_meta=None):
    """The LEDGER part as the turn loop renders it (arm supervised)."""
    arm = (sid_meta or {}).get("flags", {}).get("arm", "supervised")
    return loop.render(L, readings=arm == "supervised", rethinks=arm == "hypotheses", supervised=arm == "supervised")
