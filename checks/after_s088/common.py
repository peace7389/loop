"""Shared by the checks of the changes after s088's review (the operator, 2026-12-14): a scratch home with this tree's harness, and copies of a
session's stored records (its drafts and calls are not copied: the checks read answers, records and sizes only). Nothing is simulated."""
import json, os, shutil, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREE = HERE.parent.parent
REAL = Path("/home/chunguck.kim/project")
FAILED = []
# the switches a session's flags name, as loop.py holds them
FLAG_SWITCH = {"ideas": "IDEAS", "look_for": "LOOK_FOR", "test_look": "TEST_LOOK", "shown_by_reading": "SHOWN", "close_by_idea": "CLOSE_BY_IDEA",
               "run_start": "RUN_START", "findings_all": "FINDINGS_ALL", "trim": "TRIM", "report_tree": "REPORT_TREE", "instruments": "INSTRUMENTS",
               "records": "RECORDS", "change_fixed": "FIXED", "ground_restated": "GROUND_RESTATED", "findings_first": "FINDINGS_FIRST"}


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:90])


def setup(scr):
    """A scratch home with this tree's harness; returns the modules loop, tools, rdma imported from it."""
    scr = Path(scr).resolve()
    assert "scratch" in str(scr) or "scr_" in str(scr), "a scratch folder, please"
    shutil.rmtree(scr, ignore_errors=True)
    h = scr / "home"
    (h / "project/sessions").mkdir(parents=True)
    (h / "project/checks/sessions").mkdir(parents=True)
    shutil.copytree(TREE / "harness", h / "project/harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
    shutil.copytree(REAL / "briefs", h / "project/briefs")
    os.symlink(REAL / "ns-3.49", h / "project/ns-3.49")
    os.environ["HOME"] = str(h)
    sys.path.insert(0, str(h / "project/harness"))
    sys.argv = sys.argv[:1]
    import loop, tools, rdma  # noqa: E402
    return loop, tools, rdma


def session(loop, tools, rdma, sid):
    """A copy of session sid in the scratch home (no drafts, no calls), its switches set as its flags say: (meta, ledger, report, brief)."""
    src = REAL / "sessions" / sid
    dst = tools.SESSIONS / sid
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("drafts.jsonl", "calls.jsonl", "live_call.json"))
    meta = json.loads((dst / "session.json").read_text())
    led = [json.loads(l) for l in (dst / "ledger.jsonl").read_text().splitlines() if l.strip()]
    rep = json.loads((dst / "report.json").read_text()) if (dst / "report.json").is_file() else None
    fl = meta.get("flags", {})
    for k, name in FLAG_SWITCH.items():
        if hasattr(loop, name):
            getattr(loop, name)["on"] = bool(fl.get(k))
    brief = {**tools.load_brief(meta["brief"]), **tools.MANIFEST}
    brief["outputs"] = rdma.outputs(brief)
    tools.BRIEF, tools.SESSION = brief, dst
    return meta, led, rep, brief


def runs(sid):
    """A session's simulations as runs/index.json lists them (one JSON object after another)."""
    t = (REAL / "sessions" / sid / "runs/index.json").read_text()
    d, i, out = json.JSONDecoder(), 0, []
    while i < len(t):
        while i < len(t) and t[i].isspace():
            i += 1
        if i >= len(t):
            break
        o, i = d.raw_decode(t, i)
        out.append(o)
    return out


def end():
    print("\nRESULT:", "PASS" if not FAILED else f"FAIL ({len(FAILED)}): " + " | ".join(FAILED))
    sys.exit(1 if FAILED else 0)
