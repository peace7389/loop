"""Decision 3a of 2026-12-18 (plans/autopilot.md; review F2, F3): --report-lines on (needs --report-tree on and an RDMA brief): "the report gets
one line per setting the session compared: what it gave and why, with its record". The harness works out the settings from the simulations,
lists them (COMPARED) from the turn the budget is used up, and writes what each gave and its records into the report's compared; the researcher
writes each setting as listed and why. Stored records and answers only: no draft is read, nothing is simulated, no model is called.
    python3 -I test_report_lines.py SCRATCH_DIR
RL1  the list each of s101-s116 gets at its report: every run that differs from the brief's defaults in exactly one line, each number and record
     as its simulation record holds it, at most 12 lines; printed in full for s105, s110 and s103 (the hold-out)
RL2  off, byte for byte against the bundle's loop.py (two subprocesses, the same stored inputs): the instructions and answer format of s116's
     and s115's setups; sort_out on each session's stored last report (last turn and ordinary turn, both attempts) and what the harness adds;
     the turn's text changes only by lines_part, which is "" in every mode
RL3  on, each stored last report (it has no compared): refused at the last turn's first attempt and asked once more (LAST_REPORT), kept at the
     second with LAST_TRY's note; its compared filled in from the records (why empty); the harness's additions made: no report is lost
RL4  on, the same reports with correct lines (setting as listed, a why): accepted at the first attempt; a setting written other ways is matched;
     gave and records copied right, or rounded, are accepted; the report gets gave and records from the records
RL5  on, faults caught (s105): a wrong record, a wrong number, a missing, unknown or doubled line, an empty why, an S id not on record, no list,
     and another fault said together with it; an ordinary turn refuses both attempts; a last turn keeps the second, numbers and records the harness's
RL6  the turn's part: off "" in every mode; on only from the budget's end (free turns and the last), the header and the numbered lines
RL7  on: item 7 names compared once and nothing else changes; the format: compared before recommendation, a line needs setting and why; the
     instructions with the bundle's switches on (s116's flags, --shown-same-answer, --keep-open, --report-lines): within 10,500
RL8  the blind scorer's input (checks/autopilot/build_blind.py, read as source; its output folder is not opened): compared is one of the parts it
     takes; a stored report without it gives the same parts as before
RL9  start and recording: loop.py takes --report-lines; on needs --report-tree on and an RDMA brief; session.json's flags get it; a continued
     session keeps its own; the loop fills compared in before the tree's additions, and a fault there only notes"""
import ast, json, os, re, shutil, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "after_s088"))
import common  # noqa: E402
from common import say, end, texts, REAL, TREE, PY  # noqa: E402

SIDS = [f"s{n}" for n in range(101, 117)]
SHOW = ("s105", "s110", "s103")
EXTRA = {"number_context": "NUMBER_CONTEXT", "untested_label": "UNTESTED_LABEL", "prediction_source": "PRED_SOURCE", "idle_note": "IDLE_NOTE",
         "one_name": "ONE_NAME", "shown_same_answer": "SHOWN_SAME", "keep_open": "KEEP_OPEN", "untested_list": "UNTESTED_LIST"}
SKIP = shutil.ignore_patterns("*.csv", "drafts.jsonl", "calls.jsonl", "live_call.json", "supervisor.jsonl", "probes.jsonl")   # what the checks never read


def stored(loop, tools, rdma, records, sid, copy=True):
    """A stored session as its last turn saw it: its switches as its flags say, its ledger before the report (draft records left out), the report as
    the researcher gave it (answers.jsonl, the last one): (meta, ledger, given, brief). copy: copy its folder again (else the copy there is used)."""
    dst = tools.SESSIONS / sid
    if copy or not dst.is_dir():
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(REAL / "sessions" / sid, dst, ignore=SKIP)
    meta = json.loads((dst / "session.json").read_text())
    fl = meta.get("flags", {})
    for k, name in {**common.FLAG_SWITCH, **EXTRA}.items():
        if hasattr(loop, name):
            getattr(loop, name)["on"] = bool(fl.get(k))
    loop.PRED_SOURCE["sent"] = False
    loop.COMP["on"], loop.COMP["rival"] = True, not fl.get("no_rival")
    records.ON["on"] = bool(fl.get("records"))
    loop.FIXED.update(on=bool(fl.get("change_fixed")), open=loop.fixed_open(meta["given"]) if meta.get("given") else fl.get("fixed_open") or {})
    brief = {**tools.load_brief(meta["brief"]), **tools.MANIFEST}
    brief["outputs"] = rdma.outputs(brief)
    tools.BRIEF, tools.SESSION = brief, dst
    led = [r for r in (json.loads(l) for l in (dst / "ledger.jsonl").read_text().splitlines() if l.strip()) if r["type"] != "draft"]
    led = led[:next(i for i, r in enumerate(led) if r["type"] == "report")]
    given = [a["answer"]["report"] for a in (json.loads(l) for l in (REAL / "sessions" / sid / "answers.jsonl").read_text().splitlines() if l.strip())
             if isinstance((a.get("answer") or {}).get("report"), dict)][-1]
    return meta, led, given, brief


def attempt(loop, led, brief, report, mode, second):
    t = loop.lean_fill({"report": json.loads(json.dumps(report)), "done": True}, brief)
    ok, no = loop.sort_out(t, brief, led, 0, mode=mode, insist=False, supervised=True, second=second)
    return ok, no, [w for part, w in no if part == "report"]


def digest(harness, home, out):
    """RL2, in a subprocess: what the code in harness gives on the stored inputs, every switch as stored (--report-lines never named)."""
    h = Path(home)
    shutil.rmtree(h, ignore_errors=True)
    (h / "project/sessions").mkdir(parents=True)
    (h / "project/checks/sessions").mkdir(parents=True)
    shutil.copytree(harness, h / "project/harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
    shutil.copytree(REAL / "briefs", h / "project/briefs")
    os.environ["HOME"] = str(h)
    sys.path.insert(0, str(h / "project/harness"))
    sys.argv = sys.argv[:1]
    import loop, tools, rdma, records  # noqa: E401
    d = {}
    for sid in ("s116", "s115"):
        sc, sent, _ = texts(loop, tools, rdma, sid, extra=("SHOWN_SAME", "KEEP_OPEN"))
        d[f"texts {sid}"] = [json.dumps(sc, sort_keys=True), sent]
        loop.SHOWN_SAME["on"] = loop.KEEP_OPEN["on"] = False
    for sid in SIDS:
        meta, led, given, brief = stored(loop, tools, rdma, records, sid)
        for mode, second in (("budget", False), ("budget", True), (None, False), (None, True)):
            ok, no, _ = attempt(loop, led, brief, given, mode, second)
            d[f"{sid} {mode} {second}"] = json.dumps([ok, no, loop.report_asked_again(ok, no, mode, int(second))], sort_keys=True, default=str)
            if ok.get("report") is not None:
                d[f"{sid} {mode} {second} added"] = json.dumps(loop.tree_in_report(ok["report"], led, brief), sort_keys=True, default=str)
    Path(out).write_text(json.dumps(d))


if len(sys.argv) > 2 and sys.argv[2] == "--digest":
    digest(*sys.argv[3:6])
    sys.exit(0)

SCR = Path(sys.argv[1]).resolve()
loop, tools, rdma = common.setup(sys.argv[1])
import records  # noqa: E402

print("RL1  THE LIST AT THE REPORT, S101-S116")
DATA = {}
for sid in SIDS:
    meta, led, given, brief = stored(loop, tools, rdma, records, sid)
    ls = loop.compared_list(led, brief)
    DATA[sid] = (meta, led, given, brief, ls)
    m = loop.lines_measure(brief)
    first = {}
    for r in led:
        if r["type"] == "simulation" and type((r["body"].get("metrics") or {}).get(m)) in (int, float):
            first.setdefault(r["body"]["run_id"], r)
    differs = {r["id"] for r in first.values() if r["body"].get("fixed_changed")
               or any(not loop.same_value(r["body"]["params"].get(k), s["default"]) for k, s in brief["knobs"].items())}
    listed = [s for L in ls for s in L["records"]]
    ref = set(listed) - differs   # the brief's defaults at the brief's length: only as the length line's reference
    by = {r["id"]: r for r in led}
    bad = []
    for L in ls:
        if not L["gave"].startswith(m + " "):
            bad.append(f"{L['setting']}: no measure")
            continue
        es = L["gave"][len(m) + 1:].split("; ")
        for e, s in zip(es, L["records"]):
            g = re.fullmatch(r"(\S+)(?: at (.+))? \((S\d+)\)", e)
            if not g or g.group(3) != s or g.group(1) != f"{by[s]['body']['metrics'][m]:.3g}" or by[s]["body"]["run_id"] not in L["runs"]:
                bad.append(f"{L['setting']}: {e}")
        if len(es) != len(L["records"]):
            bad.append(f"{L['setting']}: {len(es)} entries, {len(L['records'])} records")
    say(len(listed) == len(set(listed)) and differs <= set(listed) and not bad and len(ls) <= loop.LINES_MOST
        and (not ref or (ls[0]["setting"] == "crossSiteKm" and ref <= set(ls[0]["records"]))),
        f"{sid} ({meta['brief']}): {len(ls)} lines hold the {len(differs)} runs that differ from the defaults, each once"
        f"{f', and {sorted(ref)} (the defaults at the brief length) beside the other lengths' if ref else ''}; every number and record as stored{f' (wrong: {bad})' if bad else ''}")
for sid in SHOW:
    print(f"      {sid}'s list:")
    for i, L in enumerate(DATA[sid][4], 1):
        print(f"        {i}. {L['setting']}: {L['gave']}")
n_lines = [len(DATA[s][4]) for s in SIDS]
print(f"      lines per session: {dict(zip(SIDS, n_lines))}")

print("RL2  OFF: BYTE FOR BYTE AGAINST THE BUNDLE'S LOOP.PY")
hs = subprocess.run(["git", "-C", str(TREE), "log", "--format=%H", "-S", 'REPORT_LINES = {"on": False}', "--", "harness/loop.py"], capture_output=True, text=True).stdout.split()
base = f"{hs[-1]}^" if hs else "HEAD"   # the commit before --report-lines came (HEAD while it is not committed yet)
old_src = subprocess.run(["git", "-C", str(TREE), "show", f"{base}:harness/loop.py"], capture_output=True, text=True).stdout
before = SCR / "before_harness"
shutil.copytree(TREE / "harness", before, ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
(before / "loop.py").write_text(old_src)
say("REPORT_LINES" not in old_src and len(old_src) > 100000, f"the loop.py before: {base} ({len(old_src):,} characters, no REPORT_LINES)")
got = {}
for name, hd in (("before", before), ("after", TREE / "harness")):
    out = SCR / f"digest_{name}.json"
    r = subprocess.run([PY, "-I", str(Path(__file__).resolve()), str(SCR), "--digest", str(hd), str(SCR / f"home_{name}"), str(out)],
                       capture_output=True, text=True, timeout=1800, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    if r.returncode or not out.is_file():
        print(r.stdout[-1500:], r.stderr[-3000:])
    got[name] = json.loads(out.read_text()) if out.is_file() else {}
a, b = got["before"], got["after"]
diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
n_acc = sum(1 for k in a if k.endswith("added"))
say(a and a == b, f"{len(a)} outputs equal ({n_acc} reports with the harness's additions; the instructions and format of s116's and s115's setups)"
    + (f"; differ: {diff[:6]}" if diff else ""))
for sid in ("s116", "s115"):
    say(a.get(f"texts {sid}") == b.get(f"texts {sid}"), f"{sid}'s setup: instructions ({len((b.get(f'texts {sid}') or ['', ''])[1]):,} characters) and format as before")
new_src = (TREE / "harness/loop.py").read_text()
ul_new = [l for l in new_src.splitlines() if "SIMULATION BUDGET: " in l and l.lstrip().startswith("user = findings_block")]
ul_old = [l for l in old_src.splitlines() if "SIMULATION BUDGET: " in l and l.lstrip().startswith("user = findings_block")]
other = "{not_run_part(ledger, brief, mode)}"   # the bundle's --not-yet-run (its own check: test_turn_lines.py), merged beside it
say(len(ul_new) == 1 == len(ul_old) and ul_new[0].replace("{lines_part(ledger, brief, mode)}", "", 1).replace(other, "", 1) == ul_old[0] and ul_new[0].count("lines_part(") == 1,
    "the turn's text: the one change is {lines_part(ledger, brief, mode)} before the budget" + (" (beside --not-yet-run's part)" if other in ul_new[0] else ""))
loop.REPORT_LINES["on"] = False
say(all(loop.lines_part(DATA["s105"][1], DATA["s105"][3], md) == "" for md in (None, "free", "budget", "report")), "off: lines_part is \"\" in every mode")

print("RL3  ON: EACH STORED LAST REPORT, WHICH HAS NO COMPARED")
for sid in SIDS:
    meta, led, given, brief, ls = DATA[sid]
    stored(loop, tools, rdma, records, sid, copy=False)   # its switches again
    loop.REPORT_LINES["on"] = False
    ok0, no0, w0 = attempt(loop, led, brief, given, "budget", False)
    loop.REPORT_LINES["on"] = True
    ok1, no1, w1 = attempt(loop, led, brief, given, "budget", False)
    asked = loop.report_asked_again(ok1, no1, "budget", 0)
    ok2, no2, w2 = attempt(loop, led, brief, given, "budget", True)
    kept = ok2.get("report")
    filled = loop.lines_in_report(kept, led, brief) if kept else {}
    want = [{"setting": L["setting"], "gave": L["gave"], "why": "", "records": L["records"]} for L in ls]
    try:
        added = loop.tree_in_report(filled, led, brief) if kept else {}
    except Exception as e:   # LAST_TRY's report without what the additions read (the loop keeps it without them)
        added = {"added": {"not_added": type(e).__name__}}
    say(ok1.get("report") is None and w1 and "report.compared must be a list" in w1[0] and asked and kept is not None and not w2
        and "report.compared must be a list" in (ok2.get("report_note") or "") and filled.get("compared") == want and "added" in added,
        f"{sid}: off {'accepted' if ok0.get('report') is not None else 'refused (' + w0[0][:60] + ')'}; on: first attempt refused"
        f"{' (with its own fault first: ' + w1[0][:50] + '...)' if w1 and not w1[0].startswith('report.compared') else ''}, asked again {asked}; "
        f"second kept with the note; compared {len(want)} lines from the records, why empty")
    DATA[sid] = (meta, led, given, brief, ls, ok0.get("report") is not None)

print("RL4  ON: CORRECT LINES")
WHY = "The records of this setting show it (one sentence)."
for sid in SIDS:
    meta, led, given, brief, ls, ok_off = DATA[sid]
    stored(loop, tools, rdma, records, sid, copy=False)
    loop.REPORT_LINES["on"] = True
    good = {**given, "compared": [{"setting": L["setting"], "why": f"{WHY[:-1]} {i}."} for i, L in enumerate(ls, 1)]}
    res = [attempt(loop, led, brief, good, md, False) for md in ("budget", None)]
    filled = loop.lines_in_report(res[0][0]["report"], led, brief) if res[0][0].get("report") else {}
    say(not ok_off or (all(ok.get("report") is not None and not w for ok, _, w in res) and filled.get("compared") ==
                       [{"setting": L["setting"], "gave": L["gave"], "why": f"{WHY[:-1]} {i}.", "records": L["records"]} for i, L in enumerate(ls, 1)]),
        f"{sid}: {len(ls)} lines accepted at the first attempt (last turn and ordinary turn); the report gets gave and records from the records"
        if ok_off else f"{sid}: its stored report has a fault of its own at the first attempt (not this check's case)")
meta, led, given, brief, ls, _ = DATA["s105"]
stored(loop, tools, rdma, records, "s105", copy=False)
loop.REPORT_LINES["on"] = True
L_ = {L["setting"]: L for L in ls}
GOOD = [{"setting": L["setting"], "why": f"Reason {i}."} for i, L in enumerate(ls, 1)]


def with_line(which, **k):
    return {**given, "compared": [{**x, **k} if x["setting"] == which else x for x in GOOD]}


variants = {"numbered (\"5. ccMode = dctcp\")": with_line("ccMode=dctcp", setting="5. ccMode = dctcp"),
            "with a colon (\"ccMode: dctcp\")": with_line("ccMode=dctcp", setting="ccMode: dctcp"),
            "the whole list line": with_line("ccMode=dctcp", setting="ccMode=dctcp: " + L_["ccMode=dctcp"]["gave"]),
            "the parts in another order": with_line("routing=ecmp, ccMode=dctcp", setting="ccMode=dctcp, routing=ecmp"),
            "a value beside it (\"minRateMbps=20000\")": with_line("minRateMbps", setting="minRateMbps=20000"),
            "gave and records copied": {**given, "compared": [{**x, "gave": L_[x["setting"]]["gave"], "records": L_[x["setting"]]["records"]} for x in GOOD]},
            "gave rounded (\"0.80\")": with_line("ccMode=dctcp", gave="0.80 at 1000 km"),
            "a setting beside it rounded (\"ewmaGain 0.004\")": with_line("minRateMbps", gave="0.822 at 8000, ewmaGain 0.004 (S11)"),
            "a run's later record (S13 for r003)": with_line("crossSiteKm", records=["S13"])}
for name, rep in variants.items():
    ok, no, w = attempt(loop, led, brief, rep, "budget", False)
    f = loop.lines_in_report(ok["report"], led, brief) if ok.get("report") else {}
    say(ok.get("report") is not None and not w and [x["gave"] for x in f["compared"]] == [L["gave"] for L in ls] and [x["why"] for x in f["compared"]] == [x["why"] for x in GOOD],
        f"s105, a setting {name}: accepted, the line matched ({w[0][:80] if w else 'no refusal'})")

print("RL5  ON: FAULTS CAUGHT (S105)")
drop = lambda s: {**given, "compared": [x for x in GOOD if x["setting"] != s]}
CASES = [("a wrong record", with_line("ccMode=dctcp", records=["S2"]), "ccMode=dctcp: its records are S5, not S2"),
         ("a wrong number", with_line("ccMode=dctcp", gave="goodput_frac 0.95 at 1000 km (S5)"), "ccMode=dctcp gave goodput_frac 0.796 at 1000 km (S5), not 0.95"),
         ("a missing line", drop("ccMode=hpcc"), "no line for ccMode=hpcc"),
         ("an unknown line", {**given, "compared": GOOD + [{"setting": "pfc=off", "why": "x"}]}, "'pfc=off' is not a setting under COMPARED"),
         ("a doubled line", {**given, "compared": GOOD + [GOOD[3]]}, f"{GOOD[3]['setting']} has more than one line"),
         ("an empty why", with_line("routing=ecmp", why=" "), "routing=ecmp needs its why"),
         ("an S id not on record", with_line("ccMode=timely", why="S99 shows timely's early drops."), "ccMode=timely: its why names S99, not on record"),
         ("no list", {k: v for k, v in given.items() if k != "compared"}, "report.compared must be a list"),
         ("another fault with it", {**drop("ccMode=hpcc"), "surprise": "The default gives 0.758 at 1,000 km. At 1 km it gives 0.951."},
          "report.surprise must be two sentences that name its finding")]
for name, rep, want in CASES:
    r = {}
    for md, sec in ((None, False), (None, True), ("budget", False), ("budget", True)):
        r[(md, sec)] = attempt(loop, led, brief, rep, md, sec)
    o0, o1, l0, l1 = r[(None, False)], r[(None, True)], r[("budget", False)], r[("budget", True)]
    kept = l1[0].get("report")
    f = loop.lines_in_report(kept, led, brief) if kept else {}
    by = {x["setting"]: x for x in f.get("compared") or []}
    same = all(by.get(L["setting"], {}).get("gave") == L["gave"] and by.get(L["setting"], {}).get("records") == L["records"] for L in ls)
    both = name != "another fault with it" or " Also: report.compared: no line for ccMode=hpcc" in (l0[2] or [""])[0]
    say(all(x[0].get("report") is None and x[2] and want in x[2][0] for x in (o0, o1, l0)) and loop.report_asked_again(l0[0], l0[1], "budget", 0)
        and kept is not None and want in (l1[0].get("report_note") or "") and same and both,
        f"{name}: refused in an ordinary turn (both attempts) and at the last turn's first ({(l0[2] or ['-'])[0][:120]}...); kept at the second with the note; "
        f"compared's numbers and records the harness's")
f = loop.lines_in_report({**given, "compared": [1, None, {"setting": 5}, "ccMode=hpcc", {"setting": "ccMode=hpcc", "why": "  early   drops "}]}, led, brief)
say(len(f["compared"]) == len(ls) + 4 and next(x for x in f["compared"] if x["setting"] == "ccMode=hpcc")["why"] == "early drops"
    and all(x["gave"] == "" and x["records"] == [] for x in f["compared"][len(ls):]), "a kept report with lines of any shape: filled without a fault, what is no line of the list kept at the end without numbers")

print("RL6  THE TURN'S PART")
loop.REPORT_LINES["on"] = True
parts = {md: loop.lines_part(led, brief, md) for md in (None, "free", "budget", "report")}
body = [l for l in parts["budget"].splitlines()[1:] if l]
say(parts[None] == "" and parts["free"] == parts["budget"] == parts["report"] and parts["budget"].startswith(loop.LINES_HEAD)
    and body == [f"{i}. {L['setting']}: {L['gave']}" for i, L in enumerate(ls, 1)] and parts["budget"].endswith("\n\n"),
    f"on: none in an ordinary turn; in the free turns and the last: the header and {len(body)} lines ({len(parts['budget']):,} characters)")
base0 = [r for r in led if r["type"] != "simulation" or r["id"] == "S0"]
say(loop.lines_part(base0, brief, "budget") == loop.LINES_NONE, "a session that ran only the brief's defaults: \"no simulation differs\"")
print("      s105's part in its last turn:\n" + "\n".join("        " + l for l in parts["budget"].splitlines()[:3]) + "\n        ...")

print("RL7  THE INSTRUCTIONS AND THE FORMAT")
loop.REPORT_LINES["on"] = False
sc0, s0, _ = texts(loop, tools, rdma, "s116", extra=("SHOWN_SAME", "KEEP_OPEN"))
sc1, s1, _ = texts(loop, tools, rdma, "s116", extra=("SHOWN_SAME", "KEEP_OPEN", "REPORT_LINES"))
rp_of = lambda sc: next(x for x in sc["properties"]["report"]["anyOf"] if x.get("type") == "object")
p0, p1 = list(rp_of(sc0)["properties"]), list(rp_of(sc1)["properties"])
say(s1.count(loop.LINES_ITEM_NEW) == 1 and s1.replace(loop.LINES_ITEM_NEW, loop.LINES_ITEM_OLD) == s0, "item 7 names compared once; nothing else in the instructions changes")
it = rp_of(sc1)["properties"].get("compared", {}).get("items", {})
say("compared" not in p0 and [x for x in p1 if x != "compared"] == p0 and p1.index("compared") == p1.index("recommendation") - 1
    and "compared" in rp_of(sc1)["required"] and it.get("required") == ["setting", "why"] and set(it.get("properties", {})) == {"setting", "why", "gave", "records"},
    f"the format: {p1}; a line requires setting and why (gave and records may be left out)")
say(len(s1) <= 10500, f"the instructions with the bundle's switches: {len(s0):,} -> {len(s1):,} characters (+{len(s1) - len(s0)}); within 10,500")
loop.REPORT_LINES["on"] = False
sc2, s2, _ = texts(loop, tools, rdma, "s116", extra=("SHOWN_SAME", "KEEP_OPEN", "REPORT_LINES", "PRED_SOURCE"))
say(s2.count(loop.LINES_ITEM_NEW) == 1 and s2.count(loop.TREE_ITEM_SOURCE_NEW) == 1 and len(s2) <= 10500,
    f"with --prediction-source on too (off in the kept setup): both parts of item 7 once, {len(s2):,} characters")
for k in ("SHOWN_SAME", "KEEP_OPEN", "REPORT_LINES", "PRED_SOURCE"):
    getattr(loop, k)["on"] = False

print("RL8  THE BLIND SCORER'S INPUT")
bsrc = (TREE / "checks/autopilot/build_blind.py").read_text()
mod = ast.parse(bsrc)
TREE_KEYS = next(ast.literal_eval(n.value) for n in mod.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "TREE")
OLD_KEYS = tuple(k for k in TREE_KEYS if k != "compared")
say('keys = TREE if "tree" in rep else OLD' in bsrc and 'if v not in (None, "", [], {}):' in bsrc and TREE_KEYS.index("compared") == TREE_KEYS.index("lesson") + 1,
    f"build_blind.py takes {TREE_KEYS} from a report of the new form")


def parts_of(rep, keys):   # build_blind.py's choice of the report's parts (as it is written there)
    mine = {}
    for k in keys:
        v = rep.get(k)
        if k == "claims" and isinstance(v, list):
            v = [{kk: vv for kk, vv in c.items() if kk != "rulings"} for c in v if isinstance(c, dict)]
        if k == "prediction" and isinstance(v, dict):
            v = {kk: vv for kk, vv in v.items() if kk not in ("from", "how")}
        if k == "open_questions":
            v = list(v or []) + list(rep.get("settled_by_another_test") or [])
        if v not in (None, "", [], {}):
            mine[k] = v
    return mine


same = [sid for sid in SIDS if parts_of(json.loads((REAL / "sessions" / sid / "report.json").read_text()), TREE_KEYS)
        == parts_of(json.loads((REAL / "sessions" / sid / "report.json").read_text()), OLD_KEYS)]
say(same == SIDS, f"the stored reports of s101-s116 (no compared): the same parts as before ({len(same)} of {len(SIDS)})")
filled = loop.lines_in_report({**given, "compared": GOOD}, led, brief)
blind = parts_of(filled, TREE_KEYS)
say(blind.get("compared") == filled["compared"] and list(blind).index("compared") == list(blind).index("lesson") + 1,
    f"a report with compared: the scorer gets its {len(blind['compared'])} lines, each with setting, gave, why and records ({json.dumps(blind['compared'][3])[:150]}...)")

print("RL9  START AND RECORDING")
r = subprocess.run([PY, str(TREE / "harness/loop.py"), "--help"], capture_output=True, text=True, timeout=120, cwd=TREE / "harness")
say("--report-lines" in r.stdout, "loop.py takes --report-lines")
two = {**tools.load_brief("two-hosts-open-2"), **tools.MANIFEST}
say(loop.lines_refused(False, brief) == "--report-lines on needs --report-tree on (its compared is a part of the new final report)"
    and "RDMA network only" in (loop.lines_refused(True, two) or "") and loop.lines_refused(True, brief) is None,
    "on: refused without --report-tree on, refused for a brief that is not an RDMA network, taken otherwise")
src = new_src
flags_line = next(l for l in src.splitlines() if '"flags": {"budget": a.budget' in l)
blk = src[src.index("# decision 3a of 2026-12-18: a new session takes --report-lines"):src.index('REPORT_LINES["on"] = rl_on')]
say('**({"report_lines": True} if REPORT_LINES["on"] else {})' in flags_line and '.get("report_lines", False)) if was else None' in blk and "does not apply to it" in blk
    and "(tools.SESSION / \"runs\").rmdir()" in blk and src.index('REPORT_TREE["on"] = tree_on') < src.index('REPORT_LINES["on"] = rl_on') < src.index("schema, system = built_texts(schema, system, brief, arm"),
    "session.json's flags get report_lines; a continued session keeps its own; a refused start leaves no folder; set before the texts are built")
fill_at, tree_at = src.index("report = lines_in_report(report, ledger, brief)"), src.index("report = tree_in_report(report, ledger, brief)")
seg = src[fill_at - 200:fill_at + 400]
say(fill_at < tree_at and 'if REPORT_LINES["on"]:' in seg and "except Exception as e:" in seg and "kept as written" in seg,
    "the loop fills compared in before the tree's additions; a fault there writes a note and keeps the report")
end()
