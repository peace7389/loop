"""A reading on record may show a guess holds (2026-12-13, --shown-by-reading; plans/2026-12-13-four-changes.md, change 3): checks before any session.
    python3 -I test_shown.py SCRATCH_DIR [BASE]      (BASE: the commit the branch starts from, default ba9a9b7)
S1  off: on every brief, in every arm and mode, the instructions, the answer format and the tools' lines are the base's, byte for byte
S2  on: the instructions get one sentence after the ideas' sentences, the answer format shown_by_reading after drop; without ideas, nothing
S3  start: --shown-by-reading on without --ideas on is refused and leaves no folder; session.json's flags get shown_by_reading
S4  the server: shown_by_reading true with ideas sends --shown-by-reading on; left out nothing; "on" or without ideas refused; a continued
    session never gets it (and the same for run_start, change 4)
S5  the answer (sort_out), on s085's ledger: a claim accepted; refused: not a guess, a guess given up, not a reading, no sentence, the same pair
    twice, the last turn's report-only answer; off: the field is not read
S6  the look: the claims asked in the supervisor's look after a reply (the same call, its answer format with readings); the answers recorded
    (a review each, gate shown_by_reading, parent the claim); an unanswered or unreadable answer leaves its claim waiting for the next look
S7  the ideas: Y3 (its only hypothesis H4 given up in s085 as "already readable" from T5) stands as shown by a reading; a reading that shows a
    guess wrong: contradicted by a reading; with the second look on, the later of a whole-idea look and an agreed reading decides; a no leaves it
    not tested, with the answer in its line; given up still comes first; the report: shown_by and each reading named, a claim never answered
    "claimed, not checked"; off: the standings as before
S8  the ledger as the agents read it: the claim and the answer, for the researcher and for the supervisor
S9  a scripted session (real ns-3, two-hosts-open-2, no rival): a claim in turn 2 is answered in that turn's look; the next request lists
    the idea as shown by the reading; a claim in the last turn (no look after it) is "claimed, not checked" in the report"""
import json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREE = HERE.parent.parent
REAL = Path("/home/chunguck.kim/project")
PY = "/home/chunguck.kim/miniforge3/bin/python3"
SCR = Path(sys.argv[1]).resolve()
BASE = sys.argv[2] if len(sys.argv) > 2 else "ba9a9b7"
assert "scratch" in str(SCR)
shutil.rmtree(SCR, ignore_errors=True)
FAILED = []


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:70])


def home(name, harness_from):
    h = SCR / name
    (h / "project/sessions").mkdir(parents=True)
    (h / "project/checks/sessions").mkdir(parents=True)
    if harness_from == "tree":
        shutil.copytree(TREE / "harness", h / "project/harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
    else:
        (h / "project/harness").mkdir()
        subprocess.run(f"git -C {REAL} archive {harness_from} harness | tar -x -C {h / 'project'}", shell=True, check=True)
    shutil.copytree(REAL / "briefs", h / "project/briefs")
    os.symlink(REAL / "ns-3.49", h / "project/ns-3.49")
    return h


def texts(h):
    r = subprocess.run([PY, "-I", str(TREE / "checks/records/texts.py"), str(h / "texts.json")], env={**os.environ, "HOME": str(h), "PYTHONDONTWRITEBYTECODE": "1"},
                       capture_output=True, text=True, timeout=2400)
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-3000:])
    return json.loads((h / "texts.json").read_text())


if "--no-s1" not in sys.argv:
    print("S1  OFF: THE SAME AS THE BASE")
    bo, off = texts(home("base", BASE)), texts(home("tree", "tree"))
    diff = [k for k in bo if bo[k] != off.get(k)]
    say(set(bo) == set(off) and not diff, f"{len(off)} texts (every brief, arm, rival or not, ideas, look-for, records) are the base's, byte for byte"
        + (f"; differ: {diff[:4]}" if diff else "") + f" ({sum(1 for v in off.values() if 'not_built' in v)} not built in both)")
src = (TREE / "harness/loop.py").read_text()

print("S3  START")
h3 = home("start", "tree")
env3 = {**os.environ, "HOME": str(h3), "PYTHONDONTWRITEBYTECODE": "1"}
r = subprocess.run([PY, str(h3 / "project/harness/loop.py"), "--brief", "long-cable-compare-3", "--arm", "supervised", "--no-rival", "on", "--ideas", "off", "--shown-by-reading", "on", "--budget", "1"],
                   env=env3, capture_output=True, text=True, timeout=300, cwd=h3 / "project/harness")
say(r.returncode != 0 and "--shown-by-reading on needs --ideas on" in r.stderr and not any((h3 / "project/sessions").iterdir()), "--shown-by-reading on without --ideas on: refused, no folder left")
flags_line = next(l for l in src.splitlines() if '"flags": {"budget": a.budget' in l)
say('**({"shown_by_reading": True} if shown_on else {})' in flags_line and '**({"run_start": True} if RUN_START["on"] else {})' in flags_line,
    "session.json's flags get shown_by_reading and run_start when they are on (the flags line)")

print("S4  THE SERVER")
probe = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import control
class P:
    pid = 1
    def poll(self): return 0
got = []
control.subprocess.Popen = lambda cmd, **k: (got.append(cmd), P())[1]
out = {}
base = {"brief": "long-cable-compare-3", "arm": "supervised", "no_rival": True, "ideas": True}
for name, body in (("on", {**base, "shown_by_reading": True}), ("left out", base), ("not a boolean", {**base, "shown_by_reading": "on"}),
                   ("without ideas", {**base, "ideas": False, "shown_by_reading": True}), ("continued", {**base, "shown_by_reading": True, "session": "s084"}),
                   ("rs on", {**base, "run_start": True}), ("rs not a boolean", {**base, "run_start": "on"}), ("rs continued", {**base, "run_start": True, "session": "s084"}),
                   ("all", {**base, "test_look": True, "shown_by_reading": True, "run_start": True, "look_for": True, "picture": True, "change_fixed": True})):
    got.clear()
    try:
        control.start_session(body, who="test")
        out[name] = {"cmd": got[0] if got else None}
    except control.Refused as e:
        out[name] = {"refused": [e.args[0], str(e.args[1])[:160]] if len(e.args) > 1 else str(e)}
    control.STARTED.clear(); control.SESSION.clear()
print(json.dumps(out))
'''
h4 = home("server", "tree")
shutil.copytree(REAL / "sessions/s084", h4 / "project/sessions/s084", ignore=shutil.ignore_patterns("runs"))
r = subprocess.run([PY, "-I", "-c", probe, str(h4 / "project/harness")], cwd=h4 / "project/harness", env={**os.environ, "HOME": str(h4), "PYTHONDONTWRITEBYTECODE": "1"},
                   capture_output=True, text=True, timeout=120)
try:
    o = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    print(r.stdout[-1500:], r.stderr[-2500:])
    o = {}
cmd = lambda k: " ".join((o.get(k) or {}).get("cmd") or [])
say("--shown-by-reading on" in cmd("on") and "--ideas on" in cmd("on"), "shown_by_reading true: --shown-by-reading on (with --ideas on)")
say(cmd("left out") and "--shown-by-reading" not in cmd("left out") and "--run-start" not in cmd("left out"), "left out: neither switch")
for k in ("not a boolean", "without ideas", "rs not a boolean"):
    say("refused" in (o.get(k) or {}), f"{k}: refused " + str((o.get(k) or {}).get("refused"))[:110])
say(cmd("continued") and "--shown-by-reading" not in cmd("continued"), "a continued session never gets --shown-by-reading")
say("--run-start on" in cmd("rs on"), "run_start true: --run-start on")
say(cmd("rs continued") and "--run-start" not in cmd("rs continued"), "a continued session never gets --run-start")
want = ["--no-rival on", "--ideas on", "--test-look on", "--shown-by-reading on", "--run-start on", "--look-for on", "--picture on", "--change-fixed on"]
say(all(w in cmd("all") for w in want), "the next session's line (all eight): " + " ".join(w.split()[0] for w in want if w in cmd("all")))

print("S2  ON: THE INSTRUCTIONS AND THE ANSWER FORMAT")
h5 = home("call", "tree")
S5 = h5 / "project/sessions/sX"
S5.mkdir()
os.symlink(REAL / "sessions/s085/runs", S5 / "runs")
FULL = [json.loads(l) for l in (REAL / "sessions/s085/ledger.jsonl").read_text().splitlines() if l.strip()]
os.environ["HOME"] = str(h5)
sys.path.insert(0, str(h5 / "project/harness"))
sys.argv = sys.argv[:1]
import loop, rdma, tools  # noqa: E402
tools.SESSION = S5
loop.LEDGER = S5 / "ledger.jsonl"   # append() writes each record there too, as in a session
H = tools.HARNESS


import records  # noqa: E402


def built(bid, ideas, shown, arm="supervised", rival=False, look_for=True, rec=False):
    loop.COMP["on"], loop.COMP["rival"] = arm == "supervised", rival
    loop.IDEAS["on"], loop.LOOK_FOR["on"], loop.SHOWN["on"] = ideas, look_for, shown
    brief = {**tools.load_brief(bid), **tools.MANIFEST}
    if tools.is_rdma(brief):
        brief["outputs"] = rdma.outputs(brief); brief["tools"] = rdma.tools_told(brief["tools"])
    schema = loop.answer_format(json.loads((H / "schema.json").read_text()), brief)
    if rec:   # as loop.main: --records on is read after the answer format is fitted
        records.ON["on"] = True
        brief["tools"] = rdma.records_told(brief["tools"])
    try:
        return loop.built_texts(schema, (H / "prompt.txt").read_text(), brief, arm, arm == "supervised", loop.SHORT_FORMAT and arm == "hypotheses", rival=rival)
    finally:
        loop.SHOWN["on"] = False
        records.ON["on"] = False


for bid in ("long-cable-compare-3", "two-hosts-open-2"):
    y0, s0 = built(bid, True, False)
    y1, s1 = built(bid, True, True)
    say(s1 == s0.replace(loop.SHOWN_AFTER, loop.SHOWN_AFTER + loop.SHOWN_TEXT) and s1.count(loop.SHOWN_TEXT) == 1 and s0.count(loop.SHOWN_AFTER) == 1,
        f"{bid}: the instructions get the one sentence after the ideas' sentences ({len(s0)} -> {len(s1)} characters, +{len(s1) - len(s0)})")
    p0, p1 = list(y0["properties"]), list(y1["properties"])
    say(p1 == p0[:p0.index("drop") + 1] + ["shown_by_reading"] + p0[p0.index("drop") + 1:] and y1["required"][y1["required"].index("drop") + 1] == "shown_by_reading"
        and y1["properties"]["shown_by_reading"] == loop.SHOWN_FIELD and {k: v for k, v in y1.items() if k not in ("properties", "required")} == {k: v for k, v in y0.items() if k not in ("properties", "required")},
        f"{bid}: the answer format gets shown_by_reading right after drop (properties and required), the rest as it was")
    yn, sn = built(bid, False, True)
    yf, sf = built(bid, False, False)
    say(sn == sf and yn == yf, f"{bid}: without ideas the switch changes nothing")
NEXT, BEFORE = built("long-cable-compare-3", True, True, rec=True)[1], built("long-cable-compare-3", True, False, rec=True)[1]
print(f"  .... the researcher's instructions (long-cable-compare-3: no rival, ideas, look-for, records, shown-by-reading): {len(NEXT):,} characters "
      f"({len(BEFORE):,} without shown-by-reading); the limit of 10,500 is checked with the trim on (checks/trim/test_trim.py)")

print("S5  THE ANSWER")
brief = {**tools.load_brief("long-cable-compare-3"), **tools.MANIFEST}
loop.COMP["on"], loop.COMP["rival"] = True, False
loop.IDEAS["on"], loop.SHOWN["on"] = True, True
ys = {r["id"]: r for r in FULL if r["type"] == "why"}
gu = sorted(y for y, w in loop.why_states(FULL).items() if w["worth"] in ("dropped", "revised"))
say("Y3" in ys and "Y3" not in gu and any(r["id"] == "W1" and r["body"]["for"] == "H4" and r["body"]["why"].startswith("Already readable") for r in FULL)
    and next(r for r in FULL if r["id"] == "H4")["body"]["from_why"] == "Y3" and next(i for i in loop.idea_list(FULL) if i["id"] == "Y3")["standing"] == "not tested",
    "s085: Y3's only hypothesis H4 was given up as already readable (W1, turn 3), so Y3 stands not tested; given up: " + ", ".join(gu))
HOW = "T5 shows the cross-site senders' goodput below the within-site senders', as Y3 says."
items = [{"guess": "Y3", "reading": "T5", "shows": "holds", "how": HOW}, {"guess": "H4", "reading": "T5", "shows": "holds", "how": "x"}, {"guess": gu[0], "reading": "T5", "shows": "holds", "how": "x"},
         {"guess": "Y4", "reading": "E1", "shows": "holds", "how": "x"}, {"guess": "Y4", "reading": "T6", "shows": "maybe", "how": "x"}, {"guess": "Y4", "reading": "T6", "shows": "wrong", "how": "  "},
         {"guess": "Y3", "reading": "T5", "shows": "wrong", "how": "again"}, "not an object"]
ok, no = loop.sort_out({"observations": "read", "shown_by_reading": items}, brief, FULL, 0, supervised=True)
say(ok.get("shown") == [{"guess": "Y3", "reading": "T5", "shows": "holds", "how": HOW}], f"accepted: {ok.get('shown')}")
mine = [(p, w) for p, w in no if p.startswith("shown_by_reading")]
want = [("shown_by_reading H4 by T5", "guess must be one of your guesses on record"), (f"shown_by_reading {gu[0]} by T5", "was given up"),
        ("shown_by_reading Y4 by E1", "reading must be a reading on record"), ("shown_by_reading Y4 by T6", "shows must be holds or wrong"), ("shown_by_reading Y4 by T6", "say in one sentence"),
        ("shown_by_reading Y3 by T5", "was named for Y3 before"), ("shown_by_reading", "guess must be one of your guesses")]
say(len(mine) == len(want) and all(p == wp and wr in w for (p, w), (wp, wr) in zip(mine, want)), "refused, each with its reason: " + " | ".join(f"{p}: {w[:40]}" for p, w in mine))
ok_r, no_r = loop.sort_out({"observations": "read", "shown_by_reading": items[:1]}, brief, FULL, 0, mode="report", supervised=True)
say(not ok_r.get("shown") and any(p == "shown_by_reading Y3 by T5" and w == "this last turn accepts only the final report" for p, w in no_r), "the last turn (report only): refused")
loop.SHOWN["on"] = False
ok_off, no_off = loop.sort_out({"observations": "read", "shown_by_reading": items}, brief, FULL, 0, supervised=True)
say("shown" not in ok_off and not any(p.startswith("shown_by_reading") for p, _ in no_off), "off: the field is not read (no part, no refusal)")
loop.SHOWN["on"] = True

print("S6  THE LOOK")
L = [dict(r) for r in FULL]
n0 = len(L)
c1 = loop.append(L, 13, "shown_by_reading", "Y3", {"guess": "Y3", "reading": "T5", "shows": "holds", "how": HOW})
c2 = loop.append(L, 13, "shown_by_reading", "Y4", {"guess": "Y4", "reading": "T6", "shows": "holds", "how": "T6 shows the queue at the receivers' ports, as Y4 says."})
say((c1, c2) == ("L1", "L2") and [r["by"] for r in L[n0:]] == ["model", "model"] and L[n0]["parent"] == "Y3", f"the claims are records {c1} and {c2}, by the researcher, parent the guess")
say([c["id"] for c in loop.shown_pending(L)] == ["L1", "L2"], "both wait for the supervisor's next look")
part = loop.shown_part(L, loop.shown_pending(L))
y3, flat = ys["Y3"]["body"], lambda v: " ".join(str(v).split())
say(part.startswith("THE RESEARCHER SAYS A READING ON RECORD ALREADY SHOWS THAT A GUESS HOLDS, OR THAT IT IS WRONG:\n== L1 (turn 13): THE READING T5 SHOWS THAT THE GUESS Y3 HOLDS ==")
    and f"THE RESULT the guess is about: {flat(y3['result'])}" in part and f"THE GUESS Y3 (turn 2): {flat(y3['guess'])}" in part
    and f"THE READING T5:\n{loop.reading_forms(L)['T5']}" in part and f"THE RESEARCHER: {HOW}" in part and part.endswith(loop.SHOWN_ASK),
    "the part asks about each claim: the result, the guess, the reading in full (as the researcher's ledger holds it), the researcher's sentence, then the question")
asked = []
def stand_in(model, user, schema, max_tokens=None):
    asked.append((user, schema))
    return {"findings": [], "readings": [{"claim": "L1", "answer": "yes", "because": "T5's numbers show the cross-site senders below the within-site ones."},
                                         {"claim": "L9", "answer": "yes", "because": "no such claim"}, {"claim": "L2", "answer": "maybe", "because": "x"}]}
due = [r["id"] for r in FULL if r["type"] == "experiment" and r["turn"] == 12] or [r["id"] for r in FULL if r["type"] == "experiment"][-1:]
then = [r for r in L if r["turn"] < 13 or r["type"] in ("why", "hypothesis", "finding", "decision", "drop")]
items_, saw, whole = loop.sup_findings_of("m", brief, then, due, ask_fn=stand_in, also=loop.look_extra(L, loop.shown_pending(L), []))
answers = whole["readings"]
u, sch = asked[-1]
say(len(asked) == 1 and u.endswith("\n\n" + part) and sch["required"] == ["findings", "readings"] and sch["properties"]["readings"] == loop.SHOWN_ANSWERS
    and sch["properties"]["findings"] == loop.FINDINGS_SCHEMA["properties"]["findings"] and items_ == [] and saw == u,
    f"one call (the look at {', '.join(due)}): its request ends with the part; its answer format is the look's with readings (claim, yes or no, because)")
_, no_also = loop.sup_findings_of("m", brief, then, due, ask_fn=lambda m, us, sc, **k: (asked.append((us, sc)), {"findings": []})[1])
say(asked[-1][1] is loop.FINDINGS_SCHEMA and asked[-1][0] == u[:-len("\n\n" + part)], "no claim waiting: the look's request and format exactly as before")
logged = []
got = loop.take_shown(L, 13, loop.shown_pending(L), answers, saw, lambda *a: logged.append(a))
rv = [r for r in L if r["type"] == "review" and r["body"].get("gate") == "shown_by_reading"]
say(len(got) == 1 and len(rv) == 1 and rv[0]["parent"] == "L1" and rv[0]["by"] == "supervisor" and rv[0]["body"] == {"gate": "shown_by_reading", "for": "L1", "guess": "Y3", "reading": "T5",
    "shows": "holds", "answer": "yes", "because": "T5's numbers show the cross-site senders below the within-site ones."}, f"the answer on L1: a review {got} (gate shown_by_reading, parent L1) {rv[0]['body'] if rv else ''}")
say(len(logged) == 1 and logged[0][0] == got[0] and logged[0][1] == "shown_by_reading" and logged[0][2] == saw, "kept beside the ledger with what the look was shown (supervisor.jsonl)")
say([c["id"] for c in loop.shown_pending(L)] == ["L2"], "L2's answer was neither yes nor no, and L9 is no claim: L2 waits for the next look")

print("S7  THE IDEAS")
ideas = {i["id"]: i for i in loop.idea_list(L)}
say(ideas["Y3"]["standing"] == "shown by a reading" and ideas["Y3"]["says"].startswith("shown by a reading: T5 (L1; the supervisor: yes, T5's numbers show")
    and ideas["Y3"]["shown_by"] == {"reading": "T5", "claim": "L1", "review": got[0], "because": "T5's numbers show the cross-site senders below the within-site ones.", "shows": "holds"},
    "Y3 (H4 given up as already readable): " + ideas["Y3"]["says"][:150])
say(ideas["Y4"]["standing"] != "shown by a reading" and "the reading T6 named as showing it holds (L2): the supervisor has not answered yet" in ideas["Y4"]["says"],
    "Y4: its claim waits, and its line says so: ..." + ideas["Y4"]["says"][-110:])
Lno = [dict(r) for r in L]
for r in Lno:
    if r["type"] == "review" and r["body"].get("gate") == "shown_by_reading":
        r["body"] = {**r["body"], "answer": "no", "because": "T5 shows only the goodput, not why."}
ino = {i["id"]: i for i in loop.idea_list(Lno)}
say(ino["Y3"]["standing"] == "not tested" and ino["Y3"]["says"].endswith("; the reading T5 named as showing it holds (L1): the supervisor: no, T5 shows only the goodput, not why.") and "shown_by" not in ino["Y3"],
    "a no: Y3 stays not tested, the answer in its line: ..." + ino["Y3"]["says"][-90:])
Lgu = L + [{"id": "W99", "turn": 14, "type": "drop", "by": "model", "parent": "Y3", "body": {"for": "Y3", "why": "given up"}}]
say(next(i for i in loop.idea_list(Lgu) if i["id"] == "Y3")["standing"] == "given up", "a guess given up after: given up comes first, as before")
loop.SHOWN["on"] = False
plain = loop.idea_list(FULL)
say(loop.idea_list(L) == plain[:0] + loop.idea_list(L) and [{k: v for k, v in i.items()} for i in loop.idea_list(L)] == plain, "off: the claims and answers change no standing and no line (the list is s085's)")
loop.SHOWN["on"] = True
blk = loop.ideas_block(L)
say(blk.startswith("IDEAS (your guesses of why, each with its standing: not tested; tested, held or failed; shown or contradicted by a reading (a reading on record that, as the supervisor agreed, shows it holds or is wrong); given up. Testing one is your choice):\n")
    and "[Y3] shown by a reading: T5 (L1; the supervisor: yes," in blk, "the IDEAS block names the standing; Y3's line")
loop.SHOWN["on"] = False
say(loop.ideas_block(FULL).startswith("IDEAS (your guesses of why, each with its standing: not tested; tested, held or failed; given up. Testing one is your choice):\n"), "off: the header as before")
loop.TEST_LOOK["on"], loop.SHOWN["on"] = True, True
say(loop.ideas_block(L).startswith("IDEAS (your guesses of why, each with its standing: not tested; tested (each ruling with the supervisor's answer: whether its result decides the whole "
                                   "idea, only the prediction, or only a part of it); confirmed or failed (only by a result that decides the whole idea); shown or contradicted by a reading (a reading on record that, as the supervisor agreed, shows it holds or is wrong); given up."),
    "with the second look on too: both in the header")
loop.TEST_LOOK["on"] = False
rep = loop.ideas_in_report({"claims": []}, L)
say([i["id"] for i in rep["ideas"] if "shown_by" in i] == ["Y3"] and next(i for i in rep["ideas"] if i["id"] == "Y3")["shown_by"]["reading"] == "T5", "the report's ideas: Y3 carries shown_by, no other")
r4 = next(i for i in rep["ideas"] if i["id"] == "Y4")
say(r4["readings"] == [{"claim": "L2", "reading": "T6", "shows": "holds", "status": "claimed, not checked"}] and "(L2): claimed, not checked" in r4["says"],
    "the report: a claim never answered is \"claimed, not checked\" (Y4: " + r4["says"][-70:] + ")")
Lw = [dict(r) for r in L]
cw = loop.append(Lw, 14, "shown_by_reading", "Y4", {"guess": "Y4", "reading": "T7", "shows": "wrong", "how": "T7 shows no queue at the receivers' ports."})
gw = loop.take_shown(Lw, 14, [next(r for r in Lw if r["id"] == cw)], [{"claim": cw, "answer": "yes", "because": "T7's queues stay at 0 KB."}], "x", lambda *a: None)
iw = {i["id"]: i for i in loop.idea_list(Lw)}
say(iw["Y4"]["standing"] == "contradicted by a reading" and iw["Y4"]["says"].startswith(f"contradicted by a reading: T7 ({cw}; the supervisor: yes, T7's queues stay at 0 KB.)"),
    "a reading that shows a guess wrong, agreed: contradicted by a reading: " + iw["Y4"]["says"][:110])
# with the second look on: a whole-idea look on H3's ruling V3 (Y1 confirmed), then an agreed reading that shows Y1 wrong (later: contradicted), then a later
# whole-idea refutation (later again: failed)
loop.TEST_LOOK["on"] = True
v3 = next(r for r in Lw if r["id"] == "V3")
Lk = Lw + [{"id": "G901", "turn": 14, "type": "review", "by": "supervisor", "parent": "V3", "body": {"gate": "test_look", "for": "H3", "verdict": "V3", "idea": "Y1", "decides": "whole", "part": "", "because": "x"}}]
st1 = next(i for i in loop.idea_list(Lk) if i["id"] == "Y1")["standing"]
ck = loop.append(Lk, 15, "shown_by_reading", "Y1", {"guess": "Y1", "reading": "T5", "shows": "wrong", "how": "T5 shows it wrong."})
loop.take_shown(Lk, 15, [next(r for r in Lk if r["id"] == ck)], [{"claim": ck, "answer": "yes", "because": "agreed"}], "x", lambda *a: None)
st2 = next(i for i in loop.idea_list(Lk) if i["id"] == "Y1")["standing"]
Lk2 = Lk + [{"id": "V901", "turn": 16, "type": "verdict", "by": "harness", "parent": "H1", "body": {"for": "H1", "experiment": "X1", "result": "refuted", "because": "a rule failed (C1)", "checks": ["C1"], "follows": "pass"}},
            {"id": "G902", "turn": 16, "type": "review", "by": "supervisor", "parent": "V901", "body": {"gate": "test_look", "for": "H1", "verdict": "V901", "idea": "Y1", "decides": "whole", "part": "", "because": "x"}}]
st3 = next(i for i in loop.idea_list(Lk2) if i["id"] == "Y1")["standing"]
say((v3["body"]["result"], st1, st2, st3) == ("supported", "confirmed", "contradicted by a reading", "failed"), f"with the second look on, the later decides: V3's whole-idea look {st1}, then an agreed reading {st2}, then a later whole-idea refutation {st3}")
loop.TEST_LOOK["on"] = False

print("S8  THE LEDGER AS THE AGENTS READ IT")
text = loop.render(L, supervised=True)
say(f"[L1] turn 13 shown_by_reading the reading T5 shows that Y3 holds: {HOW}" in text, "the researcher reads its claim: [L1] turn 13 shown_by_reading the reading T5 shows that Y3 holds: ...")
say(f"[{got[0]}] turn 13 review by the supervisor, on L1 (does the reading T5 show that the guess Y3 holds?): yes. T5's numbers show" in text, "and the supervisor's answer")
say(loop.record_line(next(r for r in L if r["id"] == "L1"), L) == f"[L1] the researcher names the reading T5 as showing that the guess Y3 holds: {HOW}"
    and loop.record_line(rv[0], L).startswith(f"[{got[0]}] the supervisor, on L1 (does the reading T5 show that the guess Y3 holds?): yes."), "the supervisor's own view of both")
loop.SHOWN["on"] = loop.IDEAS["on"] = False

if "--no-s9" not in sys.argv:
    print("S9  A SCRIPTED SESSION")
    h9 = home("session", "tree")
    KN = dict(udpRate="2Gbps", queuePkts=100, tcpVariant="TcpCubic", duration=2, seed=1)
    d = lambda label, w: {"label": label, "params": {"weightUdp": w, **KN}}
    def turn(**k): return {"observations": "read", "findings": [], "requests": [], "drop": [], "decisions": [], "report": None, "whys": [], "hypotheses": [], "experiment": None, **k}
    REPORT = {"goal": "the largest UDP goodput", "recommendation": {"weightUdp": 0.7, "udpRate": "2Gbps", "queuePkts": 100, "tcpVariant": "TcpCubic", "duration": 2},
              "limit": "the part of the link: C1 shows it", "explanation": "a larger part gives UDP more", "claims": [{"text": "UDP gets more with a larger part", "evidence": ["C1", "V1"]}], "open_questions": []}
    W = lambda about, guess, result="UDP gets about half of the link at the default part": {"about": about, "result": result, "guess": guess, "revises": None, "competes_with": None}
    ANS = [turn(whys=[W(["E0"], "the scheduler gives each flow its part"), W(["E0"], "TCP keeps the rest of the link busy", result="TCP gets the rest")],
                hypotheses=[{"from_why": "Y1", "text": "UDP goodput rises with its part"}], requests=[{"tool": "metrics", "args": {"run_id": "r001"}}],
                experiment={"kind": "test", "tests": ["H1"], "question": "", "runs": [d("a", 0.3), d("b", 0.7)], "measurements": [],
                            "decision_rules": [{"for": "H1", "decision_rule": "udp_goodput_bps@b > udp_goodput_bps@a"}]}),
           turn(shown_by_reading=[{"guess": "Y2", "reading": "T1", "shows": "holds", "how": "T1 shows TCP's goodput filling the rest of the link."}]),
           turn(report=REPORT, shown_by_reading=[{"guess": "Y1", "reading": "T1", "shows": "holds", "how": "T1 shows UDP's goodput at about half of the link."}])]
    f = SCR / "sb1.answers.json"
    f.write_text(json.dumps({"answers": ANS, "supervisor": {}}))
    env9 = {**os.environ, "HOME": str(h9), "SCRIPTED_SET": json.dumps({"BATCH_FIRST": False}), "NR_UNEXPECTED": str(SCR / "sb1.unexpected.jsonl"), "PYTHONDONTWRITEBYTECODE": "1"}
    r = subprocess.run([PY, "-I", str(TREE / "checks/no_rival/scripted_nr.py"), str(f), "--brief", "two-hosts-open-2", "--session", "sb1", "--budget", "8", "--arm", "supervised",
                        "--no-rival", "on", "--ideas", "on", "--shown-by-reading", "on"], env=env9, capture_output=True, text=True, timeout=3000)
    S9 = h9 / "project/sessions/sb1"
    led = [json.loads(l) for l in (S9 / "ledger.jsonl").read_text().splitlines() if l.strip()] if (S9 / "ledger.jsonl").is_file() else []
    meta = json.loads((S9 / "session.json").read_text()) if (S9 / "session.json").is_file() else {}
    users = json.loads((S9 / "users_sent.json").read_text()) if (S9 / "users_sent.json").is_file() else []
    sup = json.loads((S9 / "supervisor_sent.json").read_text()) if (S9 / "supervisor_sent.json").is_file() else []
    unexpected = (SCR / "sb1.unexpected.jsonl").read_text() if (SCR / "sb1.unexpected.jsonl").is_file() else ""
    if "Traceback" in r.stderr or not led:
        print(r.stdout[-1500:], r.stderr[-3000:])
    say(meta.get("flags", {}).get("shown_by_reading") is True and meta.get("how") == "done by the model" and not unexpected,
        f"the session ran to its report (how: {meta.get('how')}; flags shown_by_reading {meta.get('flags', {}).get('shown_by_reading')}; unexpected requests: {unexpected[:120] or 'none'})")
    cl = [r for r in led if r["type"] == "shown_by_reading"]
    rv9 = [r for r in led if r["type"] == "review" and r["body"].get("gate") == "shown_by_reading"]
    say([(r["id"], r["turn"], r["body"]["guess"], r["body"]["reading"], r["body"]["shows"]) for r in cl] == [("L1", 2, "Y2", "T1", "holds"), ("L2", 3, "Y1", "T1", "holds")],
        f"the claims of turns 2 and 3 recorded: {[(r['id'], r['turn']) for r in cl]}")
    say(len(rv9) == 1 and rv9[0]["turn"] == 2 and rv9[0]["parent"] == "L1" and rv9[0]["body"]["answer"] == "yes", f"answered yes in turn 2's look: {[(r['id'], r['turn'], r['body']['answer']) for r in rv9]}")
    looks = [x for x in sup if "THE RESULTS YOU ARE ASKED ABOUT" in x]
    say(sum("THE RESEARCHER SAYS A READING ON RECORD ALREADY SHOWS THAT A GUESS HOLDS" in x for x in sup) == 1 and any("== L1 (turn 2): THE READING T1 SHOWS THAT THE GUESS Y2 HOLDS ==" in x for x in looks),
        f"the supervisor was asked once, inside a look ({len(sup)} requests, {len(looks)} looks)")
    say(len(users) >= 3 and "[Y2] shown by a reading: T1 (L1; the supervisor: yes," in users[2] and loop.SHOWN_TEXT.strip() not in users[2], "turn 3's request lists Y2 as shown by the reading T1")
    rep9 = next((r["body"] for r in led if r["type"] == "report"), {})
    y2 = next((i for i in rep9.get("ideas") or [] if i["id"] == "Y2"), {})
    say(y2.get("standing") == "shown by a reading" and (y2.get("shown_by") or {}).get("reading") == "T1", f"the report's ideas: Y2 {y2.get('standing')} by {(y2.get('shown_by') or {}).get('reading')}")
    y1 = next((i for i in rep9.get("ideas") or [] if i["id"] == "Y1"), {})
    say([c.get("status") for c in y1.get("readings") or []] == ["claimed, not checked"] and "(L2): claimed, not checked" in y1.get("says", ""),
        f"turn 3's claim (no look after the last reply): \"claimed, not checked\" in the report ({y1.get('standing')})")
    fmt = json.loads((S9 / "format_sent.json").read_text()) if (S9 / "format_sent.json").is_file() else {}
    sysf = S9 / "system_sent.txt"
    say("shown_by_reading" in json.dumps(fmt) and (not sysf.is_file() or loop.SHOWN_TEXT in sysf.read_text()), "the format sent has the field" + ("" if not sysf.is_file() else " and the instructions the sentence"))

print(f"\n{'PASS' if not FAILED else 'FAIL: ' + '; '.join(FAILED)}")
sys.exit(1 if FAILED else 0)
