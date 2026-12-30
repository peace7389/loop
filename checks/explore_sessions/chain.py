"""Keeps the exploratory sessions of part F back to back (the operator, 2026-12-30 ~20:39: "Order F2, F1, F2, F1 until I say stop"; ~21:00:
"make sure the waiter for the running session is armed and the next start is prepared, as on 12-15"). Runs in tmux `fchain`.
It waits until the session last started by start_session.py (the last line of started.jsonl) has ended, waits one minute as the runner does,
and starts the next brief of order() with start_session.py (which itself refuses unless checks/autopilot/PAUSE is there, no session runs and the
model server serves Qwen3.8-Flash-Next). It starts nothing more, and ends, when:
  - checks/explore_sessions/STOP exists (the operator said stop; a running session is left to end);
  - the session that ended shows a Traceback in its log, or ended within 10 minutes of its start (a fault that may repeat);
  - a start is refused or not answered (not tried again).
It never stops a session and changes no file but its log (chain.log) and what start_session.py writes. Ordinary sessions stay held by PAUSE.
    python3 -I chain.py"""
import json, subprocess, sys, time, urllib.request
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = HERE.parents[1]
STARTED, STOP, LOG = HERE / "started.jsonl", HERE / "STOP", HERE / "chain.log"
FAN_IN = P / "briefs/long-cable-fan-in.json"


def order():
    """F2 -> F1 -> F2 ... (20:39); once the fan-in brief is live (the operator, 22:20, item 7: "Then start a session on long-cable-fan-in ...
    After it: F1, F2, fan-in, F1, F2, until I say stop"): fan-in -> F1 -> F2 -> fan-in ..."""
    if FAN_IN.is_file():
        return {"long-cable-fan-in": "long-cable-many-flows", "long-cable-many-flows": "long-cable-explore", "long-cable-explore": "long-cable-fan-in"}
    return {"long-cable-explore": "long-cable-many-flows", "long-cable-many-flows": "long-cable-explore"}
PY = "/home/chunguck.kim/miniforge3/bin/python3"


def log(text):
    with open(LOG, "a") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")


def alive(pid):
    try:
        st = [l for l in open(f"/proc/{pid}/status") if l.startswith("State:")]
    except OSError:
        return False
    return bool(st) and st[0].split()[1] != "Z"


def running():
    try:
        with urllib.request.urlopen("http://127.0.0.1:8600/api/status", timeout=15) as r:
            return bool((json.loads(r.read()).get("session") or {}).get("running"))
    except (OSError, ValueError):
        return None


def last_started():
    rows = [json.loads(l) for l in STARTED.read_text().splitlines() if l.strip()]
    return rows[-1]


def main():
    cur = last_started()
    log(f"armed: waiting for {cur['sid']} (pid {cur['pid']}, {cur['brief']}) to end; then {order()[cur['brief']]}")
    while True:
        while alive(cur["pid"]):
            if STOP.exists():
                return log(f"STOP is there: nothing more starts ({cur['sid']} is left to end)")
            time.sleep(20)
        ended = time.time()
        sid = cur["sid"]
        slog = P / "checks/sessions" / f"{sid}.log"
        meta = P / "sessions" / sid / "session.json"
        how = json.loads(meta.read_text()).get("how") if meta.is_file() else None
        took = ended - datetime.fromisoformat(cur["started"]).timestamp()
        log(f"{sid} ended ({how}; {took / 60:.0f} min after its start)")
        if slog.is_file() and "Traceback" in slog.read_text(errors="replace"):
            return log(f"HELD: {sid}'s log shows a Traceback; nothing more starts until Claude Code or the operator looks")
        if took < 600:
            return log(f"HELD: {sid} ended within 10 minutes of its start; nothing more starts until Claude Code or the operator looks")
        time.sleep(60)
        for _ in range(30):   # the page server may need a moment to see the end
            if STOP.exists():
                return log("STOP is there: nothing more starts")
            if running() is False:
                break
            time.sleep(20)
        nxt = order()[cur["brief"]]
        r = subprocess.run([PY, "-I", str(HERE / "start_session.py"), nxt], capture_output=True, text=True, timeout=120)
        if r.returncode != 0:
            return log(f"HELD: the start of {nxt} was refused or failed: {(r.stderr or r.stdout).strip()[-300:]}")
        cur = last_started()
        log(f"STARTED {cur['sid']} (pid {cur['pid']}, {nxt}); next after it: {order()[nxt]}")


if __name__ == "__main__":
    main()
