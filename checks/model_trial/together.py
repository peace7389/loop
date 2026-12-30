"""Stored calls sent to the model server several at once (the operator, 2026-12-30 ~23:15, B: "Two at once, measured (Flash-Next is still
loaded): replay the three stored calls (s171/80, s182/71, s182/72) two at the same time, then three at the same time. Report seconds per call
beside the stored 321, 200 and 188 s, whether any answer was cut, refused or invalid, and whether the server made a request wait."; ~23:45:
"Step B, one more case: six at once (each of the three stored calls twice), because two sessions can send six. For every case report how
long a request waited for its first token, beside the 30-minute limit": the harness's stream gives up after 1,800 s with no bytes,
loop.post_stream's read timeout).
Each call is sent as replay_calls.py send sends it: the harness's own loop.ask, with the same instructions, request, answer form,
temperature, most tokens and draft limit; the room loop.room gives must equal the stored one, or nothing is sent. Each call runs in its
own thread, with at most N at once, in the picked order. With N=2 the first two start together and the third starts when one of them has
ended; with N=3 all three start together. While they run, the server's own gauges are read once a second (GET /metrics): requests running,
requests waiting, cache use and preemptions.
Kept: OUT/results_N.json. Per call: when it started and ended (seconds from the round's start), seconds, tokens read and written, how it
ended, cut, JSON, required fields, error; and for each request the call made (two when the draft was ended at its limit), measured where
the harness reads the stream (requests.post wrapped in this tool, nothing in the harness changed): seconds to the reply's headers, to its
first streamed line, to its first token, and the longest time with no streamed line (the 1,800 s limit applies to that). Also the server's gauges and counters for the round. The part before the answer and the answers
themselves are never kept or printed (only their sizes and whether the answer is in its form).
    python3 -I together.py N OUT [COPIES]   (OUT holds picks.json and forms.json, as replay_calls.py's OUT does; COPIES: each call sent
                                              that many times, default 1: six at once is 6 OUT 2)"""
import json, sys, threading, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import replay_calls as rc  # noqa: E402  (stored(), in_form(), REAL: read only)

WANT = ("num_requests_running", "num_requests_waiting", "kv_cache_usage_perc", "gpu_cache_usage_perc", "num_preemptions_total",
        "request_queue_time_seconds_sum", "request_queue_time_seconds_count", "prompt_tokens_total", "prompt_tokens_cached_total",
        "generation_tokens_total")


def gauges(api):
    """the server's gauges and counters now (GET /metrics), each summed over its labels"""
    got = {}
    with urllib.request.urlopen(api.rsplit("/v1", 1)[0] + "/metrics", timeout=10) as r:
        for line in r.read().decode().splitlines():
            if line.startswith("vllm:"):
                name = line[5:].split("{", 1)[0]
                if name in WANT:
                    got[name] = got.get(name, 0.0) + float(line.rsplit(" ", 1)[1])
    return got


def timed(requests, tl):
    """requests.post wrapped: each streamed request of this thread is timed where the harness reads it (tl.reqs)"""
    real = requests.post

    def post(url, *a, **kw):
        t0 = time.time()
        r = real(url, *a, **kw)
        if not kw.get("stream"):
            return r
        rec = {"headers_s": round(time.time() - t0, 2), "first_line_s": None, "first_token_s": None, "longest_silence_s": None}
        tl.reqs.append(rec)
        lines = r.iter_lines

        def iter_lines(*ia, **ikw):
            last, worst = t0, 0.0
            for line in lines(*ia, **ikw):
                now = time.time()
                if line:
                    worst = max(worst, now - last)
                    last = now
                    if rec["first_line_s"] is None:
                        rec["first_line_s"] = round(now - t0, 2)
                    if rec["first_token_s"] is None and line.startswith("data: ") and line[6:].strip() != "[DONE]":
                        try:
                            d = json.loads(line[6:])
                            if any((c.get("delta") or {}).get(f) for c in d.get("choices") or [] for f in ("content", "reasoning", "reasoning_content")):
                                rec["first_token_s"] = round(now - t0, 2)
                        except ValueError:
                            pass
                    rec["longest_silence_s"] = round(worst, 2)
                yield line
        r.iter_lines = iter_lines
        return r
    return post


def main(n, out, copies=1):
    sys.path.insert(0, str(rc.REAL / "harness"))
    import loop, requests
    tl = threading.local()
    requests.post = timed(requests, tl)   # this process only: loop.post_stream calls requests.post
    res_path = out / f"results_{n}.json"
    if res_path.exists():
        sys.exit(f"{res_path} exists already: nothing is sent again")
    picks = json.loads((out / "picks.json").read_text())["picks"]
    form = json.loads((out / "forms.json").read_text())
    served = requests.get(loop.API + "/models", timeout=20).json()["data"][0]["id"]
    loop.LOCAL["model"] = served
    calls = []
    for p in picks:
        k = f"{p['session']}/{p['n']}"
        f = form[k]
        c = next(c for c in rc.stored(p["session"]) if c.get("n") == p["n"])
        most, limit = loop.room(served, c["system"], f["draft"], f["max_tokens"])
        if (most, limit) != (p["max_tokens_sent"], p["draft_limit"]):
            sys.exit(f"{k}: the room loop.room gives ({most}, {limit}) is not the stored one ({p['max_tokens_sent']}, {p['draft_limit']}): nothing sent")
        calls.append((k, p, c, f))
    calls = [(f"{k}#{i + 1}" if copies > 1 else k, p, c, f) for i in range(copies) for k, p, c, f in calls]
    print(f"the model server at {loop.API} serves {served}; {len(calls)} calls, at most {n} at once", flush=True)
    rows, samples, stop = {}, [], threading.Event()
    t_round = time.time()

    def sample():
        while not stop.is_set():
            try:
                g = gauges(loop.API)
            except Exception as e:
                g = {"error": type(e).__name__}
            g["t"] = round(time.time() - t_round, 1)
            samples.append(g)
            stop.wait(1.0)

    def one(item):
        k, p, c, f = item
        loop.QUIET.on = True   # post_stream writes live_call.json unless this thread is quiet: no file is written
        tl.reqs = []
        row = {"call": k, "agent": p["agent"], "stored_seconds": p["seconds"], "stored_read": p["read"], "stored_written": p["written"],
               "stored_ended": p["ended"], "started_s": round(time.time() - t_round, 1)}
        t0 = time.time()
        try:
            content, reasoning, finish, usage = loop.ask(served, c["system"], c["user"], f["schema"], f["draft"], f["temperature"], f["max_tokens"])
        except Exception as e:
            row.update(seconds=round(time.time() - t0, 1), ended_s=round(time.time() - t_round, 1), refused=True, requests=tl.reqs,
                       error=f"{type(e).__name__}: {' '.join(str(e).split())[:400]}")
            rows[k] = row
            print(f"{k}: ERROR after {row['seconds']} s: {row['error'][:200]}", flush=True)
            return
        reasoning = None   # never kept
        is_json, has_required, full = rc.in_form(content or "", f["schema"])
        row.update(seconds=round(time.time() - t0, 1), ended_s=round(time.time() - t_round, 1), read=usage.get("prompt_tokens"),
                   written=usage.get("completion_tokens"), ended=finish, before_answer=(usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
                   gently_ended="draft_ended_at" in usage, answer_chars=len(content or ""), empty=not (content or "").strip(), cut=finish == "length",
                   refused=False, json=is_json, required_fields=has_required, form_check=full, requests=tl.reqs)
        rows[k] = row
        print(f"{k}: {row['seconds']} s (stored {p['seconds']} s), read {row['read']}, written {row['written']}, ended {finish}, "
              f"JSON {is_json}, required fields {has_required}; first token after {[q['first_token_s'] for q in tl.reqs]} s, "
              f"longest silence {[q['longest_silence_s'] for q in tl.reqs]} s (limit 1800)", flush=True)

    g0 = gauges(loop.API)
    th = threading.Thread(target=sample, daemon=True)
    th.start()
    with ThreadPoolExecutor(max_workers=n) as ex:
        list(ex.map(one, calls))
    stop.set()
    th.join(5)
    g1 = gauges(loop.API)
    ok = [s for s in samples if "error" not in s]
    waiting = [s.get("num_requests_waiting", 0.0) for s in ok]
    cache = [s.get("kv_cache_usage_perc", s.get("gpu_cache_usage_perc", 0.0)) for s in ok]
    d = lambda name: round(g1.get(name, 0.0) - g0.get(name, 0.0), 3)
    server = {"samples": len(samples), "samples_failed": len(samples) - len(ok), "running_max": max((s.get("num_requests_running", 0.0) for s in ok), default=None),
              "waiting_max": max(waiting, default=None), "seconds_with_a_request_waiting": sum(1 for w in waiting if w > 0),
              "cache_use_max": max(cache, default=None), "preemptions": d("num_preemptions_total"),
              "queue_seconds_sum": d("request_queue_time_seconds_sum"), "queue_requests": d("request_queue_time_seconds_count"),
              "prompt_tokens": d("prompt_tokens_total"), "prompt_tokens_cached": d("prompt_tokens_cached_total"), "generation_tokens": d("generation_tokens_total")}
    result = {"model": served, "at_once": n, "copies": copies, "started": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t_round)),
              "round_seconds": round(time.time() - t_round, 1), "calls": [rows[k] for k, *_ in calls], "server": server, "gauges_each_second": samples}
    res_path.write_text(json.dumps(result, indent=1) + "\n")
    print(f"round of {n} at once: {result['round_seconds']} s; server: {json.dumps(server)}", flush=True)


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4) or not all(x.isdigit() for x in sys.argv[1:2] + sys.argv[3:]):
        sys.exit(__doc__)
    main(int(sys.argv[1]), Path(sys.argv[2]).resolve(), int(sys.argv[3]) if len(sys.argv) == 4 else 1)
