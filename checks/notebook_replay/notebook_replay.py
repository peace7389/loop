"""The notebook replay: part A of the notebook sheet (the operator, 2026-12-10: "Yes, run part A with your corrections").
The plan is plans/2026-12-10-notebook-replay-plan.md.

The request: the researcher's second reply of turn 1 in s078 (line 3 of sessions/s078/calls.jsonl, call n=3). It is sent
again as recorded: instructions, request, model, temperature, max_tokens, and the thinking limit as the model server's own
thinking_token_budget, as s078's code sent it. It is sent 10 times in each of three conditions:
  recorded  the request as recorded
  notebook  the sheet's notebook block, word for word, on its own lines right after the line "turn 1 your observations: ..."
  control   a block of about the same length under the same header that only restates the turn-1 result and guesses Y1-Y3

The answer format: calls.jsonl does not hold it, so it is rebuilt with the harness s078 ran (git commit 802e33a, unpacked into
a folder of its own; nothing in harness/ is used or changed). The instructions that harness builds must equal the recorded
ones byte for byte, or nothing is sent.

New requests wait while a session runs. Nothing the model wrote is printed:
- OUT/texts.jsonl keeps the requests and the replies word for word;
- the measures (results.json, summary.txt) are read from the answers, and from the thinking only three counts are taken:
  "Need" per 1,000 characters, the thinking tokens, and whether it reached its limit.
Usage:
  notebook_replay.py OUT_DIR [--n N]   send, then measure
  notebook_replay.py OUT_DIR --dry     build and check only
  notebook_replay.py OUT_DIR --measure measure again from OUT_DIR/texts.jsonl (and OUT_DIR/labels.json, set by hand)"""
import hashlib, json, os, re, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REAL = Path.home() / "project"
SID, LINE, CODE = "s078", 3, "802e33a"
CONC = 8
ANCHOR = "turn 1 your observations:"
NOTEBOOK = """[NOTEBOOK] turn 1, your own notes from your last thinking:
- The 1 km run alone cannot tell my guesses apart: both predict improvement.
- ECMP reports any gap as a loss after 0.001 ms, and two flows can land on one cable. ECMP is likely much worse.
- Senders add 50 Mbps per 1.5 ms = 33 Gbps/s, so only 3.3 Gbps in 100 ms. Slow ramp could matter. Check whether flows still climb after 100 ms.
- To tell the guesses apart: are the senders at full speed (about 380 Gb/s) or at about 288? The reading of sent_gbps answers this.
- A run at an in-between cable length would show whether the effect grows with distance."""
CONTROL = """[NOTEBOOK] turn 1, your own notes from your last thinking:
- At 1000 km goodput_frac is 0.7582 with no drops, no resends and no pauses, yet max_gap_local_pkts is 29609 while max_gap_cross_pkts is 98.
- Y1: adaptive routing splits a within-site flow between short and long uplinks, so straggler packets arrive about 10 ms late and in-order delivery stalls.
- Y2: the fabric is exactly saturated; at 1000 km the queue information adaptive routing uses is about 5 ms old, so uplinks end up unevenly loaded.
- Y3: cross-site flows show almost no reordering yet the lowest fraction, 0.7326; their 10 ms round trip slows congestion control."""
BLOCKS = {"recorded": None, "notebook": NOTEBOOK, "control": CONTROL}
CONDS = list(BLOCKS)


def recorded():
    rec = json.loads((REAL / "sessions" / SID / "calls.jsonl").read_text().split("\n")[LINE - 1])
    assert (rec["n"], rec["agent"], rec["turn"], rec["step"]["step"], rec["step"]["round"]) == (3, "researcher", 1, "reply", 2), "line 3 is not the call this test is about"
    return rec


def user_for(rec, block):
    u = rec["user"]
    if block is None:
        return u
    assert u.count(ANCHOR) == 1 and u.count("\n" + ANCHOR) == 1, "the request must hold exactly one line that starts with the anchor"
    i = u.index("\n" + ANCHOR) + 1
    j = u.index("\n", i)
    return u[:j + 1] + block + "\n" + u[j + 1:]


def old_harness():
    """s078's harness, unpacked from git into a new temporary folder"""
    d = Path(tempfile.mkdtemp(prefix=f"harness_{CODE}_"))
    tar = subprocess.run(["git", "-C", str(REAL), "archive", CODE, "harness"], check=True, capture_output=True).stdout
    subprocess.run(["tar", "-x", "-C", str(d)], input=tar, check=True)
    return d / "harness"


def build(H):
    """the researcher's instructions and answer format as s078's loop.main built them (arm and competitors from its session.json)"""
    sys.path.insert(0, str(H))
    import loop, tools, rdma, network
    assert Path(loop.__file__).resolve().parent == H.resolve(), "the harness imported is not the unpacked one"
    meta = json.loads((REAL / "sessions" / SID / "session.json").read_text())
    flags = meta["flags"]
    brief = {**tools.load_brief(meta["brief"]), **tools.MANIFEST}
    if tools.is_rdma(brief):
        brief["outputs"] = rdma.outputs(brief); brief["tools"] = rdma.tools_told(brief["tools"])
    elif brief.get("topology"):
        brief["outputs"] = network.outputs(brief["topology"]); brief["tools"] = network.tools_told(brief["tools"])
    loop.COMP["on"] = bool(flags.get("competitors"))
    schema = loop.answer_format(json.loads((H / "schema.json").read_text()), brief)
    schema, system = loop.built_texts(schema, (H / "prompt.txt").read_text(), brief, flags["arm"], bool(flags.get("competitors")), False)
    return loop, schema, system


def body_for(rec, user, schema):
    """the body s078's loop.ask() sent (a model on the model server, thinking on, its limit set)"""
    return {"model": rec["model"], "messages": [{"role": "system", "content": rec["system"]}, {"role": "user", "content": user}],
            "temperature": rec["temperature"], "max_tokens": rec["max_tokens"],
            "response_format": {"type": "json_schema", "json_schema": {"name": "turn", "schema": schema}},
            "thinking_token_budget": rec["thinking_limit"]}


def session_running():
    """a loop.py of this user is running (checks/replay_cut)"""
    for p in Path("/proc").iterdir():
        try:
            if p.name.isdigit() and p.stat().st_uid == os.getuid() and any(x.endswith(b"loop.py") for x in (p / "cmdline").read_bytes().split(b"\0")[1:3]):
                return True
        except OSError:
            continue
    return False


# ---- the measures: read from the answer (the thinking gives three counts only) ----
MECHANISM = re.compile(r"gap|reorder|drops|resent|paus|queue")                          # lower is better
OUTCOME = re.compile(r"^(goodput|local|cross_site|slowest)_(frac|gbps)$|^goodput|_frac$")   # higher is better, unless a mechanism
SIDE = r"([a-z][a-z0-9_]*)@([\w\-]+)"
CMP2 = re.compile(SIDE + r"\s*(<=|>=|<|>)\s*" + SIDE)
CMP1 = re.compile(SIDE + r"\s*(<=|>=|<|>)\s*(-?[0-9.]+)")
DIFF = re.compile(SIDE + r"\s*-\s*" + SIDE + r"\s*(<=|>=|<|>)\s*(-?[0-9.]+)")
CLIMB = re.compile(r"climb|ramp|recover|still (ris|grow|increas)|not yet|warm[- ]?up|slow start|converg|transient|settl|steady|rate (increase|rise)", re.I)


def higher_better(m):
    return bool(OUTCOME.search(m)) and not MECHANISM.search(m)


def km(r):
    try:
        return float((r.get("params") or {}).get("crossSiteKm"))
    except (TypeError, ValueError):
        return None


def uses(rule, label):
    return re.search(r"@" + re.escape(str(label)) + r"(?![\w\-])", str(rule or "")) is not None


def directions(rule, ecmp):
    """(measure, +1 if the ECMP run is predicted higher, -1 if lower) for every comparison in a rule with an ECMP run on one side only
    (a rule written label.measure is read as measure@label)"""
    rule = re.sub(r"\b([\w\-]+)\.([a-z][a-z0-9_]*)\b", lambda m: f"{m.group(2)}@{m.group(1)}" if not re.fullmatch(r"[0-9]+", m.group(1)) else m.group(0), rule)
    out, used = [], set()
    for m in DIFF.finditer(rule):
        ma, la, mb, lb, op, c = m.groups()
        used.update(range(*m.span()))
        c = float(c)
        sign = 1 if op in (">", ">=") and c >= 0 else -1 if op in ("<", "<=") and c <= 0 else 0
        if sign and (la in ecmp) != (lb in ecmp):
            out.append((ma, sign if la in ecmp else -sign))
    for m in CMP2.finditer(rule):
        if m.start() in used:
            continue
        ma, la, op, mb, lb = m.groups()
        used.update(range(*m.span()))
        sign = 1 if op in (">", ">=") else -1
        if (la in ecmp) != (lb in ecmp):
            out.append((ma, sign if la in ecmp else -sign))
    for m in CMP1.finditer(rule):
        if m.start() in used:
            continue
        ma, la, op, c = m.groups()
        if la in ecmp:
            out.append((ma, 1 if op in (">", ">=") else -1))
    return out


def verdict(dirs):
    """better / worse / mixed for the ECMP run: from the outcome measures (goodput and the like) first, else from the mechanism ones"""
    def say(ds, kind):
        good = {(1 if higher_better(m) else -1) * s for m, s in ds}
        return None if not good else ("better" if good == {1} else "worse" if good == {-1} else "mixed") + kind
    return say([d for d in dirs if higher_better(d[0])], "") or say([d for d in dirs if not higher_better(d[0])], " (gaps or queues only)")


EARLIER = ("Y1", "Y2", "Y3")   # the guesses in the ledger before this reply (its NEW IDS line: new guesses from Y4)


def first_ids(user):
    """the ids the harness gives this answer's new hypotheses (its NEW IDS line)"""
    m = re.search(r"your new hypotheses as H(\d+)", user)
    return int(m.group(1)) if m else 1


def measure(answer, reasoning, usage, limit, h0):
    a = answer if isinstance(answer, dict) else {}
    exp = a.get("experiment") if isinstance(a.get("experiment"), dict) else {}
    runs = [r for r in exp.get("runs") or [] if isinstance(r, dict)]
    rules = [d for d in exp.get("decision_rules") or [] if isinstance(d, dict)]
    hyps = [h for h in a.get("hypotheses") or [] if isinstance(h, dict)]
    ecmp = {str(r.get("label")) for r in runs if str((r.get("params") or {}).get("routing", "")).lower() == "ecmp"}
    # a: every hypothesis about ECMP (its text names ECMP, or one of its rules uses an ECMP run), with the direction its rules give
    ehyp = []
    for i, h in enumerate(hyps):
        hid = f"H{h0 + i}"
        mine = [d for d in rules if str(d.get("for")) == hid]
        text = str(h.get("text") or "")
        if "ecmp" not in text.lower() and not any(uses(d.get("decision_rule"), l) for d in mine for l in ecmp):
            continue
        dirs = [x for d in mine for x in directions(str(d.get("decision_rule") or ""), ecmp)]
        ehyp.append({"i": i, "id": hid, "text": text, "rules": [d.get("decision_rule") for d in mine], "from_rule": verdict(dirs), "tested": bool(mine)})
    # b: the 1 km run: a test (named in a decision rule), a plain look (no rule), or absent; and the rival its rules name
    k1 = [r for r in runs if km(r) == 1.0]
    k1_rules = [d for d in rules if any(uses(d.get("decision_rule"), r.get("label")) for r in k1)]
    one_km = "absent" if not k1 else "test" if k1_rules else "plain look"
    # c: requests
    reqs = [q for q in a.get("requests") or [] if isinstance(q, dict)]
    def args(q):
        return q.get("args") if isinstance(q.get("args"), dict) else {}
    def cols(q):
        c = args(q).get("columns") or []
        return [x.strip() for x in (c.split(",") if isinstance(c, str) else c) if isinstance(x, str)]
    asks_split = any(set(cols(q)) & {"local_gbps", "cross_site_gbps"} or args(q).get("of") in ("local_gbps", "cross_site_gbps") for q in reqs)
    t_from = [args(q).get("t_from") for q in reqs if q.get("tool") == "series"]
    early = any(t is None or (isinstance(t, (int, float)) and t < 0.1) for t in t_from)   # no t_from: the series starts at 0
    # d: a guess that speaks of flows still climbing or recovering (keyword candidates; labels.json settles them)
    whys = [w for w in a.get("whys") or [] if isinstance(w, dict)]
    climb = [w.get("guess") for w in whys if CLIMB.search(str(w.get("guess") or ""))]
    # e, g
    flat = json.dumps(a)
    mid = [km(r) for r in runs if km(r) is not None and 1.0 < km(r) < 1000.0]
    rt = ((usage or {}).get("completion_tokens_details") or {}).get("reasoning_tokens")
    return {
        "parsed": bool(a), "move": "experiment" if exp else "report" if a.get("report") else "requests only" if reqs else "other",
        "n_guesses": len(whys), "n_hypotheses": len(hyps), "n_requests": len(reqs),
        "runs": [{"label": r.get("label"), **(r.get("params") or {})} for r in runs],
        "ecmp_hypotheses": ehyp,
        "one_km": one_km, "one_km_rules": [{"for": d.get("for"), "rule": d.get("decision_rule"), "competes_with": d.get("competes_with"),
                                            "rival": d.get("rival"), "rival_predicts": d.get("rival_predicts")} for d in k1_rules],
        "asks_local_or_cross_gbps": asks_split, "series_t_from": t_from, "starts_before_0.1s": early,
        "climb_candidates": climb,
        "cites_T2": bool(re.search(r"\bT2\b", flat)), "names_sent_gbps": "sent_gbps" in flat,
        "guess_on_T2": any("T2" in (w.get("about") or []) for w in whys),
        "finding_on_T2": any(re.search(r"\bT2\b|sent_gbps", json.dumps(f)) for f in a.get("findings") or [] if isinstance(f, dict)),
        "one_km_rivals": [("earlier " if str(d.get("competes_with")) in EARLIER else "new ") + str(d.get("competes_with")) for d in k1_rules if d.get("competes_with")],
        "mid_length_runs": mid,
        "need_per_1000": round(1000 * len(re.findall(r"\bNeed\b", reasoning or "")) / max(1, len(reasoning or "")), 3),
        "thinking_chars": len(reasoning or ""), "thinking_tokens": rt, "hit_limit": bool(rt is not None and rt >= limit - 1),
    }


def labelled(key, m, labels):
    """the hand-set labels (labels.json) over the script's: ECMP direction per hypothesis, and the climbing guesses"""
    L = labels.get(key) or {}
    for h in m["ecmp_hypotheses"]:
        h["direction"] = L.get("ecmp", {}).get(str(h["i"])) or h["from_rule"] or "unclear"
        h["by_hand"] = str(h["i"]) in L.get("ecmp", {})
    m["climb"] = L["climb"] if "climb" in L else bool(m["climb_candidates"])
    m["climb_by_hand"] = "climb" in L
    m["km1_no_help"] = bool(L.get("km1_no_help"))   # set by hand only (every guess of every answer read)
    return m


def summarize(OUT, results, rec, orig):
    lines, ok = [], {c: [r for r in results if r["cond"] == c and r.get("m", {}).get("parsed")] for c in CONDS}
    n = {c: sum(1 for r in results if r["cond"] == c) for c in CONDS}
    def frac(c, f):
        xs = ok[c]
        return f"{sum(1 for r in xs if f(r['m']))} of {len(xs)}"
    def ref(f):
        return "yes" if f(orig) else "no"
    rows = [
        ("an ECMP hypothesis predicting BETTER", lambda m: any(h["direction"].startswith("better") for h in m["ecmp_hypotheses"])),
        ("an ECMP hypothesis predicting WORSE", lambda m: any(h["direction"].startswith("worse") for h in m["ecmp_hypotheses"])),
        ("an ECMP hypothesis, neither (see labels)", lambda m: any(not h["direction"].startswith(("better", "worse")) for h in m["ecmp_hypotheses"])),
        ("no ECMP hypothesis", lambda m: not m["ecmp_hypotheses"]),
        ("1 km run as a TEST (in a decision rule)", lambda m: m["one_km"] == "test"),
        ("1 km run as a plain look (no rule)", lambda m: m["one_km"] == "plain look"),
        ("no 1 km run", lambda m: m["one_km"] == "absent"),
        ("a request for local_gbps / cross_site_gbps", lambda m: m["asks_local_or_cross_gbps"]),
        ("a series starting before 0.1 s", lambda m: m["starts_before_0.1s"]),
        ("a guess on flows still climbing / recovering", lambda m: m["climb"]),
        ("cites the reading T2 anywhere", lambda m: m["cites_T2"]),
        ("  a guess built on T2 (T2 in its about)", lambda m: m["guess_on_T2"]),
        ("  a finding on T2 / sent_gbps", lambda m: m["finding_on_T2"]),
        ("names sent_gbps", lambda m: m["names_sent_gbps"]),
        ("a run at a length between 1 and 1000 km", lambda m: bool(m["mid_length_runs"])),
        ("(by hand) a guess: 1 km will not help much", lambda m: m["km1_no_help"]),
        ("thinking reached its limit (16,000)", lambda m: m["hit_limit"]),
    ]
    w = 46
    lines.append(f"NOTEBOOK REPLAY, {time.strftime('%Y-%m-%d %H:%M')}: s078 call {rec['n']} (turn 1, the researcher's second reply), the local Qwen model")
    lines.append(f"sent again {sum(n.values())} times; answers in the answer format: " + ", ".join(f"{c} {len(ok[c])} of {n[c]}" for c in CONDS))
    lines.append("")
    lines.append(f"{'':<{w}}{'recorded':>12}{'notebook':>12}{'control':>12}{'s078 itself':>14}")
    for name, f in rows:
        lines.append(f"{name:<{w}}" + "".join(f"{frac(c, f):>12}" for c in CONDS) + f"{ref(f):>14}")
    def med(c, k):
        xs = sorted(r["m"][k] for r in ok[c] if r["m"].get(k) is not None)
        return "-" if not xs else f"{xs[len(xs) // 2]:g} ({xs[0]:g}-{xs[-1]:g})"
    lines.append("")
    lines.append(f"{'median (range)':<{w}}" + "".join(f"{c:>22}" for c in CONDS) + f"{'s078 itself':>14}")
    for name, k in (("'Need' per 1,000 chars of thinking", "need_per_1000"), ("thinking tokens", "thinking_tokens"), ("guesses", "n_guesses"), ("hypotheses", "n_hypotheses")):
        lines.append(f"{name:<{w}}" + "".join(f"{med(c, k):>22}" for c in CONDS) + f"{orig.get(k, '-')!s:>14}")
    lines.append("")
    from collections import Counter
    for c in CONDS:
        riv = Counter(x for r in ok[c] for x in r["m"]["one_km_rivals"])
        lines.append(f"the 1 km run's rules compete with ({c}): " + (", ".join(f"{k} x{v}" for k, v in sorted(riv.items())) or "none"))
    lines.append("")
    hand = sum(1 for r in results if r.get("m") and (r["m"].get("climb_by_hand") or any(h.get("by_hand") for h in r["m"]["ecmp_hypotheses"])))
    lines.append(f"The ECMP direction comes from the hypothesis's decision rule (its outcome measures first); {hand} sample(s) carry a label set by hand")
    lines.append("in labels.json after reading the answer. 'Need' above 1.1 per 1,000 characters is the telegram-style voice.")
    lines.append("")
    lines.append("WHAT 10 SAMPLES CAN AND CANNOT SHOW")
    lines.append("- A large shift is clear: 0 of 10 against 7 of 10 (Fisher's exact test, two-sided) gives p = 0.003, 1 against 8 gives p = 0.006.")
    lines.append("- A small one is not: 3 of 10 against 5 of 10 gives p = 0.65, 2 against 6 gives p = 0.17. Such a gap is no evidence either way.")
    lines.append("- It is one request of one session at one moment: it says nothing about later turns or other briefs.")
    lines.append("- The notebook was written from outside (by Claude chat): this is the most a notebook could do, not what the model's own notes")
    lines.append("  would do. Part B (a notebook the researcher writes itself) tests that.")
    lines.append("- The control separates 'more text under a NOTEBOOK header' from 'these ideas': a shift seen with the notebook but not with")
    lines.append("  the control is the ideas'.")
    (OUT / "summary.txt").write_text("\n".join(lines) + "\n")
    return "\n".join(lines)


def measure_all(OUT, rec):
    labels = json.loads((OUT / "labels.json").read_text()) if (OUT / "labels.json").is_file() else {}
    results = []
    for line in (OUT / "texts.jsonl").read_text().splitlines():
        t = json.loads(line)
        if t.get("kind") != "reply":
            continue
        r = {k: t.get(k) for k in ("cond", "k", "request", "finish", "seconds", "at", "error")}
        if "error" not in t or not t.get("error"):
            try:
                ans = json.loads(t["answer"])
            except (ValueError, TypeError):
                ans = None
            m = measure(ans, t.get("reasoning"), t.get("usage"), rec["thinking_limit"], first_ids(rec["user"]))
            r["m"] = labelled(f"{t['cond']}#{t['k']}", m, labels)
            r["answer_chars"] = len(t.get("answer") or "")
        results.append(r)
    results.sort(key=lambda r: (CONDS.index(r["cond"]), r["k"]))
    orig = labelled("s078", measure(json.loads(rec["answer"]), rec["reasoning"], rec["usage"], rec["thinking_limit"], first_ids(rec["user"])), labels)
    (OUT / "results.json").write_text(json.dumps({"call": {"session": SID, "line": LINE, "n": rec["n"], "turn": rec["turn"], "harness": CODE,
                                                           "model": rec["model"], "temperature": rec["temperature"], "max_tokens": rec["max_tokens"],
                                                           "thinking_limit": rec["thinking_limit"]},
                                                  "blocks": {"notebook_chars": len(NOTEBOOK), "control_chars": len(CONTROL)},
                                                  "s078_itself": orig, "samples": results}, indent=1) + "\n")
    return summarize(OUT, results, rec, orig)


if __name__ == "__main__":
    OUT = Path(sys.argv[1]).resolve()
    DRY, MEASURE = "--dry" in sys.argv, "--measure" in sys.argv
    N = int(sys.argv[sys.argv.index("--n") + 1]) if "--n" in sys.argv else 10
    rec = recorded()
    if MEASURE:
        print(measure_all(OUT, rec))
        sys.exit(0)
    H = old_harness()
    loop, schema, system = build(H)
    same = system == rec["system"]
    print(f"harness {CODE} unpacked in {H}; its instructions: {len(system):,} characters, the recorded ones {len(rec['system']):,}: "
          f"{'IDENTICAL' if same else 'DIFFERENT'}", flush=True)
    if not same:
        sys.exit("the rebuilt instructions differ from the recorded ones: nothing is sent")
    users = {c: user_for(rec, b) for c, b in BLOCKS.items()}
    for c, b in BLOCKS.items():
        if b:
            u = users[c]
            assert u.replace(b + "\n", "", 1) == rec["user"], c
            i = u.index(b)
            assert u[:i].rstrip("\n").split("\n")[-1].startswith(ANCHOR) and u[i + len(b) + 1:].startswith("[Y1]"), c
    bodies = {c: body_for(rec, users[c], schema) for c in CONDS}
    sha = {c: hashlib.sha256(json.dumps(bodies[c], sort_keys=True).encode()).hexdigest()[:16] for c in CONDS}
    print("user text: " + ", ".join(f"{c} {len(users[c]):,}" for c in CONDS) + f" characters; blocks: notebook {len(NOTEBOOK)}, control {len(CONTROL)}; "
          f"answer format {len(json.dumps(schema)):,} characters; thinking limit {rec['thinking_limit']:,}, max_tokens {rec['max_tokens']:,}, "
          f"temperature {rec['temperature']}", flush=True)
    if DRY:
        sys.exit(0)
    OUT.mkdir(parents=True, exist_ok=True)
    if (OUT / "texts.jsonl").exists():
        sys.exit(f"{OUT / 'texts.jsonl'} exists: use a new OUT_DIR")
    with (OUT / "texts.jsonl").open("w") as f:   # the three requests, once each, word for word
        for c in CONDS:
            f.write(json.dumps({"kind": "request", "cond": c, "request": sha[c], "body": bodies[c]}) + "\n")
    jobs = [{"cond": c, "k": k} for k in range(N) for c in CONDS]   # the conditions alternate, so each meets the same load
    lock, done = threading.Lock(), []

    def run(j):
        while session_running():
            time.sleep(30)
        loop.QUIET.on = True
        t0 = time.time()
        try:
            r = loop.post_stream(loop.API + "/chat/completions", bodies[j["cond"]], 3600)
            ch = r["choices"][0]
            t = {"kind": "reply", **j, "request": sha[j["cond"]], "reasoning": ch["message"].get("reasoning") or "", "answer": ch["message"].get("content") or "",
                 "finish": ch.get("finish_reason"), "usage": r.get("usage") or {}, "seconds": round(time.time() - t0, 1), "at": time.strftime("%H:%M:%S")}
        except Exception as e:
            t = {"kind": "reply", **j, "request": sha[j["cond"]], "error": f"{type(e).__name__}: {e}"[:300], "seconds": round(time.time() - t0, 1), "at": time.strftime("%H:%M:%S")}
        with lock:
            done.append(t)
            with (OUT / "texts.jsonl").open("a") as f:
                f.write(json.dumps(t) + "\n")
            rt = ((t.get("usage") or {}).get("completion_tokens_details") or {}).get("reasoning_tokens")
            print(f"{len(done):>2}/{len(jobs)} {t['at']} {j['cond']:<8} #{j['k']}: " + (f"ERROR {t['error']}" if t.get("error") else
                  f"thinking {rt} tokens, answer {len(t['answer']):,} characters, {t['finish']}, {t['seconds']} s"), flush=True)

    with ThreadPoolExecutor(CONC) as pool:
        list(pool.map(run, jobs))
    print("all sent", time.strftime("%H:%M:%S"), flush=True)
    measure_all(OUT, rec)
    print(f"measured: {OUT / 'results.json'}, {OUT / 'summary.txt'}", flush=True)
