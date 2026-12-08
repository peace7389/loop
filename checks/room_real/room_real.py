"""The gentle end on the real model server (2026-12-08, with the change "the room told, and no abrupt end"): requests of s078's local researcher whose
thinking reached its limit (replies at 16,000 tokens, repairs and restatements at 6,000) are sent again as the harness now sends them: through
loop.ask() of the harness given, each request ending with its room (loop.room_text), the thinking ended by the harness at its limit and the answer
asked for in a second request. Kept per request: where the thinking was ended, whether the answer is in the answer format, why it stopped, seconds.
Waits while a session runs. No text is printed (what the model wrote is kept in OUT_DIR/texts.jsonl).
Usage: python3 room_real.py HARNESS_DIR OUT_DIR [N_REPLY N_REPAIR N_RESTATE]"""
import json, os, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
H, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
N = dict(zip(("reply", "repair", "restate"), [int(x) for x in sys.argv[3:6]] or [3, 3, 2]))
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(H))
import loop, tools, rdma, network
import requests
SID = "s078"
REAL = Path.home() / "project"


def built(sid):
    """the researcher's instructions and answer formats of a session (arm supervised, competitors), as loop.main builds them (checks/replay_cut)"""
    meta = json.loads((REAL / "sessions" / sid / "session.json").read_text())
    brief = {**tools.load_brief(meta["brief"]), **tools.MANIFEST}
    if tools.is_rdma(brief):
        brief["outputs"] = rdma.outputs(brief); brief["tools"] = rdma.tools_told(brief["tools"])
    elif brief.get("topology"):
        brief["outputs"] = network.outputs(brief["topology"]); brief["tools"] = network.tools_told(brief["tools"])
    loop.COMP["on"] = True
    schema = loop.answer_format(json.loads((H / "schema.json").read_text()), brief)
    schema, system = loop.built_texts(schema, (H / "prompt.txt").read_text(), brief, "supervised", True, False)
    RV = "competes_with"
    repair = {"type": "object", "additionalProperties": False, "required": ["decision_rule", RV, "rival_predicts", "runs"], "properties": {
        "decision_rule": {"type": "string"}, RV: {"type": "string", "pattern": "^Y[0-9]+$", "description": "the id of an existing live guess the rule competes with (not the hypothesis's own)"},
        "rival_predicts": {"type": "string", "enum": ["held", "failed"]},
        "runs": {"type": "array", "items": schema["properties"]["experiment"]["anyOf"][0]["properties"]["runs"]["items"], "description": "only if the simulations must change; empty keeps them"}}}
    return {"reply": schema, "restate": schema["properties"]["whys"]["items"], "repair": repair}


def session_running():
    for p in Path("/proc").iterdir():
        try:
            if p.name.isdigit() and p.stat().st_uid == os.getuid() and any(x.endswith(b"loop.py") for x in (p / "cmdline").read_bytes().split(b"\0")[1:3]):
                return True
        except OSError:
            continue
    return False


schemas, jobs = built(SID), []
for line in open(REAL / "sessions" / SID / "calls.jsonl"):
    r = json.loads(line)
    kind = r["step"]["step"] if isinstance(r.get("step"), dict) else str(r.get("step"))
    rt = ((r.get("usage") or {}).get("completion_tokens_details") or {}).get("reasoning_tokens") or 0
    if r.get("agent") == "researcher" and kind in N and rt >= (r.get("thinking_limit") or r["max_tokens"] // 2) - 1 and sum(j["kind"] == kind for j in jobs) < N[kind]:
        jobs.append({"n": r["n"], "kind": kind, "model": r["model"], "system": r["system"], "user": r["user"], "temperature": r["temperature"], "max_tokens": r["max_tokens"], "schema": schemas[kind]})
loop.LOCAL["model"] = requests.get(loop.API + "/models", timeout=10).json()["data"][0]["id"]
print(f"{len(jobs)} requests of {SID}: " + ", ".join(f"{k} {sum(j['kind'] == k for j in jobs)}" for k in N), flush=True)
lock, done = threading.Lock(), []


def run(j):
    while session_running():
        time.sleep(30)
    loop.QUIET.on = True
    user = j["user"] + loop.room_text(j["model"], j["system"], True, j["max_tokens"])   # as loop.called sends it
    t0 = time.time()
    try:
        c, reasoning, finish, u = loop.ask(j["model"], j["system"], user, j["schema"], True, j["temperature"], j["max_tokens"])
        try:
            a = json.loads(c)
            ok = isinstance(a, dict) and all(k in a for k in j["schema"].get("required", []))
        except ValueError:
            ok = False
        res = {"n": j["n"], "kind": j["kind"], "limit": u.get("draft_limit"), "ended_at": u.get("draft_ended_at"), "ended_with": u.get("ended_with"),
               "answer_tokens": (u.get("answer_usage") or {}).get("completion_tokens"), "finish": finish, "in_format": ok, "seconds": round(time.time() - t0, 1)}
        text = {"n": j["n"], "user_end": user[-400:], "reasoning": reasoning, "answer": c}
    except Exception as e:
        res, text = {"n": j["n"], "kind": j["kind"], "error": f"{type(e).__name__}: {e}"[:300], "seconds": round(time.time() - t0, 1)}, None
    with lock:
        done.append(res)
        (OUT / "results.json").write_text(json.dumps(done, indent=1) + "\n")
        if text:
            with (OUT / "texts.jsonl").open("a") as f:
                f.write(json.dumps(text) + "\n")
        print(f"{len(done)}/{len(jobs)} n{res['n']} {res['kind']:<7} " + (f"ERROR {res['error']}" if "error" in res else
              f"thinking {'ended at ' + format(res['ended_at'], ',') if res['ended_at'] else 'stopped by itself'} (limit {res['limit']:,}), answer {res['answer_tokens']} tokens, "
              f"{res['finish']}, in the answer format: {res['in_format']}") + f", {res['seconds']} s", flush=True)
    return res


with ThreadPoolExecutor(len(jobs)) as pool:
    list(pool.map(run, jobs))
ok = [r for r in done if r.get("in_format") and r.get("finish") == "stop"]
print(f"RESULT: {len(ok)} of {len(done)} answers in the answer format; thinking ended by the harness in {sum(1 for r in done if r.get('ended_at'))}", flush=True)
