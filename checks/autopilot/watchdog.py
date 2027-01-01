"""The watchdog (the operator's away rules of 2027-01-01 ~23:45, items 4 and 5, with the changes (a), (b) and (c) they approved 01-02 ~00:05).
Run by cron every 15 minutes; it changes nothing but its own files, the branch `status` and, at most once per 30 minutes, one typed line.
4. "The watchdog (cron, every 15 min): a status line to a file in the repo, pushed: what runs on each GPU and since when, the minutes since each
   running session's ledger grew, the minutes since my last reply, and the open questions." (b) GPUs 6 and 7 only (the repo is public);
   (c) its own branch `status`, one file (STATUS.md, the newest line first, the last 100 kept), force-pushed, never a commit to main.
5. "If my session has been silent 30 minutes while a waiter has fired or a decided step waits, it types one fixed line into tmux cc telling me
   to read "If I have just (re)started" in plans/autopilot.md. At most once per 30 minutes; every wake logged." (a) only when Claude's
   transcript's last entry is a finished reply: of the transcript only the entries' kinds and times are read, never their text.
   "A waiter has fired or a decided step waits": since that reply, a milestone line in a watched log (a decision, a start, a failure, a test
   done, the seed runs done or stopped, a session ended), or a session that was running at the watchdog's last run has ended. The line is
   typed only if tmux cc runs claude (never into a shell).
   watchdog.py [--dry]     --dry: the status line and the wake decision printed; nothing pushed, typed or kept"""
import datetime, json, os, re, subprocess, sys, tempfile
from pathlib import Path

HOME = Path("/home/chunguck.kim")
P = HOME / "project"
D = HOME / "research/tools/watchdog"   # state.json, wakes.log, STATUS.md (outside the repo's trees)
TRANSCRIPTS = HOME / ".claude/projects/-home-chunguck-kim"
GPUS = ("6", "7")
LOGS = [P / "checks/two_sessions/after_pair.log", P / "checks/two_sessions/lanes.log", HOME / "research/tools/long30/trial30.log",
        HOME / "research/tools/long30/start_A.log", Path("/research/silbmark/chunguck.kim/tools/refruns/seeds_2027-01-02/seeds.log")]
MILESTONE = re.compile(r"DECISION|FAILED|STARTED|did not start|DID NOT COME UP|LEFT OUT|test done|fallback|Traceback|=== done|STOPPED|"
                       r"ended WITHOUT|ended with a report|its sessions have ended| ended \(pid|A started|B started|C started|re-sent")
LINE = 'WATCHDOG (the away rule 5): read "If I have just (re)started" in ~/project/plans/autopilot.md, then see what happened since your last reply.'
DRY = "--dry" in sys.argv
NOW = datetime.datetime.now()


def sh(*cmd, timeout=30):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except Exception:
        return ""


def cmdline(pid):
    try:
        return Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace").strip()
    except OSError:
        return ""


def parent(pid):
    try:
        return int(Path(f"/proc/{pid}/status").read_text().split("PPid:")[1].split()[0])
    except (OSError, IndexError, ValueError):
        return 0


def since(pid):
    s = sh("ps", "-o", "lstart=", "-p", str(pid)).strip()
    try:
        return datetime.datetime.strptime(s, "%a %b %d %H:%M:%S %Y").strftime("%m-%d %H:%M")
    except ValueError:
        return "?"


def gpus():
    uuid = {}
    for line in sh("nvidia-smi", "--query-gpu=index,uuid", "--format=csv,noheader").splitlines():
        i, u = [x.strip() for x in line.split(",")]
        if i in GPUS:
            uuid[u] = i
    on = {g: [] for g in GPUS}
    for line in sh("nvidia-smi", "--query-compute-apps=gpu_uuid,pid", "--format=csv,noheader").splitlines():
        u, pid = [x.strip() for x in line.split(",")]
        if u not in uuid:
            continue
        p, what = int(pid), None
        for _ in range(6):   # the engine's process: its "vllm serve" parent names the model and the port
            c = cmdline(p)
            m = re.search(r"vllm serve (\S+).*?--port (\d+)", c)
            if m:
                what = f"{m.group(1)} (vLLM, port {m.group(2)}, since {since(p)})"
                break
            p = parent(p)
            if p <= 1:
                break
        on[uuid[u]].append(what or f"{(cmdline(int(pid)).split() or ['?'])[0].rsplit('/', 1)[-1]} (pid {pid}, since {since(int(pid))})")
    return {g: sorted(set(v)) for g, v in on.items()}


def sessions():
    """Running sessions: every harness process (loop.py --session SID), with its tree; minutes since its ledger grew."""
    got = {}
    for line in sh("pgrep", "-af", r"harness/loop\.py --session").splitlines():
        pid, _, c = line.partition(" ")
        m = re.search(r"(\S*)harness/loop\.py --session (\S+)", c)
        if not m:
            continue
        tree = Path(m.group(1)) if m.group(1) else None   # the path before harness/ is the tree
        if tree is None or not tree.is_absolute():
            try:
                tree = Path(os.readlink(f"/proc/{pid}/cwd")).parent
            except OSError:
                tree = P
        led = tree / "sessions" / m.group(2) / "ledger.jsonl"
        try:
            got[m.group(2)] = round((NOW.timestamp() - led.stat().st_mtime) / 60)
        except OSError:
            got[m.group(2)] = None
    return got


def transcript():
    """(minutes since the last finished reply, whether the last entry is a finished reply, its file): kinds and times only."""
    files = sorted(TRANSCRIPTS.glob("*.jsonl"), key=lambda f: f.stat().st_mtime)
    if not files:
        return None, False, None, None
    last_reply, last_kind = None, None
    with open(files[-1], errors="replace") as f:
        for line in f:
            try:
                e = json.loads(line)
            except ValueError:
                continue
            t = e.get("type")
            if t not in ("user", "assistant") or e.get("isSidechain"):
                continue
            m = e.get("message") if isinstance(e.get("message"), dict) else {}
            finished = t == "assistant" and m.get("stop_reason") == "end_turn"
            last_kind = "finished reply" if finished else t
            if finished and e.get("timestamp"):
                last_reply = datetime.datetime.fromisoformat(e["timestamp"].replace("Z", "+00:00")).astimezone().replace(tzinfo=None)
    mins = round((NOW - last_reply).total_seconds() / 60) if last_reply else None
    return mins, last_kind == "finished reply", files[-1].name, last_reply


def questions():
    t = (P / "plans/autopilot.md").read_text()
    a = t.find("## WAITING FOR THE OPERATOR")
    b = t.find("\n## ", a + 5)
    w = t[a:b] if a >= 0 else ""
    return [re.sub(r"\s+", " ", q).strip()[:70] for q in re.findall(r"^\*\*\d+\.\s*(.+?)\*\*", w, re.M)]


def milestones(after):
    got = []
    for f in LOGS:
        try:
            lines = f.read_text(errors="replace").splitlines()[-400:]
        except OSError:
            continue
        for l in lines:
            m = re.match(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})", l)
            if m and MILESTONE.search(l) and (after is None or datetime.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S") > after):
                got.append(f"{f.name}: {l[:120]}")
    return got


def main():
    D.mkdir(parents=True, exist_ok=True)
    st = json.loads((D / "state.json").read_text()) if (D / "state.json").is_file() else {}
    g, ss = gpus(), sessions()
    mins, idle, tfile, last_reply = transcript()
    qs = questions()
    ended = [s for s in st.get("sessions", []) if s not in ss]
    events = milestones(last_reply) + [f"session {s} ended" for s in ended]
    pane = sh("tmux", "display-message", "-p", "-t", "cc", "#{pane_current_command}").strip()
    last_wake = datetime.datetime.fromisoformat(st["last_wake"]) if st.get("last_wake") else None
    wake_due = (idle and mins is not None and mins >= 30 and events and pane == "claude"
                and (last_wake is None or (NOW - last_wake).total_seconds() >= 1800))
    why_not = ("" if wake_due else "not idle (working or waiting on a prompt)" if not idle else "silent under 30 min" if (mins or 0) < 30
               else "nothing happened since the last reply" if not events else f"tmux cc runs {pane or 'nothing'}, not claude" if pane != "claude"
               else "a wake within the last 30 min")
    line = (f"{NOW:%Y-%m-%d %H:%M} | " + " | ".join(f"GPU {k}: {', '.join(v) if v else 'IDLE'}" for k, v in g.items())
            + " | sessions: " + (", ".join(f"{s} (ledger grew {m} min ago)" for s, m in sorted(ss.items())) or "none")
            + f" | Claude's last reply: {mins if mins is not None else '?'} min ago ({'idle' if idle else 'working'})"
            + f" | open questions: {len(qs)}" + (" (" + "; ".join(qs) + ")" if qs else "")
            + (f" | WOKE Claude ({len(events)} events since its last reply)" if wake_due else ""))
    if DRY:
        print(line)
        print("wake:", "YES" if wake_due else f"no: {why_not}")
        print("events since the last reply:", len(events))
        for e in events[:8]:
            print("  ", e)
        return
    if wake_due:
        sh("tmux", "send-keys", "-t", "cc", "-l", LINE)
        sh("tmux", "send-keys", "-t", "cc", "Enter")
        st["last_wake"] = NOW.isoformat(timespec="seconds")
        with open(D / "wakes.log", "a") as f:
            f.write(f"{NOW:%Y-%m-%d %H:%M:%S} woke Claude (silent {mins} min; {len(events)} events: {'; '.join(events[:5])})\n")
    st["sessions"] = sorted(ss)
    (D / "state.json").write_text(json.dumps(st))
    old = (D / "STATUS.md").read_text().splitlines()[3:] if (D / "STATUS.md").is_file() else []
    head = ["# Status (the watchdog, every 15 min; newest first; GPUs 6 and 7 only)", "",
            "Written by checks/autopilot/watchdog.py on main; this branch holds only this file and is force-pushed.", ""]
    (D / "STATUS.md").write_text("\n".join(head[:3] + [""] + [line] + [x for x in old if x.strip()][:99]) + "\n")
    env = {**os.environ, "GIT_INDEX_FILE": str(D / "index")}
    git = lambda *a: subprocess.run(["git", "-C", str(P), *a], capture_output=True, text=True, env=env, timeout=120)
    blob = git("hash-object", "-w", str(D / "STATUS.md")).stdout.strip()
    tree = subprocess.run(["git", "-C", str(P), "mktree"], input=f"100644 blob {blob}\tSTATUS.md\n", capture_output=True, text=True, timeout=60).stdout.strip()
    commit = git("commit-tree", tree, "-m", f"status {NOW:%Y-%m-%d %H:%M}").stdout.strip()
    r = git("push", "-q", "-f", "origin", f"{commit}:refs/heads/status")
    with open(D / "watchdog.log", "a") as f:
        f.write(f"{NOW:%Y-%m-%d %H:%M:%S} pushed {commit[:8] if commit else '-'} (exit {r.returncode}{': ' + r.stderr.strip()[:200] if r.returncode else ''}); "
                f"wake: {'yes' if wake_due else 'no, ' + why_not}\n")


if __name__ == "__main__":
    main()
