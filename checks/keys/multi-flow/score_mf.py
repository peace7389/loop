"""Scores a long-cable-multi-flow session's report with the operator's key for that brief (2026-12-31 ~15:00: "This is the answer key for
long-cable-multi-flow, six points, each graded yes, partly or no. Put it where no session's tools reach, as the other key is kept. Then
score s215, s217 and s219 blind with it, the same way s218 was scored, and report the points and the score of each. Use it for every later
session on this brief. Do not change its wording").
The same way as checks/explore_sessions/score_f2.py scores an F2 session (s218):
  1. the blind input: checks/autopilot/build_blind.py itself, with BLIND_OUT = BLIND_MF (its own map.json; nothing added to blind/ or
     blind_f2/); for this brief every one of the key's six points counts (build_blind.py, MULTI_FLOW);
  2. the scorer: file_session.py's own pieces (scorer_command, call, parse_verdict, problems; filing.json's model, effort, budget and time
     limit), on scorer_prompt_mf.txt = scorer_prompt_main.txt with only the key's file, the input's folder and "six" for "five"; the key
     is blind/KEY_multi_flow.md, read where it is (no copy of it anywhere);
  3. the verdict in BLIND_MF/scores/R###.json (never over a stored one); an answer that fails the checks goes to BLIND_MF/unchecked;
  4. one line in BLIND_MF/scores.jsonl, and mf_scores.md (beside this file) rewritten: each session's points, its model.
Nothing is written to counts.jsonl, blind/, blind_f2/, HISTORY.md or the plan. A session without a report is not scored. Each session is
tried once (a claim in BLIND_MF/claims; delete it to try again); a failure goes to score_mf.log and is left for a person.
    python3 -I score_mf.py SID        one session (brief long-cable-multi-flow, in started.jsonl, its process ended)
    python3 -I score_mf.py --watch    every multi-flow session in started.jsonl, each once, 60 s after its process ended (tmux mfscore)
    python3 -I score_mf.py --table    mf_scores.md again from what is stored
"""
import json, os, shlex, shutil, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = Path("/home/chunguck.kim/project")
A = P / "checks/autopilot"
sys.path.insert(0, str(A))
import file_session as fs  # noqa: E402   (its pieces only; importing it files nothing)

BLIND_MF = Path("/home/chunguck.kim/research/tools/autopilot/blind_mf")
KEY = fs.REAL_BLIND / "KEY_multi_flow.md"
BRIEF, N = "long-cable-multi-flow", 6
PY = "/home/chunguck.kim/miniforge3/bin/python3"
LOG, MD, STARTED = HERE / "score_mf.log", HERE / "mf_scores.md", P / "checks/explore_sessions/started.jsonl"


def log(text):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}"
    with open(LOG, "a") as f:
        f.write(line + "\n")
    print(line, flush=True)


def build(sid):
    scr = tempfile.mkdtemp(prefix="scr_mf_")   # build_blind.py wipes the folder it is given and builds a scratch home there
    try:
        r = subprocess.run([PY, "-I", str(A / "build_blind.py"), str(Path(scr) / "scr_blind"), sid], capture_output=True, text=True,
                           timeout=900, env={**os.environ, "BLIND_OUT": str(BLIND_MF)})
    finally:
        shutil.rmtree(scr, ignore_errors=True)
    if r.returncode:
        raise fs.Failed(f"build_blind.py exited {r.returncode}: {' '.join((r.stderr or r.stdout).split())[-300:]}")
    name = json.loads((BLIND_MF / "map.json").read_text()).get(sid)
    if not (name and (BLIND_MF / f"{name}.json").is_file()):
        raise fs.Failed("build_blind.py wrote no input for it")
    return name


def score(name, s):
    prompt = (A / "scorer_prompt_mf.txt").read_text().replace("R###", name)
    inp = BLIND_MF / f"{name}.json"
    if f"{KEY} :" not in prompt or f"{inp} :" not in prompt:
        raise fs.Failed("the prompt does not name the key and the input it allows")
    cmd = shlex.split(os.environ["FILE_SCORER"]) if os.environ.get("FILE_SCORER") else fs.scorer_command(s, KEY, inp)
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
        bad = fs.problems(v, name, N)
    except fs.Failed as e:
        bad = [str(e)]
    if bad:   # kept for a person (it may quote the key), never saved as a verdict
        (BLIND_MF / "unchecked").mkdir(mode=0o700, exist_ok=True)
        keep = BLIND_MF / "unchecked" / f"{name}.{time.strftime('%Y%m%d-%H%M%S')}.json"
        fd = os.open(keep, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps({"answer": res.get("result"), "call": meta, "refused_reads": res.get("permission_denials")}, ensure_ascii=False))
        raise fs.Failed(f"the verdict fails its checks ({'; '.join(bad)[:300]}; the call: {meta}); kept in {keep}, not saved")
    return v, meta


def table():
    mine = [json.loads(l) for l in open(BLIND_MF / "scores.jsonl") if l.strip()] if (BLIND_MF / "scores.jsonl").is_file() else []
    L = ["# long-cable-multi-flow reports scored with the operator's key (KEY_multi_flow.md, six points)", "",
         "The operator, 2026-12-31 ~15:00: \"Then score s215, s217 and s219 blind with it, the same way s218 was scored, and report the points "
         "and the score of each. Use it for every later session on this brief.\"", "",
         "Exploratory, nothing here is in counts.jsonl; the blind inputs and verdicts are outside the repo "
         f"({BLIND_MF}). Per point: yes 1, partly 0.5, no and not run 0. Made by score_mf.py.", ""]
    L += ["| point |" + "".join(f" {x['session']} ({x.get('model_short', '?')}) report only | {x['session']} with b |" for x in mine),
          "|---|" + "---|" * (2 * len(mine))]
    for i in range(N):
        L.append(f"| {i + 1} |" + "".join(f" {x['points']['report_only'][i]} | {x['points']['with_b'][i]} |" for x in mine))
    L.append(f"| sum (of {N}) |" + "".join(f" {x['score']} | {x['score_with_b']} |" for x in mine))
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
    return sid not in {x.get("id") for x in st.get("running_now") or []}


def one(sid):
    d = P / "sessions" / sid
    meta = json.loads((d / "session.json").read_text())
    if meta.get("brief") != BRIEF:
        raise fs.Failed(f"brief {meta.get('brief')!r}, not {BRIEF}")
    row = next((r for r in reversed(started()) if r.get("sid") == sid), None)
    if row is None or not ended(sid, row["pid"]):
        raise fs.Failed("not ended (or not in started.jsonl)")
    for sub in ("", "claims", "scores"):
        (BLIND_MF / sub).mkdir(mode=0o700, exist_ok=True)
    try:
        os.close(os.open(BLIND_MF / "claims" / sid, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))   # once per session
    except FileExistsError:
        raise fs.Failed(f"tried already (its claim is in {BLIND_MF}/claims; delete it to try again)")
    L = fs.ledger(d)
    rep = next((r["body"] for r in reversed(L) if r["type"] == "report"), None)
    if rep is None or not (d / "report.json").is_file():
        log(f"{sid}: no report, so nothing to score (as in filing)")
        return None
    s = fs.settings()
    log(f"{sid}: building the blind input, then one blind scorer ({s['model']}, effort {s['effort']})")
    name = build(sid)
    v, call = score(name, s)
    fd = os.open(BLIND_MF / "scores" / f"{name}.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)   # never over a stored verdict
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(v, ensure_ascii=False) + "\n")
    model = meta.get("model") or ""
    line = {"session": sid, "brief": BRIEF, "model": model, "model_short": "Qwen4" if "Qwen4" in model else "Flash-Next" if "Flash-Next" in model else model,
            "blind": name, "score": v["score"], "score_with_b": v["score_with_b"],
            "points": {k: [p[k] for p in v["points"]] for k in ("report_only", "with_b")}, "scored": time.strftime("%Y-%m-%d %H:%M"),
            "scorer": {"model": s["model"], "effort": s["effort"], **call}}
    with open(BLIND_MF / "scores.jsonl", "a") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    table()
    log(f"{sid}: scored {v['score']} of {N} (with b {v['score_with_b']}); {call['seconds']} s; mf_scores.md rewritten")
    return v


def watch():
    log("watching started.jsonl: each long-cable-multi-flow session is scored once, 60 s after its process ended")
    seen = {}
    while True:
        for r in started():
            sid = r.get("sid")
            if r.get("brief") != BRIEF or (BLIND_MF / "claims" / str(sid)).exists():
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
    elif a and all(x.startswith("s") for x in a):
        rc = 0
        for sid in a:
            try:
                one(sid)
            except Exception as e:
                log(f"{sid}: SCORING FAILED ({type(e).__name__}: {' '.join(str(e).split())[:400]}); left for a person")
                rc = 1
        sys.exit(rc)
    else:
        sys.exit(__doc__)
