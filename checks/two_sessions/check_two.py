"""Checks of build 2 (two sessions at a time, 2026-12-30) with stand-ins only: no session, no page server, no model server, no git of the
project. A stand-in server answers as the page server and the model server do (on a free port the system gives); each check builds its own
scratch project and, for the committers and boot.sh, a scratch git repository with a scratch origin.
  A  start_two.py: every refusal starts nothing; a start sends current_setup.json's body with the brief and the switch, starts the committer,
     writes its row; a switch the session does not record gives exit 3
  B  snap_two.sh: two committers at once while another git holds the index: everything of both sessions committed and pushed, files over
     50 MB left out
  C  lanes.py: mode both (the default: a new pair only when both ended), mode lane (each lane on its own), holds (Traceback, too short,
     refused), STOP
  D  boot.sh step 4: every changed session folder committed except the running ones and those whose only change is a file over 50 MB
    python3 -I check_two.py [A B C D]"""
import http.server, json, os, shutil, subprocess, sys, tempfile, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREE = HERE.parents[1]
MODEL = "Qwen/Qwen3.8-Flash-Next-FP8"
MUSE, Q4 = "meta-models/Muse-Glimmer-1.5-30B", "Qwen/Qwen4-35B-A3B-FP8"
EX, MF = "long-cable-explore", "long-cable-multi-flow"
EX30, MF30 = EX + "-30", MF + "-30"   # their copies with 30 simulations (the compact record, 2026-12-31 ~22:05)
FAILED = []


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:80])


class Stand:
    """The page server's and the model server's answers, as start_two.py, lanes.py and boot.sh read them."""
    def __init__(self, proj):
        self.proj, self.models, self.one, self.most = proj, [MODEL], False, 2
        self.sessions, self.ghosts, self.posts, self.drop, self.refuse = {}, [], [], set(), None
        self.life, self.trace, self.n, self.lock = {}, set(), 900, threading.Lock()

    def status(self):
        run = [(i, x["brief"]) for i, x in self.sessions.items() if x["proc"].poll() is None] + self.ghosts
        rows = [{"id": i, "brief": b, "running": True} for i, b in run if b is not None]
        rows += [{"id": i, "brief": x["brief"], "running": False} for i, x in self.sessions.items() if x["proc"].poll() is not None]
        return {"control": True, "session": None, "running_now": [{"id": i, "by": "check"} for i, _ in run], "one_at_a_time": self.one,
                "sessions": rows, "most_at_once": self.most}

    def start(self, body):
        with self.lock:
            self.n += 1
            sid, b = f"s{self.n}", body.get("brief")
            proc = subprocess.Popen(["sleep", str(self.life.get(b, 600))])
            d = self.proj / "sessions" / sid
            d.mkdir(parents=True)
            (d / "session.json").write_text(json.dumps({"id": sid, "brief": b, "flags": {k: v for k, v in body.items() if k != "brief" and k not in self.drop}}))
            (self.proj / "checks/sessions").mkdir(parents=True, exist_ok=True)
            (self.proj / "checks/sessions" / f"{sid}.log").write_text("Traceback (most recent call last):\n" if b in self.trace else "")
            self.trace.discard(b)
            self.sessions[sid] = {"brief": b, "proc": proc}
            self.posts.append(body)
            return {"id": sid, "pid": proc.pid}

    def stop_all(self):
        for x in self.sessions.values():
            if x["proc"].poll() is None:
                x["proc"].kill()
            x["proc"].wait()

    def serve(self):
        st = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def send(self, code, obj):
                b = json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                if self.path.startswith("/v1/models"):
                    return self.send(200, {"data": [{"id": m} for m in st.models]})
                if self.path.startswith("/api/status"):
                    return self.send(200, st.status())
                self.send(404, {})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                if self.path != "/api/session":
                    return self.send(404, {})
                if st.refuse:
                    return self.send(409, {"error": st.refuse})
                self.send(200, st.start(body))

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.srv, self.url = srv, f"http://127.0.0.1:{srv.server_address[1]}"
        return self


def project(root):
    """A scratch project as start_two.py reads it: PAUSE, current_setup.json, harness/control.py (this tree's, with one switch it reads)."""
    for d in ("checks/autopilot", "checks/explore_sessions", "harness", "sessions"):
        (root / d).mkdir(parents=True, exist_ok=True)
    shutil.copy(TREE / "checks/autopilot/current_setup.json", root / "checks/autopilot/current_setup.json")
    (root / "harness/control.py").write_text((TREE / "harness/control.py").read_text() + '\n_check_switch = lambda body: body.get("both_agree")\n')
    (root / "checks/autopilot/PAUSE").write_text("check\n")
    return root


def env_for(root, st, **kw):
    return {**os.environ, "TWO_PROJECT": str(root), "TWO_SERVER": st.url, "TWO_MODEL_SERVER": st.url + "/v1",
            "TWO_STARTED": str(root / "checks/explore_sessions/started.jsonl"),
            "TWO_SNAP": f"/bin/sh -c 'echo {{sid}} {{pid}} >> {root}/snap_calls.txt'", **{k: str(v) for k, v in kw.items()}}


def rows(root):
    f = root / "checks/explore_sessions/started.jsonl"
    return [json.loads(l) for l in f.read_text().splitlines() if l.strip()] if f.is_file() else []


def part_a(tmp):
    print("A  start_two.py")
    root = project(tmp / "a")
    st = Stand(root).serve()
    env = env_for(root, st)
    setup = json.loads((root / "checks/autopilot/current_setup.json").read_text())

    def run(*args):
        n = len(st.posts)
        r = subprocess.run([sys.executable, "-I", str(HERE / "start_two.py"), *args], env=env, capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout + r.stderr, len(st.posts) - n

    def refused(label, want, *args):
        rc, out, posted = run(*args)
        say(rc == 1 and want in out and posted == 0, f"{label}: refused, nothing started ({out.strip()[-110:]})")

    (root / "checks/autopilot/PAUSE").unlink()
    refused("no PAUSE", "PAUSE", EX)
    (root / "checks/autopilot/PAUSE").write_text("check\n")
    st.models = ["Qwen/Qwen3.8-27B"]
    refused("another model served", f"not {MODEL}", EX)
    st.models = [MODEL]
    st.one = True
    refused("the page server still one at a time", "one session at a time", EX)
    st.one = False
    st.ghosts = [("s1", EX), ("s2", MF)]
    refused("two running", "2 sessions are running", MF)
    st.ghosts = [("s1", EX)]
    refused("the same brief running", f"of brief {EX} is running", EX)
    st.ghosts = [("?", None)]
    refused("a running session of unknown brief", "brief cannot be read", EX)
    st.ghosts = []
    refused("a brief that is not one of the four", "usage", "long-cable-compare-3")
    refused("a misspelt switch", "not a field", EX, "--on", "both_agre")
    refused("a model name not accepted", "--model must be one of", EX, "--model", "Qwen/Qwen3.8-27B")
    refused("--model naming a model the server does not serve", f"not {MUSE}", EX, "--model", MUSE)
    chain = root / "checks/explore_sessions/chain.py"
    chain.write_text("import time\ntime.sleep(60)\n")
    c = subprocess.Popen([sys.executable, str(chain)])
    time.sleep(0.5)
    refused("chain.py running", "chain.py runs", EX)
    c.kill(); c.wait()
    st.refuse = "2 sessions are running, and at most 2 run at the same time: wait for one to end"
    rc, out, _ = run(EX)
    say(rc == 1 and "refused the start (409)" in out and not rows(root), f"the server refuses: exit 1, no row ({out.strip()[-80:]})")
    st.refuse = None
    st.ghosts = [("s1", MF)]
    rc, out, posted = run(EX, "--on", "both_agree")
    r = (rows(root) or [{}])[-1]
    calls = (root / "snap_calls.txt").read_text().split() if (root / "snap_calls.txt").is_file() else []
    say(rc == 0 and posted == 1 and st.posts[-1] == {**setup, "brief": EX, "both_agree": True},
        f"beside a {MF} session: started; the body is current_setup.json's with brief {EX} and both_agree true (exit {rc})")
    say(calls == [r.get("sid"), str(r.get("pid"))] and r.get("brief") == EX and r.get("by") == "start_two.py" and r.get("switches") == ["both_agree"]
        and r.get("committer") is True and r.get("model") == MODEL, f"its committer started for {r.get('sid')} (pid {r.get('pid')}); its row in started.jsonl, model {r.get('model')}")
    st.models, st.ghosts = [Q4], []   # the session of the case before runs on (brief long-cable-explore)
    rc, out, posted = run(MF, "--model", Q4, "--on", "both_agree")
    say(rc == 0 and posted == 1 and rows(root)[-1]["model"] == Q4 and rows(root)[-1]["brief"] == MF, f"--model {Q4}, served: started, the row's model is it (exit {rc})")
    st.stop_all()   # the two stand-in sessions end
    rc, out, posted = run(MF30, "--model", Q4, "--on", "both_agree", "--on", "compact_record")
    r = rows(root)[-1]
    say(rc == 0 and posted == 1 and st.posts[-1] == {**setup, "brief": MF30, "both_agree": True, "compact_record": True} and r["brief"] == MF30
        and r.get("switches") == ["both_agree", "compact_record"], f"{MF30} with both_agree and compact_record: started, both true in the body and in its row (exit {rc})")
    rc, out, posted = run(EX30, "--model", Q4, "--on", "both_agree", "--on", "compact_record")
    say(rc == 0 and posted == 1 and rows(root)[-1]["brief"] == EX30, f"{EX30} beside it: started (exit {rc})")
    refused("a third session beside the two 30-simulation ones", "2 sessions are running", MF, "--model", Q4)
    st.stop_all()
    st.models, st.ghosts, st.drop = [MODEL], [], {"both_agree"}
    rc, out, posted = run(MF, "--on", "both_agree")
    say(rc == 3 and posted == 1 and "SWITCH NOT ON" in out and rows(root)[-1]["brief"] == MF,
        f"a switch the session does not record: exit 3, said, its row kept ({out.strip()[-90:]})")
    st.stop_all()
    st.srv.shutdown()


def git(cwd, *a):
    return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True)


def repo(top):
    """A scratch repository with a scratch origin (branch main)."""
    o, r = top / "origin.git", top / "project"
    top.mkdir(parents=True, exist_ok=True)
    git(top, "init", "-q", "--bare", "-b", "main", str(o))
    git(top, "init", "-q", "-b", "main", str(r))
    for k, v in (("user.name", "check"), ("user.email", "check@localhost")):
        git(r, "config", k, v)
    (r / "README").write_text("scratch\n")
    git(r, "add", "README"); git(r, "commit", "-q", "-m", "start"); git(r, "remote", "add", "origin", str(o)); git(r, "push", "-q", "-u", "origin", "main")
    return r, o


def part_b(tmp):
    print("B  snap_two.sh")
    r, o = repo(tmp / "b")
    sids = ("s901", "s902")
    for sid in sids:
        (r / "sessions" / sid / "runs").mkdir(parents=True)
    (r / "checks/sessions").mkdir(parents=True)
    with open(r / "sessions/s901/runs/big.csv", "wb") as f:
        f.truncate(51 * 2 ** 20)
    stop = threading.Event()

    def write(sid):
        i = 0
        while not stop.is_set():
            i += 1
            with open(r / "sessions" / sid / "ledger.jsonl", "a") as f:
                f.write(json.dumps({"type": "turn", "n": i}) + "\n")
            with open(r / "checks/sessions" / f"{sid}.log", "a") as f:
                f.write(f"line {i}\n")
            (r / "sessions" / sid / "runs" / f"r{i:03d}.txt").write_text(str(i))
            time.sleep(0.2)

    ws = [threading.Thread(target=write, args=(s,)) for s in sids]
    for w in ws:
        w.start()
    pids = [subprocess.Popen(["sleep", "7"]) for _ in sids]
    env = {**os.environ, "TWO_PROJECT": str(r), "TWO_LOGDIR": str(tmp / "b/log"), "TWO_EVERY_S": "1", "TWO_WAIT_S": "2", "TWO_RETRY_S": "1", "TWO_POLL_S": "0.3"}
    snaps = [subprocess.Popen(["bash", str(HERE / "snap_two.sh"), s, str(p.pid)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for s, p in zip(sids, pids)]
    time.sleep(2)
    (r / ".git/index.lock").write_text("")   # another git holds the index for 3 s
    time.sleep(3)
    (r / ".git/index.lock").unlink()
    for p in pids:
        p.wait()
    stop.set()
    for w in ws:
        w.join()
    rcs = [s.wait(timeout=180) for s in snaps]
    log = (tmp / "b/log/snap_two.log").read_text()
    left = [l for l in git(r, "status", "--porcelain", "--untracked-files=all", "--", "sessions", "checks/sessions").stdout.splitlines() if "big.csv" not in l]
    same = all(git(o, "show", f"main:sessions/{s}/ledger.jsonl").stdout == (r / "sessions" / s / "ledger.jsonl").read_text()
               and git(o, "show", f"main:checks/sessions/{s}.log").stdout == (r / "checks/sessions" / f"{s}.log").read_text() for s in sids)
    names = git(o, "ls-tree", "-r", "--name-only", "main").stdout
    commits = {s: sum(s in l for l in git(o, "log", "--format=%s", "main").stdout.splitlines()) for s in sids}
    say(rcs == [0, 0] and log.count("ended: all committed and pushed") == 2, f"both committers ended with everything committed and pushed (exits {rcs})")
    say(not left and same, "nothing of either session left uncommitted; origin holds each ledger and log as last written")
    say("big.csv" not in names and "s901/runs/r001.txt" in names, "the file over 50 MB left out, the others in")
    say(log.count("git refused the commit") >= 1, f"while another git held the index, the refused commits were tried again ({log.count('git refused the commit')} times)")
    say(min(commits.values()) >= 2, f"commits on origin per session: {commits}")


def lanes_run(tmp, name, args, life, until, trace=(), refuse_after=None, min_run=0, limit=90, models=(MODEL,)):
    """lanes.py on a stand-in; until(rows) says when to create STOP. Returns (rows, its log, exit code, stand-in)."""
    root = project(tmp / name)
    st = Stand(root).serve()
    st.life, st.trace, st.models = dict(life), set(trace), list(models)
    env = env_for(root, st, TWO_STOP=root / "STOP", TWO_LANES_LOG=root / "lanes.log", TWO_SETTLE_S=1, TWO_MIN_RUN_S=min_run, TWO_GONE_S=20, TWO_EVERY_S=0.3)
    p = subprocess.Popen([sys.executable, "-I", str(HERE / "lanes.py"), *args], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t0 = time.time()
    while p.poll() is None and time.time() - t0 < limit:
        if refuse_after is not None and len(st.posts) >= refuse_after:
            st.refuse = "refused by the check"
        if until and until(rows(root)):
            (root / "STOP").write_text("check\n")
        time.sleep(0.3)
    if p.poll() is None:
        p.kill()
    rc = p.wait()
    st.stop_all()
    st.srv.shutdown()
    return rows(root), (root / "lanes.log").read_text() if (root / "lanes.log").is_file() else "", rc, st


def count(rs, b):
    return sum(r["brief"] == b for r in rs)


def overlaps(log):
    """From lanes.log: how many starts came while the other lane's session was running, and whether each pair started with none running."""
    alive, beside, clean = set(), 0, True
    for line in log.splitlines():
        w = line.split()
        if len(w) > 3 and w[2] == "STARTED":
            b = w[6].rstrip(")")   # STARTED s901 (pid 123, long-cable-explore)
            beside += bool(alive - {b})
            clean &= (not alive) if b == EX else alive <= {EX}
            alive.add(b)
        elif len(w) > 3 and w[2] == "ENDED":
            alive.discard(w[4].lstrip("(").rstrip(";"))
    return beside, clean


def part_c(tmp):
    print("C  lanes.py")
    on = ["--on", "both_agree"]
    rs, log, rc, st = lanes_run(tmp, "c1", [EX, MF, "--mode", "lane", "--first", *on], {EX: 2, MF: 6}, lambda rs: count(rs, MF) >= 3)
    say(rc == 0 and "STOP is there" in log and count(rs, MF) >= 3 and count(rs, EX) > count(rs, MF),
        f"mode lane: each lane starts its own brief again when its own session ends ({EX} {count(rs, EX)} starts, {MF} {count(rs, MF)})")
    say(overlaps(log)[0] >= 2, f"mode lane: starts while the other lane's session runs ({overlaps(log)[0]})")
    say(all(b.get("both_agree") is True for b in st.posts) and log.count("STARTED") == len(rs) and log.count("ENDED") >= len(rs) - 2,
        f"every start with both_agree; one log line per start ({log.count('STARTED')}) and per end")
    rs, log, rc, _ = lanes_run(tmp, "c2", [EX, MF, "--first", "--model", MUSE, *on], {EX: 2, MF: 5}, lambda rs: count(rs, MF) >= 3, models=[MUSE])
    pairs = [(a["sid"], b["sid"]) for a, b in zip([r for r in rs if r["brief"] == EX], [r for r in rs if r["brief"] == MF])]
    say(rc == 0 and count(rs, EX) == count(rs, MF) >= 3 and overlaps(log)[1] and "mode both" in log, f"mode both (the default): started again only when both have ended ({len(pairs)} pairs; none began beside a running one)")
    say(rs and all(r["model"] == MUSE for r in rs) and f"model {MUSE}" in log, f"--model goes through to every start ({len(rs)} rows, model {MUSE})")
    rs, log, rc, _ = lanes_run(tmp, "c3", [EX, MF, "--mode", "lane", "--first", *on], {EX: 2, MF: 2}, lambda rs: count(rs, MF) >= 3, trace={EX})
    say(rc == 0 and count(rs, EX) == 1 and count(rs, MF) >= 3 and f"HELD lane {EX}" in log and "Traceback" in log,
        f"mode lane: a Traceback holds that lane, the other goes on ({EX} {count(rs, EX)}, {MF} {count(rs, MF)})")
    rs, log, rc, _ = lanes_run(tmp, "c4", [EX, MF, "--first", *on], {EX: 2, MF: 2}, None, trace={EX}, limit=30)
    say(rc == 0 and count(rs, EX) == 1 and count(rs, MF) == 1 and "nothing more starts in either lane" in log and "no lane left" in log,
        "mode both: a Traceback holds both; lanes.py ends by itself")
    rs, log, rc, _ = lanes_run(tmp, "c5", [EX, MF, "--mode", "lane", "--first", *on], {EX: 2, MF: 2}, None, min_run=600, limit=30)
    say(rc == 0 and len(rs) == 2 and log.count("HELD lane") == 2 and "ended within 10 minutes" in log, "a session that ends within 10 minutes holds its lane")
    rs, log, rc, _ = lanes_run(tmp, "c6", [EX, MF, "--mode", "lane", "--first", *on], {EX: 2, MF: 30}, None, refuse_after=2, limit=12)
    say(count(rs, EX) == 1 and "was refused or failed" in log and f"HELD lane {EX}" in log, "a refused start holds its lane")
    for name, args, stop, want, label in (("c7", [EX, MF], False, "no running session", "without --first, a lane with no running session: it does not begin"),
                                          ("c8", [EX, MF, "--first"], True, "nothing starts until it is deleted", "with STOP there it does not begin")):
        root = project(tmp / name)
        st = Stand(root).serve()
        if stop:
            (root / "STOP").write_text("x")
        p = subprocess.run([sys.executable, "-I", str(HERE / "lanes.py"), *args], env=env_for(root, st, TWO_STOP=root / "STOP", TWO_LANES_LOG=root / "lanes.log"),
                           capture_output=True, text=True, timeout=30)
        say(p.returncode == 1 and want in p.stderr and not st.posts, label)
        st.srv.shutdown()


def part_d(tmp):
    print("D  boot.sh, step 4")
    home = tmp / "d/home"
    r, o = repo(home)
    st = Stand(home).serve()
    st.ghosts = [("s3", EX)]
    for sid in ("s1", "s3", "s4", "s5"):
        (r / "sessions" / sid).mkdir(parents=True)
        (r / "sessions" / sid / "ledger.jsonl").write_text("one\n")
    (r / "checks/sessions").mkdir(parents=True)
    (r / "checks/sessions/s1.log").write_text("log\n")
    git(r, "add", "sessions", "checks"); git(r, "commit", "-q", "-m", "four sessions"); git(r, "push", "-q", "origin", "main")
    for sid in ("s1", "s3"):
        with open(r / "sessions" / sid / "ledger.jsonl", "a") as f:
            f.write("two\n")
    (r / "checks/sessions/s1.log").write_text("log\nmore\n")
    (r / "sessions/s2").mkdir()
    (r / "sessions/s2/ledger.jsonl").write_text("new\n")
    with open(r / "sessions/s4/big.csv", "wb") as f:
        f.truncate(51 * 2 ** 20)
    T = f"twocheck{os.getpid()}_"
    env = {**os.environ, "HOME": str(home), "BOOT_MODEL": st.url + "/v1/models", "BOOT_LIVE": st.url + "/api/status", "BOOT_TMUX": T, "BOOT_LOG": str(tmp / "d/boot.log")}
    dry = subprocess.run(["bash", str(TREE / "checks/autopilot/boot.sh")], env={**env, "BOOT_DRY": "1"}, capture_output=True, text=True, timeout=120).stdout
    say("would commit sessions/s1" in dry and "would commit sessions/s2" in dry and "sessions/s3: running" in dry and "sessions/s4" not in dry and "sessions/s5" not in dry,
        "dry: s1 (changed) and s2 (new) would be committed; s3 is running; s4 (only a file over 50 MB) and s5 (clean) left alone")
    for n in ("vllm", "control", "runner"):   # steps 1 to 3 find theirs there: nothing is started
        subprocess.run(["tmux", "new-session", "-d", "-s", T + n, "sleep 120"])
    try:
        before = git(r, "rev-list", "--count", "main").stdout.strip()
        subprocess.run(["bash", str(TREE / "checks/autopilot/boot.sh")], env=env, capture_output=True, text=True, timeout=120)
        subj = git(o, "log", "--format=%s", "main").stdout.splitlines()
        left = git(r, "status", "--porcelain", "--untracked-files=all").stdout
        boot = (tmp / "d/boot.log").read_text()
    finally:
        for n in ("vllm", "control", "runner"):
            subprocess.run(["tmux", "kill-session", "-t", T + n])
    say(int(git(r, "rev-list", "--count", "main").stdout) - int(before) == 2 and any(s.startswith("s1 as the machine's shutdown left it") for s in subj)
        and any(s.startswith("s2 as the machine's shutdown left it") for s in subj), "real run: one commit each for s1 and s2, pushed to the origin")
    say("sessions/s3/ledger.jsonl" in left and "sessions/s4/big.csv" in left and "sessions/s1" not in left and "sessions/s2" not in left and "checks/sessions" not in left,
        "s3 (running) and the file over 50 MB stay uncommitted; nothing of s1 and s2 left")
    say("already there" in boot and "started tmux" not in boot, "steps 1 to 3 started nothing (each found its own there)")
    st.srv.shutdown()


if __name__ == "__main__":
    which = sys.argv[1:] or ["A", "B", "C", "D"]
    with tempfile.TemporaryDirectory(prefix="check_two_") as t:
        tmp = Path(t)
        for k in which:
            {"A": part_a, "B": part_b, "C": part_c, "D": part_d}[k](tmp)
    print("RESULT:", "PASS" if not FAILED else f"FAIL {FAILED}")
    sys.exit(1 if FAILED else 0)
