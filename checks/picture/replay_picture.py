"""The replay before a session with the pictures (the operator, 2026-12-11: "Picture: replay first."). Stored requests of s078 are sent again
as recorded ("same": what a fresh answer changes by chance) and with the picture blocks put in exactly where the switch-on code puts them
("picture"), each twice. Read-only on the session: COPY is a copy of its folder (prepared without the calls' reasoning and drafts and without
the ledger's draft records); the pictures are read from the copied run folders (stored.py; r003, r012, r013 have no probe.csv: "longest queue:
not recorded").
  researcher  turns 2, 5 and 12 (calls.jsonl, agent researcher, step reply): its instructions as recorded, the answer format built by the
              harness the session ran with (built_format.py, --format; s078: 5b0ddd9, whose instructions are the recorded ones), model,
              temperature, max_tokens and thinking budget as recorded, to the local model server (loop.post_stream), as checks/replay_cut did.
              The blocks go in by stored.evidence_swap (render's own functions). Waits while a session runs.
  supervisor  the ruling on H9 (agent supervisor, step ruling): as replay_meanings does it (loop.ask_remote, loop.SUP and loop.REMOTE as the
              session had them; the instructions as recorded, the ruling's format of the session's harness); the blocks of the simulations its rules name put in the list THE SIMULATIONS THIS
              TEST'S RULES NAME by _measured(..., pictures=True). The key comes from the operator's shell: bash -ic 'python3 -I ...'.
Kept: each answer (never the text written before it: a call's reasoning is dropped unread) and its deciding fields, in OUT/answers.jsonl and
OUT/results.json. --analyze prints the agreement of the deciding fields and the answers' references to what only the picture shows.
Usage: replay_picture.py OUT_DIR COPY --who researcher|supervisor --format FORMAT.json [--dry] | replay_picture.py OUT_DIR COPY --analyze"""
import json, os, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ARGS, sys.argv = sys.argv[1:], [sys.argv[0]]
import stored  # noqa: E402
HARNESS = HERE.parents[1] / "harness"
loop = stored.load(HARNESS)
OUT, COPY = Path(ARGS[0]), Path(ARGS[1])
OUT.mkdir(parents=True, exist_ok=True)
WHO = ARGS[ARGS.index("--who") + 1] if "--who" in ARGS else None
DRY, ANALYZE = "--dry" in ARGS, "--analyze" in ARGS
TURNS, RULING, REPEAT, CONC = (2, 5, 12), "H9", 2, 6
meta, L = stored.session(loop, COPY)
calls = [json.loads(l) for l in (COPY / "calls.jsonl").read_text().splitlines() if l.strip()]
step = lambda c: (c.get("step") or {}).get("step") if isinstance(c.get("step"), dict) else c.get("step")


def runs_key(runs):
    """the settings of each simulation asked; a number the same whether written 1000 or 1000.0"""
    num = lambda v: float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v
    return sorted(json.dumps({k: num(v) for k, v in (r.get("params") or {}).items()}, sort_keys=True) for r in (runs or []) if isinstance(r, dict))


def reply_key(a):
    """the deciding fields of a reply: the move, the tests, the simulations asked, the tools asked, the hypotheses given up, the recommendation"""
    if not isinstance(a, dict):
        return None
    ex = a.get("experiment") if isinstance(a.get("experiment"), dict) else {}
    rep = a.get("report") if isinstance(a.get("report"), dict) else None
    return {"move": "report" if rep else "experiment" if ex else "tools" if a.get("requests") else "other",
            "tests": sorted(map(str, ex.get("tests") or [])), "simulations": runs_key(ex.get("runs")),
            "tools": sorted(f"{q.get('tool')}({(q.get('args') or {}).get('run_id', '')})" for q in a.get("requests") or [] if isinstance(q, dict)),
            "drop": sorted(str(d.get("for") or d.get("id") if isinstance(d, dict) else d) for d in a.get("drop") or []),
            "recommendation": json.dumps(rep.get("recommendation"), sort_keys=True) if rep else None}


RULING_KEYS = ("honest", "consistent", "correct", "fits_tested", "fits_competitor", "result")
def ruling_key(a):
    return {k: a.get(k) for k in RULING_KEYS} if isinstance(a, dict) else None


# what only the picture shows, as an answer could name it
PICTURE_WORDS = {"drops before measuring": r"(dropp\w*|drops?)\b[^.\"]{0,60}\bbefore\b[^.\"]{0,30}(measur|100 ?ms|the start)|before (the start of )?measuring[^.\"]{0,60}(drop|lost)",
                 "a flow's share or gap": r"(?-i:\bf\d{1,2}\b)|\bflows? \d{1,2}\b|\bflow f\d",   # the picture's f0..f15; F1, F6 are findings
                 "a queue at a kind of port": r"leaf[ -]to[ -]spine|spine[ -]to[ -]leaf|leaf[ -]to[ -]server|longest queue",
                 "a share in a 25 ms step": r"\b25[ -]?ms\b|first 25|\bstep\b[^.\"]{0,40}\b(0\.\d\d)|every 25",
                 "the picture itself": r"\bpicture\b"}


def refs(text):
    return {k: len(re.findall(p, text or "", flags=re.I)) for k, p in PICTURE_WORDS.items()}


def snippets(text):
    """where an answer names what only the picture shows (the answer's own words, a few around each)"""
    out = []
    for k, p in PICTURE_WORDS.items():
        for m in re.finditer(p, text or "", flags=re.I):
            out.append(f"{k}: ...{(text[max(0, m.start() - 70):m.end() + 50]).replace(chr(10), ' ')}...")
    return out


def session_running():
    """a loop.py of this user is running (checks/replay_cut's test)"""
    me = os.getuid()
    for p in Path("/proc").iterdir():
        try:
            if not p.name.isdigit() or p.stat().st_uid != me:
                continue
            args = (p / "cmdline").read_bytes().split(b"\0")
            if any(x.endswith(b"loop.py") for x in args[1:3]):
                return True
        except OSError:
            continue
    return False


lock, done = threading.Lock(), []
def keep(res, answer):
    with lock:
        done.append(res)
        old = json.loads((OUT / "results.json").read_text()) if (OUT / "results.json").is_file() else []
        (OUT / "results.json").write_text(json.dumps(old + [res], indent=1) + "\n")
        with (OUT / "answers.jsonl").open("a") as f:
            f.write(json.dumps({k: res[k] for k in ("who", "n", "turn", "cond", "rep")} | {"answer": answer}) + "\n")
        print(f"{res.get('at', '')} {res['who']} n{res['n']} {res['cond']:<7} #{res['rep']} {res.get('finish')} {res.get('seconds')} s{' ERROR ' + res['error'] if 'error' in res else ''}", flush=True)


def researcher_jobs():
    built = json.loads(Path(ARGS[ARGS.index("--format") + 1]).read_text())   # built_format.py, with the harness the session ran with
    if not built["system_same"]:
        raise SystemExit("the answer format was built by a harness whose instructions are not the recorded ones")
    schema = built["schema"]
    jobs = []
    for c in calls:
        if c.get("agent") != "researcher" or step(c) != "reply" or c["turn"] not in TURNS:
            continue
        pic, n = stored.evidence_swap(loop, L, c["user"])
        orig = reply_key(json.loads(c["answer"]))
        base = {"who": "researcher", "n": c["n"], "turn": c["turn"], "model": c["model"], "temperature": c["temperature"], "max_tokens": c["max_tokens"],
                "limit": c.get("thinking_limit") or c["max_tokens"] // 2, "system": c["system"], "schema": schema, "orig": orig, "orig_refs": refs(c["answer"])}
        print(f"turn {c['turn']} (n{c['n']}): request {len(c['user']):,} characters, with the pictures {len(pic):,} (+{len(pic) - len(c['user']):,}; {n} evidence records); "
              f"thinking {base['limit']:,}, most tokens {c['max_tokens']:,}, temperature {c['temperature']}, model {c['model']}", flush=True)
        for rep in range(1, REPEAT + 1):
            jobs.append({**base, "cond": "same", "rep": rep, "user": c["user"]})
            jobs.append({**base, "cond": "picture", "rep": rep, "user": pic})
    return jobs


def run_researcher(j):
    while session_running():
        time.sleep(30)
    loop.QUIET.on = True
    body = {"model": j["model"], "messages": [{"role": "system", "content": j["system"]}, {"role": "user", "content": j["user"]}], "temperature": j["temperature"],
            "max_tokens": j["max_tokens"], "response_format": {"type": "json_schema", "json_schema": {"name": "turn", "schema": j["schema"]}}, "thinking_token_budget": j["limit"]}
    res = {k: j[k] for k in ("who", "n", "turn", "cond", "rep", "orig", "orig_refs")}
    t0, content = time.time(), ""
    try:
        r = loop.post_stream(loop.API + "/chat/completions", body, 3600)
        ch, u = r["choices"][0], r.get("usage") or {}
        content = ch["message"].get("content") or ""   # the answer only: the reasoning is not read
        try:
            a = json.loads(content)
        except ValueError:
            a = None
        res |= {"key": reply_key(a), "parsed": a is not None, "refs": refs(content), "finish": ch.get("finish_reason"), "prompt_tokens": u.get("prompt_tokens"),
                "reasoning_tokens": (u.get("completion_tokens_details") or {}).get("reasoning_tokens"), "seconds": round(time.time() - t0, 1), "at": time.strftime("%H:%M:%S")}
    except Exception as e:
        res |= {"error": f"{type(e).__name__}: {e}"[:300], "seconds": round(time.time() - t0, 1)}
    keep(res, content)


def ruling_pictured(c):
    """the recorded ruling request with the pictures of the simulations its rules name, as rule_on puts them; (request, experiment, names)"""
    v = next(r for r in L if r["type"] == "verdict" and r.get("by") == "supervisor" and r["body"].get("for") == RULING and r["turn"] == c["turn"] and not r["body"].get("after"))
    pre, xid = L[:L.index(v)], v["body"]["experiment"]
    named = sorted({l for r in pre if r["type"] == "check" and r["body"]["experiment"] == xid and r["body"]["for"] == RULING for l in re.findall(r"@([A-Za-z0-9_]+)", r["body"]["decision_rule"])})
    head = "THE SIMULATIONS THIS TEST'S RULES NAME, as measured:\n"
    loop.PICTURE["on"] = False
    off = head + loop._measured(pre, xid, named) + "\n\n"
    loop.PICTURE["on"] = True
    on = head + loop._measured(pre, xid, named, pictures=True) + "\n\n"
    loop.PICTURE["on"] = False
    if c["user"].count(off) != 1:
        raise SystemExit(f"n{c['n']}: the list of the named simulations stands {c['user'].count(off)} times in the recorded request")
    return c["user"].replace(off, on), xid, named


def supervisor_jobs():
    sup = meta["flags"]["supervisor"]
    loop.SUP.update(model=sup["model"], server=sup.get("server_id", "openrouter"), providers=sup.get("providers", "any"), takes_temperature=True)
    loop.REMOTE[sup["model"]] = loop.OPENROUTER
    jobs = []
    for c in calls:
        if c.get("agent") != "supervisor" or step(c) != "ruling" or (c.get("step") or {}).get("about") != RULING:
            continue
        pic, xid, named = ruling_pictured(c)
        a0 = json.loads(c["answer"])
        schema = json.loads(Path(ARGS[ARGS.index("--format") + 1]).read_text())["ruling"]   # built_format.py: the ruling's format of the session's harness
        if set(a0) - {"findings_cut"} != set(schema["properties"]):
            raise SystemExit(f"n{c['n']}: the recorded answer's fields are not the ruling's format")
        print(f"the ruling on {RULING} (n{c['n']}, turn {c['turn']}, {xid}, its rules name {', '.join(named)}): request {len(c['user']):,} characters, with the pictures {len(pic):,} (+{len(pic) - len(c['user']):,})", flush=True)
        base = {"who": "supervisor", "n": c["n"], "turn": c["turn"], "model": c["model"], "system": c["system"], "schema": schema, "max_tokens": c["max_tokens"], "temperature": c["temperature"],
                "orig": ruling_key(a0), "orig_refs": refs(c["answer"])}
        for rep in range(1, REPEAT + 1):
            jobs.append({**base, "cond": "same", "rep": rep, "user": c["user"]})
            jobs.append({**base, "cond": "picture", "rep": rep, "user": pic})
    return jobs


def run_supervisor(j):
    loop.QUIET.on = True
    res = {k: j[k] for k in ("who", "n", "turn", "cond", "rep", "orig", "orig_refs")}
    t0, content = time.time(), ""
    try:
        loop.SUPERVISOR = j["system"]   # the instructions as recorded (ask_remote tells the supervisor by them)
        content, _draft, finish, usage = loop.ask_remote(j["model"], j["system"], j["user"], j["schema"], True, j["temperature"], j["max_tokens"])
        _draft = None   # the text written before the answer is not kept
        try:
            a = json.loads(content)
        except ValueError:
            a = None
        res |= {"key": ruling_key(a), "parsed": a is not None, "refs": refs(content), "finish": finish, "provider": usage.get("provider"), "seconds": round(time.time() - t0, 1), "at": time.strftime("%H:%M:%S")}
    except Exception as e:
        res |= {"error": f"{type(e).__name__}: {e}"[:300], "seconds": round(time.time() - t0, 1)}
    keep(res, content)


def analyze():
    """from the answers kept (OUT/answers.jsonl) and the recorded ones (the copy's calls.jsonl): the deciding fields and the references, worked
    out again each time (so a better reading of them needs no new calls)"""
    rec = {c["n"]: c["answer"] for c in calls}
    rs = []
    for l in (OUT / "answers.jsonl").read_text().splitlines():
        r = json.loads(l)
        kf = reply_key if r["who"] == "researcher" else ruling_key
        try:
            a = json.loads(r["answer"])
        except ValueError:
            a = None
        if a is None:
            print(f"  n{r['n']} {r['cond']} #{r['rep']}: not an answer in the format")
            continue
        rs.append({**r, "key": kf(a), "refs": refs(r["answer"]), "orig": kf(json.loads(rec[r["n"]])), "orig_refs": refs(rec[r["n"]])})
    for who in ("researcher", "supervisor"):
        mine = [r for r in rs if r["who"] == who]
        if not mine:
            continue
        print(f"== {who}: {len(mine)} answers read")
        for r in sorted(mine, key=lambda r: (r["n"], r["cond"], r["rep"])):
            for s in snippets(r["answer"]):
                print(f"  n{r['n']} {r['cond']} #{r['rep']} names {s}")
        for n in sorted({r["n"] for r in mine}):
            for s in snippets(rec[n]):
                print(f"  n{n} session names {s}")
        # numbers: those that stand only in the pictures (not anywhere in the request as recorded), found in an answer; in a "same" answer
        # such a number is there by chance (the control)
        nums = lambda s: set(re.findall(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.])", s or ""))
        for n in sorted({r["n"] for r in mine}):
            c = next(c for c in calls if c["n"] == n)
            pic = stored.evidence_swap(loop, L, c["user"])[0] if who == "researcher" else ruling_pictured(c)[0]
            only = nums(pic) - nums(c["user"])
            for r in sorted((r for r in mine if r["n"] == n), key=lambda r: (r["cond"], r["rep"])):
                r["only_nums"] = sorted(nums(r["answer"]) & only)
                print(f"  n{n} {r['cond']} #{r['rep']}: numbers found only in the pictures ({len(only)} such): {', '.join(r['only_nums']) or 'none'}")
            print(f"  n{n} session (recorded): {', '.join(sorted(nums(rec[n]) & only)) or 'none'}")
        pairs = {"session vs same": [], "session vs picture": [], "same vs same": [], "picture vs picture": [], "same vs picture": []}
        fields = {}
        for n in sorted({r["n"] for r in mine}):
            g = [r for r in mine if r["n"] == n]
            S, Pc = [r["key"] for r in g if r["cond"] == "same"], [r["key"] for r in g if r["cond"] == "picture"]
            o = g[0]["orig"]
            pairs["session vs same"] += [(o, x) for x in S]
            pairs["session vs picture"] += [(o, x) for x in Pc]
            pairs["same vs same"] += [(S[i], S[j]) for i in range(len(S)) for j in range(i + 1, len(S))]
            pairs["picture vs picture"] += [(Pc[i], Pc[j]) for i in range(len(Pc)) for j in range(i + 1, len(Pc))]
            pairs["same vs picture"] += [(x, y) for x in S for y in Pc]
            for r in g:
                print(f"  n{n} turn {r['turn']} {r['cond']:<7} #{r['rep']}: {json.dumps(r['key'])[:400]}  refs {({k: v for k, v in r['refs'].items() if v})}")
            print(f"  n{n} turn {g[0]['turn']} session        : {json.dumps(o)[:400]}  refs {({k: v for k, v in g[0]['orig_refs'].items() if v})}")
        for name, ps in pairs.items():
            if not ps:
                continue
            ks = list(ps[0][0])
            same_f = sum(a[k] == b[k] for a, b in ps for k in ks)
            whole = sum(a == b for a, b in ps)
            print(f"  {name}: {whole} of {len(ps)} pairs the same in every deciding field; fields the same {same_f} of {len(ps) * len(ks)}; by field: "
                  + ", ".join(f"{k} {sum(a[k] == b[k] for a, b in ps)}/{len(ps)}" for k in ks))
        for cond in ("same", "picture"):
            c = [r for r in mine if r["cond"] == cond]
            hit = [r for r in c if any(r["refs"].values())]
            print(f"  {cond}: {len(hit)} of {len(c)} answers have a word of what only the picture shows; in all: "
                  + ", ".join(f"{k} {sum(r['refs'][k] for r in c)}" for k in PICTURE_WORDS))


if ANALYZE:
    analyze()
    sys.exit(0)
jobs = researcher_jobs() if WHO == "researcher" else supervisor_jobs() if WHO == "supervisor" else sys.exit("--who researcher or supervisor")
print(f"{len(jobs)} calls", flush=True)
if DRY:
    sys.exit(0)
if WHO == "researcher":
    if session_running():
        print("a session is running: waiting until it ends", flush=True)
    jobs.sort(key=lambda j: (-j["turn"], j["rep"], j["cond"]))   # the long requests first
with ThreadPoolExecutor(CONC) as pool:
    list(pool.map(run_researcher if WHO == "researcher" else run_supervisor, jobs))
print("all done", time.strftime("%H:%M:%S"), flush=True)
