"""3d and 3e of the operator's decisions of 2026-12-18 (plans/autopilot.md): --evidence-checks and --run-labels, both off by default.
Records and answers only: no draft is read, no model is asked (the supervisor's review is a stand-in made from its stored record), nothing is
simulated, built or run (the proof is a stand-in), and loop.py is started only up to its argument checks with the model server's list a stand-in.
    python3 -I test_names.py SCRATCH_DIR
E1  s106's last answer (answers.jsonl, turn 12), its report alone through sort_out on the ledger at the start of turn 12 (mode budget). Off: the
    first attempt refused for C11, C12 and asked again; the second kept with the safeguard's note, word for word N62, and beyond_brief as
    report.json keeps it. On: accepted at the first attempt without a note, C11 and C12 read as their experiments' simulations (X8: S14, S15;
    X9: S16, S17), the rest of the report as off kept it
E2  every stored report with beyond_brief (change-fixed sessions): off byte for byte as the bundle's harness (fb53f10b) gives it; on the same,
    but for s106's
R1  runs_named on the three stored requests: s101 I1 base, dctcp -> r001, r005 (the one run with dctcp); s104 I2 hpcc_r002 -> r002; s108 I1
    R001inst -> r001; made-up names: dcqcn (several runs), r001_r002 (two ids), km5 and error001 (no run) left out alone, each with why
R2  instrument_step on every stored instrument request (13): off byte for byte as stored and as the bundle's harness; on the same, but the four
    refused for a name (s089 I1, s101 I1, s104 I2, s108 I1), which go on to the review and the proof on the runs named rightly; the made-up
    base + dcqcn goes on with r001 and says why dcqcn was left out; dcqcn alone is refused, with why
N6  the three cases of checks/instruments/test_instruments.py N6 that build nothing (the text check, a run that does not exist, a name that
    begins with a run id and the supervisor's no), off as N6 asserts them, on the same but the missing run's words
S   start: loop.py takes both switches; session.json's flags get them; on without the switch each needs is refused, no folder left; a continued
    session keeps its own
T   the researcher's instructions and answer format with both switches on: the same as off (no text is added); their size with the bundle's
    switches; every brief's texts (checks/instruments/texts.py) byte for byte the bundle's"""
import json, os, shutil, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "after_s088"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import say, setup, texts, end, REAL, TREE, PY  # noqa: E402

SCR = Path(sys.argv[1]).resolve()
BASE = "fb53f10b"   # the branch bundle this one starts from
loop, tools, rdma = setup(sys.argv[1])
import records  # noqa: E402
import replay_names as rn  # noqa: E402
WORK = SCR / "work"
J = lambda x: json.dumps(x, sort_keys=True, default=str)

print("E1  S106'S LAST ANSWER")
L106 = rn.stored("s106")
brief = rn.open_as(loop, tools, records, "s106", WORK)
given = [json.loads(l) for l in (REAL / "sessions/s106/answers.jsonl").read_text().splitlines() if l.strip()][-1]
n62 = next(r for r in L106 if r["id"] == "N62")["body"]
kept = json.loads((REAL / "sessions/s106/report.json").read_text())
say(given["turn"] == 12 and given["answer"]["report"]["beyond_brief"][0]["evidence"] == ["E8", "E9", "C11", "C12"] and "C11, C12" in n62["reason"],
    f"stored: turn 12's answer, beyond_brief's evidence E8, E9, C11, C12; N62: {n62['reason'][:100]}")
cut = next(i for i, r in enumerate(L106) if r["type"] == "turn" and r["turn"] == 12) + 1


def attempt(on, second):
    loop.EVIDENCE_CHECKS["on"] = on
    t = loop.lean_fill({"report": json.loads(json.dumps(given["answer"]["report"])), "done": True}, brief)
    ok, no = loop.sort_out(t, brief, json.loads(json.dumps(L106[:cut])), 0, mode="budget", insist=False, supervised=True, second=second)
    return ok, no, [w for part, w in no if part == "report"]


WHY = "report.beyond_brief: evidence names C11, C12, which are not simulations of this session (give their S ids)"
ok, no, why = attempt(False, False)
say(ok["report"] is None and why == [WHY] and loop.report_asked_again(ok, no, "budget", 0), f"off, first attempt: refused ({why[0] if why else '-'}), and asked again")
ok_off, no_off, why = attempt(False, True)
note = f"accepted although {ok_off.get('report_note')}: this is the last turn's second attempt, and a report refused here would leave the session without one"
say(ok_off["report"] is not None and not why and ok_off.get("report_note") == WHY and note == n62["reason"], "off, second attempt: kept, with the note word for word N62's")
say(J(ok_off["report"]["beyond_brief"]) == J(kept["beyond_brief"]), f"off: beyond_brief as report.json keeps it: {kept['beyond_brief'][0]['evidence']}")
ok_on, no_on, why = attempt(True, False)
bb = ok_on["report"]["beyond_brief"][0]["evidence"] if ok_on["report"] else None
say(ok_on["report"] is not None and not why and not ok_on.get("report_note") and not loop.report_asked_again(ok_on, no_on, "budget", 0),
    f"on, first attempt: accepted, no note, not asked again (refused parts: {[p for p, _ in no_on]})")
sims = loop.evidence_sims(L106[:cut], checks=True)
say(bb == ["S14", "S15", "S16", "S17"] and sims["C11"] == sims["E8"] == ["S14", "S15"] and sims["C12"] == sims["E9"] == ["S16", "S17"],
    f"on: C11 -> {sims['C11']} (X8), C12 -> {sims['C12']} (X9), as E8 and E9; beyond_brief's evidence {bb}")
say(J({k: v for k, v in ok_on["report"].items() if k != "beyond_brief"}) == J({k: v for k, v in ok_off["report"].items() if k != "beyond_brief"})
    and J({k: v for k, v in ok_on.items() if k not in ("report", "report_note")}) == J({k: v for k, v in ok_off.items() if k not in ("report", "report_note")}),
    "on: the rest of the report, and of the answer, as off kept it")
say(J(attempt(True, True)[:2]) == J((ok_on, no_on)), "on, second attempt: the same as the first")
say(loop.evidence_sims(L106) == {k: v for k, v in loop.evidence_sims(L106, checks=True).items() if k.startswith("E")} and not any(k.startswith("C") for k in loop.evidence_sims(L106)),
    "evidence_sims without checks: the E ids only, as before")
loop.EVIDENCE_CHECKS["on"] = False

print("E2 + R2  EVERY STORED CASE, AGAINST THE BUNDLE'S HARNESS")
hb = SCR / "base_home"
(hb / "project/sessions").mkdir(parents=True)
subprocess.run(f"git -C {REAL} archive {BASE} harness | tar -x -C {hb / 'project'}", shell=True, check=True)
shutil.copytree(REAL / "briefs", hb / "project/briefs")
r = subprocess.run([PY, "-I", str(Path(__file__).resolve().parent / "replay_names.py"), str(SCR / "base.json")], env={**os.environ, "HOME": str(hb), "PYTHONDONTWRITEBYTECODE": "1"},
                   capture_output=True, text=True, timeout=600, cwd=hb / "project/harness")
if r.returncode:
    print(r.stdout[-2000:], r.stderr[-3000:])
base = json.loads((SCR / "base.json").read_text()) if (SCR / "base.json").is_file() else {"reports": {}, "instruments": {}}
off = {"reports": rn.reports(loop, tools, rdma, records, WORK), "instruments": rn.instruments(loop, tools, rdma, records, WORK)}
loop.EVIDENCE_CHECKS["on"] = loop.RUN_LABELS["on"] = True
on = {"reports": rn.reports(loop, tools, rdma, records, WORK), "instruments": rn.instruments(loop, tools, rdma, records, WORK)}
loop.EVIDENCE_CHECKS["on"] = loop.RUN_LABELS["on"] = False
say(len(off["reports"]) >= 18 and J(off["reports"]) == J(base["reports"]), f"E2 off: {len(off['reports'])} stored reports, sort_out's parts and refusals at both attempts byte for byte the bundle's")
diff = sorted(k for k in off["reports"] if J(off["reports"][k]) != J(on["reports"][k]))
say(diff == ["s106 turn 12"], f"E2 on: the same, but for {diff}")
say(len(off["instruments"]) == 13 and J(off["instruments"]) == J(base["instruments"]), f"R2 off: {len(off['instruments'])} stored instrument requests, their records byte for byte the bundle's")
L_all = {sid: rn.stored(sid) for sid in {k.split()[0] for k in off["instruments"]}}
as_stored = []
for k, v in off["instruments"].items():
    sid, iid = k.split()
    L = L_all[sid]
    i = next(j for j, x in enumerate(L) if x["id"] == iid)
    want = [{a: b for a, b in x.items() if a != "ts"} for x in L[i:i + len(v["records"])]]
    as_stored.append(J(v["records"]) == J(want) and v["records"][-1]["type"] == "result" and v["records"][-1]["parent"] == v["records"][1]["id"])
say(all(as_stored) and len(as_stored) == 13, f"R2 off: each one's records (the instrument, its request, the review where it had one, its result) word for word as the session wrote them ({sum(as_stored)} of {len(as_stored)})")
changed = sorted(k for k in off["instruments"] if J(off["instruments"][k]) != J(on["instruments"][k]))
say(changed == ["s089 I1", "s101 I1", "s104 I2", "s108 I1"], f"R2 on: the same, but for the four refused for a name: {changed}")
req = lambda v: v["records"][1]["body"]["args"]["runs"]
res = lambda v: v["records"][-1]["body"]
WANT = {"s101 I1": (["r001", "r005"], {"base": "r001", "dctcp": "r005"}, None), "s104 I2": (["r002"], {"hpcc_r002": "r002"}, None),
        "s108 I1": (["r001"], {"R001inst": "r001"}, None), "s089 I1": (["r001"], {"default": "r001"}, ["dcqcn_kmin1600", "dctcp_kmin800"])}
for k, (runs, as_, dropped) in WANT.items():
    o, n = off["instruments"][k], on["instruments"][k]
    said = res(n)["result"]
    say(res(o)["outcome"].get("refused") and not o["reviewed"] and req(n) == runs and len(n["reviewed"]) == 1 and n["proved"] == [runs]
        and res(n)["outcome"].get("as") == as_ and sorted(res(n)["outcome"].get("dropped") or []) == sorted(dropped or []) and "was not run" not in said
        and (dropped is None or all(f"{d}, because no run of this session has it as its id, label or setting" in said for d in dropped)),
        f"{k} {req(o)} -> {req(n)}: off refused ({res(o)['outcome']['refused'][:44]}...); on reviewed and proved on {runs}: " + " ".join(said.split())[:150])
loop.RUN_LABELS["on"] = True
made = rn.instruments(loop, tools, rdma, records, WORK, only={"s101 I1"}, runs_as={"s101 I1": ["base", "dcqcn"]})["s101 I1"]
said = res(made)["result"]
say(req(made) == ["r001"] and made["proved"] == [["r001"]] and "was not run" not in said
    and said.endswith("\nLeft out: dcqcn, because more than one run has it (r001, r002, r003, r007, r008, r009, r010, r011, r012, r013): name one by its run id."),
    "made up, s101 I1 with base, dcqcn: goes on with r001; " + said.split("\n")[-1][:120])
alone = rn.instruments(loop, tools, rdma, records, WORK, only={"s101 I1"}, runs_as={"s101 I1": ["dcqcn"]})["s101 I1"]
said = res(alone)["result"]
say(req(alone) == [] and not alone["proved"] and not alone["reviewed"] and said.startswith("I1 was not run: no name in runs stands for one simulation of this session already run")
    and "its simulations so far: r001 (default), r002 (km1_ad_dcqcn)" in said and "\nLeft out: dcqcn, because more than one run has it" in said,
    "made up, dcqcn alone: refused as a whole, with why: " + " ".join(said.split())[:130])
loop.RUN_LABELS["on"] = False
made_off = rn.instruments(loop, tools, rdma, records, WORK, only={"s101 I1"}, runs_as={"s101 I1": ["base", "dcqcn"]})["s101 I1"]
say(res(made_off)["result"].startswith("I1 was not run: dcqcn is not a simulation of this session already run") and not made_off["proved"],
    "made up, off: base, dcqcn refused as a whole, as before")

print("N6  THE CASES OF checks/instruments/test_instruments.py N6 THAT BUILD NOTHING, OFF AND ON")
GOOD = (TREE / "checks/instruments/program_proof.py").read_text().split('PORTS = """', 1)[1].split('"""', 1)[0]
REP = {"of": "pauses", "stat": "sum", "where": None, "equals": {"record": "ports", "of": "pauses", "stat": "sum", "where": None}}
N6 = [("text", {"says": "x", "code": "#include <cstdio>\nvoid start(){columns(\"t,a\");}", "every": None, "runs": ["r001"], "reproduces": None, "none_because": "none"}, {}),
      ("no run", {"says": "x", "code": GOOD, "every": None, "runs": ["r042"], "reproduces": None, "none_because": "none"}, {}),
      ("sent back", {"says": "each port's pauses", "code": GOOD, "every": None, "runs": ["r001_pauses"], "reproduces": REP, "none_because": None},
       {"only_reads": True, "measures_what_it_says": False, "because": "it counts drops, not pauses"})]
list_runs, n6 = tools.list_runs, {}
tools.list_runs, loop.INSTRUMENTS["on"] = (lambda: [{"id": "r001"}]), True
for on in (False, True):
    loop.RUN_LABELS["on"] = on
    rn.open_as(loop, tools, records, "s101", WORK / ("n6_on" if on else "n6_off"))
    loop.INSTRUMENTS["on"] = True
    led = [{"id": "S1", "turn": 1, "type": "simulation", "by": "simulator", "parent": None, "body": {"label": "base", "run_id": "r001"}}]
    for name, ins, answer in N6:
        tid = loop.instrument_step("m", tools.BRIEF, led, 3, None, ins, lambda *a: None, ask_fn=lambda m, u, s, answer=answer: answer,
                                   prove=lambda *a, **k: (_ for _ in ()).throw(AssertionError("no proof expected")))
        n6[(on, name)] = next(r for r in led if r["id"] == tid)["body"]["result"]
    n6[(on, "args")] = next(r for r in led if r["type"] == "request" and r["parent"] == "I3")["body"]["args"]["runs"]
tools.list_runs, loop.RUN_LABELS["on"] = list_runs, False
say(n6[(False, "text")].startswith("I1 was refused before it was built: ") and n6[(True, "text")] == n6[(False, "text")], "the text check: refused before it is built, off and on")
say(n6[(False, "no run")].startswith("I2 was not run: r042 is not a simulation of this session already run (an instrument runs on stored simulations; to have it on a test's")
    and n6[(False, "no run")].endswith("its simulations so far: r001 (base)"), "off, a run that does not exist: refused, the session's simulations named (as N6)")
say(n6[(True, "no run")] == "I2 was not run: no name in runs stands for one simulation of this session already run (each is left out below); its simulations so far: r001 (base)"
    "\nLeft out: r042, because no run of this session has it as its id, label or setting.", "on: refused as a whole, with why: " + n6[(True, "no run")].split("\n")[-1])
say(n6[(False, "args")] == n6[(True, "args")] == ["r001"] and n6[(False, "sent back")] == n6[(True, "sent back")]
    and n6[(True, "sent back")].startswith("I3 was sent back by the supervisor (G1) and was not built: it counts drops, not pauses"),
    "a name that begins with a run id (r001_pauses) is that run, and the supervisor's no comes back, off and on")

print("R1  RUNS_NAMED ON THE THREE STORED REQUESTS")
for k, names, want in (("s101 I1", ["base", "dctcp"], ({"base": "r001", "dctcp": "r005"}, {})), ("s104 I2", ["hpcc_r002"], ({"hpcc_r002": "r002"}, {})),
                       ("s108 I1", ["R001inst"], ({"R001inst": "r001"}, {}))):
    sid, iid = k.split()
    L = rn.stored(sid)
    before = L[:next(j for j, x in enumerate(L) if x["id"] == iid)]
    known = {q["body"]["run_id"] for q in before if q["type"] == "simulation" and q["body"].get("run_id")}
    got = loop.runs_named(names, before, known)
    say(got == want, f"{k} {names}: {got[0]}")
L = rn.stored("s101")
before = L[:next(j for j, x in enumerate(L) if x["id"] == "I1")]
known = {q["body"]["run_id"] for q in before if q["type"] == "simulation" and q["body"].get("run_id")}
found, dropped = loop.runs_named(["R005", "ccMode=dctcp", "km1000_ad_hpcc", "r003_ecmp", "dcqcn", "r001_r002", "km5", "error001"], before, known)
say(found == {"R005": "r005", "ccMode=dctcp": "r005", "km1000_ad_hpcc": "r004", "r003_ecmp": "r003"}, f"s101 before I1, found: {found}")
say(dropped == {"dcqcn": "more than one run has it (r001, r002, r003, r007, r008, r009, r010, r011, r012, r013): name one by its run id",
                "r001_r002": "it holds more than one run id (r001, r002)", "km5": "no run of this session has it as its id, label or setting",
                "error001": "no run of this session has it as its id, label or setting"}, f"left out alone, each with why: {dropped}")

print("S   START")
src = (TREE / "harness/loop.py").read_text()
flags_line = next(l for l in src.splitlines() if '"flags": {"budget": a.budget' in l)
say('**({"evidence_checks": True} if EVIDENCE_CHECKS["on"] else {})' in flags_line and '**({"run_labels": True} if RUN_LABELS["on"] else {})' in flags_line,
    "session.json's flags get evidence_checks and run_labels when on")
say("ec_on = bool(cf_flags.get(\"evidence_checks\")) if cf_flags is not None else" in src and "rl_on = kept_rl if was else a.run_labels == \"on\"" in src,
    "a continued session takes its own from its flags")
hs = SCR / "start_home"   # no simulator in it: nothing could run even if a check let a session through
(hs / "project/sessions").mkdir(parents=True)
shutil.copytree(TREE / "harness", hs / "project/harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
shutil.copytree(REAL / "briefs", hs / "project/briefs")
WRAP = r'''
import runpy, sys
sys.path.insert(0, sys.argv[1])
import requests, tools
class M:
    def json(self): return {"data": [{"id": "stand-in"}]}
def no(*a, **k): raise RuntimeError("not in a check")
requests.get, requests.post, tools.run_many = (lambda *a, **k: M()), no, no
sys.argv = [sys.argv[1] + "/loop.py"] + sys.argv[2:]
runpy.run_path(sys.argv[0], run_name="__main__")
'''


def start(args):
    before = set((hs / "project/sessions").iterdir())
    rr = subprocess.run([PY, "-I", "-c", WRAP, str(hs / "project/harness"), *args], env={**os.environ, "HOME": str(hs), "PYTHONDONTWRITEBYTECODE": "1"},
                        capture_output=True, text=True, timeout=120, cwd=hs / "project/harness")
    return rr.returncode, rr.stdout + rr.stderr, sorted(p.name for p in set((hs / "project/sessions").iterdir()) - before)


code, out, left = start(["--help"])
say(code == 0 and "--evidence-checks {on,off}" in out and "--run-labels {on,off}" in out, "loop.py takes --evidence-checks and --run-labels")
code, out, left = start(["--brief", "long-cable-compare-3", "--arm", "supervised", "--evidence-checks", "on", "--budget", "1"])
say(code != 0 and "--evidence-checks on needs --change-fixed on" in out and not left, f"--evidence-checks on without --change-fixed: refused, no folder left ({out.strip().splitlines()[-1][-90:]})")
code, out, left = start(["--brief", "long-cable-compare-3", "--arm", "supervised", "--records", "on", "--run-labels", "on", "--budget", "1"])
say(code != 0 and "--run-labels on needs --instruments on" in out and not left, f"--run-labels on without --instruments: refused, no folder left ({out.strip().splitlines()[-1][-90:]})")
m106 = json.loads((REAL / "sessions/s106/session.json").read_text())
(hs / "project/sessions/s900").mkdir()
(hs / "project/sessions/s900/session.json").write_text(json.dumps({**m106, "id": "s900", "flags": {**m106["flags"], "evidence_checks": True, "run_labels": True}}))
for arg, word in (("--evidence-checks", "works with --evidence-checks on, not off"), ("--run-labels", "works with --run-labels on, not off")):
    code, out, left = start(["--session", "s900", arg, "off"])
    say(code != 0 and word in out, f"a continued session with it on, asked {arg} off: refused ({out.strip().splitlines()[-1][-70:]})")

print("T   THE TEXTS")
bundle = ("SHOWN_SAME", "KEEP_OPEN")
sc0, sys0, _ = texts(loop, tools, rdma, "s116", extra=bundle)
sc1, sys1, _ = texts(loop, tools, rdma, "s116", extra=bundle + ("EVIDENCE_CHECKS", "RUN_LABELS"))
loop.EVIDENCE_CHECKS["on"] = loop.RUN_LABELS["on"] = False
say(sys0 == sys1 and J(sc0) == J(sc1), f"with both on, the instructions ({len(sys1):,} characters with s116's switches and --shown-same-answer, --keep-open) and the answer format are as with both off")
say(len(sys1) <= 10500, "within 10,500 characters")
(hb / "project/checks/sessions").mkdir(parents=True, exist_ok=True)
if not (hb / "project/ns-3.49").exists():
    os.symlink(REAL / "ns-3.49", hb / "project/ns-3.49")
made = []
for h, name in ((SCR / "home", "tree"), (hb, "base")):   # every brief, arm and mode, records and instruments off and on (checks/instruments/texts.py)
    rr = subprocess.run([PY, "-I", str(TREE / "checks/instruments/texts.py"), str(SCR / f"texts_{name}.json")], env={**os.environ, "HOME": str(h), "PYTHONDONTWRITEBYTECODE": "1"},
                        capture_output=True, text=True, timeout=600, cwd=h / "project/harness")
    made.append((SCR / f"texts_{name}.json").read_bytes() if not rr.returncode else rr.stderr[-500:].encode())
n = len(json.loads(made[0])) if made[0].startswith(b"{") else 0
say(n > 500 and made[0] == made[1], f"every brief's texts with these switches off ({n}, checks/instruments/texts.py): byte for byte the bundle's")
end()
