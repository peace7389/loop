"""Checks of checks/autopilot/runner.py against a stand-in server and a scratch project (nothing real starts).
    ~/miniforge3/bin/python3 test_runner.py SCRATCH_DIR     (TPORT: a free port for the stand-in, default 8657)"""
import http.server, json, os, shutil, subprocess, sys, threading, time
from pathlib import Path
RUNNER = str(Path(__file__).resolve().parent / "runner.py")   # this tree's runner
ROOT = Path(sys.argv[1]); PORT = int(os.environ.get("TPORT", "8657"))
S = {"status": {}, "code": 200, "answer": {"id": "s093", "pid": 4242}, "model": True, "posts": []}
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, obj):
        b = json.dumps(obj).encode(); self.send_response(code); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/api/status": return self.send(200, {"control": True, "session": S["status"]})
        if self.path == "/v1/models": return self.send(200, {"data": [{"id": "m"}]}) if S["model"] else self.send(500, {"err": 1})
        self.send(404, {})
    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/stop":
            S.setdefault("stops", []).append(b); return self.send(200, {"stopped": b.get("session")})
        S["posts"].append(b)
        self.send(S["code"], S["answer"] if S["code"] == 200 else {"error": "refused"})
srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
GOOD = json.load(open("/home/chunguck.kim/project/checks/autopilot/body_s092.json"))
FAILS = []
# how a session ends, as loop.py leaves it (2026-12-18): session.json's how, whether there is a report (report.json and a report record in the
# ledger), the log's last line. A stop from outside or a harness error leaves no "stopped:" line (sys.exit in the signal handler; raise).
ENDS = {"clean": ("all simulations used, report given in the last turn", True, "stopped: session {sid}, all simulations used, report given in the last turn, 12 simulations, 8 turns, ledger x"),
        "model": ("done by the model", True, "stopped: session {sid}, done by the model, 10 simulations, 10 turns, ledger x"),
        "unusable": ("3 turns in a row without a usable answer, report given in the last turn", True, "stopped: session {sid}, 3 turns in a row without a usable answer, report given in the last turn, 9 simulations, 9 turns, ledger x"),
        "noreport": ("all simulations used, no usable report", False, "stopped: session {sid}, all simulations used, no usable report, 12 simulations, 13 turns, ledger x"),
        "outside": ("stopped from outside", False, ""),
        "outside_line": ("stopped from outside", False, "stopped: session {sid}, stopped from outside, 3 simulations, 2 turns, ledger x"),
        "crash": ("harness error: KeyError", False, "Traceback (most recent call last):\nKeyError: 'x'"),
        "modelserver": ("model server error", False, "stopped: session {sid}, model server error, 4 simulations, 5 turns, ledger x")}
def setup(sessions=(("s091", "long-cable-length", "clean"), ("s092", "long-cable-compare-3", "clean")), queue=(), current=GOOD, old=True):
    shutil.rmtree(ROOT, ignore_errors=True)
    p = ROOT / "project"; a = p / "checks/autopilot"; a.mkdir(parents=True, mode=0o755); (p / "checks/sessions").mkdir(); os.chmod(p / "checks", 0o755)
    for x in (ROOT, p): os.chmod(x, 0o755)
    for sid, brief, end in sessions:
        how, report, line = ENDS[end]
        d = p / "sessions" / sid; d.mkdir(parents=True); (d / "session.json").write_text(json.dumps({"id": sid, "brief": brief, "how": how, "ended": "2026-12-18T17:03:12"}))
        (d / "ledger.jsonl").write_text(json.dumps({"id": "T1", "type": "turn", "body": {}}) + "\n" + (json.dumps({"id": "R1", "type": "report", "body": {}}) + "\n" if report else ""))
        if report: (d / "report.json").write_text("{}")
        lf = p / "checks/sessions" / f"{sid}.log"; lf.write_text(f"python3 harness/loop.py --session {sid} --brief {brief}\nsession {sid}\n" + (line.format(sid=sid) + "\n" if line else ""))
        if old: os.utime(lf, (time.time() - 300, time.time() - 300))
    q = a / "queue"; q.mkdir(mode=0o700)
    for name, body in queue:
        (q / name).write_text(json.dumps(body)); os.chmod(q / name, 0o600)
    if current is not None:
        (a / "current_setup.json").write_text(json.dumps(current)); os.chmod(a / "current_setup.json", 0o644)
    S.update(status={}, code=200, answer={"id": "s093", "pid": 4242}, model=True, posts=[])
    return p
def run(p, server=f"http://127.0.0.1:{PORT}", **extra):
    env = {**os.environ, "RUNNER_PROJECT": str(p), "RUNNER_SERVER": server, "RUNNER_MODEL": f"http://127.0.0.1:{PORT}/v1/models",
           "RUNNER_SNAP": "touch {project}/snap-{sid}-{pid}", "RUNNER_BOOT": "1", **extra}
    r = subprocess.run([sys.executable, "-I", RUNNER, "--once"], env=env, capture_output=True, text=True, timeout=60)
    return r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "NO OUTPUT " + r.stderr[-300:]
def say(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  [{extra}]" if extra else "")); ok or FAILS.append(name)
paused = lambda p: (p / "checks/autopilot/PAUSE").read_text().strip() if (p / "checks/autopilot/PAUSE").exists() else ""
logged = lambda p: (p / "checks/autopilot/runner.log").read_text() if (p / "checks/autopilot/runner.log").exists() else ""

p = setup(); S["status"] = {"id": "s092", "running": True}; out = run(p)
say("R1 a session running: nothing started", out == "s092 running" and not S["posts"] and not paused(p), out)
a = dict(GOOD, number_context=False); b = dict(GOOD, brief="long-cable-length")
p = setup(queue=(("01_a.json", a), ("02_b.json", b))); out = run(p)
q = p / "checks/autopilot/queue"
say("R2 clean end: the first queued file starts, moves to started/, its committer runs", out == "started s093" and S["posts"] == [a]
    and not (q / "01_a.json").exists() and (q / "started/01_a.s093.json").exists() and (q / "02_b.json").exists() and (p / "snap-s093-4242").exists()
    and "STARTED s093" in (p / "checks/autopilot/runner.log").read_text(), out)
say("R2b log and queue are the owner's alone", oct((p / "checks/autopilot/runner.log").stat().st_mode & 0o777) == "0o600" and oct((q / "started").stat().st_mode & 0o777) == "0o700")
p = setup(sessions=(("s091", "long-cable-length", "clean"), ("s092", "long-cable-compare-3", "model"))); out = run(p)
say("R2c 'done by the model' counts as clean", out == "started s093" and len(S["posts"]) == 1, out)
for end in ("outside", "outside_line"):
    p = setup(sessions=(("s091", "long-cable-length", "clean"), ("s092", "long-cable-compare-3", end))); out = run(p)
    say(f"R3 newest stopped by hand ({'session.json' if end == 'outside' else 'its log line'}): PAUSE, nothing started", out == "paused" and not S["posts"] and "by hand" in paused(p), paused(p)[20:100])
(p / "checks/autopilot/PAUSE").unlink(); out = run(p)
say("R3b PAUSE deleted by a person: the next one starts, the same session does not pause it again", out == "started s093" and len(S["posts"]) == 1, out)
p = setup(sessions=(("s091", "long-cable-length", "clean"), ("s092", "long-cable-compare-3", "unusable"))); out = run(p)
say("R3c one unclean end with a report and no error, 5 min ago: waits for the 10 min grace, no PAUSE", "10 min after" in out and not S["posts"] and not paused(p), out[:90])
out = run(p, RUNNER_GRACE="200")
say("R3d the same, grace over: the next starts", out == "started s093" and len(S["posts"]) == 1, out)
p = setup(sessions=(("s091", "long-cable-length", "unusable"), ("s092", "long-cable-compare-3", "unusable"))); out = run(p, RUNNER_GRACE="0")
say("R3e two unclean ends in a row (both with a report): no PAUSE (12-21), waits 60 min after the second", "60 min after" in out and "second unclean end in a row" in out
    and not S["posts"] and not paused(p), out[:120])
out = run(p, RUNNER_GRACE="0", RUNNER_BACKOFF="200")
say("R3f the same, 60 min over: goes on", out == "started s093", out)
p = setup(sessions=(("s091", "long-cable-length", "clean"), ("s092", "long-cable-compare-3", "outside")))
(p / "checks/autopilot/runner_stopped.json").write_text('["s092"]'); out = run(p, RUNNER_GRACE="0")
say("R3g stopped by the runner itself (stuck): not 'by hand'; no report: a LOST run in the log, no PAUSE, the next starts (12-21)", out == "started s093"
    and not paused(p) and "LOST s092 ended" in logged(p) and "a stop by this runner" in logged(p) and "no report" in logged(p), out)
p = setup(sessions=(("s091", "long-cable-length", "clean"), ("s092", "long-cable-compare-3", "clean"), ("s093", "someone-elses-brief", "outside")))
S["answer"] = {"id": "s094", "pid": 1}; out = run(p)
say("R3h a colleague's session of another brief stopped by hand: not counted, the next starts", out == "started s094" and not paused(p), out)
p = setup(); (p / "checks/autopilot/PAUSE").write_text("merge"); out = run(p)
say("R4 PAUSE present: nothing started, PAUSE kept", out == "paused" and not S["posts"] and paused(p) == "merge", out)
p = setup(); out = run(p)
say("R5 queue empty, last two not both main (s091 is a hold-out): current setup on the main brief", out == "started s093" and S["posts"] == [GOOD], str(S["posts"][:1])[:60])
p = setup(sessions=(("s092", "long-cable-compare-3", "clean"), ("s093", "long-cable-compare-3", "clean"))); out = run(p)
say("R5b queue empty, last two main: the hold-out", out == "started s093" and S["posts"] == [dict(GOOD, brief="long-cable-length")], str(S["posts"][:1])[:60])
for name, body in (("trim off", dict(GOOD, trim=False)), ("continue a session", dict(GOOD, session="s050")), ("another brief", dict(GOOD, brief="long-cable-compare-4")),
                   ("temperature", dict(GOOD, temperature=0.7)), ("budget", dict(GOOD, budget=40)), ("researcher model", dict(GOOD, researcher_model="x")),
                   ("supervisor not local", dict(GOOD, supervisor_model="deepseek")), ("switch not on/off", dict(GOOD, ideas="yes")), ("not an object", [GOOD])):
    p = setup(queue=(("01_x.json", body),)); out = run(p)
    q = p / "checks/autopilot/queue"
    ok1 = out == "set aside" and not S["posts"] and (q / "refused/01_x.json").exists() and not paused(p)
    out2 = run(p)
    say(f"R6 queued file not allowed ({name}): set aside, then the current setup starts", ok1 and out2 == "started s093" and S["posts"] == [GOOD], out)
p = setup(current=dict(GOOD, trim=False)); out = run(p)
say("R6a current_setup.json not allowed: waits, no PAUSE, nothing started", out.startswith("waiting: current_setup") and not S["posts"] and not paused(p), out[:80])
p = setup(queue=(("01_x.json", GOOD),)); os.chmod(p / "checks/autopilot/queue/01_x.json", 0o620); out = run(p)
say("R6b queued file writable by the group: PAUSE (security)", out == "paused" and not S["posts"] and "someone else" in paused(p), paused(p)[20:120])
p = setup(); os.chmod(p / "checks/autopilot", 0o775); out = run(p)
say("R6c the runner's folder writable by the group: PAUSE (security)", out == "paused" and not S["posts"], paused(p)[20:120])
p = setup(); os.chmod(p / "checks/autopilot/current_setup.json", 0o664); out = run(p)
say("R6d current_setup.json writable by the group: PAUSE (security)", out == "paused" and not S["posts"], paused(p)[20:120])
p = setup(); S["model"] = False; out = run(p)
say("R7 model server not answering: waits, no PAUSE", out.startswith("waiting: the local model") and not S["posts"] and not paused(p), out[:60])
p = setup(queue=(("01_a.json", GOOD),)); S["code"] = 409; out = run(p)
say("R8 409 (someone else's session): waits, file kept, no PAUSE", out.startswith("waiting: the server says") and (p / "checks/autopilot/queue/01_a.json").exists() and not paused(p), out[:60])
p = setup(old=False); out = run(p)
say("R9 newest ended under 60 s ago: settling", "1 min after" in out and not S["posts"], out)
p = setup(current=None); out = run(p)
say("R10 nothing planned: waits, no PAUSE", out.startswith("waiting: the queue is empty") and not S["posts"] and not paused(p), out)
p = setup(queue=(("01_a.json", GOOD),)); S["code"] = 400; out = run(p)
say("R11 server refuses a queued file (400): set aside, no PAUSE", out == "set aside" and (p / "checks/autopilot/queue/refused/01_a.json").exists() and not paused(p), out)
p = setup(); S["code"] = 400; out = run(p)
say("R11b server refuses the current setup (400): waits, no PAUSE", out.startswith("waiting: the server refused") and not paused(p), out[:60])
p = setup(); out = run(p, server="http://127.0.0.1:9")
say("R12 live server down: waits, no PAUSE", out.startswith("waiting: the live server") and not paused(p), out[:50])
p = setup(); S["answer"] = {"error": "x"}; out = run(p)
say("R13 answer without id/pid: PAUSE", out == "paused" and "no session id" in paused(p), paused(p)[20:100])
# stuck: in this process, two rounds with the ledger unchanged and STUCK=0
p = setup(); led = p / "sessions/s092/ledger.jsonl"; led.write_text("x\n")
os.environ.update(RUNNER_PROJECT=str(p), RUNNER_SERVER=f"http://127.0.0.1:{PORT}", RUNNER_MODEL=f"http://127.0.0.1:{PORT}/v1/models", RUNNER_STUCK="0")
sys.path.insert(0, str(Path(RUNNER).parent)); import importlib, runner; importlib.reload(runner); runner.QUEUE.mkdir(mode=0o700, exist_ok=True)
S["status"] = {"id": "s092", "running": True}; S["stops"] = []
o1 = runner.round_(); o2 = runner.round_()
say("R15 a session stuck past the limit: stopped through the server, noted as the runner's own stop", o1 == "s092 running" and o2 == "s092 stopped (stuck)"
    and S["stops"] == [{"session": "s092"}] and json.loads((p / "checks/autopilot/runner_stopped.json").read_text()) == ["s092"], f"{o1} / {o2}")
led.write_text("x\ny\n"); S["stops"] = []; o3 = runner.round_()
say("R15b a session whose ledger grows: not stopped", o3 == "s092 running" and not S["stops"], o3)
# 12-18 (the operator): a session that ends with a harness error or without a report: PAUSE, nothing more starts until a person looks.
# Real stored sessions (session.json, report.json, the ledger with its draft records left out, the log) in the scratch project.
REAL = Path("/home/chunguck.kim/project")
def real(p, sid, log_extra=""):
    d = p / "sessions" / sid; d.mkdir(parents=True)
    for f in ("session.json", "report.json"):
        if (REAL / "sessions" / sid / f).is_file(): shutil.copy(REAL / "sessions" / sid / f, d / f)
    with open(REAL / "sessions" / sid / "ledger.jsonl") as f, open(d / "ledger.jsonl", "w") as g:
        for l in f:
            if l.strip() and json.loads(l).get("type") != "draft": g.write(l)
    lf = p / "checks/sessions" / f"{sid}.log"; lf.write_text((REAL / "checks/sessions" / f"{sid}.log").read_text() + log_extra)
    os.utime(lf, (time.time() - 300, time.time() - 300))
def real_pair(a, b, log_extra=""):
    p = setup(sessions=()); real(p, a); real(p, b, log_extra); S["answer"] = {"id": f"s{int(b[1:]) + 1:03d}", "pid": 4242}; return p
p = real_pair("s115", "s116"); out = run(p)
say("R16 a stored good end (s116): the next starts, no PAUSE", out == "started s117" and S["posts"] == [GOOD] and not paused(p), out)
p = real_pair("s096", "s097"); out = run(p)
say("R17 a stored end without a report (s097: no report record, no report.json): no PAUSE (12-21), waits the 10 min grace", "10 min after" in out
    and not S["posts"] and not paused(p), out[:120])
say("R17b the LOST line in the runner's log", "LOST s097 ended 12-16 11:50:39 with no report" in logged(p) and "made up by one more session" in logged(p), logged(p)[-200:])
out = run(p, RUNNER_GRACE="0")
say("R17c the grace over: the next starts", out == "started s098" and len(S["posts"]) == 1 and not paused(p), out)
p = real_pair("s115", "s116"); S["status"] = {"id": "s116", "running": False, "returncode": 1}; out = run(p)
say("R18 s116's files, its process ended with return code 1: LOST in the log, no PAUSE, waits the 10 min grace (not 1 min)", "10 min after" in out
    and not S["posts"] and not paused(p) and "a harness error (return code 1)" in logged(p), out[:120])
p = real_pair("s115", "s116"); S["status"] = {"id": "s116", "running": False, "returncode": 0}; out = run(p)
say("R18b return code 0: the next starts", out == "started s117" and not paused(p), out)
p = real_pair("s115", "s116", log_extra="Traceback (most recent call last):\n  File \"x\", line 1\nKeyError: 'window'\n"); out = run(p)
say("R19 s116's files with a new Traceback in its log: LOST in the log, no PAUSE, waits", "10 min after" in out and not S["posts"] and not paused(p)
    and "1 new Traceback in checks/sessions/s116.log" in logged(p), out[:120])
p = real_pair("s089", "s090"); out = run(p)
say("R20 s090 (continued by hand after a Traceback, then a report): the old Traceback is not counted, the next starts", out == "started s091" and not paused(p), out)
for end, words in (("crash", "a harness error (1 new Traceback in checks/sessions/s092.log; session.json: harness error: KeyError) and no report"),
                   ("modelserver", "a harness error (session.json: model server error) and no report"), ("noreport", "with no report")):
    p = setup(sessions=(("s091", "long-cable-length", "clean"), ("s092", "long-cable-compare-3", end))); out = run(p)
    say(f"R21 one end '{end}': LOST in the log, no PAUSE, waits the grace", "10 min after" in out and not S["posts"] and not paused(p) and words in logged(p), out[:120])
# scoring and filing (12-18, decision 5): the runner starts checks/autopilot/file_session.py (here a stand-in that notes its arguments
# and takes 5 s) only when filing.json says {"on": true}
STAND_IN = "import json, sys, time\nfrom pathlib import Path\nPath(__file__).with_name('filer-' + '-'.join(sys.argv[1:]) + '.json').write_text(json.dumps(sys.argv[1:]))\ntime.sleep(5)\n"
def filing(p, on=True, mode=0o600):
    a = p / "checks/autopilot"; (a / "file_session.py").write_text(STAND_IN); os.chmod(a / "file_session.py", 0o644)
    if on is not None: (a / "filing.json").write_text(json.dumps({"on": on})); os.chmod(a / "filing.json", mode)
def filers(p, wait=10):
    t = time.time()
    while time.time() - t < wait:
        got = sorted(f.name for f in (p / "checks/autopilot").glob("filer-*.json"))
        if got: return got
        time.sleep(0.2)
    return []
p = setup(); filing(p, on=None); out = run(p)
say("R22 filing.json absent: the start as before, no filing started", out == "started s093" and not filers(p, 2) and "filing" not in (p / "checks/autopilot/runner.log").read_text(), out)
p = setup(); filing(p, on=False); out = run(p)
say("R22b filing.json says off: no filing started", out == "started s093" and not filers(p, 2), out)
p = setup(); filing(p); t0 = time.time(); out = run(p); took = time.time() - t0
say("R23 filing on: the next session starts first and the round does not wait for the filing (5 s)", out == "started s093" and S["posts"] == [GOOD] and took < 4, f"{took:.1f} s")
say("R23b ... then the session that ended (s092) is filed in the background, told the new one (s093, pid 4242)", filers(p) == ["filer-s092-s093-4242.json"]
    and "filing s092 in the background" in (p / "checks/autopilot/runner.log").read_text(), str(filers(p)))
p = real_pair("s115", "s116"); filing(p); S["status"] = {"id": "s116", "running": False, "returncode": 1}; out = run(p, RUNNER_GRACE="0")
say("R24 filing on, a harness error in a session with a report: the next starts, and s116 is filed after it", out == "started s117" and not paused(p)
    and filers(p) == ["filer-s116-s117-4242.json"], str(filers(p)))
p = real_pair("s096", "s097"); filing(p); out = run(p, RUNNER_GRACE="0")
say("R24b filing on, no report (s097): the next starts; the filer is told (it files nothing without a report)", out == "started s098" and not paused(p)
    and filers(p) == ["filer-s097-s098-4242.json"], str(filers(p)))
# 12-21: a session stopped by the machine's shutdown (s139: ended 20:03:52, the machine started again 20:16:48) is a lost run, not a
# stop by hand. Test sessions end 2026-12-18T17:03:12.
END = time.mktime(time.strptime("2026-12-18T17:03:12", "%Y-%m-%dT%H:%M:%S"))
for end in ("outside", "outside_line"):
    p = setup(sessions=(("s091", "long-cable-length", "clean"), ("s092", "long-cable-compare-3", end))); out = run(p, RUNNER_BOOT=str(END + 13 * 60))
    say(f"R26 stopped from outside 13 min before the machine started ({end}): the shutdown's, LOST, no PAUSE, waits the grace", "10 min after" in out
        and "machine's shutdown" in out and not S["posts"] and not paused(p) and "LOST s092" in logged(p), out[:120])
    out = run(p, RUNNER_BOOT=str(END + 13 * 60), RUNNER_GRACE="0")
    say(f"R26b ... the grace over ({end}): the next starts", out == "started s093" and not paused(p), out)
p = setup(sessions=(("s091", "long-cable-length", "clean"), ("s092", "long-cable-compare-3", "outside"))); out = run(p, RUNNER_BOOT=str(END + 3 * 3600))
say("R26c stopped from outside 3 h before the machine started: a person's stop, PAUSE", out == "paused" and "by hand" in paused(p), paused(p)[20:100])
p = setup(sessions=(("s091", "long-cable-length", "clean"), ("s092", "long-cable-compare-3", "outside"))); out = run(p, RUNNER_BOOT=str(END - 600))
say("R26d stopped from outside after the machine started: a person's stop, PAUSE", out == "paused" and "by hand" in paused(p), paused(p)[20:100])
BOOT = next(float(l.split()[1]) for l in open("/proc/stat") if l.startswith("btime "))
p = real_pair("s138", "s139"); out = run(p, RUNNER_BOOT=str(BOOT), RUNNER_GRACE="0")
say("R26e the real s139 (shutdown 12-21 20:03, this machine's real start): LOST, no PAUSE, the next starts", out == "started s140" and not paused(p)
    and "LOST s139 ended 12-21 20:03:52 with no report" in logged(p) and "machine's shutdown" in logged(p), out)
p = setup(); filing(p, mode=0o620); out = run(p)
say("R25 filing.json writable by the group: PAUSE (security), nothing started", out == "paused" and not S["posts"] and "filing.json" in paused(p), paused(p)[20:120])
p = setup(); filing(p); os.chmod(p / "checks/autopilot/file_session.py", 0o664); out = run(p)
say("R25b filing on, file_session.py writable by the group: PAUSE (security)", out == "paused" and not S["posts"] and "file_session.py" in paused(p), paused(p)[20:120])
for f in ("body_s092.json", "body_s089.json", "body_holdout.json"):
    say(f"R14 the real {f} passes the body check", runner.check_body(json.load(open(f"/home/chunguck.kim/project/checks/autopilot/{f}"))) is None)
say("R14b keep_open (queue item 2, 12-16): true or false, on either brief; anything else refused", runner.check_body({**GOOD, "keep_open": True}) is None
    and runner.check_body({**GOOD, "keep_open": True, "brief": "long-cable-length"}) is None and runner.check_body({**GOOD, "keep_open": False}) is None
    and "keep_open" in str(runner.check_body({**GOOD, "keep_open": "on"})))
say("R14c compact_record (the operator, 12-31 ~22:05): true or false, on either brief; anything else refused", runner.check_body({**GOOD, "compact_record": True}) is None
    and runner.check_body({**GOOD, "compact_record": True, "brief": "long-cable-length"}) is None and runner.check_body({**GOOD, "compact_record": False}) is None
    and "compact_record" in str(runner.check_body({**GOOD, "compact_record": "on"})) and "compact_recrd" in str(runner.check_body({**GOOD, "compact_recrd": True})))
print(f"{len(FAILS)} failed" if FAILS else "all passed"); srv.shutdown()
