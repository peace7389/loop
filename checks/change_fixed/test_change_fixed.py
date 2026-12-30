"""The mode in which a simulation may change fixed settings, each with a reason (--change-fixed on; plans/2026-12-11-change-fixed-settings-plan.md,
section 8 the operator's decisions; proof of section 5). One scripted session of the arm supervised (harness_checks/scripted.py: scripted
researcher, scripted supervisor that finds no defect) on a scratch copy of long-cable-compare-3 made tiny (2 spines, 2 leaves, 2 servers each, two
sites 200 km apart, links of 2 Gb/s, 100 ms simulated, measured from 20 ms; a simulation takes about 2 s). Its knobs: routing and rtxMode (a setting
of rdma.SAFE made a knob stays a knob); every other setting fixed, the task written by the harness.
  turn 1  a guess, H1, its test with a change of pmax without a reason: refused
  turn 2  the test again, kmaxKb 8000 (outside kminKb to bufferMb x 1024): refused with the range
  turn 3  the test again, bufferMb (closed), rtxMode (a knob) and measureFromMs (its range 10 to simTimeMs - 100 is empty here): refused
  turn 4  the test again, its two simulations differing in routing and in pmax: refused (more than one setting)
  turn 5  the test: a (every setting as the baseline: reused) against b (pmax 0.5, with a reason): reviewed, run, checked, ruled
  turn 6  explore: c (b's settings, another reason: reused, b's record copied) and d (pmax 0.6 as text, seed 2.0: run, read as 0.6 and 2)
  turn 7  the report: the knobs, beyond_brief (pmax 0.5, its reason, b's run), a claim on C1 and V1 (marked by the harness), one on E0 (not)
Then: a two-host brief with --change-fixed on is refused, and control.py refuses change_fixed for it; /api/rdma gives the 28 opened settings with
their allowed values (a scratch control server on port 8614). In the same process, on the scratch copy: the check of a change (fixed_ok), the
combinations, the measures widened for pfc, where a measurement starts (_from_s), the one-setting check (needs_problem), the report's beyond_brief
refused for each of its faults, the instructions the same on and off, the request's part only when on.
    python3 -I test_change_fixed.py SCRATCH_DIR [HARNESS_DIR]"""
import json, os, re, shutil, subprocess, sys, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REAL = Path("/home/chunguck.kim/project")
SCRIPTED = Path("/home/chunguck.kim/research/tools/harness_checks/scripted.py")
args = [a for a in sys.argv[1:] if not a.startswith("--")]
SCR = Path(args[0]).resolve()
SRC = Path(args[1]).resolve() if len(args) > 1 else HERE.parent.parent / "harness"
assert "scratch" in str(SCR), "SCRATCH_DIR must be a scratch folder"
P = SCR / "home/project"
shutil.rmtree(SCR, ignore_errors=True)
(P / "sessions").mkdir(parents=True)
(P / "checks").mkdir()
shutil.copytree(SRC, P / "harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
shutil.copytree(SRC.parent / "briefs", P / "briefs")
os.symlink(REAL / "ns-3.49", P / "ns-3.49")
os.environ["HOME"] = str(SCR / "home")   # the in-process checks below read the scratch copy (tools.ROOT is the home's project)
sys.path.insert(0, str(P / "harness"))
import loop, rdma, tools  # noqa: E402
FAILED = []


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:70])


# the tiny brief: long-cable-compare-3 made small; the AI may change routing and rtxMode; no task of its own (the harness writes it)
lc = json.loads((P / "briefs/long-cable-compare-3.json").read_text())
system = {**lc["system"], "crossSiteKm": 200, "ccMode": "dcqcn"}
system.update(spines=2, leaves=2, hostsPerLeaf=2, leafSites="AB", spineSites="AB", hostGbps=2, fabricGbps=2, simTimeMs=100, measureFromMs=20, startSpreadUs=2000)
knobs = {"routing": {"choices": ["adaptive", "ecmp"], "default": "adaptive", "meaning": "adaptive: each packet takes the uplink with the fewest bytes queued; ecmp: every packet of a flow takes the same uplink"},
         "rtxMode": {"choices": ["go_back_n", "selective_repeat"], "default": "selective_repeat", "meaning": "what the sender resends after a gap"}}
system.pop("rtxMode")
tiny = {"id": "rdma-fixed-tiny", "program": "rdma", "description": lc["description"], "system": system, "knobs": knobs,
        "goal": {"kind": "given", "target": {"measure": "goodput_frac", "direction": "max"}, "conditions": []}, "limits": {"simulations": 6, "simulations_per_experiment": 3}}
(P / "briefs/rdma-fixed-tiny.json").write_text(json.dumps(tiny, indent=1) + "\n")

KN = {"routing": "adaptive", "rtxMode": "selective_repeat"}
def d(label, fixed=None, **kn): return {"label": label, "params": {**KN, **kn}, **({"fixed": fixed} if fixed is not None else {})}
def F(s, v, why="a reason in one sentence"): return {"setting": s, "value": v, "why": why}
WHY_B = "a higher marking chance slows the senders sooner, before the long cables fill"
def rule(b="b"): return {"for": "H1", "decision_rule": f"goodput_frac@{b} > goodput_frac@a", "rival": "the marking chance does not limit the rate here", "rival_predicts": "failed"}
def turn(**k): return {"observations": "read", "findings": [], "requests": [{"tool": "metrics", "args": {"run_id": "r001"}}], "whys": [], "hypotheses": [], "drop": [], "experiment": None,
                       "objections": [], "decisions": [], "report": None, **k}
def test(*runs, b="b"): return {"kind": "test", "tests": ["H1"], "question": "", "runs": list(runs), "measurements": [], "decision_rules": [rule(b)]}
REPORT = {"goal": "the largest goodput_frac", "recommendation": dict(KN), "expected": {"goodput_frac": 0.7}, "limit": "the long cables between the sites (E0)",
          "explanation": "the marking chance hardly matters at this size", "holds_when": "two sites 200 km apart", "breaks_when": "longer cables",
          "claims": [{"text": "a marking chance of 0.5 changes goodput_frac little", "evidence": ["C1", "V1"]}, {"text": "the baseline delivers most of the ideal", "evidence": ["E0"]}],
          "open_questions": [], "beyond_brief": [{"setting": "pmax", "value": 0.5, "why": WHY_B, "evidence": ["r002"]}]}
SCRIPT = {"answers": [
    turn(requests=[], whys=[{"about": ["E0"], "result": "the baseline delivers part of the ideal", "guess": "the switches mark packets too late for the long cables", "revises": None}],
         hypotheses=[{"from_why": "Y1", "text": "a higher marking chance at kmax delivers more of the ideal"}],
         experiment=test(d("a"), d("b", [F("pmax", 0.5, "")]))),
    turn(experiment=test(d("a"), d("b", [F("kmaxKb", 8000, "a deeper marking threshold")]))),
    turn(experiment=test(d("a"), d("b", [F("bufferMb", 12, "more memory"), F("rtxMode", "go_back_n", "resend all"), F("measureFromMs", 15, "a longer measured part")]))),
    turn(experiment=test(d("a"), d("c", [F("pmax", 0.5, WHY_B)], routing="ecmp"), b="c")),
    turn(requests=[], experiment=test(d("a"), d("b", [F("pmax", 0.5, WHY_B)]))),
    turn(requests=[], experiment={"kind": "explore", "tests": [], "question": "what a still higher marking chance and another seed do", "runs": [d("c", [F("pmax", 0.5, "the same change, said otherwise")]),
                                                                                                                                       d("d", [F("pmax", "0.6", "a still higher chance"), F("seed", 2.0, "another seed of the simulator")])],
                                  "measurements": [], "decision_rules": []}),
    turn(requests=[], report=REPORT)]}
f = SCR / "f1.answers.json"
f.write_text(json.dumps(SCRIPT))
t0 = time.time()
r = subprocess.run([sys.executable, "-I", str(SCRIPTED), str(f), "--brief", "rdma-fixed-tiny", "--session", "f1", "--arm", "supervised", "--change-fixed", "on"],
                   env={**os.environ, "HOME": str(SCR / "home")}, capture_output=True, text=True, timeout=1500)
S = P / "sessions/f1"
(SCR / "f1.log").write_text(r.stdout[-4000:] + "\n---\n" + r.stderr[-4000:])
led = [json.loads(l) for l in (S / "ledger.jsonl").read_text().splitlines() if l.strip()]
led = [x for x in led if x["type"] not in ("draft", "scratch")]
meta = json.loads((S / "session.json").read_text())
rd = lambda n, dflt: json.loads((S / n).read_text()) if (S / n).is_file() else dflt
users, sups, fmt = rd("users_sent.json", []), rd("supervisor_sent.json", []), rd("format_sent.json", {})
of = lambda ty, t=None: [x for x in led if x["type"] == ty and (t is None or x["turn"] == t)]
notes = lambda t: " | ".join(str(x["body"].get("reason") or x["body"].get("text") or "") for x in of("note", t))
by_id = {x["id"]: x for x in led}
print(f"THE SESSION f1 ({time.time() - t0:.0f} s, exit {r.returncode}, {meta.get('how')!r})")
say(r.returncode == 0 and "Traceback" not in r.stderr and of("report") and meta.get("how") == "done by the model", f"the session ran to its report, no harness error: {meta.get('how')!r}")
fl = meta.get("flags") or {}
opened = loop.fixed_open(meta["given"])
say(fl.get("change_fixed") is True and fl.get("fixed_open") == opened and len(opened) == 27 and "rtxMode" not in opened and "trafficScope" not in opened and "bufferMb" not in opened
    and all(fl["fixed_open"][k] == rdma.safe_text(k) for k in opened),
    f"session.json: change_fixed true, fixed_open the 27 of rdma.SAFE this brief fixes (rtxMode, a knob, is not among them; trafficScope and bufferMb stay closed), each with its allowed values")
loop.FIXED.update(on=False, open={})
tools.OPEN = ()
b_off = {**tools.check_brief(json.loads(json.dumps(tiny)), "rdma-fixed-tiny"), **tools.MANIFEST}
b_off["outputs"], b_off["tools"] = rdma.outputs(b_off), rdma.tools_told(b_off["tools"])
_s, sys_off = loop.built_texts(loop.answer_format(json.loads((P / "harness/schema.json").read_text()), b_off), (P / "harness/prompt.txt").read_text(), b_off, "supervised", False, False)
say(meta.get("prompt") == sys_off, f"the researcher's instructions with the switch on are those with it off, byte for byte ({len(sys_off):,} characters)")
say("except that a simulation may also change 27 of the fixed settings, each with a reason (traffic, avoidSameLeaf," in meta["given"]["task"] and "the network's shape stays fixed." in meta["given"]["task"],
    f"the task the harness writes names the opened settings: ...{meta['given']['task'][-120:]}")
item = fmt["properties"]["experiment"]["anyOf"][0]["properties"]["runs"]["items"]
say(item["properties"]["fixed"]["items"]["properties"]["setting"]["enum"] == list(opened) and "fixed" not in item["required"] and item["properties"]["fixed"]["items"]["required"] == ["setting", "value", "why"]
    and "beyond_brief" in fmt["properties"]["report"]["anyOf"][0]["properties"] and "beyond_brief" not in fmt["properties"]["report"]["anyOf"][0]["required"]
    and fmt["properties"]["report"]["anyOf"][0]["properties"]["recommendation"]["required"] == list(KN),
    "the answer format: each design has an optional fixed (setting one of the opened, value, why); the report an optional beyond_brief; the recommendation the knobs only")
turns_u = [u for u in users if u.startswith("BRIEF:") or "\nBRIEF:\n" in u]
part = loop.FIXED_HEAD + loop.FIXED_RULE
lens = sorted({u.index("SIMULATION BUDGET:") - u.index(loop.FIXED_HEAD) for u in turns_u if loop.FIXED_HEAD in u})   # the part with the blank line after it
# since 2026-12-11 22:46 (c5791c0, item 4 of the list before the baseline) each RDMA request says what each setting is right after the brief: the
# part follows that (checked 2026-12-13 on main, where this line still looked for the brief's JSON right before it)
meanings = loop.settings_part(b_off)
say(turns_u and meanings and all(u.count(loop.FIXED_HEAD) == 1 and re.search(r"\n}\n\n" + re.escape(meanings + part), u) and u.index(loop.FIXED_HEAD) < u.index("SIMULATION BUDGET:") for u in turns_u),
    f"every request to the researcher ({len(turns_u)}) has the part once, right after the brief's JSON and the settings' meanings ({len(meanings):,} characters), and before the budget; its length: {', '.join(f'{n:,}' for n in lens)} characters")

print("REFUSALS")
say("simulation `b`: its change of a fixed setting is refused: pmax: a change needs why" in notes(1) and not of("experiment", 1), f"turn 1: a change without a reason is refused: {notes(1)[:220]}")
say("kmaxKb=8000 is outside its allowed values: kminKb to bufferMb x 1024 (with this simulation's own values), here 400 to 6144; it is not moved into them" in notes(2) and not of("experiment", 2),
    f"turn 2: a value outside its range is refused with the range, not moved into it: {notes(2)[:260]}")
n3 = notes(3)
say("'bufferMb' is not one of the fixed settings this session may change" in n3 and "'rtxMode' is not one of the fixed settings" in n3 and "measureFromMs=15 is outside its allowed values: 10 to simTimeMs - 100" in n3
    and "here 10 to 0" in n3 and not of("experiment", 3), f"turn 3: a closed setting, a knob and a value outside an empty range are refused: {n3[:330]}")
say("differ in more than one setting (pmax, routing)" in notes(4) and not of("experiment", 4), f"turn 4: a change of a fixed setting counts as a changed setting: {notes(4)[:200]}")

print("A CHANGE RUN AND STORED")
x5 = (of("experiment", 5) or [None])[0]
sims5 = {s["body"]["label"]: s for s in of("simulation", 5)}
xr = {q["label"]: q for q in (x5 or {}).get("body", {}).get("runs", [])}
say(x5 and xr["b"].get("fixed") == [{"setting": "pmax", "value": 0.5, "why": WHY_B}] and "fixed" not in xr["a"] and set(xr["b"]["params"]) == set(KN),
    f"the experiment record keeps the change with its design, the params stay the knobs: {json.dumps(xr.get('b'))[:200]}")
sb, sa = sims5.get("b", {}).get("body", {}), sims5.get("a", {}).get("body", {})
used = json.loads((S / "runs" / sb.get("run_id", "x") / "params.json").read_text()) if sb.get("run_id") else {}
say(sb.get("params", {}).get("pmax") == 0.5 and used.get("pmax") == 0.5 and sb.get("fixed_changed") == {"pmax": [0.2, 0.5]} and sb.get("why") == {"pmax": WHY_B} and "same_as" not in sb,
    f"b's simulation ran with pmax 0.5 (params and the run's params.json) and says what it changed and why: {json.dumps({k: sb.get(k) for k in ('run_id', 'fixed_changed', 'why')})[:200]}")
say(sa.get("same_as") == "S0" and "fixed_changed" not in sa, f"a, every setting as the baseline, is the baseline's result (reuse found): same_as {sa.get('same_as')}")
ev = {l.split(" ", 1)[0]: l for l in (of("evidence", 5) or [{"body": {"lines": []}}])[0]["body"]["lines"]}
say(f"; beyond the brief: pmax=0.5 (the brief: 0.2), because {WHY_B} |" in ev.get("b", "") and "beyond the brief" not in ev.get("a", ""),
    f"the evidence line of b says it (the KeyError of a non-knob key gone): {ev.get('b', '')[:200]}")
review = [u for u in sups if "THE SIMULATIONS PLANNED FOR IT:" in u]
say(review and f"; beyond the brief: pmax=0.5 (the brief: 0.2), because {WHY_B}" in review[-1] and loop.FIXED_SUPERVISOR in review[-1],
    "the supervisor's review request shows the planned simulation's change with its sentence, and the line that the session may change fixed settings")
ruling = [u for u in sups if "THE HARNESS'S CHECKS (facts):" in u]
say(ruling and f"beyond the brief: pmax=0.5 (the brief: 0.2), because {WHY_B}" in ruling[-1], "the ruling's request shows it too (the evidence line of b)")
say(of("verdict") and of("verdict")[0].get("by") == "supervisor" and not any("fixed" in k or "beyond" in k for q in of("review") + of("verdict") for k in q["body"]),
    "the review and the ruling have no new question or box about fixed settings")
x6 = (of("experiment", 6) or [None])[0]
sims6 = {s["body"]["label"]: s["body"] for s in of("simulation", 6)}
sc, sd = sims6.get("c", {}), sims6.get("d", {})
say(sc.get("same_as") == sims5.get("b", {}).get("id") and sc.get("fixed_changed") == {"pmax": [0.2, 0.5]} and sc.get("why") == {"pmax": WHY_B},
    f"c, b's settings with another sentence, is b's result (reuse found) and copies b's record of the change and its reason: same_as {sc.get('same_as')}")
say("same_as" not in sd and sd.get("params", {}).get("pmax") == 0.6 and sd.get("params", {}).get("seed") == 2 and type(sd.get("params", {}).get("seed")) is int
    and sd.get("fixed_changed") == {"pmax": [0.2, 0.6], "seed": [1, 2]}, f"d, which differs from b only in fixed values, is run (reuse not found); 0.6 as text and 2.0 read as 0.6 and 2: {sd.get('fixed_changed')}")
xline = next((l for u in users[-1:] for l in u.splitlines() if "explore: what a still higher marking chance" in l), "")
say("d {routing=adaptive, rtxMode=selective_repeat} [beyond the brief: pmax=0.6 (the brief: 0.2), because a still higher chance; seed=2 (the brief: 1), because another seed of the simulator]" in xline,
    f"the experiment line of the researcher's ledger text marks the designs beyond the brief: ...{xline[xline.find(' d {'):][:220]}")
budget_used = sum(1 for s in of("simulation") if s["turn"] >= 1 and "same_as" not in s["body"])
say(budget_used == 2, f"only b and d count against the budget: {budget_used}")

print("THE REPORT")
rep = json.loads((S / "report.json").read_text()) if (S / "report.json").is_file() else {}
sb_id = sims5.get("b", {}).get("id")
say(rep.get("recommendation") == KN and rep.get("beyond_brief", [{}])[0].get("setting") == "pmax" and rep["beyond_brief"][0]["evidence"] and all(e.startswith("S") for e in rep["beyond_brief"][0]["evidence"]),
    f"the report is accepted: its recommendation the knobs only, beyond_brief kept (its run id read as its simulation): {json.dumps(rep.get('beyond_brief'))[:200]}")
cl = rep.get("claims") or [{}, {}]
say(cl[0].get("beyond_brief") == [sb_id] and "beyond_brief" not in cl[1], f"the harness marks the claim whose evidence (C1, V1) rests on a simulation beyond the brief ({cl[0].get('beyond_brief')}), not the one on E0")
sc_py = (P / "harness/score.py").read_text() + (P / "harness/confirm.py").read_text() + (P / "harness/session_figures.py").read_text()
say("beyond_brief" not in sc_py, "nothing that scores or confirms a report reads beyond_brief (never scored)")

print("A TWO-HOST BRIEF, CONTROL.PY, /api/rdma")
r2 = subprocess.run([sys.executable, "-I", str(SCRIPTED), str(f), "--brief", "two-hosts-open", "--session", "f2", "--arm", "supervised", "--change-fixed", "on"],
                    env={**os.environ, "HOME": str(SCR / "home")}, capture_output=True, text=True, timeout=300)
say(r2.returncode == 2 and "--change-fixed on is for a brief of an RDMA network only" in r2.stderr and not (P / "sessions/f2").exists(),
    f"loop.py refuses --change-fixed on for a two-host brief, and leaves no folder: {r2.stderr.strip().splitlines()[-1][:160] if r2.stderr.strip() else r2.returncode}")
code = ("import json, sys; sys.path.insert(0, sys.argv[1]); import control\n"
        "out = []\n"
        "for body in ({'brief': 'two-hosts-open', 'change_fixed': True}, {'change_fixed': True}, {'brief': 'rdma-fixed-tiny', 'change_fixed': 'yes'}):\n"
        "    try:\n        control.start_session(body); out.append('started')\n"
        "    except control.Refused as e:\n        out.append([e.code, e.text])\n"
        "print(json.dumps(out))\n")
r3 = subprocess.run([sys.executable, "-I", "-c", code, str(P / "harness")], env={**os.environ, "HOME": str(SCR / "home")}, capture_output=True, text=True, timeout=120)
got = json.loads(r3.stdout.strip().splitlines()[-1]) if r3.stdout.strip() else []
say(len(got) == 3 and all(isinstance(g, list) and g[0] == 400 for g in got) and "RDMA brief only" in got[0][1] and "RDMA brief only" in got[1][1] and "true or false" in got[2][1],
    f"control.py refuses change_fixed for a two-host brief, for no brief, and for a value not true or false, before anything starts: {[g[1][:60] if isinstance(g, list) else g for g in got]}")
# control.py as it is run: without -I, its folder on the import path
srv = subprocess.Popen([sys.executable, str(P / "harness/control.py"), "--port", "8614"], cwd=str(SCR), env={**os.environ, "HOME": str(SCR / "home")}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    api = None
    for _ in range(40):
        try:
            api = json.loads(urllib.request.urlopen("http://127.0.0.1:8614/api/rdma", timeout=5).read())
            break
        except OSError:
            time.sleep(0.25)
finally:
    srv.terminate()
    srv.wait(timeout=10)
safe = (api or {}).get("safe") or {}
say(len(safe) == 28 and safe == {k: rdma.safe_text(k) for k in rdma.SAFE} and safe.get("kmaxKb") == "kminKb to bufferMb x 1024 (with this simulation's own values)",
    f"GET /api/rdma (a scratch server on 8614) gives safe: the 28 opened settings with their allowed values, e.g. reorderPkts: {safe.get('reorderPkts')!r}")

print("IN THE SAME PROCESS")
b = {**tools.load_brief("long-cable-compare-3"), **tools.MANIFEST}
b["outputs"], b["tools"] = rdma.outputs(b), rdma.tools_told(b["tools"])
tools.BRIEF = b
loop.FIXED.update(on=True, open=loop.fixed_open(b))
base = rdma.values(b)
acc, bad = rdma.fixed_ok([F("pmax", "0.3"), F("seed", 3.0), F("ecn", "on"), F("pfc", "on"), F("traffic", "ring"), F("ewmaGain", 0.001), F("kminKb", 2000), F("simTimeMs", 1001)], base, loop.FIXED["open"])
say([(x["setting"], x["value"], type(x["value"]).__name__) for x in acc] == [("pmax", 0.3, "float"), ("seed", 3, "int"), ("ecn", "on", "str")]
    and len(bad) == 4 and "traffic='ring' is not one of its allowed values: all_to_all or permutation" in bad[0] and "ewmaGain=0.001 is outside its allowed values: 0.0039 to 0.5" in bad[1]
    and "kminKb=2000 is outside its allowed values: 5 to kmaxKb (with this simulation's own values), here 5 to 1600" in bad[2] and "simTimeMs=1001 is outside its allowed values: 100 to 1000" in bad[3],
    f"fixed_ok: a number as text read, 3.0 as 3, a change to the brief's own value (pfc on) left out; a choice, a range, a bound from the simulation's values refused: {bad}")
say(len(loop.FIXED["open"]) == 28 and loop.fixed_open(b) == {k: rdma.safe_text(k) for k in rdma.SAFE}, "long-cable-compare-3 opens all 28")
for v in ("fan_in", "permutation_fan_in"):   # the traffic choices of 2026-12-30: only a brief that lists them (traffic_choices) may pick them
    a2, b2 = rdma.fixed_ok([F("traffic", v)], base, loop.FIXED["open"], b)
    say(not a2 and b2 == [f"traffic={v!r} is not one of its allowed values: all_to_all or permutation"],
        f"fixed_ok: traffic {v} (2026-12-30) is refused for long-cable-compare-3, which does not list it in traffic_choices: {b2}")
two = rdma.fixed_ok([F("pmax", 0.3), F("pmax", 0.4)], base, loop.FIXED["open"])[1]
say(two == ["pmax is changed twice in one simulation"], f"the same setting twice in one design is refused: {two}")
cp = rdma.combo_problems({**base, "kminKb": 2000, "minRateMbps": 30000, "bufferMb": 1})
say(len(cp) == 3, f"the pre-run combinations: kminKb above kmaxKb, kmaxKb above the buffer, minRate above the link: {cp}")
off = {**b, "system": {**b["system"], "pfc": "off"}}
say("paused_short_frac" not in rdma.outputs(off) and {"paused_short_frac", "paused_server_frac", "paused_long_frac"} <= set(rdma.outputs(off, ("pfc",))),
    "the measures widened for an opened pfc: a brief with pfc off lists the pause measures once pfc may change")
m = {"name": "q", "stat": "max", "of": "max_queue_kb", "t_from": None}
say(loop._from_s(m, [d("a"), d("late", [F("measureFromMs", 150)])]) == "0.1 (in late: 0.15)" and loop._from_s(m, [d("a")]) == "0.1",
    f"where a measurement starts: from each simulation's own measureFromMs: {loop._from_s(m, [d('a'), d('late', [F('measureFromMs', 150)])])!r}")
K3 = {"crossSiteKm": 1000, "routing": "adaptive", "ccMode": "dcqcn"}
rows = loop.plan([], [{"label": "a", "params": K3}, {"label": "b", "params": K3, "fixed": [F("pmax", 0.5)]}, {"label": "c", "params": {**K3, "routing": "ecmp"}, "fixed": [F("pmax", 0.5)]}])
ex = lambda sims, varies: {"tests": ["H1"], "needs": [{"for": "H1", "to_know": "x", "measure": "goodput_frac", "varies": varies, "simulations": sims}], "decision_rules": []}
np_ = lambda sims, varies: loop.needs_problem(ex(sims, varies), b, [q for q in rows if q["label"] in sims])
say(np_(["a", "b"], "pmax") is None and "also differ in routing" in (np_(["a", "c"], "pmax") or "") and "also differ in pmax" in (np_(["a", "c"], "routing") or "")
    and "also differ in routing" in (np_(["b", "c"], "pmax") or ""),
    f"needs_problem: a pair that differs in one fixed setting passes; one that also differs in a knob is refused: {np_(['a', 'c'], 'routing')}")
say(rows[0]["key"] != rows[1]["key"] and rows[1]["key"] == loop.plan([], [{"label": "b2", "params": K3, "fixed": [F("pmax", "0.5", "other")]}])[0]["key"],
    "design_key: a change of a fixed setting makes another simulation; the same change written otherwise is the same one")
L = [{"id": "S1", "type": "simulation", "turn": 1, "parent": "X1", "body": {"label": "b", "fixed_changed": {"pmax": [0.2, 0.5]}}}, {"id": "S2", "type": "simulation", "turn": 1, "parent": "X1", "body": {"label": "a"}}]
bp = lambda items: loop.beyond_problem(items, K3, b, L)
say(bp([{"setting": "pmax", "value": 0.5, "why": "w", "evidence": ["S1"]}]) is None and "the brief's own value" in bp([{"setting": "pmax", "value": 0.2, "why": "w", "evidence": ["S1"]}])
    and "not a simulation" in bp([{"setting": "pmax", "value": 0.5, "why": "w", "evidence": ["E1"]}]) and "no simulation its evidence names changed pmax" in bp([{"setting": "pmax", "value": 0.5, "why": "w", "evidence": ["S2"]}])
    and "outside its allowed values" in bp([{"setting": "pmax", "value": 2, "why": "w", "evidence": ["S1"]}]) and "not one of the fixed settings" in bp([{"setting": "bufferMb", "value": 2, "why": "w", "evidence": ["S1"]}])
    and "needs why" in bp([{"setting": "pmax", "value": 0.5, "why": "", "evidence": ["S1"]}]),
    "the report's beyond_brief is refused for the brief's own value, a non-simulation, a simulation that did not change it, a value out of range, a closed setting, no reason")
say((loop.check_report({**REPORT, "no_difference": [], "recommendation": {**K3, "pmax": 0.5}, "beyond_brief": []}, b, {"C1", "V1", "E0"}, [], lean=True) or "").startswith("report.recommendation contains a setting the brief fixes"),
    "a recommendation that names a fixed setting is still refused: the recommendation stays the knobs")
user_on = loop.fixed_part(b)
loop.FIXED.update(on=False, open={})
say(loop.fixed_part(b) == "" and len(user_on) > 6000, f"the request's part: {len(user_on):,} characters with the switch on for long-cable-compare-3 (28 settings), empty with it off")
print("RESULT:", "PASS" if not FAILED else f"FAIL ({len(FAILED)}): " + "; ".join(FAILED))
sys.exit(1 if FAILED else 0)
