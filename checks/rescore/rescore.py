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


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "prepare":
        prepare()
    elif what == "score":
        sys.exit(score())
    elif what == "summary":
        summary()
    else:
        sys.exit(__doc__)
