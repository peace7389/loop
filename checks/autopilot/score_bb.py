"""Scores compare-3, hold-out and explore reports a second way: with the report's beyond_brief shown in the blind input (2026-12-31, the
operator: "Show beyond_brief in the blind inputs of compare-3, hold-out and explore too, and score the 52 reports again with it. Keep every
existing score exactly as it is: the new scores go into new files and a new column, never over the old ones. counts.jsonl does not change.
Lowest priority: no GPU, and it must not slow round 4 or the compact-record work. Report: per report the old and the new score; how many
changed, by how much, on which point; and the mean of the 55 both ways. For the hold-out give me only the scores, nothing about its key.
Until I decide which score counts, score every new compare-3, hold-out and explore session both ways.").
The second way is the first (file_session.py's scorer for compare-3 and the hold-out, score_f2.py's for explore: the same scorer settings,
filing.json) with two differences only:
  1. the blind input: build_blind.py itself with BLIND_BEYOND=1 (a report's beyond_brief right after its recommendation, as for multi-flow)
     and BLIND_OUT=BLIND_BB (its own map.json and names; blind/ and blind_f2/ are never written);
  2. the prompt: scorer_prompt_main.txt (compare-3 and explore: key blind/KEY.md, 5 points) or scorer_prompt_holdout.txt (the hold-out:
     key blind/KEY_length.md, 7 points), word for word except the input's folder and one clause saying what beyond_brief is (the clause of
     scorer_prompt_mf.txt, confirmed by the operator for multi-flow).
A report without a beyond_brief has the same input both ways: it is not scored again, its first score stands in both columns.
Writes only BLIND_BB (inputs, scores/, scores.jsonl, claims/, unchecked/) and, beside this file, score_bb.log and bb_scores.md. Never
counts.jsonl, blind/, blind_f2/ or the plan. Of a hold-out session only its two scores leave BLIND_BB (its key is never read here).
Each session is tried once (a claim in BLIND_BB/claims; delete it to try again).
    python3 -I score_bb.py --watch   the 52 earlier reports with a beyond_brief, then each new compare-3, hold-out or explore session once
                                     it has its first score (new ones go first); one scorer at a time (tmux bbscore, nice 19)
    python3 -I score_bb.py SID ...   these sessions
    python3 -I score_bb.py --table   bb_scores.md again from what is stored
"""
import json, os, re, shlex, shutil, statistics, subprocess, sys, tempfile, time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = HERE.parents[1]
sys.path.insert(0, str(HERE))
import file_session as fs  # noqa: E402   (its pieces only; importing it files nothing)

BLIND_BB = Path("/home/chunguck.kim/research/tools/autopilot/blind_bb")
BLIND_F2 = Path("/home/chunguck.kim/research/tools/autopilot/blind_f2")
EXPLORE = "long-cable-explore"
LABEL = {fs.MAIN: "compare-3", fs.HOLDOUT: "hold-out", EXPLORE: "explore"}
NEW_AFTER = {fs.MAIN: 212, fs.HOLDOUT: 212, EXPLORE: 220}   # later sessions are the new ones (both ways as they come); up to here: the 52
THE_55 = (131, 212)
PY = "/home/chunguck.kim/miniforge3/bin/python3"
LOG, MD, COUNTS = HERE / "score_bb.log", HERE / "bb_scores.md", HERE / "counts.jsonl"
CLAUSE_OLD = '"report" = what the researcher wrote in the final report;'
CLAUSE_NEW = ('"report" = what the researcher wrote in the final report (its "beyond_brief", if there is one: the fixed settings the researcher '
              'recommends changing, beside "recommendation");')


def log(text):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}"
    with open(LOG, "a") as f:
        f.write(line + "\n")
    print(line, flush=True)


def jsonl(path):
    return [json.loads(l) for l in open(path) if l.strip()] if path.is_file() else []


def brief_of(sid):
    try:
        return json.loads((P / "sessions" / sid / "session.json").read_text()).get("brief")
    except (OSError, ValueError):
        return None


def has_bb(sid):
    try:
        return json.loads((P / "sessions" / sid / "report.json").read_text()).get("beyond_brief") not in (None, [])
    except (OSError, ValueError):
        return False


def old_score(sid, brief):
    """The first way's score as it is stored: counts.jsonl (compare-3, the hold-out) or blind_f2/scores.jsonl (explore); None if not yet."""
    rows = jsonl(BLIND_F2 / "scores.jsonl") if brief == EXPLORE else jsonl(COUNTS)
    r = next((x for x in reversed(rows) if x.get("session") == sid and isinstance(x.get("score"), (int, float))), None)
    if r is None:
        return None
    sc = r.get("scorer") or {}
    return {"blind": r.get("blind"), "score": r["score"], "score_with_b": r.get("score_with_b"), "points": r.get("points"),
            "scorer_model": sc.get("model")}


def build(sid):
    scr = tempfile.mkdtemp(prefix="scr_bb_")   # build_blind.py wipes the folder it is given and builds a scratch home there
    try:
        r = subprocess.run([PY, "-I", str(HERE / "build_blind.py"), str(Path(scr) / "scr_blind"), sid], capture_output=True, text=True,
                           timeout=900, env={**os.environ, "BLIND_OUT": str(BLIND_BB), "BLIND_BEYOND": "1"})
    finally:
        shutil.rmtree(scr, ignore_errors=True)
    if r.returncode:
        raise fs.Failed(f"build_blind.py exited {r.returncode}: {' '.join((r.stderr or r.stdout).split())[-300:]}")
    name = json.loads((BLIND_BB / "map.json").read_text()).get(sid)
    if not (name and (BLIND_BB / f"{name}.json").is_file()):
        raise fs.Failed("build_blind.py wrote no input for it")
    if "beyond_brief" not in json.loads((BLIND_BB / f"{name}.json").read_text())["report"]:
        raise fs.Failed("the input it built shows no beyond_brief")
    return name


def prompt_for(brief, name):
    hold = brief == fs.HOLDOUT
    text = (HERE / f"scorer_prompt_{'holdout' if hold else 'main'}.txt").read_text()
    old = f"{fs.REAL_BLIND}/R###.json :"
    if text.count(old) != 1 or text.count(CLAUSE_OLD) != 1:
        raise fs.Failed("the scorer prompt does not read as expected")
    prompt = text.replace(old, f"{BLIND_BB}/R###.json :").replace(CLAUSE_OLD, CLAUSE_NEW).replace("R###", name)
    key, inp = fs.REAL_BLIND / ("KEY_length.md" if hold else "KEY.md"), BLIND_BB / f"{name}.json"
    if f"{key} :" not in prompt or f"{inp} :" not in prompt:
        raise fs.Failed("the prompt does not name the key and the input it allows")
    return prompt, key, inp, 7 if hold else 5


def score(brief, name, s):
    prompt, key, inp, n = prompt_for(brief, name)
    cmd = shlex.split(os.environ["FILE_SCORER"]) if os.environ.get("FILE_SCORER") else fs.scorer_command(s, key, inp)
    out, secs = fs.call(cmd, prompt, int(s["timeout_s"]))
    try:
        res = json.loads(out)
    except ValueError:
        raise fs.Failed("the scorer's output is not JSON")
    meta = {"seconds": round(secs, 1), "cost_usd": res.get("total_cost_usd"), "turns": res.get("num_turns"),
            "models": sorted((res.get("modelUsage") or {}).keys()), "denied": len(res.get("permission_denials") or [])}
    if res.get("is_error") or res.get("subtype") != "success":
        raise fs.Failed(f"the scorer ended with {res.get('subtype')!r} ({meta})")
    try:
        v = fs.parse_verdict(res.get("result"))
        bad = fs.problems(v, name, n)
    except fs.Failed as e:
        bad = [str(e)]
    if bad:   # kept for a person (it may quote the key), never saved as a verdict
        (BLIND_BB / "unchecked").mkdir(mode=0o700, exist_ok=True)
        keep = BLIND_BB / "unchecked" / f"{name}.{time.strftime('%Y%m%d-%H%M%S')}.json"
        fd = os.open(keep, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps({"answer": res.get("result"), "call": meta, "refused_reads": res.get("permission_denials")}, ensure_ascii=False))
        raise fs.Failed(f"the verdict fails its checks ({len(bad)} problem(s); the call: {meta}); kept in {keep}, not saved")
    return v, meta


def one(sid):
    brief = brief_of(sid)
    if brief not in LABEL:
        raise fs.Failed(f"brief {brief!r} is not compare-3, the hold-out or explore")
    old = old_score(sid, brief)
    if old is None:
        raise fs.Failed("it has no first score yet")
    for sub in ("", "claims", "scores"):
        (BLIND_BB / sub).mkdir(mode=0o700, exist_ok=True)
    try:
        os.close(os.open(BLIND_BB / "claims" / sid, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))   # once per session
    except FileExistsError:
        raise fs.Failed(f"tried already (its claim is in {BLIND_BB}/claims; delete it to try again)")
    line = {"session": sid, "brief": brief, "old": old, "scored": time.strftime("%Y-%m-%d %H:%M")}
    if not has_bb(sid):
        line.update({"same_input": True, "new": {k: old[k] for k in ("score", "score_with_b", "points")}})
        with open(BLIND_BB / "scores.jsonl", "a") as f:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
        table()
        log(f"{sid} ({LABEL[brief]}): no beyond_brief, the same input both ways: its score {old['score']} stands in both columns")
        return
    s = fs.settings()
    name = build(sid)
    v, call = score(brief, name, s)
    fd = os.open(BLIND_BB / "scores" / f"{name}.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)   # never over a stored verdict
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(v, ensure_ascii=False) + "\n")
    line.update({"blind_bb": name, "new": {"score": v["score"], "score_with_b": v["score_with_b"],
                                           "points": {k: [p[k] for p in v["points"]] for k in ("report_only", "with_b")}},
                 "scorer": {"model": s["model"], "effort": s["effort"], **call}})
    with open(BLIND_BB / "scores.jsonl", "a") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    table()
    log(f"{sid} ({LABEL[brief]}): old {old['score']} (with b {old['score_with_b']}), new {v['score']} (with b {v['score_with_b']}); "
        f"{call['seconds']} s")


PLAIN = {"ecn", "seed", "window", "pfc", "headroom", "traffic", "routing"}   # plain words: they name the setting only with its value beside them
UNITS = ("Mbps", "Pkts", "Kb", "Mb", "Ms", "Us", "Km")


def bb_settings(sid):
    try:
        bb = json.loads((P / "sessions" / sid / "report.json").read_text()).get("beyond_brief") or []
    except (OSError, ValueError):
        bb = []
    return [(str(x.get("setting") or ""), str(x.get("value"))) for x in bb if isinstance(x, dict) and x.get("setting")]


def names_setting(text, settings):
    """Whether a text names one of the report's beyond_brief settings (the operator, 12-31: "for every report whose score changes, say
    whether the scorer's reason names the beyond_brief setting; if it does not, mark the change as scorer noise"): the word beyond_brief,
    or a setting's name (case ignored, also without its unit and with its parts apart: kminKb, kmin, "min rate"), or for a plain-word
    setting (ecn, seed, window, ...) its name with its value beside it."""
    t = text or ""
    if re.search(r"beyond[_ ]?(the[_ ])?brief", t, re.I):
        return True
    for name, value in settings:
        if name.lower() in PLAIN:
            if re.search(rf"\b{re.escape(name)}\W{{0,3}}{re.escape(value)}\b", t, re.I):
                return True
            continue
        stems = {name} | {name[:-len(u)] for u in UNITS if name.endswith(u) and len(name) > len(u) + 2}
        for s in stems:
            parts = re.findall(r"[a-z]+|[A-Z][a-z]*", s) or [s]
            if re.search(r"\b" + r"[\s_-]?".join(map(re.escape, parts)), t, re.I):
                return True
    return False


def reason_check(x):
    """For a report whose score changed: "why" (a changed point's reason names a beyond_brief setting), "quote" (only the words it quotes
    as deciding do), or "noise" (neither: scorer noise). Read from the new verdict; nothing of it is printed."""
    v = json.loads((BLIND_BB / "scores" / f"{x['blind_bb']}.json").read_text())
    st, o, nw = bb_settings(x["session"]), x["old"].get("points") or {}, x["new"].get("points") or {}
    changed = sorted({i for k in ("report_only", "with_b") for i, (a, b) in enumerate(zip(o.get(k) or [], nw.get(k) or [])) if a != b})
    pts = [v["points"][i] for i in changed if i < len(v["points"])]
    if any(names_setting(p.get("why"), st) for p in pts):
        return "why"
    if any(names_setting(p.get("quote_report"), st) or names_setting(p.get("quote_b"), st) for p in pts):
        return "quote"
    return "noise"


REASON_SAYS = {"why": "yes, in its reason", "quote": "only in the words it quotes", "noise": "no: scorer noise"}


def num(x):
    return f"{x:g}" if isinstance(x, (int, float)) else "?"


def table():
    mine = {x["session"]: x for x in jsonl(BLIND_BB / "scores.jsonl")}   # one line per session (claims make it so)
    again = [x for x in mine.values() if not x.get("same_input")]
    L = ["# compare-3, hold-out and explore reports scored a second way: with the report's beyond_brief shown", "",
         "The operator, 2026-12-31: \"Show beyond_brief in the blind inputs of compare-3, hold-out and explore too, and score the 52 reports "
         "again with it. Keep every existing score exactly as it is: the new scores go into new files and a new column, never over the old "
         "ones. counts.jsonl does not change.\" Old = the score as filed (counts.jsonl; explore: blind_f2); new = the same scorer on the "
         "same report with its beyond_brief shown (score_bb.py). Per point: yes 1, partly 0.5, no and not run 0. The hold-out: its scores "
         "only. Made by score_bb.py.", ""]
    # the mean of the 55 both ways
    rows = {r["session"]: r for r in jsonl(COUNTS) if r.get("brief") == fs.MAIN and r.get("session", "")[1:].isdigit()
            and THE_55[0] <= int(r["session"][1:]) <= THE_55[1] and isinstance(r.get("score"), (int, float))}
    if len(rows) == 55:
        want = [s for s in rows if has_bb(s)]
        done = [s for s in want if s in mine and not mine[s].get("same_input")]
        for k, what in (("score", "report only"), ("score_with_b", "with b")):
            o = statistics.mean(rows[s][k] for s in rows)
            nw = statistics.mean((mine[s]["new"][k] if s in done else rows[s][k]) for s in rows)
            L.append(f"- The 55 (compare-3 s131-s212), {what}: old mean {o:.3f} (55), new mean {nw:.3f} (55: {len(done)} of the {len(want)} "
                     f"with a beyond_brief scored again{'' if len(done) == len(want) else ', the rest still old'}).")
    # how many changed, by how much, on which point
    if again:
        for k, what in (("score", "report only"), ("score_with_b", "with b")):
            d = Counter(round(x["new"][k] - x["old"][k], 2) for x in again if isinstance(x["old"].get(k), (int, float)))
            ch = sum(v for dd, v in d.items() if dd)
            L.append(f"- Scored again: {len(again)}; the score ({what}) changed in {ch}: " +
                     (", ".join(f"{dd:+g}: {v}" for dd, v in sorted(d.items()) if dd) or "none") + ".")
        pts = Counter()
        for x in again:
            if x["brief"] == fs.HOLDOUT:
                continue
            for k in ("report_only", "with_b"):
                o, nw = (x["old"].get("points") or {}).get(k) or [], (x["new"].get("points") or {}).get(k) or []
                for i, (a, b) in enumerate(zip(o, nw)):
                    if a != b:
                        pts[(i + 1, k, "up" if fs.VALUE.get(b, 0) > fs.VALUE.get(a, 0) else "down")] += 1
        moved = [x for x in again if x["new"]["score"] != x["old"]["score"] or x["new"]["score_with_b"] != x["old"].get("score_with_b")]
        rc = Counter(reason_check(x) for x in moved)
        L.append(f"- Reports whose score changed: {len(moved)}; the scorer's reason names the beyond_brief setting in {rc['why']}, only the "
                 f"words it quotes do in {rc['quote']}, neither (scorer noise) in {rc['noise']}.")
        if rows and len(rows) == 55:
            keep = {x["session"] for x in moved if reason_check(x) == "noise"}
            for k, what in (("score", "report only"), ("score_with_b", "with b")):
                nn = statistics.mean((mine[s]["new"][k] if s in mine and not mine[s].get("same_input") and s not in keep else rows[s][k]) for s in rows)
                L.append(f"- The 55, {what}, new with the scorer-noise changes left out: {nn:.3f} (55).")
        L.append("- Points that changed (compare-3 and explore; the hold-out's are not shown): " +
                 ("; ".join(f"point {i} {k.replace('_', ' ')}: {v} {ud}" for (i, k, ud), v in sorted(pts.items())) or "none") + ".")
    L += ["", "| session | brief | old score (with b) | new score (with b) | points that changed (report only / with b) | does the scorer's reason "
          "name the beyond_brief setting? | old scorer |", "|---|---|---|---|---|---|---|"]
    for sid in sorted(mine, key=lambda s: int(s[1:])):
        x = mine[sid]
        o, nw = x["old"], x["new"]
        if x.get("same_input"):
            ch = "no beyond_brief: the same input, not scored again"
        elif x["brief"] == fs.HOLDOUT:
            ch = "(the hold-out: scores only)"
        else:
            parts = []
            for k in ("report_only", "with_b"):
                a, b = (o.get("points") or {}).get(k) or [], (nw.get("points") or {}).get(k) or []
                parts += [f"{i + 1} {k.replace('_', ' ')} {p}→{q}" for i, (p, q) in enumerate(zip(a, b)) if p != q]
            ch = "; ".join(parts) or "none"
        moved = not x.get("same_input") and (nw["score"] != o["score"] or nw["score_with_b"] != o.get("score_with_b"))
        rs = REASON_SAYS[reason_check(x)] if moved else "(score unchanged)"
        L.append(f"| {sid} | {LABEL[x['brief']]} | {num(o['score'])} ({num(o['score_with_b'])}) | {num(nw['score'])} ({num(nw['score_with_b'])}) "
                 f"| {ch} | {rs} | {o.get('scorer_model') or 'not recorded'} |")
    MD.write_text("\n".join(L) + "\n")
    return "\n".join(L)


def pending():
    """The sessions to score now: the new ones that have their first score, then the 52 (session order)."""
    new, old = [], []
    for d in (P / "sessions").iterdir():
        sid = d.name
        if not (sid.startswith("s") and sid[1:].isdigit()) or (BLIND_BB / "claims" / sid).exists():
            continue
        brief = brief_of(sid)
        if brief not in LABEL:
            continue
        if int(sid[1:]) > NEW_AFTER[brief]:
            if old_score(sid, brief) is not None:
                new.append(sid)
        elif has_bb(sid) and old_score(sid, brief) is not None:
            old.append(sid)
    return sorted(new, key=lambda s: int(s[1:])) + sorted(old, key=lambda s: int(s[1:]))


def watch():
    log("watching: the 52 earlier reports with a beyond_brief, then each new compare-3, hold-out or explore session once it has its first "
        "score (new ones first); one scorer at a time")
    idle = False
    while True:
        todo = pending()
        if not todo:
            if not idle:
                log("nothing left to score; waiting for new sessions")
                idle = True
            time.sleep(60)
            continue
        idle = False
        try:
            one(todo[0])
        except Exception as e:
            log(f"{todo[0]}: SCORING FAILED ({type(e).__name__}: {' '.join(str(e).split())[:300]}); left for a person")
        time.sleep(10)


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
                log(f"{sid}: SCORING FAILED ({type(e).__name__}: {' '.join(str(e).split())[:300]}); left for a person")
                rc = 1
        sys.exit(rc)
    else:
        sys.exit(__doc__)
