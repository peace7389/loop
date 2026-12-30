"""Before the first session of the two new briefs (the operator, 2026-12-30 ~20:40, part F: "Before the first session: each brief loads
and its default run completes"): for each brief, the harness's own loader (tools.load_brief: the file, its checks, its description filled
in), the page server's start check of the brief (control.py start_session loads it the same way; nothing else there names a brief), and
its default run made as a session's first run is made (tools.clamp with no knob, tools.options, tools.command: the brief's fixed settings and
its knobs' defaults), outside any session: into checks/briefs_check/<brief>/default/. No harness file is changed and no session is started.
The default run of long-cable-explore has every setting of long-cable-compare-3's and is compared with sessions/s212/runs/r001, file by file
(tools._comparable). Runs at nice 19, one core each.
    python3 -I check_new_briefs.py"""
import json, os, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = HERE.parent.parent
sys.path.insert(0, str(P / "harness"))
import rdma, tools  # noqa: E402

NEW = ("long-cable-explore", "long-cable-many-flows")


def main():
    out = {}
    jobs = []
    for name in NEW:
        b = tools.load_brief(name)   # raises if anything refuses it
        clean, clamps = tools.clamp({}, brief=b)
        opts = tools.options(clean, brief=b)
        d = HERE / name / "default"
        if d.exists():
            sys.exit(f"{d} exists already")
        d.mkdir(parents=True)
        cmd = tools.command(opts, d, brief=b) + ["--probe=0.001", "--probePorts=1"]   # as the harness's listening twin adds them
        t0 = time.time()
        proc = subprocess.Popen(["nice", "-n", "19"] + cmd, cwd=d, env={"LD_LIBRARY_PATH": str(rdma.LIB)}, stdout=open(d / "terminal.log", "w"), stderr=subprocess.STDOUT)
        jobs.append((name, b, opts, d, proc, t0))
        print(f"{time.strftime('%H:%M:%S')} {name}: loads (task {len(b['task'])} characters, limits {b['limits']}, traffic {opts['traffic']}); default run started (pid {proc.pid})", flush=True)
    for name, b, opts, d, proc, t0 in jobs:
        _, status, ru = os.wait4(proc.pid, 0)
        m = json.loads((d / "metrics.json").read_text()) if (d / "metrics.json").is_file() else None
        row = {"brief": name, "exit": os.waitstatus_to_exitcode(status), "wall_s": round(time.time() - t0, 1), "max_rss_mb": round(ru.ru_maxrss / 1024),
               "metrics": m, "params_differ_from_compare3_default": None}
        ref = json.loads((P / "sessions/s212/runs/r001/params.json").read_text())
        row["params_differ_from_compare3_default"] = {k: [ref.get(k), opts.get(k)] for k in set(ref) | set(opts) if ref.get(k) != opts.get(k)}
        if name == "long-cable-explore":
            refd = P / "sessions/s212/runs/r001"
            same = {f.name: tools._comparable(f, refd) == tools._comparable(d / f.name, d) for f in refd.iterdir() if f.is_file() and (d / f.name).is_file()}
            row["same_as_s212_r001"] = same
            row["files_only_in_one"] = sorted({f.name for f in refd.iterdir() if f.is_file()} ^ {f.name for f in d.iterdir() if f.is_file() and f.name != "terminal.log"})
        out[name] = row
        print(f"{time.strftime('%H:%M:%S')} {name}: default run exit {row['exit']}, {row['wall_s']} s, {row['max_rss_mb']} MB; goodput_frac "
              f"{m and m['goodput_frac']}; settings that differ from compare-3's default: {row['params_differ_from_compare3_default']}", flush=True)
        if "same_as_s212_r001" in row:
            print(f"   against sessions/s212/runs/r001: {'every file the same' if all(row['same_as_s212_r001'].values()) and not row['files_only_in_one'] else row}", flush=True)
    (HERE / "result.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
