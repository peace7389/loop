"""Checks of checks/autopilot/file_session.py (the runner scores and files each session: the operator's decision 5 of 12-18), in a scratch
folder. Nothing real is written: the repo (HISTORY.md, plans/autopilot.md, counts.jsonl, the sessions' records without drafts) is a
scratch git repo whose push goes to a scratch remote, and the blind folder (map.json, inputs, scores) is a scratch copy. The state
simulated is the real one at the moment s117 started: s114, s115 and s116 ended and not yet filed.
  A. s116 filed with a stand-in scorer that answers its stored verdict: every step, then again (nothing done twice), then s115 (the
     hold-out) while another commit holds the index, then s114 with a verdict whose sums do not add up, then s097 (no report).
  B. with --call only: ONE real scorer call (claude -p, claude-opus-5-5, effort max) on s116's stored blind input R331.json; the
     verdict goes to the scratch folder and is compared with the stored blind/scores/R331.json (never overwritten). 12-18: 430 s, $1.18.
    ~/miniforge3/bin/python3 test_file_session.py SCRATCH_DIR [--call]"""
import hashlib, json, os, re, shutil, subprocess, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REAL, REAL_BLIND = Path("/home/chunguck.kim/project"), Path("/home/chunguck.kim/research/tools/autopilot/blind")
PY = "/home/chunguck.kim/miniforge3/bin/python3"
SCR = Path(sys.argv[1]).resolve()
assert "scr_" in str(SCR) or "scratch" in str(SCR), "a scratch folder, please"
FAILS = []


def say(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  [{extra}]" if extra else ""), flush=True)
    ok or FAILS.append(name)


def git(*a):
    return subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True)


# ---- the scratch repo and blind folder ----
shutil.rmtree(SCR, ignore_errors=True)
REPO, BLIND, UNCHECKED = SCR / "project", SCR / "blind", SCR / "unchecked"
(REPO / "plans").mkdir(parents=True)
(REPO / "checks/autopilot").mkdir(parents=True)
(BLIND / "scores").mkdir(parents=True)
shutil.copy(REAL_BLIND / "map.json", BLIND / "map.json")
MAP = json.loads((BLIND / "map.json").read_text())
UNFILED = ("s114", "s115", "s116")
later = lambda sid: int(sid[1:]) >= 114   # rows and lines of s114 on are taken out (filed later by hand or by the runner)
hist = [l for l in (REAL / "HISTORY.md").read_text().split("\n") if not any(later(s) for s in re.findall(r"\*\*(s\d+),", l))]
(REPO / "HISTORY.md").write_text("\n".join(hist))
plan = []
for l in (REAL / "plans/autopilot.md").read_text().split("\n"):
    m = re.match(r"\| (s\d+) \|", l)
    if m and int(m.group(1)[1:]) >= 117:
        continue
    if m and m.group(1) in UNFILED:
        c = [x.strip() for x in l.strip("|").split("|")]
        l = f"| {c[0]} | {c[1]} | {c[2]} | |  | {c[5]} | started by the runner (pid 1) |"
    plan.append(l)
(REPO / "plans/autopilot.md").write_text("\n".join(plan))
BACKFILL = [c for c in (json.loads(l) for l in (HERE / "counts.jsonl").read_text().splitlines() if l.strip()) if c.get("filed_by") == "backfill"]
(REPO / "checks/autopilot/counts.jsonl").write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in BACKFILL if not later(c["session"])))
for sid in (*UNFILED, "s097", "s117"):   # the records the counts read; s117 (running) only its session.json
    d = REPO / "sessions" / sid
    d.mkdir(parents=True)
    shutil.copy(REAL / "sessions" / sid / "session.json", d / "session.json")
    if sid == "s117":
        continue
    if (REAL / "sessions" / sid / "report.json").is_file():
        shutil.copy(REAL / "sessions" / sid / "report.json", d / "report.json")
    with open(REAL / "sessions" / sid / "ledger.jsonl") as f, open(d / "ledger.jsonl", "w") as g:
        for l in f:
            if l.strip() and json.loads(l).get("type") != "draft":
                g.write(l)
subprocess.run(["git", "init", "-q", "-b", "main", str(REPO)], check=True)
git("config", "user.name", "check"); git("config", "user.email", "check@localhost")
(REPO / ".gitignore").write_text("checks/autopilot/runner.log\nchecks/autopilot/filing/\n")
git("add", "-A"); git("commit", "-q", "-m", "base")
subprocess.run(["git", "init", "-q", "--bare", str(SCR / "remote.git")], check=True)
git("remote", "add", "origin", str(SCR / "remote.git")); git("push", "-q", "origin", "main")
STAND_IN = SCR / "stand_in.py"
STAND_IN.write_text("""import json, sys
v = open(sys.argv[1]).read(); sys.stdin.read()
if sys.argv[2:] == ["badsum"]:
    d = json.loads(v); d["score"] = 9.0; v = json.dumps(d)
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": v, "total_cost_usd": 0.0, "num_turns": 3,
                  "modelUsage": {"stand-in": {}}, "permission_denials": []}))
""")
ENV = {**os.environ, "FILE_PROJECT": str(REPO), "FILE_BLIND": str(BLIND), "FILE_UNCHECKED": str(UNCHECKED), "PYTHONDONTWRITEBYTECODE": "1"}


def file(sid, *more, verdict_of=None, mode="", tries="40"):
    v = REAL_BLIND / "scores" / f"{MAP[verdict_of or sid]}.json"
    env = {**ENV, "FILE_SCORER": f"{PY} -I {STAND_IN} {v} {mode}".strip(), "FILE_GIT_TRIES": tries}
    t0 = time.time()
    r = subprocess.run([PY, "-I", str(HERE / "file_session.py"), sid, *more], env=env, capture_output=True, text=True, timeout=1200)
    return r, time.time() - t0


def log():
    f = REPO / "checks/autopilot/runner.log"
    return f.read_text() if f.is_file() else ""


def commits():
    return git("rev-list", "--count", "HEAD").stdout.strip()


# ---- 0. the prompts are the 12-18 scorers' prompts word for word ----
SHA = {"R331": "c94e2f7743e249fcc3e87fe9b7760732dd6ddb05a175a43c7850d4725db933a9",   # sha256 of the prompt the scorer of R331 got (transcript 88390d52, 12-18 16:19)
       "R939": "d6d38b675d88235f83f8895828e8c0d2662f85e77c7eef4154efdda08793cfe8"}   # and of R939's (the hold-out's)
for name, kind in (("R331", "main"), ("R939", "holdout")):
    got = hashlib.sha256((HERE / f"scorer_prompt_{kind}.txt").read_text().replace("R###", name).encode()).hexdigest()
    say(f"F0 scorer_prompt_{kind}.txt with {name} is the prompt its 12-18 scorer got, byte for byte", got == SHA[name], got[:16])
sys.path.insert(0, str(HERE))
os.environ.update(FILE_PROJECT=str(REPO), FILE_BLIND=str(BLIND), FILE_UNCHECKED=str(UNCHECKED))
import file_session as fs   # noqa: E402
cmd = fs.scorer_command(fs.settings(), REAL_BLIND / "KEY.md", REAL_BLIND / "R331.json")
say("F0b the scorer's command: claude-opus-5-5, only Read, allowed to read the two files only (each by its path and its real path), no prompts, no account settings/MCP/hooks",
    cmd[cmd.index("--model") + 1] == "claude-opus-5-5" and cmd[cmd.index("--tools") + 1] == "Read"
    and cmd[cmd.index("--allowedTools") + 1:cmd.index("--permission-mode")] == [f"Read(/{REAL_BLIND}/KEY.md)", f"Read(/{os.path.realpath(REAL_BLIND / 'KEY.md')})",
                                                                               f"Read(/{REAL_BLIND}/R331.json)", f"Read(/{os.path.realpath(REAL_BLIND / 'R331.json')})"]
    and cmd[cmd.index("--permission-mode") + 1] == "dontAsk" and cmd[cmd.index("--permission-prompts") + 1] == "none"
    and all(x in cmd for x in ("--safe-mode", "--strict-mcp-config", "--no-session-persistence", "--disable-slash-commands")), " ".join(cmd[2:8]))

# ---- A. the sessions in the order they ended: s114, s115, s116 ----
# s114 with a verdict whose sums do not add up: not filed, kept for a person outside the repo
n1 = commits()
r, _ = file("s114", "s115", "1", mode="badsum")
last = log().strip().split("\n")[-1]
say("F10 a verdict whose sum is wrong: FILING FAILED in the runner's log, no score file, the answer kept outside the repo, no commit",
    r.returncode == 1 and "FILING s114 FAILED" in last and "score 9.0 is not the sum of its points (2.5)" in last and not (BLIND / "scores/R618.json").exists()
    and len(list(UNCHECKED.glob("R618.*.json"))) == 1 and commits() == n1 and "**s114," not in (REPO / "HISTORY.md").read_text(), last[-200:])
r, _ = file("s114", "s115", "1")
say("F10b ... filed at the next try with its own verdict", r.returncode == 0 and "FILED s114: blind 2.5 (2.5)" in log() and (BLIND / "scores/R618.json").is_file()
    and commits() == str(int(n1) + 1), log().strip().split("\n")[-1][-150:])
# s115, the hold-out, while another commit holds the index (snap.sh at a session's start)
lock = REPO / ".git/index.lock"
lock.write_text("")
held = {}
def release():
    t0 = time.time()
    while time.time() - t0 < 600 and not any(json.loads(l)["session"] == "s115" for l in (REPO / "checks/autopilot/counts.jsonl").read_text().splitlines()):
        time.sleep(0.2)
    time.sleep(7)
    held["released"] = time.time(); lock.unlink()
th = threading.Thread(target=release); th.start()
r, took = file("s115", "s116", "379000")
th.join()
done = time.time()
h = (REPO / "HISTORY.md").read_text(); row = h.rstrip("\n").split("\n")[-1]
r115 = next((l for l in (REPO / "plans/autopilot.md").read_text().split("\n") if l.startswith("| s115 |")), "")
say("F9 s115 (hold-out) filed although the index was held for 7 s: it waited and committed after", r.returncode == 0 and "FILED s115: blind 4.5 of 7 (4.5)" in log()
    and "released" in held and git("log", "-1", "--format=%s").stdout.startswith("s115 filed by the runner"), (r.stdout + r.stderr)[-300:] if r.returncode else f"{took:.0f} s")
say("F9b its rows: blind 4.5 of 7 (4.5), seven points, no point 3/5 counts (the main key's), no started row for s116 (it has its row)",
    "ended: blind 4.5 of 7 (4.5 with the ideas list)" in row and "Point 1 partly, 2 partly, 3 yes, 4 partly, 5 yes, 6 partly, 7 partly." in row
    and "point 3" not in row and r115.startswith("| s115 | length (hold-out) | kept setup on the hold-out | | 4.5 of 7 (4.5) | autopilot 27 |")
    and (REPO / "plans/autopilot.md").read_text().count("| s116 |") == 1, r115[:140])
print("    the hold-out's HISTORY row:", row[:500])

# ---- A. s116, every step (s114 and s115 filed above, as the runner would have) ----
before = {f: (REPO / f).read_text() for f in fs.FILES}
n0 = commits()
r, took = file("s116", "s117", "379822")
say("F1 s116 filed: exit 0, a FILED line in the runner's log", r.returncode == 0 and "FILED s116: blind 2.0 (2.5)" in log(), (r.stdout + r.stderr)[-300:] if r.returncode else f"{took:.0f} s")
mine, stored = BLIND / "R331.json", REAL_BLIND / "R331.json"
say("F2 build_blind wrote s116's input under its name in map.json (R331), in the scratch blind folder", mine.is_file() and json.loads((BLIND / "map.json").read_text())["s116"] == "R331")
say("F2b ... the same input the 12-18 scorer read (blind/R331.json)", mine.is_file() and json.loads(mine.read_text()) == json.loads(stored.read_text()))
sv = BLIND / "scores/R331.json"
say("F3 the verdict saved as scores/R331.json, the stored format (one JSON object: name, points, score, score_with_b)",
    sv.is_file() and json.loads(sv.read_text()) == json.loads((REAL_BLIND / "scores/R331.json").read_text()))
lines = [json.loads(l) for l in (REPO / "checks/autopilot/counts.jsonl").read_text().splitlines()]
new = [c for c in lines if c["session"] == "s116"]
back = next(c for c in BACKFILL if c["session"] == "s116")
same = {k for k in back if k not in ("filed_by",) and new and new[0].get(k) == back[k]}
say("F4 one counts line for s116, the same counts as the backfill's", len(new) == 1 and same == set(back) - {"filed_by"} and new[0]["filed_by"] == "runner",
    str(sorted(set(back) - same - {"filed_by"})))
say("F4b its counts: point 3 yes (yes), point 5 partly (partly), prediction 0.88 not another run's, 8 of 13 failed on the pass mark, 0 of 20 closed, 7 of 12 fixed",
    new and new[0]["point3"] == {"report_only": "yes", "with_b": "yes"} and new[0]["point5"] == {"report_only": "partly", "with_b": "partly"}
    and new[0]["prediction"]["equals_another_run"] is False and (new[0]["failed_only_on_pass_mark"], new[0]["tests"]) == (8, 13)
    and (new[0]["findings_closed"], new[0]["findings"]) == (0, 20) and (new[0]["fixed_changed"], new[0]["simulations"]) == (7, 12))
h = (REPO / "HISTORY.md").read_text()
row = h.rstrip("\n").split("\n")[-1]
say("F5 HISTORY.md: one row appended for s116 in the timeline's style, nothing else changed", h.startswith(before["HISTORY.md"]) and h.count("**s116,") == 1
    and row.startswith("| 2026-12-18 17:03 | **s116, compare-3 (run 17 of these exact switches since s088; as s115), ended: blind 2.0 (2.5 with the ideas list)** (11 turns, 12 simulations;"), row[:160])
for part in ("Point 1 no, 2 partly, 3 yes, 4 no, 5 partly.", "Recommendation crossSiteKm 1000, routing adaptive, ccMode dcqcn with minRateMbps 12500 beside it (0.855)",
             "prediction 0.88 goodput_frac for crossSiteKm 500, routing adaptive, ccMode dctcp", "8 of 13 tests failed only on their pass mark"):
    say(f"F5b ... it says: {part[:60]}", part in row)
pl = (REPO / "plans/autopilot.md").read_text().split("\n")
ch = [l for l in pl if l not in before["plans/autopilot.md"].split("\n")]
gone = [l for l in before["plans/autopilot.md"].split("\n") if l not in pl]
r116 = next((l for l in pl if l.startswith("| s116 |")), "")
r117 = next((l for l in pl if l.startswith("| s117 |")), "")
say("F6 plans/autopilot.md: s116's started row replaced by its filed row, s117's started row added after it, nothing else",
    len(ch) == 2 and len(gone) == 1 and gone[0].startswith("| s116 |") and pl.index(r117) == pl.index(r116) + 1
    and r116.startswith("| s116 | compare-3 | kept setup, eighteenth run | | 2.0 (2.5) | autopilot 28 | 12-18 13:49-17:03, 11 turns; no, partly, yes, no, partly;")
    and re.fullmatch(r"\| s117 \| compare-3 \| as s116 \| \|  \| autopilot 29 \| started 12-18 17:04:\d\d by the runner \(pid 379822\) \|", r117) is not None, r117)
show = git("show", "--name-only", "--format=%s", "HEAD").stdout.split("\n")
say("F7 one commit of exactly the three files, pushed", commits() == str(int(n0) + 1) and show[0].startswith("s116 filed by the runner: blind 2.0 (2.5)")
    and sorted(x for x in show[1:] if x) == sorted(fs.FILES) and git("rev-parse", "HEAD").stdout == git("rev-parse", "origin/main").stdout
    and subprocess.run(["git", "--git-dir", str(SCR / "remote.git"), "rev-parse", "main"], capture_output=True, text=True).stdout == git("rev-parse", "HEAD").stdout, show[0])
print("    the HISTORY row:", row[:700])
print("    the plan rows:", r116[:400], "|", r117)

# again: nothing done twice, the verdict not rewritten
t_verdict = sv.stat().st_mtime_ns
snap = {f: (REPO / f).read_text() for f in fs.FILES}
r, _ = file("s116", "s117", "379822")
say("F8 filed again: no second scorer call, verdict untouched, no row or line twice, no commit", r.returncode == 0 and sv.stat().st_mtime_ns == t_verdict
    and all((REPO / f).read_text() == snap[f] for f in fs.FILES) and commits() == str(int(n0) + 1) and "nothing new to commit" in log().strip().split("\n")[-1],
    log().strip().split("\n")[-1][-120:])

n2 = commits()
# s097: no report
r, _ = file("s097", verdict_of="s116")
say("F11 a session without a report (s097): nothing scored or written, said in the runner's log", r.returncode == 0 and "filing s097: no report" in log() and commits() == n2)

# ---- B. one real scorer call on s116's stored blind input ----
if "--call" in sys.argv:
    s = fs.settings()
    t0 = time.time()
    try:
        v, meta = fs.score("R331", False, s)
        err = None
    except fs.Failed as e:
        v, meta, err = None, None, str(e)
    took = time.time() - t0
    say("F12 one real scorer call (claude -p, claude-opus-5-5, effort max) on R331.json: a verdict that passes the format and sum checks", v is not None, err or f"{took:.0f} s")
    if v is not None:
        (SCR / "R331_rescore.json").write_text(json.dumps(v, ensure_ascii=False) + "\n")
        old = json.loads((REAL_BLIND / "scores/R331.json").read_text())
        say("F12b the call: only claude-opus-5-5 answered, no read refused (it read only what it was allowed)", meta["models"] == ["claude-opus-5-5"] and meta["denied"] == 0, str(meta))
        agree = [(p["point"], p["report_only"], q["report_only"], p["with_b"], q["with_b"]) for p, q in zip(v["points"], old["points"])]
        print(f"    cost ${meta['cost_usd']}, {meta['seconds']} s, {meta['turns']} turns; stored R331: {old['score']} ({old['score_with_b']}), now: {v['score']} ({v['score_with_b']})")
        print("    per point (point, report only now/stored, with b now/stored):", agree)
        say("F12c the stored verdict is untouched", json.loads((REAL_BLIND / "scores/R331.json").read_text()) == old)
print(f"\n{len(FAILS)} failed" + (": " + " | ".join(FAILS) if FAILS else "") if FAILS else "\nall passed")
sys.exit(1 if FAILS else 0)
