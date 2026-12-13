"""The try's second part (2026-12-13): the instruments of try.json that named their runs by the simulations' labels (km1_adapt_dcqcn) rather
than their ids (r001) were not run by try_stored.py. Here each label is read as the id of the latest simulation with that label in the
session's ledger before that turn (as a session could), at most 3, and those instruments go through the same checks (build, sandboxed run,
twin check, record, known number). Writes OUT_DIR/try_labels.json; prints the counts of all 10 states together.
    python3 -I try_labels.py OUT_DIR BIN LIBDIR   (HOME set to the scratch home of try_stored.py)"""
import json, re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

home = Path.home()
assert "scratch" in str(home)
sys.path.insert(0, str(home / "project/harness"))
OUT, BIN, LIB = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve()
sys.argv = sys.argv[:1]
import instruments, tools  # noqa: E402

REAL = Path("/home/chunguck.kim/project/sessions")
res = json.loads((OUT / "try.json").read_text())


def ids_of(sid, turn, runs):
    L = [json.loads(l) for l in (REAL / sid / "ledger.jsonl").open() if l.strip()]
    sims = [r for r in L if r["type"] == "simulation" and r["turn"] < turn and r["body"].get("run_id")]
    known = {r["body"]["run_id"] for r in sims}
    out = []
    for x in runs or []:
        if not isinstance(x, str):
            continue
        if x in known:
            out.append(x)
            continue
        hit = [r["body"]["run_id"] for r in sims if str(r["body"].get("label", "")).lower() == x.lower()]
        lead = re.match(r"^(r[0-9]+)[_\-. ]", x)   # as the harness reads it now: "r001_dcqcn" is r001
        if hit:
            out.append(hit[-1])
        elif lead and lead.group(1) in known:
            out.append(lead.group(1))
    return list(dict.fromkeys(out))[:3]


def checked(k, r, runs):
    ins = r["instrument"]
    out = {"runs_named": ins.get("runs"), "runs_used": runs, "text": instruments.check_text(ins.get("code"))}
    if out["text"]:
        return out
    lib, why = instruments.build(ins["code"], OUT / f"lbuild_{k:02d}")
    out["build"] = "ok" if lib else why
    if not lib or not runs:
        if lib:
            out["run"] = "no label or id matches a simulation of the session before that turn"
        return out
    stored = REAL / r["session"] / "runs" / runs[0]
    d = OUT / f"lrun_{k:02d}_{runs[0]}"
    rc, stopped, s = instruments.run(json.loads((stored / "params.json").read_text()), lib, ins.get("every"), d, bin_path=BIN, lib_dir=LIB, time_s=instruments.time_limit(stored))
    out["run"] = {"on": f"{r['session']}/{runs[0]}", "exit": rc, "stopped": stopped, "seconds": s}
    if rc != 0 or stopped:
        log = (OUT / f"lrun_{k:02d}_{runs[0]}.log").read_text(errors="replace").strip().splitlines()
        out["run"]["said"] = [l[:200] for l in log][-3:]
        return out
    out["unchanged"] = tools.same_files(stored, d)
    rows, info = instruments.read_record(d)
    out["record"] = {"rows": len(rows), "columns": list(rows[0].keys()) if rows else None, "cut": info.get("cut"), "events": info.get("events")} if rows is not None else info
    return out


todo = []
for k, r in enumerate(res):
    ins = r.get("instrument")
    if isinstance(ins, dict) and isinstance((r.get("checks") or {}).get("run"), str):   # built, but named no stored simulation by its id
        todo.append((k, r, ids_of(r["session"], r["turn"], ins.get("runs"))))
print(f"{len(todo)} instruments named their runs by labels: " + "; ".join(f"{r['session']} t{r['turn']}: {r['instrument'].get('runs')} -> {runs}" for k, r, runs in todo), flush=True)
with ThreadPoolExecutor(10) as ex:
    outs = list(ex.map(lambda t: checked(*t), todo))
(OUT / "try_labels.json").write_text(json.dumps([{"k": k, "session": r["session"], "turn": r["turn"], **o} for (k, r, _), o in zip(todo, outs)], indent=1))
for (k, r, _), o in zip(todo, outs):
    r["checks"] = {**(r.get("checks") or {}), **o, "by_label": True}
for k, r in enumerate(res):   # the records of those run by id, read again with the shape check (read_record, 2026-12-13)
    x = r.get("checks") or {}
    if isinstance(x.get("run"), dict) and not x.get("by_label"):
        d = next((x for x in OUT.glob(f"run_{k:02d}_*") if x.is_dir()), None)
        if d is not None and isinstance(x.get("record"), dict):
            rows, info = instruments.read_record(d)
            if rows is None:
                x["record"] = info
                x["shape"] = info
(OUT / "try_all.json").write_text(json.dumps(res, indent=1))   # every state with its checks, by id and by label together
w = [r for r in res if isinstance(r.get("instrument"), dict)]
c = lambda f: sum(1 for r in w if f(r.get("checks") or {}))
ran = lambda x: isinstance(x.get("run"), dict) and x["run"].get("exit") == 0 and not x["run"].get("stopped")
print(f"\nALL {len(res)} STATES: {len(w)} wrote an instrument; text check passed {c(lambda x: not x.get('text'))}; built {c(lambda x: x.get('build') == 'ok')}; "
      f"ran within the limits {c(ran)}; left the simulation unchanged {c(lambda x: x.get('unchanged') is True)}; "
      f"a record with rows {c(lambda x: isinstance(x.get('record'), dict) and (x['record'].get('rows') or 0) > 0)}; "
      f"named its runs by id {sum(1 for r in w if not (r.get('checks') or {}).get('by_label'))}; named a known number {sum(1 for r in w if r['instrument'].get('reproduces'))}")
for r in w:
    x = r.get("checks") or {}
    print(f"  {r['session']} t{r['turn']}: " + (f"text: {x['text']}" if x.get("text") else f"build: {str(x.get('build'))[:300]}" if x.get("build") != "ok" else
          f"run: {x.get('run')}" if not ran(x) else f"unchanged {x.get('unchanged')}; record {x.get('record')}"), flush=True)
