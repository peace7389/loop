"""Crash replay (the operator, 2026-12-18, before the bundle goes live: "replay the stored answers of four sessions ... through the merged code and
show none raises an error. s090 crashed on exactly this kind of path"). The session loop of THIS tree's harness (loop.main, copied into a scratch
home by after_s088/common.py's setup()) runs a new session with a stored session's brief and settings, and:
  - every model call (researcher and supervisor, every step) is answered from that session's calls.jsonl: only its answer, picked by the call's
    agent, turn, step (step, about, round, by) and order. No other field of calls.jsonl is kept; drafts.jsonl is never opened.
    A call the stored session never made gets a fallback, counted: the same turn's answer of that step said again, else the nearest turn's,
    else one made from the answer format; a required field the stored answer lacks (a new field) is filled from the format, counted.
    Past the stored last turn (a replay that went another way) a reply is the stored final reply in a last turn, else empty: the loop then
    comes to its own end (three unusable turns, a turn for the report only) instead of going round on old answers.
  - every simulation is answered from the session's stored runs (runs/rNNN): matched by its settings (params.json as this tree writes it), else
    the nearest stored run; a probe from the stored probe record of that run; an instrument's build and runs from the stored instrument records.
  - nothing else runs: starting any process, opening any network connection and sleeping are blocked (and listed if tried).
    python3 -I crash_replay.py SCRATCH SID[,SID...] [--body FILE] [--harness TREE] [--any-loop-flag value ...]
SID: one stored session (sessions/SID). Several, comma-separated: each in a process of its own (SCRATCH/SID), then a table.
Flags (default: the session's own, from its session.json):
  --body FILE     a start body as the runner sends it (checks/autopilot/current_setup.json), turned into loop.py's flags by control.py itself;
                  its brief is replaced by the session's own (a hold-out session keeps long-cable-length)
  --harness TREE  replay another tree's harness (TREE/harness), e.g. an older commit's (git archive) to show a crash it had
  --stored-finish on   each stored answer comes with its stored finish_reason (default: "stop" for every answer): a reply the model cut
                  at the token limit then goes the harness's way for a cut answer, as in the session (THIRD_TRY's check, 12-20)
  --cut-twice on  with --stored-finish on: a stored researcher answer cut at the token limit is given twice (two cut attempts) before
                  the next stored answer of its turn and step
  --given FILE    answers for steps the stored session never asked (the both-agree build, 2026-12-30: still_missing, agree_to_end): a JSON
                  object {step: answer, or a list of answers given in turn, the last one again}; a step it does not name keeps its fallback
  --forms FILE    each call's answer form, as the loop hands it to the model, appended to FILE (agent, turn, step, schema): one JSON line a call
  --requests FILE each supervisor request of the steps still_missing and agree_to_end (the both-agree build) and card (the compact record) appended to FILE as the loop
                  hands it to the model (instructions, request, answer form, draft, temperature, most tokens), for checks/both_agree/
                  replay_questions.py to send later; its answer here is still the given or fallback one
  --report-again on   past the stored turns, every researcher reply is the stored final reply (not only in a last turn): a report held
                  back is given again
  --name value    any loop.py flag, passed through as given and over the base flags (--keep-open on, --report-lines on, ...); a flag this tree's
                  loop.py does not know stops the replay at once, named
Per session it says: turns, simulations, calls answered from the store and the fallbacks, probes and instruments, whether a report was made,
how many of the stored ledger's records came out the same, every exception that escaped with its traceback, and every exception of the kinds a
bug raises (TypeError, KeyError, ...) that the harness caught and did not raise again, where raised and caught (they do not fail the run: some
are handled by design, as a bad tool argument; one may hide a fault). RESULT PASS only if no exception escaped and the loop ended by one of its
own endings (not "model server error", "harness error", or the replay's turn cap: the stored turns + EXTRA_TURNS).
Not reached by a replay: the requests to the model server or OpenRouter (post, post_stream, ask, end_gently, check_remote), the simulator's own
runs and their timeouts, the instrument's compiler and sandbox, the server (control.py) apart from turning a body into flags, the calls made
together in threads (asked one after another, as for a scripted model)."""
import collections, contextlib, json, os, re, shutil, socket, subprocess, sys, time, traceback
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent.parent / "after_s088"))
import common  # noqa: E402

REAL = common.REAL
EXTRA_TURNS = 6   # the replay stops itself this many turns after the stored session's last
PROG_ERRORS = (TypeError, AttributeError, NameError, KeyError, IndexError, ZeroDivisionError, RecursionError, AssertionError)
OWN_OPTS = ("--body", "--harness", "--stored-finish", "--cut-twice", "--given", "--report-again", "--forms", "--requests")


def parse(argv):
    """(scratch, [sids], {own option: value}, [(loop flag, value)])"""
    if len(argv) < 3:
        sys.exit(__doc__)
    scr, sids, rest = Path(argv[1]).resolve(), [s for s in argv[2].split(",") if s], argv[3:]
    own, flags = {}, []
    if len(rest) % 2:
        sys.exit(f"flags come as --name value pairs: {' '.join(rest)}")
    for k, v in zip(rest[::2], rest[1::2]):
        if not re.fullmatch(r"--[a-z][a-z0-9-]*", k):
            sys.exit(f"not a flag: {k}")
        if k in OWN_OPTS:
            own[k[2:]] = v
        else:
            flags.append((k, v))
    return scr, sids, own, flags


# ------------------------------------------------------------------ what the stored session holds (answers, runs, instrument outcomes)
def stored_records(path):
    """A ledger's records, drafts left out unread."""
    out = []
    with open(path) as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                if r.get("type") != "draft":
                    out.append(r)
    return out


class Store:
    def __init__(self, sid, tools):
        self.tools, src = tools, REAL / "sessions" / sid
        self.calls = []   # (agent, turn, step, about, round, by, answer, finish_reason): nothing else of calls.jsonl is kept
        with open(src / "calls.jsonl") as f:
            for line in f:
                if not line.strip():
                    continue
                c = json.loads(line)
                st = c.get("step") if isinstance(c.get("step"), dict) else {}
                self.calls.append((c.get("agent"), c.get("turn"), st.get("step"), st.get("about"), st.get("round"), st.get("by"), c.get("answer") or "", c.get("finish_reason")))
                del c, line
        self.exact, self.loose, self.kind = collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(list)
        for i, (a, t, s, ab, rd, by, _x, _f) in enumerate(self.calls):
            self.exact[(a, t, s, str(ab), str(rd), str(by))].append(i)
            self.loose[(a, t, s)].append(i)
            self.kind[(a, s)].append(i)
        self.used, self.last = set(), {}
        self.stored_finish, self.cut_twice, self.twice, self.last_i = False, False, set(), None   # --stored-finish, --cut-twice (set by replay)
        self.runs = []   # stored runs: (run id, folder, params, key)
        for d in sorted((src / "runs").glob("r[0-9][0-9][0-9]")):
            if (d / "params.json").is_file():
                p = json.loads((d / "params.json").read_text())
                self.runs.append((d.name, d, p, tools.same(p)))
        self.map, self.run_used = {}, set()   # replay run id -> stored folder
        self.ledger = stored_records(src / "ledger.jsonl")
        self.instr = {r["id"]: r["body"] for r in self.ledger if r["type"] == "instrument"}
        self.proofs = collections.defaultdict(list)   # stored instrument id -> outcomes (its reading's, then each test's note)
        for r in self.ledger:
            b = r["body"]
            if r["type"] == "result" and b.get("tool") == "instrument" and isinstance(b.get("outcome"), dict):
                self.proofs[b.get("instrument")].append(b["outcome"])
            elif r["type"] == "note" and b.get("instrument") and isinstance(b.get("outcome"), dict):
                self.proofs[b["instrument"]].append(b["outcome"])
        self.notes = []   # what was not answered as stored: (kind, text)

    def answer(self, agent, turn, step):
        """(the answer, how it was found)."""
        st = step or {}
        ke = (agent, turn, st.get("step"), str(st.get("about")), str(st.get("round")), str(st.get("by")))
        kl = (agent, turn, st.get("step"))
        for key, table, how in ((ke, self.exact, "stored"), (kl, self.loose, "stored, another id")):
            i = next((i for i in table.get(key, []) if i not in self.used), None)
            if i is not None:
                if self.cut_twice and self.calls[i][0] == "researcher" and self.calls[i][7] == "length" and i not in self.twice:
                    self.twice.add(i)   # --cut-twice: given once more before it counts as used
                    how += ", cut, given twice"
                else:
                    self.used.add(i)
                self.last[kl] = self.last_i = i
                return self.calls[i][6], how
        if kl in self.last:
            self.last_i = self.last[kl]
            return self.calls[self.last[kl]][6], "fallback: the same turn's answer again"
        near = sorted(self.kind.get((agent, st.get("step")), []), key=lambda i: (abs((self.calls[i][1] or 0) - (turn or 0)), (self.calls[i][1] or 0) > (turn or 0), i))
        if near:
            self.last_i = near[0]
            return self.calls[near[0]][6], f"fallback: turn {self.calls[near[0]][1]}'s answer"
        self.last_i = None
        return None, "fallback: made from the answer format"

    def finish(self):
        """The finish_reason the last answer comes with: its stored one with --stored-finish on, else "stop"."""
        f = self.calls[self.last_i][7] if self.stored_finish and self.last_i is not None else None
        return f or "stop"

    def match_run(self, used, rid):
        """The stored run folder that answers a simulation with these settings: the same settings, else the nearest."""
        key = self.tools.same(used)
        same = [r for r in self.runs if r[3] == key]
        if same:
            pick = next((r for r in same if r[0] == rid), None) or next((r for r in same if r[0] not in self.run_used), same[0])
            how = "by its settings"
        elif self.runs:
            pick = max(self.runs, key=lambda r: (sum(1 for k, v in used.items() if r[2].get(k) == v), r[0] not in self.run_used, r[0] == rid))
            how = "nearest settings"
            self.notes.append(("simulation", f"{rid}: no stored run has its settings; answered by {pick[0]} (" + ", ".join(f"{k}={used.get(k)!r} not {pick[2].get(k)!r}" for k in sorted(set(used) | set(pick[2])) if used.get(k) != pick[2].get(k))[:300] + ")"))
        else:
            return None, "none stored"
        self.run_used.add(pick[0])
        self.map[rid] = pick[1]
        return pick[1], how


def plain_files(tools, src, dst):
    """The files the simulation itself wrote (no listener's record, nothing the harness writes) from a stored run into dst."""
    for p in src.iterdir():
        if p.is_file() and not tools._listener_record(p.name) and p.name not in tools.HARNESS_WRITES:
            shutil.copyfile(p, dst / p.name)


def stored_probe(tools, src, step):
    """(the stored probe record of a run at this step, else at another, else None; its .json; how)"""
    have = [(src / c, src / j) for c, j in (("probe.csv", "probe.json"), ("picture_probe.csv", "picture_probe.json")) if (src / c).is_file()]
    for c, j in have:
        s = tools._probe_step(c)
        if s is not None and step and abs(s - step) <= abs(step) * 1e-6:
            return c, j, "same step"
    if have:
        return have[0][0], have[0][1], "another step"
    return None, None, "none stored"


# ------------------------------------------------------------------ answers completed to the format (a field the stored answer lacks)
def fits(v, sc):
    t = sc.get("type")
    ts = t if isinstance(t, list) else [t] if t else []
    if not ts:
        return not ("properties" in sc and not isinstance(v, dict)) and ("enum" not in sc or v in sc["enum"])
    m = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}
    return any((isinstance(v, (int, float)) and not isinstance(v, bool)) if x in ("number", "integer") else isinstance(v, m.get(x, object)) for x in ts)


def made(sc):
    """A value of the format's own: null where it may be null, else the simplest one of its type."""
    if not isinstance(sc, dict):
        return None
    if "const" in sc:
        return sc["const"]
    if sc.get("enum"):
        return sc["enum"][0]
    opts = sc.get("anyOf") or sc.get("oneOf")
    if opts:
        return None if any(isinstance(o, dict) and o.get("type") == "null" for o in opts) else made(opts[0])
    t = sc.get("type")
    if isinstance(t, list):
        t = "null" if "null" in t else t[0]
    if t == "object" or "properties" in sc:
        return {k: made((sc.get("properties") or {}).get(k) or {}) for k in sc.get("required") or []}
    if t == "array":
        return [made(sc.get("items") or {}) for _ in range(int(sc.get("minItems") or 0))]
    return {"string": "", "integer": int(sc.get("minimum") or 0), "number": sc.get("minimum") or 0, "boolean": False, "null": None}.get(t)


def complete(v, sc, path, filled):
    if not isinstance(sc, dict):
        return v
    opts = sc.get("anyOf") or sc.get("oneOf")
    if opts:
        o = next((o for o in opts if isinstance(o, dict) and fits(v, o)), None)
        return complete(v, o, path, filled) if o else v
    if isinstance(v, dict):
        props = sc.get("properties") or {}
        for k in sc.get("required") or []:
            if k not in v:
                v[k] = made(props.get(k) or {})
                filled.append(path + k)
        return {k: complete(x, props[k], f"{path}{k}.", filled) if k in props else x for k, x in v.items()}
    if isinstance(v, list):
        return [complete(x, sc.get("items") or {}, f"{path}[].", filled) for x in v]
    return v


# ------------------------------------------------------------------ guards: no process, no network, no sleep
BLOCKED, SLEPT = [], []


class Blocked(RuntimeError):
    pass


def guard(kind):
    def f(*a, **k):
        what = " ".join(map(str, a[0]))[:200] if a and isinstance(a[0], (list, tuple)) else str(a[:1])[:200]
        BLOCKED.append(f"{kind}: {what}")
        raise Blocked(f"crash replay: {kind} blocked ({what})")
    return f


def guards():
    subprocess.Popen = guard("process")
    for name in ("system", "popen", "fork", "forkpty", "posix_spawn", "posix_spawnp", "execv", "execve", "execvp", "execvpe", "spawnv", "spawnve"):
        if hasattr(os, name):
            setattr(os, name, guard("process"))
    socket.socket.connect = guard("network")
    socket.socket.connect_ex = guard("network")
    socket.create_connection = guard("network")
    socket.getaddrinfo = guard("network")
    time.sleep = lambda s=0: SLEPT.append(s)


# ------------------------------------------------------------------ one session
def known_flags(loop):
    """The flags this tree's loop.py takes: its own parser's, taken when main() is about to read the command line (nothing else runs)."""
    import argparse

    class Got(Exception):
        pass

    def grab(self, *a, **k):
        raise Got(self)
    orig, argparse.ArgumentParser.parse_args = argparse.ArgumentParser.parse_args, grab
    try:
        loop.main()
    except Got as g:
        return {o for o in g.args[0]._option_string_actions if o.startswith("--")}
    finally:
        argparse.ArgumentParser.parse_args = orig
    return set()


def own_args(meta, known):
    """loop.py's flags for a new session as the stored one was started (session.json's flags); the agents' models: the stored answers stand in."""
    f, args, left = meta.get("flags") or {}, ["--brief", meta["brief"]], []
    for k, v in f.items():
        if k in ("draft_tokens", "room", "competitors", "fixed_open", "format", "researcher", "supervisor") or v is False or v is None:
            continue
        opt = "--" + k.replace("_", "-")
        if opt not in known:
            left.append(opt)
            continue
        args += [opt, "on" if v is True else str(v)]
    args += ["--researcher-model", "local"] + (["--supervisor-model", "local"] if f.get("arm") == "supervised" else [])
    return args, left


def body_args(body_file, meta):
    """loop.py's flags as the server makes them from a start body (control.start_session, nothing started), the session's own brief in it."""
    body = {**json.loads(Path(body_file).read_text()), "brief": meta["brief"]}
    body.pop("session", None)
    got = common.server({"replay": body}).get("replay") or {}
    if not got.get("cmd"):
        raise SystemExit(f"the server refused the body: {got.get('refused') or got}")
    cmd = got["cmd"]
    i = next(i for i, c in enumerate(cmd) if str(c).endswith("loop.py"))
    args = [str(c) for c in cmd[i + 1:]]
    if "--session" in args:
        j = args.index("--session")
        del args[j:j + 2]
    return args


def merged(args, flags):
    """args with each given flag put over its earlier value."""
    out = list(args)
    for k, v in flags:
        while k in out:
            j = out.index(k)
            del out[j:j + 2]
        out += [k, v]
    return out


def replay(scr, sid, own, flags):
    t_all = time.time()
    if own.get("harness"):
        common.TREE = Path(own["harness"]).resolve()
    loop, tools, rdma = common.setup(scr)
    import instruments, network  # noqa: E401
    hdirs = (str(Path(loop.__file__).parent), str(Path(loop.__file__).resolve().parent))
    meta = json.loads((REAL / "sessions" / sid / "session.json").read_text())
    print(f"CRASH REPLAY {sid} (brief {meta['brief']}), harness {common.TREE / 'harness'}", flush=True)
    known = known_flags(loop)
    unknown = [k for k, _ in flags if k not in known]
    if unknown:
        print(f"  this tree's loop.py does not know {', '.join(unknown)}: nothing was replayed")
        print("RESULT FAIL (unknown flag)")
        return {"sid": sid, "result": "FAIL", "why": "unknown flag " + ", ".join(unknown)}
    if own.get("body"):
        base, left = body_args(own["body"], meta), []
        print(f"  base flags: from {own['body']} (made by control.py), brief {meta['brief']} (the session's own)")
    else:
        base, left = own_args(meta, known)
        print("  base flags: the session's own (session.json)" + (f"; not known to this tree, left out: {', '.join(left)}" if left else ""))
    args = merged(base, flags) + ["--session", sid]
    print(f"  loop.py {' '.join(args)}", flush=True)
    store = Store(sid, tools)
    store.stored_finish, store.cut_twice = own.get("stored-finish") == "on", own.get("cut-twice") == "on"
    if store.stored_finish or store.cut_twice:
        print(f"  answers come with their stored finish_reason{'; a cut researcher answer is given twice' if store.cut_twice else ''}", flush=True)
    stored_by = collections.Counter(c[0] for c in store.calls)
    print(f"  stored: {meta.get('turns')} turns, {meta.get('simulations')} simulations, {len(store.calls)} calls ({', '.join(f'{v} {k}' for k, v in stored_by.items())}), "
          f"report {meta.get('report')}, ended: {meta.get('how')}", flush=True)
    cap = int(meta.get("turns") or 0) + EXTRA_TURNS

    # the model: each call answered from the store
    given = json.loads(Path(own["given"]).read_text()) if own.get("given") else {}   # --given
    queue, asked = [], []
    orig_together = loop.called_together

    def together(specs):   # calls made together: their steps, in order (with a scripted ask they are asked one after another)
        queue[:] = [(s[0], s[8]) for s in specs]
        try:
            return orig_together(specs)
        finally:
            queue.clear()

    def ask(model, system, user, schema, draft, temperature, max_tokens):
        step = queue.pop(0)[1] if queue else loop.CALLS.get("step")
        agent = "supervisor" if loop.is_sup(system) else "judge" if system == getattr(loop, "JUDGE", None) else "researcher"
        turn = loop.CALLS.get("turn")
        if (turn or 0) > cap:
            raise loop.ModelServerError(f"crash replay: turn {turn} is past the stored session's {meta.get('turns')} turns + {EXTRA_TURNS}")
        if agent == "supervisor" and (step or {}).get("step") in given:   # --given: an answer for a step the stored session never asked
            got = given[step["step"]]
            content, how, finish = json.dumps(got.pop(0) if isinstance(got, list) and len(got) > 1 else got[0] if isinstance(got, list) else got), "given", "stop"
        elif agent == "researcher" and (step or {}).get("step") == "reply" and (turn or 0) > int(meta.get("turns") or 0):
            # past the stored turns (a replay that went another way): the stored final report in a last turn, else an empty answer, so that the
            # loop comes to its own end (three unusable turns, then a turn for the report only) instead of going round on old answers
            last = "THIS IS THE LAST TURN" in user or own.get("report-again") == "on"   # --report-again on: in every turn
            content = next((c[6] for c in reversed(store.calls) if c[0] == "researcher" and c[2] == "reply"), "") if last else ""
            how = "fallback: past the stored turns, " + ("the stored final reply" if last else "an empty answer")
            finish = "stop"
        else:
            content, how = store.answer(agent, turn, step)
            finish = store.finish()
        filled = []
        if content is None:
            content = json.dumps(made(schema))
        else:
            try:
                d = json.loads(content)
            except ValueError:
                d = None
            if isinstance(d, dict):
                d = complete(d, schema, "", filled)
                if filled:
                    content = json.dumps(d, ensure_ascii=False)
        st = step or {}
        if own.get("requests") and agent == "supervisor" and st.get("step") in ("still_missing", "agree_to_end", "card"):   # --requests: the request as handed to the model
            with open(own["requests"], "a") as fh:
                fh.write(json.dumps({"session": sid, "agent": agent, "turn": turn, "step": st, "system": system, "user": user, "schema": schema, "draft": draft,
                                     "temperature": temperature, "max_tokens": max_tokens}) + "\n")
        if own.get("forms"):   # --forms: the answer form as handed to the model
            with open(own["forms"], "a") as fh:
                fh.write(json.dumps({"agent": agent, "turn": turn, "step": st, "schema": schema}) + "\n")
        asked.append({"agent": agent, "turn": turn, "step": st.get("step"), "about": st.get("about"), "round": st.get("round"), "how": how, "filled": filled, "finish": finish})
        return content, "", finish, {"completion_tokens": 0}

    class Models:
        def json(self):
            return {"data": [{"id": "replay"}]}

    class NoRequests:   # loop's requests: the model server's list of models only
        def get(self, url, *a, **k):
            if str(url).endswith("/models"):
                return Models()
            return guard("network")(url)

        def post(self, url, *a, **k):
            return guard("network")(url)

    loop.ask, loop.called_together = ask, together
    loop.count_tokens = lambda model, text: len(text) // 3
    loop.requests = NoRequests()

    # the simulator: each run answered from the stored runs
    sims = collections.Counter()

    def run_many(param_sets, structures=None, probe=None, fixed=None):
        RUNS = tools._runs()
        first = max([int(p.name[1:]) for p in RUNS.iterdir() if re.fullmatch(r"r\d{3}", p.name)], default=0) + 1
        out = []
        for i, params in enumerate(param_sets):
            clean, clamps = tools.clamp(params)
            if fixed and fixed[i]:
                clean = {**clean, **fixed[i]}
            rid = f"r{first + i:03d}"
            d = RUNS / rid
            d.mkdir()
            net = network.apply(tools.BRIEF["topology"], structures[i], (tools.BRIEF.get("structure") or {}).get("new_link")) if structures and structures[i] else None
            tools.command(tools.options(clean), d, topology=net)   # writes params.json as a real run does; nothing is started
            src, how = store.match_run(json.loads((d / "params.json").read_text()) if (d / "params.json").is_file() else tools.options(clean), rid)
            res = {"id": rid, "params": clean, "clamped": clamps, "seconds": 0.0, **({"topology": net} if net else {})}
            sims[how] += 1
            if src is None or not (src / "metrics.json").is_file():
                out.append({**res, **({"probe_same": None} if probe else {}), "error": f"crash replay: no stored run answers {rid}"})
                continue
            if not (d / "params.json").is_file():
                shutil.copyfile(src / "params.json", d / "params.json")
            plain_files(tools, src, d)
            if probe:
                c, j, phow = stored_probe(tools, src, probe)
                sims[f"its listening probe: {phow}"] += 1
                if c is not None:
                    shutil.copyfile(c, d / "probe.csv")
                    if j.is_file():
                        shutil.copyfile(j, d / "probe.json")
                res["probe_same"] = c is not None
            res.update(metrics=tools.shown(json.loads((d / "metrics.json").read_text())), used=json.loads((d / "params.json").read_text()))
            with (RUNS / "index.json").open("a") as f:
                f.write(json.dumps({"id": rid, "params": res["used"], "metrics": res["metrics"]}) + "\n")
            out.append(res)
        return out

    class Sub:   # tools' subprocess: a probe run answered from the stored probe record; nothing else may start
        PIPE, STDOUT, DEVNULL, TimeoutExpired, CompletedProcess = subprocess.PIPE, subprocess.STDOUT, subprocess.DEVNULL, subprocess.TimeoutExpired, subprocess.CompletedProcess
        Popen = staticmethod(guard("process"))

        @staticmethod
        def run(cmd, cwd=None, **k):
            step = next((float(c.split("=", 1)[1]) for c in cmd if str(c).startswith("--probe=")), None)
            rid = next((str(c).split("=", 1)[1] for c in cmd if str(c).startswith("--name=")), None) or (Path(cwd).parent.name if cwd else None)
            src = store.map.get(rid)
            if step is None or src is None:
                return guard("process")(cmd)
            plain_files(tools, src, Path(cwd))   # the run again: its own files as stored, and the stored probe record
            c, j, how = stored_probe(tools, src, step)
            sims[f"probe asked: {how}"] += 1
            if c is None:
                return subprocess.CompletedProcess(cmd, 1, "", "crash replay: no stored probe record of this run")
            shutil.copyfile(c, Path(cwd) / "probe.csv")
            if j.is_file():
                shutil.copyfile(j, Path(cwd) / "probe.json")
            return subprocess.CompletedProcess(cmd, 0, "", "")

    tools.run_many, tools.subprocess = run_many, Sub

    # the instrument: its build and runs answered from the stored outcomes
    def prove(name, code, every, reproduces, run_dirs, same_files, *a, **k):
        ids = [i for i, b in store.instr.items() if b.get("code") == code] or ([name] if name in store.instr else [])
        iid = name if name in ids else ids[0] if ids else None
        outs = store.proofs.get(iid) or []
        build = next((o["build"] for o in outs if o.get("build")), None)
        if build is None:
            sims["instrument: no stored build"] += 1
            store.notes.append(("instrument", f"{name}: no stored build of this code; answered as not built"))
            return {"build": "crash replay: no stored build of this instrument (no compiler runs here)", "runs": []}
        if build != "ok":
            sims["instrument: stored build failed"] += 1
            return {"build": build, "runs": []}
        runs = []
        for d in map(Path, run_dirs):
            got = next((dict(r) for o in reversed(outs) for r in o.get("runs") or [] if r.get("run") == d.name), None)
            src = store.map.get(d.name)
            if got is None:
                sims["instrument run: none stored"] += 1
                store.notes.append(("instrument", f"{name} on {d.name}: never run there in the stored session; answered as not kept"))
                runs.append({"run": d.name, "kept": False, "why": "crash replay: no stored run of this instrument on this simulation"})
                continue
            if got.get("kept"):
                if src is None or not (src / f"{iid}.csv").is_file():
                    got.update(kept=False, why="crash replay: its stored record is missing")
                    sims["instrument run: record missing"] += 1
                else:
                    shutil.copyfile(src / f"{iid}.csv", d / f"{name}.csv")
                    if (src / f"{iid}.json").is_file():
                        shutil.copyfile(src / f"{iid}.json", d / f"{name}.json")
            sims["instrument run: stored"] += 1
            runs.append(got)
        return {"build": "ok", "runs": runs}

    instruments.prove = prove
    instruments.build = instruments.run = guard("instrument build or run")
    guards()

    # the exceptions of the kinds a bug raises that the harness swallows itself (handled in its code and not raised again), where raised and caught
    seen = {}   # id -> [the exception (kept, so its id is not reused), what is said of it, passed on]
    mon = sys.monitoring
    tool_id = next(i for i in range(6) if mon.get_tool(i) is None)

    def line_at(code, offset):   # the handler's first line (its first instruction may have none)
        lines = [(s, ln) for s, _e, ln in code.co_lines() if ln is not None]
        return next((ln for s, ln in lines if s >= offset), lines[-1][1] if lines else None)

    def handled(code, offset, exc):
        if isinstance(exc, PROG_ERRORS) and code.co_filename.startswith(hdirs):
            tb = traceback.extract_tb(exc.__traceback__)
            seen[id(exc)] = [exc, {"type": type(exc).__name__, "text": str(exc)[:200], "raised": f"{Path(tb[-1].filename).name}:{tb[-1].lineno} {tb[-1].name}" if tb else "?",
                                   "caught": f"{Path(code.co_filename).name}:{line_at(code, offset)} {code.co_name}", "turn": loop.CALLS.get("turn"),
                                   "tb": "".join(traceback.format_list(tb[-6:]))}, False]

    def passed(code, offset, exc):   # raised again (an except that raises, a finally, a with): not swallowed there
        x = seen.get(id(exc))
        if x is not None and x[0] is exc:
            x[2] = True
    E = mon.events
    mon.use_tool_id(tool_id, "crash_replay")
    mon.register_callback(tool_id, E.EXCEPTION_HANDLED, handled)
    mon.register_callback(tool_id, E.RERAISE, passed)
    mon.register_callback(tool_id, E.RAISE, passed)
    mon.set_events(tool_id, E.EXCEPTION_HANDLED | E.RERAISE | E.RAISE)

    # the run
    sys.argv = ["loop.py", *args]
    out_log = scr / "loop_stdout.txt"
    escaped, t0 = None, time.time()
    try:
        with out_log.open("w") as f, contextlib.redirect_stdout(f), contextlib.redirect_stderr(f):
            loop.main()
    except SystemExit as e:   # loop.py's own refusal of its flags (ap.error): its last line says why
        said = [l for l in out_log.read_text().splitlines() if l.strip()]
        escaped = ("SystemExit", f"loop.py stopped (exit {e.code}): {said[-1].strip() if said else e}", "")
    except BaseException as e:
        escaped = (type(e).__name__, str(e)[:300], traceback.format_exc())
    secs = time.time() - t0
    mon.set_events(tool_id, 0)
    mon.free_tool_id(tool_id)

    # what came out
    sdir = tools.SESSIONS / sid
    rm = json.loads((sdir / "session.json").read_text()) if (sdir / "session.json").is_file() else {}
    how = rm.get("how")
    rep = (sdir / "report.json").is_file()
    print(f"  replay: {rm.get('turns')} turns, {rm.get('simulations')} simulations, report {rm.get('report') if rep else 'none'}, ended: {how}   ({secs:.1f} s)")
    fb = [x for x in asked if x["how"].startswith("fallback")]
    other = [x for x in asked if x["how"] == "stored, another id"]
    filled = [x for x in asked if x["filled"]]
    print(f"  calls: {len(asked)} asked ({', '.join(f'{v} {k}' for k, v in collections.Counter(x['agent'] for x in asked).items())}): "
          f"{len(asked) - len(fb)} from the store ({len(other)} of them by turn and step, not by id), {len(fb)} fallbacks; "
          f"{len(filled)} answers with fields filled from the format; stored calls never asked: {len(store.calls) - len(store.used)}")
    for x in fb + other:
        print(f"    {x['how']}: {x['agent']} turn {x['turn']} {x['step']}" + (f" {x['about']}" if x["about"] else "") + (f" round {x['round']}" if x["round"] else ""))
    for x in filled:
        print(f"    filled: {x['agent']} turn {x['turn']} {x['step']}: {', '.join(x['filled'][:8])}")
    print(f"  simulations answered: {', '.join(f'{v} {k}' for k, v in sims.items()) or 'none'}")
    for kind, text in store.notes:
        print(f"    {kind}: {text}")
    same, first = 0, None
    if (sdir / "ledger.jsonl").is_file():
        mine, theirs = stored_records(sdir / "ledger.jsonl"), store.ledger
        canon = lambda r: json.dumps({k: r.get(k) for k in ("id", "turn", "type", "parent", "by", "body")}, sort_keys=True)
        for a, b in zip(mine, theirs):
            if canon(a) == canon(b):
                same += 1
            elif first is None:
                keys = sorted(k for k in set(a.get("body") or {}) | set(b.get("body") or {}) if (a.get("body") or {}).get(k) != (b.get("body") or {}).get(k)) if a["id"] == b["id"] else []
                first = f"{a['id']} {a['type']} (stored: {b['id']} {b['type']})" + (f", body differs in {', '.join(keys[:6])}" if keys else "")
        print(f"  records (drafts left out): {same} of the replay's {len(mine)} the same as the stored ledger's {len(theirs)}; first difference: {first or 'none'}")
    caught = [x[1] for x in seen.values() if not x[2]]
    dist = collections.OrderedDict()
    for c in caught:
        dist.setdefault((c["type"], c["raised"], c["caught"]), []).append(c)
    print(f"  exceptions of the kinds a bug raises ({', '.join(e.__name__ for e in PROG_ERRORS[:5])}, ...) that the harness caught and did not raise again: {len(caught)}"
          + (f", {len(dist)} distinct (each is handled by design or hides a fault: read them):" if caught else ""))
    for (ty, raised, at), cs in dist.items():
        print(f"    {ty} x{len(cs)} (turns {sorted({c['turn'] for c in cs}, key=lambda t: t or 0)}): {cs[0]['text'][:120]!r}; raised {raised}; caught {at}")
        print("      " + cs[0]["tb"].rstrip().replace("\n", "\n      "))
    print(f"  blocked: {'; '.join(BLOCKED) if BLOCKED else 'nothing (no process, no network)'}; sleeps stubbed: {len(SLEPT)}")
    if escaped:
        print(f"  EXCEPTION ESCAPED: {escaped[0]}: {escaped[1]}")
        if escaped[2]:
            print("    " + escaped[2].rstrip().replace("\n", "\n    "))
    capped = how == "model server error" and any("crash replay: turn" in str(r.get("body", {}).get("text")) for r in stored_records(sdir / "ledger.jsonl")[-3:]) if (sdir / "ledger.jsonl").is_file() else False
    ok = escaped is None and how is not None and how != "model server error" and not str(how).startswith("harness error") and how != "stopped from outside"
    first_fb = min((x["turn"] or 0 for x in fb), default=None)
    why = "" if ok else ("loop.py refused its flags" if escaped and escaped[0] == "SystemExit" and not rm else f"{escaped[0]} escaped" if escaped else
                         f"no exception escaped, but the loop did not end within {cap} turns" + (f" (fallbacks from turn {first_fb})" if first_fb is not None else "") if capped else f"ended: {how}")
    print(f"  time: {secs:.1f} s in the loop, {time.time() - t_all:.1f} s in all")
    print(f"RESULT {'PASS' if ok else 'FAIL'}" + (f" ({why})" if why else ""), flush=True)
    return {"sid": sid, "result": "PASS" if ok else "FAIL", "why": why, "turns": [rm.get("turns"), meta.get("turns")], "sims": [rm.get("simulations"), meta.get("simulations")],
            "calls": [len(asked) - len(fb), len(fb)], "filled": len(filled), "report": rep, "how": how, "same": [same, len(store.ledger)], "caught": len(caught), "seconds": round(secs, 1),
            "replies": {str(t): n for t, n in sorted(collections.Counter(x["turn"] for x in asked if x["agent"] == "researcher" and x["step"] == "reply").items(), key=lambda kv: kv[0] or 0)},
            "cut_replies": {str(t): n for t, n in sorted(collections.Counter(x["turn"] for x in asked if x["agent"] == "researcher" and x["step"] == "reply" and x["finish"] == "length").items(), key=lambda kv: kv[0] or 0)}}


def main():
    scr, sids, own, flags = parse(sys.argv)
    if len(sids) == 1:
        s = replay(scr, sids[0], own, flags)
        print("SUMMARY " + json.dumps(s))
        sys.exit(0 if s["result"] == "PASS" else 1)
    rows = []
    for sid in sids:   # each session in a process of its own: the loop's switches and caches are module state
        p = subprocess.Popen([sys.executable, "-I", str(HERE), str(scr / sid), sid] + [x for k, v in own.items() for x in (f"--{k}", v)] + [x for kv in flags for x in kv],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        last = None
        for line in p.stdout:
            if line.startswith("SUMMARY "):
                last = json.loads(line[8:])
            else:
                print(line, end="", flush=True)
        p.wait()
        rows.append(last or {"sid": sid, "result": "FAIL", "why": f"the replay process ended with exit {p.returncode} and no summary"})
        print()
    print(f"{'session':8} {'result':6} {'turns r/s':10} {'sims r/s':9} {'calls store/fallback':21} {'report':6} {'records same':13} {'caught':6} {'seconds':7}")
    for r in rows:
        print(f"{r['sid']:8} {r['result']:6} {'/'.join(map(str, r.get('turns') or ['-'])):10} {'/'.join(map(str, r.get('sims') or ['-'])):9} {'/'.join(map(str, r.get('calls') or ['-'])):21} "
              f"{str(r.get('report', '-')):6} {'/'.join(map(str, r.get('same') or ['-'])):13} {str(r.get('caught', '-')):6} {str(r.get('seconds', '-')):7}" + (f"  {r['why']}" if r.get("why") else ""))
    bad = [r["sid"] for r in rows if r["result"] != "PASS"]
    print(f"\nRESULT {'PASS' if not bad else 'FAIL (' + ', '.join(bad) + ')'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
