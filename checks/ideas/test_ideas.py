"""Ideas free and tracked (2026-12-12, the operator's decisions 2 and 3; loop.py --ideas on): one scripted session of the arm "supervised" with --no-rival on
and --ideas on, real ns-3 runs of 2 measured seconds, the supervisor scripted by the kind of request (../no_rival/scripted_nr.py), the batched first
review as in a live session. No model.
    python3 -I test_ideas.py SCRATCH_DIR [HARNESS_DIR]
i1. Turn 1: Y1 and Y2 (both from E0), H1 from Y1 tested and ruled. Turn 2, no test: the guess of Y1 word for word (joined by the harness, the
supervisor not asked), Y1 in other words (the supervisor: repeats, nearest H1: joined to Y1), a new guess from E0, an old record (accepted: no chain),
Y2 given up. Turn 3: Y2 in other words (the supervisor: repeats, nearest Y2, which is given up: it stands as a guess of its own), H2 from Y3 tested,
Y2 given up again and Y99 given up (both refused). Turn 4: the report: three claims (V1, V2, E0 only).
Then: --ideas off on i1 (refused: a session keeps its own), --ideas on with the arm hypotheses (refused, no folder left)."""
import json, os, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REAL = Path("/home/chunguck.kim/project")
args = [a for a in sys.argv[1:] if not a.startswith("--")]
SCR = Path(args[0]).resolve()
SRC = Path(args[1]).resolve() if len(args) > 1 else HERE.parent.parent / "harness"
assert "scratch" in str(SCR)
P = SCR / "home/project"
shutil.rmtree(SCR, ignore_errors=True)
(P / "sessions").mkdir(parents=True)
(P / "checks").mkdir()
shutil.copytree(SRC, P / "harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
shutil.copytree(REAL / "briefs", P / "briefs")
os.symlink(REAL / "ns-3.49", P / "ns-3.49")
FAILED = []
NR = HERE.parent / "no_rival" / "scripted_nr.py"


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:60])


def run(sid, answers, sup, *extra):
    f = SCR / f"{sid}.answers.json"
    f.write_text(json.dumps({"answers": answers, "supervisor": sup}))
    env = {**os.environ, "HOME": str(SCR / "home"), "SCRIPTED_SET": json.dumps({"BATCH_FIRST": True}), "NR_UNEXPECTED": str(SCR / f"{sid}.unexpected.jsonl")}
    return subprocess.run([sys.executable, "-I", str(NR), str(f), "--brief", "two-hosts-open-2", "--session", sid, "--budget", "8", "--arm", "supervised", *extra],
                          env=env, capture_output=True, text=True, timeout=1800)


KN = dict(udpRate="2Gbps", queuePkts=100, tcpVariant="TcpCubic", duration=2, seed=1)
def d(label, w, **over): return {"label": label, "params": {"weightUdp": w, **KN, **over}}
def turn(whys=(), hyps=(), rules=(), runs=None, drop=(), **k):
    ex = {"kind": "test", "tests": sorted({x["for"] for x in rules}), "question": "", "runs": runs or [d("a", 0.3), d("b", 0.7)], "measurements": [], "decision_rules": list(rules)} if rules else None
    return {"observations": "read", "findings": [], "requests": [], "drop": list(drop), "decisions": [], "report": None, "whys": list(whys), "hypotheses": list(hyps), "experiment": ex, **k}
def why(about, guess, result="UDP gets about half of the link at the default part"):
    return {"about": about, "result": result, "guess": guess, "revises": None, "competes_with": None}
G1, G2 = "the scheduler gives each flow its part", "UDP's own sending rate limits it"
SOUND = {"records_show": "what the script reads", "nearest_earlier": "none", "defect": "none", "because": "the script's supervisor finds no defect"}
REPEATS = lambda near: {"records_show": "what the script reads", "nearest_earlier": near, "defect": "repeats", "because": f"it says what {near} says, in other words"}
RISE, QUEUE = "udp_goodput_bps@b > udp_goodput_bps@a", "udp_goodput_bps@c > udp_goodput_bps@b"
REPORT = {"goal": "the largest UDP goodput", "recommendation": {"weightUdp": 0.7, "udpRate": "2Gbps", "queuePkts": 100, "tcpVariant": "TcpCubic", "duration": 2},
          "limit": "the part of the link", "explanation": "a larger part gives UDP more",
          "claims": [{"text": "UDP gets more with a larger part", "evidence": ["C1", "V1"]}, {"text": "the queue at the part 0.7", "evidence": ["V2", "C2"]},
                     {"text": "UDP gets about half at the default", "evidence": ["E0"]}], "open_questions": []}

print("I1  A SESSION WITH THE IDEAS TRACKED")
answers = [
    turn([why(["E0"], G1), why(["E0"], G2)], [{"from_why": "Y1", "text": "UDP goodput rises with its part"}], [{"for": "H1", "decision_rule": RISE}]),
    turn([why(["E0"], G1), why(["V1"], "each flow gets the share the scheduler sets for it", result="UDP got more at the part 0.7 (V1)"),
          why(["E0"], "the queue length limits UDP at a large part")], drop=[{"id": "Y2", "why": "H1 held: the part decides, not UDP's rate"}]),
    turn([why(["brief"], "UDP cannot send faster than its configured rate")], [{"from_why": "Y3", "text": "UDP goodput at the part 0.7 rises with a longer queue"}],
         [{"for": "H2", "decision_rule": QUEUE}], runs=[d("b", 0.7), d("c", 0.7, queuePkts=500)],
         drop=[{"id": "Y2", "why": "again"}, {"id": "Y99", "why": "no such guess"}]),
    turn(report=REPORT)]
sup = {"ground": [SOUND, SOUND, REPEATS("H1"), SOUND, REPEATS("Y2")]}
r = run("i1", answers, sup, "--no-rival", "on", "--ideas", "on")
S = P / "sessions" / "i1"
led = [json.loads(l) for l in (S / "ledger.jsonl").read_text().splitlines() if l.strip()]
rd = lambda n, dflt: json.loads((S / n).read_text()) if (S / n).is_file() else dflt
meta, users, sups, fmt = json.loads((S / "session.json").read_text()), rd("users_sent.json", []), rd("supervisor_sent.json", []), rd("format_sent.json", {})
unexpected = (SCR / "i1.unexpected.jsonl").read_text().splitlines() if (SCR / "i1.unexpected.jsonl").is_file() else []
of = lambda ty, t=None: [x for x in led if x["type"] == ty and (t is None or x["turn"] == t)]
say("Traceback" not in r.stderr and meta.get("report") is not None, f"the session ran to its report ({meta.get('how')}), no harness error")
say(not unexpected, f"the supervisor was asked nothing the no-rival mode does not ask: {unexpected or 'none'}")
say(meta.get("flags", {}).get("ideas") is True and meta.get("flags", {}).get("no_rival") is True, f"session.json keeps the switches: {meta.get('flags')}")
system = str(meta.get("prompt") or "")
say("A guess may be written in any turn" in system and "The work is a chain" not in system and "the chain's rule still holds" not in system,
    "the instructions: no chain, the ideas sentence in its place")
say("not_from_what_was_learned" not in json.dumps(sups), "the supervisor was never offered the defect not_from_what_was_learned")
say("guesses you give up" in json.dumps(fmt), "the format: drop takes guesses")
ys = [(x["id"], x["turn"], x["body"]["guess"]) for x in of("why")]
say([y for y, _, _ in ys] == ["Y1", "Y2", "Y3", "Y4"] and ys[2][2].startswith("the queue length") and ys[3][1] == 3, f"guesses recorded: {[(y, t) for y, t, _ in ys]}")
joined = [x["body"]["joined"] for x in of("note") if isinstance(x["body"].get("joined"), dict)]
say([(j["to"], j["by"]) for j in joined] == [("Y1", "harness"), ("Y1", "supervisor")], f"joined: {[(j['to'], j['by']) for j in joined]}")
ground_asked = sum(json.dumps(s).count(G1) for s in sups if "== NEW GUESS" in json.dumps(s) or "THE NEW GUESS" in json.dumps(s))
drops = [(x["body"]["for"], x["turn"]) for x in of("drop")]
say(drops == [("Y2", 2)], f"given up: {drops}")
notes3 = " | ".join(json.dumps(x["body"]) for x in of("note", 3))
say("Y2 was given up already" in notes3 and "Y99 must be an open hypothesis" in notes3, "turn 3: Y2 given up again and Y99 refused, with their reasons")
w4 = of("why", 3)[0]["body"] if of("why", 3) else {}
say((w4.get("ground") or {}).get("defect") == "repeats", f"Y4 (a repeat of the given-up Y2) stands as its own guess, the supervisor's reading kept: {(w4.get('ground') or {}).get('defect')}")
say(len(of("verdict")) == 2, f"two rulings: {[(x['id'], x['body']['for'], x['body']['result']) for x in of('verdict')]}")
# what the researcher was shown: the ideas at the top of every turn, under the findings
ut = [u for u in users if isinstance(u, str) and "BRIEF:" in u]
first = lambda n: next((u for u in ut if f"TURN {n} " in u or f"TURN {n}:" in u or f"turn {n} of" in u.lower()), None)
say(len(ut) >= 4 and all("IDEAS" in u.split("BRIEF:")[0] for u in ut), f"every turn's request shows IDEAS above the brief ({len(ut)} requests)")
say("IDEAS: none so far" in ut[0], "turn 1: no idea yet")
t2 = next((u for u in ut if "[Y1] tested: H1 held (V1: supported)" in u), "")
say(bool(t2) and "[Y2] not tested" in t2, "turn 2: Y1 tested and held, Y2 not tested")
t3 = next((u for u in ut if "[Y2] given up in turn 2: H1 held: the part decides" in u), "")
say(bool(t3) and "Said again and joined to it in turn 2, 2." in t3 and "[Y3] not tested" in t3, "turn 3: Y2 given up with its reason, Y1's two joined restatements, Y3 not tested")
# the report: a and b
rep = json.loads((S / "report.json").read_text()) if (S / "report.json").is_file() else {}
rr = [[(q["ruling"], q["hypothesis"], [c["outcome"] for c in q["rules"]]) for q in c.get("rulings", [])] for c in rep.get("claims", [])]
say(len(rr) == 3 and rr[0] and rr[0][0][:2] == ("V1", "H1") and rr[0][0][2] == ["held"] and rr[1] and rr[1][0][:2] == ("V2", "H2") and rr[2] == [],
    f"a. beside each claim its rulings, from the ledger: {rr}")
ideas = {i["id"]: (i["standing"], len(i["joined"])) for i in rep.get("ideas", [])}
say(ideas.get("Y1") == ("tested", 2) and ideas.get("Y2", ("",))[0] == "given up" and ideas.get("Y3", ("",))[0] == "tested" and ideas.get("Y4") == ("not tested", 0),
    f"b. the ideas with their standing: {ideas}")
say(of("report") and of("report")[-1]["body"].get("ideas") == rep.get("ideas"), "the ledger's report record holds the same parts as report.json")

print("I2  THE SWITCH: A SESSION KEEPS ITS OWN; ONLY THE ARM SUPERVISED")
r2 = run("i1", [], {}, "--ideas", "off")
say("works with the ideas tracked, so --ideas off does not apply" in r2.stderr, "--ideas off on i1 refused: " + (r2.stderr.strip().splitlines() or ["(nothing)"])[-1][:160])
r3 = subprocess.run([sys.executable, "-I", str(NR), str(SCR / "i1.answers.json"), "--brief", "two-hosts-open-2", "--session", "i3", "--budget", "8", "--arm", "hypotheses", "--ideas", "on"],
                    env={**os.environ, "HOME": str(SCR / "home")}, capture_output=True, text=True, timeout=300)
say("--ideas on is for the arm supervised only" in r3.stderr and not (P / "sessions" / "i3").exists(), "--ideas on with the arm hypotheses refused, no folder left")

print("FAILED: " + "; ".join(FAILED) if FAILED else "ALL PASSED")
sys.exit(1 if FAILED else 0)
