"""--close-part (the operator's decision 3f of 2026-12-18: "closing: a passed test ruled to decide a part closes the finding about that part"), on
the stored records of s101-s116. The look's part names no finding; the records tie a finding to an idea only by the decisions on it. With the switch on,
the look at a held ruling is shown the idea's open findings and names the one its part explains (or none); when it says "only a part", the harness
closes that finding after the answer's own decisions. Records, answers and the supervisor's requests (supervisor.jsonl) only: no draft is read, no
model is called, nothing is simulated.
    python3 -I test_close_part.py SCRATCH_DIR
P1  off: every stored look request of s101-s116 rebuilds byte for byte with its schema (TEST_LOOK_SCHEMA itself); the looks replayed through
    look_rulings write the stored records and nothing else; the findings list of every turn and the instructions are the base's (bundle), byte for byte
P2  on, the request: a held ruling whose idea has open findings gets them and one question more, and finding (those ids or none) in its answer
    format; every other request byte for byte as stored
P3  on, the replay of the stored looks with stand-in answers: none named, a wrong one, or a look that is not "only a part": nothing closes; each
    held part-look naming its first listed finding (the most it could close), and my reading of each part against its findings: the totals and sessions
P4  the records, on two cases: the harness's decision, the findings list, the report's open questions, the tally at the end, a later decision refused,
    no confirmation asked; two looks sent together keep their requests (the closes come after the answer's decisions)
P5  start: loop.py takes --close-part; on without --test-look refused, no folder left; session.json's flags get it; a continued session keeps its own
2026-12-20 (the operator: "the look also says whether the part explains the whole finding"): the look's answer has whole_finding (yes or no) after
finding, and only yes closes. The stand-ins below say yes whenever they name a finding (the closes as before); P3 adds the same looks saying no."""
import importlib.util, json, re, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "after_s088"))
from common import say, setup, end, start, texts, REAL, TREE, PY, FLAG_SWITCH  # noqa: E402

SCR = Path(sys.argv[1]).resolve()
BASE = "fb53f10b"   # the bundle this branch started from (the branch bundle holds it once merged)
loop, tools, rdma = setup(sys.argv[1])
import records  # noqa: E402

MAIN = ["s101", "s102", "s104", "s105", "s107", "s108", "s110", "s111", "s113", "s114", "s116"]
HOLD = ["s103", "s106", "s109", "s112", "s115"]
ALL = sorted(MAIN + HOLD)
INV = {v: k for k, v in loop.DECIDES.items()}
# my reading (as a stand-in for the supervisor) of each stored held part-look against the findings it would be shown: the finding whose measured
# result its part explains. Every other look names none.
MINE = {("s103", "G12"): "F2", ("s105", "G21"): "F1", ("s105", "G48"): "F4", ("s106", "G15"): "F1", ("s106", "G55"): "F4", ("s108", "G7"): "F1",
        ("s109", "G18"): "F1", ("s109", "G33"): "F6", ("s109", "G60"): "F9", ("s110", "G17"): "F1", ("s110", "G56"): "F13", ("s111", "G9"): "F3",
        ("s111", "G34"): "F1", ("s112", "G18"): "F1", ("s112", "G25"): "F4", ("s113", "G15"): "F1"}

base_dir = SCR / "base"
base_dir.mkdir()
subprocess.run(f"git -C {TREE} archive {BASE} harness | tar -x -C {base_dir}", shell=True, check=True)
spec = importlib.util.spec_from_file_location("loop_base", base_dir / "harness/loop.py")
loop_base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(loop_base)
loop_base.LEDGER = SCR / "base_ledger.jsonl"


def stored(sid):
    return [r for r in (json.loads(l) for l in open(REAL / "sessions" / sid / "ledger.jsonl") if l.strip()) if r["type"] != "draft"]


def prep(sid, on, mod=loop):
    """sid's switches as its flags say (also those common.session leaves out), its brief as the session had it, a scratch folder as the session's
    (now.json); --close-part as asked. Only ledger records are read: the runs are not copied."""
    meta = json.loads((REAL / "sessions" / sid / "session.json").read_text())
    fl = meta["flags"]
    for k, name in FLAG_SWITCH.items():
        if hasattr(mod, name):
            getattr(mod, name)["on"] = bool(fl.get(k))
    brief = {**tools.load_brief(meta["brief"]), **tools.MANIFEST}
    brief["outputs"] = rdma.outputs(brief)
    tools.BRIEF, tools.SESSION = brief, SCR / "sessions" / sid
    tools.SESSION.mkdir(parents=True, exist_ok=True)
    mod.PICTURE["on"] = bool(fl.get("picture"))
    mod.COMP["on"], mod.COMP["rival"] = True, not fl.get("no_rival")
    mod.FIXED["on"], mod.FIXED["open"] = bool(fl.get("change_fixed")), fl.get("fixed_open")
    for k, name in (("keep_open", "KEEP_OPEN"), ("shown_same_answer", "SHOWN_SAME"), ("one_name", "ONE_NAME")):
        mod.__dict__[name]["on"] = bool(fl.get(k))
    if fl.get("run_start"):   # the brief's description as the session had it (main adds the sentence)
        brief["description"] = brief["description"].rstrip() + mod.RUN_START_SENTENCE
    if hasattr(mod, "CLOSE_PART"):
        mod.CLOSE_PART["on"] = on
    return meta, brief


SETTLE = lambda r: (r["type"] == "finding" and r.get("by") == "model") or r["type"] == "decision" or (r["type"] == "note" and r.get("by") == "harness")
ENDS = lambda r: (r["type"] == "turn" or (r["type"] == "finding" and r.get("by") == "supervisor")
                  or (r["type"] == "review" and r["body"].get("gate") in ("close", "park", "shown_by_reading")))


def replay(sid, on, policy, mod=loop, whole=lambda f: "no" if f == "none" else "yes"):
    """The stored ledger of sid with its looks made again by look_rulings (a stand-in answers as the stored look did, and names policy(...) when it
    is asked which finding), and the closes made where the turn makes them: after the answer's own decisions. A stored decision on a finding the
    replay closed is left out (the harness refuses it). Returns (ledger, closed {finding: (look, ruling, decision)}, asked, the requests, dropped)."""
    meta, brief = prep(sid, on, mod)
    mod.LEDGER = SCR / f"{sid}_{'on' if on else 'off'}.jsonl"
    mod.LEDGER.write_text("")
    L = stored(sid)
    out, pending, closed, asked, sent, dropped = [], [], {}, [], {}, []
    seen_settle, i = False, 0

    def close_now():
        for vid, gid, d, turn in pending:
            if mod.part_close(out, turn, vid, gid, d):
                out[-1]["id"] = f"AX{len(closed) + 1}"   # its own id: the stored decisions after it keep theirs
                closed[re.match(r"\s*(F\d+)", d["finding"]).group(1)] = (gid, vid, out[-1])
        pending.clear()

    while i < len(L):
        r = L[i]
        if r["type"] == "review" and r["body"].get("gate") == "test_look":
            grp = []
            while i < len(L) and L[i]["type"] == "review" and L[i]["body"].get("gate") == "test_look":
                grp.append(L[i])
                i += 1
            by_v = {g["body"]["verdict"]: g for g in grp}

            def stand_in(model, user, schema, max_tokens=9000):
                vid = re.search(r"THE HARNESS HAS RULED ON ITS PREDICTION FROM ITS RULE: (V\d+) ", user).group(1)
                g = by_v[vid]
                sent[g["id"]] = (user, schema, max_tokens)
                b = g["body"]
                ans = {"decides": INV[b["decides"]], "part": b.get("part") or "", "because": b.get("because") or ""}
                ids = (schema["properties"].get("finding") or {}).get("enum")
                if ids:
                    ans["finding"] = policy(sid, g, ids[:-1], out)
                    if "whole_finding" in schema["properties"]:   # 2026-12-20: does the part explain the whole finding
                        ans["whole_finding"] = whole(ans["finding"])
                    asked.append((g["id"], vid, b["decides"], ids[:-1], ans["finding"]))
                return ans
            got = mod.look_rulings("m", brief, out, grp[0]["turn"], list(by_v), lambda *a: None, ask_fn=stand_in)
            pending += [(vid, gid, d, grp[0]["turn"]) for vid, gid, d in got or []]
            seen_settle = False
            continue
        if pending:   # the answer's own decisions (settle_findings) are in when its look after the reply, the next turn or another part begins
            if ENDS(r) or (seen_settle and not SETTLE(r)):
                close_now()
                seen_settle = False
            elif SETTLE(r):
                seen_settle = True
        if r["type"] == "decision" and r["body"].get("for") in closed:
            dropped.append(r)
            i += 1
            continue
        out.append(r)
        i += 1
    close_now()
    return out, closed, asked, sent, dropped


strip = lambda L: [{k: v for k, v in r.items() if k != "ts"} for r in L]
# ---------------------------------------------------------------------------------------------------------------------------------------------
print("P1  OFF: AS BEFORE")
n_req = n_same = n_schema = 0
for sid in ALL:
    prep(sid, False)
    L = stored(sid)
    pos = {r["id"]: i for i, r in enumerate(L)}
    sup = [x for x in (json.loads(l) for l in open(REAL / "sessions" / sid / "supervisor.jsonl") if l.strip()) if x.get("gate") == "test_look"]
    for x in sup:
        g = L[pos[x["id"]]]
        cap = {}

        def take(model, user, schema, max_tokens=9000):
            cap.update(u=user, s=schema)
            return {**x["answer"], "decides": INV[x["answer"]["decides"]]}
        loop.test_look("m", tools.BRIEF, L[:pos[g["id"]]], g["body"]["verdict"], ask_fn=take)
        n_req += 1
        n_same += cap["u"] == x["shown"]
        n_schema += cap["s"] is loop.TEST_LOOK_SCHEMA
say(n_req > 100 and n_same == n_req and n_schema == n_req, f"off: {n_same} of {n_req} stored look requests of s101-s116 rebuild byte for byte (supervisor.jsonl), each with TEST_LOOK_SCHEMA itself")
same_led, n_looks, n_closed = [], 0, 0
for sid in ALL:
    out, closed, asked, sent, dropped = replay(sid, False, lambda *a: "F1")
    same_led.append(strip(out) == strip(stored(sid)))
    n_looks += sum(r["type"] == "review" and r["body"].get("gate") == "test_look" for r in out)
    n_closed += len(closed) + len(asked) + len(dropped)
say(all(same_led) and n_closed == 0, f"off: the {n_looks} looks replayed through look_rulings write the stored records (ids and bodies), nothing else; every ledger as stored")
fb_same, fb_n = True, 0
for sid in ALL:
    prep(sid, False)
    prep(sid, False, loop_base)
    L = stored(sid)
    for t in sorted({r["turn"] for r in L}):
        upto = [r for r in L if r["turn"] < t]
        for mode in (None, "free", "budget", "report"):
            fb_n += 1
            fb_same &= loop.findings_block(upto, t, mode) == loop_base.findings_block(upto, t, mode)
say(fb_same, f"the findings list at the start of every turn of s101-s116, in every mode ({fb_n} texts), is the base's ({BASE}), byte for byte")
ex = ("KEEP_OPEN", "SHOWN_SAME")
sch_b, sys_b, _ = texts(loop_base, tools, rdma, "s116", extra=ex)
sch_off, sys_off, _ = texts(loop, tools, rdma, "s116", extra=ex)
sch_on, sys_on, _ = texts(loop, tools, rdma, "s116", extra=ex + ("CLOSE_PART",))
say(sys_b == sys_off == sys_on and json.dumps(sch_b) == json.dumps(sch_off) == json.dumps(sch_on),
    f"the researcher's instructions and answer format (s116's switches, --keep-open and --shown-same-answer on) are the base's, off and on: {len(sys_on):,} characters, +0")
loop.CLOSE_PART["on"] = False

# ---------------------------------------------------------------------------------------------------------------------------------------------
print("P2  ON: THE REQUEST")
n_all = n_asked = n_ok = n_other = 0
example = None
for sid in ALL:
    prep(sid, True)
    L = stored(sid)
    pos = {r["id"]: i for i, r in enumerate(L)}
    by = {r["id"]: r for r in L}
    sup = {x["id"]: x for x in (json.loads(l) for l in open(REAL / "sessions" / sid / "supervisor.jsonl") if l.strip()) if x.get("gate") == "test_look"}
    for gid, x in sup.items():
        g = L[pos[gid]]
        cap = {}

        def take(model, user, schema, max_tokens=9000):
            cap.update(u=user, s=schema)
            return {**x["answer"], "decides": INV[x["answer"]["decides"]], **({"finding": "none", "whole_finding": "no"} if "finding" in schema["properties"] else {})}
        pre = L[:pos[gid]]
        loop.test_look("m", tools.BRIEF, pre, g["body"]["verdict"], ask_fn=take)
        n_all += 1
        listed = loop.idea_findings(pre, g["body"]["idea"]) if by[g["body"]["verdict"]]["body"]["result"] == "supported" else []
        if listed:
            n_asked += 1
            want = x["shown"] + "\n\n" + loop.CLOSE_PART_HEAD + "\n".join(f"  [{f['id']}] {' '.join(f['text'].split())[:300]}" for f in listed) + "\n" + loop.CLOSE_PART_ASK
            s = cap["s"]
            n_ok += (cap["u"] == want and list(s["properties"]) == ["decides", "part", "finding", "whole_finding", "because"]
                     and s["required"] == ["decides", "part", "finding", "whole_finding", "because"] and s["properties"]["whole_finding"]["enum"] == ["yes", "no"]
                     and s["properties"]["finding"]["enum"] == [f["id"] for f in listed] + ["none"] and s["additionalProperties"] is False)
            if example is None and len(listed) > 1:
                example = (sid, gid, cap["u"][len(x["shown"]):], loop.SUP_FIELDS(s))
        else:
            n_other += cap["u"] == x["shown"] and cap["s"] is loop.TEST_LOOK_SCHEMA
say(n_asked and n_ok == n_asked, f"on: {n_asked} of {n_all} looks are at a held ruling whose idea has open findings: each is the stored request, then the findings and the question; finding (their ids or none) and whole_finding (yes, no) after part")
say(n_other == n_all - n_asked, f"on: the other {n_all - n_asked} (a refuted ruling, or an idea with no open finding) byte for byte as stored, with TEST_LOOK_SCHEMA itself")
print(f"      what {example[0]} {example[1]} is shown in addition:{example[2]}")
print("      its answer format:" + example[3].split("YOUR ANSWER:")[1].replace("\n", "\n      "))

# ---------------------------------------------------------------------------------------------------------------------------------------------
print("P3  ON: THE REPLAY OF THE STORED LOOKS")
runs = {}
for name, pol in (("none", lambda sid, g, ids, led: "none"),
                  ("wrong", lambda sid, g, ids, led: next((r["id"] for r in led if r["type"] == "finding" and r["id"] not in ids), "F999")),
                  ("first", lambda sid, g, ids, led: ids[0]),
                  ("mine", lambda sid, g, ids, led: MINE.get((sid, g["id"]), "none"))):
    runs[name] = {sid: replay(sid, True, pol) for sid in ALL}
n_named_none = sum(len(v[2]) for v in runs["none"].values())
n_part_none = sum(1 for v in runs["none"].values() for a in v[2] if a[2] == "part")
say(all(not v[1] and not v[4] for v in runs["none"].values()) and all(all(x[4] == "none" for x in v[2]) for v in runs["none"].values()),
    f"a look that names no finding ({n_named_none} asked, {n_part_none} of them 'only a part'): nothing closes")
none_led = {sid: strip([{**r, "body": {k: v for k, v in r["body"].items() if k not in ("finding", "whole_finding")}} if r["type"] == "review" and r["body"].get("gate") == "test_look" else r
                        for r in runs["none"][sid][0]]) for sid in ALL}
say(all(none_led[sid] == strip(stored(sid)) for sid in ALL), "and the ledger is as stored, but for finding \"none\" and whole_finding \"no\" in those looks")
say(all(not v[1] and not v[4] for v in runs["wrong"].values()) and sum(len(v[2]) for v in runs["wrong"].values()) == n_named_none,
    "a look that names a finding not shown to it (one of the session's others, closed or not tied to the idea): nothing closes")
fst = runs["first"]
n_first = sum(len(v[1]) for v in fst.values())
not_part = [(sid, a[0], a[2]) for sid, v in fst.items() for a in v[2] if a[2] != "part"]
part_named = [(sid, a[0]) for sid, v in fst.items() for a in v[2] if a[2] == "part"]
closers = {(sid, g) for sid, v in fst.items() for g, _v, _d in v[1].values()}
say(not_part and not any((sid, g) in closers for sid, g, _d in not_part),
    f"a look that is not \"only a part\" names a listed finding ({len(not_part)} looks, 'only the prediction'): nothing closes")
named_part = {(sid, a[4]) for sid, a in [(s, a) for s, v in fst.items() for a in v[2] if a[2] == "part"]}
say(n_first == len(named_part) and all(v[1][f][0] in [a[0] for a in v[2] if a[2] == "part" and a[4] == f] for v in fst.values() for f in v[1]),
    f"each held part-look naming its first listed finding ({len(part_named)} looks): {n_first} findings close, each by a part-look that named it "
    f"(two looks of one step that name the same finding close it once)")
part_whole_no = {sid: replay(sid, True, lambda sid, g, ids, led: ids[0], whole=lambda f: "no") for sid in ALL}
n_asked_no = sum(1 for v in part_whole_no.values() for a in v[2] if a[2] == "part")
say(all(not v[1] for v in part_whole_no.values()) and n_asked_no >= len(part_named),
    f"2026-12-20: the same looks naming their first listed finding but saying its part explains only some of it (whole_finding no): nothing closes "
    f"({n_asked_no} part-looks named a finding, {len(part_named)} or more as findings stay open; the 'first' replay closed {n_first})")
loop.CLOSE_PART["on"] = True


def table(name):
    rr = runs[name]
    per = {sid: sorted(v[1], key=lambda f: int(f[1:])) for sid, v in rr.items() if v[1]}
    m = sum(len(per.get(s, [])) for s in MAIN)
    h = sum(len(per.get(s, [])) for s in HOLD)
    saved = sum(1 for v in rr.values() for r in v[4] if r.get("by") == "model")
    end_open = 0
    for sid, v in rr.items():
        fs_real = loop.finding_states(stored(sid))
        end_open += sum(1 for f in v[1] if fs_real[f]["status"] in ("open", "working", "parked"))
    return per, m, h, saved, end_open


for name, what in (("first", "if each held part-look named the first finding listed (near the most: one a part-look asked)"),
                   ("mine", "by my reading of each part against the findings listed with it (a stand-in for the supervisor)")):
    per, m, h, saved, end_open = table(name)
    print(f"      {name}: {what}:\n        {m + h} findings close: {m} in {sum(1 for s in MAIN if s in per)} of 11 main-brief sessions, {h} in {sum(1 for s in HOLD if s in per)} of 5 hold-out "
          f"sessions; {end_open} of them were still open at the end (an open question each in the report); {saved} later decisions of the researcher on them not needed")
    print("        " + "; ".join(f"{sid} " + ", ".join(f"{f} ({rr_[f][0]})" for f in fs) for sid, fs in per.items() for rr_ in [runs[name][sid][1]]))
pm, mm, hm, _s, _e = table("mine")
say(mm + hm == len(MINE) and set(table("mine")[0]) == {s for s, _g in MINE}, f"my reading: {mm + hm} of the {len(MINE)} named findings close, in {len(table('mine')[0])} sessions")

# ---------------------------------------------------------------------------------------------------------------------------------------------
print("P4  THE RECORDS, ON TWO CASES")
for sid, gid, fid in (("s109", "G60", "F9"), ("s111", "G34", "F1")):
    out, closed, asked, sent, dropped = runs["mine"][sid]
    by = {r["id"]: r for r in out}
    g = by[gid]
    v = by[g["body"]["verdict"]]
    dec = closed[fid][2]
    real = stored(sid)
    fs_real = loop.finding_states(real)[fid]
    rep = json.loads((REAL / "sessions" / sid / "report.json").read_text())
    oq = [q for q in (rep.get("open_questions") or (rep.get("report") or {}).get("open_questions") or []) if isinstance(q, str) and re.search(rf"\b{fid}\b", q)]
    print(f"      {sid}: {fid} ({by[fid]['by'] if by[fid].get('by') != 'model' else 'the researcher'}, turn {by[fid]['turn']}): {' '.join(by[fid]['body']['text'].split())[:200]}")
    print(f"        the test {v['body']['for']} of {g['body']['idea']} held ({v['id']}, turn {v['turn']}); the look {gid}: only a part: {g['body']['part'][:200]}")
    print(f"        as stored: {fid} {fs_real['status']} at the end" + (f", in the report's open questions: {oq[0][:120]}" if oq else ""))
    i = out.index(dec)
    mine_before = [r["id"] for r in out[:i] if r["type"] == "decision" and r["turn"] == dec["turn"] and r.get("by") == "model"]
    say(dec["by"] == "harness" and dec["type"] == "decision" and dec["parent"] == fid and dec["body"]["action"] == "close" and dec["body"]["refs"] == [v["id"], gid]
        and dec["body"]["reason"] == "" and dec["body"]["auto"].startswith(f"{v['body']['for']}'s test held ({v['id']}) and the supervisor's look {gid} says it decides a part of {g['body']['idea']} that explains the whole of {fid}: "),
        f"the harness's decision (turn {dec['turn']}, after this answer's {len(mine_before)} decisions): {json.dumps(dec['body'])[:230]}")
    st = loop.finding_states(out[:i + 1])[fid]
    say(st["status"] == "closed" and st["since"] == v["turn"], f"{fid} closed in turn {st['since']}")
    blk = loop.findings_block(out[:i + 1], dec["turn"] + 1, None)
    line = next(l for l in blk.splitlines() if l.startswith("Closed: "))
    say(f"{fid} in turn {st['since']} by the harness: {v['id']} held and the look {gid} says its part explains it (" in line and f"[{fid}]" not in blk,
        "the researcher's findings list, not DUE, under Closed: " + line[line.index(f"{fid} in turn"):][:130])
    r2, added = loop.findings_in_report({"open_questions": []}, out)
    say(fid not in added, f"the report: {fid} is not added to the open questions ({len(added)} others are)")
    L3 = list(out)
    loop.findings_end(L3, 99)
    say(next(x for x in L3[-1]["body"]["findings"] if x["id"] == fid)["status"] == "closed", "the tally at the end: closed")
    L2 = list(out[:i + 1])
    loop.settle_findings({"findings": [], "decisions": [{"id": fid, "action": "work", "refs": [g["body"]["idea"]], "reason": ""}]}, L2, dec["turn"] + 1, [], [], [])
    say(L2[-1]["type"] == "note" and f"{fid} is closed already: if it is unexplained again, state it as a new finding" in L2[-1]["body"]["text"],
        f"a later decision on it is refused, as for any closed finding: {L2[-1]['body']['text'][:110]}")
    say(dec not in loop.closes_pending(out[:i + 1]), "the supervisor is not asked to confirm it (--close-by-idea asks only the researcher's closes)")
    print(f"        dropped from the replay (the harness would refuse them): {len(dropped)} later decisions on findings it closed in {sid}")

# two looks sent together (s103 turn 2: G11 and G12, both on Y1, both list F1 and F2): the requests made ahead are the ones taken one by one
prep("s103", True)
L = stored("s103")
cut = next(i for i, r in enumerate(L) if r["id"] == "G11")
pre = L[:cut]
loop.LEDGER = SCR / "s103_together.jsonl"
loop.LEDGER.write_text("")
want = {"V1": ("only a part of the idea", "F1"), "V2": ("only a part of the idea", "F2")}
direct, keep = [], (loop.called, loop.called_together)
loop.called = lambda *a, **k: direct.append(a) or (_ for _ in ()).throw(RuntimeError("a call not made ahead"))
loop.called_together = lambda specs: [(json.dumps({"decides": want[re.search(r'RULE: (V\d+) ', s[3]).group(1)][0], "part": "a part",
                                                   "finding": want[re.search(r'RULE: (V\d+) ', s[3]).group(1)][1], "whole_finding": "yes", "because": "x"}),) for s in specs]
n0 = len(pre)
got = loop.look_rulings("m", tools.BRIEF, pre, 2, ["V1", "V2"], lambda *a: None)
new = pre[n0:]
loop.called, loop.called_together = keep
say(not direct and [r["type"] for r in new] == ["review", "review"] and [d["finding"] for _v, _g, d in got] == ["F1", "F2"],
    "two looks sent together: both answers taken from the requests made ahead (no other call); nothing closed during the step")
for vid, gid, d in got:
    loop.part_close(pre, 2, vid, gid, d)
say([(r["body"]["for"], r["body"]["refs"]) for r in pre[n0 + 2:]] == [("F1", ["V1", new[0]["id"]]), ("F2", ["V2", new[1]["id"]])],
    "then each closes its finding: " + ", ".join(f"{r['body']['for']} by {r['body']['refs']}" for r in pre[n0 + 2:]))
src = (TREE / "harness/loop.py").read_text()
at_settle = src.index("settle_findings(remap_refs(parsed), ledger, turn, due_before, made")
at_close = src.index("for vid, gid, d in parts_named:")
at_look = src.index('if arm == "supervised" and LOOK_AFTER_REPLY and not stay_next:')
say(at_settle < at_close < at_look, "in a turn: the closes after the answer's own decisions, before the supervisor's look after the reply")

# ---------------------------------------------------------------------------------------------------------------------------------------------
print("P5  START")
r = subprocess.run([PY, str(TREE / "harness/loop.py"), "--help"], capture_output=True, text=True, timeout=120, cwd=TREE / "harness")
say("--close-part" in r.stdout, "loop.py takes --close-part")
code, err, left = start(["--brief", "long-cable-compare-3", "--arm", "supervised", "--no-rival", "on", "--ideas", "on", "--close-part", "on", "--budget", "1"])
say(code != 0 and "--close-part on needs --test-look on" in err and not left, f"on without --test-look refused, no folder left ({err.strip().splitlines()[-1][:90] if err.strip() else '-'})")
flags_line = next(l for l in src.splitlines() if '"flags": {"budget": a.budget' in l)
say('**({"close_part": True} if CLOSE_PART["on"] else {})' in flags_line, "session.json's flags get close_part")
say('.get("flags", {}).get("close_part", False)) if was else None' in src and 'CLOSE_PART["on"] = kept_cp if was else a.close_part == "on"' in src,
    "a continued session keeps its own")
end()
