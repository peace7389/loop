"""The trim (--trim; item (f) of the four-principles review, 2026-12-13): checks before any session.
    python3 -I test_trim.py SCRATCH_DIR
T1  off: every cut's text stands once in the instructions of the next session (long-cable-compare-3, every switch of the session on), unchanged
T2  on: each cut made once, and nothing else changes; the sentence on when an idea fails is corrected only with --test-look on; the count
    (within 10,500); the list of what is cut
T3  start and server: --trim on outside the arm supervised without rivals refused, no folder left; session.json's flags get trim; the server
    sends --trim on, refuses it outside that arm or as a non-boolean, never for a continued session"""
import json, os, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREE = HERE.parent.parent
REAL = Path("/home/chunguck.kim/project")
PY = "/home/chunguck.kim/miniforge3/bin/python3"
SCR = Path(sys.argv[1]).resolve()
assert "scratch" in str(SCR) or "scr_" in str(SCR)
shutil.rmtree(SCR, ignore_errors=True)
SCR.mkdir(parents=True)
FAILED = []
sys.argv = sys.argv[:1]
H = TREE / "harness"
sys.path.insert(0, str(H))
import loop, tools, rdma, records  # noqa: E402


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:70])


def instr(trim, test_look=True):
    loop.COMP["on"], loop.COMP["rival"] = True, False
    loop.IDEAS["on"] = loop.LOOK_FOR["on"] = loop.SHOWN["on"] = loop.CLOSE_BY_IDEA["on"] = loop.RUN_START["on"] = loop.FINDINGS_ALL["on"] = True
    loop.TEST_LOOK["on"], loop.TRIM["on"] = test_look, trim
    brief = {**tools.load_brief("long-cable-compare-3"), **tools.MANIFEST}
    brief["outputs"] = rdma.outputs(brief); brief["tools"] = rdma.tools_told(brief["tools"])
    schema = loop.answer_format(json.loads((H / "schema.json").read_text()), brief)
    records.ON["on"] = True
    brief["tools"] = rdma.records_told(brief["tools"])
    try:
        return loop.built_texts(schema, (H / "prompt.txt").read_text(), brief, "supervised", True, False, rival=False)[1]
    finally:
        for k in ("IDEAS", "LOOK_FOR", "SHOWN", "CLOSE_BY_IDEA", "RUN_START", "FINDINGS_ALL", "TEST_LOOK", "TRIM"):
            getattr(loop, k)["on"] = False
        records.ON["on"] = False


print("T1  OFF")
off, off_nl = instr(False), instr(False, test_look=False)
say(all(off.count(o) == 1 for o, n in loop.TRIM_CUTS + [loop.TRIM_LOOK]), f"every cut's text stands once in the instructions ({len(off):,} characters)")
print("T2  ON")
on, on_nl = instr(True), instr(True, test_look=False)
redo = off
for o, n in loop.TRIM_CUTS + [loop.TRIM_LOOK]:
    redo = redo.replace(o, n)
redo_nl = off_nl
for o, n in loop.TRIM_CUTS:
    redo_nl = redo_nl.replace(o, n)
say(on == redo and on_nl == redo_nl and loop.TRIM_LOOK[1] in on and loop.TRIM_LOOK[0] in on_nl, "each cut made once and nothing else; the sentence on failing ideas corrected only with --test-look on")
say(len(on) <= 10500, f"{len(off):,} -> {len(on):,} characters ({len(on) - len(off):+,}); within 10,500 so far")
print("     what is cut (old -> new):")
for o, n in loop.TRIM_CUTS + [loop.TRIM_LOOK]:
    print(f"       - {o!r}\n         -> {n!r}")

print("T3  START AND SERVER")
h = SCR / "start"
(h / "project/sessions").mkdir(parents=True)
(h / "project/checks/sessions").mkdir(parents=True)
shutil.copytree(H, h / "project/harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
shutil.copytree(REAL / "briefs", h / "project/briefs")
os.symlink(REAL / "ns-3.49", h / "project/ns-3.49")
env = {**os.environ, "HOME": str(h), "PYTHONDONTWRITEBYTECODE": "1"}
for name, args in (("the arm hypotheses", ["--arm", "hypotheses"]), ("with rivals", ["--arm", "supervised", "--no-rival", "off"])):
    r = subprocess.run([PY, str(h / "project/harness/loop.py"), "--brief", "long-cable-compare-3", *args, "--trim", "on", "--budget", "1"], env=env, capture_output=True, text=True,
                       timeout=300, cwd=h / "project/harness")
    say(r.returncode != 0 and "--trim on is for the arm supervised with --no-rival on" in r.stderr and not any((h / "project/sessions").iterdir()), f"--trim on in {name}: refused, no folder left")
src = (H / "loop.py").read_text()
flags_line = next(l for l in src.splitlines() if '"flags": {"budget": a.budget' in l)
say('**({"trim": True} if TRIM["on"] else {})' in flags_line and 'TRIM["on"] = trim_on' in src, "session.json's flags get trim; a continued session keeps its own")
probe = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import control
class P:
    pid = 1
    def poll(self): return 0
got = []
control.subprocess.Popen = lambda cmd, **k: (got.append(cmd), P())[1]
out = {}
base = {"brief": "long-cable-compare-3", "arm": "supervised", "no_rival": True, "ideas": True}
for name, body in (("on", {**base, "trim": True}), ("left out", base), ("with rivals", {**base, "no_rival": False, "trim": True}), ("not a boolean", {**base, "trim": "on"}),
                   ("continued", {**base, "trim": True, "session": "s084"})):
    got.clear()
    try:
        control.start_session(body, who="test")
        out[name] = {"cmd": got[0] if got else None}
    except control.Refused as e:
        out[name] = {"refused": [e.args[0], str(e.args[1])[:160]] if len(e.args) > 1 else str(e)}
    control.STARTED.clear(); control.SESSION.clear()
print(json.dumps(out))
'''
h5 = SCR / "server"
(h5 / "project/sessions").mkdir(parents=True)
(h5 / "project/checks/sessions").mkdir(parents=True)
shutil.copytree(H, h5 / "project/harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
shutil.copytree(REAL / "briefs", h5 / "project/briefs")
shutil.copytree(REAL / "sessions/s084", h5 / "project/sessions/s084", ignore=shutil.ignore_patterns("runs"))
r = subprocess.run([PY, "-I", "-c", probe, str(h5 / "project/harness")], cwd=h5 / "project/harness", env={**os.environ, "HOME": str(h5), "PYTHONDONTWRITEBYTECODE": "1"},
                   capture_output=True, text=True, timeout=120)
try:
    o = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    print(r.stdout[-1500:], r.stderr[-2500:])
    o = {}
cmd = lambda k: " ".join((o.get(k) or {}).get("cmd") or [])
ref = lambda k: (o.get(k) or {}).get("refused", [None])[0]
say("--trim on" in cmd("on") and "--trim" not in cmd("left out") and ref("with rivals") == 400 and ref("not a boolean") == 400 and (o.get("continued") or {}).get("cmd")
    and "--trim" not in cmd("continued"), "the server: on sends --trim on; left out nothing; with rivals or \"on\" refused; a continued session never gets it")

print(f"\n{'PASS' if not FAILED else 'FAIL: ' + '; '.join(FAILED)}")
sys.exit(1 if FAILED else 0)
