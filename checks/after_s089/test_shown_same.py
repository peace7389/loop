"""After s089 (2026-12-15): a claim that a reading shows a guess, naming a guess of the SAME answer by the id it was to get, was refused as
"not on record" (s089 N48-N50: Y30 by T47, Y31 by T40, Y32 by T44; never asked again). --shown-same-answer on: such a claim is checked once the
answer's guesses are sorted out, names the id its guess got, and is recorded after it. Off by default. Records and answers only: no draft is read.
    python3 -I test_shown_same.py SCRATCH_DIR
S1  off: s089's last answer of turn 9 (answers.jsonl), sorted out on s089's records before it: the three claims refused with N48-N50's reasons,
    the other six accepted as L4-L9 were (guess, reading), the guesses as recorded (Y30-Y34, the third joined to Y17; the supervisor's
    reading is a stand-in that joins that one, as N51 did, and accepts the rest)
S2  on: the same answer: eight accepted, the two on the answer's recorded guesses marked to be recorded after them; the one named Y32 (by
    position the third new guess, which the supervisor joined to Y17 in s089, N51) refused with that reason, not redirected (the operator,
    2026-12-15); everything else as with off
S3  on: the answer's first new guess left out (no guess text): the claim on it refused, saying it was not accepted; the claim on the second
    new guess names the id that guess got (Y30)
S4  start: loop.py takes the switch; session.json's flags get it; a continued session keeps its own; on without --shown-by-reading is refused;
    the recording keeps a claim on a guess of the answer until its guess is recorded"""
import json, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREE = HERE.parent.parent
REAL = Path("/home/chunguck.kim/project")
PY = "/home/chunguck.kim/miniforge3/bin/python3"
SCR = Path(sys.argv[1]).resolve()
assert "scratch" in str(SCR) or "scr_" in str(SCR)
shutil.rmtree(SCR, ignore_errors=True)
SCR.mkdir(parents=True)
FAILED = []
sys.argv = sys.argv[:1]
sys.path.insert(0, str(TREE / "harness"))
import loop, tools, rdma, records  # noqa: E402


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:70])


# s089's settings that sort_out reads
loop.COMP["on"], loop.COMP["rival"] = True, False
for sw in (loop.IDEAS, loop.LOOK_FOR, loop.SHOWN, loop.TEST_LOOK, loop.CLOSE_BY_IDEA, loop.RUN_START, loop.FINDINGS_ALL, loop.GROUND_RESTATED, loop.FINDINGS_FIRST):
    sw["on"] = True
records.ON["on"] = True
brief = {**tools.load_brief("long-cable-compare-3"), **tools.MANIFEST}
brief["outputs"] = rdma.outputs(brief)
brief["tools"] = rdma.records_told(rdma.tools_told(brief["tools"]))
tools.BRIEF = brief

L = [json.loads(l) for l in open(REAL / "sessions/s089/ledger.jsonl") if l.strip()]
cut = next(i for i, r in enumerate(L) if r["id"] == "D14")   # the last answer of turn 9
base = [r for r in L[:cut] if r["type"] != "draft"]
answer = [json.loads(l) for l in open(REAL / "sessions/s089/answers.jsonl")]
answer = [a["answer"] for a in answer if a["turn"] == 9][-1]
Y = {r["id"]: r["body"] for r in L if r["type"] == "why"}
claims_real = [(r["body"]["guess"], r["body"]["reading"]) for r in L if r["type"] == "shown_by_reading" and r["turn"] == 9]
notes_real = {r["body"]["part"]: r["body"]["reason"] for r in L if r["type"] == "note" and str(r["body"].get("part", "")).startswith("shown_by_reading")}
assert claims_real == [("Y29", "T25"), ("Y12", "T37"), ("Y24", "T45"), ("Y13", "T51"), ("Y27", "T32"), ("Y25", "T22")], claims_real
assert len(notes_real) == 3


JOINED = "r011 is still marking-limited"   # the answer's third guess, which the supervisor joined to Y17 in s089 (N51)


def restated_as(w):   # the restatement s089 recorded for a guess the harness had restated (Y30: its result was empty)
    for b in Y.values():
        if (b.get("restated") or {}).get("was", {}).get("guess") == w.get("guess"):
            return {k: b[k] for k in ("about", "result", "guess", "revises") if k in b}
    return w


def run(same, t=None, name="r.jsonl"):
    loop.SHOWN_SAME["on"] = same
    loop.LEDGER = SCR / name
    loop.LEDGER.write_text("".join(json.dumps(r) + "\n" for r in base))
    ledger = json.loads(json.dumps(base))
    ground = lambda w: ({"records_show": "as cited", "nearest_earlier": "Y17", "defect": "repeats", "because": "as s089's N51", "refuse": False, "warning": False}
                        if str(w.get("guess")).startswith(JOINED) else
                        {"records_show": "as cited", "nearest_earlier": "none", "defect": "none", "because": "", "refuse": False, "warning": False})
    restate = lambda w, why, by: restated_as(w)
    t = loop.lean_fill(json.loads(json.dumps(t or answer)), brief)
    t = loop.findings_first(loop.findings_fill(t), ledger, 9)
    t = loop.findings_in_whys(loop.findings_fill(t), ledger)
    ok, no = loop.sort_out(t, brief, ledger, 0, "free", insist=True, judge=None, supervised=True, ground=ground, short=False, restate=restate)
    return ok, no


def strip(ok):   # the accepted parts without the claims, to compare off and on
    return json.dumps({k: v for k, v in ok.items() if k != "shown"}, sort_keys=True, default=str)


print("S1  OFF: S089'S LAST ANSWER OF TURN 9")
ok0, no0 = run(False)
got0 = [(c["guess"], c["reading"]) for c in ok0["shown"]]
say(got0 == claims_real, f"six claims accepted, as L4-L9 were: {got0}")
ref0 = {p: r for p, r in no0 if p.startswith("shown_by_reading")}
say(ref0 == notes_real, f"three refused with N48-N50's reasons: {sorted(ref0)}")
n0 = sum(r["type"] == "why" for r in base)
say(len(ok0["whys"]) == 5 and [w["guess"] for w in ok0["whys"]] == [Y[f"Y{n0 + i + 1}"]["guess"] for i in range(5)]
    and [j["to"] for j in ok0.get("joined") or []] == ["Y17"],
    f"the guesses as recorded: Y{n0 + 1}-Y{n0 + 5} ({len(ok0['whys'])}), the third joined to Y17 as in s089 ({[j['to'] for j in ok0.get('joined') or []]})")

print("S2  ON: THE SAME ANSWER")
ok1, no1 = run(True, name="r1.jsonl")
got1 = [(c["guess"], c["reading"], bool(c.get("_after_guesses"))) for c in ok1["shown"]]
say(sorted((g, r) for g, r, _ in got1) == sorted(claims_real + [("Y30", "T47"), ("Y31", "T40")]),
    f"eight accepted: {[(g, r) for g, r, _ in got1]}")
say([(g, r) for g, r, a in got1 if a] == [("Y30", "T47"), ("Y31", "T40")] and not any(a for g, r, a in got1 if (g, r) in claims_real),
    "the two on the answer's own recorded guesses, and only they, wait to be recorded after the guesses")
ref1 = {p: r for p, r in no1 if p.startswith("shown_by_reading")}
say(list(ref1) == ["shown_by_reading Y32 by T44"] and "joined to Y17" in ref1["shown_by_reading Y32 by T44"],
    f"the one named Y32 (by position the third new guess, joined to Y17) refused, not redirected (the operator, 2026-12-15): {ref1}")
say([x for x in no0 if not x[0].startswith("shown_by_reading")] == [x for x in no1 if not x[0].startswith("shown_by_reading")],
    f"every other refusal as with off ({len(no1) - len(ref1)})")
say(strip(ok0) == strip(ok1), "every other accepted part as with off")

print("S3  ON: THE FIRST NEW GUESS LEFT OUT")
t = json.loads(json.dumps(answer))
t["whys"][0] = {**t["whys"][0], "guess": ""}
ok2, no2 = run(True, t, "r2.jsonl")
ref2 = {p: r for p, r in no2 if p.startswith("shown_by_reading")}
say(sorted(ref2) == ["shown_by_reading Y30 by T47", "shown_by_reading Y32 by T44"] and "new guess number 1 of this answer, which was not accepted" in ref2["shown_by_reading Y30 by T47"],
    f"the claim on it refused: {ref2}")
got2 = [(c["guess"], c["reading"]) for c in ok2["shown"] if c.get("_after_guesses")]
say(got2 == [("Y30", "T40")] and ok2["whys"][0]["guess"] == Y["Y31"]["guess"] and "joined to Y17" in ref2.get("shown_by_reading Y32 by T44", ""),
    f"the second new guess got Y30, and the claim on it (named Y31) names Y30; the one on the joined guess refused: {got2}")

print("S4  START AND RECORDING")
src = (TREE / "harness/loop.py").read_text()
flags_line = next(l for l in src.splitlines() if '"flags": {"budget": a.budget' in l)
say('**({"shown_same_answer": True} if SHOWN_SAME["on"] else {})' in flags_line and '(SHOWN_SAME, "shown_same_answer", "shown-same-answer")' in src,
    "session.json's flags get shown_same_answer; a continued session keeps its own")
say('ap.error("--shown-same-answer on needs --shown-by-reading on' in src, "on without --shown-by-reading on is refused for a new session")
r = subprocess.run([PY, str(TREE / "harness/loop.py"), "--help"], capture_output=True, text=True, timeout=120, cwd=TREE / "harness")
say("--shown-same-answer" in r.stdout, "loop.py takes --shown-same-answer")
first = src.index('if not c.get("_after_guesses"):')
guesses = src.index('last = append(ledger, turn, "why", last,')
after = src.index('if c.get("_after_guesses"):\n                    append(ledger, turn, "shown_by_reading"')
hyp = src.index('last = append(ledger, turn, "hypothesis", last,')
say(first < guesses < after < hyp, "recording: the claims on older guesses where they were, the claims on the answer's own guesses after its guesses, before its hypotheses")

print("FAILED:" if FAILED else "ALL PASS", *FAILED, sep="\n  " if FAILED else "")
sys.exit(1 if FAILED else 0)
