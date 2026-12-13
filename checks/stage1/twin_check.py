"""Stage 1 of the measurement design (plans/2026-12-12-measurement-design.md, section 10), on the real program with a tiny RDMA brief (test_picture's:
2 spines, 2 leaves, 2 servers each, 100 ms, a simulation in about 2 s). The harness's own tools; every program it starts is counted.
  T1 twin    run_many with the probe: every simulation is run twice at once, plainly into runs/<id>/ and with the probe into runs/<id>/_listen/;
             each result says probe_same true; runs/<id>/ keeps probe.csv and probe.json; no _listen folder is left
  T2 result  the same settings run without any probe write the same files (same_files): the kept files are a plain run's
  T3 control a listening run that changes the result (one of its settings altered on the way): probe_same false, no probe record kept, the
             run's files are still the plain run's (the same as T1's)
  T4 reuse   after a picture (loop.picture_of: picture_probe.csv and picture_probe.json kept), probe at the picture's step runs no program; the
             record becomes probe.csv with its probe.json; probes.jsonl says where it came from; the answer is the one the harness of main gives
             (main runs the simulation again for it); a coarser step runs again, as main does, with main's answer (2026-12-13)
  T5 finer   probe at 10 us runs the simulation once more, and keeps that record
  T6 control probe() on a run again with a result that differs (a setting altered on the way): refused, the kept record left as it was
    python3 -I twin_check.py SCRATCH_DIR NEW_HARNESS OLD_HARNESS"""
import json, os, shutil, subprocess, sys, types
from pathlib import Path

REAL = Path("/home/chunguck.kim/project")
SCR, NEW, OLD = (Path(a).resolve() for a in sys.argv[1:4])
assert "scratch" in str(SCR), "SCRATCH_DIR must be a scratch folder"
shutil.rmtree(SCR, ignore_errors=True)


def home(name, harness):
    P = SCR / name / "project"
    (P / "sessions").mkdir(parents=True)
    shutil.copytree(harness, P / "harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
    shutil.copytree(harness.parent / "briefs", P / "briefs")
    os.symlink(REAL / "ns-3.49", P / "ns-3.49")
    return P


P = home("new", NEW)
POLD = home("old", OLD)
lc = json.loads((P / "briefs/long-cable-compare-3.json").read_text())
system = {**lc["system"], "crossSiteKm": 200, "ccMode": "dcqcn"}
system.update(spines=2, leaves=2, hostsPerLeaf=2, leafSites="AB", spineSites="AB", hostGbps=2, fabricGbps=2, simTimeMs=100, measureFromMs=20, startSpreadUs=2000)
knobs = {"routing": {"choices": ["adaptive", "ecmp"], "default": "adaptive", "meaning": "adaptive: each packet takes the uplink with the fewest bytes queued; ecmp: every packet of a flow takes the same uplink"},
         "rtxMode": {"choices": ["go_back_n", "selective_repeat"], "default": "selective_repeat", "meaning": "what the sender resends after a gap"}}
system.pop("rtxMode")
tiny = {"id": "rdma-pic-tiny", "program": "rdma", "description": lc["description"], "system": system, "knobs": knobs,
        "goal": {"kind": "given", "target": {"measure": "goodput_frac", "direction": "max"}, "conditions": []}, "limits": {"simulations": 30, "simulations_per_experiment": 3}}
for p in (P, POLD):
    (p / "briefs/rdma-pic-tiny.json").write_text(json.dumps(tiny, indent=1) + "\n")
os.environ["HOME"] = str(SCR / "new")
sys.path.insert(0, str(P / "harness"))
import loop, picture, tools  # noqa: E402

FAILED = []


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:70])


real = subprocess
started = []
ALTER = {"on": False}   # T3, T6: the run with the probe gets another start spread, which changes its result


def altered(cmd):
    if ALTER["on"] and any(c.startswith("--probe=") for c in cmd):
        return [("--startSpreadUs=1000" if c.startswith("--startSpreadUs=") else c) for c in cmd]
    return cmd


def popen(cmd, **k):
    started.append(list(cmd))
    return real.Popen(altered(cmd), **k)


def run(cmd, **k):
    started.append(list(cmd))
    return real.run(altered(cmd), **k)


tools.subprocess = types.SimpleNamespace(Popen=popen, run=run, PIPE=real.PIPE, STDOUT=real.STDOUT, DEVNULL=real.DEVNULL, TimeoutExpired=real.TimeoutExpired)
tools.open_session("t1", "rdma-pic-tiny")
R = tools._runs()
KN = [{"routing": "adaptive", "rtxMode": "selective_repeat"}, {"routing": "ecmp", "rtxMode": "selective_repeat"}, {"routing": "ecmp", "rtxMode": "go_back_n"}]
out_of = lambda c: next(x[6:] for x in c if x.startswith("--out="))
probe_of = lambda c: next((x[8:] for x in c if x.startswith("--probe=")), None)

print("T1 A TWIN FOR EVERY LISTENED SIMULATION")
started.clear()
res = tools.run_many(KN, probe=picture.PROBE_S)
ids = [r["id"] for r in res]
plain = sorted(out_of(c) for c in started if probe_of(c) is None)
listened = sorted(out_of(c) for c in started if probe_of(c) == str(picture.PROBE_S))
say(len(started) == 6 and plain == sorted(str(R / i) for i in ids) and listened == sorted(str(R / i / "_listen") for i in ids),
    f"3 simulations started 6 programs: 3 plain into runs/<id>/, 3 with the probe at {picture.PROBE_S} s into runs/<id>/_listen/ ({len(started)} started)")
say(all(r.get("probe_same") is True and "error" not in r for r in res), f"each result says probe_same true: {[r.get('probe_same') for r in res]}")
say(all((R / i / "probe.csv").is_file() and (R / i / "probe.json").is_file() and not (R / i / "_listen").exists() for i in ids),
    "each run keeps probe.csv and probe.json, and no _listen folder is left")

print("T2 THE KEPT FILES ARE A PLAIN RUN'S")
started.clear()
res2 = tools.run_many(KN)
say(len(started) == 3 and all(probe_of(c) is None for c in started) and all(tools.same_files(R / a["id"], R / b["id"]) for a, b in zip(res, res2)),
    f"the same settings run without any probe ({[r['id'] for r in res2]}) wrote the same files as {ids} (every file; paths, name and wall_seconds aside)")

print("T3 A LISTENER THAT CHANGES THE RESULT")
started.clear()
ALTER["on"] = True
res3 = tools.run_many(KN[:1], probe=picture.PROBE_S)
ALTER["on"] = False
i3 = res3[0]["id"]
say(len(started) == 2 and res3[0].get("probe_same") is False and not any((R / i3 / f).exists() for f in ("probe.csv", "probe.json", "_listen")),
    f"probe_same false ({res3[0].get('probe_same')}), no probe record kept, no _listen folder left")
say(tools.same_files(R / ids[0], R / i3) and res3[0]["metrics"] == res[0]["metrics"], f"{i3}'s files and measures are the plain run's (the same as {ids[0]}'s)")

print("T4 A PROBE AT THE PICTURE'S STEP RUNS NOTHING")
r2 = res[1]
before = (R / r2["id"] / "probe.csv").read_bytes()
pic = loop.picture_of(r2, own=False)
d2 = R / r2["id"]
say(isinstance(pic, dict) and "unread" not in pic and (d2 / picture.FILE).is_file() and (d2 / picture.FILE_JSON).is_file() and not (d2 / "probe.csv").exists() and not (d2 / "probe.json").exists(),
    f"after the picture: {picture.FILE} and {picture.FILE_JSON} kept, no probe.csv or probe.json for the researcher's tools")
pjson = (d2 / picture.FILE_JSON).read_bytes()
shutil.copytree(P / "sessions/t1", POLD / "sessions/t1")   # the same session, for main's harness
started.clear()
said = tools.probe(r2["id"], picture.PROBE_S)
last = json.loads((P / "sessions/t1" / tools.PROBE_LOG).read_text().splitlines()[-1])
say(not started and not said.startswith("error") and (d2 / "probe.csv").read_bytes() == before and (d2 / "probe.json").read_bytes() == pjson and not (d2 / picture.FILE).exists(),
    f"probe at {picture.PROBE_S} s started no program ({len(started)}); the picture's record became probe.csv, with its probe.json")
say(last.get("kept") and last.get("same_result") is True and last.get("every") == picture.PROBE_S, f"probes.jsonl says where it came from: {last}")
code = ("import os, sys, json; sys.path.insert(0, sys.argv[1]); import tools\n"
        "tools.open_session('t1', 'rdma-pic-tiny'); print(json.dumps(tools.probe(sys.argv[2], float(sys.argv[3]))))\n")
o = real.run([sys.executable, "-I", "-c", code, str(POLD / "harness"), r2["id"], str(picture.PROBE_S)], env={**os.environ, "HOME": str(SCR / "old")}, capture_output=True, text=True, timeout=600)
old_said = json.loads(o.stdout.strip().splitlines()[-1]) if o.returncode == 0 and o.stdout.strip() else f"exit {o.returncode}: {o.stderr[-300:]}"
say(said == old_said, f"the answer is the one main's harness gives by running the simulation again ({len(said):,} characters, the same byte for byte: {said == old_said})")
started.clear()
said2 = tools.probe(r2["id"], 0.002)
o = real.run([sys.executable, "-I", "-c", code, str(POLD / "harness"), r2["id"], "0.002"], env={**os.environ, "HOME": str(SCR / "old")}, capture_output=True, text=True, timeout=600)
old_said2 = json.loads(o.stdout.strip().splitlines()[-1]) if o.returncode == 0 and o.stdout.strip() else f"exit {o.returncode}: {o.stderr[-300:]}"
say(len(started) == 1 and probe_of(started[0]) == "0.002" and said2 == old_said2 and tools._probe_step(d2 / "probe.csv") == 0.002,
    f"a coarser step (0.002 s) runs the simulation again ({len(started)} started), as main does, and answers at 0.002 s, the same as main byte for byte: {said2 == old_said2} (the finer record is not taken for it: that would change what the researcher reads)")

print("T5 A FINER STEP RUNS AGAIN")
started.clear()
said5 = tools.probe(r2["id"], tools.rdma.PROBE_MIN)
last = json.loads((P / "sessions/t1" / tools.PROBE_LOG).read_text().splitlines()[-1])
say(len(started) == 1 and probe_of(started[0]) == str(tools.rdma.PROBE_MIN) and not said5.startswith("error") and last.get("same_result") is True and "kept" not in last
    and tools._probe_step(d2 / "probe.csv") == tools.rdma.PROBE_MIN, f"probe at {tools.rdma.PROBE_MIN} s ran the simulation once more and kept that record ({len(started)} started)")

print("T6 PROBE ON A RUN AGAIN WITH ANOTHER RESULT")
d1 = R / ids[0]
kept = (d1 / "probe.csv").read_bytes()
started.clear()
ALTER["on"] = True
said6 = tools.probe(ids[0], tools.rdma.PROBE_MIN)
ALTER["on"] = False
last = json.loads((P / "sessions/t1" / tools.PROBE_LOG).read_text().splitlines()[-1])
say(len(started) == 1 and said6.startswith("error: the simulation run again with the probe did not give the same result") and last.get("same_result") is False
    and (d1 / "probe.csv").read_bytes() == kept and not (d1 / "_probe").exists(), f"refused ({said6[:90]}...), the kept record left as it was")

print("RESULT: " + ("PASS" if not FAILED else f"FAIL ({len(FAILED)}): " + "; ".join(FAILED)))
