"""Keeps two sessions going side by side, back to back (build 2 of 2026-12-30; the operator, ~23:40: "After my go, keep the GPUs busy:
whenever the two sessions end, start the same two again by themselves (long-cable-multi-flow and long-cable-explore, both-agree on),
reported the same way, until I say stop"; ~23:57: "Both together: a new pair starts only when both sessions have ended, so there is a
moment with no session running for a model change or a merge"). One lane per brief. Prepared, not started: it runs only at the operator's go.
  --mode both (the default): both are started again only when both sessions have ended;
  --mode lane: each lane starts its own brief again when its own session has ended.
--model NAME goes to start_two.py with every start (its default: Flash-Next). --first starts at once a lane that has no running session; without it each lane must have a running session (the newest row of its brief
in started.jsonl) when lanes.py begins. Each start goes through start_two.py with the same --on switches, one minute after the end (as the
runner and chain.py wait) and once the page server no longer lists the ended session as running. A lane is held (with --mode both: both
are) when its session shows a Traceback in its log or ended within 10 minutes of its start, or when its start is refused or its switch is
not recorded as on. Nothing more starts once checks/two_sessions/STOP exists; running sessions are left to end. It never stops a session
and writes one line per start, end and hold to lanes.log; nothing else but what start_two.py writes. chain.py must not run beside it
(start_two.py refuses while it does).
    python3 -I lanes.py BRIEF BRIEF [--mode both|lane] [--first] [--model NAME] [--on SWITCH ...]
"""
import json, os, subprocess, sys, time, urllib.request
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = Path(os.environ.get("TWO_PROJECT") or HERE.parents[1])   # TWO_*: for the checks only (check_two.py)
SERVER = os.environ.get("TWO_SERVER", "http://127.0.0.1:8600")
STARTED = Path(os.environ.get("TWO_STARTED") or P / "checks/explore_sessions/started.jsonl")
STOP = Path(os.environ.get("TWO_STOP") or HERE / "STOP")
LOG = Path(os.environ.get("TWO_LANES_LOG") or HERE / "lanes.log")
SETTLE = float(os.environ.get("TWO_SETTLE_S", "60"))      # after an end, as the runner and chain.py wait
MIN_RUN = float(os.environ.get("TWO_MIN_RUN_S", "600"))   # an end sooner than this after its start holds the lane (a fault that may repeat)
GONE = float(os.environ.get("TWO_GONE_S", "600"))         # how long the page server may still list an ended session as running
EVERY = float(os.environ.get("TWO_EVERY_S", "20"))


def log(text):
    with open(LOG, "a") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")
    print(text, flush=True)


def alive(pid):
    try:
        st = [l for l in open(f"/proc/{pid}/status") if l.startswith("State:")]
    except OSError:
        return False
    return bool(st) and st[0].split()[1] != "Z"


def newest(brief):
    rows = [json.loads(l) for l in STARTED.read_text().splitlines() if l.strip()] if STARTED.is_file() else []
    rows = [r for r in rows if r.get("brief") == brief]
    return rows[-1] if rows else None


def listed_running():
    try:
        with urllib.request.urlopen(SERVER + "/api/status", timeout=15) as r:
            return {x.get("id") for x in json.loads(r.read()).get("running_now") or []}
    except (OSError, ValueError):
        return None


def ended_check(lane):
    """Noted once, when a lane's session has ended: None if its brief may start again, else why not."""
    cur = lane["cur"]
    sid, meta = cur["sid"], P / "sessions" / cur["sid"] / "session.json"
    how = json.loads(meta.read_text()).get("how") if meta.is_file() else None
    took = lane["ended"] - datetime.fromisoformat(cur["started"]).timestamp()
    log(f"ENDED {sid} ({cur['brief']}; {how}; {took / 60:.0f} min after its start)")
    slog = P / "checks/sessions" / f"{sid}.log"
    if slog.is_file() and "Traceback" in slog.read_text(errors="replace"):
        return f"{sid}'s log shows a Traceback"
    if took < MIN_RUN:
        return f"{sid} ended within {MIN_RUN / 60:.0f} minutes of its start"
    return None


def ready(lane):
    """True when an ended lane may start (SETTLE s after its end, and the page server no longer lists its session as running), False while
    not yet, or why it never may (a string)."""
    if lane["cur"] is None:
        return True
    if time.time() - lane["ended"] < SETTLE:
        return False
    ids = listed_running()
    if ids is not None and lane["cur"]["sid"] not in ids:
        return True
    if time.time() - lane["ended"] > SETTLE + GONE:
        return f"the page server {'does not answer' if ids is None else 'still lists ' + lane['cur']['sid'] + ' as running'} {GONE / 60:.0f} min after its end"
    return False


def start(brief, on, model):
    """(the new row of started.jsonl, None), or (None, why it did not start)."""
    r = subprocess.run([sys.executable, "-I", str(HERE / "start_two.py"), brief, *(["--model", model] if model else []), *[x for s in on for x in ("--on", s)]],
                       capture_output=True, text=True, timeout=180)
    said = " ".join((r.stdout + r.stderr).split())[-300:]
    row = newest(brief)
    if r.returncode == 0:
        log(f"STARTED {row['sid']} (pid {row['pid']}, {brief})")
        return row, None
    if r.returncode == 3:
        log(f"STARTED {row['sid']} (pid {row['pid']}, {brief}), but a switch is not recorded as on")
        return None, f"{said} (it runs; stopping it is a person's decision)"
    return None, f"the start of {brief} was refused or failed: {said}"


def main(argv):
    briefs, on, mode, first, model, it = [], [], "both", False, None, iter(argv)
    for a in it:
        if a == "--on":
            on.append(next(it, ""))
        elif a == "--model":
            model = next(it, "")
        elif a == "--mode":
            mode = next(it, "")
        elif a == "--first":
            first = True
        else:
            briefs.append(a)
    if len(briefs) != 2 or briefs[0] == briefs[1] or mode not in ("lane", "both"):
        sys.exit("usage: lanes.py BRIEF BRIEF [--mode both|lane] [--first] [--model NAME] [--on SWITCH ...]")
    if STOP.exists():
        sys.exit(f"{STOP} is there: nothing starts until it is deleted")
    lanes = []
    for b in briefs:
        cur = newest(b)
        if cur and alive(cur["pid"]):
            lanes.append({"brief": b, "cur": cur, "ended": None})
        elif first:
            lanes.append({"brief": b, "cur": None, "ended": 0.0})
        else:
            sys.exit(f"no running session of {b} in {STARTED}: start it with start_two.py, or give --first")
    log(f"armed, mode {mode}" + (f", model {model}" if model else "") + (f", switches {on}" if on else "") + ": " + "; ".join(
        l["brief"] + (f" waits for {l['cur']['sid']} (pid {l['cur']['pid']})" if l["cur"] else " starts now") for l in lanes))

    def hold(lane, why):
        lanes.remove(lane)
        if mode == "both":
            lanes.clear()
            log(f"HELD: {why}; nothing more starts in either lane (mode both)")
        else:
            log(f"HELD lane {lane['brief']}: {why}" + ("; the other lane goes on" if lanes else ""))

    while lanes:
        if STOP.exists():
            return log("STOP is there: nothing more starts (running sessions are left to end)")
        for l in list(lanes):
            if l in lanes and l["cur"] and l["ended"] is None and not alive(l["cur"]["pid"]):
                l["ended"] = time.time()
                why = ended_check(l)
                if why:
                    hold(l, why)
        due = [l for l in lanes if l["ended"] is not None]
        rs = [(l, ready(l)) for l in due]
        for l, r in rs:
            if isinstance(r, str) and l in lanes:
                hold(l, r)
        rs = [(l, r) for l, r in rs if l in lanes]
        if mode == "both" and (len(rs) < len(lanes) or any(r is not True for _, r in rs)):
            rs = []
        for l, r in rs:
            if r is not True or l not in lanes or STOP.exists():
                continue
            row, why = start(l["brief"], on, model)
            if why:
                hold(l, why)
            else:
                l["cur"], l["ended"] = row, None
        time.sleep(EVERY)
    log("no lane left: nothing more starts")


if __name__ == "__main__":
    main(sys.argv[1:])
