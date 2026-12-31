"""Start the planned sessions one after another, without Claude Code or a person (the operator, 2026-12-15: "How could I make sure all
reserved sessions go without interruption" -> "Do most secure and fast option" -> "Make sure everything keeps going [without] human
intervention"). Runs in tmux `runner` inside a loop that restarts it; survives restarts of Claude Code and the Mac being off.

Every 30 s, when no session runs: the next session starts 60 s after a clean end, 10 min after an unclean one, 60 min after the
second unclean one in a row:
  1. the first file in checks/autopilot/queue/ (name order), moved to queue/started/ with the session id once it has started;
  2. with the queue empty, checks/autopilot/current_setup.json: the current approved setup, never anything new; every third session
     its hold-out (the same body with brief long-cable-length: when neither of the last two sessions was a hold-out).
Then it starts the session's 15-minute committer (snap.sh in tmux snap-SID) and writes a line to checks/autopilot/runner.log.

What it does on trouble (it never starts anything the plan does not allow):
  - KEEP GOING (the operator, 2026-12-21, after a machine shutdown cut s139 off: "I want it keeps running without my permission"):
    the newest session ended with a harness error (its process's return code not 0, a new Traceback in its log, session.json's how
    "harness error" or "model server error"), without a report (no report record in its ledger, or no report.json), stopped by this
    runner (stuck), or stopped by the machine's shutdown (stopped from outside and ended before this machine's last start, at most
    2 h before it): a LOST run (rule (a): left out of every mean, made up by one more session), written to the log once; the next
    starts 10 min after its end, 60 min when the session before it also ended uncleanly (until 12-21 these wrote PAUSE);
  - a session stopped by hand (a person's decision) or a file it reads could be changed by someone else (security): it writes
    checks/autopilot/PAUSE with the reason and starts nothing until PAUSE is deleted;
  - a queued file the plan does not allow (check_body) or the server refuses: moved to queue/refused/, the next one is used;
  - the model server (GPUs 6 and 7) down, under 20 GB free, the live server not answering, current_setup.json refused, an error in
    this script: written to the log once, tried again (every 30 s; a refused setup every 10 min); nothing starts meanwhile;
  - a session with no ledger growth for 90 min (normal pauses: up to 16 min in s085-s091; Claude's waiter warns at 45): stopped through
    the server, counted as unclean (a lost run when it has no report).
After the machine starts, checks/autopilot/boot.sh (crontab @reboot) brings back the model server, the live server and this runner.
Scoring and filing (the operator, 12-18, decision 5), only while checks/autopilot/filing.json says {"on": true}: after it has started
the next session, and when it pauses for a session that has a report, it starts checks/autopilot/file_session.py for the session that
ended, in the background (it never delays a start; the child writes its outcome, or its failure, to this log).
To hold it (a merge, a server restart): create PAUSE (any text); to go on: delete PAUSE. Stop it: tmux kill-session -t runner.
    python3 -I runner.py [--once]      (--once: one round, for the checks)
Settings for the checks only: RUNNER_PROJECT, RUNNER_SERVER, RUNNER_MODEL, RUNNER_SNAP, RUNNER_SETTLE, RUNNER_GRACE, RUNNER_BACKOFF,
RUNNER_STUCK, RUNNER_BOOT (this machine's start, seconds since 1970; default from /proc/stat)."""
import json, os, re, shlex, shutil, stat, subprocess, sys, time, traceback, urllib.error, urllib.request
from pathlib import Path

P = Path(os.environ.get("RUNNER_PROJECT", Path.home() / "project"))
A = P / "checks/autopilot"
QUEUE, PAUSE, LOG, CURRENT, OWN = A / "queue", A / "PAUSE", A / "runner.log", A / "current_setup.json", A / "runner_stopped.json"
PAUSED_FOR = A / "runner_paused_for"   # the session a pause was about: once PAUSE is deleted, that session does not pause it again
FILING = A / "filing.json"   # scoring and filing when a session ends (12-18, decision 5): off unless it says {"on": true}
FILER = [A / f for f in ("file_session.py", "build_blind.py", "scorer_prompt_main.txt", "scorer_prompt_holdout.txt")]
SERVER = os.environ.get("RUNNER_SERVER", "http://127.0.0.1:8600")
MODEL = os.environ.get("RUNNER_MODEL", "http://127.0.0.1:18000/v1/models")
SNAP = os.environ.get("RUNNER_SNAP", "tmux new-session -d -s snap-{sid} {project}/checks/autopilot/snap.sh {sid} {pid}")
SETTLE = int(os.environ.get("RUNNER_SETTLE", "60"))
GRACE = int(os.environ.get("RUNNER_GRACE", "600"))
BACKOFF = int(os.environ.get("RUNNER_BACKOFF", "3600"))   # after the second unclean end in a row (12-21: instead of PAUSE)
SHUTDOWN_WINDOW = 2 * 3600   # a stop from outside at most this long before the machine's start counts as the shutdown's (s139: 13 min)
STUCK = int(os.environ.get("RUNNER_STUCK", "5400"))
EVERY = 30
MAIN, HOLDOUT = "long-cable-compare-3", "long-cable-length"
CLEAN = ("done by the model", "all simulations used, report given in the last turn")
BY_HAND = "stopped from outside"
# what a start file may hold: the switches of the approved setups (control.py's POST /api/session), each on or off, and the fixed
# settings at the values every autopilot session used. Left out on purpose: session (that continues an old one), budget, max_tokens,
# researcher_model (all change what is compared); a new switch is added here by hand, deliberately.
SWITCHES = {"baseline", "no_rival", "change_fixed", "picture", "ideas", "look_for", "test_look", "shown_by_reading", "run_start",
            "findings_all", "close_by_idea", "trim", "one_name", "report_tree", "records", "instruments", "prediction_source",
            "number_context", "untested_label", "idle_note", "untested_list", "instrument_example", "keep_open",
            "shown_same_answer", "report_lines", "not_yet_run", "gap_limit", "evidence_checks", "run_labels",
            "close_part", "both_agree", "compact_record"}   # keep_open: queue item 2 (12-16); shown_same_answer: queue item 1's box (12-18); the bundle's six (3a-3f of 12-18); both_agree: build 3 (12-30); compact_record: the operator, 12-31 ~22:05 ("add the compact-record entry to the runner's switch list")
FIXED = {"draft": "on", "temperature": 0.3, "policy": "share", "arm": "supervised", "supervisor_model": "local"}
ME = os.getuid()
STATE = {"said": None, "size": None, "changed": time.time(), "watching": None, "retry_after": 0, "filers": [], "lost": set()}


def boot_time():
    if os.environ.get("RUNNER_BOOT"):
        return float(os.environ["RUNNER_BOOT"])
    try:
        with open("/proc/stat") as f:
            return float(next(l.split()[1] for l in f if l.startswith("btime ")))
    except (OSError, StopIteration, ValueError, IndexError):
        return 0.0


def by_shutdown(sid):
    """A stop from outside that the machine's shutdown made (s139, 12-21): session.json's ended before this machine's last start, at
    most SHUTDOWN_WINDOW before it. A person's stop before an unrelated restart is older, or was already paused for before it."""
    try:
        ended = time.mktime(time.strptime(json.loads((P / "sessions" / sid / "session.json").read_text())["ended"][:19], "%Y-%m-%dT%H:%M:%S"))
    except (OSError, ValueError, KeyError, TypeError):
        return False
    boot = boot_time()
    return 0 < boot - ended <= SHUTDOWN_WINDOW


def log(text):
    line = f"{time.strftime('%m-%d %H:%M:%S')} {text}"
    print(line, flush=True)
    fd = os.open(LOG, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a") as f:
        f.write(line + "\n")


def say_once(text):
    """A waiting state, written to the log when it begins (not every 30 s)."""
    if STATE["said"] != text:
        STATE["said"] = text
        log(text)
    return text


def pause(reason, about=None):
    if about:
        fd = os.open(PAUSED_FOR, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(about)
    fd = os.open(PAUSE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {reason}\n")
    log(f"PAUSED: {reason}")
    return "paused"


def not_mine_alone(x):
    st = x.stat()
    if st.st_uid != ME or st.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        return f"{x} could be changed by someone else (owner {st.st_uid}, mode {oct(st.st_mode & 0o777)})"
    return None


def check_body(body):
    if not isinstance(body, dict):
        return "not a JSON object"
    if body.get("brief") not in (MAIN, HOLDOUT):
        return f"brief {body.get('brief')!r} is not one of the autopilot's two"
    extra = set(body) - SWITCHES - set(FIXED) - {"brief"}
    if extra:
        return f"settings the runner does not start: {sorted(extra)}"
    bad = [k for k in SWITCHES & set(body) if not isinstance(body[k], bool)]
    bad += [k for k, v in FIXED.items() if body.get(k) != v]
    if bad:
        return f"values not as the plan allows: {sorted(bad)}"
    if body.get("trim") is not True:
        return "trim is not on (the plan: keep --trim on)"
    return None


def get(url, timeout=10):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read())


def post(path, body, timeout=60):
    req = urllib.request.Request(SERVER + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def brief_of(d):
    try:
        return json.loads((d / "session.json").read_text()).get("brief")
    except (OSError, ValueError):
        return None


def autopilot_sessions():
    """Session folders of the two autopilot briefs, oldest first (a colleague's session of another brief is not counted)."""
    ds = [d for d in (P / "sessions").iterdir() if re.fullmatch(r"s\d+", d.name) and (d / "session.json").is_file()]
    return [d for d in sorted(ds, key=lambda d: int(d.name[1:])) if brief_of(d) in (MAIN, HOLDOUT)]


def ending(sid):
    """'clean', 'by hand' (stopped from outside, not by this runner) or 'unclean', with the words of the loop's last line."""
    logf = P / "checks/sessions" / f"{sid}.log"
    head = f"stopped: session {sid}, "
    lines = [l for l in logf.read_text(errors="replace").splitlines() if l.startswith(head)] if logf.is_file() else []
    if not lines:   # stopped from outside, the loop ends in its signal handler before that line: session.json says how
        if how_of(sid) == BY_HAND and by_shutdown(sid):
            return "unclean", "stopped by the machine's shutdown"
        if how_of(sid) == BY_HAND and sid not in own_stops():
            return "by hand", "session.json: " + BY_HAND
        return "unclean", "no stopped line in its log"
    how = lines[-1][len(head):]
    if any(how.startswith(c + ", ") for c in CLEAN):
        return ("clean", how[:60]) if (P / "sessions" / sid / "report.json").is_file() else ("unclean", "no report.json")
    if how.startswith(BY_HAND + ", ") and by_shutdown(sid):
        return "unclean", "stopped by the machine's shutdown"
    if how.startswith(BY_HAND + ", ") and sid not in own_stops():
        return "by hand", how[:60]
    return "unclean", how[:80]


def how_of(sid):
    try:
        return json.loads((P / "sessions" / sid / "session.json").read_text()).get("how") or ""
    except (OSError, ValueError, AttributeError):
        return ""


def has_report(d):
    """A report record in the ledger (draft records skipped by type) and report.json: how a session that gave its report ends (s116);
    s097, which lost its report, has neither."""
    if not (d / "report.json").is_file():
        return False
    try:
        with open(d / "ledger.jsonl") as f:
            return any(json.loads(l).get("type") == "report" for l in f if '"report"' in l)
    except (OSError, ValueError):
        return False


def new_tracebacks(sid):
    """Tracebacks in the session's log since its last start (each start writes the loop's command line first; a session continued by
    hand may hold an old one, as s090's does: those are not counted, as wait.sh does not)."""
    logf = P / "checks/sessions" / f"{sid}.log"
    lines = logf.read_text(errors="replace").splitlines() if logf.is_file() else []
    starts = [i for i, l in enumerate(lines) if f"loop.py --session {sid} " in l + " "]
    return sum(1 for l in lines[(starts[-1] + 1 if starts else 0):] if l.startswith("Traceback"))


def trouble(sid, s):
    """A harness error or no report at the end of session sid (the operator, 12-18): (what was wrong, in words; or None). s: the
    server's word on its newest session (/api/status), which holds the return code while the server has not been restarted."""
    d, errors, stuck = P / "sessions" / sid, [], sid in own_stops()
    if not stuck and s.get("id") == sid and isinstance(s.get("returncode"), int) and s["returncode"] != 0:
        errors.append(f"return code {s['returncode']}")
    n = new_tracebacks(sid)
    if n:
        errors.append(f"{n} new Traceback{'s' if n > 1 else ''} in checks/sessions/{sid}.log")
    how = how_of(sid)
    if how.startswith(("harness error", "model server error")):
        errors.append(f"session.json: {how}")
    report = has_report(d)
    if not errors and not stuck and report:
        return None
    try:
        when = time.strftime("%m-%d %H:%M:%S", time.strptime(json.loads((d / "session.json").read_text())["ended"][:19], "%Y-%m-%dT%H:%M:%S"))
    except (OSError, ValueError, KeyError, TypeError):
        logf = P / "checks/sessions" / f"{sid}.log"
        when = time.strftime("%m-%d %H:%M:%S", time.localtime(logf.stat().st_mtime)) if logf.is_file() else "at an unknown time"
    what = [f"a harness error ({'; '.join(errors)})"] * bool(errors) + [f"a stop by this runner (no ledger growth for {STUCK // 60} min)"] * stuck + ["no report"] * (not report)
    return f"{sid} ended {when} with {' and '.join(what)}"


def filing_on():
    try:
        return json.loads(FILING.read_text()).get("on") is True
    except (OSError, ValueError, AttributeError):
        return False


def file_ended(sid, nxt=None, pid=None):
    """Score and file session sid in the background (file_session.py), when filing.json says so: started after the next session's
    start (or at a pause), never waited for; the child writes its outcome to this log."""
    if not filing_on():
        return
    try:
        (A / "filing").mkdir(mode=0o700, exist_ok=True)
        with open(A / "filing" / f"{sid}.log", "a") as out:
            c = subprocess.Popen([sys.executable, "-I", str(A / "file_session.py"), sid, *([nxt, str(pid)] if nxt else [])], cwd=P,
                                 stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
        STATE["filers"].append(c)
        log(f"filing {sid} in the background (pid {c.pid}, checks/autopilot/filing/{sid}.log)")
    except Exception as e:   # filing never stops the runner: logged, left for a person
        log(f"FILING {sid} could not start: {type(e).__name__}: {e} (left for a person)")


def own_stops():
    try:
        return set(json.loads(OWN.read_text()))
    except (OSError, ValueError):
        return set()


def queued():
    return sorted(f for f in QUEUE.glob("*.json") if f.is_file())


def set_aside(f, why):
    (QUEUE / "refused").mkdir(mode=0o700, exist_ok=True)
    f.rename(QUEUE / "refused" / f.name)
    log(f"SET ASIDE {f.name} (queue/refused/): {why}")


def watch(s):
    """A running session: note when its ledger last grew; stop it through the server after STUCK seconds without growth."""
    sid = s.get("id")
    led = P / "sessions" / str(sid) / "ledger.jsonl"
    size = led.stat().st_size if led.is_file() else 0
    if STATE["watching"] != sid or size != STATE["size"]:
        STATE.update(watching=sid, size=size, changed=time.time())
        return f"{sid} running"
    if time.time() - STATE["changed"] < STUCK:
        return f"{sid} running"
    stopped = own_stops() | {sid}
    fd = os.open(OWN, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(sorted(stopped), f)
    try:
        post("/api/stop", {"session": sid})
        log(f"STOPPED {sid}: no ledger growth for {STUCK // 60} min (counts as an unclean end)")
    except (OSError, ValueError) as e:
        log(f"could not stop {sid} ({e}); trying again")
        return f"{sid} stuck"
    STATE["changed"] = time.time()
    return f"{sid} stopped (stuck)"


def round_():
    STATE["filers"] = [c for c in STATE["filers"] if c.poll() is None]   # filing children that have ended are reaped (they log their own outcome)
    if PAUSE.exists():
        return "paused"
    for x in (Path(__file__).resolve(), Path(__file__).resolve().parent, A, QUEUE, *queued(), *([CURRENT] if CURRENT.exists() else []),
              *([FILING, *(f for f in FILER if f.exists())] if FILING.exists() else [])):
        why = not_mine_alone(x)
        if why:
            return pause(why)
    try:
        st = get(SERVER + "/api/status")
    except (OSError, ValueError) as e:
        return say_once(f"waiting: the live server does not answer ({str(e)[:80]})")
    s = st.get("session") or {}
    if s.get("running"):
        return watch(s)
    ds = autopilot_sessions()
    if ds:
        kinds = [ending(d.name) for d in ds[-2:]]
        newest, (kind, how) = ds[-1].name, kinds[-1]
        cleared = PAUSED_FOR.is_file() and PAUSED_FOR.read_text().strip() == newest   # a person deleted the PAUSE about it
        if kind == "by hand" and not cleared:
            return pause(f"{newest} was stopped by hand ({how}): a person's decision, so nothing more starts until PAUSE is deleted", newest)
        wrong = trouble(newest, s)
        if wrong and newest not in STATE["lost"]:   # 12-21 (the operator: "keep running without my permission"): no PAUSE
            STATE["lost"].add(newest)
            log(f"LOST {wrong}; how it ended: {how}. A lost run (rule (a)): left out of every mean, made up by one more session; going on")
        twice = len(kinds) == 2 and all(k == "unclean" for k, _ in kinds)
        logf = P / "checks/sessions" / f"{newest}.log"
        if cleared:   # a person who deleted the PAUSE about it wants it to go on
            wait = SETTLE
        elif kind == "clean" and not wrong:
            wait = SETTLE
        else:
            wait = BACKOFF if twice else GRACE
            kind = "unclean" if kind == "clean" else kind
            how = how + ("; the second unclean end in a row" if twice else "")
        if logf.is_file() and time.time() - logf.stat().st_mtime < wait:
            return say_once(f"{newest} ended ({kind}: {how}); the next starts {wait // 60} min after its end")
    try:
        models = get(MODEL)
        if not models.get("data"):
            raise ValueError("no model listed")
    except (OSError, ValueError) as e:
        return say_once(f"waiting: the local model server does not answer ({str(e)[:80]})")
    free = shutil.disk_usage(P).free
    if free < 20 * 2 ** 30:
        return say_once(f"waiting: under 20 GB free on the project's disk ({free / 2 ** 30:.1f} GB)")
    q = queued()
    if q:
        f = q[0]
        try:
            body = json.loads(f.read_text())
        except ValueError as e:
            set_aside(f, f"not JSON ({e})")
            return "set aside"
        where = "queue"
    elif CURRENT.is_file():
        if time.time() < STATE["retry_after"]:
            return "waiting: current_setup.json was refused; trying again later"
        f, where = CURRENT, "current setup"
        try:
            body = json.loads(f.read_text())
        except ValueError as e:
            return say_once(f"waiting: current_setup.json is not JSON ({e})")
        if isinstance(body, dict) and len(ds) >= 2 and HOLDOUT not in [brief_of(d) for d in ds[-2:]]:
            body, where = {**body, "brief": HOLDOUT}, "current setup, hold-out (every third session)"
    else:
        return say_once("waiting: the queue is empty and there is no current_setup.json")
    why = check_body(body)
    if why:
        if f != CURRENT:
            set_aside(f, why)
            return "set aside"
        STATE["retry_after"] = time.time() + 600
        return say_once(f"waiting: current_setup.json is not as the plan allows: {why}")
    try:
        got = post("/api/session", body)
    except urllib.error.HTTPError as e:
        text = e.read().decode(errors="replace")[:300]
        if e.code == 409:
            return say_once(f"waiting: the server says a session is running: {text}")
        if f != CURRENT:
            set_aside(f, f"the server refused it ({e.code}): {text}")
            return "set aside"
        STATE["retry_after"] = time.time() + 600
        return say_once(f"waiting: the server refused current_setup.json ({e.code}): {text}")
    except (OSError, ValueError) as e:
        return say_once(f"waiting: no answer to the start ({str(e)[:80]})")
    sid, pid = got.get("id"), got.get("pid")
    if not (isinstance(sid, str) and re.fullmatch(r"s\d+", sid) and isinstance(pid, int)):
        return pause(f"the server's answer to {f.name} has no session id and pid: {str(got)[:200]}")
    if f != CURRENT:
        (QUEUE / "started").mkdir(mode=0o700, exist_ok=True)
        f.rename(QUEUE / "started" / f"{f.stem}.{sid}.json")
    STATE["said"] = None
    log(f"STARTED {sid} (pid {pid}) from {f.name} [{where}], brief {body['brief']}")
    cmd = [x.format(sid=sid, pid=pid, project=P) for x in shlex.split(SNAP)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    log(f"committer for {sid}: {'started' if r.returncode == 0 else 'FAILED ' + (r.stderr or r.stdout)[-200:]}")
    if ds:
        file_ended(ds[-1].name, sid, pid)   # the session that ended before this start: scored and filed in the background
    return f"started {sid}"


def main():
    os.umask(0o077)
    QUEUE.mkdir(mode=0o700, exist_ok=True)
    once = "--once" in sys.argv
    if not once:
        log(f"runner up (pid {os.getpid()}): server {SERVER}")
    last = None
    while True:
        try:
            now = round_()
        except Exception as e:
            now = say_once(f"runner error, trying again: {type(e).__name__}: {e} | {traceback.format_exc(limit=2)[-300:]}")
        if once:
            print(now)
            return
        if now != last and not now.endswith("running"):
            print(time.strftime("%H:%M:%S"), now, flush=True)
        last = now
        time.sleep(EVERY)


if __name__ == "__main__":
    main()
