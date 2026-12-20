"""What the close-part change of 2026-12-20 would have done to the 13 closes of s118-s128 (the operator: "build your proposal on a branch (the look
also says whether the part explains the whole finding), and show what it would have done to the 13 closes so far").

Each close came from one look of the supervisor (calls.jsonl, step test_look). Its stored request is sent again to the model server, twice:
  old: the request exactly as stored, with the answer format it had (control: does the model, asked the same, still name the same finding?)
  new: the same request with this branch's question (CLOSE_PART_ASK) and answer format (close_part_schema: whole_finding after finding)
as the harness sends a look (this tree's ask: draft on, temperature 0, 9,000 tokens, the supervisor's thinking room). Only the answer is kept;
the model's reasoning is neither kept nor shown. The stored request is changed only in those two places, each found exactly once; its room (YOUR ROOM, as called added it) is kept.
The harness would close the finding when the answer says "only a part of the idea", names that finding and (new) says whole_finding yes.
    python3 -I replay_13.py SCRATCH [OUT.json]      (AT_ONCE: requests at once, default 2: the model server is serving a session; DRY=1: build only)"""
import json, os, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "after_s088"))
from common import setup, REAL  # noqa: E402

SCR = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else HERE / "replay_13.json"
AT_ONCE = int(os.environ.get("AT_ONCE", "2"))
loop, tools, rdma = setup(str(SCR / "home"))
OLD_ASK = ("One more question, as the test held: if this result decides only a part of the idea, does that part explain the measured result one "
           "of these findings names? If so, give that finding in finding (the harness then closes it); otherwise none.")
assert loop.CLOSE_PART_ASK != OLD_ASK


def old_schema(ids):
    """close_part_schema as it was before this branch (main): finding after part, no whole_finding."""
    p = loop.TEST_LOOK_SCHEMA["properties"]
    return {**loop.TEST_LOOK_SCHEMA, "required": ["decides", "part", "finding", "because"], "properties": {"decides": p["decides"], "part": p["part"],
            "finding": {"type": "string", "enum": list(ids) + ["none"], "description": "only a part of the idea: the finding above whose measured result that part explains; otherwise none"},
            "because": p["because"]}}


def closes():
    """The 13: (session, decision, finding, ruling, look, the stored look's answer, the stored call)."""
    out = []
    for sid in "s118 s119 s120 s121 s122 s123 s124 s125 s126 s127 s128".split():
        led = [r for r in map(json.loads, open(REAL / "sessions" / sid / "ledger.jsonl")) if r.get("type") != "draft"]
        by = {r["id"]: r for r in led}
        calls = [json.loads(l) for l in open(REAL / "sessions" / sid / "calls.jsonl")]
        for r in led:
            b = r.get("body") or {}
            if r["type"] == "decision" and b.get("action") == "close" and r.get("by") == "harness":
                vid, gid = b["refs"][:2]
                c = [x for x in calls if x["agent"] == "supervisor" and x["step"]["step"] == "test_look" and x["step"].get("about") == vid]
                assert len(c) == 1, (sid, vid, len(c))
                c = c[0]
                out.append({"sid": sid, "close": r["id"], "finding": b["for"], "ruling": vid, "look": gid, "stored": {k: by[gid]["body"].get(k) for k in ("decides", "finding", "part")},
                            "model": c["model"], "system": c["system"], "user": c["user"]})
    return out


def requests_for(x):
    """(old user, old schema), (new user, new schema) for one stored look."""
    u = x["user"]
    ids = re.findall(r"^  \[(F\d+)\] ", u.split(loop.CLOSE_PART_HEAD, 1)[1], flags=re.M)
    so, sn = old_schema(ids), loop.close_part_schema(ids)
    fo, fn = loop.SUP_FIELDS(so), loop.SUP_FIELDS(sn)
    i = u.find(fo)   # the stored request: the look's request, its answer format (SUP_FIELDS), then its room (called adds it: YOUR ROOM ...)
    assert u.count(OLD_ASK) == 1 and u.count(fo) == 1 and u[i + len(fo):].startswith("\n\nYOUR ROOM:") and u.find(OLD_ASK) < i, (x["sid"], x["look"])
    new = u[:i].replace(OLD_ASK, loop.CLOSE_PART_ASK) + fn + u[i + len(fo):]
    return (u, so), (new, sn)


def ask(x, which, user, schema):
    loop.QUIET.on = True   # no live_call.json
    t0 = time.time()
    try:
        content, _draft, finish, usage = loop.ASK0(x["model"], x["system"], user, schema, True, 0, loop.TEST_LOOK_TOKENS)
        del _draft   # the reasoning is not kept
        d = json.loads(content)
        ans = {k: d.get(k) for k in ("decides", "part", "finding", "whole_finding", "because")}
        err = None
    except Exception as e:
        ans, finish, usage, err = {}, None, {}, f"{type(e).__name__}: {str(e)[:200]}"
    dec = loop.DECIDES.get(str(ans.get("decides") or "").strip().lower())
    m = re.match(r"\s*(F\d+)\b", str(ans.get("finding") or ""))
    would = bool(dec == "part" and m and m.group(1) == x["finding"] and (which == "old" or str(ans.get("whole_finding")).lower() == "yes"))
    return {"which": which, "answer": ans, "decides": dec, "would_close": would, "finish": finish, "seconds": round(time.time() - t0, 1),
            "completion_tokens": (usage or {}).get("completion_tokens"), "error": err}


def main():
    loop.LOCAL["model"] = None
    X = closes()
    assert len(X) == 13, len(X)
    loop.LOCAL["model"] = X[0]["model"]
    jobs = []
    for x in X:
        (uo, so), (un, sn) = requests_for(x)
        jobs += [(x, "new", un, sn), (x, "old", uo, so)]
    if os.environ.get("DRY"):   # the requests only: each built, nothing sent
        for x, which, u, s in jobs:
            print(x["sid"], x["close"], which, len(u), list(s["properties"]), s["properties"]["finding"]["enum"])
        return
    print(f"{time.strftime('%H:%M:%S')} {len(jobs)} requests, {AT_ONCE} at once", flush=True)
    res = {}
    lock = threading.Lock()

    def run(j):
        x, which, u, s = j
        r = ask(x, which, u, s)
        with lock:
            res[(x["sid"], x["close"], which)] = r
            print(f"{time.strftime('%H:%M:%S')} {x['sid']} {x['close']} ({x['finding']}) {which}: decides {r['decides']}, finding {r['answer'].get('finding')}, "
                  f"whole_finding {r['answer'].get('whole_finding')}, would close: {r['would_close']} ({r['seconds']} s){' ERROR ' + r['error'] if r['error'] else ''}", flush=True)
    with ThreadPoolExecutor(AT_ONCE) as ex:
        list(ex.map(run, jobs))
    rows = []
    for x in X:
        rows.append({k: x[k] for k in ("sid", "close", "finding", "ruling", "look", "stored")} | {w: res[(x["sid"], x["close"], w)] for w in ("old", "new")})
    OUT.write_text(json.dumps({"made": time.strftime("%Y-%m-%d %H:%M"), "model": X[0]["model"], "rows": rows}, indent=1, ensure_ascii=False) + "\n")
    print("\n| session | finding closed | old request: still closes | new request: decides / finding / whole_finding | new: closes |")
    print("|---|---|---|---|---|")
    for r in rows:
        o, n = r["old"], r["new"]
        print(f"| {r['sid']} | {r['finding']} | {'yes' if o['would_close'] else 'no'} ({o['decides']}, {o['answer'].get('finding')}) | "
              f"{n['decides']} / {n['answer'].get('finding')} / {n['answer'].get('whole_finding')} | {'yes' if n['would_close'] else 'NO'} |")
    print(f"\nold request still closes: {sum(r['old']['would_close'] for r in rows)} of 13; new request closes: {sum(r['new']['would_close'] for r in rows)} of 13")


main()
