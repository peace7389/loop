"""Does this build of the simulators give the stored results? Runs one stored simulation of each kind again (the RDMA network, a network
from a description, two hosts) and compares every file it writes with the stored copy, as the harness compares a run with its twin
(tools._comparable: summary.json and run_info.txt without folder paths, the run's name and wall_seconds; every other file byte for byte).
Left out: what the harness writes into a run's folder, listeners' records (probe, picture, instruments), and files the stored copy does not
have (flowmon.xml is not in git). The run's folder as recorded in a stored file (summary.json names its own folder: /home/chunguck.kim/...
on the lab machine) is read as the folder the stored copy is in now. Used by the image's build on GitHub (.github/workflows/docker.yml),
where each result is also an annotation (a job's log is shown to the repository's admins only); runs on this machine as well.

    python3 docker/smoke.py            # every case; exit 1 if one differs
"""
import json, os, re, subprocess, sys, tempfile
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


def stored_comparable(p, d, rel, tmp):
    """tools._comparable of a stored file, the folder it was written in (as the file records it) read as d, where it is now."""
    if p.name not in ("summary.json", "run_info.txt"):
        return tools._comparable(p, d)
    q = Path(tmp) / p.name
    q.write_text(re.sub(r'/[^"\s]*?/sessions/' + re.escape(rel), lambda m: str(d), p.read_text()))
    return tools._comparable(q, d)


def what_differs(a, b, name):
    """Where two comparable forms of a file differ: the first keys of a JSON file, else the first line, each stored -> now."""
    if name.endswith(".json"):
        try:
            x, y = json.loads(a), json.loads(b)
            flat = lambda o, k="": {k2: v2 for kk, vv in o.items() for k2, v2 in flat(vv, f"{k}{kk}.").items()} if isinstance(o, dict) else {k[:-1]: o}
            fx, fy = flat(x), flat(y)
            keys = [k for k in sorted(set(fx) | set(fy)) if fx.get(k) != fy.get(k)]
            return f"{len(keys)} values differ, e.g. " + "; ".join(f"{k}: {fx.get(k)} -> {fy.get(k)}" for k in keys[:3])
        except Exception:
            pass
    la = (a.decode(errors="replace") if isinstance(a, bytes) else a).splitlines()
    lb = (b.decode(errors="replace") if isinstance(b, bytes) else b).splitlines()
    n = sum(1 for u, v in zip(la, lb) if u != v) + abs(len(la) - len(lb))
    i = next((i for i, (u, v) in enumerate(zip(la, lb)) if u != v), min(len(la), len(lb)))
    return f"{n} of {len(la)} lines differ, first line {i + 1}: {la[i][:120] if i < len(la) else '(none)'} -> {lb[i][:120] if i < len(lb) else '(none)'}"


def compared(name):
    return name not in tools.HARNESS_WRITES and not tools._listener_record(name) and not name.startswith("_")


def check(kind, rel):
    d = ROOT / "sessions" / rel
    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as norm:
        out = Path(tmp)
        cmd, env = command(kind, d, out)
        r = subprocess.run(cmd, cwd=out, env=env, capture_output=True, text=True, timeout=1800)
        if r.returncode != 0:
            return False, f"exit {r.returncode}: {(r.stderr or r.stdout)[-300:]}"
        stored = sorted(p.name for p in d.iterdir() if p.is_file() and compared(p.name))
        missing = [n for n in stored if not (out / n).is_file()]
        forms = {n: (stored_comparable(d / n, d, rel, norm), tools._comparable(out / n, out)) for n in stored if n not in missing}
        differ = [n for n, (a, b) in forms.items() if a != b]
        extra = sorted(p.name for p in out.iterdir() if p.is_file() and compared(p.name) and p.name not in stored)
        ok = bool(stored) and not missing and not differ
        said = f"{len(stored) - len(missing) - len(differ)} of {len(stored)} files the same"
        said += f"; missing {missing}" if missing else ""
        said += "".join(f"; {n} differs ({what_differs(*forms[n], n)})" for n in differ)
        said += f"; not in the stored copy, not compared: {extra}" if extra else ""
        return ok, said


if __name__ == "__main__":
    failed = 0
    for kind, rel in CASES:
        ok, said = check(kind, rel)
        failed += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {kind:9s} {rel}: {said}", flush=True)
        if os.environ.get("GITHUB_ACTIONS"):   # an annotation is public; the job's log is not
            print(f"::{'notice' if ok else 'error'} title={'PASS' if ok else 'FAIL'} {kind} {rel}::{said[:900]}", flush=True)
    sys.exit(1 if failed else 0)
