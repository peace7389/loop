"""Stage 1 (2026-12-12): the check that nothing changed compares every file a run writes (tools.same_files). On copies of stored run folders, in a
scratch folder; no simulation is run.
  plain    the same folder copied twice: same
  paths    the second's summary.json and run_info.txt with its own folder in every path, another name and wall_seconds: same
  flows    one byte of flows.csv changed: not same          ports  a line of ports.csv dropped: not same
  missing  goodput.csv taken away: not same                  extra  a file the first has not: not same
  records  probe.csv, probe.json, picture_probe.* and params.json differ or are missing: still same (the listener's records, the harness's file)
    python3 -I same_files_check.py SCRATCH_DIR HARNESS_DIR RUN_DIR [RUN_DIR ...]"""
import json, shutil, sys
from pathlib import Path
S, H = Path(sys.argv[1]), Path(sys.argv[2])
assert "scratch" in str(S)
sys.path.insert(0, str(H))
import tools
bad = []
def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}")
    if not ok:
        bad.append(text)
for src in map(Path, sys.argv[3:]):
    tag = f"{src.parent.parent.name}/{src.name}"
    def pair():
        a, b = S / "a" / src.name, S / "b" / src.name / "_listen"
        shutil.rmtree(S / "a", ignore_errors=True); shutil.rmtree(S / "b", ignore_errors=True)
        shutil.copytree(src, a); shutil.copytree(src, b)
        return a, b
    a, b = pair()
    say(tools.same_files(a, b), f"{tag} plain: the same files are the same")
    s = json.loads((b / "summary.json").read_text())
    s["name"], s["wall_seconds"] = "other", 1.0
    for k in ("topology", "flows", "out"):
        if isinstance(s["settings"].get(k), str):
            s["settings"][k] = s["settings"][k].replace(str(src), str(b))
    s["settings"]["name"] = "other"
    for k in ("topology", "flows_file"):
        if isinstance(s.get(k), str):
            s[k] = s[k].replace(str(src), str(b))
    (b / "summary.json").write_text(json.dumps(s))
    (a / "summary.json").write_text(json.dumps({**json.loads((a / "summary.json").read_text())}).replace(str(src), str(a)))
    ri = (b / "run_info.txt").read_text().replace("wall_seconds ", "wall_seconds 9") ; (b / "run_info.txt").write_text(ri)
    say(tools.same_files(a, b), f"{tag} paths: own folder in the paths, another name and wall_seconds: still the same")
    a, b = pair(); p = b / "flows.csv"; t = bytearray(p.read_bytes()); t[-2] = ord("7") if t[-2] != ord("7") else ord("8"); p.write_bytes(bytes(t))
    say(not tools.same_files(a, b), f"{tag} flows: one byte of flows.csv changed: not the same")
    a, b = pair(); p = b / "ports.csv"; p.write_text("\n".join(p.read_text().splitlines()[:-1]) + "\n")
    say(not tools.same_files(a, b), f"{tag} ports: a line of ports.csv dropped: not the same")
    a, b = pair(); (b / "goodput.csv").unlink()
    say(not tools.same_files(a, b), f"{tag} missing: goodput.csv taken away: not the same")
    a, b = pair(); (b / "extra.txt").write_text("x")
    say(not tools.same_files(a, b), f"{tag} extra: a file the plain run did not write: not the same")
    a, b = pair()
    for f in ("probe.csv", "probe.json", "picture_probe.csv", "picture_probe.json", "params.json"):
        (b / f).unlink(missing_ok=True)
    (b / "probe.csv").write_text("t,x\n0.001,1\n")
    say(tools.same_files(a, b), f"{tag} records: the listener's records and params.json differ: still the same")
print("RESULT: " + ("PASS" if not bad else f"FAIL ({len(bad)})"))
