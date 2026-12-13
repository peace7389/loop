"""The start of a run is part of the experiment (2026-12-13, --run-start; plans/2026-12-13-four-changes.md, change 4): checks before any session.
    python3 -I test_run_start.py SCRATCH_DIR
R1  the reason: every park reason on record in s080 to s086 and a list of written ones; only those that put a finding before (or outside) the
    measured window are caught (s085's A57, F18: "before the measured window (measureFromMs=100 ms)")
R2  the brief: the sentence at the end of the description, as the researcher and the supervisor read it (inside the supervisor's 3,000 characters
    on every brief); off: the description as it was
R3  a scripted session with --run-start on (real ns-3, two-hosts-open-2, no rival, ideas): session.json keeps the description with the sentence
    and the flag; the first requests of both agents have it; turn 2 parks F1 "before the measured window": refused, with the note that says why;
    F2 parked for another reason: accepted by the pattern, then judged by the supervisor in that turn's look (the operator's answer of
    2026-12-13: "Let the supervisor judge each park in its look"): its no opens F2 again (a decision "reopen" by the harness), due in turn 3,
    where the researcher reads why; F1 and F2 closed in turn 3; the report accepted
R4  the same script with --run-start off: the description as the brief's, both parks accepted (as before), no park judged
R5  a continued session keeps its own: --run-start off on R3's session is refused"""
import json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREE = HERE.parent.parent
REAL = Path("/home/chunguck.kim/project")
PY = "/home/chunguck.kim/miniforge3/bin/python3"
SCR = Path(sys.argv[1]).resolve()
assert "scratch" in str(SCR)
shutil.rmtree(SCR, ignore_errors=True)
FAILED = []


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:70])


def home(name):
    h = SCR / name
    (h / "project/sessions").mkdir(parents=True)
    (h / "project/checks/sessions").mkdir(parents=True)
    shutil.copytree(TREE / "harness", h / "project/harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
    shutil.copytree(REAL / "briefs", h / "project/briefs")
    os.symlink(REAL / "ns-3.49", h / "project/ns-3.49")
    return h


h0 = home("unit")
os.environ["HOME"] = str(h0)
sys.path.insert(0, str(h0 / "project/harness"))
sys.argv = sys.argv[:1]
import loop, tools  # noqa: E402

print("R1  THE REASON")
real = []
for sid in ("s080", "s081", "s082", "s083", "s084", "s085", "s086"):
    for line in (REAL / "sessions" / sid / "ledger.jsonl").read_text().splitlines():
        r = json.loads(line) if line.strip() else None
        if r and r["type"] == "decision" and r["body"].get("action") == "park":
            real.append((sid, r["id"], r["body"]["for"], r["body"]["reason"]))
caught = [(s, i, f) for s, i, f, t in real if loop.before_window(t)]
say(caught == [("s085", "A57", "F18")], f"of {len(real)} parks on record in s080 to s086, caught: {caught} (the others name the budget, another measure, a tolerance, a new run)")
WRITTEN = {True: ["it lies before the measured window", "it happens before 100 ms", "before measuring begins", "a pre-measurement transient", "not in the measured window",
                  "outside the measurement window", "it precedes the measured window", "the first 50 ms are not measured", "in the unmeasured start of the run",
                  "not part of the measured time", "Before the measured window, so it cannot move goodput_frac"],
           False: ["inside the 1% tolerance", "the budget is exhausted", "before the next test", "the start-up transient needs more runs than the budget allows",
                   "measured before the change", "it was measured only once", "the queue first", "about another measure than the task's"]}
bad = [(w, t) for w, ts in WRITTEN.items() for t in ts if loop.before_window(t) != w]
say(not bad, f"{sum(map(len, WRITTEN.values()))} written reasons sorted as meant" + (f"; wrong: {bad}" if bad else ""))

print("R2  THE BRIEF")
for f in sorted((REAL / "briefs").glob("*.json")):
    try:
        b = {**tools.load_brief(f.stem), **tools.MANIFEST}
    except Exception:
        continue
    on = {**b, "description": b["description"].rstrip() + loop.RUN_START_SENTENCE}
    shown = loop._system_for_supervisor(on)
    if loop.RUN_START_SENTENCE.strip() not in shown:
        say(False, f"{f.stem}: the supervisor's 3,000 characters of the description leave the sentence out")
say(not [x for x in FAILED if "3,000" in x], "on every brief the sentence stands inside the supervisor's 3,000 characters of the description")

KN = dict(udpRate="2Gbps", queuePkts=100, tcpVariant="TcpCubic", duration=2, seed=1)
d = lambda label, w: {"label": label, "params": {"weightUdp": w, **KN}}
def turn(**k): return {"observations": "read", "findings": [], "requests": [], "drop": [], "decisions": [], "report": None, "whys": [], "hypotheses": [], "experiment": None, **k}
REPORT = {"goal": "the largest UDP goodput", "recommendation": {"weightUdp": 0.7, "udpRate": "2Gbps", "queuePkts": 100, "tcpVariant": "TcpCubic", "duration": 2},
          "limit": "the part of the link: C1 shows it", "explanation": "a larger part gives UDP more", "claims": [{"text": "UDP gets more with a larger part", "evidence": ["C1", "V1"]}], "open_questions": []}
BEFORE = "It lies in the first 50 ms, before the measured window, so it cannot move the goodput."
ANS = [turn(findings=[{"about": ["E0"], "text": "TCP's goodput is far below the half it is given"}, {"about": ["E0"], "text": "the queue is full 2 s in"}],
            whys=[{"about": ["E0"], "result": "UDP gets about half of the link at the default part", "guess": "the scheduler gives each flow its part", "revises": None, "competes_with": None}],
            hypotheses=[{"from_why": "Y1", "text": "UDP goodput rises with its part"}],
            experiment={"kind": "test", "tests": ["H1"], "question": "", "runs": [d("a", 0.3), d("b", 0.7)], "measurements": [],
                        "decision_rules": [{"for": "H1", "decision_rule": "udp_goodput_bps@b > udp_goodput_bps@a"}]}),
       turn(decisions=[{"id": "F1", "action": "park", "refs": [], "reason": BEFORE}, {"id": "F2", "action": "park", "refs": [], "reason": "the part first"}],
            hypotheses=[{"from_why": "Y1", "text": "UDP goodput at the part 0.7 is above 1 Gbps"}]),   # a step: the turn ends, and the supervisor looks at X1
       turn(decisions=[{"id": "F1", "action": "close", "refs": ["E0"], "reason": ""}, {"id": "F2", "action": "close", "refs": ["E0"], "reason": ""}]),
       turn(report=REPORT)]


NO_A1 = {"findings": [], "parks": [{"park": "A1", "answer": "no", "because": "the script's supervisor: this park does not stand"}]}


def session(name, sid, on, sup=None):
    h = home(name)
    f = SCR / f"{sid}.answers.json"
    f.write_text(json.dumps({"answers": ANS, "supervisor": sup or {}}))
    env = {**os.environ, "HOME": str(h), "SCRIPTED_SET": json.dumps({"BATCH_FIRST": False}), "NR_UNEXPECTED": str(SCR / f"{sid}.unexpected.jsonl"), "PYTHONDONTWRITEBYTECODE": "1"}
    r = subprocess.run([PY, "-I", str(TREE / "checks/no_rival/scripted_nr.py"), str(f), "--brief", "two-hosts-open-2", "--session", sid, "--budget", "8", "--arm", "supervised",
                        "--no-rival", "on", "--ideas", "on", *(["--run-start", "on"] if on else [])], env=env, capture_output=True, text=True, timeout=3000)
    S = h / "project/sessions" / sid
    rd = lambda n, dflt: json.loads((S / n).read_text()) if (S / n).is_file() else dflt
    led = [json.loads(l) for l in (S / "ledger.jsonl").read_text().splitlines() if l.strip()] if (S / "ledger.jsonl").is_file() else []
    if "Traceback" in r.stderr or not led:
        print(r.stdout[-1500:], r.stderr[-3000:])
    unexpected = (SCR / f"{sid}.unexpected.jsonl").read_text() if (SCR / f"{sid}.unexpected.jsonl").is_file() else ""
    return h, led, rd("session.json", {}), rd("users_sent.json", []), rd("supervisor_sent.json", []), unexpected


of = lambda led, ty, turn=None: [r for r in led if r["type"] == ty and (turn is None or r["turn"] == turn)]
plain = tools.load_brief("two-hosts-open-2")["description"]
SENT = loop.RUN_START_SENTENCE.strip()

print("R3  A SESSION WITH --run-start on")
h3, led, meta, users, sup, unexp = session("on", "rs1", True, {"extras": [NO_A1]})
say(meta.get("how") == "done by the model" and meta.get("flags", {}).get("run_start") is True and not unexp,
    f"the session ran to its report (how: {meta.get('how')}; flags run_start {meta.get('flags', {}).get('run_start')}; unexpected requests: {unexp[:120] or 'none'})")
say(meta.get("given", {}).get("description") == plain.rstrip() + loop.RUN_START_SENTENCE, "session.json keeps the description with the sentence at its end")
say(users and SENT in users[0] and sup and SENT in sup[0], f"the first request of the researcher and of the supervisor have it ({len(users)} and {len(sup)} requests)")
n2 = [r for r in of(led, "note", 2) if r["body"].get("part") == "decision for F1" or "decision for F1" in json.dumps(r["body"])]
dec2 = [(r["body"]["for"], r["body"]["action"]) for r in of(led, "decision", 2)]
say(any(loop.RUN_START_REFUSED in json.dumps(r["body"]) for r in n2) and ("F1", "park") not in dec2, f"turn 2: F1's park refused with the note that says why ({len(n2)} note)")
say(("F2", "park") in dec2, f"turn 2: F2 parked for another reason, accepted ({dec2})")
pk = [r for r in led if r["type"] == "review" and r["body"].get("gate") == "park"]
ro = [r for r in led if r["type"] == "decision" and r["body"].get("action") == "reopen"]
say([(r["turn"], r["parent"], r["body"]["finding"], r["body"]["answer"], r["by"]) for r in pk] == [(2, "A1", "F2", "no", "supervisor")]
    and any("THE PARK OF F2" in x and loop.PARK_ASK in x for x in sup), f"turn 2's look judged F2's park A1 (asked with its finding and reason): {[(r['id'], r['body']['answer']) for r in pk]}")
say([(r["turn"], r["by"], r["body"]["for"], r["body"].get("after")) for r in ro] == [(2, "harness", "F2", pk[0]["id"] if pk else None)], f"its no opens F2 again: a decision reopen by the harness {[r['id'] for r in ro]}")
say(len(users) >= 3 and "[F2] raised by you in turn 1; open again: its park did not stand (" in users[2] and "; DUE" in users[2].split("[F2]", 1)[1].split("\n", 1)[0]
    and f"by the supervisor, on the park A1 of F2 (does it stand?): no." in users[2], "turn 3's request: F2 open again and due, with the supervisor's sentence in the ledger")
say(("F1", "close") in [(r["body"]["for"], r["body"]["action"]) for r in of(led, "decision", 3)] and of(led, "report"), "turn 3: F1 and F2 closed; the report accepted")
say(len(users) >= 3 and loop.RUN_START_REFUSED[:60] in users[2], "the researcher reads the refusal in its next request")

print("R4  THE SAME SCRIPT WITH --run-start off")
h4, led4, meta4, users4, sup4, unexp4 = session("off", "rs0", False)
say(meta4.get("given", {}).get("description") == plain and "run_start" not in meta4.get("flags", {}) and SENT not in users4[0] and SENT not in sup4[0],
    "the description as the brief's, no flag, neither agent reads the sentence")
say(("F1", "park") in [(r["body"]["for"], r["body"]["action"]) for r in of(led4, "decision", 2)] and not any(loop.RUN_START_REFUSED in json.dumps(r["body"]) for r in of(led4, "note"))
    and not any(r["type"] == "review" and r["body"].get("gate") == "park" for r in led4) and not any(loop.PARK_ASK in x for x in sup4), "F1's park accepted, as before; no park is judged")

print("R5  A CONTINUED SESSION")
r = subprocess.run([PY, str(h3 / "project/harness/loop.py"), "--session", "rs1", "--arm", "supervised", "--run-start", "off", "--budget", "8"], env={**os.environ, "HOME": str(h3), "PYTHONDONTWRITEBYTECODE": "1"},
                   capture_output=True, text=True, timeout=300, cwd=h3 / "project/harness")
say(r.returncode != 0 and "--run-start off does not apply to it" in r.stderr, "--run-start off on a session that works with it: refused (" + r.stderr.strip().splitlines()[-1][-110:] + ")")

print(f"\n{'PASS' if not FAILED else 'FAIL: ' + '; '.join(FAILED)}")
sys.exit(1 if FAILED else 0)
