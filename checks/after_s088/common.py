"""Shared by the checks of the changes after s088's review (the operator, 2026-12-14): a scratch home with this tree's harness, and copies of a
session's stored records (its drafts and calls are not copied: the checks read answers, records and sizes only). Nothing is simulated."""
import json, os, shutil, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREE = HERE.parent.parent
REAL = Path(os.environ.get("TRIAL_REAL") or "/home/chunguck.kim/project")   # TRIAL ONLY (branch trial-missing): TRIAL_REAL, the trial worktree
FAILED = []
# the switches a session's flags name, as loop.py holds them
FLAG_SWITCH = {"ideas": "IDEAS", "look_for": "LOOK_FOR", "test_look": "TEST_LOOK", "shown_by_reading": "SHOWN", "close_by_idea": "CLOSE_BY_IDEA",
               "run_start": "RUN_START", "findings_all": "FINDINGS_ALL", "trim": "TRIM", "report_tree": "REPORT_TREE", "instruments": "INSTRUMENTS",
               "records": "RECORDS", "change_fixed": "FIXED", "ground_restated": "GROUND_RESTATED", "findings_first": "FINDINGS_FIRST",
               "report_lines": "REPORT_LINES", "not_yet_run": "NOT_RUN", "gap_limit": "GAP_LIMIT", "evidence_checks": "EVIDENCE_CHECKS",
               "run_labels": "RUN_LABELS", "close_part": "CLOSE_PART", "keep_open": "KEEP_OPEN", "shown_same_answer": "SHOWN_SAME",
               "shared_picture": "SHARED_PICTURE", "keep_run_prediction": "KEEP_RAN"}   # the bundle's (12-18); shared_picture, keep_run_prediction (2027-01-01)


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


def texts(loop, tools, rdma, sid="s088", extra=()):
    """The researcher's instructions and answer format as a new session with sid's flags would get them (and the switches in extra, loop's names,
    on): (schema, instructions as sent, brief). As main builds them: the brief's tools with the records' and the instrument's lines, built_texts,
    one name applied."""
    import records
    meta = json.loads((REAL / "sessions" / sid / "session.json").read_text())
    fl = meta.get("flags", {})
    for k, name in FLAG_SWITCH.items():
        if hasattr(loop, name):
            getattr(loop, name)["on"] = bool(fl.get(k))
    for name in extra:
        getattr(loop, name)["on"] = True
    loop.COMP["on"], loop.COMP["rival"] = True, not fl.get("no_rival")
    if hasattr(loop, "ONE_NAME"):
        loop.ONE_NAME["on"] = bool(fl.get("one_name"))
    records.ON["on"] = bool(fl.get("records"))
    brief = {**tools.load_brief(meta["brief"]), **tools.MANIFEST}
    brief["outputs"] = rdma.outputs(brief)
    brief["tools"] = rdma.tools_told(brief["tools"])
    if records.ON["on"]:
        brief["tools"] = rdma.records_told(brief["tools"])
    if fl.get("instruments"):
        import instruments
        brief["tools"] = {**brief["tools"], "instrument": instruments.told()}
    tools.BRIEF = brief
    schema = loop.answer_format(json.loads((Path(loop.__file__).parent / "schema.json").read_text()), brief)
    schema, system = loop.built_texts(schema, (Path(loop.__file__).parent / "prompt.txt").read_text(), brief, "supervised", True, False, rival=not fl.get("no_rival"))
    sent = loop.named(system) if getattr(loop, "ONE_NAME", {}).get("on") else system
    return schema, sent, brief


PY = "/home/chunguck.kim/miniforge3/bin/python3"
PROBE = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import control
class P:
    pid = 1
    def poll(self): return 0
got, out = [], {}
control.subprocess.Popen = lambda cmd, **k: (got.append(cmd), P())[1]
for name, body in json.loads(sys.argv[2]).items():
    got.clear()
    try:
        control.start_session(body, who="test")
        out[name] = {"cmd": got[0] if got else None}
    except control.Refused as e:
        out[name] = {"refused": [e.args[0], str(e.args[1])[:200]] if len(e.args) > 1 else str(e)}
    control.STARTED.clear(); control.SESSION.clear()
print(json.dumps(out))
'''


def server(bodies):
    """control.start_session for each body, with loop.py never started (Popen replaced): {name: {"cmd": [...]} or {"refused": [code, text]}}."""
    import subprocess
    h = Path(os.environ["HOME"])
    rp = subprocess.run([PY, "-I", "-c", PROBE, str(h / "project/harness"), json.dumps(bodies)], cwd=h / "project/harness",
                        env={**os.environ, "HOME": str(h), "PYTHONDONTWRITEBYTECODE": "1"}, capture_output=True, text=True, timeout=120)
    try:
        return json.loads(rp.stdout.strip().splitlines()[-1])
    except Exception:
        print(rp.stdout[-800:], rp.stderr[-1500:])
        return {}


NO_SERVER = r'''
import runpy, sys
sys.path.insert(0, sys.argv[1])
import requests, tools
class M:
    def json(self): return {"data": [{"id": "stand-in"}]}
def no(*a, **k): raise RuntimeError("a check: nothing is sent or run")
requests.get, requests.post, tools.run_many = (lambda *a, **k: M()), no, no
sys.argv = [sys.argv[1] + "/loop.py"] + sys.argv[2:]
runpy.run_path(sys.argv[0], run_name="__main__")
'''


def start(args):
    """loop.py started with args in the scratch home (it stops at its argument checks): (return code, stderr, session folders left). The model
    server's list of models is answered by a stand-in (12-18: no model server is asked by a check); nothing can be sent or simulated."""
    import subprocess
    h = Path(os.environ["HOME"])
    before = set((h / "project/sessions").iterdir())
    rr = subprocess.run([PY, "-I", "-c", NO_SERVER, str(h / "project/harness"), *args], env={**os.environ, "HOME": str(h), "PYTHONDONTWRITEBYTECODE": "1"},
                        capture_output=True, text=True, timeout=300, cwd=h / "project/harness")
    return rr.returncode, rr.stderr, sorted(p.name for p in set((h / "project/sessions").iterdir()) - before)
