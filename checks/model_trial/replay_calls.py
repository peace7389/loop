"""Acceptance test of a candidate model (the operator, 2026-12-30: "Replay 10 stored calls (the largest ones, both roles)" ... "5 researcher
and 5 supervisor calls, with a check script that only reads. No harness file changes. Beside each replayed call, show what today's model did
on the same call (tokens read, tokens written, how it ended)").
Three steps; no harness or session file is written by any of them (each writes only under its OUT folder):
  pick  OUT          the stored calls (sessions s131 on, calls.jsonl): the researcher's three that ended at exactly 131,072 tokens, its
                     largest input, and the largest input of a session not yet picked; the supervisor's five largest inputs. Kept:
                     OUT/picks.json (session, call number, the stored figures; no text).
  forms OUT SCRATCH  the answer form of each picked call. calls.jsonl keeps the request as sent (instructions, request, most tokens) but not
                     its answer form, so each session is replayed from its stored answers (checks/after_s116/crash_replay.py, unchanged; no
                     model, no network, no process) and the form is taken where the harness hands the request to the model: only for a
                     request whose instructions and request text equal the stored ones character for character. Kept: OUT/forms.json.
  send  OUT          each picked call sent to the model server (whatever model it serves) through the harness's own loop.ask(), one at a
                     time: the same instructions, request, answer form, temperature, most tokens and limit of the part before the answer.
                     Kept per call: OUT/results.json (tokens read and written, how it ended, whether the answer is in its form, seconds,
                     the server's own reading and writing times). The part before the answer is never kept; the answers go to ANSWERS.
                     ANSWERS: OUT/answers.jsonl unless given (12-31: the first look at Muse kept no answers, so its missing fields could not be listed).
    python3 -I replay_calls.py pick OUT | forms OUT SCRATCH | forms-one OUT SCRATCH SID [stored-finish[,cut-twice]] | send OUT [ANSWERS] | table OUT"""
import json, os, subprocess, sys, threading, time, urllib.request
from pathlib import Path

REAL = Path("/home/chunguck.kim/project")
HERE = Path(__file__).resolve()
FIRST, FULL = 131, 131072


def stored(sid):
    with open(REAL / "sessions" / sid / "calls.jsonl") as f:
        for line in f:
            try:
                yield json.loads(line)
            except ValueError:
                continue


def figures(sid, d):
    u, st = d.get("usage") or {}, d.get("step")
    return {"session": sid, "n": d.get("n"), "agent": d.get("agent"), "step": st.get("step") if isinstance(st, dict) else st, "turn": d.get("turn"),
            "read": u.get("prompt_tokens") or 0, "written": u.get("completion_tokens") or 0, "ended": d.get("finish_reason"),
            "before_answer": (u.get("completion_tokens_details") or {}).get("reasoning_tokens"), "gently_ended": "draft_ended_at" in u,
            "seconds": round(d.get("seconds") or 0, 1), "max_tokens": d.get("max_tokens"), "max_tokens_sent": u.get("max_tokens_sent"),
            "draft_limit": u.get("draft_limit"), "draft": bool(d.get("draft")), "temperature": d.get("temperature"), "model": d.get("model")}


def pick(out):
    rows = []
    for d in sorted((p for p in (REAL / "sessions").iterdir() if p.name[1:].isdigit() and int(p.name[1:]) >= FIRST), key=lambda p: int(p.name[1:])):
        if (d / "calls.jsonl").is_file():
            rows += [figures(d.name, c) for c in stored(d.name)]
    res = sorted((r for r in rows if r["agent"] == "researcher"), key=lambda r: -r["read"])
    sup = sorted((r for r in rows if r["agent"] == "supervisor"), key=lambda r: -r["read"])
    picks = [dict(r, why="ended at exactly 131,072") for r in sorted((r for r in res if r["read"] + r["written"] == FULL), key=lambda r: (r["session"], r["n"]))]
    rest = [r for r in res if (r["session"], r["n"]) not in {(p["session"], p["n"]) for p in picks}]
    picks.append(dict(rest[0], why="the largest input"))
    picks.append(dict(next(r for r in rest[1:] if r["session"] not in {p["session"] for p in picks}), why="the largest input of a session not yet picked"))
    picks += [dict(r, why="one of the supervisor's five largest inputs") for r in sup[:5]]
    out.mkdir(parents=True, exist_ok=True)
    (out / "picks.json").write_text(json.dumps({"from": f"s{FIRST} on", "calls_read": len(rows), "picks": picks}, indent=1) + "\n")
    table(out)


def forms_one(out, scr, sid, own=None):
    """in a process of its own: the crash replay of sid, watched where it answers a request; nothing of it is changed.
    own: the replay's own options (stored-finish: a stored answer cut at the token limit is given as cut, so the harness asks again as it did)"""
    sys.path.insert(0, str(REAL / "checks/after_s116"))
    import crash_replay as cr
    want = {p["n"]: None for p in json.loads((out / "picks.json").read_text())["picks"] if p["session"] == sid}
    texts = {c["n"]: (c["system"], c["user"]) for c in stored(sid) if c.get("n") in want}
    by_text, seen = {v: k for k, v in texts.items()}, [0]

    def watch(frame, event, arg):
        if event == "call" and frame.f_code.co_name == "ask" and frame.f_code.co_filename == cr.__file__:
            seen[0] += 1
            loc = frame.f_locals
            n = by_text.get((loc.get("system"), loc.get("user")))
            if n is not None and want[n] is None:
                want[n] = {"schema": loc["schema"], "draft": bool(loc["draft"]), "temperature": loc["temperature"], "max_tokens": loc["max_tokens"]}
    sys.setprofile(watch)
    threading.setprofile(watch)
    try:
        s = cr.replay(scr / sid, sid, dict(own or {}), [])
    finally:
        sys.setprofile(None)
    print("FORMS " + json.dumps({"sid": sid, "replay": s.get("result"), "requests_seen": seen[0], "forms": {str(k): v for k, v in want.items()}}))


def forms(out, scr):
    picks = json.loads((out / "picks.json").read_text())["picks"]
    got = {}
    for sid in sorted({p["session"] for p in picks}, key=lambda s: int(s[1:])):
        for mode in ("", "stored-finish", "stored-finish,cut-twice"):   # a call that followed a cut answer is reached only when the cut is replayed too
            if all(got.get(f"{sid}/{p['n']}") for p in picks if p["session"] == sid):
                break
            p = subprocess.run([sys.executable, "-I", str(HERE), "forms-one", str(out), str(scr / (mode.replace(",", "_") or "plain")), sid, *([mode] if mode else [])],
                               capture_output=True, text=True)
            line = next((x for x in p.stdout.splitlines() if x.startswith("FORMS ")), None)
            if not line:
                print(f"{sid}: the replay gave no forms (exit {p.returncode}): {(p.stdout + p.stderr)[-400:]}")
                continue
            r = json.loads(line[6:])
            for n, f in r["forms"].items():
                if f and not got.get(f"{sid}/{n}"):
                    got[f"{sid}/{n}"] = dict(f, replay=mode or "plain")
            print(f"{sid}{' (' + mode + ')' if mode else ''}: replay {r['replay']}, {r['requests_seen']} requests seen, forms found for calls {[n for n, f in r['forms'].items() if f]}"
                  + (f", NOT found for {[n for n, f in r['forms'].items() if not f]}" if any(not f for f in r['forms'].values()) else ""))
    for p in picks:   # a call sent twice with the same text (the harness asked again): one form serves both
        k = f"{p['session']}/{p['n']}"
        if not got.get(k):
            a = next((c for c in stored(p["session"]) if c.get("n") == p["n"]), None)
            for q in picks:
                kq = f"{q['session']}/{q['n']}"
                if q["session"] == p["session"] and got.get(kq):
                    b = next((c for c in stored(q["session"]) if c.get("n") == q["n"]), None)
                    if a and b and (a["system"], a["user"]) == (b["system"], b["user"]):
                        got[k] = dict(got[kq], same_text_as=q["n"])
    (out / "forms.json").write_text(json.dumps(got) + "\n")
    missing = [k for k in (f"{p['session']}/{p['n']}" for p in picks) if not got.get(k)]
    print(f"forms for {len(picks) - len(missing)} of {len(picks)} picked calls" + (f"; missing: {missing}" if missing else ""))


def metrics(api):
    """the model server's own counters (GET /metrics): sums over all requests so far"""
    want = ("prompt_tokens_total", "prompt_tokens_cached_total", "generation_tokens_total", "request_prefill_time_seconds_sum",
            "request_decode_time_seconds_sum", "time_to_first_token_seconds_sum", "request_queue_time_seconds_sum", "e2e_request_latency_seconds_sum")
    got = {}
    try:
        with urllib.request.urlopen(api.rsplit("/v1", 1)[0] + "/metrics", timeout=20) as r:
            for line in r.read().decode().splitlines():
                if line.startswith("vllm:"):
                    name = line[5:].split("{", 1)[0]
                    if name in want:
                        got[name] = got.get(name, 0.0) + float(line.rsplit(" ", 1)[1])
    except Exception as e:
        got["error"] = f"{type(e).__name__}: {e}"
    return got


def missing_fields(content, schema):
    """the required fields the answer lacks, as paths (top level: "name"; in a list's items: "list[i].name"; in an object: "obj.name"); None when
    the answer is not a JSON object (2026-12-31, the operator: "list which required fields were missing")"""
    try:
        a = json.loads(content)
    except ValueError:
        return None
    if not isinstance(a, dict):
        return None
    out = []
    for k in schema.get("required", []):
        if k not in a:
            out.append(k)
            continue
        sub = (schema.get("properties") or {}).get(k) or {}
        if isinstance(a[k], list) and (sub.get("items") or {}).get("required"):
            for i, it in enumerate(a[k]):
                out += [f"{k}[{i}].{r}" for r in sub["items"]["required"] if not isinstance(it, dict) or r not in it]
        elif isinstance(a[k], dict) and sub.get("required"):
            out += [f"{k}.{r}" for r in sub["required"] if r not in a[k]]
    return out


def count_tokens(api, model, text):
    """tokens of a text by the model server's own tokenizer (POST /tokenize); only the count is kept"""
    try:
        body = json.dumps({"model": model, "prompt": text, "add_special_tokens": False}).encode()
        req = urllib.request.Request(api.rsplit("/v1", 1)[0] + "/tokenize", data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode()).get("count")
    except Exception:
        return None


def in_form(content, schema):
    """(parses as JSON, has every required field, None or what a full check against the form says)"""
    try:
        a = json.loads(content)
    except ValueError:
        return False, False, "not JSON"
    need = isinstance(a, dict) and all(k in a for k in schema.get("required", []))
    try:
        import jsonschema
        errs = sorted(jsonschema.Draft202012Validator(schema).iter_errors(a), key=lambda e: list(e.path))
        return True, need, None if not errs else f"{len(errs)} fault(s), first at {'/'.join(map(str, errs[0].path)) or 'the top'}: {errs[0].message[:160]}"
    except ImportError:
        return True, need, "no full check (jsonschema not installed)"


def send(out, answers):
    sys.path.insert(0, str(REAL / "harness"))
    import loop, requests
    # REPLAY_API: another model server than the harness's own (12-31: Muse's tries on GPU 7, port 18001, beside the sessions' server on 18000);
    # unset, the harness's address as before
    loop.API = os.environ.get("REPLAY_API") or loop.API
    picks = json.loads((out / "picks.json").read_text())["picks"]
    form = json.loads((out / "forms.json").read_text())
    served = requests.get(loop.API + "/models", timeout=20).json()["data"][0]["id"]
    loop.LOCAL["model"] = served
    print(f"the model server at {loop.API} serves {served}", flush=True)
    done = json.loads((out / "results.json").read_text()) if (out / "results.json").is_file() else {"model": served, "calls": []}
    if done.get("model") != served:
        sys.exit(f"OUT holds results of {done.get('model')}: give another OUT for {served}")
    for p in picks:
        k = f"{p['session']}/{p['n']}"
        if any(c["call"] == k for c in done["calls"]):
            continue
        f = form.get(k)
        if not f:
            done["calls"].append({"call": k, "agent": p["agent"], "error": "no answer form found for this call: not sent"})
            continue
        c = next(c for c in stored(p["session"]) if c.get("n") == p["n"])
        most, limit = loop.room(served, c["system"], f["draft"], f["max_tokens"])
        same_room = (most, limit) == (p["max_tokens_sent"], p["draft_limit"])
        row = {"call": k, "agent": p["agent"], "step": p["step"], "most_tokens": most, "before_answer_limit": limit, "room_as_stored": same_room,
               "temperature": f["temperature"], "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
        if not same_room:
            row["error"] = f"the room loop.room gives ({most}, {limit}) is not the stored one ({p['max_tokens_sent']}, {p['draft_limit']}): not sent"
            done["calls"].append(row)
            continue
        m0, t0 = metrics(loop.API), time.time()
        try:
            content, reasoning, finish, usage = loop.ask(served, c["system"], c["user"], f["schema"], f["draft"], f["temperature"], f["max_tokens"])
        except Exception as e:
            row.update(seconds=round(time.time() - t0, 1), error=f"{type(e).__name__}: {' '.join(str(e).split())[:400]}")
            done["calls"].append(row)
            (out / "results.json").write_text(json.dumps(done, indent=1) + "\n")
            print(f"{k}: ERROR {row['error'][:200]}", flush=True)
            continue
        t1, m1 = time.time(), metrics(loop.API)
        is_json, has_required, full = in_form(content or "", f["schema"])
        d = {n: round(m1.get(n, 0) - m0.get(n, 0), 3) for n in m1 if n != "error"}
        row.update(seconds=round(t1 - t0, 1), read=usage.get("prompt_tokens"), written=usage.get("completion_tokens"), ended=finish,
                   before_answer=(usage.get("completion_tokens_details") or {}).get("reasoning_tokens"), gently_ended="draft_ended_at" in usage,
                   answer_chars=len(content or ""), empty=not (content or "").strip(), cut=finish == "length", json=is_json,
                   required_fields=has_required, form_check=full, server=d,
                   # 2026-12-31: the fields missing, and the size of the part before the answer as the stream gave it (its characters and its
                   # tokens counted by the server's tokenizer; its text is not kept): a parser may report 0 reasoning tokens (vLLM 0.36.0's
                   # muse_glimmer counts none) while the model wrote some
                   missing_fields=missing_fields(content or "", f["schema"]), reasoning_chars=len(reasoning or ""),
                   reasoning_tokens_counted=count_tokens(loop.API, served, reasoning) if reasoning else 0,
                   answer_tokens_counted=count_tokens(loop.API, served, content) if content else 0)
        done["calls"].append(row)
        (out / "results.json").write_text(json.dumps(done, indent=1) + "\n")
        if answers:
            answers.parent.mkdir(parents=True, exist_ok=True)
            with open(answers, "a") as fh:
                fh.write(json.dumps({"call": k, "model": served, "answer": content}) + "\n")
        print(f"{k}: {row['seconds']} s, read {row['read']}, written {row['written']}, ended {finish}, JSON {is_json}, form {full or 'holds'}", flush=True)
    (out / "results.json").write_text(json.dumps(done, indent=1) + "\n")
    table(out)


def table(out):
    picks = json.loads((out / "picks.json").read_text())["picks"]
    res = {c["call"]: c for c in json.loads((out / "results.json").read_text())["calls"]} if (out / "results.json").is_file() else {}
    print(f"{'call':9} {'agent':10} {'step':7} | today's model: {'read':>7} {'written':>7} {'ended':6} {'s':>6} | " + ("replayed: read written ended s JSON form | " if res else "") + "why picked")
    for p in picks:
        k = f"{p['session']}/{p['n']}"
        r = res.get(k)
        new = "" if not res else (f"{'-':>7} {'-':>7} {'-':6} {'-':>6} {(r or {}).get('error', 'not sent')[:60]} | " if not r or r.get("error") else
                                  f"{r['read']:>7} {r['written']:>7} {str(r['ended']):6} {r['seconds']:>6} {str(r['json']):5} {(r['form_check'] or 'holds')[:28]} | ")
        print(f"{k:9} {p['agent']:10} {str(p['step']):7} | {p['read']:>22} {p['written']:>7} {str(p['ended']):6} {p['seconds']:>6} | {new}{p['why']}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 2 and a[0] == "pick":
        pick(Path(a[1]).resolve())
    elif len(a) == 3 and a[0] == "forms":
        forms(Path(a[1]).resolve(), Path(a[2]).resolve())
    elif len(a) in (4, 5) and a[0] == "forms-one":
        forms_one(Path(a[1]).resolve(), Path(a[2]).resolve(), a[3], {k: "on" for k in a[4].split(",")} if len(a) == 5 else None)
    elif len(a) >= 2 and a[0] == "send":
        send(Path(a[1]).resolve(), Path(a[2]).resolve() if len(a) > 2 else Path(a[1]).resolve() / "answers.jsonl")   # answers kept by default (12-31)
    elif len(a) == 2 and a[0] == "table":
        table(Path(a[1]).resolve())
    else:
        sys.exit(__doc__)
