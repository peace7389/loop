"""Re-scoring the stored reports with the runner's headless scorer (the operator 12-19 ~16:00; plans/autopilot.md, "Re-score").

The kept setup's eighteen main-brief reports (s088-s116 without s089 and s090, which ran s089's setup) and its eight hold-out reports
(s091-s115; s097 gave none), and the bundle's hold-outs s118 and s121: 28 reports. Each stored blind input (the file its old scorer read,
none rebuilt after its verdict) is copied byte for byte under a new random name into a fresh folder that holds only the key and the renamed
inputs: one folder per brief (MAIN_DIR with KEY.md, HOLD_DIR with KEY_length.md, both copied unopened), not the folder with the earlier
verdicts. The scorer is the runner's own (file_session.py: claude -p, the same model, effort, tools and permissions, the same prompt word
for word except the folder it names), 4 calls at a time; the batch stops at the first usage-limit message. Verdicts that pass the
runner's checks go to verdicts/ here; an answer that fails them is kept outside the repo (it may quote the key) and never used.
    python3 -I rescore.py prepare | score | summary | judge
summary: old (stored) and new score per report and per point, and the mean difference for each brief. judge: the bundle (decision 1 of
12-18) against the headless-scored baseline, with the subagent-scored figures beside it."""
import concurrent.futures as cf, json, os, random, re, shlex, shutil, statistics, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = HERE.parent.parent
sys.path.insert(0, str(P / "checks/autopilot"))
import file_session as FS   # noqa: E402

OLD = Path("/home/chunguck.kim/research/tools/autopilot/blind")
NEW = Path(os.environ.get("RESCORE_FOLDER") or "/home/chunguck.kim/research/tools/autopilot/blind2")   # outside the repo
MAIN_DIR, HOLD_DIR = NEW / "main", NEW / "length"
KEEP = Path(os.environ.get("RESCORE_KEEP") or "/home/chunguck.kim/research/tools/autopilot/rescore_unchecked")   # outside the repo
OUT = Path(os.environ.get("RESCORE_OUT") or HERE)
AT_ONCE = 4
MAIN18 = ["s088", "s092", "s093", "s095", "s096", "s098", "s099", "s101", "s102", "s104", "s105", "s107", "s108", "s110", "s111", "s113",
          "s114", "s116"]
HOLD8 = ["s091", "s094", "s100", "s103", "s106", "s109", "s112", "s115"]
BUNDLE_HOLD = ["s118", "s121"]
BUNDLE_MAIN = ["s119", "s120", "s122", "s123", "s125"]
BUNDLE_HOLD_ALL = ["s118", "s121", "s124"]
# Rule (a) (the operator, 12-20): a session without a report is left out of every mean and count, and every mean is shown with its count
# of lost reports beside it. The groups' sessions that ended without a report (the lists above hold only sessions with one):
LOST = {"MAIN18": [], "HOLD8": ["s097"], "BUNDLE_MAIN": [], "BUNDLE_HOLD_ALL": []}
VALUE = FS.VALUE


def counts():
    return {x["session"]: x for x in (json.loads(l) for l in (P / "checks/autopilot/counts.jsonl").read_text().splitlines() if l.strip())}


def prepare():
    """The fresh folders and the new names (kept in map.json: running it again changes nothing)."""
    mp = OUT / "map.json"
    if mp.is_file():
        got = json.loads(mp.read_text())
        print(f"map.json exists: {len(got)} reports; nothing prepared again")
        return got
    C, old_map = counts(), json.loads((OLD / "map.json").read_text())
    taken = set(old_map.values()) | {p.stem for p in OLD.glob("R*.json")}
    rnd = random.SystemRandom()
    got = {}
    for sid in MAIN18 + HOLD8 + BUNDLE_HOLD:
        hold = C[sid]["brief"] == FS.HOLDOUT
        assert hold == (sid not in MAIN18), sid
        old = old_map[sid]
        assert C[sid].get("blind") == old, (sid, "counts.jsonl and map.json disagree")
        r, v = OLD / f"{old}.json", OLD / "scores" / f"{old}.json"
        assert r.is_file() and v.is_file() and r.stat().st_mtime < v.stat().st_mtime, (sid, "the input is missing or newer than its verdict")
        while True:
            new = f"R{rnd.randrange(100, 1000)}"
            if new not in taken:
                break
        taken.add(new)
        got[sid] = {"brief": "hold-out" if hold else "main", "old": old, "new": new}
    for d, key in ((MAIN_DIR, "KEY.md"), (HOLD_DIR, "KEY_length.md")):
        d.mkdir(mode=0o700, parents=True, exist_ok=False)   # fresh: never one that exists
        shutil.copyfile(OLD / key, d / key)
        os.chmod(d / key, 0o600)
    for sid, g in got.items():
        d = HOLD_DIR if g["brief"] == "hold-out" else MAIN_DIR
        shutil.copyfile(OLD / f"{g['old']}.json", d / f"{g['new']}.json")
        os.chmod(d / f"{g['new']}.json", 0o600)
        assert (d / f"{g['new']}.json").read_bytes() == (OLD / f"{g['old']}.json").read_bytes()
    for d, key, br in ((MAIN_DIR, "KEY.md", "main"), (HOLD_DIR, "KEY_length.md", "hold-out")):
        want = {key} | {f"{g['new']}.json" for g in got.values() if g["brief"] == br}
        assert {p.name for p in d.iterdir()} == want, d
        assert (d / key).read_bytes() == (OLD / key).read_bytes()
    OUT.mkdir(parents=True, exist_ok=True)
    mp.write_text(json.dumps(got, indent=1) + "\n")
    print(f"prepared {len(got)} inputs: {sum(g['brief'] == 'main' for g in got.values())} main in {MAIN_DIR}, "
          f"{sum(g['brief'] == 'hold-out' for g in got.values())} hold-out in {HOLD_DIR}")
    return got


def one(sid, g, s):
    """One call of the runner's scorer on one renamed input: (sid, verdict or None, meta, problem or None)."""
    hold = g["brief"] == "hold-out"
    d = HOLD_DIR if hold else MAIN_DIR
    name = g["new"]
    prompt = (P / "checks/autopilot" / f"scorer_prompt_{'holdout' if hold else 'main'}.txt").read_text()
    prompt = prompt.replace(str(OLD) + "/", str(d) + "/").replace("R###", name)
    key, inp = d / ("KEY_length.md" if hold else "KEY.md"), d / f"{name}.json"
    if f"{key} :" not in prompt or f"{inp} :" not in prompt or str(OLD) + "/" in prompt:
        return sid, None, {}, "the prompt does not name exactly the key and the input"
    cmd = shlex.split(os.environ["RESCORE_SCORER"]) if os.environ.get("RESCORE_SCORER") else FS.scorer_command(s, key, inp)
    try:
        out, secs = FS.call(cmd, prompt, int(s["timeout_s"]))
    except FS.Failed as e:
        return sid, None, {}, str(e)
    try:
        res = json.loads(out)
    except ValueError:
        return sid, None, {}, f"the scorer's output is not JSON: {' '.join(out.split())[:200]}"
    meta = {"seconds": round(secs, 1), "cost_usd": res.get("total_cost_usd"), "turns": res.get("num_turns"),
            "models": sorted((res.get("modelUsage") or {}).keys()), "denied": len(res.get("permission_denials") or [])}
    if res.get("is_error") or res.get("subtype") != "success":
        return sid, None, meta, f"the scorer ended with {res.get('subtype')!r}: {' '.join(str(res.get('result') or '').split())[:200]}"
    try:
        v = FS.parse_verdict(res.get("result"))
        bad = FS.problems(v, name, 7 if hold else 5)
    except FS.Failed as e:
        v, bad = None, [str(e)]
    if bad:
        KEEP.mkdir(mode=0o700, parents=True, exist_ok=True)
        keep = KEEP / f"{name}.{time.strftime('%Y%m%d-%H%M%S')}.json"
        fd = os.open(keep, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps({"answer": res.get("result"), "call": meta}, ensure_ascii=False))
        return sid, None, meta, f"the verdict fails its checks ({'; '.join(bad)[:300]}); kept in {keep}, not used"
    return sid, v, meta, None


def score():
    got = json.loads((OUT / "map.json").read_text())
    s = FS.settings()
    (OUT / "verdicts").mkdir(parents=True, exist_ok=True)
    order = BUNDLE_HOLD + [x for pair in zip(HOLD8, MAIN18) for x in pair] + MAIN18[len(HOLD8):]
    todo = [sid for sid in order if not (OUT / "verdicts" / f"{got[sid]['new']}.json").is_file()]
    print(f"{time.strftime('%H:%M:%S')} {len(todo)} reports to score, {AT_ONCE} at a time; model {s['model']}, effort {s['effort']}", flush=True)
    stop, running = None, {}
    with cf.ThreadPoolExecutor(max_workers=AT_ONCE) as ex:
        while (todo and not stop) or running:
            while todo and not stop and len(running) < AT_ONCE:
                sid = todo.pop(0)
                running[ex.submit(one, sid, got[sid], s)] = sid
            done, _ = cf.wait(running, return_when=cf.FIRST_COMPLETED)
            for fu in done:
                del running[fu]
                sid, v, meta, problem = fu.result()
                g = got[sid]
                with (OUT / "calls.jsonl").open("a") as f:
                    f.write(json.dumps({"session": sid, "name": g["new"], "at": time.strftime("%Y-%m-%dT%H:%M:%S"), **meta,
                                        "ok": v is not None, "problem": problem}) + "\n")
                if v is not None:
                    fd = os.open(OUT / "verdicts" / f"{g['new']}.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
                    with os.fdopen(fd, "w") as f:
                        f.write(json.dumps(v, ensure_ascii=False) + "\n")
                print(f"{time.strftime('%H:%M:%S')} {sid} as {g['new']}: " + (f"{v['score']} ({v['score_with_b']}), {meta}" if v else f"FAILED: {problem}"),
                      flush=True)
                if problem and re.search(r"usage limit|rate limit|limit reached|quota|credit|too many requests|overloaded", problem, re.I):
                    stop = problem
    if stop:
        print(f"STOPPED: {stop}; {len(todo)} not started", flush=True)
    return 0 if not stop else 3


def pts(v, k):
    return [p[k] for p in v["points"]]


def mean(x):
    return statistics.mean(x) if x else None


def sd(x):
    return statistics.stdev(x) if len(x) > 1 else None


def both():
    """{sid: (old verdict, new verdict or None)} for the 28."""
    got = json.loads((OUT / "map.json").read_text())
    out = {}
    for sid, g in got.items():
        old = json.loads((OLD / "scores" / f"{g['old']}.json").read_text())
        f = OUT / "verdicts" / f"{g['new']}.json"
        out[sid] = (g, old, json.loads(f.read_text()) if f.is_file() else None)
    return out


def summary():
    B = both()
    short = {"yes": "Y", "partly": "p", "no": "n", "not run": "-"}
    L = ["# Re-scoring with the runner's headless scorer (checks/rescore/)", "",
         f"Written {time.strftime('%Y-%m-%d %H:%M')} by checks/rescore/rescore.py. Old = the stored verdict (s088-s116 by subagent scorers, "
         "12-15 to 12-18; s118 and s121 by the runner's headless scorer when filed); new = the runner's headless scorer now, on the same "
         "input under a new name, in a fresh folder. Points: Y yes, p partly, n no, - not run.", ""]
    res = {}
    for br, sids in (("main", MAIN18), ("hold-out", HOLD8 + BUNDLE_HOLD)):
        L += [f"## {br}", "", "| session | old | new | old with b | new with b | points report only, old > new | points with b, old > new |",
              "|---|---|---|---|---|---|---|"]
        for sid in sids:
            g, o, n = B[sid]
            if n is None:
                L.append(f"| {sid} | {o['score']} | (none) | {o['score_with_b']} | (none) | | |")
                continue
            ch = lambda k: " ".join(f"{short[a]}>{short[b]}" if a != b else short[a] for a, b in zip(pts(o, k), pts(n, k)))
            L.append(f"| {sid} | {o['score']} | {n['score']} | {o['score_with_b']} | {n['score_with_b']} | {ch('report_only')} | {ch('with_b')} |")
        L.append("")
        for grp, gs in (((br, sids),) if br == "main" else (("kept hold-outs (s091-s115)", HOLD8), ("bundle hold-outs (s118, s121)", BUNDLE_HOLD))):
            have = [sid for sid in gs if B[sid][2] is not None]
            r = {}
            for k, sk in (("report only", "score"), ("with b", "score_with_b")):
                o = [float(B[sid][1][sk]) for sid in have]
                n = [float(B[sid][2][sk]) for sid in have]
                dif = [b - a for a, b in zip(o, n)]
                r[k] = {"n": len(have), "old_mean": mean(o), "new_mean": mean(n), "mean_difference": mean(dif), "old_sd": sd(o), "new_sd": sd(n),
                        "up": sum(1 for x in dif if x > 0), "down": sum(1 for x in dif if x < 0), "same": sum(1 for x in dif if x == 0)}
            pk = [(a, b) for sid in have for a, b in zip(pts(B[sid][1], "report_only"), pts(B[sid][2], "report_only"))]
            r["points_report_only"] = {"same": sum(a == b for a, b in pk), "changed": sum(a != b for a, b in pk),
                                       "partly_old": sum(a == "partly" for a, _ in pk), "partly_new": sum(b == "partly" for _, b in pk)}
            res[grp] = r
            L += [f"**{grp}** ({r['report only']['n']} of {len(gs)} re-scored):", ""]
            for k in ("report only", "with b"):
                x = r[k]
                L.append(f"- {k}: old mean {x['old_mean']:.2f}, new mean {x['new_mean']:.2f}; mean difference (new - old) "
                         f"{x['mean_difference']:+.2f}; up {x['up']}, down {x['down']}, same {x['same']}" if x["n"] else f"- {k}: none re-scored")
            q = r["points_report_only"]
            L += [f"- points (report only): {q['same']} the same, {q['changed']} changed; 'partly' {q['partly_old']} old, {q['partly_new']} new", ""]
    (OUT / "rescore.json").write_text(json.dumps({"groups": res, "reports": {sid: {"brief": g["brief"], "old_name": g["old"], "new_name": g["new"],
                                                  "old": {"score": o["score"], "score_with_b": o["score_with_b"], "report_only": pts(o, "report_only"), "with_b": pts(o, "with_b")},
                                                  "new": ({"score": n["score"], "score_with_b": n["score_with_b"], "report_only": pts(n, "report_only"),
                                                           "with_b": pts(n, "with_b")} if n else None)}
                                                  for sid, (g, o, n) in B.items()}}, indent=1) + "\n")
    (OUT / "rescore_summary.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


def ledger(sid):
    """The session's ledger, draft records skipped by type (as file_session.ledger)."""
    out = []
    with (P / "sessions" / sid / "ledger.jsonl").open() as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                if r.get("type") != "draft":
                    out.append(r)
    return out


def direct(sid, C):
    """The direct counts of one session: from counts.jsonl (the runner's) and from its ledger and runs."""
    x = C[sid]
    R = ledger(sid)
    reopened = {r["body"].get("for") for r in R if r.get("type") == "decision" and (r.get("body") or {}).get("action") == "reopen"}
    by_part = {r["body"].get("for") for r in R if r.get("type") == "decision" and (r.get("body") or {}).get("action") == "close"
               and r.get("by") == "harness"} - reopened
    ins = [r for r in R if r.get("type") == "instrument"]
    gave = 0
    for i in ins:
        res = [r for r in R if r.get("type") == "result" and (r.get("body") or {}).get("tool") == "instrument"
               and (r.get("body") or {}).get("instrument") == i.get("id")]
        if any(any(u.get("kept") and (u.get("rows") or 0) > 0 for u in ((r["body"].get("outcome") or {}).get("runs") or [])) for r in res):
            gave += 1
    one_km = [json.loads(f.read_text()) for f in sorted((P / "sessions" / sid / "runs").glob("r*/params.json"))]
    one_km = [q for q in one_km if float(q.get("crossSiteKm") or 0) == 1.0]
    return {"tests": x.get("tests") or 0, "failed_only_on_pass_mark": x.get("failed_only_on_pass_mark") or 0,
            "prediction_equals_another_run": bool((x.get("prediction") or {}).get("equals_another_run")),
            "findings": x.get("findings") or 0, "findings_closed": x.get("findings_closed") or 0, "closed_by_close_part": len(by_part),
            "ecmp_at_1km": any(q.get("routing") == "ecmp" for q in one_km), "dctcp_at_1km": any(q.get("ccMode") == "dctcp" for q in one_km),
            "instruments": len(ins), "instruments_with_data": gave}


def judge():
    """Decision 1 of 12-18: the bundle's five main-brief runs against the kept setup's eighteen, by the score with the ideas list and the
    direct counts; the baseline as the headless scorer scores it now, with the subagent-scored figures beside it."""
    C, B = counts(), both()
    have = [s for s in BUNDLE_MAIN if s in C and C[s].get("score") is not None]
    miss = [s for s in BUNDLE_MAIN if s not in have]
    base_new = [s for s in MAIN18 if B[s][2] is not None]
    v = lambda x: float(x)
    col = {}
    col["bundle"] = {"with_b": [v(C[s]["score_with_b"]) for s in have], "report": [v(C[s]["score"]) for s in have],
                     "p3": [C[s]["point3"]["report_only"] for s in have], "p5": [C[s]["point5"]["report_only"] for s in have],
                     **{f"p{i}": [C[s]["points"]["report_only"][i - 1] for s in have] for i in (1, 2, 4)}}
    col["headless"] = {"with_b": [v(B[s][2]["score_with_b"]) for s in base_new], "report": [v(B[s][2]["score"]) for s in base_new],
                       "p3": [B[s][2]["points"][2]["report_only"] for s in base_new], "p5": [B[s][2]["points"][4]["report_only"] for s in base_new],
                       **{f"p{i}": [B[s][2]["points"][i - 1]["report_only"] for s in base_new] for i in (1, 2, 4)}}
    col["subagent"] = {"with_b": [v(B[s][1]["score_with_b"]) for s in MAIN18], "report": [v(B[s][1]["score"]) for s in MAIN18],
                       "p3": [B[s][1]["points"][2]["report_only"] for s in MAIN18], "p5": [B[s][1]["points"][4]["report_only"] for s in MAIN18],
                       **{f"p{i}": [B[s][1]["points"][i - 1]["report_only"] for s in MAIN18] for i in (1, 2, 4)}}
    D = {s: direct(s, C) for s in have + MAIN18}
    def f(xs, group):   # rule (a): the mean with its count of lost reports beside it
        lost = LOST[group]
        tail = f"lost reports {len(lost)}" + (f": {', '.join(lost)}" if lost else "")
        return f"{mean(xs):.2f} (sd {sd(xs):.2f}, n {len(xs)}; {tail})" if len(xs) > 1 else (f"{xs[0]:.2f} (n 1; {tail})" if xs else f"- ({tail})")
    k = lambda xs, ok: f"{sum(1 for x in xs if x in ok)} of {len(xs)}"
    sm = lambda ss, key: sum(D[s][key] for s in ss)
    cnt = lambda ss, key: f"{sum(1 for s in ss if D[s][key])} of {len(ss)}"
    rows = [("score with the ideas list (decision 1), mean", f(col["bundle"]["with_b"], "BUNDLE_MAIN"), f(col["headless"]["with_b"], "MAIN18"), f(col["subagent"]["with_b"], "MAIN18")),
            ("score from the report alone, mean", f(col["bundle"]["report"], "BUNDLE_MAIN"), f(col["headless"]["report"], "MAIN18"), f(col["subagent"]["report"], "MAIN18")),
            ("point 1 partly or yes (local flows: start-up cut, not reordering; report only)", k(col["bundle"]["p1"], ("yes", "partly")), k(col["headless"]["p1"], ("yes", "partly")), k(col["subagent"]["p1"], ("yes", "partly"))),
            ("point 2 partly or yes (cross-site: late marks; report only)", k(col["bundle"]["p2"], ("yes", "partly")), k(col["headless"]["p2"], ("yes", "partly")), k(col["subagent"]["p2"], ("yes", "partly"))),
            ("point 3 yes (drops before 100 ms named; report only)", k(col["bundle"]["p3"], ("yes",)), k(col["headless"]["p3"], ("yes",)), k(col["subagent"]["p3"], ("yes",))),
            ("point 4 yes (DCTCP's 0.796 the mean of a climb; report only; not run counts out)", k([x for x in col["bundle"]["p4"] if x != "not run"], ("yes",)), k([x for x in col["headless"]["p4"] if x != "not run"], ("yes",)), k([x for x in col["subagent"]["p4"] if x != "not run"], ("yes",))),
            ("point 5 partly or yes (ECMP explained; report only)", k(col["bundle"]["p5"], ("yes", "partly")), k(col["headless"]["p5"], ("yes", "partly")), k(col["subagent"]["p5"], ("yes", "partly"))),
            ("point 5 yes", k(col["bundle"]["p5"], ("yes",)), k(col["headless"]["p5"], ("yes",)), k(col["subagent"]["p5"], ("yes",))),
            ("prediction equal to another run's number", cnt(have, "prediction_equals_another_run"), cnt(MAIN18, "prediction_equals_another_run"), "(the same)"),
            ("tests failed only on their pass mark", f"{sm(have, 'failed_only_on_pass_mark')} of {sm(have, 'tests')}", f"{sm(MAIN18, 'failed_only_on_pass_mark')} of {sm(MAIN18, 'tests')}", "(the same)"),
            ("findings closed by the researcher", f"{sm(have, 'findings_closed') - sm(have, 'closed_by_close_part')} of {sm(have, 'findings')}", f"{sm(MAIN18, 'findings_closed') - sm(MAIN18, 'closed_by_close_part')} of {sm(MAIN18, 'findings')}", "(the same)"),
            ("findings closed by close-part (the switch itself)", f"{sm(have, 'closed_by_close_part')}", f"{sm(MAIN18, 'closed_by_close_part')} (no such switch)", "(the same)"),
            ("sessions that ran ECMP at 1 km", cnt(have, "ecmp_at_1km"), cnt(MAIN18, "ecmp_at_1km"), "(the same)"),
            ("sessions that ran DCTCP at 1 km", cnt(have, "dctcp_at_1km"), cnt(MAIN18, "dctcp_at_1km"), "(the same)"),
            ("instruments that gave data", f"{sm(have, 'instruments_with_data')} of {sm(have, 'instruments')}", f"{sm(MAIN18, 'instruments_with_data')} of {sm(MAIN18, 'instruments')}", "(the same)")]
    hb = [s for s in BUNDLE_HOLD_ALL if s in C and C[s].get("score") is not None]
    hold_new = [s for s in HOLD8 if B[s][2] is not None]
    rows.append(("hold-out score (of 7), mean", f([v(C[s]["score"]) for s in hb], "BUNDLE_HOLD_ALL"), f([v(B[s][2]["score"]) for s in hold_new], "HOLD8"),
                 f([v(B[s][1]["score"]) for s in HOLD8], "HOLD8")))
    L = ["# The bundle judged (decision 1 of 12-18), against the headless-scored baseline", "",
         f"Written {time.strftime('%Y-%m-%d %H:%M')} by checks/rescore/rescore.py judge. Bundle: the five main-brief runs "
         f"({', '.join(have)}{'; not yet filed: ' + ', '.join(miss) if miss else ''}) and the hold-outs ({', '.join(hb)}), all scored by the runner's "
         "headless scorer when filed. Baseline: the kept setup's eighteen main-brief runs (s088-s116 without s089, s090) and eight hold-outs, "
         f"re-scored now by the same headless scorer ({len(base_new)} of 18 and {len(hold_new)} of 8 re-scored); beside it, their stored "
         "subagent-scored figures. Counts that do not come from a scorer are the same in both baseline columns. Rule (a) (the operator, "
         "12-20): a session without a report is left out of every mean and count; each mean shows its group's lost reports beside it.", "",
         "| | bundle | baseline, headless scorer | baseline, subagent scorers |", "|---|---|---|---|"] + [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in rows]
    L += ["", "**The bundle's runs**", "", "| session | score | with b | points (report only) | prediction = another run's | tests failed only on their pass mark | "
          "closed by the researcher / by close-part | ECMP at 1 km | DCTCP at 1 km | instruments with data |", "|---|---|---|---|---|---|---|---|---|---|"]
    for s in have:
        d = D[s]
        L.append(f"| {s} | {C[s]['score']} | {C[s]['score_with_b']} | {' '.join(C[s]['points']['report_only'])} | {'yes' if d['prediction_equals_another_run'] else 'no'} | "
                 f"{d['failed_only_on_pass_mark']} of {d['tests']} | {d['findings_closed'] - d['closed_by_close_part']} / {d['closed_by_close_part']} of {d['findings']} | "
                 f"{'yes' if d['ecmp_at_1km'] else 'no'} | {'yes' if d['dctcp_at_1km'] else 'no'} | {d['instruments_with_data']} of {d['instruments']} |")
    (OUT / "bundle_judgement.json").write_text(json.dumps({"bundle": have, "missing": miss, "columns": col, "direct": D, "rows": rows,
                                                           "hold_bundle": hb, "hold_headless": hold_new}, indent=1) + "\n")
    (OUT / "bundle_judgement.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "prepare":
        prepare()
    elif what == "score":
        sys.exit(score())
    elif what == "summary":
        summary()
    elif what == "judge":
        judge()
    else:
        sys.exit(__doc__)
