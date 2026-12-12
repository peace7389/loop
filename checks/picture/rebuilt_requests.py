"""The operator, 2026-12-12: "Merge picture (off by default). Before that, show me one check: with every switch off, the requests rebuilt for s080
to s082 are byte for byte what those sessions were sent."

A stored session is driven again through a harness, with the command line its log shows (every switch off). Two things are replaced, nothing else:
  the model      the k-th call the harness makes gets the k-th answer of the session's calls.jsonl (its answer, thinking, finish reason and token
                 counts, handed back as the model's and never printed);
  the simulator  when the harness starts the simulator for runs/<id>, the session's own result files of runs/<id> are copied into the folder
                 the harness gave it (params.json is the harness's own, compared with the stored one; probe.csv and probe.json only when the
                 command asks for the probe).
Every request the harness builds is compared, byte for byte, with the one calls.jsonl kept: the instructions (system) and the request (user, its room
line included), and the model, thinking on or off, temperature and most tokens. The ledger the drive writes is compared with the stored one, record by
record without the time stamp; draft records are skipped by their type, unread. Only the first differing position of a request and a short stretch of
the request around it are printed.

Run in a scratch home (rebuilt_requests.sh makes one):
  HOME=<scratch>/home python3 -I rebuilt_requests.py STORED_SESSION_DIR OUT.json -- <loop.py's flags as the session's log shows them>"""
import json, shutil, subprocess as _sp, sys, types
from pathlib import Path

assert "scratch" in str(Path.home()), "run in a scratch home only (HOME must be one)"
STORED, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
FLAGS = sys.argv[sys.argv.index("--") + 1:]
sys.path.insert(0, str(Path.home() / "project/harness"))
import loop, tools  # noqa: E402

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


def simulate(cmd, **_k):
    out = Path(next(c for c in cmd if c.startswith("--out="))[6:])
    rid = next(c[7:] for c in cmd if c.startswith("--name="))
    src, probe = STORED / "runs" / rid, any(c.startswith("--probe=") for c in cmd)
    s = {"run": rid, "folder": out.name, "probe": probe, "flags": [c for c in cmd[1:] if not c.startswith("--out=")]}
    s["params_same"] = (None if out.name == "_plain" else   # the same simulation without the probe, beside the first (tools.run_many): the harness writes it no params.json
                        (out / "params.json").is_file() and (src / "params.json").is_file() and (out / "params.json").read_bytes() == (src / "params.json").read_bytes())
    for f in src.iterdir():
        if f.is_file() and f.name != "params.json" and (probe or not f.name.startswith("probe.")):
            shutil.copyfile(f, out / f.name)
    sims.append(s)
    return Proc(0 if (src / "metrics.json").is_file() else 1)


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
          "simulations": sims, "ledger_records": [len(a), len(b)], "ledger_differ_at": ledger_diff[:20],
          "ledger_differ": [{"i": i, "stored_type": (a[i] if i < len(a) else {}).get("type"), "rebuilt_type": (b[i] if i < len(b) else {}).get("type"),
                             "keys": sorted(k for k in set((a[i] if i < len(a) else {})) | set((b[i] if i < len(b) else {})) if (a[i] if i < len(a) else {}).get(k) != (b[i] if i < len(b) else {}).get(k))}
                            for i in ledger_diff[:5]]}
OUT.write_text(json.dumps(result, indent=1) + "\n")
print(f"{result['session']}: {result['requests_same']} of {len(rec)} stored requests rebuilt byte for byte ({len(got)} rebuilt); simulations started {len(sims)}, "
      f"params.json the same {sum(s['params_same'] is True for s in sims)} of {sum(s['params_same'] is not None for s in sims)} (the rest: the copy without the probe, which gets none); ledger records differing {len(ledger_diff)} of {len(a)}; ended: {ended}")
