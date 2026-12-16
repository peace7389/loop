"""The operator, 2026-12-12: "Merge picture (off by default). Before that, show me one check: with every switch off, the requests rebuilt for s080
to s082 are byte for byte what those sessions were sent."

A stored session is driven again through a harness, with the command line its log shows (every switch off). Three things are replaced, nothing else:
  the model      the k-th call the harness makes gets the k-th answer of the session's calls.jsonl (its answer, thinking, finish reason and token
                 counts, handed back as the model's and never printed);
  the simulator  when the harness starts the simulator for runs/<id>, the session's own result files of runs/<id> are copied into the folder
                 the harness gave it (params.json is the harness's own, compared with the stored one; probe.csv and probe.json only when the
                 command asks for the probe). An instrument's record kept in a run's folder (I<k>.csv, I<k>.json) is not copied: it was
                 written there later, when the instrument was proved;
  the proof      when the harness proves an instrument (instruments.prove), nothing is built or run: the outcome is the one the session recorded
                 for that instrument on those runs (the instrument tool's result, or the note of a test's simulations), and the records that
                 proof kept are copied into the runs' folders. A proof the session did not make stops the drive (2026-12-16: s095's replay
                 differed in turn 9: a measurement naming I1's column, refused in the session (N38) before I1 was proved later in that turn,
                 was accepted, because I1's records had been copied with r001's files).
Every request the harness builds is compared, byte for byte, with the one calls.jsonl kept: the instructions (system) and the request (user, its room
line included), and the model, thinking on or off, temperature and most tokens. The ledger the drive writes is compared with the stored one, record by
record without the time stamp; draft records are skipped by their type, unread. Only the first differing position of a request and a short stretch of
the request around it are printed.

Run in a scratch home (rebuilt_requests.sh makes one):
  HOME=<scratch>/home python3 -I rebuilt_requests.py STORED_SESSION_DIR OUT.json -- <loop.py's flags as the session's log shows them>"""
import copy, json, re, shutil, subprocess as _sp, sys, types
from pathlib import Path

assert "scratch" in str(Path.home()), "run in a scratch home only (HOME must be one)"
STORED, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
FLAGS = sys.argv[sys.argv.index("--") + 1:]
sys.path.insert(0, str(Path.home() / "project/harness"))
import loop, tools, instruments  # noqa: E402

rec = [json.loads(l) for l in open(STORED / "calls.jsonl") if l.strip()]
meta = json.loads((STORED / "session.json").read_text())
got, sims = [], []


def ask(model, system, user, schema, draft, temperature, max_tokens):
    k = len(got)
    got.append({"model": model, "draft": bool(draft), "temperature": temperature, "max_tokens": max_tokens, "system": system, "user": user})
    if k >= len(rec):
        raise loop.ModelServerError("the stored session has no call left")
    r = rec[k]
    return r["answer"], r.get("reasoning") or "", r["finish_reason"], r["usage"]


class Proc:
    def __init__(self, rc):
        self.returncode, self.stdout, self.stderr = rc, "", ""

    def communicate(self, timeout=None):
        return "", None

    def kill(self):
        pass


RECORDS = ("probe.csv", "probe.json", "picture_probe.csv", "picture_probe.json")   # a listener's records, kept by the session under these names
INSTR_FILE = re.compile(r"I\d+\.(csv|json)")   # an instrument's record, kept in a run's folder when the instrument was proved there (after the run)


def step_of(p):
    """The step of a stored probe record (its first two rows), or None."""
    with open(p) as f:
        f.readline()
        a, b = f.readline(), f.readline()
    try:
        return round(float(b.split(",", 1)[0]) - float(a.split(",", 1)[0]), 12)
    except ValueError:
        return None


def simulate(cmd, **_k):
    """The stand-in simulator. A run without --probe gets the stored run's files, its listener's records left out; a run with --probe=X gets
    them too, and the stored probe record at step X (the session's probe.csv, or the record its picture kept, picture_probe.csv), as
    probe.csv and probe.json. Where the harness sends the run (runs/<id>/, its _listen/, _plain/ or _probe/ folder) does not matter: the
    files go to the folder the command names (2026-12-12, stage 1: the listened run has a folder of its own)."""
    out = Path(next(c for c in cmd if c.startswith("--out="))[6:])
    rid = next(c[7:] for c in cmd if c.startswith("--name="))
    src = STORED / "runs" / rid
    every = next((float(c[8:]) for c in cmd if c.startswith("--probe=")), None)
    s = {"run": rid, "folder": out.name, "probe": every, "flags": [c for c in cmd[1:] if not c.startswith("--out=")]}
    s["params_same"] = (None if out.name in ("_plain", "_listen") else   # the run beside the first: the harness writes it no params.json
                        (out / "params.json").is_file() and (src / "params.json").is_file() and (out / "params.json").read_bytes() == (src / "params.json").read_bytes())
    for f in src.iterdir():
        if f.is_file() and f.name != "params.json" and f.name not in RECORDS and not INSTR_FILE.fullmatch(f.name):
            shutil.copyfile(f, out / f.name)
    if every is not None:   # the record at the step asked; else the one the session kept (a later probe of the run replaced the record of this step:
        # s080 r005 ran with a 10 us probe for X3's measurement, and the researcher's probe at 1 ms replaced it; X3's measurement reads the series)
        kept = [(c, j) for c, j in (("probe.csv", "probe.json"), ("picture_probe.csv", "picture_probe.json")) if (src / c).is_file()]
        for csv, js in sorted(kept, key=lambda cj: step_of(src / cj[0]) != round(every, 12)):
                shutil.copyfile(src / csv, out / "probe.csv")
                for j in (js, "probe.json"):   # its measures over the measured part: the same for the same step, wherever the session kept them
                    if (src / j).is_file():
                        shutil.copyfile(src / j, out / "probe.json")
                        break
                s["record"] = csv if step_of(src / csv) == round(every, 12) else f"{csv} (at {step_of(src / csv)} s, not {every}: the session kept no record at this step)"
                break
    sims.append(s)
    return Proc(0 if (src / "metrics.json").is_file() else 1)


STORED_LEDGER = [json.loads(l) for l in open(STORED / "ledger.jsonl") if l.strip()]
proofs = []


def stored_prove(name, code, every, reproduces, run_dirs, same_files, **_k):
    """The stand-in for instruments.prove: the first outcome the session recorded for this instrument and not used yet (a build that failed, or
    one on exactly these runs), and the records it kept copied into the runs' folders. Nothing is built or run."""
    dirs = {Path(d).name: Path(d) for d in run_dirs}
    for r in STORED_LEDGER:
        b = r.get("body") if isinstance(r.get("body"), dict) else {}
        o = b.get("outcome") if isinstance(b.get("outcome"), dict) else {}
        if (r.get("type") not in ("result", "note") or b.get("instrument") != name or "build" not in o or r["id"] in [x["record"] for x in proofs]
                or (o["build"] == "ok" and [x.get("run") for x in o.get("runs") or []] != list(dirs))):
            continue
        for x in o.get("runs") or []:
            if x.get("kept"):
                for ext in (".csv", ".json"):
                    shutil.copyfile(STORED / "runs" / x["run"] / f"{name}{ext}", dirs[x["run"]] / f"{name}{ext}")
        proofs.append({"instrument": name, "runs": list(dirs), "record": r["id"], "kept": [x["run"] for x in o.get("runs") or [] if x.get("kept")]})
        return {"build": o["build"], "runs": copy.deepcopy(o.get("runs") or [])}
    raise RuntimeError(f"the drive proves {name} on {', '.join(dirs) or 'no run'}, which the stored session did not: the replay stops here")


instruments.prove = stored_prove


def no_post(*a, **k):
    raise RuntimeError("the drive must not call the model server")


tools.subprocess = types.SimpleNamespace(Popen=simulate, run=lambda cmd, **k: simulate(cmd, **k), PIPE=_sp.PIPE, STDOUT=_sp.STDOUT, DEVNULL=_sp.DEVNULL,
                                         TimeoutExpired=_sp.TimeoutExpired)


class Models:
    def json(self):
        return {"data": [{"id": meta["flags"]["researcher"]["model"]}]}


loop.ask, loop.post, loop.post_stream = ask, no_post, no_post
loop.requests.get = lambda *a, **k: Models()
sys.argv = ["loop.py"] + FLAGS
ended = None
try:
    loop.main()
except SystemExit as e:
    ended = f"SystemExit {e.code}"
except Exception as e:
    ended = f"{type(e).__name__}: {str(e)[:200]}"


def first_diff(a, b):
    n = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return {"at": n, "stored_len": len(a), "rebuilt_len": len(b), "stored": a[max(0, n - 60):n + 60], "rebuilt": b[max(0, n - 60):n + 60]}


calls = []
for k in range(max(len(rec), len(got))):
    r, g = (rec[k] if k < len(rec) else None), (got[k] if k < len(got) else None)
    c = {"n": k + 1, "agent": (r or {}).get("agent"), "step": ((r or {}).get("step") or {}).get("step")}
    if r is None or g is None:
        c["missing"] = "rebuilt" if g is None else "stored"
    else:
        c["differ"] = {f: (first_diff(r[f], g[f]) if f in ("system", "user") else [r[f], g[f]]) for f in ("system", "user", "model", "draft", "temperature", "max_tokens") if r[f] != g[f]}
    calls.append(c)


def records(p):
    out = []
    for l in open(p):
        if not l.strip():
            continue
        x = json.loads(l)
        if x.get("type") in ("draft", "scratch"):
            out.append({"type": x["type"]})   # unread
            continue
        x.pop("ts", None)
        out.append(x)
    return out


mine = tools.SESSION / "ledger.jsonl" if tools.SESSION else None
a, b = records(STORED / "ledger.jsonl"), (records(mine) if mine and mine.is_file() else [])
ledger_diff = [i for i in range(max(len(a), len(b))) if (a[i] if i < len(a) else None) != (b[i] if i < len(b) else None)]
result = {"session": meta["id"], "harness": str(Path(loop.__file__).parent), "ended": ended, "stored_calls": len(rec), "rebuilt_calls": len(got),
          "requests_same": sum(1 for c in calls if c.get("differ") == {}), "calls": [c for c in calls if c.get("differ") != {}],
          "simulations": sims, "instrument_proofs": proofs, "ledger_records": [len(a), len(b)], "ledger_differ_at": ledger_diff[:20],
          "ledger_differ": [{"i": i, "stored_type": (a[i] if i < len(a) else {}).get("type"), "rebuilt_type": (b[i] if i < len(b) else {}).get("type"),
                             "keys": sorted(k for k in set((a[i] if i < len(a) else {})) | set((b[i] if i < len(b) else {})) if (a[i] if i < len(a) else {}).get(k) != (b[i] if i < len(b) else {}).get(k))}
                            for i in ledger_diff[:5]]}
OUT.write_text(json.dumps(result, indent=1) + "\n")
print(f"{result['session']}: {result['requests_same']} of {len(rec)} stored requests rebuilt byte for byte ({len(got)} rebuilt); simulations started {len(sims)}, "
      f"params.json the same {sum(s['params_same'] is True for s in sims)} of {sum(s['params_same'] is not None for s in sims)} (the rest: the copy without the probe, which gets none); ledger records differing {len(ledger_diff)} of {len(a)}; ended: {ended}")
