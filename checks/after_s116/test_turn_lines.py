"""Decisions 3b and 3c of the operator (2026-12-18; plans/autopilot.md; F3 and F4 of plans/2026-12-18-review-s101-s116.md), each behind its own
switch of loop.py, off by default:
  --not-yet-run on  each turn that may still run simulations lists, before the budget, the brief's settings no simulation of the session has run:
                    the defaults and each other choice of a choice knob, the other knobs at their defaults, at each value the brief names for a range
                    knob (only those: never a step through the range); a simulation with a fixed setting changed does not count
  --gap-limit on    each reorder gap in packets the agents are shown stands beside its run's reorder buffer: "29609 of 262144 (11%)"
On the stored records of s101-s116, read only (each ledger without its draft records, skipped by their type, unread; runs/index.json for each
run's settings). Nothing is simulated, no model or model server is asked.
    python3 -I test_turn_lines.py SCRATCH_DIR
T1  off: every text the agents are shown from s101-s116 at every turn (turn_lines_texts.py: the researcher's ledger text, what the supervisor is
    shown as measured, with and without the pictures, its readings, each record's line, each experiment's simulations with their pictures) is,
    byte for byte, the one the harness this branch starts from builds; no line in any turn; the instructions, the answer format and the tools'
    lines the same with both on (the count with every switch on)
T2  (b) turn by turn on s101-s116: the line against one worked out here from runs/index.json; ecmp and dctcp at 1 km listed in every turn of every
    long-cable-compare-3 session (F3); a setting leaves the line only after a simulation of it and never comes back; no line in a turn that runs
    no new simulation; the lines of two sessions printed
T3  (b) made up: the named values (both briefs; a task naming other lengths, one out of the range, a number in another unit); all run: no line;
    a simulation with a fixed setting changed, a changed network, an error or another reorder buffer does not count; 1.0 counts as 1; off, or a
    turn of the free or the budget kind: nothing; without --change-fixed the line does not speak of fixed settings
T4  (c) on s101-s116: every gap in every evidence line, picture and reading beside its run's reorderPkts (runs/index.json), its percent right;
    with the additions taken out, every text at every turn is the one shown off; the hold-out's runs at 4096 and 2048 show theirs; the
    records as they were; the characters added
T5  (c) made up: the percent's forms; a run with no reorder buffer; an experiment's own measurement of a flow's gap (and one that is not a gap);
    the metrics tool; list_runs, each run with its own; a series cut in its last row; an error
T6  start: loop.py takes both; session.json's flags get them; a continued session keeps its own; on with a brief of no RDMA network refused, no
    folder left (main run in a child process with the model server's list answered by a stand-in: nothing is sent)"""
import json, os, re, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "after_s088"))
from common import say, setup, end, texts, REAL, TREE, PY  # noqa: E402

SCR = Path(sys.argv[1]).resolve()
STARTED = time.time()
loop, tools, rdma = setup(sys.argv[1])
import records  # noqa: E402
HERE = Path(__file__).resolve().parent
HOME = Path(os.environ["HOME"])
SIDS = [f"s{i}" for i in range(101, 117)]
SW = {"ideas": "IDEAS", "look_for": "LOOK_FOR", "test_look": "TEST_LOOK", "shown_by_reading": "SHOWN", "close_by_idea": "CLOSE_BY_IDEA", "run_start": "RUN_START",
      "findings_all": "FINDINGS_ALL", "trim": "TRIM", "report_tree": "REPORT_TREE", "instruments": "INSTRUMENTS", "change_fixed": "FIXED", "ground_restated": "GROUND_RESTATED",
      "findings_first": "FINDINGS_FIRST", "picture": "PICTURE", "idle_note": "IDLE_NOTE", "one_name": "ONE_NAME", "number_context": "NUMBER_CONTEXT",
      "untested_label": "UNTESTED_LABEL", "untested_list": "UNTESTED_LIST", "keep_open": "KEEP_OPEN", "shown_same_answer": "SHOWN_SAME", "prediction_source": "PRED_SOURCE"}


def stored(sid):
    """(meta, ledger) of a stored session, read only; its draft and scratch records skipped by their type, unread."""
    meta = json.loads((REAL / "sessions" / sid / "session.json").read_text())
    led = [json.loads(l) for l in (REAL / "sessions" / sid / "ledger.jsonl").read_text().splitlines()
           if l.strip() and '"type": "draft"' not in l[:200] and '"type": "scratch"' not in l[:200]]
    return meta, [r for r in led if r.get("type") not in ("draft", "scratch")]


def index(sid):
    """{run id: its settings} from the session's runs/index.json (the simulator's side, not the ledger)."""
    t, d, i, out = (REAL / "sessions" / sid / "runs/index.json").read_text(), json.JSONDecoder(), 0, {}
    while i < len(t):
        while i < len(t) and t[i].isspace():
            i += 1
        if i < len(t):
            o, i = d.raw_decode(t, i)
            out[o["id"]] = o.get("params") or {}
    return out


def flags(fl):
    for k, name in SW.items():
        if hasattr(loop, name):
            getattr(loop, name)["on"] = bool(fl.get(k))
    loop.NOTEBOOK["on"] = fl.get("notebook") == "on"
    loop.COMP["on"], loop.COMP["rival"] = bool(fl.get("competitors")), not fl.get("no_rival")
    loop.FIXED["open"] = dict(fl.get("fixed_open") or {})
    records.ON["on"] = bool(fl.get("records"))
    loop.NOT_RUN["on"] = loop.GAP_LIMIT["on"] = False


S = {sid: stored(sid) for sid in SIDS}
IX = {sid: index(sid) for sid in SIDS}
BEFORE = {sid: json.dumps(S[sid][1], sort_keys=True) for sid in SIDS}

print("T1  OFF")
base = "fb53f10b"   # the bundle the six branches started from (merge-base HEAD bundle is HEAD itself once they are merged into it)
(SCR / "base").mkdir()
subprocess.run(f"git -C {TREE} archive {base} harness | tar -x -C {SCR / 'base'}", shell=True, check=True)
env = {**os.environ, "HOME": str(HOME), "PYTHONDONTWRITEBYTECODE": "1"}


def dump(harness, out, *more):
    r = subprocess.run([PY, "-I", str(HERE / "turn_lines_texts.py"), str(harness), str(out), *more], env=env, capture_output=True, text=True, timeout=3600, cwd=SCR)
    if r.returncode:
        print(r.stdout[-500:], r.stderr[-1500:])
    return json.loads(out.read_text()) if out.is_file() else {}


old, new = dump(SCR / "base/harness", SCR / "base.json"), dump(HOME / "project/harness", SCR / "off.json", "--new")
kinds = sorted({k.split("|")[0] for k in old})
say(old and all(new.get(k) == v for k, v in old.items()), f"off: {len(old):,} texts of s101-s116 ({', '.join(kinds)}) byte for byte those of the base {base[:8]}")
nr = [v for k, v in new.items() if k.startswith("notrun|")]
say(len(nr) > 150 and all(v[1] == 0 for v in nr), f"off: no line in any of the {len(nr)} turns")
ALL = [n for n in ("IDEAS", "LOOK_FOR", "SHOWN", "CLOSE_BY_IDEA", "RUN_START", "FINDINGS_ALL", "TEST_LOOK", "TRIM", "REPORT_TREE", "ONE_NAME", "UNTESTED_LIST",
                   "UNTESTED_LABEL", "KEEP_OPEN", "SHOWN_SAME", "GROUND_RESTATED", "FINDINGS_FIRST", "NUMBER_CONTEXT", "PICTURE", "IDLE_NOTE") if hasattr(loop, n)]
for extra, what in (((), "with s116's switches"), (tuple(ALL), "with every switch on")):
    a = texts(loop, tools, rdma, "s116", extra=extra)
    b = texts(loop, tools, rdma, "s116", extra=extra + ("NOT_RUN", "GAP_LIMIT"))
    say(a[0] == b[0] and a[1] == b[1] and a[2]["tools"] == b[2]["tools"], f"the instructions {what}: {len(b[1]):,} characters, the same with both on (+0); the answer format and the tools' lines the same")
loop.NOT_RUN["on"] = loop.GAP_LIMIT["on"] = False

print("T2  (b) TURN BY TURN")
LINE = re.compile(r"^BRIEF SETTINGS NOT RUN YET \(the other knobs at their defaults(, no fixed setting changed)?; running one is your choice\): (.*)\.\n\n$", re.S)


def items(line):
    """{(point, setting)} of a line."""
    m = LINE.match(line)
    return {(p.split(": ", 1)[0], x) for p in m.group(2).split("; ") for x in p.split(": ", 1)[1].split(", ")} if m else set()


def worked_out(pre, brief, sid):
    """What the line lists, worked out from runs/index.json: a run counts when its settings have every fixed one as the brief has it; the brief's
    settings: the knobs' defaults with crossSiteKm at 1 and at 1000 (the two lengths both tasks name), and each other choice of a choice knob."""
    kn, fixed = brief["knobs"], brief["system"]
    ran = [IX[sid][q["body"]["run_id"]] for q in pre if q["type"] == "simulation" and "metrics" in q["body"] and q["body"].get("run_id") in IX[sid]]
    ran = [p for p in ran if all(p.get(k) == v for k, v in fixed.items())]
    done = lambda want: any(all(p.get(k) == v for k, v in want.items()) for p in ran)
    out = set()
    for km in (1, 1000):
        at = {**{k: s["default"] for k, s in kn.items()}, "crossSiteKm": km}
        out |= {(f"crossSiteKm={km}", "the defaults")} if not done(at) else set()
        out |= {(f"crossSiteKm={km}", f"{k}={c}") for k, s in kn.items() for c in s.get("choices", []) if c != s["default"] and not done({**at, k: c})}
    return out


def is_of(p, point, setting, brief):
    """Whether run settings p (runs/index.json) are the brief's setting at a point: its fixed settings, crossSiteKm at the point, the choice knobs at
    their defaults but the one the setting names."""
    km = float(point.split("=")[1])
    want = {k: s["default"] for k, s in brief["knobs"].items() if "choices" in s}
    if setting != "the defaults":
        k, c = setting.split("=", 1)
        want[k] = c
    other = {k: s["default"] for k, s in brief["knobs"].items() if "choices" not in s and k != "crossSiteKm"}
    return (all(p.get(k) == v for k, v in brief["system"].items()) and float(p.get("crossSiteKm")) == km and all(p.get(k) == v for k, v in want.items())
            and all(p.get(k) == v for k, v in other.items()))


EXAMPLES = {}
agree = turns_on = quiet = 0
f3, leaves, back, lens, never = [], [], [], [], {}
for sid in SIDS:
    meta, led = S[sid]
    flags(meta["flags"])
    loop.NOT_RUN["on"] = True
    brief = meta["given"]
    seen = []
    for i, r in enumerate(led):
        if r["type"] != "turn":
            continue
        pre, mode = led[:i + 1], r["body"].get("last_turn")
        line = loop.not_run_part(pre, brief, mode)
        if mode is not None:
            quiet += line == ""
            continue
        turns_on += 1
        got, want = items(line), worked_out(pre, brief, sid)
        m = LINE.match(line)
        agree += got == want and (line == "" if not want else bool(m) and (m.group(1) is not None) == bool(meta["flags"].get("change_fixed")))
        lens.append(len(line))
        if brief["id"] == "long-cable-compare-3":
            f3.append(("crossSiteKm=1", "routing=ecmp") in got and ("crossSiteKm=1", "ccMode=dctcp") in got)
        if seen:
            gone = seen[-1][1] - got
            back.append(not (got - seen[-1][1]))
            between = [IX[sid][q["body"]["run_id"]] for q in led[seen[-1][0]:i] if q["type"] == "simulation" and "metrics" in q["body"]]
            leaves.append(all(any(is_of(p, pt, x, brief) for p in between) for pt, x in gone))
        seen.append((i, got))
        EXAMPLES.setdefault(sid, []).append((r["turn"], line.strip()))
    never[sid] = sorted(seen[-1][1]) if seen else []
say(agree == turns_on, f"(b) the line of each of the {turns_on} turns that may run simulations: the one worked out from runs/index.json ({agree} agree)")
say(all(f3) and len(f3) > 50, f"F3: ecmp and dctcp at 1 km listed in every one of the {len(f3)} turns of the eleven long-cable-compare-3 sessions")
say(all(back) and all(leaves), f"a setting leaves the line only in a turn after a simulation at its length ({len(leaves)} turn changes), and never comes back")
say(quiet == sum(1 for sid in SIDS for r in S[sid][1] if r["type"] == "turn" and r["body"].get("last_turn") is not None),
    f"no line in the {quiet} turns of the free, the budget or the report kind")
print(f"      the line: {min(lens)}-{max(lens)} characters a turn (it is in the turn's message, not the instructions)")
for sid in SIDS:
    print(f"      {sid} ({S[sid][0]['given']['id']}): never run by its last such turn: {'; '.join(f'{p} {x}' for p, x in never[sid]) or 'none'}")
for sid in ("s110", "s103"):
    print(f"      {sid}, turn by turn:")
    for t, line in EXAMPLES[sid]:
        print(f"        turn {t}: {line or '(no line)'}")

print("T3  (b) MADE UP")
B3, HO = S["s116"][0]["given"], S["s103"][0]["given"]
for b in (B3, HO):
    for k in b["knobs"]:
        if "choices" not in b["knobs"][k]:
            said = re.findall(r"[^.]*\d[\d,]* km[^.]*\.", b["task"])
            print(f"      {b['id']} {k}: named {loop.named_values(b, k)}; the task's words: {' | '.join(s.strip() for s in said)[:240]}")
say(loop.named_values(B3, "crossSiteKm") == [1.0, 1000.0], "long-cable-compare-3: crossSiteKm 1 and 1000, from its task")
say(loop.named_values(HO, "crossSiteKm") == [1.0, 1000.0] and loop.named_values(HO, "reorderPkts") == [],
    "long-cable-length: crossSiteKm 1 and 1000, from its task; reorderPkts none (its meaning gives 0 and 8,192 as the range's ends, in no unit), so left out")
alt = {**B3, "task": "Compare at 10 km, at 100 km and at 1,000 km, and at 2,000 km; a buffer of 8,192 packets; 300 ms."}
say(loop.named_values(alt, "crossSiteKm") == [10.0, 100.0, 1000.0], f"a task naming 10, 100, 1,000 and 2,000 km: {loop.named_values(alt, 'crossSiteKm')} (2,000 is out of the range)")
alt2 = {**HO, "task": "With a reorder buffer of 4,096 packets and of 512 packets.", "knobs": {**HO["knobs"], "crossSiteKm": {**HO["knobs"]["crossSiteKm"], "meaning": "the cable; try 500 km"}}}
say(loop.named_values(alt2, "reorderPkts") == [512.0, 4096.0] and loop.named_values(alt2, "crossSiteKm") == [500.0], "named in the task in packets: 512 and 4096; a length named in the knob's meaning: 500")
print("      " + loop.not_run_part([], alt, None).strip()[:300])
say(len(loop.brief_settings(B3)) == 2 and sum(len(x[1]) for x in loop.brief_settings(B3)) == 10 and sum(len(x[1]) for x in loop.brief_settings(HO)) == 4,
    "long-cable-compare-3: 10 settings (at 1 and 1000 km: the defaults, ecmp, dctcp, hpcc, timely); long-cable-length: 4")


def sim(brief, knobs, sid="S1", **body):
    p = {**brief["system"], **{k: s["default"] for k, s in brief["knobs"].items()}, **knobs}
    return {"id": sid, "type": "simulation", "turn": 1, "body": {"label": "x", "run_id": "r001", "params": p, "metrics": {"goodput_frac": 0.5}, **body}}


loop.FIXED["on"] = True
every = [sim(B3, {"crossSiteKm": km, **kv}) for km in (1, 1000) for kv in ({}, {"routing": "ecmp"}, {"ccMode": "dctcp"}, {"ccMode": "hpcc"}, {"ccMode": "timely"})]
say(loop.not_run(every, B3) == [] and loop.not_run_part(every, B3, None) == "", "all ten run: no line")
rest = every[1:]
err = sim(B3, {"crossSiteKm": 1}, error="the simulation failed")
err["body"].pop("metrics")
cases = {"a fixed setting changed": sim(B3, {"crossSiteKm": 1, "simTimeMs": 1000}, fixed_changed={"simTimeMs": [300, 1000]}),
         "a fixed setting other than the brief's (not marked)": sim(B3, {"crossSiteKm": 1, "simTimeMs": 1000}),
         "a changed network": sim(B3, {"crossSiteKm": 1}, structure={"spines": 4}),
         "an error": err}
for what, s in cases.items():
    say(loop.not_run(rest + [s], B3) == [("crossSiteKm=1", ["the defaults"])], f"{what}: does not count (the defaults at 1 km stay listed)")
say(loop.not_run(rest + [sim(B3, {"crossSiteKm": 1.0})], B3) == [], "crossSiteKm 1.0 counts as 1")
ho = [sim(HO, {"crossSiteKm": km, **kv}) for km in (1, 1000) for kv in ({}, {"routing": "adaptive_short"})]
say(loop.not_run(ho[1:] + [sim(HO, {"crossSiteKm": 1, "reorderPkts": 4096})], HO) == [("crossSiteKm=1", ["the defaults"])] and loop.not_run(ho, HO) == [],
    "long-cable-length: a run at 1 km with reorderPkts 4096 is not the defaults at 1 km (the knob with no named value stays at its default)")
say(all(loop.not_run_part(rest, B3, m) == "" for m in ("free", "budget", "report")) and loop.not_run_part(rest, B3, None) != "", "a turn of the free, budget or report kind: nothing")
loop.NOT_RUN["on"] = False
say(loop.not_run_part(rest, B3, None) == "", "off: nothing")
loop.NOT_RUN["on"], loop.FIXED["on"] = True, False
say(loop.not_run_part(rest, B3, None) == "BRIEF SETTINGS NOT RUN YET (the other knobs at their defaults; running one is your choice): crossSiteKm=1: the defaults.\n\n",
    "without --change-fixed: the line does not speak of fixed settings")
loop.NOT_RUN["on"] = False

print("T4  (c) ON S101-S116")
ADD = re.compile(r" of (\d+) \((<0\.01|\d+(?:\.\d+)?)%\)")
AGAINST = re.compile(r', "against_reorderPkts": "[^"]*"')
strip = lambda t: ADD.sub("", AGAINST.sub("", t))


def pct_right(n, lim, shown):
    p = 100.0 * n / lim
    if shown == "<0.01":
        return 0 < p < 0.005
    d = len(shown.split(".")[1]) if "." in shown else 0
    return abs(float(shown) - p) <= 0.5 * 10 ** -d + 1e-9 and (d == 0) == (p >= 9.5 or p == 0)


ev_n = ev_ok = pic_n = pic_ok = rd_n = rd_ok = same_n = same_ok = changed = 0
limits, added = {}, {}
GAPKEY = re.compile(r"(max_reorder_pkts|max_gap_local_pkts|max_gap_cross_pkts)=(\d+(?:\.\d+)?) of (\d+) \(([^)]*)%\)")
for sid in SIDS:
    meta, led = S[sid]
    flags(meta["flags"])
    by, sims = {q["id"]: q for q in led}, loop.line_sims(led)
    for e in (q for q in led if q["type"] == "evidence"):
        loop.GAP_LIMIT["on"] = True
        shown = loop.ev_lines(e, led)
        loop.GAP_LIMIT["on"] = False
        for l, s in zip(e["body"]["lines"], shown):
            ev_n += 1
            lim = IX[sid][l.split(" ", 2)[1]].get("reorderPkts")
            tail = s.rpartition(" | ")[2]
            got = GAPKEY.findall(tail)
            ok = strip(s) == l and len(got) == len(re.findall(r"(max_reorder_pkts|max_gap_local_pkts|max_gap_cross_pkts)=", l.rpartition(" | ")[2])) > 0
            ok = ok and all(int(L) == lim and pct_right(float(v), lim, p) for _, v, L, p in got)
            ev_ok += ok
            limits.setdefault(sid, set()).add(lim)
    for q in (q for q in led if q["type"] == "simulation" and q["body"].get("picture")):
        lim = IX[sid][q["body"]["run_id"]].get("reorderPkts")
        off_ = loop.picture_block(q, by, set(), "")
        loop.GAP_LIMIT["on"] = True
        on_ = loop.picture_block(q, by, set(), "")
        loop.GAP_LIMIT["on"] = False
        g = [m for x in on_ for m in re.findall(r", gap (\d+(?:\.\d+)?) of (\d+) \(([^)]*)%\)$", x)]
        pic_n += 1
        pic_ok += [strip(x) for x in on_] == off_ and len(g) == sum(bool(re.search(r", gap \d", x)) for x in off_) > 0 and all(int(L) == lim and pct_right(float(v), lim, p) for v, L, p in g)
    for q in (q for q in led if q["type"] == "result" and q["body"].get("tool") in ("series", "measure")):
        args = (by.get(q.get("parent")) or {}).get("body", {}).get("args") or {}
        off_ = loop.reading(q, by)
        loop.GAP_LIMIT["on"] = True
        on_ = loop.reading(q, by)
        loop.GAP_LIMIT["on"] = False
        if on_ == off_:
            continue
        rd_n += 1
        lim = IX[sid][args["run_id"]].get("reorderPkts")
        if q["body"]["tool"] == "measure":
            m = re.search(r'"value": ([\d.]+), "against_reorderPkts": "(\d+(?:\.\d)?) of (\d+) \(([^)]*)%\)"', on_)
            rd_ok += bool(m) and strip(on_) == off_ and int(m.group(3)) == lim and pct_right(float(m.group(1)), lim, m.group(4)) and args.get("of") in loop.FLOW_GAPS
        else:
            body_on, body_off = on_.split("returned:\n    ", 1)[1].split("\n    "), off_.split("returned:\n    ", 1)[1].split("\n    ")
            cols = body_off[0].split(",")
            at = [i for i, c in enumerate(cols) if c in loop.FLOW_GAPS]
            cut = "(cut here:" in off_
            rows = [x for x in body_off[1:] if not x.startswith("(cut here")]
            want = sum(1 for k, x in enumerate(rows) if len(x.split(",")) == len(cols) and not (cut and k == len(rows) - 1)) * len(at)
            g = ADD.findall(on_)
            rd_ok += strip(on_) == off_ and len(g) == want > 0 and all(int(L) == lim for L, _ in g)
    for i, r in enumerate(led):
        if r["type"] != "turn":
            continue
        pre = led[:i + 1]
        for name, f in (("render", lambda: loop.render(pre, readings=True, rethinks=False, supervised=True)), ("measured", lambda: loop._measured(pre, pictures=True)),
                        ("looked", lambda: loop._looked(pre))):
            a = f()
            loop.GAP_LIMIT["on"] = True
            b = f()
            loop.GAP_LIMIT["on"] = False
            same_n += 1
            same_ok += strip(b) == a
            changed += b != a
            if name == "render":
                added[sid] = (len(a), len(b) - len(a))
say(ev_ok == ev_n > 250, f"every gap of every evidence line ({ev_n} lines) beside its run's reorderPkts, the percent right; without the additions, the line as stored")
say(pic_ok == pic_n > 200, f"every flow's gap in every picture ({pic_n} simulations) beside its run's reorderPkts; without the additions, the picture as shown off")
say(rd_ok == rd_n > 70, f"every reading that shows a gap in packets ({rd_n}: series of the flows record, measure over the flows) beside its run's; a cut last row left; "
    "without the additions, the reading as shown off")
say(same_ok == same_n, f"at each turn of each session ({same_n} texts: the researcher's ledger text, what the supervisor is shown as measured and its readings; "
    f"{changed} with additions): without the additions, the text shown off")
ho = {sid: sorted(v) for sid, v in limits.items() if S[sid][0]["given"]["id"] == "long-cable-length"}
say(len(ho) == 5 and all(set(v) <= {2048, 4096, 8192} for v in ho.values()) and {2048, 4096} <= {x for v in ho.values() for x in v}
    and all(v == {262144} for sid, v in limits.items() if sid not in ho), f"the hold-out's runs show their own reorderPkts: {ho}; the other sessions' all 262144")
say(all(json.dumps(S[sid][1], sort_keys=True) == BEFORE[sid] for sid in SIDS), "the records as they were read (nothing written into them)")
print("      characters the additions bring to the researcher's ledger text at the last turn: "
      + ", ".join(f"{sid} +{d:,} ({100 * d / n:.1f}%)" for sid, (n, d) in added.items()))

print("T5  (c) MADE UP")
forms = [(29609, 262144, "of 262144 (11%)"), (262143, 262144, "of 262144 (100%)"), (98, 262144, "of 262144 (0.04%)"), (3000, 262144, "of 262144 (1.1%)"),
         (5, 262144, "of 262144 (<0.01%)"), (0, 8192, "of 8192 (0%)"), (2991, 2048, "of 2048 (146%)"), (12, 0, "of 0 (no reorder buffer)")]
say(all(loop.gap_of(n, L) == w for n, L, w in forms), "the forms: " + "; ".join(f"{n} {loop.gap_of(n, L)}" for n, L, _ in forms))
loop.GAP_LIMIT["on"] = True
X = {"id": "E1", "type": "experiment", "turn": 1, "body": {"measurements": [{"name": "gapmax", "of": "max_gap_pkts", "stat": "max", "over": "flows"},
                                                                            {"name": "gapsum", "of": "max_gap_pkts", "stat": "sum", "over": "flows"},
                                                                            {"name": "age", "of": "max_gap_age_ms", "stat": "max", "over": "flows"}]}}
s0 = {"id": "S1", "type": "simulation", "parent": "E1", "turn": 1, "body": {"label": "a", "run_id": "r001", "params": {"reorderPkts": 0}, "metrics": {"max_gap_local_pkts": 7, "gapmax": 70, "gapsum": 700, "age": 3}}}
ev = {"id": "V1", "type": "evidence", "turn": 1, "body": {"experiment": "E1", "lines": ["a r001 reorderPkts=0 (a reason | with a bar) | max_gap_local_pkts=7 gapmax=70 gapsum=700 age=3"]}}
L1 = loop.ev_lines(ev, [X, s0, ev])[0]
say(L1 == "a r001 reorderPkts=0 (a reason | with a bar) | max_gap_local_pkts=7 of 0 (no reorder buffer) gapmax=70 of 0 (no reorder buffer) gapsum=700 age=3",
    f"a run with no reorder buffer, the experiment's own measurement of a flow's gap (gapmax), not its sum or the age in ms: {L1[L1.index('| max'):]}")
say(loop.record_line(s0, [X, s0, ev]).endswith("max_gap_local_pkts=7 of 0 (no reorder buffer) gapmax=70 of 0 (no reorder buffer) gapsum=700 age=3"), "the simulation's own line the same")
req = lambda rid, tool, args: {"id": "Q" + rid, "type": "request", "turn": 1, "body": {"tool": tool, "args": args}}
res = lambda rid, tool, text: {"id": "T" + rid, "type": "result", "turn": 1, "parent": "Q" + rid, "body": {"tool": tool, "result": text}}
s1 = {"id": "S2", "type": "simulation", "parent": "E1", "turn": 1, "body": {"label": "b", "run_id": "r002", "params": {"reorderPkts": 262144}, "metrics": {}}}
m = json.dumps({"goodput_frac": 0.9, "max_reorder_pkts": 29609, "max_gap_local_pkts": 29609, "max_gap_cross_pkts": 98})
lr = json.dumps([{"id": "r001", "params": {"crossSiteKm": 1, "reorderPkts": 8192}, "metrics": {"max_gap_cross_pkts": 4096}},
                 {"id": "r002", "params": {"crossSiteKm": 1000, "reorderPkts": 262144}, "metrics": {"max_gap_cross_pkts": 29609}}])
ser = "flow,class,max_gap_pkts,max_gap_age_ms\n0,local,29609,1.5\n1,cross_site,98,0.2\n2,cross_site,26,0"
by = {q["id"]: q for q in [s0, s1, req("1", "metrics", {"run_id": "r002"}), req("2", "list_runs", {}), req("3", "series", {"run_id": "r002", "record": "flows"}),
                           req("4", "measure", {"run_id": "r002"})]}
got = loop.gap_reading(res("1", "metrics", m), by, m, False)
say(got == json.dumps({"goodput_frac": 0.9, "max_reorder_pkts": "29609 of 262144 (11%)", "max_gap_local_pkts": "29609 of 262144 (11%)", "max_gap_cross_pkts": "98 of 262144 (0.04%)"}),
    f"the metrics tool: {got}")
got = loop.gap_reading(res("2", "list_runs", lr), by, lr, False)
say('"max_gap_cross_pkts": "4096 of 8192 (50%)"' in got and '"max_gap_cross_pkts": "29609 of 262144 (11%)"' in got, "list_runs: each run beside its own reorderPkts (8192, 262144)")
got = loop.gap_reading(res("2", "list_runs", lr[:-5]), by, lr[:-5], True)
say('"4096 of 8192 (50%)"' in got and got.endswith('"max_gap_cross_pkts": 296'), "list_runs cut inside a number: that number left as it is")
got = loop.gap_reading(res("3", "series", ser), by, ser, True)
say(got == "flow,class,max_gap_pkts,max_gap_age_ms\n0,local,29609 of 262144 (11%),1.5\n1,cross_site,98 of 262144 (0.04%),0.2\n2,cross_site,26,0",
    f"a series of the flows record cut in its last row: that row as it is ({got.splitlines()[-1]!r})")
say(loop.gap_reading(res("3", "series", ser), by, ser, False).endswith("\n2,cross_site,26 of 262144 (0.01%),0"), "the same not cut: its last row too")
say(loop.gap_reading(res("4", "measure", "error: no such run"), by, "error: no such run", False) == "error: no such run", "an error as it is")
loop.GAP_LIMIT["on"] = False
say(loop.gap_reading(res("1", "metrics", m), by, m, False) == m and loop.ev_lines(ev, [X, s0, ev]) == ev["body"]["lines"], "off: as stored")

print("T6  START")
src = (TREE / "harness/loop.py").read_text()
flags_line = next(l for l in src.splitlines() if '"flags": {"budget": a.budget' in l)
say('**({"not_yet_run": True} if NOT_RUN["on"] else {})' in flags_line and '**({"gap_limit": True} if GAP_LIMIT["on"] else {})' in flags_line,
    "session.json's flags get not_yet_run and gap_limit")
say('(NOT_RUN, "not_yet_run", "not-yet-run"), (GAP_LIMIT, "gap_limit", "gap-limit")' in src, "a continued session keeps its own (the loop of the switches after s087)")
r = subprocess.run([PY, str(HOME / "project/harness/loop.py"), "--help"], capture_output=True, text=True, timeout=120, cwd=HOME / "project/harness", env=env)
say("--not-yet-run" in r.stdout and "--gap-limit" in r.stdout, "loop.py takes --not-yet-run and --gap-limit")
DRIVE = r'''
import sys
sys.path.insert(0, sys.argv[1])
sys.argv = ["loop.py"] + sys.argv[2:]
import loop
class Answer:
    def json(self): return {"data": [{"id": "stand-in"}]}
def nothing_sent(*a, **k):
    if "/models" in str(a[0]) and "endpoints" not in str(a[0]): return Answer()
    raise RuntimeError("the check sends nothing")
loop.requests.get = nothing_sent
loop.requests.post = nothing_sent
loop.main()
'''
nordma = next(p.stem for p in sorted((HOME / "project/briefs").glob("*.json")) if not tools.is_rdma(json.loads(p.read_text())))
for sw in ("--not-yet-run", "--gap-limit"):
    before = set((HOME / "project/sessions").iterdir())
    r = subprocess.run([PY, "-I", "-c", DRIVE, str(HOME / "project/harness"), "--brief", nordma, "--arm", "plain", sw, "on", "--budget", "1"], capture_output=True, text=True,
                       timeout=300, cwd=HOME / "project/harness", env=env)
    left = set((HOME / "project/sessions").iterdir()) - before
    say(r.returncode != 0 and f"{sw} on is for a brief of an RDMA network only" in r.stderr and not left,
        f"{sw} on with {nordma}: refused, no folder left ({r.stderr.strip().splitlines()[-1][:110] if r.stderr.strip() else '-'})")
newer = subprocess.run(["find", *[str(REAL / "sessions" / sid) for sid in SIDS], "-newermt", f"@{int(STARTED) - 1}"], capture_output=True, text=True).stdout.split()
say(not newer, "nothing in the stored sessions s101-s116 written since this check started")
end()
