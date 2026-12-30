"""/api/status before and after build 2 (the operator, 2026-12-30 ~23:45: "Yes, if every field /api/status gives today stays exactly as it is
(additions only)"). One scratch project, $HOME/project of a scratch home (this tree's harness, viewer and briefs; sessions s212 and s213 of this tree; an empty checks folder),
served on one scratch port by three page servers in turn, so that the state is the same:
  main    harness/control.py of origin/main
  two/1   this branch's, with MAX_LOOPS set back to 1: its answer must be main's, byte for byte, with only "most_at_once": 1 added at the end
  two     this branch's as it is (MAX_LOOPS 2): main's fields with only one value changed, one_at_a_time true -> false (it is MAX_LOOPS == 1),
          and "most_at_once": 2 added at the end
    python3 -I check_status_fields.py [PORT]   (default 8614)"""
import json, os, shutil, signal, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREE = HERE.parents[1]
PORT = int((sys.argv[1:] or ["8614"])[0])
FAILED = []


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:80])


def answer(sp, source):
    (sp / "harness/control.py").write_text(source)
    p = subprocess.Popen([sys.executable, str(sp / "harness/control.py"), "--port", str(PORT)], cwd=sp, env={**os.environ, "HOME": str(sp.parent)},
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        for _ in range(120):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/status", timeout=10) as r:
                    return r.read()
            except OSError:
                time.sleep(0.5)
        raise SystemExit(f"no answer on port {PORT}")
    finally:
        os.killpg(p.pid, signal.SIGTERM)
        p.wait()


def main():
    main_src = subprocess.run(["git", "show", "origin/main:harness/control.py"], cwd=TREE, capture_output=True, text=True, check=True).stdout
    two_src = (TREE / "harness/control.py").read_text()
    line = next(l for l in two_src.splitlines() if l.startswith("MAX_LOOPS = "))
    one_src = two_src.replace(line, "MAX_LOOPS = 1", 1)
    with tempfile.TemporaryDirectory(prefix="status_fields_") as t:
        sp = Path(t) / "home/project"   # the page server reads $HOME/project (as ev_all.sh lays out its copy)
        for d in ("harness", "viewer", "briefs"):
            shutil.copytree(TREE / d, sp / d, ignore=shutil.ignore_patterns("__pycache__"))
        for s in ("s212", "s213"):
            shutil.copytree(TREE / "sessions" / s, sp / "sessions" / s, ignore=shutil.ignore_patterns("drafts.jsonl"))
        (sp / "checks").mkdir()
        got = {k: answer(sp, src) for k, src in (("main", main_src), ("two/1", one_src), ("two", two_src), ("main again", main_src))}
    m = got["main"]
    say(m == got["main again"], f"main's answer is the same twice ({len(m):,} bytes): the comparison is fair")
    say(got["two/1"] == m[:-1] + b', "most_at_once": 1}', "with MAX_LOOPS 1, the branch's answer is main's byte for byte, plus \"most_at_once\": 1 at the end")
    a, b = json.loads(m), json.loads(got["two"])
    changed = sorted(k for k in a if json.dumps(a[k]) != json.dumps(b.get(k)))
    say(list(b)[:len(a)] == list(a) and list(b)[len(a):] == ["most_at_once"] and b["most_at_once"] == 2,
        f"as it is (MAX_LOOPS 2): main's {len(a)} fields in main's order, then most_at_once 2")
    say(changed == ["one_at_a_time"] and a["one_at_a_time"] is True and b["one_at_a_time"] is False,
        f"as it is: the only field whose value changes is one_at_a_time, true -> false (changed: {changed})")
    print("RESULT:", "PASS" if not FAILED else f"FAIL {FAILED}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
