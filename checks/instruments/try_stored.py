"""The try on stored states (2026-12-13, plans/2026-12-13-instruments-design.md section 9), before any session. Run with HOME set to a
scratch home that holds this tree's harness and the briefs (the stored sessions are read from ~/project, never written):
    python3 -I try_stored.py OUT_DIR BIN LIBDIR [N]
N (10) researcher requests of s083, s084 and s085 (supervised, RDMA), each at a turn whose previous turn read a measurement or a probe,
sent again to the local model as they were sent (the same instructions, user message, temperature and room), with the instrument told
(its line among the BRIEF's tools, its field in the answer format) and one line added at the end: "This turn, write one instrument for
what you want to know next." The answer format is the session's own, rebuilt by this harness: its instructions must come out byte for
byte as stored, or the state is not used. Each instrument then goes through what a session would do, the supervisor's review recorded
but not gating (so that all are tried): the text check, the build, the listening run on the first stored simulation it names (under the
sandbox's limits), the twin check, its record, its known number. OUT_DIR/try.json keeps each instrument (says, code, every, runs,
reproduces, none_because) and each outcome; no draft is kept or printed."""
import json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

home = Path.home()
assert "scratch" in str(home), "run with HOME set to a scratch home"
sys.path.insert(0, str(home / "project/harness"))
OUT, BIN, LIB = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve()
N = int(sys.argv[4]) if len(sys.argv) > 4 else 10
sys.argv = sys.argv[:1]
import instruments, loop, rdma, tools  # noqa: E402

REAL = Path("/home/chunguck.kim/project/sessions")
ADDED = "This turn, write one instrument for what you want to know next."
PLAN = {"s083": 3, "s084": 4, "s085": 3}
MODEL = "Qwen/Qwen3.8-Flash-Next-FP8"
OUT.mkdir(parents=True, exist_ok=True)


def rebuilt(sid):
    """(system, schema) as this harness builds them for the session's flags."""
    s = json.loads((REAL / sid / "session.json").read_text())
    fl = s.get("flags") or {}
    loop.COMP["on"], loop.COMP["rival"] = True, not fl.get("no_rival")
    loop.IDEAS["on"], loop.LOOK_FOR["on"] = bool(fl.get("ideas")), bool(fl.get("look_for"))
    brief = {**tools.load_brief(s["brief"]), **tools.MANIFEST}
    brief["outputs"] = rdma.outputs(brief)
    brief["tools"] = rdma.tools_told(brief["tools"])
    schema = loop.answer_format(json.loads((tools.HARNESS / "schema.json").read_text()), brief)
    schema, system = loop.built_texts(schema, (tools.HARNESS / "prompt.txt").read_text(), brief, "supervised", True, False, rival=not fl.get("no_rival"))
    return system, schema


def states():
    """The stored requests to send again: per session, its researcher replies at turns whose previous turn read a measure or a probe, evenly."""
    out = []
    for sid, n in PLAN.items():
        L = [json.loads(l) for l in (REAL / sid / "ledger.jsonl").open()]
        read_at = {r.get("turn") for r in L if r.get("type") == "request" and (r.get("body") or {}).get("tool") in ("measure", "probe")}
        calls = [json.loads(l) for l in (REAL / sid / "calls.jsonl").open()]
        ok = [c for c in calls if c["agent"] == "researcher" and (c.get("step") or {}).get("step") == "reply" and c["turn"] >= 2 and c["turn"] - 1 in read_at]
        pick = [ok[round(i * (len(ok) - 1) / max(1, n - 1))] for i in range(min(n, len(ok)))] if ok else []
        seen = set()
        for c in pick:
            if c["n"] not in seen:
                seen.add(c["n"])
                out.append((sid, {k: c[k] for k in ("n", "turn", "system", "user", "temperature", "max_tokens", "draft")}))
    return out[:N]


def with_instrument(user):
    i = user.index("BRIEF:\n") + len("BRIEF:\n")
    obj, end = json.JSONDecoder().raw_decode(user, i)
    assert json.dumps(obj, indent=1) == user[i:end], "the BRIEF is not written as the harness writes it"
    obj["tools"]["instrument"] = instruments.told()
    return user[:i] + json.dumps(obj, indent=1) + user[end:] + "\n\n" + ADDED


REVIEW = ("A RESEARCHER'S INSTRUMENT, TO REVIEW BEFORE IT RUNS.\nAn instrument is C++ that runs inside the simulator while a stored simulation "
          "runs again; after it, the harness checks that the simulation's own files come out byte for byte as stored. Answer two questions about the "
          "code below. only_reads: does it only read the simulation (it observes the events it is given and writes its own record with columns() "
          "and row(); it changes nothing the simulation does)? measures_what_it_says: does its record measure what its sentence says? reason: one or "
          "two sentences.\n\nTHE HEADER THE RESEARCHER WROTE AGAINST:\n{header}\nITS SENTENCE (says): {says}\nEVERY: {every}\nRUNS: {runs}\n"
          "REPRODUCES: {rep}\n\nITS CODE:\n{code}\n")
REVIEW_FORMAT = {"type": "object", "additionalProperties": False, "required": ["only_reads", "measures_what_it_says", "reason"],
                 "properties": {"only_reads": {"type": "boolean"}, "measures_what_it_says": {"type": "boolean"}, "reason": {"type": "string"}}}


def ask_researcher(item):
    sid, c, system, schema = item
    t0 = time.time()
    content, _reasoning, finish, usage = loop.ask(MODEL, system, with_instrument(c["user"]), schema, c["draft"], c["temperature"], c["max_tokens"])
    del _reasoning   # never kept, never printed (the agents' text before an answer)
    try:
        ins = json.loads(content).get("instrument")
    except (ValueError, AttributeError):
        ins = None
    return {"session": sid, "turn": c["turn"], "call": c["n"], "finish": finish, "seconds": round(time.time() - t0),
            "tokens": (usage or {}).get("completion_tokens"), "answer_json": content is not None and content.strip().startswith("{"), "instrument": ins}


def review(ins):
    user = REVIEW.format(header=instruments.HEADER.read_text(), says=ins.get("says"), every=ins.get("every"), runs=ins.get("runs"),
                         rep=json.dumps(ins.get("reproduces")) if ins.get("reproduces") else f"none ({ins.get('none_because')})", code=ins.get("code"))
    content, _reasoning, finish, _ = loop.ask(MODEL, loop.SUPERVISOR, user, REVIEW_FORMAT, True, 0, 13000)
    del _reasoning
    try:
        return {**json.loads(content), "finish": finish}
    except (ValueError, TypeError):
        return {"error": "no answer in the format", "finish": finish}


def checked(k, r):
    ins = r["instrument"]
    out = {"text": instruments.check_text(ins.get("code"))}
    if out["text"]:
        return out
    lib, why = instruments.build(ins["code"], OUT / f"build_{k:02d}")
    out["build"] = "ok" if lib else why
    if not lib:
        return out
    runs = [x for x in (ins.get("runs") or []) if isinstance(x, str) and (REAL / r["session"] / "runs" / x / "params.json").exists()]
    if not runs:
        out["run"] = f"names no stored simulation of {r['session']}: {ins.get('runs')}"
        return out
    stored = REAL / r["session"] / "runs" / runs[0]
    d = OUT / f"run_{k:02d}_{runs[0]}"
    rc, stopped, s = instruments.run(json.loads((stored / "params.json").read_text()), lib, ins.get("every"), d, bin_path=BIN, lib_dir=LIB, time_s=900)
    out["run"] = {"on": f"{r['session']}/{runs[0]}", "exit": rc, "stopped": stopped, "seconds": s}
    if rc != 0 or stopped:
        log = (OUT / f"run_{k:02d}_{runs[0]}.log").read_text(errors="replace").strip().splitlines()
        out["run"]["said"] = [l[:200] for l in log if "longcable:" not in l or "error" in l.lower()][-3:]
        return out
    out["unchanged"] = tools.same_files(stored, d)
    rows, info = instruments.read_record(d)
    out["record"] = {"rows": len(rows), "columns": list(rows[0].keys()) if rows else None, "cut": info.get("cut"), "events": info.get("events")} if rows is not None else info
    if rows and ins.get("reproduces"):
        ok, a, b, why = instruments.known_number(stored, rows, ins["reproduces"])
        out["known"] = {"ok": ok, "its": a, "the_run": b, "why": why}
    return out


S = states()
items = []
for sid, c in S:
    system, schema = rebuilt(sid)
    if system != c["system"]:
        print(f"  {sid} turn {c['turn']}: the rebuilt instructions differ from the stored ones: not used", flush=True)
        continue
    schema = json.loads(json.dumps(schema))
    schema["properties"]["instrument"] = instruments.format_part()
    schema["required"] = list(schema.get("required") or []) + ["instrument"]
    items.append((sid, c, system, schema))
print(f"{len(items)} states: " + ", ".join(f"{sid} turn {c['turn']}" for sid, c, _, _ in items), flush=True)
if os.environ.get("TRY_DRY"):   # the states, the rebuilt texts and the BRIEF with the instrument, without asking the model
    for sid, c, system, schema in items:
        u = with_instrument(c["user"])
        print(f"  {sid} turn {c['turn']}: instructions as stored; user {len(c['user']):,} -> {len(u):,} characters; answer format with instrument "
              f"({len(json.dumps(schema)):,} characters)")
    sys.exit(0)
with ThreadPoolExecutor(2) as ex:
    res = list(ex.map(ask_researcher, items))
for k, r in enumerate(res):
    print(f"  {r['session']} turn {r['turn']}: {'an instrument' if r['instrument'] else 'NO instrument'} ({r['finish']}, {r['seconds']} s, {r['tokens']} tokens)", flush=True)
(OUT / "try.json").write_text(json.dumps(res, indent=1))
written = [(k, r) for k, r in enumerate(res) if isinstance(r["instrument"], dict)]
with ThreadPoolExecutor(2) as ex:
    reviews = list(ex.map(lambda kr: review(kr[1]["instrument"]), written))
for (k, r), v in zip(written, reviews):
    r["review"] = v
(OUT / "try.json").write_text(json.dumps(res, indent=1))
with ThreadPoolExecutor(10) as ex:
    outs = list(ex.map(lambda kr: checked(*kr), written))
for (k, r), o in zip(written, outs):
    r["checks"] = o
(OUT / "try.json").write_text(json.dumps(res, indent=1))

n = len(res)
w = [r for r in res if isinstance(r["instrument"], dict)]
cnt = lambda f: sum(1 for r in w if f(r.get("checks") or {}))
print(f"\nOF {n} REQUESTS: {len(w)} wrote an instrument")
print(f"  text check passed {cnt(lambda c: not c.get('text'))}; built {cnt(lambda c: c.get('build') == 'ok')}; "
      f"ran within the limits {cnt(lambda c: isinstance(c.get('run'), dict) and c['run'].get('exit') == 0 and not c['run'].get('stopped'))}; "
      f"left the simulation unchanged {cnt(lambda c: c.get('unchanged') is True)}; a record with rows {cnt(lambda c: (c.get('record') or {}).get('rows', 0) > 0 if isinstance(c.get('record'), dict) else False)}; "
      f"named a known number {sum(1 for r in w if r['instrument'].get('reproduces'))}, reproduced it {cnt(lambda c: (c.get('known') or {}).get('ok') is True)}")
print(f"  the supervisor: only reads yes {sum(1 for r in w if (r.get('review') or {}).get('only_reads') is True)}, "
      f"measures what it says yes {sum(1 for r in w if (r.get('review') or {}).get('measures_what_it_says') is True)}")
for r in w:
    c = r.get("checks") or {}
    print(f"  {r['session']} t{r['turn']}: {str(r['instrument'].get('says'))[:110]!r} -> "
          + (f"text: {c['text']}" if c.get("text") else f"build: {str(c.get('build'))[:160]}" if c.get("build") != "ok" else
             f"run: {c.get('run')}" if not isinstance(c.get("run"), dict) or c["run"].get("exit") != 0 or c["run"].get("stopped") else
             f"unchanged {c.get('unchanged')}, record {c.get('record')}, known {c.get('known')}"), flush=True)
