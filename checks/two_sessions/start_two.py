"""Start one session beside another: two at once (the operator, 2026-12-30 ~23:15, build 2: "Sessions two at a time ... prepare what two at
once needs"; ~23:45: "The three new files (snap_two.sh, start_two.py, lanes.py): yes."). The two-at-once version of
checks/explore_sessions/start_session.py, which stays as it is for one session at a time. Like it, it uses the page server's own start call
(POST /api/session) with checks/autopilot/current_setup.json's body and only "brief" replaced, plus each switch named with --on set to true;
it starts the session's committer (snap_two.sh, whose git steps share one lock, in tmux snap-<sid>) and appends start_session.py's row to
checks/explore_sessions/started.jsonl (the F2 scorer's watcher scores a long-cable-explore session from it as before and skips other briefs).
It starts nothing, and changes nothing, unless:
  - checks/autopilot/PAUSE is there (else the runner could start an ordinary session beside these);
  - chain.py does not run (it follows only the last row of started.jsonl);
  - the model server serves the model named with --model, exactly that name (default Qwen/Qwen3.8-Flash-Next-FP8; the others accepted are the
    two of round 2, the operator's advance GO of ~00:00: meta-models/Muse-Glimmer-1.5-30B and Qwen/Qwen4-35B-A3B-FP8);
  - the page server lets more than one session run (its /api/status says one_at_a_time false), fewer than two run now, and none of this brief;
  - each --on switch is a field that the page server's start call reads (harness/control.py: body.get("<switch>"): the server ignores any
    other field, so a misspelt switch would start a session without it).
After the start it reads sessions/<sid>/session.json: each --on switch must be recorded there as on. If one is not, it says so and exits 3:
the session runs; stopping it is a person's decision.
    python3 -I start_two.py BRIEF [--model NAME] [--on SWITCH ...]
"""
import json, os, re, shlex, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = Path(os.environ.get("TWO_PROJECT") or HERE.parents[1])   # TWO_*: for the checks only (check_two.py)
SERVER = os.environ.get("TWO_SERVER", "http://127.0.0.1:8600")
MODEL_SERVER = os.environ.get("TWO_MODEL_SERVER", "http://127.0.0.1:18000/v1")
MODEL = "Qwen/Qwen3.8-Flash-Next-FP8"   # the default
MODELS = (MODEL, "meta-models/Muse-Glimmer-1.5-30B", "Qwen/Qwen4-35B-A3B-FP8")   # round 2 (the operator, ~00:00): one of the two new models
MODELS += ("thinkingmachines/Inkling-2-Mini",)   # 2027-01-01 ~21:35, the operator: "Inkling's first pair runs on GPU 6 after s227 and s228, by lanes, in place of another Qwen4 pair"
BRIEFS = ("long-cable-explore", "long-cable-multi-flow")   # the operator, 2026-12-30 ~23:15: "two sessions side by side ... long-cable-multi-flow and long-cable-explore"
# their copies with 30 simulations (the compact record, 2026-12-31): the operator, ~22:05: "start round 7: long-cable-multi-flow-30 and
# long-cable-explore-30 on Qwen4, compact record on, both-agree on"
BRIEFS += ("long-cable-explore-30", "long-cable-multi-flow-30")
MOST = 2   # sessions running at the same time
STARTED = Path(os.environ.get("TWO_STARTED") or P / "checks/explore_sessions/started.jsonl")
SNAP = os.environ.get("TWO_SNAP", "tmux new-session -d -s snap-{sid} {here}/snap_two.sh {sid} {pid}")


def get(url):
    with urllib.request.urlopen(url, timeout=15) as r:
        return json.loads(r.read())


def known_switch(name):
    """Whether the page server's start call reads this field (its source: body.get("<name>"...)."""
    src = (P / "harness/control.py").read_text()
    return bool(re.fullmatch(r"[a-z][a-z0-9_]{0,39}", name)) and (f'body.get("{name}"' in src or f"body.get('{name}'" in src)


def chain_alive():
    """The pid of a running chain.py of checks/explore_sessions, or None."""
    chain = (P / "checks/explore_sessions/chain.py").resolve()
    for p in Path("/proc").iterdir():
        try:
            if not p.name.isdigit() or p.stat().st_uid != os.getuid():
                continue
            args, cwd = (p / "cmdline").read_bytes().split(b"\0"), Path(os.readlink(p / "cwd"))
            if any(a.endswith(b"chain.py") and (cwd / a.decode(errors="replace")).resolve() == chain for a in args[1:4]):
                return int(p.name)
        except OSError:
            continue
    return None


def main(argv):
    on, rest, model, it = [], [], MODEL, iter(argv)
    for a in it:
        if a == "--on":
            on.append(next(it, ""))
        elif a == "--model":
            model = next(it, "")
        else:
            rest.append(a)
    if len(rest) != 1 or rest[0] not in BRIEFS:
        sys.exit(f"usage: start_two.py BRIEF [--model NAME] [--on SWITCH ...], BRIEF one of {BRIEFS}")
    brief = rest[0]
    if model not in MODELS:
        sys.exit(f"--model must be one of {MODELS}, not {model!r}")
    bad = [s for s in on if not known_switch(s)]
    if bad:
        sys.exit(f"not a field of the page server's start call (harness/control.py): {bad}; it would be ignored and the session would run without it")
    if not (P / "checks/autopilot/PAUSE").is_file():
        sys.exit("checks/autopilot/PAUSE is not there: the runner could start an ordinary session beside these")
    pid = chain_alive()
    if pid:
        sys.exit(f"chain.py runs (pid {pid}): it follows only the last row of started.jsonl, so it must not run beside two at once")
    served = [m["id"] for m in get(MODEL_SERVER + "/models")["data"]]
    if model not in served:
        sys.exit(f"the model server serves {served}, not {model}")
    st = get(SERVER + "/api/status")
    if st.get("one_at_a_time") is not False:
        sys.exit("the page server runs one session at a time (MAX_LOOPS 1 in harness/control.py)")
    run = [x.get("id") for x in st.get("running_now") or []]
    if len(run) >= MOST:
        sys.exit(f"{len(run)} sessions are running ({', '.join(map(str, run))}): at most {MOST} at the same time")
    rows = {r.get("id"): r for r in st.get("sessions") or []}
    for i in run:
        b = (rows.get(i) or {}).get("brief")
        if b is None:
            sys.exit(f"session {i} is running and its brief cannot be read")
        if b == brief:
            sys.exit(f"session {i} of brief {brief} is running: one session of a brief at a time")
    body = {**json.loads((P / "checks/autopilot/current_setup.json").read_text()), "brief": brief, **{s: True for s in on}}
    req = urllib.request.Request(SERVER + "/api/session", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            got = json.loads(r.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"the page server refused the start ({e.code}): {e.read().decode(errors='replace')[:300]}")
    sid, pid = got.get("id"), got.get("pid")
    if not (isinstance(sid, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,40}", sid) and isinstance(pid, int)):
        sys.exit(f"the server's answer has no session id and pid: {got}")
    snap = subprocess.run([x.format(sid=sid, pid=pid, here=HERE) for x in shlex.split(SNAP)], capture_output=True, text=True)
    row = {"started": time.strftime("%Y-%m-%dT%H:%M:%S"), "sid": sid, "pid": pid, "brief": brief, "model": model, "body": body,
           "committer": snap.returncode == 0, "recorded_as": "exploratory, not scored", "by": "start_two.py", "switches": on}
    with open(STARTED, "a") as f:
        f.write(json.dumps(row) + "\n")
    print(json.dumps({k: row[k] for k in ("started", "sid", "pid", "brief", "model", "committer", "switches")}))
    meta, t0 = P / "sessions" / sid / "session.json", time.time()
    while not meta.is_file() and time.time() - t0 < 30:
        time.sleep(1)
    flags = (json.loads(meta.read_text()).get("flags") or {}) if meta.is_file() else {}
    missing = [s for s in on if flags.get(s) is not True]
    if missing:
        print(f"SWITCH NOT ON: session {sid} runs, but its session.json does not record {missing} as on (stopping it is a person's decision)")
        sys.exit(3)


if __name__ == "__main__":
    main(sys.argv[1:])
