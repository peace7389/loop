"""Score and file a finished autopilot session without a conversation (the operator, 12-18, decision 5: "Scoring and filing must not wait
for a conversation: have the runner score and file each session when it ends, so only reviews and design need you").
The runner starts this in the background when it has started the next session, or when it pauses for a session that has a report. It
never delays a start; a failure is written to the runner's log (checks/autopilot/runner.log) and left for a person. Off unless
checks/autopilot/filing.json says {"on": true} (the runner reads that; the other keys, below, are read here).
For a session with a report, in order; a step already done is skipped, a stored verdict is never overwritten:
  1. build_blind.py: the blind input blind/R###.json and its name in blind/map.json;
  2. one blind scorer: headless Claude Code (claude -p) with only the Read tool, allowed to read only KEY.md (KEY_length.md for the
     hold-out) and the one R file, in an empty working folder, with the account's own sign-in; the prompt is scorer_prompt_main.txt or
     scorer_prompt_holdout.txt (the 12-18 scorers' prompts word for word, R### standing for the name);
  3. the verdict, its sums checked, as blind/scores/R###.json (an answer that fails the checks goes to ~/research/tools/autopilot/unchecked/);
  4. the direct counts of decision 1 as one line of checks/autopilot/counts.jsonl;
  5. a HISTORY.md row, the session's row in plans/autopilot.md (its "started" row replaced) and the next session's "started" row; a
     commit of only those three files (retried while another commit holds the index) and a push.
Records only: the ledger's draft records are skipped by type; drafts.jsonl, calls.jsonl and live_call.json are never opened.
    python3 -I file_session.py SID [NEXT_SID NEXT_PID]
    python3 -I file_session.py --counts SID      (the direct counts only, printed; nothing written)
Settings for the checks only: FILE_PROJECT (the repo), FILE_BLIND (the blind folder build_blind writes to and the scores go to),
FILE_UNCHECKED, FILE_SCORER (a stand-in command for claude), FILE_GIT_TRIES."""
import fcntl, json, os, re, shlex, shutil, signal, subprocess, sys, tempfile, time
from pathlib import Path

P = Path(os.environ.get("FILE_PROJECT", Path.home() / "project"))
A, OUT = P / "checks/autopilot", P / "checks/autopilot/filing"
HERE = Path(__file__).resolve().parent
REAL_BLIND = Path("/home/chunguck.kim/research/tools/autopilot/blind")   # the folder the prompts name
BLIND = Path(os.environ.get("FILE_BLIND", REAL_BLIND))
UNCHECKED = Path(os.environ.get("FILE_UNCHECKED", "/home/chunguck.kim/research/tools/autopilot/unchecked"))   # not under the repo: the live server gives checks/ to the network
PY = "/home/chunguck.kim/miniforge3/bin/python3"
MAIN, HOLDOUT = "long-cable-compare-3", "long-cable-length"
VALUE = {"yes": 1, "partly": 0.5, "no": 0, "not run": 0}
FIELDS = ("point", "report_only", "with_b", "quote_report", "quote_b", "why")
FILES = ("HISTORY.md", "plans/autopilot.md", "checks/autopilot/counts.jsonl")
# the 12-18 scorers were subagents (model opus) of a session at effort max; claude -p on that model and effort
DEFAULTS = {"model": "claude-opus-5-5", "effort": "max", "timeout_s": 1800, "max_budget_usd": 10, "push": True,
            "claude": "/home/chunguck.kim/.local/bin/claude"}


class Failed(Exception):
    pass


def log(text):
    """One line to the runner's log (the place a person looks) and to this filing's own log (stdout)."""
    line = f"{time.strftime('%m-%d %H:%M:%S')} {text}"
    print(line, flush=True)
    fd = os.open(A / "runner.log", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a") as f:
        f.write(line + "\n")


def say(text):
    print(f"{time.strftime('%H:%M:%S')} {text}", flush=True)


def settings():
    try:
        got = json.loads((A / "filing.json").read_text())
    except (OSError, ValueError):
        got = {}
    return {**DEFAULTS, **{k: v for k, v in (got if isinstance(got, dict) else {}).items() if k in DEFAULTS}}


def ledger(d):
    """The session's ledger records, draft records skipped by type."""
    out = []
    with open(d / "ledger.jsonl") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                if r.get("type") not in ("draft", "scratch"):
                    out.append(r)
    return out


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def same(a, b):
    na, nb = num(a), num(b)
    return na == nb if na is not None and nb is not None else str(a) == str(b)


def short(x):
    n = num(x)
    return f"{n:.3f}".rstrip("0").rstrip(".") if n is not None and not isinstance(x, str) else str(x)


def sc(x):
    """A score as the tables write it: 2.0, 5.5."""
    return f"{float(x):.1f}" if num(x) is not None else "?"


# ---- the direct counts (decision 1) ----

def runs_of(L):
    """Each simulation the session ran, once (a repeat returns the same run): {run_id: (params, metrics, fixed_changed, turn)}."""
    out = {}
    for r in L:
        if r["type"] == "simulation":
            b = r["body"]
            out.setdefault(b.get("run_id"), (b.get("params") or {}, b.get("metrics") or {}, b.get("fixed_changed"), r.get("turn")))
    return out


def switches(meta):
    return sorted(k for k, v in (meta.get("flags") or {}).items() if v is True or v == "on")


def counts(sid, verdict=None, name=None):
    """The counts the operator judges a setup by (12-18, decision 1), from the verdict and the records."""
    d = P / "sessions" / sid
    meta = json.loads((d / "session.json").read_text())
    L = ledger(d)
    reps = [r["body"] for r in L if r["type"] == "report"]
    rep = reps[-1] if reps else None
    runs = runs_of(L)
    mine = {k: v for k, v in runs.items() if v[3] != 0}   # turn 0: the harness's own first run (--baseline), not one of the budget's
    V = {r["id"]: r["body"] for r in L if r["type"] == "verdict"}
    looks = [r["body"] for r in L if r["type"] == "review" and r["body"].get("gate") == "test_look"]
    ends = [r["body"] for r in L if r["type"] == "findings_end"]
    fs = (ends[-1].get("findings") or []) if ends else []
    c = {"session": sid, "brief": meta.get("brief"), "started": meta.get("started"), "ended": meta.get("ended"), "how": meta.get("how"),
         "turns": meta.get("turns"), "report": rep is not None, "blind": name}
    if verdict:
        pts = verdict.get("points") or []
        c.update(score=verdict.get("score"), score_with_b=verdict.get("score_with_b"), out_of=len(pts),
                 points={"report_only": [p.get("report_only") for p in pts], "with_b": [p.get("with_b") for p in pts]})
        if meta.get("brief") == MAIN and len(pts) >= 5:   # drops before 100 ms (3) and ECMP (5)
            c["point3"] = {"report_only": pts[2].get("report_only"), "with_b": pts[2].get("with_b")}
            c["point5"] = {"report_only": pts[4].get("report_only"), "with_b": pts[4].get("with_b")}
    pred = (rep or {}).get("prediction")
    if isinstance(pred, dict) and num(pred.get("value")) is not None:
        case, out, v = pred.get("params") or {}, pred.get("output") or "goodput_frac", num(pred.get("value"))
        hits = []
        for rid, (pa, me, _fx, _t) in runs.items():
            if isinstance(case, dict) and case and all(same(pa.get(k), x) for k, x in case.items()):
                continue   # the predicted case itself, run after all: not another run
            g = num(me.get(out))
            if g is not None and abs(g - v) <= 0.001:
                hits.append({"run": rid, "value": g, "case": {k: pa.get(k) for k in case} if isinstance(case, dict) else None})
        c["prediction"] = {"value": pred.get("value"), "output": out, "case": case, "equals_another_run": bool(hits), "runs": hits}
    else:
        c["prediction"] = None
    c.update(tests=len(V), refuted=sum(1 for v in V.values() if v.get("result") == "refuted"),
             failed_only_on_pass_mark=sum(1 for b in looks if b.get("decides") == "prediction" and (V.get(b.get("verdict")) or {}).get("result") == "refuted"),
             findings=len(fs), findings_closed=sum(1 for f in fs if f.get("status") == "closed"),
             simulations=len(mine), fixed_changed=sum(1 for v in mine.values() if v[2]), switches=switches(meta))
    return c


def run_number(c, lines):
    """This session's place among the sessions of its brief in counts.jsonl (s088 on) that ran exactly its switches (a person's "the
    kept setup's Nth run" may count differently)."""
    return 1 + sum(1 for x in lines if x.get("session") != c["session"] and x.get("brief") == c["brief"] and x.get("switches") == c["switches"]
                   and int(x["session"][1:]) < int(c["session"][1:]))


def read_counts():
    f = A / "counts.jsonl"
    return [json.loads(l) for l in f.read_text().splitlines() if l.strip()] if f.is_file() else []


# ---- 1-3: blind input, scorer, verdict ----

def blind_name(sid):
    mp = BLIND / "map.json"
    return json.loads(mp.read_text()).get(sid) if mp.is_file() else None


def build_blind(sid):
    scr = tempfile.mkdtemp(prefix="scr_file_")   # build_blind.py wipes the folder it is given and builds a scratch home there
    try:
        r = subprocess.run([PY, "-I", str(HERE / "build_blind.py"), str(Path(scr) / "scr_blind"), sid], capture_output=True, text=True,
                           timeout=900, env={**os.environ, "BLIND_OUT": str(BLIND)})
    finally:
        shutil.rmtree(scr, ignore_errors=True)
    if r.returncode:
        raise Failed(f"build_blind.py exited {r.returncode}: {' '.join((r.stderr or r.stdout).split())[-300:]}")
    name = blind_name(sid)
    if not (name and (BLIND / f"{name}.json").is_file()):
        raise Failed("build_blind.py wrote no input for it")
    say(f"blind input {name}: {r.stdout.strip()[:300]}")
    return name


def scorer_command(s, key, inp):
    """claude -p: the one model, only the Read tool, allowed to read the two files and nothing else (any other read would need a
    permission no one can give here: dontAsk, no prompts), no settings, CLAUDE.md, memory, MCP servers, skills or hooks of the account.
    Each file is allowed by its path as the prompt writes it and by its real path: ~/research is a link to /research/silbmark/..., and a
    read through a linked folder is refused unless both are allowed (tried 12-18 on decoy files)."""
    allowed = [f"Read(/{x})" for f in (key, inp) for x in dict.fromkeys((str(f), os.path.realpath(f)))]
    return [s["claude"], "-p", "--model", s["model"], *(["--effort", s["effort"]] if s.get("effort") else []), "--output-format", "json",
            "--tools", "Read", "--allowedTools", *allowed, "--permission-mode", "dontAsk", "--permission-prompts", "none",
            "--setting-sources", "project", "--strict-mcp-config", "--safe-mode", "--disable-slash-commands", "--no-session-persistence",
            "--max-budget-usd", str(s["max_budget_usd"])]


def call(cmd, prompt, timeout):
    """One headless call in an empty private working folder; the prompt on stdin (the tool lists take every word after them)."""
    work = tempfile.mkdtemp(prefix="scorer_")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC"))}   # not a child of a Claude Code session; the account's sign-in
    t0 = time.time()
    try:
        p = subprocess.Popen(cmd, cwd=work, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
        try:
            out, err = p.communicate(prompt, timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.communicate()
            raise Failed(f"the scorer gave no answer within {timeout} s (stopped)")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if p.returncode:
        raise Failed(f"the scorer exited {p.returncode}: {' '.join((err or out or '').split())[-300:]}")
    return out, time.time() - t0


def parse_verdict(text):
    t = (text or "").strip()
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j < i:
        raise Failed("the scorer's answer holds no JSON object")
    try:
        return json.loads(t[i:j + 1])
    except ValueError as e:
        raise Failed(f"the scorer's answer is not JSON ({e})")


def problems(v, name, n):
    """What makes a verdict unusable: not the stored format (name, n points in order with their six fields, the two sums) or sums
    that do not add up."""
    if not isinstance(v, dict):
        return ["not a JSON object"]
    out = [] if v.get("name") == name else [f"name {v.get('name')!r}, not {name}"]
    pts = v.get("points")
    if not (isinstance(pts, list) and len(pts) == n and all(isinstance(p, dict) for p in pts)):
        return out + [f"not {n} points"]
    if [p.get("point") for p in pts] != list(range(1, n + 1)):
        out.append("points not numbered 1 to n in order")
    for p in pts:
        miss = [f for f in FIELDS if f not in p]
        if miss:
            out.append(f"point {p.get('point')} lacks {miss}")
        for k in ("report_only", "with_b"):
            if p.get(k) not in VALUE:
                out.append(f"point {p.get('point')} {k} is {p.get(k)!r}")
    if not out:
        for k, s in (("report_only", "score"), ("with_b", "score_with_b")):
            if num(v.get(s)) is None or abs(sum(VALUE[p[k]] for p in pts) - num(v.get(s))) > 1e-9:
                out.append(f"{s} {v.get(s)!r} is not the sum of its points ({sum(VALUE[p[k]] for p in pts)})")
    return out


def score(name, holdout, s):
    """One blind scorer on blind input name: (verdict, what the call cost)."""
    prompt = (HERE / f"scorer_prompt_{'holdout' if holdout else 'main'}.txt").read_text().replace("R###", name)
    key, inp = REAL_BLIND / ("KEY_length.md" if holdout else "KEY.md"), REAL_BLIND / f"{name}.json"
    if f"{key} :" not in prompt or f"{inp} :" not in prompt:
        raise Failed("the prompt does not name the key and the input it allows")
    cmd = shlex.split(os.environ["FILE_SCORER"]) if os.environ.get("FILE_SCORER") else scorer_command(s, key, inp)
    out, secs = call(cmd, prompt, int(s["timeout_s"]))
    try:
        res = json.loads(out)
    except ValueError:
        raise Failed(f"the scorer's output is not JSON: {' '.join(out.split())[:200]}")
    meta = {"seconds": round(secs, 1), "cost_usd": res.get("total_cost_usd"), "turns": res.get("num_turns"),
            "models": sorted((res.get("modelUsage") or {}).keys()), "denied": len(res.get("permission_denials") or [])}
    if res.get("is_error") or res.get("subtype") != "success":
        raise Failed(f"the scorer ended with {res.get('subtype')!r} ({meta})")
    try:
        v = parse_verdict(res.get("result"))
        bad = problems(v, name, 7 if holdout else 5)
    except Failed as e:
        bad = [str(e)]
    if bad:   # the answer is kept for a person, outside the repo (it may quote the key); never filed
        UNCHECKED.mkdir(mode=0o700, parents=True, exist_ok=True)
        keep = UNCHECKED / f"{name}.{time.strftime('%Y%m%d-%H%M%S')}.json"
        fd = os.open(keep, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps({"answer": res.get("result"), "call": meta, "refused_reads": res.get("permission_denials")}, ensure_ascii=False))
        raise Failed(f"the verdict fails its checks ({'; '.join(bad)[:300]}; the call: {meta}); kept in {keep}, not filed")
    return v, meta


def save_verdict(v, name):
    (BLIND / "scores").mkdir(exist_ok=True)
    fd = os.open(BLIND / "scores" / f"{name}.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)   # never over a stored verdict
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(v, ensure_ascii=False) + "\n")


# ---- 5: the rows ----

def setting_text(d):
    return ", ".join(f"{k} {v}" for k, v in d.items()) if isinstance(d, dict) else str(d)[:120]


def measured_at(rec, beside, runs):
    """The goodput of the run with the recommended settings (and the settings beside it), when one ran."""
    for pa, me, fx, _t in runs.values():
        if all(same(pa.get(k), v) for k, v in rec.items()) and all(same(pa.get(b["setting"]), b.get("value")) for b in beside) \
                and set(fx or {}) <= {b["setting"] for b in beside}:
            return num(me.get("goodput_frac"))
    return None


def recommendation_text(rep, runs):
    rec = rep.get("recommendation") if isinstance(rep.get("recommendation"), dict) else {}
    beside = [b for b in (rep.get("beyond_brief") or []) if isinstance(b, dict) and b.get("setting")]
    t = setting_text(rec) + (" with " + ", ".join(f"{b['setting']} {b.get('value')}" for b in beside) + " beside it" if beside else "")
    g = measured_at(rec, beside, runs) if rec else None
    return t + (f" ({short(g)})" if g is not None else "")


def counts_text(c):
    p = c.get("prediction")
    hit = (f"prediction {short(p['value'])} = another run's number ({', '.join(h['run'] + ' ' + short(h['value']) for h in p['runs'])})"
           if p and p["equals_another_run"] else "prediction not another run's number" if p else "no prediction")
    pts = (f"point 3 {c['point3']['report_only']} ({c['point3']['with_b']}), point 5 {c['point5']['report_only']} ({c['point5']['with_b']}); "
           if c.get("point3") else "")
    return (f"{pts}{hit}; {c['failed_only_on_pass_mark']} of {c['tests']} tests failed only on their pass mark; {c['findings_closed']} of "
            f"{c['findings']} findings closed; {c['fixed_changed']} of {c['simulations']} simulations changed a fixed setting")


def setup_text(c, prev):
    """The switches against the autopilot session before it: 'as s117' or 's117 + a, b - c'."""
    if not prev:
        return "switches: " + ", ".join(c["switches"])
    plus, minus = sorted(set(c["switches"]) - set(prev["switches"])), sorted(set(prev["switches"]) - set(c["switches"]))
    return f"as {prev['session']}" if not (plus or minus) else f"{prev['session']}" + (" + " + ", ".join(plus) if plus else "") + (" - " + ", ".join(minus) if minus else "")


def stamp(iso, fmt):
    try:
        return time.strftime(fmt, time.strptime(iso[:19], "%Y-%m-%dT%H:%M:%S"))
    except (TypeError, ValueError):
        return "?"


def history_row(c, rep, runs, s, prev, k):
    hold = c["brief"] == HOLDOUT
    words = "Point " + ", ".join(f"{i} {a}" for i, a in enumerate(c["points"]["report_only"], 1))
    pred = rep.get("prediction") if isinstance(rep.get("prediction"), dict) else {}
    ptext = f"prediction {short(pred.get('value'))} {pred.get('output') or ''} for {setting_text(pred.get('params') or {})}" if pred else "no prediction"
    return (f"| {stamp(c['ended'], '%Y-%m-%d %H:%M')} | **{c['session']}, {'the hold-out' if hold else 'compare-3'} (run {k} of these exact switches "
            f"since s088; {setup_text(c, prev)}), ended: blind {sc(c['score'])}{' of 7' if hold else ''} ({sc(c['score_with_b'])} with the ideas list)** "
            f"({c['turns']} turns, {c['simulations']} simulations; {c['how']}). {words}. Recommendation {recommendation_text(rep, runs)}; {ptext}. "
            f"Direct counts: {counts_text(c)}. Scored and filed by the runner (one blind scorer, {s['model']}). |")


def plan_rows(text, c, rep, runs, prev, k, nxt):
    """plans/autopilot.md: the session's row filed (its 'started' row replaced, or added) and the next session's 'started' row."""
    lines = text.split("\n")
    try:
        top = lines.index("## Sessions")
    except ValueError:
        raise Failed("plans/autopilot.md has no '## Sessions' table")
    rows = [i for i in range(top, len(lines)) if lines[i].startswith("| s")]
    if not rows:
        raise Failed("the sessions table has no rows")
    end = rows[-1]
    while end + 1 < len(lines) and lines[end + 1].startswith("|"):
        end += 1
    numbers = [int(m) for i in rows for m in re.findall(r"\bautopilot (\d+)\b", lines[i])]
    sid, hold = c["session"], c["brief"] == HOLDOUT
    mine = [i for i in rows if lines[i].startswith(f"| {sid} |")]
    old = [x.strip() for x in lines[mine[0]].strip("|").split("|")] if mine else None
    if old and len(old) >= 7 and old[4]:
        filed = None   # already filed (a blind score in its row)
    else:
        n = re.search(r"\bautopilot (\d+)\b", old[5]) if old and len(old) >= 7 else None
        setup = old[2] if old and len(old) >= 7 and old[2] else (f"{setup_text(c, prev)} (run {k})")
        blind = f"{sc(c['score'])} of 7 ({sc(c['score_with_b'])})" if hold else f"{sc(c['score'])} ({sc(c['score_with_b'])})"
        what = (f"{stamp(c.get('started'), '%m-%d %H:%M')}-{stamp(c['ended'], '%H:%M')}, {c['turns']} turns; {', '.join(c['points']['report_only'])}; "
                f"{recommendation_text(rep, runs)}; {counts_text(c)}; filed by the runner")
        filed = (f"| {sid} | {'length (hold-out)' if hold else 'compare-3'} | {setup} | | {blind} | "
                 f"autopilot {n.group(1) if n else (max(numbers) + 1 if numbers else 1)} | {what} |")
    if filed and mine:
        lines[mine[0]] = filed
    elif filed:
        lines.insert(end + 1, filed)
        end += 1
    if nxt and not any(lines[i].startswith(f"| {nxt['session']} |") for i in range(top, len(lines))):
        numbers = [int(m) for i in range(top, end + 1) for m in re.findall(r"\bautopilot (\d+)\b", lines[i])]
        at = next((i for i in range(top, end + 1) if lines[i].startswith(f"| {sid} |")), end)
        lines.insert(at + 1, f"| {nxt['session']} | {'length (hold-out)' if nxt['brief'] == HOLDOUT else 'compare-3'} | {nxt['setup']} | |  | "
                             f"autopilot {max(numbers) + 1 if numbers else 1} | started {nxt['started']} by the runner (pid {nxt['pid']}) |")
    return "\n".join(lines)


# ---- git ----

def git(*args, tries=None):
    """git in the repo; while another commit (the session committer, snap.sh) holds the index, wait and try again."""
    tries = tries or int(os.environ.get("FILE_GIT_TRIES", "40"))
    for i in range(tries):
        r = subprocess.run(["git", "-C", str(P), *args], capture_output=True, text=True, timeout=300)
        if r.returncode == 0 or "index.lock" not in (r.stderr + r.stdout):
            return r
        time.sleep(3)
    return r


def commit(sid, msg, push):
    changed = [f for f in FILES if (P / f).exists()]
    r = git("add", "--", *changed)
    if r.returncode:
        raise Failed(f"git add: {' '.join((r.stderr or r.stdout).split())[-200:]}")
    if git("diff", "--cached", "--quiet", "--", *changed).returncode == 0:
        return None
    r = git("commit", "-q", "-m", msg, "-m", "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>", "--", *changed)
    if r.returncode:
        raise Failed(f"git commit: {' '.join((r.stderr or r.stdout).split())[-200:]}")
    head = git("rev-parse", "--short", "HEAD").stdout.strip()
    if push:
        r = git("push", "-q", "origin", "main")
        if r.returncode:
            log(f"filing {sid}: push failed (the next snapshot's push carries the commit): {' '.join((r.stderr or r.stdout).split())[-200:]}")
    return head


# ---- the whole ----

def next_session(nxt, pid, c):
    try:
        m = json.loads((P / "sessions" / nxt / "session.json").read_text())
    except (OSError, ValueError):
        m = {}
    started = stamp(m.get("started"), "%m-%d %H:%M:%S") if m.get("started") else time.strftime("%m-%d %H:%M:%S")
    setup = setup_text({"switches": switches(m)}, c) if m.get("flags") else "the runner's current setup"
    return {"session": nxt, "brief": m.get("brief") or MAIN, "started": started, "pid": pid, "setup": setup + (" (the hold-out)" if m.get("brief") == HOLDOUT else "")}


def file(sid, nxt=None, pid=None):
    s = settings()
    d = P / "sessions" / sid
    meta = json.loads((d / "session.json").read_text())
    if meta.get("brief") not in (MAIN, HOLDOUT):
        raise Failed(f"brief {meta.get('brief')!r} is not one of the autopilot's two")
    L = ledger(d)
    rep = next((r["body"] for r in reversed(L) if r["type"] == "report"), None)
    if rep is None or not (d / "report.json").is_file():
        log(f"filing {sid}: no report, so nothing to score or file (left for a person)")
        return None
    hold = meta["brief"] == HOLDOUT
    name = blind_name(sid)
    stored = name and (BLIND / "scores" / f"{name}.json").is_file()
    cost = None
    if stored:
        say(f"{name}: a verdict is stored already; not scored again")
        v = json.loads((BLIND / "scores" / f"{name}.json").read_text())
    else:
        name = build_blind(sid)
        v, cost = score(name, hold, s)
        save_verdict(v, name)
        say(f"verdict saved: blind/scores/{name}.json, {v['score']} ({v['score_with_b']}); the call: {cost}")
    lines = read_counts()
    c = counts(sid, v, name)
    before = [x for x in lines if x.get("session") != sid]
    earlier = [x for x in before if x.get("session", "s0")[1:].isdigit() and int(x["session"][1:]) < int(sid[1:])]
    prev = max(earlier, key=lambda x: int(x["session"][1:])) if earlier else None
    k = run_number(c, before)
    if not any(x.get("session") == sid for x in lines):
        with open(A / "counts.jsonl", "a") as f:
            f.write(json.dumps({**c, "filed_by": "runner", "scorer": {"model": s["model"], **(cost or {})} if cost else None}, ensure_ascii=False) + "\n")
    runs = runs_of(L)
    hist = P / "HISTORY.md"
    h = hist.read_text()
    if f"**{sid}," not in h:
        with open(hist, "a") as f:
            f.write(("" if h.endswith("\n") else "\n") + history_row(c, rep, runs, s, prev, k) + "\n")
    plan = P / "plans/autopilot.md"
    t = plan.read_text()
    new = plan_rows(t, c, rep, runs, prev, k, next_session(nxt, pid, c) if nxt else None)
    if new != t:
        with open(plan, "w") as f:   # in place: the file keeps its mode
            f.write(new)
    head = commit(sid, f"{sid} filed by the runner: blind {sc(v['score'])} ({sc(v['score_with_b'])}), counts, HISTORY and plan rows", s["push"])
    log(f"FILED {sid}: blind {sc(v['score'])}{' of 7' if hold else ''} ({sc(v['score_with_b'])}); {counts_text(c)}; "
        + (f"commit {head}" if head else "nothing new to commit") + (f"; scorer {cost['seconds']} s, ${cost['cost_usd']}" if cost else ""))
    return head


def main():
    os.umask(0o077)
    if sys.argv[1:2] == ["--counts"]:
        for sid in sys.argv[2:]:
            name = blind_name(sid)
            f = BLIND / "scores" / f"{name}.json" if name else None
            print(json.dumps(counts(sid, json.loads(f.read_text()) if f and f.is_file() else None, name), ensure_ascii=False))
        return 0
    sid = sys.argv[1]
    nxt, pid = (sys.argv[2], sys.argv[3]) if len(sys.argv) >= 4 else (None, None)
    if not re.fullmatch(r"s\d+", sid) or (nxt and not re.fullmatch(r"s\d+", nxt)):
        log(f"FILING {sid} FAILED: not a session id")
        return 2
    OUT.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock = open(OUT / f"{sid}.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        say(f"{sid} is being filed by another process")
        return 0
    try:
        file(sid, nxt, pid)
        return 0
    except Exception as e:   # every failure: one line in the runner's log, left for a person
        log(f"FILING {sid} FAILED ({type(e).__name__}: {' '.join(str(e).split())[:400]}); left for a person, checks/autopilot/filing/{sid}.log")
        return 1


if __name__ == "__main__":
    sys.exit(main())
