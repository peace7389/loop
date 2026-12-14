"""Hold-out key check (autopilot, 2026-12-15): run one stored row of an answer key again with the simulator as it is now and compare
every file it writes with the stored copy (as docker/smoke.py does: tools._comparable, folder paths read as the run's folder).
    python3 key_row.py checks/keys/long-cable-length/runs/r008"""
import json, re, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path.home() / "project"
sys.path.insert(0, str(ROOT / "harness")); sys.path.insert(0, str(ROOT / "docker"))
import rdma, tools, smoke   # noqa: E402
d = ROOT / sys.argv[1]
with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as norm:
    out = Path(tmp); params = json.loads((d / "params.json").read_text())
    cmd = [f"--name={d.name}" if c.startswith("--name=") else c for c in rdma.command(params, out)]
    r = subprocess.run(cmd, cwd=out, env={"LD_LIBRARY_PATH": str(rdma.LIB)}, capture_output=True, text=True, timeout=3600)
    if r.returncode:
        sys.exit(f"exit {r.returncode}: {(r.stderr or r.stdout)[-300:]}")
    def stored(p):
        if p.name not in ("summary.json", "run_info.txt"):
            return tools._comparable(p, d)
        q = Path(norm) / p.name
        q.write_text(re.sub(r'/[^"\s]*?/' + re.escape(sys.argv[1]), lambda m: str(d), p.read_text()))
        return tools._comparable(q, d)
    names = sorted(p.name for p in d.iterdir() if p.is_file() and smoke.compared(p.name))
    missing = [n for n in names if not (out / n).is_file()]
    differ = [n for n in names if n not in missing and stored(d / n) != tools._comparable(out / n, out)]
    m0 = json.loads((d / "metrics.json").read_text()); m1 = json.loads((out / "metrics.json").read_text())
    print(f"{d.relative_to(ROOT)}: {len(names) - len(missing) - len(differ)} of {len(names)} files the same; missing {missing}; differ {differ}")
    print("goodput_frac stored", m0.get("goodput_frac"), "now", m1.get("goodput_frac"))
    for n in differ:
        print(" ", n, smoke.what_differs(stored(d / n), tools._comparable(out / n, out), n))
