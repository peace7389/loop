"""The no-rival mode (2026-12-10, plans/2026-12-10-no-rival-mode-plan.md, proof 9.4): scripted sessions of the arm "supervised" started with
--no-rival on, real ns-3 runs of 2 measured seconds, a scripted supervisor that answers by the kind of request (scripted_nr.py).
    python3 -I test_no_rival.py SCRATCH_DIR [HARNESS_DIR] [--stage3]
--stage3: a harness without the mechanical ruling (stage 3 of the build): its ruling requests are answered as the checks say, and the parts about
rulings are left out. SCRATCH_DIR is made new; its sessions (n1, n2) can then be put on a scratch page (the page checks of stage 5).

n1, single requests: turn 1, Y1 and Y2 (Y2 marked as another explanation of Y1's result), H1 from Y1 and H2 from Y2 in one test: H1 approved in
round 1, H2 sent back (Honest), repaired and approved; H1's rule holds, H2's fails; the harness rules: H1 supported, H2 refuted, and Y2, whose
only hypothesis was refuted, is refuted (path B). Turn 2: Y3 and H3, whose test fails Consistent in every round: held, not run; a hypothesis
from Y2 is refused; an objection and a verdict of the researcher are refused. Turn 3: H3's test fails Honest in every round with Consistent
passing: contested, run, and ruled inconclusive whatever its check; Y4, a later guess marked as another explanation of Y1's result that cites
only E0, is accepted (the chain's exception). Turn 4: the report.
n2, the batched first review: two guesses and two tests in one request, both approved, ruled; then the report."""
import json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REAL = Path("/home/chunguck.kim/project")
args = [a for a in sys.argv[1:] if not a.startswith("--")]
STAGE3 = "--stage3" in sys.argv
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


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:60])


def session(sid, answers, sup, batch=False):
    f = SCR / f"{sid}.answers.json"
    f.write_text(json.dumps({"answers": answers, "supervisor": sup}))
    env = {**os.environ, "HOME": str(SCR / "home"), "SCRIPTED_SET": json.dumps({"BATCH_FIRST": batch}), "NR_UNEXPECTED": str(SCR / f"{sid}.unexpected.jsonl"),
           **({"NR_RULINGS_ASKED": "1"} if STAGE3 else {})}
    r = subprocess.run([sys.executable, "-I", str(HERE / "scripted_nr.py"), str(f), "--brief", "two-hosts-open-2", "--session", sid, "--budget", "8", "--arm", "supervised", "--no-rival", "on"],
                       env=env, capture_output=True, text=True, timeout=1800)
    S = P / "sessions" / sid
    led = [json.loads(l) for l in (S / "ledger.jsonl").read_text().splitlines() if l.strip()]
    rd = lambda n, d: json.loads((S / n).read_text()) if (S / n).is_file() else d
    unexpected = [json.loads(l) for l in (SCR / f"{sid}.unexpected.jsonl").read_text().splitlines()] if (SCR / f"{sid}.unexpected.jsonl").is_file() else []
    return led, rd("users_sent.json", []), rd("supervisor_sent.json", []), rd("format_sent.json", {}), json.loads((S / "session.json").read_text()), r.stderr, unexpected


of = lambda led, ty, turn=None: [r for r in led if r["type"] == ty and (turn is None or r["turn"] == turn)]
notes = lambda led, turn=None: [str(r["body"].get("text") or r["body"].get("reason") or "") for r in of(led, "note", turn)]
rounds = lambda led, h: [(r["body"]["round"], r["body"]["decision"]) for r in of(led, "review") if r["body"].get("gate") == "design" and r["body"]["for"] == h]
calm = lambda err, meta: "Traceback" not in err and "harness error" not in str(meta.get("how"))
KN = dict(udpRate="2Gbps", queuePkts=100, tcpVariant="TcpCubic", duration=2, seed=1)
def d(label, w, **over): return {"label": label, "params": {"weightUdp": w, **KN, **over}}
def turn(whys=(), hyps=(), rules=(), runs=None, **k):
    ex = {"kind": "test", "tests": sorted({x["for"] for x in rules}), "question": "", "runs": runs or [d("a", 0.3), d("b", 0.7)], "measurements": [], "decision_rules": list(rules)} if rules else None
    return {"observations": "read", "findings": [], "requests": [], "drop": [], "decisions": [], "report": None, "whys": list(whys), "hypotheses": list(hyps), "experiment": ex, **k}
def why(about, guess, cw=None, result="UDP gets about half of the link at the default part"):
    return {"about": about, "result": result, "guess": guess, "revises": None, "competes_with": cw}
H = lambda y, text: {"from_why": y, "text": text}
R = lambda h, rule: {"for": h, "decision_rule": rule}
REPAIR = lambda rule: {"decision_rule": rule, "runs": []}
PASS = {"reads": "r", "follows_why": "the guess gives it", "follows": "pass", "follows_part": "none", "honest_why": "b is not run yet", "honest": "pass",
        "consistent_why": "the part only, and the measure sees it", "consistent": "pass", "feedback": ""}
FAIL = lambda box, fb: {**PASS, f"{box}_why": f"{box}: the script fails it", box: "fail", "feedback": fb}
REPORT = {"goal": "the largest UDP goodput", "recommendation": {"weightUdp": 0.7, "udpRate": "2Gbps", "queuePkts": 100, "tcpVariant": "TcpCubic", "duration": 2},
          "limit": "the part of the link: C1 shows it", "explanation": "a larger part gives UDP more", "claims": [{"text": "UDP gets more with a larger part", "evidence": ["C1", "V1"]}], "open_questions": []}
RIVAL_KEYS = {"rival", "rival_predicts", "competes_with", "if_tested", "if_competitor", "correct", "correct_why", "missing", "fits", "fits_tested", "fits_competitor", "stronger_rival", "rival_is_weak"}

print("N1  REVIEWS BY THREE QUESTIONS, RULINGS BY THE HARNESS, A GUESS REFUTED THROUGH ITS HYPOTHESES")
RISE, SAME = "udp_goodput_bps@b > udp_goodput_bps@a", "udp_goodput_bps@b < 1.05 * udp_goodput_bps@a"
QUEUE = "udp_goodput_bps@c > udp_goodput_bps@b"
answers = [
    turn([why(["E0"], "the scheduler gives each flow its part"), why(["E0"], "UDP's own sending rate limits it", cw="Y1")],
         [H("Y1", "UDP goodput rises with its part"), H("Y2", "UDP goodput stays the same when its part changes")], [R("H1", RISE), R("H2", SAME)]),
    REPAIR(SAME),                                                                                                       # H2, round 2
    turn([why(["E1"], "the queue length limits UDP at a large part", result="UDP gets more at the part 0.7 than at 0.3 (E1)")],
         [H("Y3", "UDP goodput at the part 0.7 rises with a longer queue"), H("Y2", "UDP goodput does not depend on its part at all")],
         [R("H3", QUEUE)], runs=[d("b", 0.7), d("c", 0.7, queuePkts=500)],
         **({} if STAGE3 else {"objections": [{"to": "V1", "because": "C1 held by little"}], "verdicts": [{"for": "H1", "result": "supported", "because": "I say so", "next": "go on"}]})),
    REPAIR(QUEUE), REPAIR(QUEUE),                                                                                       # H3, rounds 2 and 3 (held)
    turn([why(["E0"], "TCP's congestion control takes what UDP leaves", cw="Y1")], [], [R("H3", QUEUE)], runs=[d("b", 0.7), d("c", 0.7, queuePkts=500)]),
    REPAIR(QUEUE), REPAIR(QUEUE),                                                                                       # H3 again, rounds 2 and 3 (contested)
    turn(report=REPORT)]
sup = {"review": {"H1": [PASS], "H2": [FAIL("honest", "Honest failed: the threshold of 5 % is one almost any result passes (E0)"), PASS],
                  "H3": [FAIL("consistent", "Consistent failed: b and c differ in the queue, the claim is about the part")] * 3
                  + [FAIL("honest", "Honest failed: b's value already stands in E1")] * 3}}
led, users, sups, fmt, meta, err, unexpected = session("n1", answers, sup)
say(calm(err, meta) and meta.get("report"), f"the session ran to its report ({meta.get('how')}), no harness error")
say(not unexpected, f"the supervisor was asked nothing the mode does not ask (a ruling, Correct, a competing cause): {unexpected or 'none'}")
f = meta["flags"]
say(f.get("no_rival") is True and f.get("competitors") is True and (f.get("supervisor") or {}).get("questions") == "follows, honest, consistent",
    "session.json: no_rival true, competitors true, the supervisor's questions follows, honest, consistent")
prompt = meta.get("prompt") or ""
say("It checks two steps:" in prompt and "the harness rules on it from its checks" in prompt and "rival (the strongest" not in prompt and "rival_predicts" not in prompt
    and "\n7. report:" in prompt and "objections:" not in prompt and "only a mark that it is another explanation of the same result" in prompt,
    "the instructions: two steps checked by the supervisor, the harness rules, no rival, no objections, competes_with only a mark")
ex_items = (((fmt.get("properties") or {}).get("experiment") or {}).get("anyOf") or [{}])[0].get("properties", {}).get("decision_rules", {}).get("items", {})
say(ex_items.get("required") == ["for", "decision_rule"] and "objections" not in (fmt.get("properties") or {}) and "competes_with" in fmt["properties"]["whys"]["items"]["properties"],
    "the answer format: a rule is for and decision_rule; no objections; a guess keeps competes_with")
say(rounds(led, "H1") == [(1, "approved")] and rounds(led, "H2") == [(1, "sent_back"), (2, "approved")],
    f"H1 approved in round 1; H2 sent back on Honest, repaired, approved in round 2: {rounds(led, 'H1')} {rounds(led, 'H2')}")
h3 = rounds(led, "H3")
say(h3 == [(1, "sent_back"), (2, "sent_back"), (3, "held"), (1, "sent_back"), (2, "sent_back"), (3, "contested")],
    f"H3: Consistent failing after the last round is held (not run); Honest failing with Consistent passing is contested (run): {h3}")
say(any("Consistent failed" in n and "H3 stays open" in n for n in notes(led, 2)), "the held test's note says Consistent failed and H3 stays open")
reps = of(led, "repair")
say(len(reps) == 5 and all(set(r["body"]) == {"for", "round", "decision_rule", "runs"} for r in reps), f"5 repairs, each {{for, round, decision_rule, runs}} only: {[sorted(r['body']) for r in reps][:1]}")
revs = [r for r in of(led, "review") if r["body"].get("gate") == "design"]
say(revs and all(not (RIVAL_KEYS & set(r["body"])) and all(set(x) == {"decision_rule"} for x in r["body"]["test"]["decision_rules"]) for r in revs),
    "no review record holds a rival key (rival, competes_with, if_tested, Correct, missing, ...); its test's rules hold the decision rule only")
checks = of(led, "check")
say(checks and all(not ({"rival", "rival_predicts", "competes_with"} & set(c["body"])) for c in checks), f"no check record holds rival or rival_predicts ({len(checks)} checks)")
RIVAL_WORDS = ("Correct:", "THE GUESS THIS RULE COMPETES WITH", "THE RESEARCHER'S GUESSES SO FAR", "THE RESEARCHER'S RIVAL", "competing cause")
asks = [u for u in sups if "answer three questions about this test" in u]
looks = [u for u in sups if "THE FINDINGS SO FAR" in u]   # the findings look after the reply keeps its list of the guesses (the operator's decision)
others = [u for u in sups if u not in asks and u not in looks and "THE HARNESS'S CHECKS (facts):" not in u]
say(asks and not any(x in u for u in asks for x in RIVAL_WORDS), f"the supervisor's {len(asks)} reviews ask three questions; none names Correct, a competing guess, the list of guesses for a missing cause, or a rival")
say(others and not any(x in u for u in others for x in RIVAL_WORDS), f"nor do its {len(others)} other requests (the readings of new guesses); the {len(looks)} findings looks keep their list of the guesses")
say(looks, f"the supervisor still looks for findings after the researcher's reply in this mode: {len(looks)} looks (the operator, 2026-12-11: \"the supervisor still reviews the findings\")")
r2 = [u for u in sups if "THIS IS ROUND 2" in u or "THIS IS ROUND 3" in u]
say(r2 and all("unless Consistent does not pass: then it is not run" in u for u in r2), "a later round's request says a test is held only when Consistent does not pass")
rep_users = [u for u in users if u.startswith("YOUR TEST OF")]
say(rep_users and not any(x in u for u in rep_users for x in ("competes_with:", "rival_predicts", "rival:", "THE GUESSES A RULE OF THIS TEST MAY COMPETE WITH")) and all("a repair changes the rule and the simulations" in u for u in rep_users),
    f"the {len(rep_users)} repair requests name no rival and no competing guess")
text = "\n".join(users)
say(not any(x in text for x in ("your rival:", "; under it:", "Correct pass", "Correct fail", "(rival:")) and "Honest pass, Consistent pass." in text and "Honest fail, Consistent pass." in text,
    "the ledger text the researcher is shown: the review lines with Follows, Honest and Consistent, no Correct, no rival")
y = {r["id"]: r["body"] for r in of(led, "why")}
y4 = next((k for k, b in y.items() if b.get("guess", "").startswith("TCP's congestion")), None)
say(y.get("Y2", {}).get("competes_with") == "Y1" and y4 and y[y4].get("competes_with") == "Y1" and y[y4].get("about") == ["E0"],
    f"the mark: Y2 competes with Y1; {y4}, written in turn 3 citing only E0 as another explanation of Y1's result, is accepted (the chain's exception)")
if not STAGE3:
    say(any("nothing to object to" in n for n in notes(led, 2)) and any("the harness rules on each tested hypothesis from its checks" in n for n in notes(led, 2)),
        "turn 2: the objection and the researcher's own verdict are refused with the mode's reasons")
    v = {r["body"]["for"]: r for r in of(led, "verdict")}
    say(set(v) == {"H1", "H2", "H3"} and all(r.get("by") == "harness" for r in v.values()), f"every ruling is the harness's: {sorted((h, r.get('by')) for h, r in v.items())}")
    say(v.get("H1", {}).get("body", {}).get("result") == "supported" and v.get("H2", {}).get("body", {}).get("result") == "refuted",
        f"H1's rule held: supported; H2's failed: refuted ({v.get('H1', {}).get('body', {}).get('result')}, {v.get('H2', {}).get('body', {}).get('result')})")
    b3 = v.get("H3", {}).get("body", {})
    say(b3.get("result") == "inconclusive" and b3.get("contested") is True, f"H3, run contested: inconclusive whatever its check ({b3.get('result')}, check {[c['body']['result'] for c in checks if c['body']['for'] == 'H3']})")
    say(all(not (RIVAL_KEYS & set(r["body"])) and not ({"fair", "questions"} & set(r["body"])) for r in v.values()) and all(r["body"].get("follows") == "pass" for r in v.values()),
        "a ruling holds no fits, no competing guess, no boxes of its own; it keeps the review's Follows (pass)")
    texts = [u for u in users if not u.startswith("YOUR TEST OF")]   # the turns' texts (a repair's request is a short call of its own)
    y2 = next((l for l in (texts[1] if len(texts) > 1 else "").split("\n") if l.startswith("[Y2]")), "")
    say(any("Y2 was refuted" in n for n in notes(led, 2)) and f"refuted by the ruling {v.get('H2', {}).get('id')} on a hypothesis that follows from it" in y2,
        f"Y2 is refuted through its only hypothesis (path B): turn 2's text says so ({y2[:160]}...), and a hypothesis from Y2 is refused")
    say(not any("does not fit the result of a fair test" in u for u in users), "no guess is refuted through a fit (path A does not exist in the mode)")
    shown = [l for l in texts[-1].split("\n") if re.match(r"\[V\d+\] turn \d+ verdict ", l)]
    say(len(shown) == 3 and all("by the harness on H" in l and "from its checks" in l for l in shown), f"the rulings in the researcher's ledger text: {shown[:1]}")
    say(not any("THE HARNESS'S CHECKS (facts)" in u for u in sups), "no ruling request was sent")

print("N2  THE BATCHED FIRST REVIEW")
answers = [turn([why(["E0"], "the scheduler gives each flow its part"), why(["E0"], "the queue drops UDP packets first", cw="Y1")],
                [H("Y1", "UDP goodput rises with its part"), H("Y2", "UDP drops fall when its part grows")],
                [R("H1", RISE), R("H2", "drops_band0@b < drops_band0@a")]),
           turn(report=REPORT)]
led, users, sups, fmt, meta, err, unexpected = session("n2", answers, {}, batch=True)
batched = [u for u in sups if "THIS REQUEST HOLDS EVERY NEW GUESS AND EVERY NEW TEST" in u]
say(calm(err, meta) and not unexpected and len(batched) == 1, f"one batched first review, nothing unexpected asked ({meta.get('how')}, {unexpected or 'none'})")
say(batched and "answer three questions about this test" in batched[0] and "THE RESEARCHER'S GUESSES SO FAR" not in batched[0] and "Correct" not in batched[0],
    "the batched request asks the three questions, without the list of guesses for a missing cause and without Correct")
say(rounds(led, "H1") == [(1, "approved")] and rounds(led, "H2") == [(1, "approved")], f"both tests approved from the batched answer: {rounds(led, 'H1')} {rounds(led, 'H2')}")
if not STAGE3:
    say({r["body"]["for"]: r.get("by") for r in of(led, "verdict")} == {"H1": "harness", "H2": "harness"}, "both ruled by the harness")

print("RESULT:", "PASS" if not FAILED else f"FAIL ({len(FAILED)}): " + "; ".join(FAILED))
sys.exit(1 if FAILED else 0)
