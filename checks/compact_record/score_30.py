"""Scores the -30 sessions (round 7: briefs long-cable-multi-flow-30 and long-cable-explore-30, 30 simulations, the compact record on) with
the same scorer and key as their briefs' sessions, stored apart and labelled "-30, compact record" (decided for the operator and confirmed,
2026-12-31 ~22:20, choice 5: "If item 3 happens, each -30 session is scored with the same scorer and key, stored apart and labelled "-30,
compact record"").
  - long-cable-multi-flow-30, as score_mf.py scores long-cable-multi-flow: the blind input as build_blind.py builds it for a multi-flow report
    (every one of the key's six points counts; beyond_brief right after the recommendation). build_blind.py names that brief exactly, so its
    steps for it are done here (blind_input; --check: equal to build_blind.py's input for stored multi-flow sessions); scorer_prompt_mf.txt
    with only the input's folder changed; the key blind/KEY_multi_flow.md, read where it is.
  - long-cable-explore-30, as long-cable-explore is scored both ways: the first way (score_f2.py: build_blind.py itself, scorer_prompt_main.txt
    with only the input's folder changed) and the second way (score_bb.py: build_blind.py with BLIND_BEYOND=1, the prompt with its clause on
    beyond_brief), the key blind/KEY.md. A report without a beyond_brief is not scored the second way: its first score stands in both columns.
  - the scorer: file_session.py's pieces (scorer_command, call, parse_verdict, problems; filing.json's model, effort, budget, time limit).
Writes only BLIND_30 (first way) and BLIND_30_BB (second way): inputs, map.json, scores/, scores.jsonl, claims/, unchecked/; and beside this
file score_30.log and scores_30.md. Never counts.jsonl, blind/, blind_f2/, blind_mf/, blind_bb/ or their tables. Drafts are never read.
Each session is tried once (a claim in BLIND_30/claims; delete it to try again); a failure goes to score_30.log and is left for a person.
    python3 -I score_30.py SID ...    these sessions (a -30 brief, in started.jsonl, its process ended)
    python3 -I score_30.py --watch    every -30 session in started.jsonl, each once, 60 s after its process ended (tmux score30)
    python3 -I score_30.py --table    scores_30.md again from what is stored
    python3 -I score_30.py --check    blind inputs of stored sessions against build_blind.py's and the stored ones; no scorer is called"""
import json, os, random, shlex, shutil, statistics, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = Path(os.environ.get("TRIAL_REAL") or "/home/chunguck.kim/project")   # TRIAL ONLY (branch trial-missing): TRIAL_REAL, the trial worktree
A = P / "checks/autopilot"
sys.path.insert(0, str(A))
sys.path.insert(0, str(P / "checks/explore_sessions"))
sys.path.insert(0, str(P / "checks/after_s088"))
import file_session as fs  # noqa: E402   (its pieces only; importing it files nothing)
import score_bb as bb  # noqa: E402       (its clause on beyond_brief, word for word; importing it scores nothing)
import score_f2 as f2  # noqa: E402       (the 55, as its table counts them; importing it scores nothing)
from common import FLAG_SWITCH  # noqa: E402

LABEL = os.environ.get("SCORE30_LABEL") or "-30, compact record"   # TRIAL ONLY: the trial's label
MF30, EX30 = "long-cable-multi-flow-30", "long-cable-explore-30"
MF, EX = "long-cable-multi-flow", "long-cable-explore"
# for the checks only: SCORE30_BLIND, SCORE30_BLIND_BB, SCORE30_OUT (log, table), SCORE30_STARTED, SCORE30_ALSO (briefs scored as if they
# were their -30 copies, e.g. "long-cable-multi-flow,long-cable-explore"), and FILE_SCORER (a stand-in for claude, as in filing)
BLIND_30 = Path(os.environ.get("SCORE30_BLIND", "/home/chunguck.kim/research/tools/autopilot/blind_30"))
BLIND_30_BB = Path(os.environ.get("SCORE30_BLIND_BB", "/home/chunguck.kim/research/tools/autopilot/blind_30_bb"))
OUTD = Path(os.environ.get("SCORE30_OUT", HERE))
LOG, MD = OUTD / "score_30.log", OUTD / "scores_30.md"
STARTED = Path(os.environ.get("SCORE30_STARTED", P / "checks/explore_sessions/started.jsonl"))
ALSO = set(b for b in os.environ.get("SCORE30_ALSO", "").split(",") if b)
BLIND_MF, BLIND_F2 = Path("/home/chunguck.kim/research/tools/autopilot/blind_mf"), Path("/home/chunguck.kim/research/tools/autopilot/blind_f2")
PY = "/home/chunguck.kim/miniforge3/bin/python3"
# build_blind.py's own lists (word for word; --check compares the result with build_blind.py's)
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


def kind(brief):
    """mf, ex or None: which way a brief is scored here."""
    if brief == MF30 or (brief == MF and MF in ALSO):
        return "mf"
    if brief == EX30 or (brief == EX and EX in ALSO):
        return "ex"
    return None


def short(model):
    return next((k for k in ("Qwen4", "Muse", "Flash-Next") if k in (model or "")), model or "?")


def jsonl(path):
    return [json.loads(l) for l in open(path) if l.strip()] if Path(path).is_file() else []


# ---- the blind inputs
def mf_input(sid, tree=P, sessions=None, scratch=None):
    """build_blind.py's input for one multi-flow report: the session read from sessions/<sid> (no drafts, no calls) with tree's harness
    and briefs, its switches set from its flags as checks/after_s088/common.py sets them."""
    sessions = sessions or tree / "sessions"
    own = scratch is None
    scratch = Path(scratch or tempfile.mkdtemp(prefix="scr_30_"))
    try:
        h = scratch / "home"
        (h / "project/sessions").mkdir(parents=True)
        (h / "project/checks/sessions").mkdir(parents=True)
        shutil.copytree(tree / "harness", h / "project/harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
        shutil.copytree(tree / "briefs", h / "project/briefs")
        os.symlink(Path("/home/chunguck.kim/project/ns-3.49"), h / "project/ns-3.49")   # TRIAL ONLY: the simulator stays main's (only read)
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
print(json.dumps({"rep": rep, "ideas": ideas}, ensure_ascii=False))
'''
        r = subprocess.run([PY, "-I", "-c", code, str(h), str(sessions / sid), sid, json.dumps(FLAG_SWITCH)], capture_output=True, text=True,
                           timeout=900)
    finally:
        if own:
            shutil.rmtree(scratch, ignore_errors=True)
    if r.returncode:
        raise fs.Failed(f"reading {sid} failed: {' '.join((r.stderr or r.stdout).split())[-300:]}")
    got = json.loads(r.stdout.strip().splitlines()[-1])
    rep = got["rep"]
    if rep is None:
        raise fs.Failed(f"{sid} has no report")
    mine = {}
    for k in (TREE if "tree" in rep else OLD):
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
    return {"report": mine, "ideas (b)": got["ideas"], "key points that count": {f"{i} {n}": True for i, n in enumerate(MULTI_FLOW, 1)}}


def name_for(folder, sid):
    mp = json.loads((folder / "map.json").read_text()) if (folder / "map.json").is_file() else {}
    if sid not in mp:
        used = set(mp.values())
        mp[sid] = next(n for n in (f"R{random.randint(100, 999)}" for _ in range(10000)) if n not in used)
        (folder / "map.json").write_text(json.dumps(mp, indent=1))
    return mp[sid]


def build_blind(sid, folder, beyond):
    """build_blind.py itself (the explore brief's two ways), its input in folder."""
    scr = tempfile.mkdtemp(prefix="scr_30_")   # build_blind.py wipes the folder it is given and builds a scratch home there
    try:
        r = subprocess.run([PY, "-I", str(A / "build_blind.py"), str(Path(scr) / "scr_blind"), sid], capture_output=True, text=True, timeout=900,
                           env={**os.environ, "BLIND_OUT": str(folder), **({"BLIND_BEYOND": "1"} if beyond else {})})
    finally:
        shutil.rmtree(scr, ignore_errors=True)
    if r.returncode:
        raise fs.Failed(f"build_blind.py exited {r.returncode}: {' '.join((r.stderr or r.stdout).split())[-300:]}")
    name = json.loads((folder / "map.json").read_text()).get(sid)
    if not (name and (folder / f"{name}.json").is_file()):
        raise fs.Failed("build_blind.py wrote no input for it")
    if beyond and "beyond_brief" not in json.loads((folder / f"{name}.json").read_text())["report"]:
        raise fs.Failed("the input it built shows no beyond_brief")
    return name


# ---- the prompts (each names its key and its input; a file read any other way would be refused)
def prompt(way, name):
    if way == "mf":
        text, old, folder, key, n = (A / "scorer_prompt_mf.txt").read_text(), f"{BLIND_MF}/R###.json :", BLIND_30, "KEY_multi_flow.md", 6
    else:
        text, old, key, n = (A / "scorer_prompt_main.txt").read_text(), f"{fs.REAL_BLIND}/R###.json :", "KEY.md", 5
        folder = BLIND_30 if way == "ex1" else BLIND_30_BB
    if text.count(old) != 1 or (way == "ex2" and text.count(bb.CLAUSE_OLD) != 1):
        raise fs.Failed("the scorer prompt does not read as expected")
    text = text.replace(old, f"{folder}/R###.json :")
    if way == "ex2":
        text = text.replace(bb.CLAUSE_OLD, bb.CLAUSE_NEW)
    text = text.replace("R###", name)
    key, inp = fs.REAL_BLIND / key, folder / f"{name}.json"
    if f"{key} :" not in text or f"{inp} :" not in text:
        raise fs.Failed("the prompt does not name the key and the input it allows")
    return text, key, inp, n, folder


def score(way, name, s):
    text, key, inp, n, folder = prompt(way, name)
    cmd = shlex.split(os.environ["FILE_SCORER"]) if os.environ.get("FILE_SCORER") else fs.scorer_command(s, key, inp)
    out, secs = fs.call(cmd, text, int(s["timeout_s"]))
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
        bad = fs.problems(v, name, n)
    except fs.Failed as e:
        bad = [str(e)]
    if bad:   # kept for a person (it may quote the key), never saved as a verdict
        (folder / "unchecked").mkdir(mode=0o700, exist_ok=True)
        keep = folder / "unchecked" / f"{name}.{time.strftime('%Y%m%d-%H%M%S')}.json"
        fd = os.open(keep, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps({"answer": res.get("result"), "call": call, "refused_reads": res.get("permission_denials")}, ensure_ascii=False))
        raise fs.Failed(f"the verdict fails its checks ({'; '.join(bad)[:300]}; the call: {call}); kept in {keep}, not saved")
    return v, call, folder


def store(way, sid, meta, name, v, call, folder, s):
    fd = os.open(folder / "scores" / f"{name}.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)   # never over a stored verdict
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(v, ensure_ascii=False) + "\n")
    line = {"session": sid, "label": LABEL, "brief": meta.get("brief"), "way": {"mf": "multi-flow", "ex1": "first", "ex2": "second"}[way],
            "model": meta.get("model"), "model_short": short(meta.get("model")), "blind": name, "score": v["score"],
            "score_with_b": v["score_with_b"], "points": {k: [p[k] for p in v["points"]] for k in ("report_only", "with_b")},
            "scored": time.strftime("%Y-%m-%d %H:%M"), "scorer": {"model": s["model"], "effort": s["effort"], **call}}
    with open(folder / "scores.jsonl", "a") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    return line


# ---- one session
def started():
    return jsonl(STARTED)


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


def claim(folder, sid):
    for sub in ("", "claims", "scores"):
        (folder / sub).mkdir(mode=0o700, exist_ok=True)
    try:
        os.close(os.open(folder / "claims" / sid, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))   # once per session
    except FileExistsError:
        raise fs.Failed(f"tried already (its claim is in {folder}/claims; delete it to try again)")


def one(sid):
    d = P / "sessions" / sid
    meta = json.loads((d / "session.json").read_text())
    k = kind(meta.get("brief"))
    if k is None:
        raise fs.Failed(f"brief {meta.get('brief')!r} is not {MF30} or {EX30}")
    row = next((r for r in reversed(started()) if r.get("sid") == sid), None)
    if row is None or not ended(sid, row["pid"]):
        raise fs.Failed("not ended (or not in started.jsonl)")
    claim(BLIND_30, sid)
    rep = next((r for r in reversed(fs.ledger(d)) if r["type"] == "report"), None)
    if rep is None or not (d / "report.json").is_file():
        log(f"{sid}: no report, so nothing to score (as in filing)")
        return None
    s = fs.settings()
    log(f"{sid} ({meta.get('brief')}, {LABEL}): building the blind input, then one blind scorer ({s['model']}, effort {s['effort']})")
    if k == "mf":
        name = name_for(BLIND_30, sid)
        (BLIND_30 / f"{name}.json").write_text(json.dumps(mf_input(sid), indent=1, ensure_ascii=False))
        way = "mf"
    else:
        name, way = build_blind(sid, BLIND_30, beyond=False), "ex1"
    v, call, folder = score(way, name, s)
    store(way, sid, meta, name, v, call, folder, s)
    log(f"{sid} ({LABEL}): scored {v['score']} of {6 if k == 'mf' else 5} (with b {v['score_with_b']}){' the first way' if k == 'ex' else ''}; "
        f"{call['seconds']} s")
    if k == "ex":
        if json.loads((d / "report.json").read_text()).get("beyond_brief") in (None, []):
            log(f"{sid}: no beyond_brief, so not scored the second way (its first score stands in both columns, as score_bb.py does)")
        else:
            try:
                claim(BLIND_30_BB, sid)
                name2 = build_blind(sid, BLIND_30_BB, beyond=True)
                v2, call2, folder2 = score("ex2", name2, s)
                store("ex2", sid, meta, name2, v2, call2, folder2, s)
                log(f"{sid} ({LABEL}): the second way {v2['score']} of 5 (with b {v2['score_with_b']}); {call2['seconds']} s")
            except Exception as e:
                log(f"{sid}: the second way FAILED ({type(e).__name__}: {' '.join(str(e).split())[:300]}); left for a person")
    table()
    return v


# ---- the table
def same_model(rows, model):
    out = []
    for r in rows:
        try:
            m = json.loads((P / "sessions" / r["session"] / "session.json").read_text()).get("model")
        except (OSError, ValueError, KeyError):
            continue
        if m == model and isinstance(r.get("score"), (int, float)):
            out.append(r)
    return out


def mean_line(what, rows):
    if not rows:
        return f"{what}: none yet"
    return (f"{what}: mean {statistics.mean(r['score'] for r in rows):.2f} report only, {statistics.mean(r['score_with_b'] for r in rows):.2f} "
            f"with b, n = {len(rows)} ({', '.join(r['session'] for r in rows)})")


def table():
    first, second = jsonl(BLIND_30 / "scores.jsonl"), jsonl(BLIND_30_BB / "scores.jsonl")
    L = [f"# The -30 sessions, scored with their briefs' scorer and key: labelled \"{LABEL}\"", "",
         "Decided for the operator and confirmed, 2026-12-31 ~22:20 (choice 5): \"If item 3 happens, each -30 session is scored with the same "
         "scorer and key, stored apart and labelled \"-30, compact record\".\" Round 7: 30 simulations, the compact record on. Apart from every "
         "other score: nothing here is in counts.jsonl, mf_scores.md, f2_scores.md or bb_scores.md; the blind inputs and verdicts are outside "
         f"the repo ({BLIND_30}, {BLIND_30_BB}). Per point: yes 1, partly 0.5, no and not run 0. Made by score_30.py.", ""]
    for brief, n, title in ((MF30, 6, "the multi-flow key (KEY_multi_flow.md, six points), as score_mf.py scores long-cable-multi-flow"),
                            (EX30, 5, "compare-3's key (KEY.md, five points), as long-cable-explore is scored: the first way (score_f2.py) and the "
                                      "second way (score_bb.py, beyond_brief shown)")):
        rows = [x for x in first if x.get("brief") == brief or kind(x.get("brief")) == ("mf" if n == 6 else "ex")]
        L += [f"## {brief}: {title}", ""]
        if not rows:
            L += ["None scored yet.", ""]
            continue
        two = {x["session"]: x for x in second}
        head = "| point |"
        for x in rows:
            head += f" {x['session']} ({LABEL}, {x['model_short']}) report only | with b |"
            if n == 5:
                head += " second way, report only | second way, with b |"
        L += [head, "|---|" + "---|" * (len(rows) * (2 if n == 6 else 4))]
        for i in range(n):
            line = f"| {i + 1} |"
            for x in rows:
                line += f" {x['points']['report_only'][i]} | {x['points']['with_b'][i]} |"
                if n == 5:
                    y = two.get(x["session"], x)   # no second-way score: the first stands in both columns
                    line += f" {y['points']['report_only'][i]} | {y['points']['with_b'][i]} |"
            L.append(line)
        line = f"| sum (of {n}) |"
        for x in rows:
            line += f" {x['score']} | {x['score_with_b']} |"
            if n == 5:
                y = two.get(x["session"])
                line += (f" {y['score']} | {y['score_with_b']} |" if y else f" {x['score']} (no beyond_brief) | {x['score_with_b']} |")
        L += [line, ""]
        model = json.loads((P / "sessions" / rows[0]["session"] / "session.json").read_text()).get("model") if (P / "sessions" / rows[0]["session"] / "session.json").is_file() else None
        if n == 6:
            L.append("For comparison (14 simulations, no compact record): " + mean_line(f"{MF} on the same model (mf_scores.md)",
                                                                                         same_model([r for r in jsonl(BLIND_MF / "scores.jsonl") if r.get("brief") == MF], model)) + ".")
        else:
            m = f2.the_55()
            L.append("For comparison (14 simulations, no compact record): " + mean_line(f"{EX} on the same model, the first way (f2_scores.md)",
                                                                                         same_model(jsonl(BLIND_F2 / "scores.jsonl"), model))
                     + f"; the 55 (compare-3, s131-s212): mean {statistics.mean(r['score'] for r in m):.2f} report only, "
                       f"{statistics.mean(r['score_with_b'] for r in m):.2f} with b, n = {len(m)}.")
        L += ["", "Scored: " + "; ".join(f"{x['session']} {x['way']} way at {x['scored']} ({x['scorer'].get('seconds')} s, "
                                         f"${x['scorer'].get('cost_usd') or 0:.2f})" for x in rows + [two[r['session']] for r in rows if r['session'] in two]) + ".", ""]
    MD.write_text("\n".join(L).rstrip("\n") + "\n")
    return "\n".join(L)


# ---- the watch and the check
def watch():
    log(f"watching started.jsonl: each {MF30} or {EX30} session is scored once, 60 s after its process ended ({LABEL})")
    seen = {}
    while True:
        for r in started():
            sid = r.get("sid")
            if kind(r.get("brief")) is None or (BLIND_30 / "claims" / str(sid)).exists():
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


def check(mf_sids=("s223", "s221", "s219"), ex_sid="s224"):
    """No scorer is called. (1) mf_input of stored multi-flow sessions equals build_blind.py's input; (2) the explore ways' inputs of a stored
    explore session equal the ones score_f2.py and score_bb.py stored for it; (3) each prompt is the scorer's own prompt with only the
    input's folder changed."""
    bad = []
    with tempfile.TemporaryDirectory(prefix="scr_30check_") as d:
        d = Path(d)
        for sid in mf_sids:
            mine = mf_input(sid)
            out = d / f"bb_{sid}"
            out.mkdir()
            r = subprocess.run([PY, "-I", str(A / "build_blind.py"), str(d / f"scr_{sid}"), sid], capture_output=True, text=True, timeout=900,
                               env={**os.environ, "BLIND_OUT": str(out)})
            theirs = json.loads((out / f"{json.loads((out / 'map.json').read_text())[sid]}.json").read_text()) if r.returncode == 0 else None
            ok = mine == theirs
            bad += [] if ok else [f"mf {sid}"]
            print(f"  {'ok  ' if ok else 'FAIL'} {sid} ({MF}): the multi-flow input equals build_blind.py's (report parts {list(mine['report'])})")
        for beyond, stored in ((False, BLIND_F2), (True, bb.BLIND_BB)):
            folder = d / f"ex_{beyond}"
            folder.mkdir()
            name = build_blind(ex_sid, folder, beyond)
            mine = json.loads((folder / f"{name}.json").read_text())
            theirs = json.loads((stored / f"{json.loads((stored / 'map.json').read_text())[ex_sid]}.json").read_text())
            ok = mine == theirs
            bad += [] if ok else [f"ex {beyond}"]
            print(f"  {'ok  ' if ok else 'FAIL'} {ex_sid} ({EX}), the {'second' if beyond else 'first'} way: the input equals the one "
                  f"{'score_bb.py' if beyond else 'score_f2.py'} stored ({stored.name}/{json.loads((stored / 'map.json').read_text())[ex_sid]}.json)")
    for way, theirs in (("mf", (A / "scorer_prompt_mf.txt").read_text().replace("R###", "R123")),
                        ("ex1", (A / "scorer_prompt_main.txt").read_text().replace(f"{fs.REAL_BLIND}/R###.json :", f"{f2.BLIND_F2}/R###.json :").replace("R###", "R123")),
                        ("ex2", bb.prompt_for(EX, "R123")[0])):
        mine = prompt(way, "R123")[0]
        src = {"mf": BLIND_MF, "ex1": f2.BLIND_F2, "ex2": bb.BLIND_BB}[way]
        ok = mine.replace(str(BLIND_30 if way != "ex2" else BLIND_30_BB), str(src)) == theirs and mine != theirs
        bad += [] if ok else [f"prompt {way}"]
        print(f"  {'ok  ' if ok else 'FAIL'} prompt {way}: the scorer's own prompt with only the input's folder changed ({src.name} -> "
              f"{(BLIND_30 if way != 'ex2' else BLIND_30_BB).name})")
    print("RESULT: PASS" if not bad else f"RESULT: FAIL {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--watch"]:
        watch()
    elif a == ["--table"]:
        print(table())
    elif a == ["--check"]:
        sys.exit(check())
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
