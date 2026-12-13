"""B (plans/2026-12-12-measurement-design.md, section 4): the program with --probePorts is the program as it was, wherever it is not asked for
the ports. For each stored run folder named: the new program run again from its params.json
  P1 plain:                 every file as stored (tools.same_files: summary.json and run_info.txt without paths, name, wall_seconds)
  P2 --probe=0.001:         every file as stored, and probe.csv byte for byte the stored 1 ms probe (picture_probe.csv), where the run has one
  P3 --probe=0.001 --probePorts=1: every file as stored, probe.csv's columns before the ports' byte for byte P2's, and the ports' columns
                            against the probe's own sums by kind of port (records_checks.py does that part)
No model. Each run takes about 4 minutes; all run side by side.
    python3 -I program_proof.py NEW_BIN OUT_DIR RUN_DIR [RUN_DIR ...]"""
import json, subprocess, sys, shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

HARNESS = Path(__file__).resolve().parents[2] / "harness"
sys.path.insert(0, str(HARNESS))
import rdma, tools  # noqa: E402

BIN, OUT, RUNS = Path(sys.argv[1]), Path(sys.argv[2]), [Path(a) for a in sys.argv[3:]]
rdma.BIN = BIN


def one(run, mode):
    params = json.loads((run / "params.json").read_text())
    out = OUT / f"{run.parent.parent.name}_{run.name}_{mode}"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    cmd = [f"--name={run.name}" if c.startswith("--name=") else c for c in rdma.command(params, out)]
    cmd += {"P1": [], "P2": ["--probe=0.001"], "P3": ["--probe=0.001", "--probePorts=1"]}[mode]
    r = subprocess.run(cmd, cwd=out, env={"LD_LIBRARY_PATH": str(rdma.LIB)}, capture_output=True, text=True, timeout=3600)
    return run, mode, out, r.returncode, (r.stderr or "")[-300:]


jobs = [(r, m) for r in RUNS for m in ("P1", "P2", "P3")]
with ThreadPoolExecutor(len(jobs)) as ex:
    res = list(ex.map(lambda j: one(*j), jobs))
bad = []
got = {(r, m): (o, rc, err) for r, m, o, rc, err in res}
for run in RUNS:
    tag = f"{run.parent.parent.name}/{run.name}"
    for m in ("P1", "P2", "P3"):
        o, rc, err = got[(run, m)]
        ok = rc == 0 and tools.same_files(run, o)
        print(f"  {tag} {m}: {'every file as stored' if ok else 'DIFFERS ' + str(rc) + ' ' + err[-120:]}", flush=True)
        if not ok:
            bad.append(f"{tag} {m}")
    pp, p2, p3 = run / "picture_probe.csv", got[(run, "P2")][0] / "probe.csv", got[(run, "P3")][0] / "probe.csv"
    if pp.is_file() and p2.is_file():
        same = pp.read_bytes() == p2.read_bytes()
        print(f"  {tag} P2 probe.csv {'byte for byte' if same else 'DIFFERS from'} the stored 1 ms probe (picture_probe.csv)")
        if not same:
            bad.append(f"{tag} P2 probe")
    if p2.is_file() and p3.is_file():
        a, b = p2.read_text().splitlines(), p3.read_text().splitlines()
        n = len(a[0].split(","))
        same = len(a) == len(b) and all(",".join(y.split(",")[:n]) == x for x, y in zip(a, b))
        print(f"  {tag} P3 probe.csv: {len(b[0].split(',')) - n} more columns; the {n} before them {'byte for byte P2' if same else 'DIFFER from P2'}")
        if not same:
            bad.append(f"{tag} P3 columns")
print("PASS" if not bad else f"FAIL: {bad}")
sys.exit(1 if bad else 0)
