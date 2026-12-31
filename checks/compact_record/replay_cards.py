"""The compact record's new supervisor question (rule 3 of 2026-12-31 14:46: the check of a card before its run leaves the researcher's window),
put to the model on stored sessions' states: a replay, no session. Three steps:
  build OUT [SID,...]  each session replayed by checks/after_s116/crash_replay.py with --compact-record on (its stored answers, stand-in card
                       checks; no model, no network, no process): each card check request the loop hands the model is kept (--requests); 8 of
                       them, spread over the sessions, go to OUT/requests.jsonl exactly as they would be sent
  send OUT             the kept requests, one at a time, through the harness's own loop.ask(), with the instructions, request, answer form,
                       draft, temperature and most tokens the loop gave them, to the model server named by REPLAY_API or --api (only
                       http://127.0.0.1:18000/v1 or http://127.0.0.1:18001/v1; neither given: 18001 when it serves Qwen4, else 18000).
                       Before each request: if the hold file exists, nothing more is sent (held); GET /models, and the request is sent only if
                       data[0].id is Qwen/Qwen4-35B-A3B-FP8 (else nothing more is sent: waiting for Qwen4). The state file gets one line per
                       change: "sending i/N HH:MM:SS", "sent i/N HH:MM:SS", then "done", "waiting-for-qwen4" or "held" with the time.
                       Kept per request in OUT/results.json: whether the answer is valid JSON in the card check's form, whether the harness can
                       use it (loop.card_answer), its two answers as booleans, the lengths of because and corrected, tokens read and written,
                       how it ended, seconds, the server. The answers (only the answer) go to OUT/answers.jsonl; the part before the answer is
                       never kept. A request already in results.json is not sent again.
  table OUT            the results.
RESULT PASS when every request built was sent and every answer is valid in its form, usable and not cut at its limit.
    python3 -I replay_cards.py build OUT [SID,SID,...]
    REPLAY_API=http://127.0.0.1:18001/v1 python3 -I replay_cards.py send OUT
    python3 -I replay_cards.py table OUT
  REPLAY_STATE, REPLAY_HOLD: the state file and the hold file (defaults: compact_replay.state and compact_replay.hold in the worker's scratch)"""
import json, os, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREE = HERE.parents[1]
PY = "/home/chunguck.kim/miniforge3/bin/python3"
SIDS = ["s221", "s223", "s220"]
TAKE = {"s221": 3, "s223": 3, "s220": 2}   # 8 requests in all
QWEN4 = "Qwen/Qwen4-35B-A3B-FP8"
SERVERS = ("http://127.0.0.1:18001/v1", "http://127.0.0.1:18000/v1")
SCRATCH = Path("/tmp/claude-406613322/s/869549139236/scratchpad")
STATE = Path(os.environ.get("REPLAY_STATE") or SCRATCH / "compact_replay.state")
HOLD = Path(os.environ.get("REPLAY_HOLD") or SCRATCH / "compact_replay.hold")
GIVEN = {"card": {"true_to_numbers": "yes", "nothing_left_out": "yes", "because": "stand-in for the build", "corrected": ""}}


def build(out, sids):
    out.mkdir(parents=True, exist_ok=True)
    (out / "given.json").write_text(json.dumps(GIVEN))
    kept = []
    for sid in sids:
        part = out / "parts" / f"{sid}.jsonl"
        part.parent.mkdir(parents=True, exist_ok=True)
        part.unlink(missing_ok=True)
        args = [PY, "-I", str(TREE / "checks/after_s116/crash_replay.py"), str(out / "scratch" / sid), sid, "--compact-record", "on",
                "--given", str(out / "given.json"), "--requests", str(part)]
        text = subprocess.run(["nice", "-n", "19"] + args, capture_output=True, text=True, timeout=1800, cwd=TREE / "checks/after_s116").stdout
        res = next((x for x in text.splitlines() if x.startswith("RESULT")), "RESULT none")
        got = [json.loads(x) for x in part.read_text().splitlines() if x.strip()] if part.is_file() else []
        got = [g for g in got if g["step"].get("step") == "card"]
        k = TAKE.get(sid, 2)
        pick = sorted({round(i * (len(got) - 1) / max(1, k - 1)) for i in range(k)}) if got else []   # spread over the session: first, ..., last
        kept += [got[i] for i in pick]
        print(f"{sid}: replay {res[7:]}, {len(got)} card check requests, kept {len(pick)} (numbers {[i + 1 for i in pick]})")
    with open(out / "requests.jsonl", "w") as fh:
        for g in kept:
            fh.write(json.dumps(g) + "\n")
    for g in kept:
        print(f"  {g['session']} turn {g['turn']:>2} card {g['step'].get('about')}: instructions {len(g['system']):,} characters, request {len(g['user']):,}, "
              f"most tokens {g['max_tokens']}, draft {g['draft']}, temperature {g['temperature']}")
    print(f"{len(kept)} requests in {out / 'requests.jsonl'}")


def state(word):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    with open(STATE, "a") as f:
        f.write(f"{word} {time.strftime('%H:%M:%S')}\n")


def valid(d, schema):
    """Valid JSON in the card check's form: an object with exactly its fields, each of its type, enums kept, corrected within its length."""
    if not isinstance(d, dict) or set(d) != set(schema["properties"]):
        return False
    for k, sc in schema["properties"].items():
        if not isinstance(d[k], str) or ("enum" in sc and d[k] not in sc["enum"]) or ("maxLength" in sc and len(d[k]) > sc["maxLength"]):
            return False
    return True


def send(out, api):
    sys.path.insert(0, str(TREE / "harness"))
    import loop, requests
    reqs = [json.loads(x) for x in (out / "requests.jsonl").read_text().splitlines() if x.strip()]
    N = len(reqs)
    done = json.loads((out / "results.json").read_text()) if (out / "results.json").is_file() else {"model": QWEN4, "calls": []}
    servers = (api,) if api else SERVERS
    if any(s not in SERVERS for s in servers):
        sys.exit(f"the replay goes only to {' or '.join(SERVERS)}")

    def serving(s):
        try:
            return requests.get(s + "/models", timeout=15).json()["data"][0]["id"]
        except Exception:
            return None
    failed = 0
    for i, g in enumerate(reqs, 1):
        k = f"{g['session']}/card/{g['turn']}/{g['step'].get('about')}"
        if any(c["call"] == k and "error" not in c for c in done["calls"]):
            continue
        if HOLD.exists():   # the operator's hold: nothing more is started
            state("held")
            print(f"held before the switch: {sum('error' not in c for c in done['calls'])} sent")
            return table(out)
        where = next((s for s in servers if serving(s) == QWEN4), None)
        if where is None:
            state("waiting-for-qwen4")
            print(f"waiting for Qwen4: {', '.join(f'{s} serves {serving(s)}' for s in servers)}; {sum('error' not in c for c in done['calls'])} sent")
            return table(out)
        loop.API, loop.LOCAL["model"] = where, QWEN4
        state(f"sending {i}/{N}")
        row = {"call": k, "session": g["session"], "turn": g["turn"], "run": g["step"].get("about"), "server": where, "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "instructions_chars": len(g["system"]), "request_chars": len(g["user"])}
        t0 = time.time()
        try:
            content, _before, finish, usage = loop.ask(QWEN4, g["system"], g["user"], g["schema"], g["draft"], g["temperature"], g["max_tokens"])
            del _before   # the part before the answer: never kept, never shown
        except Exception as e:
            state(f"sent {i}/{N}")
            failed += 1
            row.update(seconds=round(time.time() - t0, 1), error=f"{type(e).__name__}: {' '.join(str(e).split())[:300]}")
            done["calls"] = [c for c in done["calls"] if c["call"] != k] + [row]
            (out / "results.json").write_text(json.dumps(done, indent=1) + "\n")
            print(f"{i}/{N} {k}: ERROR {row['error'][:200]}", flush=True)
            if failed >= 2:   # it keeps failing: nothing more is sent
                print("two failures in a row: stopped")
                state("done")
                return table(out)
            continue
        state(f"sent {i}/{N}")
        failed = 0
        row.update(seconds=round(time.time() - t0, 1), read=usage.get("prompt_tokens"), written=usage.get("completion_tokens"), ended=finish,
                   before_answer=(usage.get("completion_tokens_details") or {}).get("reasoning_tokens"), answer_chars=len(content or ""))
        try:
            d = json.loads(content or "")
        except ValueError:
            d = None
        row["valid_json_in_form"] = d is not None and valid(d, g["schema"])
        try:
            a = loop.card_answer(d)
            row.update(usable=True, true_to_numbers=a["true_to_numbers"] == "yes", nothing_left_out=a["nothing_left_out"] == "yes",
                       because_chars=len(a["because"]), corrected_chars=len(a["corrected"]))
        except Exception as e:
            row.update(usable=False, why=type(e).__name__)
        done["calls"] = [c for c in done["calls"] if c["call"] != k] + [row]
        (out / "results.json").write_text(json.dumps(done, indent=1) + "\n")
        with open(out / "answers.jsonl", "a") as fh:
            fh.write(json.dumps({"call": k, "model": QWEN4, "answer": content}) + "\n")
        print(f"{i}/{N} {k}: {row['seconds']} s at {where}, read {row['read']}, written {row['written']}, ended {finish}, valid in its form "
              f"{row['valid_json_in_form']}, usable {row['usable']}", flush=True)
    state("done")
    return table(out)


def table(out):
    res = json.loads((out / "results.json").read_text()) if (out / "results.json").is_file() else {"calls": []}
    print(f"{'call':24} {'server':6} {'s':>6} {'read':>7} {'written':>7} {'before':>7} {'ended':6} {'valid':5} {'usable':6} true  whole because corrected")
    for c in res["calls"]:
        print(f"{c['call']:24} {c.get('server', '-')[-8:-3]:6} {c.get('seconds', '-'):>6} {c.get('read') or '-':>7} {c.get('written') or '-':>7} {c.get('before_answer') or '-':>7} "
              f"{str(c.get('ended', '-')):6} {str(c.get('valid_json_in_form', '-')):5} {str(c.get('usable', '-')):6} {str(c.get('true_to_numbers', '-')):5} "
              f"{str(c.get('nothing_left_out', '-')):5} {c.get('because_chars', '-'):>7} {c.get('corrected_chars', '-'):>9}" + (f"  {c.get('error') or c.get('why')}" if c.get("error") or c.get("why") else ""))
    sent = [c for c in res["calls"] if "error" not in c]
    ok = [c for c in sent if c.get("valid_json_in_form") and c.get("usable") and c.get("ended") != "length"]
    want = sum(1 for x in (out / "requests.jsonl").read_text().splitlines() if x.strip()) if (out / "requests.jsonl").is_file() else 0
    print(f"\n{len(sent)} of {want} sent; {sum(bool(c.get('valid_json_in_form')) for c in sent)} valid JSON in the form, {sum(bool(c.get('usable')) for c in sent)} usable, "
          f"{sum(c.get('ended') == 'length' for c in sent)} cut at the limit" + (f"; seconds {min(c['seconds'] for c in sent)}-{max(c['seconds'] for c in sent)}" if sent else ""))
    print("RESULT", "PASS" if want and len(ok) == len(sent) == want else f"NOT DONE ({len(ok)} good of {len(sent)} sent, {want} built)")


if __name__ == "__main__":
    args = sys.argv[1:]
    api = os.environ.get("REPLAY_API")
    if "--api" in args:
        i = args.index("--api")
        api = args[i + 1]
        del args[i:i + 2]
    if len(args) < 2:
        sys.exit(__doc__)
    cmd, out = args[0], Path(args[1]).resolve()
    if cmd == "build":
        build(out, args[2].split(",") if len(args) > 2 else SIDS)
    elif cmd == "send":
        send(out, api.rstrip("/") if api else None)
    elif cmd == "table":
        table(out)
    else:
        sys.exit(__doc__)
