"""Round 4's guard (the operator, 2026-12-31 ~14:20, A: "If a Qwen4 session ends within 10 minutes, with a Traceback, or without a report:
Flash-Next back with boot.sh's exact line and the pairs go on. If round 4 works, keep the pairs going on Qwen4 until I say stop").
lanes.py keeps the Qwen4 pairs going (--model Qwen/Qwen4-35B-A3B-FP8); it holds by itself on a Traceback or an end within 10 minutes, but
not on a missing report, and it never changes the model. This guard judges every Qwen4 session of started.jsonl when its process ends:
  - it ended within 10 minutes of its start, or its log (checks/sessions/SID.log) shows a Traceback, or it gave no report (session.json
    names no report, or sessions/SID/report.json is not there): then at once checks/two_sessions/STOP (lanes.py starts nothing more; it waits
    60 s after an end, the guard looks every 10 s) and FALLBACK (Muse's tries on GPU 7 start no new try); the other session is left to
    end (a person stops sessions); then 60 s, the model server idle, Qwen4 stopped (tmux vllm), GPU 7 waited for (a Muse try ends within its
    20 minutes; after 25 minutes its server, tmux muse7, is stopped), Flash-Next started with boot.sh's exact line, and once it serves:
    the STOP the guard made removed, the pairs again on Flash-Next (lanes.py in tmux lanes, --mode both --first --on both_agree), FALLBACK
    removed. A STOP that was there before (a person's) stays: then nothing starts.
  - else: noted, nothing done (lanes.py starts the next Qwen4 pair).
One line per judgement and step in guard4.log. It starts nothing while every session is fine.
    python3 -I qwen4_guard.py                 (tmux guard4)
    python3 -I qwen4_guard.py --judge SID     the judgement of one stored session (its recorded start and end), nothing done
"""
import json, os, subprocess, sys, time, urllib.request
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = HERE.parents[1]
QWEN4, FLASH = "Qwen/Qwen4-35B-A3B-FP8", "Qwen/Qwen3.8-Flash-Next-FP8"
STARTED = P / "checks/explore_sessions/started.jsonl"
STOP, FALLBACK, LOG = HERE / "STOP", HERE / "FALLBACK", HERE / "guard4.log"
MODELS = "http://127.0.0.1:18000/v1/models"
G6, G7 = "GPU-adb0116e-ca81-5076-2b61-2d9dab3692f1", "GPU-2e4c1f1f-00b3-2a60-cbfe-c12abba5e5b4"
PY = "/home/chunguck.kim/miniforge3/bin/python3"
BOOT_LINE = f'bash -ic "exec {Path.home()}/start_vllm.sh {FLASH}"'   # boot.sh's exact line
LANES = (f"cd {P} && {PY} -I checks/two_sessions/lanes.py long-cable-multi-flow long-cable-explore --mode both --first --on both_agree; "
         "echo lanes exited; sleep 86400")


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


def rows():
    return [json.loads(l) for l in STARTED.read_text().splitlines() if l.strip()] if STARTED.is_file() else []


def judge(sid, started, ended):
    """None if the session is fine, else why it is not."""
    meta = P / "sessions" / sid / "session.json"
    m = json.loads(meta.read_text()) if meta.is_file() else {}
    took = ended - datetime.fromisoformat(started).timestamp()
    slog = P / "checks/sessions" / f"{sid}.log"
    why = []
    if took < 600:
        why.append(f"ended {took / 60:.1f} min after its start")
    if slog.is_file() and "Traceback" in slog.read_text(errors="replace"):
        why.append("its log shows a Traceback")
    if not m.get("report") or not (P / "sessions" / sid / "report.json").is_file():
        why.append(f"no report ({m.get('how')})")
    return "; ".join(why) or None


def served():
    try:
        with urllib.request.urlopen(MODELS, timeout=5) as r:
            d = json.loads(r.read())["data"][0]
        return f"{d['id']} {d.get('max_model_len')}"
    except (OSError, ValueError, KeyError, IndexError):
        return ""


def busy():
    try:
        with urllib.request.urlopen(MODELS.removesuffix("/v1/models") + "/metrics", timeout=5) as r:
            return sum(float(l.split()[-1]) for l in r.read().decode().splitlines() if l.startswith("vllm:num_requests_running{"))
    except OSError:
        return 0.0


def on_gpu(uuid):
    out = subprocess.run(["nvidia-smi", "--query-compute-apps=gpu_uuid,pid", "--format=csv,noheader"], capture_output=True, text=True).stdout
    return [l for l in out.splitlines() if uuid in l]


def tmux(*a):
    return subprocess.run(["tmux", *a], capture_output=True, text=True).returncode == 0


def fallback(why):
    own = not STOP.exists()
    if own:
        STOP.touch()
    FALLBACK.touch()
    log(f"FALLBACK: {why}; STOP {'made' if own else 'was already there (kept)'}, FALLBACK made")
    said = None
    while True:
        running = [r["sid"] for r in rows() if alive(r["pid"])]
        if not running:
            break
        if running != said:
            log(f"waiting for {', '.join(running)} to end (left to end)")
            said = running
        time.sleep(30)
    time.sleep(60)
    for _ in range(60):
        if busy() == 0:
            break
        time.sleep(10)
    log(f"Qwen4 stopped (tmux vllm); requests running then: {busy():.0f}")
    tmux("kill-session", "-t", "vllm")
    for _ in range(180):
        if not on_gpu(G6):
            break
        time.sleep(1)
    t0 = time.time()
    while on_gpu(G7) and time.time() - t0 < 25 * 60:
        time.sleep(10)
    if on_gpu(G7):
        log("GPU 7 still held after 25 min: Muse's try server stopped (tmux muse7)")
        tmux("kill-session", "-t", "muse7")
        for _ in range(180):
            if not on_gpu(G7):
                break
            time.sleep(1)
    if on_gpu(G6) or on_gpu(G7):
        log(f"GPUs 6 and 7 do not empty ({on_gpu(G6) + on_gpu(G7)}): Flash-Next NOT started; the operator decides")
        return
    log("Flash-Next started with boot.sh's exact line (tmux vllm)")
    tmux("new-session", "-d", "-s", "vllm", BOOT_LINE)
    t0 = time.time()
    while served() != f"{FLASH} 131072" and time.time() - t0 < 1800:
        time.sleep(10)
    if served() != f"{FLASH} 131072":
        log(f"Flash-Next NOT ready after 30 min (serving: {served() or 'nothing'}): no pair started")
        return
    log(f"Flash-Next ready after {time.time() - t0:.0f} s")
    if not own:
        log("a STOP made by someone else is there: no pair started")
        FALLBACK.unlink(missing_ok=True)
        return
    STOP.unlink(missing_ok=True)
    tmux("kill-session", "-t", "lanes")
    tmux("new-session", "-d", "-s", "lanes", LANES)
    time.sleep(90)
    FALLBACK.unlink(missing_ok=True)
    log("the pairs again on Flash-Next (tmux lanes): " + " | ".join((HERE / "lanes.log").read_text().splitlines()[-2:]))


def main():
    log("watching the Qwen4 sessions of started.jsonl")
    done, ended = set(), {}
    while True:
        for r in rows():
            if r.get("model") != QWEN4 or r["sid"] in done or alive(r["pid"]):
                continue
            ended.setdefault(r["sid"], time.time())
            time.sleep(5)   # the session's last files
            why = judge(r["sid"], r["started"], ended[r["sid"]])
            done.add(r["sid"])
            if why is None:
                log(f"{r['sid']} ({r['brief']}): fine")
                continue
            log(f"{r['sid']} ({r['brief']}): {why}")
            fallback(f"{r['sid']} {why}")
            log("guard done")
            return
        time.sleep(10)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--judge"]:
        sid = sys.argv[2]
        m = json.loads((P / "sessions" / sid / "session.json").read_text())
        print(sid, judge(sid, m["started"], datetime.fromisoformat(m["ended"]).timestamp()) or "fine")
    else:
        main()
