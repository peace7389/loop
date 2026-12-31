"""After a session's first two turns: the measured minutes per turn and an estimate of the session's length (the operator, 2026-12-31 ~20:30:
"After the first two turns of each Muse session, tell me the measured minutes per turn and your estimate of the session's length").
Reads only started.jsonl and the session's ledger (record types and times, never their text). Waits until the session's turn 3 has begun
(its "turn" record) or the session's process has ended, then prints:
  - the minutes from the start to the end of turn 1 and of turn 2 (the start of turn 2 and of turn 3), and per turn;
  - the estimate: the minutes to the end of turn 2 divided by the share of the whole session that the first two turns took in the reference
    sessions (s215-s224 and any later ended session with a "turn" record: Flash-Next and Qwen4 runs of the same two briefs), median and range.
    python3 -I turn2_watch.py SID PID     (in the background; exit 0 = measured, 1 = ended before turn 3)"""
import json, statistics, sys, time
from datetime import datetime
from pathlib import Path

P = Path(__file__).resolve().parents[2]
STARTED = P / "checks/explore_sessions/started.jsonl"
REF = [f"s{n}" for n in range(215, 225)]


def when(x):
    return datetime.fromtimestamp(x) if isinstance(x, (int, float)) else datetime.fromisoformat(str(x).replace("Z", ""))


def started():
    out = {}
    for line in STARTED.read_text().splitlines():
        try:
            d = json.loads(line)
            out[d["sid"]] = d
        except (ValueError, KeyError):
            continue
    return out


def turns(sid):
    """{turn: start time} and the last record's time, from the ledger (drafts skipped, text never read)."""
    starts, last = {}, None
    f = P / "sessions" / sid / "ledger.jsonl"
    if not f.is_file():
        return starts, last
    for line in f.read_text().splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("type") == "draft" or not r.get("ts"):
            continue
        t = when(r["ts"])
        last = t if last is None or t > last else last
        if r.get("type") == "turn":
            starts.setdefault(r["turn"], t)
    return starts, last


def alive(pid):
    try:
        return [l for l in open(f"/proc/{pid}/status") if l.startswith("State:")][0].split()[1] != "Z"
    except (OSError, IndexError):
        return False


def main(sid, pid):
    st = started()
    while True:
        s, _ = turns(sid)
        if 3 in s or not alive(pid):
            break
        time.sleep(30)
    s0 = when(st[sid]["started"])
    if 3 not in s:
        print(f"{sid} ended before its turn 3 began")
        return 1
    b, t1, t2 = ((s[k] - s0).total_seconds() / 60 for k in (1, 2, 3))
    shares = []
    for r in REF + [x for x in st if x not in REF and x.startswith("s") and x[1:].isdigit() and int(x[1:]) > 224 and x != sid]:
        if r not in st:
            continue
        rs, rl = turns(r)
        rp = st[r].get("pid")
        if 3 in rs and rl and not (rp and alive(rp)):
            r0 = when(st[r]["started"])
            shares.append(((rs[3] - r0).total_seconds() / ((rl - r0).total_seconds()), r))
    sh = [x for x, _ in shares]
    med = statistics.median(sh)
    print(f"{sid} ({st[sid].get('brief')}, {st[sid].get('model')}): set-up and the baseline run {b:.0f} min, turn 1 {t1 - b:.0f} min, "
          f"turn 2 {t2 - t1:.0f} min: {(t2 - b) / 2:.1f} min per turn; turn 3 began {t2:.0f} min after the start")
    print(f"  estimate: {t2 / med / 60:.1f} h (the first two turns took {med:.2f} of the session in the median of {len(sh)} reference "
          f"sessions; range {min(sh):.2f}-{max(sh):.2f} -> {t2 / max(sh) / 60:.1f}-{t2 / min(sh) / 60:.1f} h)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], int(sys.argv[2])))
