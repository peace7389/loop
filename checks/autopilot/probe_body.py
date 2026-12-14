"""The command control.start_session would run for the body, in a scratch home (the launch replaced: nothing starts), against s089's."""
import json, os, shutil, subprocess, sys
from pathlib import Path
S = Path("/tmp/claude-406613322/s/346025077507/scratchpad"); h = S / "scr_probe/home"
shutil.rmtree(S / "scr_probe", ignore_errors=True); (h / "project/sessions").mkdir(parents=True); (h / "project/checks/sessions").mkdir(parents=True)
shutil.copytree("/home/chunguck.kim/project/harness", h / "project/harness", ignore=shutil.ignore_patterns("__pycache__"))
shutil.copytree("/home/chunguck.kim/project/briefs", h / "project/briefs")
probe = r'''
import json, sys
sys.path.insert(0, sys.argv[1]); import control
class P:
    pid = 1
    def poll(self): return 0
got = []
control.subprocess.Popen = lambda cmd, **k: (got.append(cmd), P())[1]
control.start_session(json.loads(open(sys.argv[2]).read()), who="probe")
print(json.dumps(got[0]))
'''
r = subprocess.run(["/home/chunguck.kim/miniforge3/bin/python3", "-I", "-c", probe, str(h / "project/harness"), str(Path(sys.argv[1]))],
                   env={**os.environ, "HOME": str(h)}, capture_output=True, text=True, cwd=h / "project/harness", timeout=120)
cmd = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else None
if not cmd:
    print(r.stdout[-500:], r.stderr[-1500:]); sys.exit(1)
args = cmd[cmd.index(next(c for c in cmd if c.endswith("loop.py"))) + 1:]
pairs = lambda a: {a[i]: (a[i + 1] if i + 1 < len(a) and not a[i + 1].startswith("--") else True) for i in range(len(a)) if a[i].startswith("--")}
mine = pairs(args)
old = pairs(open("/home/chunguck.kim/project/checks/sessions/s089.log").readline().split("loop.py ", 1)[1].split())
mine.pop("--session", None); old.pop("--session", None)
print("only in the new command:", {k: v for k, v in mine.items() if k not in old})
print("only in s088's:", {k: v for k, v in old.items() if k not in mine})
print("different values:", {k: (old[k], mine[k]) for k in mine if k in old and old[k] != mine[k]})
# then run that command in the scratch home with the model address pointed at a closed port: does loop.py accept the arguments?
lp = h / "project/harness/loop.py"; src = lp.read_text().replace('"http://127.0.0.1:18000/v1"', '"http://127.0.0.1:9/v1"', 1)
src = src.replace('model = requests.get(API + "/models", timeout=30).json()["data"][0]["id"]', 'model = "Qwen/Qwen3.8-Flash-Next-FP8"', 1); lp.write_text(src)
cmd[cmd.index(next(c for c in cmd if c.endswith("loop.py")))] = str(lp)
import signal
pr = subprocess.Popen(cmd, env={**os.environ, "HOME": str(h)}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=h / "project", start_new_session=True)
try:
    out, err = pr.communicate(timeout=90)
    print("loop.py exit", pr.returncode, "|", (err or out)[-700:])
except subprocess.TimeoutExpired:
    print("loop.py still running after 90 s (arguments accepted)")
finally:
    try:
        os.killpg(pr.pid, signal.SIGKILL)   # the loop and any simulation it started (2026-12-15: a stray one was left once)
    except ProcessLookupError:
        pass
print("scratch log:", [l[:200] for l in (open(next((h / "project/checks/sessions").glob("*.log"))).read().splitlines()[:6] if list((h / "project/checks/sessions").glob("*.log")) else [])])
