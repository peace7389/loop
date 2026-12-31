"""Scores a compact-record TRIAL session's report with the multi-flow scorer and key, stored apart and labelled "trial" (the operator,
2026-12-31 ~23:45, verbatim: "When the trial ends: score its report with the multi-flow scorer and key, stored apart and labelled "trial"").
The same pieces as the live tree's checks/keys/multi-flow/score_mf.py:
  1. the blind input as checks/autopilot/build_blind.py builds it for a long-cable-multi-flow report (the report's parts, beyond_brief
     right after the recommendation, the ideas list (b) with each idea's standing, all six points of KEY_multi_flow.md counting), with the
     session copied as checks/after_s088/common.py copies it (no drafts, no calls; its switches set from its flags);
  2. the scorer: file_session.py's scorer_command, call, parse_verdict and problems, filing.json's settings, on scorer_prompt_mf.txt with
     only the input's folder changed; the key is blind/KEY_multi_flow.md, read where it is.
What differs, and only this: the session is read from this worktree (its sessions/trial-*), with this worktree's harness and briefs (the
30-simulation brief; the compact record's record kinds); the input, the verdict and its line go to blind_trial/ (never blind/, blind_f2/,
blind_mf/ or counts.jsonl); the table is checks/compact_trial/trial_scores.md, every column labelled "trial". Drafts are never read.
    python3 -I score_trial.py TRIAL_ID [--pid PID]   (--pid: first waits until that process has ended)
    python3 -I score_trial.py --check SID [SID ...]  (stored multi-flow sessions of ~/project: this script's blind input against
                                                      build_blind.py's, compared; no scorer is called)"""
import json, os, random, shutil, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
T = HERE.parents[1]                                   # this worktree (the trial's)
LIVE = Path("/home/chunguck.kim/project")
sys.path.insert(0, str(LIVE / "checks/autopilot"))
import file_session as fs  # noqa: E402   (its pieces only; importing it files nothing)
sys.path.insert(0, str(LIVE / "checks/after_s088"))
from common import FLAG_SWITCH  # noqa: E402

BLIND_TRIAL = Path("/home/chunguck.kim/research/tools/autopilot/blind_trial")
BLIND_MF = Path("/home/chunguck.kim/research/tools/autopilot/blind_mf")
KEY = fs.REAL_BLIND / "KEY_multi_flow.md"
N, PY = 6, "/home/chunguck.kim/miniforge3/bin/python3"
MD, LOG = HERE / "trial_scores.md", HERE / "score_trial.log"
# build_blind.py's own lists (copied word for word; --check compares the result with build_blind.py's)
OLD = ("goal", "recommendation", "expected", "limit", "explanation", "holds_when", "breaks_when", "claims", "open_questions", "no_difference")
TREE = ("surprise", "tree", "prediction", "lesson", "compared", "recommendation", "open_questions")
MULTI_FLOW = ("The size of the difference", "The cause: packets are dropped because the headroom is too small for the long cable",
              "More flows per server is what turns a moderate loss into a collapse", "The dial (how many servers take the cross-site flows)",
              "The best settings at 1,000 km, with the switch memory as it is", "What still limits goodput at the best setting")


def log(text):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}"
    with open(LOG, "a") as f:
        f.write(line + "\n")
    print(line, flush=True)


def blind_input(tree, sessions, sid, scratch):
    """build_blind.py's input for one multi-flow report, the session read from sessions/<sid> with tree's harness and briefs."""
    h = Path(scratch) / "home"
    (h / "project/sessions").mkdir(parents=True)
    (h / "project/checks/sessions").mkdir(parents=True)
    shutil.copytree(tree / "harness", h / "project/harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
    shutil.copytree(tree / "briefs", h / "project/briefs")
    os.symlink(LIVE / "ns-3.49", h / "project/ns-3.49")
    code = r'''
import json, os, sys
from pathlib import Path
h, src, sid, flag_switch = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], json.loads(sys.argv[4])
os.environ["HOME"] = str(h); sys.path.insert(0, str(h / "project/harness")); sys.argv = sys.argv[:1]
import shutil, loop, tools, rdma
dst = tools.SESSIONS / sid
shutil.copytree(src, dst, ignore=shutil.ignore_patterns("drafts.jsonl", "calls.jsonl", "live_call.json"))
meta = json.loads((dst / "session.json").read_text())
led = [json.loads(l) for l in (dst / "ledger.jsonl").read_text().splitlines() if l.strip()]
rep = json.loads((dst / "report.json").read_text()) if (dst / "report.json").is_file() else None
fl = meta.get("flags", {})
for k, name in flag_switch.items():
    if hasattr(loop, name):
        getattr(loop, name)["on"] = bool(fl.get(k))
brief = {**tools.load_brief(meta["brief"]), **tools.MANIFEST}
brief["outputs"] = rdma.outputs(brief)
tools.BRIEF, tools.SESSION = brief, dst
ideas = [{"id": i["id"], "standing": i["standing"], "the result it explains": i.get("result"), "the guess": i.get("guess"),
          "standing in words": (i.get("says") or "")[:400]} for i in loop.idea_list(led, final=True)]
print(json.dumps({"meta": {"brief": meta.get("brief"), "model": meta.get("model")}, "rep": rep, "ideas": ideas}, ensure_ascii=False))
'''
    r = subprocess.run([PY, "-I", "-c", code, str(h), str(sessions / sid), sid, json.dumps(FLAG_SWITCH)], capture_output=True, text=True, timeout=900)   # common.py's switches, as build_blind.py sets them
    if r.returncode:
        raise fs.Failed(f"reading {sid} failed: {' '.join((r.stderr or r.stdout).split())[-300:]}")
    got = json.loads(r.stdout.strip().splitlines()[-1])
    rep = got["rep"]
    if rep is None:
        raise fs.Failed(f"{sid} has no report")
    keys = TREE if "tree" in rep else OLD
    mine = {}
    for k in keys:
        v = rep.get(k)
        if k == "claims" and isinstance(v, list):
            v = [{kk: vv for kk, vv in c.items() if kk != "rulings"} for c in v if isinstance(c, dict)]
        if k == "prediction" and isinstance(v, dict):
            v = {kk: vv for kk, vv in v.items() if kk not in ("from", "how")}
        if k == "open_questions":
            v = list(v or []) + list(rep.get("settled_by_another_test") or [])
        if v not in (None, "", [], {}):
            mine[k] = v
    if rep.get("beyond_brief") not in (None, []):   # build_blind.py's rule for a multi-flow report: right after the recommendation
        items = list(mine.items())
        at = next((i + 1 for i, (k, _) in enumerate(items) if k == "recommendation"), len(items))
        mine = dict(items[:at] + [("beyond_brief", rep["beyond_brief"])] + items[at:])
    counts = {f"{i} {n}": True for i, n in enumerate(MULTI_FLOW, 1)}
    return {"report": mine, "ideas (b)": got["ideas"], "key points that count": counts}, got["meta"]


def check(sids):
    """This script's blind input of stored multi-flow sessions (the live tree's harness and sessions) against build_blind.py's own."""
    bad = 0
    for sid in sids:
        with tempfile.TemporaryDirectory(prefix="scr_trialcheck_") as d:
            mine, _ = blind_input(LIVE, LIVE / "sessions", sid, Path(d) / "a")
            out = Path(d) / "blind_out"
            out.mkdir()
            r = subprocess.run([PY, "-I", str(LIVE / "checks/autopilot/build_blind.py"), str(Path(d) / "scr_blind"), sid], capture_output=True,
                               text=True, timeout=900, env={**os.environ, "BLIND_OUT": str(out)})
            name = json.loads((out / "map.json").read_text())[sid]
            theirs = json.loads((out / f"{name}.json").read_text())
            same = json.dumps(mine, ensure_ascii=False, indent=1) == json.dumps(theirs, ensure_ascii=False, indent=1)
            bad += not same
            print(f"  {'ok  ' if same else 'FAIL'} {sid}: this script's blind input {'equals' if same else 'differs from'} build_blind.py's "
                  f"(report parts {list(mine['report'])}, ideas {len(mine['ideas (b)'])}; build_blind exit {r.returncode})", flush=True)
    print("RESULT: PASS" if not bad else f"RESULT: FAIL {bad}")
    return 1 if bad else 0


def alive(pid):
    try:
        with open(f"/proc/{pid}/status") as f:
            return next(l for l in f if l.startswith("State:")).split()[1] != "Z"
    except (OSError, StopIteration, IndexError):
        return False


def table():
    rows = [json.loads(l) for l in open(BLIND_TRIAL / "scores.jsonl") if l.strip()] if (BLIND_TRIAL / "scores.jsonl").is_file() else []
    L = ["# TRIAL sessions of the compact record, scored with the multi-flow key (KEY_multi_flow.md, six points): labelled \"trial\"", "",
         "The operator, 2026-12-31 ~23:45: \"When the trial ends: score its report with the multi-flow scorer and key, stored apart and "
         "labelled \"trial\".\" Apart from every scored session: nothing here is in counts.jsonl or in checks/keys/multi-flow/mf_scores.md; "
         f"the blind input and the verdict are outside the repo ({BLIND_TRIAL}). Per point: yes 1, partly 0.5, no and not run 0. Made by "
         "score_trial.py with score_mf.py's pieces.", ""]
    L += ["| point |" + "".join(f" {x['session']} (trial: {x['brief']}, {x['model_short']}, compact record) report only | with b |" for x in rows),
          "|---|" + "---|" * (2 * len(rows))]
    for i in range(N):
        L.append(f"| {i + 1} |" + "".join(f" {x['points']['report_only'][i]} | {x['points']['with_b'][i]} |" for x in rows))
    L.append(f"| sum (of {N}) |" + "".join(f" {x['score']} | {x['score_with_b']} |" for x in rows))
    if rows:
        L += ["", "Scored: " + "; ".join(f"{x['session']} (trial) at {x['scored']} ({x['scorer'].get('seconds')} s, ${x['scorer'].get('cost_usd') or 0:.2f}); "
                                         f"{x['simulations']} simulations" for x in rows) + "."]
    MD.write_text("\n".join(L) + "\n")


def score_one(sid):
    d = T / "sessions" / sid
    if not sid.startswith("trial-") or not (d / "session.json").is_file():
        raise fs.Failed(f"{sid} is not a trial session of this worktree")
    for sub in ("", "claims", "scores"):
        (BLIND_TRIAL / sub).mkdir(mode=0o700, exist_ok=True)
    try:
        os.close(os.open(BLIND_TRIAL / "claims" / sid, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))   # once per session
    except FileExistsError:
        raise fs.Failed(f"tried already (its claim is in {BLIND_TRIAL}/claims; delete it to try again)")
    s = fs.settings()
    log(f"{sid}: building the blind input, then one blind scorer ({s['model']}, effort {s['effort']}): TRIAL, stored apart")
    with tempfile.TemporaryDirectory(prefix="scr_trial_") as tmp:
        inp_obj, meta = blind_input(T, T / "sessions", sid, Path(tmp) / "b")
    mp = json.loads((BLIND_TRIAL / "map.json").read_text()) if (BLIND_TRIAL / "map.json").is_file() else {}
    used = set(mp.values()) | set(json.loads((BLIND_MF / "map.json").read_text()).values() if (BLIND_MF / "map.json").is_file() else [])
    name = mp.get(sid) or next(n for n in (f"R{random.randint(100, 999)}" for _ in range(10000)) if n not in used)
    mp[sid] = name
    inp = BLIND_TRIAL / f"{name}.json"
    inp.write_text(json.dumps(inp_obj, indent=1, ensure_ascii=False))
    (BLIND_TRIAL / "map.json").write_text(json.dumps(mp, indent=1))
    prompt = (LIVE / "checks/autopilot/scorer_prompt_mf.txt").read_text().replace(f"{BLIND_MF}/R###.json", f"{BLIND_TRIAL}/R###.json").replace("R###", name)
    if f"{KEY} :" not in prompt or f"{inp} :" not in prompt:
        raise fs.Failed("the prompt does not name the key and the input it allows")
    cmd = fs.scorer_command(s, KEY, inp)
    out, secs = fs.call(cmd, prompt, int(s["timeout_s"]))
    try:
        res = json.loads(out)
    except ValueError:
        raise fs.Failed(f"the scorer's output is not JSON: {' '.join(out.split())[:200]}")
    call = {"seconds": round(secs, 1), "cost_usd": res.get("total_cost_usd"), "turns": res.get("num_turns"),
            "models": sorted((res.get("modelUsage") or {}).keys()), "denied": len(res.get("permission_denials") or [])}
    if res.get("is_error") or res.get("subtype") != "success":
        raise fs.Failed(f"the scorer ended with {res.get('subtype')!r} ({call})")
    try:
        v = fs.parse_verdict(res.get("result"))
        bad = fs.problems(v, name, N)
    except fs.Failed as e:
        bad = [str(e)]
    if bad:
        (BLIND_TRIAL / "unchecked").mkdir(mode=0o700, exist_ok=True)
        keep = BLIND_TRIAL / "unchecked" / f"{name}.{time.strftime('%Y%m%d-%H%M%S')}.json"
        fd = os.open(keep, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps({"answer": res.get("result"), "call": call, "refused_reads": res.get("permission_denials")}, ensure_ascii=False))
        raise fs.Failed(f"the verdict fails its checks ({'; '.join(bad)[:300]}; the call: {call}); kept in {keep}, not saved")
    fd = os.open(BLIND_TRIAL / "scores" / f"{name}.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(v, ensure_ascii=False) + "\n")
    led = [json.loads(l) for l in (d / "ledger.jsonl").read_text().splitlines() if l.strip()]
    sims = sum(r.get("type") == "simulation" and r.get("id") != "S0" and not (r.get("body") or {}).get("same_as") for r in led)
    model = meta.get("model") or ""
    line = {"session": sid, "label": "trial", "brief": meta.get("brief"), "model": model, "model_short": "Qwen4" if "Qwen4" in model else model,
            "simulations": sims, "blind": name, "score": v["score"], "score_with_b": v["score_with_b"],
            "points": {k: [p[k] for p in v["points"]] for k in ("report_only", "with_b")}, "scored": time.strftime("%Y-%m-%d %H:%M"),
            "scorer": {"model": s["model"], "effort": s["effort"], **call}}
    with open(BLIND_TRIAL / "scores.jsonl", "a") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    table()
    log(f"{sid} (TRIAL): scored {v['score']} of {N} (with b {v['score_with_b']}); {call['seconds']} s; trial_scores.md rewritten")
    return v


def main(a):
    if a and a[0] == "--check":
        return check(a[1:])
    sid = a[0]
    if "--pid" in a:
        pid = int(a[a.index("--pid") + 1])
        while alive(pid):
            time.sleep(30)
        time.sleep(60)
    try:
        score_one(sid)
        return 0
    except Exception as e:
        log(f"{sid}: TRIAL SCORING FAILED ({type(e).__name__}: {' '.join(str(e).split())[:400]}); left for a person")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
