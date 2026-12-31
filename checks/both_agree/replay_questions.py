"""The two new supervisor questions of --both-agree (build 3, 2026-12-30: "the two new supervisor questions answered validly on stored sessions'
states (a replay, no session)"). Two steps:
  build OUT [SID,...]   each stored session replayed by checks/after_s116/crash_replay.py with --both-agree on (its stored answers; no model,
                        no network, no process): the request the loop hands the model for (a) still_missing, at the first turn that begins with
                        4 or fewer simulations left, and for (b) agree_to_end, at the stored final report, is kept (--requests) in
                        OUT/requests.jsonl, exactly as it would be sent. Printed: the sizes (characters measured; tokens estimated from the
                        same sessions' stored supervisor calls: their tokens read over their characters).
  send OUT              each kept request sent to the model server (whatever model it serves; REPLAY_API=URL for another server than
                        port 18000) through the harness's own loop.ask(), one at a
                        time, with the instructions, request, answer form, draft, temperature and most tokens the loop gave it. Kept per
                        request in OUT/results.json: tokens read and written, the part before the answer's tokens (a count), how it ended,
                        seconds, whether the harness can use the answer (loop.missing_lines / loop.agree_of: the harness's own readers), its
                        lines and yes or no. The answers (only the answer) go to OUT/answers.jsonl; the part before the answer is never kept.
                        ONLY when the model server is free for it (port 18000 belongs to the main thread tonight).
  table OUT             the results beside each request.
Default sessions: s205-s212 (today's two briefs, long-cable-compare-3 and long-cable-length). RESULT PASS when every answer sent can be used by
the harness and none was cut at its limit.
    python3 -I replay_questions.py build OUT [SID,SID,...] [--tree TREE] | send OUT [--tree TREE] | table OUT
  --tree TREE   the tree whose harness builds and sends the requests (its harness/ and checks/after_s116/crash_replay.py); default: the tree
                that holds this file. Build and send with the same tree."""
import json, os, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREE = HERE.parent.parent
REAL = Path("/home/chunguck.kim/project")
PY = "/home/chunguck.kim/miniforge3/bin/python3"
SIDS = ["s205", "s206", "s207", "s208", "s209", "s210", "s211", "s212"]


def stored_ratio(sids):
    """characters per token of the stored supervisor calls of these sessions (their instructions + request over the tokens they read)."""
    ch = tok = 0
    for sid in sids:
        with open(REAL / "sessions" / sid / "calls.jsonl") as f:
            for line in f:
                try:
                    c = json.loads(line)
                except ValueError:
                    continue
                u = c.get("usage") or {}
                if c.get("agent") == "supervisor" and u.get("prompt_tokens"):
                    ch += len(c.get("system") or "") + len(c.get("user") or "")
                    tok += u["prompt_tokens"]
    return ch / tok if tok else 3.5


def build(out, sids):
    out.mkdir(parents=True, exist_ok=True)
    req = out / "requests.jsonl"
    req.unlink(missing_ok=True)
    procs = []
    for sid in sids:
        part = out / "parts" / f"{sid}.jsonl"
        part.parent.mkdir(parents=True, exist_ok=True)
        part.unlink(missing_ok=True)
        args = [PY, "-I", str(TREE / "checks/after_s116/crash_replay.py"), str(out / "scratch" / sid), sid, "--both-agree", "on", "--requests", str(part)]
        procs.append((sid, part, subprocess.Popen(["nice", "-n", "19"] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=TREE / "checks/after_s116")))
    ratio = stored_ratio(sids)
    rows = []
    for sid, part, p in procs:
        text = p.communicate(timeout=1800)[0]
        res = next((x for x in text.splitlines() if x.startswith("RESULT")), "RESULT none")
        got = [json.loads(x) for x in part.read_text().splitlines()] if part.is_file() else []
        with open(req, "a") as fh:
            for g in got:
                fh.write(json.dumps(g) + "\n")
        rows.append((sid, res, got))
    print(f"characters per token of these sessions' stored supervisor calls: {ratio:.2f} (measured), used for the estimates below")
    print(f"{'session':8} {'replay':6} {'step':14} {'turn':>4} {'instructions':>12} {'request':>8} {'tokens (est.)':>13} {'most':>5} draft temp")
    for sid, res, got in rows:
        for g in got:
            n = len(g["system"]) + len(g["user"])
            print(f"{sid:8} {res[7:]:6} {g['step']['step']:14} {g['turn']:>4} {len(g['system']):>12,} {len(g['user']):>8,} {round(n / ratio):>13,} {g['max_tokens']:>5} {g['draft']} {g['temperature']}")
        if not got:
            print(f"{sid:8} {res[7:]:6} (no request: neither question came up)")
    n = sum(len(g) for _s, _r, g in rows)
    print(f"\n{n} requests kept in {req}; replays: {sum(r.endswith('PASS') for _s, r, _g in rows)} of {len(rows)} PASS")


def send(out):
    sys.path.insert(0, str(TREE / "harness"))
    import loop, requests
    # REPLAY_API: another model server than the harness's own (12-31 ~20:00: Muse on GPU 7, port 18001, beside the sessions' 18000)
    loop.API = os.environ.get("REPLAY_API") or loop.API
    reqs = [json.loads(x) for x in (out / "requests.jsonl").read_text().splitlines() if x.strip()]
    served = requests.get(loop.API + "/models", timeout=20).json()["data"][0]["id"]
    loop.LOCAL["model"] = served
    print(f"the model server at {loop.API} serves {served}; {len(reqs)} requests, one at a time", flush=True)
    done = json.loads((out / "results.json").read_text()) if (out / "results.json").is_file() else {"model": served, "calls": []}
    if done.get("model") != served:
        sys.exit(f"OUT holds results of {done.get('model')}: give another OUT for {served}")
    for i, g in enumerate(reqs):
        k = f"{g['session']}/{g['step']['step']}/{g['turn']}/{i}"
        if any(c["call"] == k for c in done["calls"]):
            continue
        row = {"call": k, "session": g["session"], "step": g["step"]["step"], "turn": g["turn"], "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
        t0 = time.time()
        try:
            content, _before, finish, usage = loop.ask(served, g["system"], g["user"], g["schema"], g["draft"], g["temperature"], g["max_tokens"])
            del _before   # the part before the answer: never kept, never shown
        except Exception as e:
            row.update(seconds=round(time.time() - t0, 1), error=f"{type(e).__name__}: {' '.join(str(e).split())[:400]}")
            done["calls"].append(row)
            (out / "results.json").write_text(json.dumps(done, indent=1) + "\n")
            print(f"{k}: ERROR {row['error'][:200]}", flush=True)
            continue
        row.update(seconds=round(time.time() - t0, 1), read=usage.get("prompt_tokens"), written=usage.get("completion_tokens"), ended=finish,
                   before_answer=(usage.get("completion_tokens_details") or {}).get("reasoning_tokens"), gently_ended="draft_ended_at" in usage,
                   answer_chars=len(content or ""))
        try:
            d = json.loads(content or "")
            if g["step"]["step"] == "still_missing":
                row.update(usable=True, lines=loop.missing_lines(d))
            else:
                said, lines = loop.agree_of(d)
                row.update(usable=True, agree=said, lines=lines)
        except Exception as e:   # what the harness does with it: (a) shows nothing; (b) accepts the report, not agreed
            row.update(usable=False, why=f"{type(e).__name__}: {' '.join(str(e).split())[:200]}")
        done["calls"].append(row)
        (out / "results.json").write_text(json.dumps(done, indent=1) + "\n")
        with open(out / "answers.jsonl", "a") as fh:
            fh.write(json.dumps({"call": k, "model": served, "answer": content}) + "\n")
        print(f"{k}: {row['seconds']} s, read {row['read']}, written {row['written']}, ended {finish}, usable {row['usable']}"
              + (f", {row.get('agree')}" if row.get("agree") else "") + f", {len(row.get('lines') or [])} lines", flush=True)
    table(out)


def table(out):
    res = json.loads((out / "results.json").read_text()) if (out / "results.json").is_file() else {"calls": []}
    print(f"model: {res.get('model')}")
    print(f"{'call':28} {'s':>6} {'read':>7} {'written':>7} {'before':>7} {'ended':6} {'usable':6} {'agree':5} lines")
    for c in res["calls"]:
        print(f"{c['call']:28} {c.get('seconds', '-'):>6} {c.get('read') or '-':>7} {c.get('written') or '-':>7} {c.get('before_answer') or '-':>7} {str(c.get('ended', '-')):6} "
              f"{str(c.get('usable', '-')):6} {str(c.get('agree', '')):5} {len(c.get('lines') or [])}" + (f"  {c.get('error') or c.get('why')}" if c.get("error") or c.get("why") else ""))
    ok = [c for c in res["calls"] if c.get("usable")]
    cut = sum(c.get("ended") == "length" for c in res["calls"])
    print(f"\n{len(ok)} of {len(res['calls'])} answers usable by the harness"
          + (f"; seconds {min(c['seconds'] for c in ok)}-{max(c['seconds'] for c in ok)}" if ok else "") + f"; cut at the limit {cut}")
    want = (out / "requests.jsonl").read_text().count("\n") if (out / "requests.jsonl").is_file() else 0
    print("RESULT", "PASS" if res["calls"] and len(ok) == len(res["calls"]) == want and not cut else
          f"FAIL ({len(ok)} usable of {len(res['calls'])} sent, {want} built, {cut} cut)")


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--tree" in args:
        i = args.index("--tree")
        TREE = Path(args[i + 1]).resolve()
        del args[i:i + 2]
    cmd, out = args[0], Path(args[1]).resolve()
    sys.argv = [sys.argv[0]] + args
    if cmd == "build":
        build(out, sys.argv[3].split(",") if len(sys.argv) > 3 else SIDS)
    elif cmd == "send":
        send(out)
    elif cmd == "table":
        table(out)
    else:
        sys.exit(__doc__)
