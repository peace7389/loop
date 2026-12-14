"""Does this build of the simulators give the stored results? Runs one stored simulation of each kind again (the RDMA network, a network
from a description, two hosts) and compares every file it writes with the stored copy, as the harness compares a run with its twin
(tools._comparable: summary.json and run_info.txt without folder paths, the run's name and wall_seconds; every other file byte for byte).
Left out: what the harness writes into a run's folder, listeners' records (probe, picture, instruments), and files the stored copy does not
have (flowmon.xml is not in git). Used by the image's build on GitHub (.github/workflows/docker.yml); runs on this machine as well.

    python3 docker/smoke.py            # every case; exit 1 if one differs
"""
import json, os, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path.home() / "project"
sys.path.insert(0, str(ROOT / "harness"))
import rdma, tools   # noqa: E402

CASES = [   # (kind, stored run): short runs, each made by the program as it is now
    ("rdma", "s088/runs/r009"),       # long-cable-compare-3, 2026-12-14 (simulator c601985)
    ("net", "s068/runs/r001"),        # 4_hosts, 2026-11-29
    ("two-hosts", "s046/runs/r001"),  # trap-2, 2026-11-18
]


def command(kind, d, out):
    params = json.loads((d / "params.json").read_text())
    if kind == "rdma":   # the simulation's own command, its name included (as the probe runs it again: tools.py)
        cmd = [f"--name={d.name}" if c.startswith("--name=") else c for c in rdma.command(params, out)]
        return cmd, {"LD_LIBRARY_PATH": str(rdma.LIB)}
    env = {"LD_LIBRARY_PATH": str(tools.NS3 / "build/lib"), "TWOHOSTS_SCHED": "share"}
    if kind == "net":
        return [str(tools.NET_BIN), f"--net={d / 'network.txt'}", f"--out={out}"], env
    return [str(tools.BIN)] + [f"--{k}={v}" for k, v in params.items()] + [f"--out={out}"], env


def compared(name):
    return name not in tools.HARNESS_WRITES and not tools._listener_record(name) and not name.startswith("_")


def check(kind, rel):
    d = ROOT / "sessions" / rel
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        cmd, env = command(kind, d, out)
        r = subprocess.run(cmd, cwd=out, env=env, capture_output=True, text=True, timeout=1800)
        if r.returncode != 0:
            return False, f"exit {r.returncode}: {(r.stderr or r.stdout)[-300:]}"
        stored = sorted(p.name for p in d.iterdir() if p.is_file() and compared(p.name))
        missing = [n for n in stored if not (out / n).is_file()]
        differ = [n for n in stored if n not in missing and tools._comparable(d / n, d) != tools._comparable(out / n, out)]
        extra = sorted(p.name for p in out.iterdir() if p.is_file() and compared(p.name) and p.name not in stored)
        ok = bool(stored) and not missing and not differ
        said = f"{len(stored) - len(missing) - len(differ)} of {len(stored)} files the same"
        said += f"; missing {missing}" if missing else ""
        said += f"; different {differ}" if differ else ""
        said += f"; not in the stored copy, not compared: {extra}" if extra else ""
        return ok, said


if __name__ == "__main__":
    failed = 0
    for kind, rel in CASES:
        ok, said = check(kind, rel)
        failed += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {kind:9s} {rel}: {said}", flush=True)
    sys.exit(1 if failed else 0)
