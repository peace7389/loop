"""--both-agree (build 3 of the operator's message of 2026-12-30 ~23:15): tests of (a), (b) and (c) on this tree's harness. Records, answers and
runs/index.json only: no draft record is read (skipped unread), no calls.jsonl is opened, no model is called, nothing is simulated.
    python3 -I test_both_agree.py SCRATCH
U1  the answers: missing_lines and agree_of take a list of at most five lines, yes or no; a no that names nothing, an agree that is neither and a
    missing that is not a list of texts cannot be used; a yes stands whatever its list
U2  the researcher's block (a): nothing with the switch off, nothing without the record or in another turn or after an error; the list (or
    "nothing") in the turn it was asked
U3  the four lists, live functions against the stored files: on every session s131-s212 with an end of its own, at its end, the lists the
    harness makes from its ledger and runs/index.json give the counts checks/explore_counts/count_conditions.py gives from the stored files
    (findings open, ideas not tested, probe, series of the probe, readings shown, each changed numeric setting's values and ends); where (a)
    would have been asked in each, and with how many simulations left
L1  the loop (checks/after_s116/crash_replay.py, the stored answers; stand-in answers for the two new steps): (a) asked once, in the first
    turn that begins with 4 or fewer simulations left, its list in that turn's message only; (b) a no with simulations left holds the report
    back (a note with the list), at most twice, then the report is accepted, not agreed; a no with none left, a no in a last turn, an answer
    that cannot be used: accepted, not agreed, nothing held back; a yes: both agreed; (c) the report's agreement, session.json's agreement and
    reports_held_back, the flag both_agree
S1  start: loop.py refuses --both-agree on without --ideas on, in another arm, or with a brief of no RDMA network, leaving no folder;
    control.py takes both_agree true only with the arm supervised, ideas and an RDMA brief, and passes --both-agree on; false or left out
    passes nothing"""
import json, shutil, subprocess, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "after_s088"))
import common  # noqa: E402
from common import say, end, REAL, TREE, PY, FLAG_SWITCH  # noqa: E402

SCR = Path(sys.argv[1]).resolve()
loop, tools, rdma = common.setup(SCR / "u")
sys.path.insert(0, str(TREE / "checks" / "explore_counts"))
import count_conditions as cc  # noqa: E402  (its helpers only: ledger() skips drafts unread, allowed(), same(); its session() reads calls.jsonl and is not used)

print("U1 the answers")
ml, ao = loop.missing_lines, loop.agree_of
say(ml({"missing": ["  a  b ", "", "c"]}) == ["a b", "c"], "missing_lines: flattened, empty lines left out")
say(ml({"missing": [str(i) for i in range(8)]}) == ["0", "1", "2", "3", "4"], "missing_lines: at most five")
for bad in ({"missing": "a"}, {"missing": [1]}, {}, None):
    try:
        ml(bad)
        say(False, f"missing_lines refuses {bad!r}")
    except ValueError:
        say(True, f"missing_lines refuses {bad!r}")
say(ao({"agree": "no", "missing": ["x"]}) == ("no", ["x"]) and ao({"agree": " Yes ", "missing": []}) == ("yes", []), "agree_of: no with its list; yes")
say(ao({"agree": "yes", "missing": "not a list"}) == ("yes", []), "agree_of: a yes stands whatever its list")
for bad in ({"agree": "no", "missing": []}, {"agree": "no", "missing": ["  "]}, {"agree": "maybe", "missing": ["x"]}, {"agree": "no", "missing": "x"}):
    try:
        ao(bad)
        say(False, f"agree_of cannot use {bad!r}")
    except ValueError:
        say(True, f"agree_of cannot use {bad!r}")
say(loop.STILL_MISSING_SCHEMA["properties"]["missing"]["maxItems"] == 5 and loop.AGREE_SCHEMA["properties"]["agree"]["enum"] == ["yes", "no"]
    and loop.AGREE_SCHEMA["required"] == ["missing", "agree"], "the answer formats: at most five lines; yes or no, after the list")

print("U2 the researcher's block (a)")
rec = lambda turn, body: {"id": "SM1", "turn": turn, "type": "still_missing", "by": "supervisor", "parent": None, "body": body}
L = [rec(6, {"left": 3, "of": 12, "lines": ["one thing", "another"]})]
loop.BOTH_AGREE["on"] = False
say(loop.missing_part(L, 6) == "", "off: nothing")
loop.BOTH_AGREE["on"] = True
b = loop.missing_part(L, 6)
say(b.startswith("STILL MISSING, IN THE SUPERVISOR'S VIEW (asked by the harness at the start of this turn, with 3 of 12 simulations left") and "  1. one thing\n  2. another\n" in b
    and b.endswith("with what it says is missing.\n\n"), "on: the list in the turn it was asked")
say(loop.missing_part(L, 7) == "" and loop.missing_part([], 6) == "", "on: nothing in another turn, nothing without the record")
say("  nothing: the supervisor names nothing still missing" in loop.missing_part([rec(6, {"left": 3, "of": 12, "lines": []})], 6), "on: an empty list is said as nothing")
say(loop.missing_part([rec(6, {"left": 3, "of": 12, "error": "ValueError: x"})], 6) == "", "on: an answer that could not be read: nothing")
loop.BOTH_AGREE["on"] = False


print("U3 the four lists against count_conditions.py, on the stored sessions")


def stored_counts(d, brief, L):
    """count_conditions.session()'s parts 1-4, as it computes them (its own lines), without the calls.jsonl part."""
    fe = [r for r in L if r["type"] == "findings_end"]
    rows = fe[-1]["body"]["findings"] if fe else []
    fst = Counter(x["status"] for x in rows)
    rep = json.loads((d / "report.json").read_text()) if (d / "report.json").is_file() else {}
    ideas = Counter(str(i.get("standing")) for i in rep.get("ideas") or [] if isinstance(i, dict))
    req = Counter()
    for r in L:
        if r["type"] == "request":
            t = r["body"].get("tool")
            req[t] += 1
            if t == "series" and '"probe": true' in json.dumps(r["body"].get("args")):
                req["series_probe"] += 1
    built = sum(1 for r in L if r["type"] == "result" and r["body"].get("tool") == "instrument" and '"error"' not in json.dumps(r["body"].get("result"))[:400])
    sbr = sum(1 for r in L if r["type"] == "shown_by_reading")
    runs = [json.loads(x) for x in open(d / "runs/index.json") if x.strip()]
    base = runs[0]["params"]
    ch = {}
    for name in base:
        vals = []
        for r in runs:
            v = r["params"].get(name)
            if not any(cc.same(v, x) for x in vals):
                vals.append(v)
        if len(vals) < 2:
            continue
        kind, lo, hi, choices, frm = cc.allowed(name, brief, base)
        row = {"values": len(vals), "from": frm, "kind": kind}
        if kind == "number":
            ends = [cc.allowed(name, brief, r["params"])[1:3] for r in runs]
            row.update(low_end=any(cc.same(r["params"][name], e[0]) for r, e in zip(runs, ends)), high_end=any(cc.same(r["params"][name], e[1]) for r, e in zip(runs, ends)))
        ch[name] = row
    return {"open": fst.get("working", 0) + fst.get("unresolved", 0), "not_tested": ideas.get("not tested", 0), "probe": req.get("probe", 0),
            "series_probe": req.get("series_probe", 0), "built_loose": built, "shown": sbr, "changed": ch, "has_report": bool(rep), "runs": len(runs)}


def as_session(sid):
    """sid's switches as its flags say, its brief as main makes it, a scratch session folder with its runs/index.json only: (meta, brief, ledger)."""
    d = REAL / "sessions" / sid
    meta = json.loads((d / "session.json").read_text())
    fl = meta.get("flags") or {}
    for k, name in FLAG_SWITCH.items():
        if hasattr(loop, name):
            getattr(loop, name)["on"] = bool(fl.get(k))
    loop.FIXED["on"], loop.FIXED["open"] = bool(fl.get("change_fixed")), fl.get("fixed_open") or {}
    brief = {**tools.load_brief(meta["brief"]), **tools.MANIFEST}
    brief["outputs"] = rdma.outputs(brief)
    tools.BRIEF, tools.SESSION = brief, SCR / "u_sessions" / sid
    (tools.SESSION / "runs").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(d / "runs/index.json", tools.SESSION / "runs/index.json")
    return meta, brief, cc.ledger(d)


rows, asked_at, never = [], Counter(), []
for d in sorted((p for p in (REAL / "sessions").iterdir() if p.name[1:].isdigit() and 131 <= int(p.name[1:]) <= 212), key=lambda p: int(p.name[1:])):
    m = json.loads((d / "session.json").read_text())
    if m.get("how") == "stopped from outside" or not (d / "runs/index.json").is_file():
        continue
    meta, brief, L = as_session(d.name)
    if not tools.is_rdma(brief):
        continue
    want = stored_counts(d, brief, L)
    text, got = loop.agree_lists(L, brief)
    mine = {s["setting"]: s for s in got["settings"]}
    bad = []
    if len(got["findings_open"]) != want["open"]:
        bad.append(f"findings open {len(got['findings_open'])} against {want['open']}")
    if want["has_report"] and len(got["ideas_not_tested"]) != want["not_tested"]:
        bad.append(f"ideas not tested {len(got['ideas_not_tested'])} against {want['not_tested']}")
    probe_true = sum(1 for r in L if r["type"] == "request" and r["body"].get("tool") == "series" and '"probe": true' in json.dumps(r["body"].get("args")))
    if len(got["readings"]["probe"]) != want["probe"] or probe_true != want["series_probe"] or len(got["readings"]["shown_by_reading"]) != want["shown"]:
        bad.append(f"readings {len(got['readings']['probe'])}/{probe_true}/{len(got['readings']['shown_by_reading'])} against {want['probe']}/{want['series_probe']}/{want['shown']}")
    for k, r in want["changed"].items():
        if r["kind"] != "number" or r["from"] == "not changeable":
            continue
        short = r["values"] < 3 or not (r["low_end"] and r["high_end"])
        if short != (k in mine) or (k in mine and (len(mine[k]["values"]) != r["values"] or mine[k]["low_end"] != r["low_end"] or mine[k]["high_end"] != r["high_end"])):
            bad.append(f"{k}: {r} against {mine.get(k)}")
    for k, s in mine.items():
        if len(s["values"]) >= 2 and k not in want["changed"]:
            bad.append(f"{k} run at {len(s['values'])} values, not changed in count_conditions")
    rows.append((d.name, bad, len(got["readings"]["instrument"]), want["built_loose"], len(got["readings"]["series_probe"]) - probe_true, len(text)))
    turns = [r for r in L if r["type"] == "turn"]
    first = next((r for r in turns if r["body"].get("last_turn") is None and 0 < r["body"].get("simulations_left", 0) <= loop.AGREE_LEFT), None)
    if first:
        asked_at[first["body"]["simulations_left"]] += 1
    else:
        never.append(d.name)
ok_rows = [r for r in rows if not r[1]]
say(len(rows) >= 60 and len(ok_rows) == len(rows), f"the four lists equal count_conditions.py's counts in {len(ok_rows)} of {len(rows)} sessions"
    + "".join(f"\n        {s}: {'; '.join(b)[:300]}" for s, b, *_ in rows if b))
print(f"  instruments built: the lists count {sum(r[2] for r in rows)} (outcome build ok), count_conditions.py {sum(r[3] for r in rows)} (any instrument "
      f"result whose text lacks \"error\"); series of the record \"probe\" counted beside probe true: {sum(r[4] for r in rows)}")
print(f"  the lists' text: median {sorted(r[5] for r in rows)[len(rows) // 2]:,} characters, largest {max(r[5] for r in rows):,}")
print(f"  (a) would have been asked with this many simulations left: {dict(sorted(asked_at.items()))}; never (no turn began with 1 to 4 left): {len(never)} {never[:12]}")
for name in FLAG_SWITCH.values():
    if hasattr(loop, name):
        getattr(loop, name)["on"] = False
loop.FIXED["on"], loop.FIXED["open"] = False, {}


print("L1 the loop, on the stored answers (crash_replay.py)")
GIVEN = SCR / "given"
GIVEN.mkdir(parents=True, exist_ok=True)
NO = {"missing": ["F2 is still open: nothing reaches it yet."], "agree": "no"}
YES = {"missing": [], "agree": "yes"}
LIST = {"missing": ["Run crossSiteKm at a value between its two ends.", "Read one port's own record in detail with the probe."]}


def replay(name, sid, given=None, again=False, extra=()):
    """crash_replay.py on sid with --both-agree on: (result line, session folder)."""
    args = [PY, "-I", str(TREE / "checks/after_s116/crash_replay.py"), str(SCR / "r" / name), sid, "--both-agree", "on", *extra]
    if given is not None:
        (GIVEN / f"{name}.json").write_text(json.dumps(given))
        args += ["--given", str(GIVEN / f"{name}.json")]
    if again:
        args += ["--report-again", "on"]
    out = subprocess.run(args, capture_output=True, text=True, timeout=900, cwd=TREE / "checks/after_s116").stdout
    res = next((x for x in out.splitlines() if x.startswith("RESULT")), "RESULT none")
    return res, SCR / "r" / name / "home/project/sessions" / sid, out


def look(folder):
    L = [json.loads(x) for x in open(folder / "ledger.jsonl") if x.strip()]
    m = json.loads((folder / "session.json").read_text())
    rep = json.loads((folder / "report.json").read_text()) if (folder / "report.json").is_file() else None
    sm = [r for r in L if r["type"] == "still_missing"]
    ag = [r for r in L if r["type"] == "agreement"]
    held = [r for r in L if r["type"] == "note" and str(r["body"].get("reason", "")).startswith("the report is held back: the supervisor does not agree")]
    blocks = Counter()
    for x in open(folder / "calls.jsonl"):
        c = json.loads(x)
        if c.get("agent") == "researcher" and "STILL MISSING, IN THE SUPERVISOR'S VIEW" in c.get("user", ""):
            blocks[c.get("turn")] += 1
    return L, m, rep, sm, ag, held, blocks


# s212: compare-3, the report in the last turn (no simulation left); s199: long-cable-length, done by the model with one simulation left
res, f, _ = replay("s212_default", "s212")
L, m, rep, sm, ag, held, blocks = look(f)
turns = {r["turn"]: r["body"] for r in L if r["type"] == "turn"}
first = min(t for t, b in turns.items() if b["last_turn"] is None and 0 < b["simulations_left"] <= 4)
say(res == "RESULT PASS" and len(sm) == 1 and sm[0]["turn"] == first and sm[0]["body"]["left"] == turns[first]["simulations_left"] and list(blocks) == [first],
    f"s212 (a): asked once, in turn {first}, the first that began with {turns[first]['simulations_left']} (4 or fewer) left; its list in that turn's message only ({dict(blocks)})")
say(len(ag) == 1 and ag[0]["body"]["left"] == 0 and ag[0]["body"]["outcome"] == "accepted" and m.get("agreement") == "both agreed" and m.get("reports_held_back") == 0
    and rep["agreement"]["ended"] == "both agreed" and m["flags"].get("both_agree") is True and not held,
    "s212 (b, c): the last turn's report, a yes: accepted, both agreed in the report and in session.json; the flag recorded")
res, f, _ = replay("s212_no", "s212", {"agree_to_end": NO, "still_missing": LIST})
L, m, rep, sm, ag, held, blocks = look(f)
say(res == "RESULT PASS" and len(ag) == 1 and not held and ag[0]["body"]["outcome"] == "accepted" and m.get("agreement") == "not agreed"
    and m.get("agreement_why") == "it said no, and no simulation was left" and rep["agreement"]["ended"] == "not agreed"
    and rep["agreement"]["missing"] == NO["missing"] and "without the supervisor's agreement" in rep["agreement"]["says"] and NO["missing"][0] in rep["agreement"]["says"],
    "s212 (b, c): a no with no simulation left: accepted, not agreed, the report says so with its list; nothing held back")
say(sm and sm[0]["body"]["lines"] == LIST["missing"], "s212 (a): the given list recorded as the supervisor's")
res, f, _ = replay("s199_no3", "s199", {"agree_to_end": NO}, again=True)
L, m, rep, sm, ag, held, blocks = look(f)
say(res == "RESULT PASS" and [r["body"]["outcome"] for r in ag] == ["refused", "refused", "accepted"] and len(held) == 2 and all(NO["missing"][0] in h["body"]["text"] for h in held)
    and m.get("agreement") == "not agreed" and m.get("reports_held_back") == 2 and "held back 2 times" in m.get("agreement_why", "") and rep["agreement"]["held_back_before"] == 2
    and sum(r["type"] == "report" for r in L) == 1,
    "s199 (b): no, no, no with a simulation left: held back twice (a note with the list each), then accepted, not agreed; one report")
res, f, _ = replay("s199_no_yes", "s199", {"agree_to_end": [NO, YES]}, again=True)
L, m, rep, sm, ag, held, blocks = look(f)
say(res == "RESULT PASS" and [r["body"]["outcome"] for r in ag] == ["refused", "accepted"] and len(held) == 1 and m.get("agreement") == "both agreed"
    and m.get("reports_held_back") == 1 and rep["agreement"]["ended"] == "both agreed", "s199 (b): no, then yes: held back once, then both agreed")
res, f, _ = replay("s199_unusable", "s199", {"agree_to_end": {"missing": [], "agree": "no"}})
L, m, rep, sm, ag, held, blocks = look(f)
say(res == "RESULT PASS" and len(ag) == 1 and not held and ag[0]["body"]["usable"] is False and m.get("agreement") == "not agreed"
    and "could not be used" in m.get("agreement_why", ""), "s199 (b): a no that names nothing cannot be used: accepted at once, not agreed, nothing held back")
res, f, out = replay("s199_lastturn", "s199", {"agree_to_end": NO})
L, m, rep, sm, ag, held, blocks = look(f)
say(res == "RESULT PASS" and [r["body"]["outcome"] for r in ag] == ["refused", "accepted"] and ag[-1]["body"]["left"] > 0
    and m.get("agreement_why") == "it said no in a last turn, which takes only the final report" and m.get("how", "").endswith("report given in the last turn"),
    f"s199 (b): held back once, then three unusable turns and the turn for the report only: a no there is not a hold ({m.get('how')})")
res, f, _ = replay("s199_default", "s199")   # the answers as the format makes them: nothing missing, a yes
L, m, rep, sm, ag, held, blocks = look(f)
say(res == "RESULT PASS" and not held and m.get("agreement") == "both agreed" and len(sm) == 1 and sm[0]["body"]["lines"] == [], "s199: the format's own answers (nothing missing, a yes): both agreed at once")

print("U4 a dial (a knob of choices that are all numbers) counts as numeric (the operator, 2026-12-30 ~23:57: \"the both-agree list counts the dial (crossSiteReceivers) as numeric, with ends 8 and 1\")")
MF = TREE / "briefs/long-cable-multi-flow.json"
if MF.is_file():
    mf, src = json.loads(MF.read_text()), str(MF)
else:   # a tree without build 1: the brief as build 1's branch has it, else its knobs as they stand there (2026-12-30)
    got = subprocess.run(["git", "-C", str(TREE), "show", "origin/fan-in-traffic:briefs/long-cable-multi-flow.json"], capture_output=True, text=True)
    mf, src = (json.loads(got.stdout), "origin/fan-in-traffic:briefs/long-cable-multi-flow.json") if got.returncode == 0 else (
        {"knobs": {"crossSiteKm": {"min": 1, "max": 1000, "default": 1000}, "routing": {"choices": ["adaptive", "ecmp"], "default": "adaptive"},
                   "ccMode": {"choices": ["dcqcn", "dctcp", "hpcc", "timely"], "default": "dcqcn"}, "crossSiteReceivers": {"choices": ["8", "4", "2", "1"], "default": "8"}}},
        "its knobs as build 1's branch has them (copied here)")
print(f"  the brief: {src}; its knob crossSiteReceivers: {mf['knobs'].get('crossSiteReceivers')}")
tools.SESSION = SCR / "u_dial"


def dial_runs(values, km=(1000,)):
    (tools.SESSION / "runs").mkdir(parents=True, exist_ok=True)
    rows = [{"id": f"r{i + 1:03d}", "params": {"crossSiteKm": km[i % len(km)], "routing": "adaptive", "ccMode": "dcqcn", "crossSiteReceivers": v}, "metrics": {}}
            for i, v in enumerate(values)]
    (tools.SESSION / "runs/index.json").write_text("".join(json.dumps(r) + "\n" for r in rows))
    return {s["setting"]: s for s in loop.settings_short(mf)}


s = dial_runs(["8"])
say(set(s) == {"crossSiteKm", "crossSiteReceivers"} and s["crossSiteReceivers"]["values"] == [8] and (s["crossSiteReceivers"]["lo"], s["crossSiteReceivers"]["hi"]) == (1, 8)
    and s["crossSiteReceivers"]["high_end"] and not s["crossSiteReceivers"]["low_end"] and s["crossSiteReceivers"]["range"] == "one of 8, 4, 2, 1 (its ends 1 and 8)",
    f"run at 8 only: listed, its ends 1 and 8, the high end run ({s.get('crossSiteReceivers')}); routing and ccMode (choices of names) not listed")
s = dial_runs(["8", "1"])
say("crossSiteReceivers" in s and s["crossSiteReceivers"]["low_end"] and s["crossSiteReceivers"]["high_end"] and s["crossSiteReceivers"]["values"] == [8, 1], "run at 8 and 1: both ends, two values: listed")
s = dial_runs(["8", "4", "1"], km=(1, 500, 1000))
say("crossSiteReceivers" not in s and "crossSiteKm" not in s, "run at 8, 4 and 1 (and crossSiteKm at 1, 500, 1000): three values and both ends: neither listed")
s = dial_runs(["8", "4", "2"])
say("crossSiteReceivers" in s and not s["crossSiteReceivers"]["low_end"] and len(s["crossSiteReceivers"]["values"]) == 3, "run at 8, 4 and 2: three values, not at its low end: listed")
text, _data = loop.agree_lists([], mf)
say("  crossSiteReceivers: run at 2, 4, 8 (3 values); " in text and "one of 8, 4, 2, 1 (its ends 1 and 8)" in text, "the supervisor's text: “crossSiteReceivers: run at 2, 4, 8 (3 values); … one of 8, 4, 2, 1 (its ends 1 and 8)”")
for name, ch in (("names", ["8", "x"]), ("yes or no", [True, False]), ("one choice", ["8"])):
    say(not any(x["setting"] == "k" for x in loop.settings_short({"knobs": {"k": {"choices": ch, "default": ch[0]}}})), f"not a dial: choices {ch} ({name})")
tools.SESSION = None

print("S1 start")
rc, err, left = common.start(["--brief", "long-cable-compare-3", "--arm", "supervised", "--both-agree", "on", "--session", "agree_t1"])
say(rc != 0 and "--both-agree on is for the arm supervised with --ideas on and an RDMA brief" in err and not left, "loop.py: on without --ideas on is refused, no folder left")
rc, err, left = common.start(["--brief", "two-hosts-open", "--arm", "supervised", "--ideas", "on", "--both-agree", "on", "--session", "agree_t2"])
say(rc != 0 and "an RDMA brief" in err and not left, "loop.py: on with a brief of two hosts is refused, no folder left")
body = json.loads((REAL / "checks/autopilot/current_setup.json").read_text())
bare = {"brief": "long-cable-compare-3", "draft": "on", "policy": "share", "baseline": True, "arm": "supervised", "supervisor_model": "local"}
got = common.server({"on": {**body, "both_agree": True}, "off": {**body, "both_agree": False}, "none": body, "no_ideas": {**bare, "both_agree": True},
                     "bare_ideas": {**bare, "ideas": True, "both_agree": True},
                     "two": {**body, "both_agree": True, "brief": "two-hosts-open", "change_fixed": False, "picture": False, "not_yet_run": False, "gap_limit": False,
                             "report_lines": False, "evidence_checks": False, "records": False, "instruments": False, "run_labels": False, "idle_note": False}})
cmd = lambda k: (got.get(k) or {}).get("cmd") or []
say("--both-agree" in cmd("on") and cmd("on")[cmd("on").index("--both-agree") + 1] == "on", "control.py: both_agree true: --both-agree on")
say(cmd("off") and "--both-agree" not in cmd("off") and cmd("none") and "--both-agree" not in cmd("none") and cmd("off") == cmd("none"), "control.py: false or left out: nothing passed, the same command")
say((got.get("no_ideas") or {}).get("refused", [None])[0] == 400 and "both_agree is true or false, and true only with the arm supervised and ideas" in str(got["no_ideas"]["refused"]),
    f"control.py: without ideas refused by its own check ({str((got.get('no_ideas') or {}).get('refused'))[:120]})")
say("--both-agree" in cmd("bare_ideas") and "--ideas" in cmd("bare_ideas"), "control.py: with only the arm supervised and ideas besides: --both-agree on")
say((got.get("two") or {}).get("refused", [None])[0] == 400 and "both_agree is for a new session of an RDMA brief only" in str(got["two"]["refused"]),
    f"control.py: a brief of two hosts refused ({str((got.get('two') or {}).get('refused'))[:120]})")
end()
