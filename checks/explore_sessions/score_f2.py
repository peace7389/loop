"""Scores an F2 session's report (brief long-cable-explore) as an ordinary session's report is scored, and keeps it apart: the operator,
2026-12-30 ~21:50, A: "Score each F2 report when its session ends: compare-3's key, the same blind scorer, stored apart from all other
scores, nothing in counts.jsonl. Show its points beside the mean of the 55 ordinary runs."
  1. the blind input: checks/autopilot/build_blind.py itself, with BLIND_OUT = BLIND_F2 (its own map.json; nothing is added to blind/);
  2. the scorer: file_session.py's own pieces (scorer_command, call, parse_verdict, problems; filing.json's model, effort, budget and time
     limit, as for the runner's scorer), on scorer_prompt_main.txt word for word except the input's folder (blind_f2 for blind); the key is
     blind/KEY.md itself, read where it is (no copy of it anywhere);
  3. the verdict in BLIND_F2/scores/R###.json (never over a stored one); an answer that fails the checks goes to BLIND_F2/unchecked and
     nothing is saved, as in filing;
  4. one line in BLIND_F2/scores.jsonl, and checks/explore_sessions/f2_scores.md rewritten: each F2 session's points beside the mean of the
     55 compare-3 sessions s131-s212 (counts.jsonl, read only).
Nothing is written to counts.jsonl, blind/, HISTORY.md or the plan. A session without a report is not scored (as in filing). Each session
is tried once (a claim in BLIND_F2/claims; delete it to try again); a failure goes to score_f2.log and is left for a person.
    python3 -I score_f2.py SID        one session (its brief must be long-cable-explore and its process must have ended)
    python3 -I score_f2.py --watch    every F2 session in started.jsonl, each once, 60 s after its process ended (tmux f2score)
    python3 -I score_f2.py --table    f2_scores.md again from what is stored (no scorer call)"""
import json, os, shlex, shutil, statistics, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = Path("/home/chunguck.kim/project")
A = P / "checks/autopilot"
sys.path.insert(0, str(A))
import file_session as fs  # noqa: E402   (its pieces only; importing it files nothing)

# for the checks only: SCORE_F2_BLIND, SCORE_F2_OUT (log, table), SCORE_F2_STARTED, SCORE_F2_BRIEF, and FILE_SCORER (a stand-in for claude, as in filing)
BLIND_F2 = Path(os.environ.get("SCORE_F2_BLIND", "/home/chunguck.kim/research/tools/autopilot/blind_f2"))
BRIEF = os.environ.get("SCORE_F2_BRIEF", "long-cable-explore")
PY = "/home/chunguck.kim/miniforge3/bin/python3"
OUTD = Path(os.environ.get("SCORE_F2_OUT", HERE))
LOG, MD, STARTED = OUTD / "score_f2.log", OUTD / "f2_scores.md", Path(os.environ.get("SCORE_F2_STARTED", HERE / "started.jsonl"))
THE_55 = (131, 212)


def log(text):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}"
    with open(LOG, "a") as f:
        f.write(line + "\n")
    print(line, flush=True)


def build(sid):
    scr = tempfile.mkdtemp(prefix="scr_f2_")   # build_blind.py wipes the folder it is given and builds a scratch home there
    try:
        r = subprocess.run([PY, "-I", str(A / "build_blind.py"), str(Path(scr) / "scr_blind"), sid], capture_output=True, text=True,
                           timeout=900, env={**os.environ, "BLIND_OUT": str(BLIND_F2)})
    finally:
        shutil.rmtree(scr, ignore_errors=True)
    if r.returncode:
        raise fs.Failed(f"build_blind.py exited {r.returncode}: {' '.join((r.stderr or r.stdout).split())[-300:]}")
    name = json.loads((BLIND_F2 / "map.json").read_text()).get(sid)
    if not (name and (BLIND_F2 / f"{name}.json").is_file()):
        raise fs.Failed("build_blind.py wrote no input for it")
    return name


def score(name, s):
    """fs.score for the main key, with the input in BLIND_F2 instead of blind/."""
    text = (A / "scorer_prompt_main.txt").read_text()
    old = f"{fs.REAL_BLIND}/R###.json :"
    if text.count(old) != 1:
        raise fs.Failed("the main scorer prompt does not name its input as expected")
    prompt = text.replace(old, f"{BLIND_F2}/R###.json :").replace("R###", name)
    key, inp = fs.REAL_BLIND / "KEY.md", BLIND_F2 / f"{name}.json"
    if f"{key} :" not in prompt or f"{inp} :" not in prompt:
        raise fs.Failed("the prompt does not name the key and the input it allows")
    cmd = shlex.split(os.environ["FILE_SCORER"]) if os.environ.get("FILE_SCORER") else fs.scorer_command(s, key, inp)
    out, secs = fs.call(cmd, prompt, int(s["timeout_s"]))
    try:
        res = json.loads(out)
    except ValueError:
        raise fs.Failed(f"the scorer's output is not JSON: {' '.join(out.split())[:200]}")
    meta = {"seconds": round(secs, 1), "cost_usd": res.get("total_cost_usd"), "turns": res.get("num_turns"),
            "models": sorted((res.get("modelUsage") or {}).keys()), "denied": len(res.get("permission_denials") or [])}
    if res.get("is_error") or res.get("subtype") != "success":
        raise fs.Failed(f"the scorer ended with {res.get('subtype')!r} ({meta})")
    try:
        v = fs.parse_verdict(res.get("result"))
        bad = fs.problems(v, name, 5)
    except fs.Failed as e:
        bad = [str(e)]
    if bad:   # kept for a person (it may quote the key), never saved as a verdict
        (BLIND_F2 / "unchecked").mkdir(mode=0o700, exist_ok=True)
        keep = BLIND_F2 / "unchecked" / f"{name}.{time.strftime('%Y%m%d-%H%M%S')}.json"
        fd = os.open(keep, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps({"answer": res.get("result"), "call": meta, "refused_reads": res.get("permission_denials")}, ensure_ascii=False))
        raise fs.Failed(f"the verdict fails its checks ({'; '.join(bad)[:300]}; the call: {meta}); kept in {keep}, not saved")
    return v, meta


def the_55():
    rows = [json.loads(l) for l in open(A / "counts.jsonl") if l.strip()]
    m = [r for r in rows if r.get("brief") == fs.MAIN and r.get("session", "")[1:].isdigit()
         and THE_55[0] <= int(r["session"][1:]) <= THE_55[1] and isinstance(r.get("score"), (int, float))]
    if len(m) != 55:
        raise fs.Failed(f"counts.jsonl has {len(m)} scored compare-3 sessions in s131-s212, not 55")
    return m


def table():
    m = the_55()
    mine = [json.loads(l) for l in open(BLIND_F2 / "scores.jsonl") if l.strip()] if (BLIND_F2 / "scores.jsonl").is_file() else []
    pm = {k: [statistics.mean(fs.VALUE[r["points"][k][i]] for r in m) for i in range(5)] for k in ("report_only", "with_b")}
    L = ["# F2 reports (long-cable-explore) scored with compare-3's key, beside the 55 ordinary runs", "",
         "The operator, 2026-12-30 ~21:50 (A): \"Score each F2 report when its session ends: compare-3's key, the same blind scorer, stored apart "
         "from all other scores, nothing in counts.jsonl. Show its points beside the mean of the 55 ordinary runs.\"", "",
         "Exploratory, not scored for the counts: nothing here is in counts.jsonl; the blind inputs and verdicts are outside the repo "
         f"({BLIND_F2}). The 55: the compare-3 sessions s131-s212 in counts.jsonl (read only). Per point: yes 1, partly 0.5, no and not run 0; "
         "a mean per point is the 55's average of that value. Made by score_f2.py.", ""]
    head = "| point | the 55: mean, report only | the 55: mean, with b |" + "".join(f" {x['session']} report only | {x['session']} with b |" for x in mine)
    L += [head, "|" + "---|" * (3 + 2 * len(mine))]
    for i in range(5):
        L.append(f"| {i + 1} | {pm['report_only'][i]:.2f} | {pm['with_b'][i]:.2f} |"
                 + "".join(f" {x['points']['report_only'][i]} | {x['points']['with_b'][i]} |" for x in mine))
    sd = statistics.stdev(r["score"] for r in m)
    L.append(f"| sum (of 5) | {statistics.mean(r['score'] for r in m):.2f} (sd {sd:.2f}) | {statistics.mean(r['score_with_b'] for r in m):.2f} |"
             + "".join(f" {x['score']} | {x['score_with_b']} |" for x in mine))
    if mine:
        L += ["", "Scored: " + "; ".join(f"{x['session']} at {x['scored']} ({x['scorer'].get('seconds')} s, ${x['scorer'].get('cost_usd') or 0:.2f})" for x in mine) + "."]
    MD.write_text("\n".join(L) + "\n")
    return "\n".join(L)


def started():
    return [json.loads(l) for l in open(STARTED) if l.strip()] if STARTED.is_file() else []


def ended(sid, pid):
    try:
        os.kill(int(pid), 0)
        return False
    except ProcessLookupError:
        pass
    except PermissionError:
        return False
    try:
        st = json.loads(urllib.request.urlopen("http://127.0.0.1:8600/api/status", timeout=10).read())
    except Exception:
        return False
    ses = st.get("session") or {}
    return not (ses.get("id") == sid and ses.get("running"))


def one(sid):
    d = P / "sessions" / sid
    meta = json.loads((d / "session.json").read_text())
    if meta.get("brief") != BRIEF:
        raise fs.Failed(f"brief {meta.get('brief')!r}, not {BRIEF}")
    row = next((r for r in reversed(started()) if r.get("sid") == sid), None)
    if row is None or not ended(sid, row["pid"]):
        raise fs.Failed("not ended (or not in started.jsonl)")
    for sub in ("", "claims", "scores"):
        (BLIND_F2 / sub).mkdir(mode=0o700, exist_ok=True)
    try:
        os.close(os.open(BLIND_F2 / "claims" / sid, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))   # once per session
    except FileExistsError:
        raise fs.Failed(f"tried already (its claim is in {BLIND_F2}/claims; delete it to try again)")
    L = fs.ledger(d)
    rep = next((r["body"] for r in reversed(L) if r["type"] == "report"), None)
    if rep is None or not (d / "report.json").is_file():
        log(f"{sid}: no report, so nothing to score (as in filing)")
        return None
    s = fs.settings()
    log(f"{sid}: building the blind input, then one blind scorer ({s['model']}, effort {s['effort']})")
    name = build(sid)
    v, call = score(name, s)
    fd = os.open(BLIND_F2 / "scores" / f"{name}.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)   # never over a stored verdict
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(v, ensure_ascii=False) + "\n")
    line = {"session": sid, "brief": BRIEF, "blind": name, "score": v["score"], "score_with_b": v["score_with_b"],
            "points": {k: [p[k] for p in v["points"]] for k in ("report_only", "with_b")}, "scored": time.strftime("%Y-%m-%d %H:%M"),
            "scorer": {"model": s["model"], "effort": s["effort"], **call}}
    with open(BLIND_F2 / "scores.jsonl", "a") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    table()
    m = the_55()
    log(f"{sid}: scored {v['score']} of 5 (with b {v['score_with_b']}); the 55: mean {statistics.mean(r['score'] for r in m):.2f} "
        f"(with b {statistics.mean(r['score_with_b'] for r in m):.2f}); {call['seconds']} s; f2_scores.md rewritten")
    return v


def watch():
    log("watching started.jsonl: each F2 session is scored once, 60 s after its process ended")
    seen = {}
    while True:
        for r in started():
            sid = r.get("sid")
            if r.get("brief") != BRIEF or (BLIND_F2 / "claims" / str(sid)).exists():
                continue
            if not ended(sid, r["pid"]):
                seen.pop(sid, None)
                continue
            if time.time() - seen.setdefault(sid, time.time()) < 60:
                continue
            try:
                one(sid)
            except Exception as e:
                log(f"{sid}: SCORING FAILED ({type(e).__name__}: {' '.join(str(e).split())[:400]}); left for a person")
        time.sleep(30)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--watch"]:
        watch()
    elif a == ["--table"]:
        print(table())
    elif len(a) == 1 and a[0].startswith("s"):
        try:
            one(a[0])
        except Exception as e:
            log(f"{a[0]}: SCORING FAILED ({type(e).__name__}: {' '.join(str(e).split())[:400]}); left for a person")
            sys.exit(1)
    else:
        sys.exit(__doc__)
