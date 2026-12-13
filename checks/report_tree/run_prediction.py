"""The predicted case of a finished session's new final report (--report-tree), run once by the operator (2026-12-13, the operator: "After the
session, run the predicted case once and put the result beside the prediction"). The case: the recommendation's knobs with the prediction's
values over them, on the brief's fixed settings (fixed settings the report would change stand beside the recommendation, never in it); one
simulation, started as the session started its own, into checks/confirm/<sid>/prediction/. The result goes to checks/confirm/<sid>.prediction.json,
which the page shows beside the prediction. Operator only: no agent is shown it.
    python3 -I run_prediction.py SID [--dry] [--root DIR]      (--dry: the settings and the command, nothing run; --root: another project tree)"""
import json, subprocess, sys, time
from pathlib import Path

ROOT = Path(sys.argv[sys.argv.index("--root") + 1]).resolve() if "--root" in sys.argv else Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness"))
import rdma, tools  # noqa: E402

sid, dry = sys.argv[1], "--dry" in sys.argv
S = ROOT / "sessions" / sid
meta, rep = json.loads((S / "session.json").read_text()), json.loads((S / "report.json").read_text())
p = rep.get("prediction") or {}
assert rep.get("tree") and isinstance(p.get("params"), dict) and p.get("output"), f"{sid}: its report has no prediction (not a new final report)"
brief = tools.load_brief(meta["brief"])
assert tools.is_rdma(brief), "an RDMA brief only"
tools.BRIEF = brief
rec = {k: v for k, v in (rep.get("recommendation") or {}).items() if k in brief["knobs"]}
clean, clamps = tools.clamp({**rec, **p["params"]})
out = ROOT / "checks/confirm" / sid / "prediction"
out.mkdir(parents=True, exist_ok=True)
cmd = tools.command(tools.options(clean), out)
sim = subprocess.run(["git", "-C", str(rdma.HOME), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
print(json.dumps({"session": sid, "knobs": clean, "clamped": clamps, "beside the recommendation (not run)": rep.get("beyond_brief") or [], "simulator": sim}, ensure_ascii=False))
if dry:
    print(" ".join(cmd))
    sys.exit(0)
t0 = time.time()
r = subprocess.run(cmd, cwd=out, env={"LD_LIBRARY_PATH": str(rdma.LIB)}, capture_output=True, text=True, timeout=rdma.RUN_TIMEOUT)
assert r.returncode == 0 and (out / "metrics.json").is_file(), f"the simulation failed (exit {r.returncode}): {(r.stdout + r.stderr)[-800:]}"
m = json.loads((out / "metrics.json").read_text())
v = tools.shown(m).get(p["output"], m.get(p["output"]))
res = {"session": sid, "params": clean, "clamped": clamps, "output": p["output"], "predicted": p.get("value"), "value": v,
       "run": f"one simulation after the session, {time.strftime('%m-%d %H:%M')}, simulator {sim}, {round(time.time() - t0)} s",
       "folder": f"checks/confirm/{sid}/prediction"}
(ROOT / "checks/confirm" / f"{sid}.prediction.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
print(json.dumps(res, ensure_ascii=False))
