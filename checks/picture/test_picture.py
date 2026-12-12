"""Each simulation's picture (--picture on; plans/2026-12-11-simulation-picture-plan.md; the operator, 2026-12-11: "Picture: replay first. The
supervisor sees only the simulations at hand. Longest queue split before and after the start of measuring."). Scripted, on a scratch copy.

  A  the numbers, on fake run folders, against hand-computed ones: the 25 ms means as shares of their ideal (all flows, within a site, between
     sites), the drops split at measureFromMs (the row at measureFromMs counts before), the longest queue at each kind of port split the same
     way (short and long cables apart only where long-cable ports are in use), each flow's share and largest gap, the header's note on the
     start spread; a run without a probe record ("longest queue: not recorded", the rest stands); more than 32 flows (the 8 lowest, the 8 largest
     gaps, a count); a class with no flows has no line.
  B  one scripted session of the arm supervised (harness_checks/scripted.py) on a tiny RDMA brief (the change-fixed check's: 2 spines, 2 leaves, 2
     servers each, 100 ms, a simulation in about 2 s) with --picture on: turn 1 H1 (a = the baseline, reused; b), its test sent back once and
     repaired; turn 2 H2 (c; b2 = b's settings, reused), a guess citing E1; turn 3 the report. Each fresh simulation ran with the probe every 1 ms
     (picture_probe.csv, 100 rows; no probe.csv left for the researcher's tools), its record keeps its picture, the same as read again from its
     files. The researcher's ledger text has each picture under its simulation's line, a reused simulation "its picture: under S..";
     the repair request's list of what was measured has them too. The supervisor: the ruling holds the blocks of the simulations its rules name
     and no others (H2's: c and, through b2, b; not the baseline's); the design review of H2 the block of b under b2's planned line; the ground
     review the blocks of the simulations E1 names; the findings look on X0 the baseline's; its lists of what was measured before none.
  C  the same script with --picture off: no picture stored, no probe record, no block in any request, session.json without the flag.
  D  refusals: loop.py --picture on with a two-host brief (no folder left), --picture off for a session that has it, --picture on for one that
     has it not; control.py: picture for a two-host brief, for a continued session, a value not true or false; for a new RDMA session it adds
     --picture on to the loop's command (Popen replaced, nothing started).
    python3 -I test_picture.py SCRATCH_DIR [HARNESS_DIR]"""
import csv, json, os, re, shutil, subprocess, sys, time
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
os.environ["HOME"] = str(SCR / "home")
sys.path.insert(0, str(P / "harness"))
import loop, picture, tools  # noqa: E402
FAILED = []


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:70])


# ---- A: fake run folders
def fake(d, long=False, probe=True, flows=None, classes=("local", "cross_site"), spread=5000):
    """100 ms, measured from 50 ms. goodput: 2 x t_ms in the first 25 ms (mean 26), then 20, 30, 40 Gb/s; ideal 40 (within a site 0.8 of it, ideal
    20; between sites 0.2 of it, ideal 20). drops: 0, 7 from 30 ms, 9 from 50 ms (the row at 50 ms), 12 from 90 ms. Probe: up_short 11 at 20 ms and
    3 at 70 ms; down_short 5 at 10 ms and 22 at 99 ms; to_server 1, 8 at 50 ms (before) and 9 at 51 ms (after); long cables 30/40 up, 50/60 down."""
    d.mkdir(parents=True)
    (d / "params.json").write_text(json.dumps({"simTimeMs": 100, "measureFromMs": 50, "startSpreadUs": spread}))
    gp = lambda ms: 2.0 * ms if ms <= 25 else 20.0 if ms <= 50 else 30.0 if ms <= 75 else 40.0
    drops = lambda ms: 0 if ms < 30 else 7 if ms < 50 else 9 if ms < 90 else 12
    with (d / "series.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t", "goodput_gbps", "local_gbps", "cross_site_gbps", "sent_gbps", "drops", "max_queue_kb"])
        for ms in range(1, 101):
            g = gp(ms)
            w.writerow([f"{ms / 1000:.3f}", g, (0.8 * g if "local" in classes else 0) if len(classes) > 1 else g, 0.2 * g if "cross_site" in classes and len(classes) > 1 else 0, g, drops(ms), 0])
    if probe:
        q = {k: [0.0] * 101 for k in picture.QUEUES}
        q["up_short"][20], q["up_short"][70] = 11.0, 3.0
        for ms in range(1, 51):
            q["up_short"][ms] = max(q["up_short"][ms], 1.0)
            q["to_server"][ms] = 1.0
        q["down_short"][10], q["down_short"][99] = 5.0, 22.0
        q["to_server"][50], q["to_server"][51] = 8.0, 9.0
        if long:
            q["up_long"][40], q["up_long"][60], q["down_long"][45], q["down_long"][80] = 30.0, 40.0, 50.0, 60.0
        with (d / "probe.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["t"] + [f"{k}_qmax_kb" for k in picture.QUEUES] + ["to_server_qmean_kb", ""])
            for ms in range(1, 101):
                w.writerow([f"{ms / 1000:.3f}"] + [q[k][ms] for k in picture.QUEUES] + [0, ""])
    by_class = {"local": {"flows": 2, "ideal_gbps": 20}, "cross_site": {"flows": 1, "ideal_gbps": 20}} if len(classes) > 1 else {"local": {"flows": len(flows or []), "ideal_gbps": 40}}
    fl = flows if flows is not None else [{"flow": 0, "class": "cross_site", "goodput_gbps": 10.0, "ideal_gbps": 20.0, "max_gap_pkts": 7},
                                          {"flow": 1, "class": "local", "goodput_gbps": 15.0, "ideal_gbps": 20.0, "max_gap_pkts": 0},
                                          {"flow": 2, "class": "local", "goodput_gbps": 19.0, "ideal_gbps": 20.0, "max_gap_pkts": 3}]
    cables = {"server_cables": {"port_ends": 16}, "short_cables": {"port_ends": 4 if long else 8}, **({"long_cables": {"port_ends": 4}} if long else {})}
    (d / "summary.json").write_text(json.dumps({"ideal_gbps": 40, "by_class": by_class, "cables": cables, "per_flow": fl}))
    return d


print("A  THE NUMBERS, ON FAKE RUN FOLDERS")
F = SCR / "fake"
d1 = fake(F / "r1")
p1 = picture.of_run(d1, d1 / "probe.csv")
say(p1["goodput"] == {"all": [0.65, 0.5, 0.75, 1.0], "local": [1.04, 0.8, 1.2, 1.6], "cross_site": [0.26, 0.2, 0.3, 0.4]},
    f"the 25 ms means as shares of their ideal (all 26/40, 20/40, 30/40, 40/40; within a site and between sites 0.8 and 0.2 of it over 20): {p1['goodput']}")
say(p1["drops"] == {"before": 9, "after": 3}, f"drops split at measureFromMs (the row at 50 ms counts before: 9; after 12 - 9 = 3): {p1['drops']}")
say(p1["queue"] == {"before": {"up_short": 11.0, "up_long": 0.0, "down_short": 5.0, "down_long": 0.0, "to_server": 8.0},
                    "after": {"up_short": 3.0, "up_long": 0.0, "down_short": 22.0, "down_long": 0.0, "to_server": 9.0}},
    f"the longest queue per kind of port, split at measureFromMs (to_server 8 at 50 ms before, 9 at 51 ms after): {p1['queue']}")
say([(x["flow"], x["share"], x["gap"]) for x in p1["flows"]] == [(0, 0.5, 7), (1, 0.75, 0), (2, 0.95, 3)], f"each flow: goodput / ideal and its largest gap: {[(x['flow'], x['share'], x['gap']) for x in p1['flows']]}")
t1 = picture.text(p1, "S2 b (r002)")
want1 = ["S2 b (r002), its picture, read by the harness from the simulation's own files: 100 ms, measured from 50 ms; the flows start in the first 5 ms",
         "goodput as a share of its ideal, every 25 ms from 0 ms:", "  all flows: 0.65 0.50 0.75 1.00", "  within a site: 1.04 0.80 1.20 1.60", "  between sites: 0.26 0.20 0.30 0.40",
         "packets dropped: 9 before 50 ms, 3 after",
         "longest queue before 50 ms, KB: leaf to spine 11; spine to leaf 5; leaf to server 8", "longest queue after 50 ms, KB: leaf to spine 3; spine to leaf 22; leaf to server 9",
         "each flow, over the measured part: share of its ideal, largest gap in packets:", "  f0 between sites: 0.50, gap 7", "  f1 within a site: 0.75, gap 0", "  f2 within a site: 0.95, gap 3"]
say(t1 == want1, "the block reads as written by hand, line for line" + ("" if t1 == want1 else ": " + " | ".join(t1)))
d2 = fake(F / "r2", long=True)
t2 = picture.text(picture.of_run(d2, d2 / "probe.csv"), "S3 c (r003)")
say("longest queue before 50 ms, KB: leaf to spine 11 (short cables), 30 (long); spine to leaf 5 (short cables), 50 (long); leaf to server 8" in t2
    and "longest queue after 50 ms, KB: leaf to spine 3 (short cables), 40 (long); spine to leaf 22 (short cables), 60 (long); leaf to server 9" in t2,
    "with long-cable ports in use, short and long cables apart, before and after")
d3 = fake(F / "r3", probe=False)
p3 = picture.of_run(d3, None)
t3 = picture.text(p3, "S2 b (r002)")
say(p3["queue"] is None and "longest queue: not recorded" in t3 and t3[:6] == want1[:6] and t3[-4:] == want1[-4:] and len(t3) == len(want1) - 1,
    "a run without a probe record: \"longest queue: not recorded\", one line instead of two, the rest stands")
many = [{"flow": i, "class": "local", "goodput_gbps": float(i + 1), "ideal_gbps": 41.0, "max_gap_pkts": 10 * i} for i in range(40)]
d4 = fake(F / "r4", flows=many, classes=("local",), spread=0)
t4 = picture.text(picture.of_run(d4, d4 / "probe.csv"), "S5 e (r005)")
low = [l.strip().split(":")[0] for l in t4[t4.index("  the 8 with the lowest share:") + 1:t4.index("  the 8 with the largest gap:")]]
gaps = [l.strip().split(":")[0] for l in t4[t4.index("  the 8 with the largest gap:") + 1:-1]]
say(low == [f"f{i} within a site" for i in range(8)] and gaps == [f"f{i} within a site" for i in range(39, 31, -1)] and t4[-1] == "  and 24 more flows, not listed"
    and "40 flows, of which:" in t4[t4.index("  the 8 with the lowest share:") - 1],
    f"40 flows: the 8 lowest shares (f0..f7), the 8 largest gaps (f39..f32), and a count: {t4[-1].strip()}")
say(not any(l.startswith("  between sites:") for l in t4) and "  within a site: 0.65 0.50 0.75 1.00" in t4 and t4[0].endswith("every flow starts at 0 ms"),
    "every flow within a site: no line between sites; a start spread of 0: \"every flow starts at 0 ms\"")
loop.PICTURE["on"] = False
say(loop.picture_block({"id": "S1", "body": {"picture": p1, "label": "b", "run_id": "r002"}}, {}, set(), "  ") == [] and loop.cited_pictured({"type": "simulation", "body": {}}, "x", [], set()) == "x",
    "with the switch off no block is made")

# ---- B: a scripted session with --picture on
lc = json.loads((P / "briefs/long-cable-compare-3.json").read_text())
system = {**lc["system"], "crossSiteKm": 200, "ccMode": "dcqcn"}
system.update(spines=2, leaves=2, hostsPerLeaf=2, leafSites="AB", spineSites="AB", hostGbps=2, fabricGbps=2, simTimeMs=100, measureFromMs=20, startSpreadUs=2000)
knobs = {"routing": {"choices": ["adaptive", "ecmp"], "default": "adaptive", "meaning": "adaptive: each packet takes the uplink with the fewest bytes queued; ecmp: every packet of a flow takes the same uplink"},
         "rtxMode": {"choices": ["go_back_n", "selective_repeat"], "default": "selective_repeat", "meaning": "what the sender resends after a gap"}}
system.pop("rtxMode")
tiny = {"id": "rdma-pic-tiny", "program": "rdma", "description": lc["description"], "system": system, "knobs": knobs,
        "goal": {"kind": "given", "target": {"measure": "goodput_frac", "direction": "max"}, "conditions": []}, "limits": {"simulations": 6, "simulations_per_experiment": 3}}
(P / "briefs/rdma-pic-tiny.json").write_text(json.dumps(tiny, indent=1) + "\n")
KN = {"routing": "adaptive", "rtxMode": "selective_repeat"}
def d(label, **kn): return {"label": label, "params": {**KN, **kn}}
def turn(**k): return {"observations": "read", "findings": [], "requests": [], "whys": [], "hypotheses": [], "drop": [], "experiment": None, "objections": [], "decisions": [], "report": None, **k}
def test(h, rule, *runs): return {"kind": "test", "tests": [h], "question": "", "runs": list(runs), "measurements": [], "decision_rules": [{"for": h, "decision_rule": rule, "rival": "the script's rival", "rival_predicts": "failed"}]}
R1, R2 = "goodput_frac@b > goodput_frac@a", "goodput_frac@c > goodput_frac@b2"
REPORT = {"goal": "the largest goodput_frac", "recommendation": dict(KN), "expected": {"goodput_frac": 0.7}, "limit": "the long cables (E0)", "explanation": "the script's explanation",
          "holds_when": "two sites 200 km apart", "breaks_when": "longer cables", "claims": [{"text": "the baseline delivers part of the ideal", "evidence": ["E0"]}], "open_questions": []}
SCRIPT = {"answers": [
    turn(whys=[{"about": ["E0"], "result": "the baseline delivers part of the ideal", "guess": "the adaptive routing spreads the packets over both uplinks", "revises": None}],
         hypotheses=[{"from_why": "Y1", "text": "ecmp delivers less of the ideal than adaptive routing"}, {"from_why": "Y1", "text": "go-back-n delivers less of the ideal under ecmp"}],
         experiment=test("H1", R1, d("a"), d("b", routing="ecmp"))),
    {"decision_rule": R1, "rival": "the script's rival, repaired", "rival_predicts": "failed", "runs": []},
    turn(whys=[{"about": ["E1"], "result": "b delivers another share of the ideal than a", "guess": "the routing decides how the uplinks fill", "revises": None}],
         experiment=test("H2", R2, d("c", routing="ecmp", rtxMode="go_back_n"), d("b2", routing="ecmp"))),
    turn(report=REPORT)],
    "supervisor": [{"records_show": "what the script reads in them", "nearest_earlier": "none", "defect": "none", "because": "the script's supervisor finds no defect"},
                   {"reads": "what the script reads", "stronger_rival": "none", "rival_is_weak": False, "under_rival": "it would fail", "rival_outcome": "failed", "doubt_if": "nothing",
                    "because": "the script sends it back once", "defect": "threshold", "feedback": "the script's feedback: say what the margin is"}]}


def scripted(sid, flag, script=SCRIPT, brief="rdma-pic-tiny", extra=()):
    f = SCR / f"{sid}.answers.json"
    f.write_text(json.dumps(script))
    r = subprocess.run([sys.executable, "-I", str(SCRIPTED), str(f), "--brief", brief, "--session", sid, "--arm", "supervised", *(["--picture", flag] if flag else []), *extra],
                       env={**os.environ, "HOME": str(SCR / "home")}, capture_output=True, text=True, timeout=1500)
    (SCR / f"{sid}.log").write_text(r.stdout[-4000:] + "\n---\n" + r.stderr[-4000:])
    return r


def opened(sid):
    S = P / "sessions" / sid
    led = [x for x in (json.loads(l) for l in (S / "ledger.jsonl").read_text().splitlines() if l.strip()) if x["type"] not in ("draft", "scratch")]
    rd = lambda n, dflt: json.loads((S / n).read_text()) if (S / n).is_file() else dflt
    return S, led, json.loads((S / "session.json").read_text()), rd("users_sent.json", []), rd("supervisor_sent.json", [])


print("B  A SCRIPTED SESSION WITH --picture on")
t0 = time.time()
r = scripted("p1", "on")
S, led, meta, users, sups = opened("p1")
of = lambda ty, t=None: [x for x in led if x["type"] == ty and (t is None or x["turn"] == t)]
sims = {x["body"]["label"]: x for x in of("simulation")}
say(r.returncode == 0 and "Traceback" not in r.stderr and of("report") and len(of("verdict")) == 2, f"the session ran to its report with two rulings ({time.time() - t0:.0f} s, exit {r.returncode}, {meta.get('how')!r})")
say((meta.get("flags") or {}).get("picture") is True, "session.json: flags.picture true")
s0, sb, sc, sa, sb2 = (sims.get(k, {"id": "?", "body": {}}) for k in ("default", "b", "c", "a", "b2"))
fresh = [s0, sb, sc]
pp = lambda s: S / "runs" / s["body"].get("run_id", "x") / picture.FILE
rows = [len(pp(s).read_text().splitlines()) - 1 if pp(s).is_file() else 0 for s in fresh]
say(all(isinstance(s["body"].get("picture"), dict) and s["body"]["picture"].get("queue") for s in fresh) and rows == [100, 100, 100]
    and not any((S / "runs" / s["body"]["run_id"] / f).exists() for s in fresh for f in ("probe.csv", "probe.json")),
    f"each fresh simulation (S0, b, c) ran with the probe every 1 ms ({rows} rows of {picture.FILE}), its record keeps its picture with the queues, and no probe.csv is left for the researcher's tools")
again = [picture.of_run(S / "runs" / s["body"]["run_id"], pp(s)) for s in fresh]
say(again == [s["body"]["picture"] for s in fresh], "each stored picture is what its files give when read again")
say(sa["body"].get("same_as") == s0["id"] and "picture" not in sa["body"] and sb2["body"].get("same_as") == sb["id"] and "picture" not in sb2["body"],
    f"the reused simulations (a: {sa['body'].get('same_as')}, b2: {sb2['body'].get('same_as')}) store no picture of their own")
head = lambda s: f"{s['id']} {s['body'].get('label')} ({s['body'].get('run_id')}), its picture, read by the harness"
last = users[-1] if users else ""
blk = lambda s, ind: "\n".join(ind + l for l in picture.text(s["body"]["picture"], f"{s['id']} {s['body']['label']} ({s['body']['run_id']})"))
e1 = of("evidence", 1)[0]["body"]["lines"] if of("evidence", 1) else ["", ""]
e2 = of("evidence", 2)[0]["body"]["lines"] if of("evidence", 2) else ["", ""]
la, lb = (next((l for l in e1 if l.startswith(x + " ")), "") for x in ("a", "b"))
lc_, lb2 = (next((l for l in e2 if l.startswith(x + " ")), "") for x in ("c", "b2"))
say(f"    {of('evidence', 0)[0]['body']['lines'][0]}\n{blk(s0, '      ')}\n" in last and f"    {la}\n      its picture: under {s0['id']}\n    {lb}\n{blk(sb, '      ')}\n" in last
    and f"    {lc_}\n{blk(sc, '      ')}\n    {lb2}\n      its picture: under {sb['id']}" in last and last.count("its picture, read by the harness") == 3,
    "the researcher's ledger text (turn 3): each picture right under its simulation's line, once; a reused simulation keeps its line and \"its picture: under S..\"")
rep_u = [u for u in users if u.startswith("YOUR TEST OF H1 WAS SENT BACK")]
say(rep_u and f"WHAT HAS BEEN MEASURED SO FAR:\n  [E0] {of('evidence', 0)[0]['body']['lines'][0]}\n{blk(s0, '    ')}\n\n" in rep_u[0],
    "the repair request: its list of what was measured holds the baseline's picture under its line")
ruling2 = [u for u in sups if "THE HARNESS'S CHECKS (facts):" in u and "THE HYPOTHESIS H2" in u]
named2 = ruling2[0].split("THE SIMULATIONS THIS TEST'S RULES NAME, as measured:\n", 1)[1].split("\n\n", 1)[0] if ruling2 else ""
say(ruling2 and head(sc) in named2 and head(sb) in named2 and ruling2[0].count("its picture, read by the harness") == 2 and head(s0) not in ruling2[0] and "its picture: under" not in ruling2[0],
    "the ruling on H2: the blocks of the simulations its rules name (c, and b through b2), and no others (not the baseline's)")
ruling1 = [u for u in sups if "THE HARNESS'S CHECKS (facts):" in u and "THE HYPOTHESIS H1" in u]
named1 = ruling1[0].split("THE SIMULATIONS THIS TEST'S RULES NAME, as measured:\n", 1)[1].split("\n\n", 1)[0] if ruling1 else ""
before1 = ruling1[0].split("THE BASELINE and what was measured before:\n", 1)[1].split("\n\n", 1)[0] if ruling1 else "x"
say(ruling1 and head(s0) in named1 and head(sb) in named1 and ruling1[0].count("its picture, read by the harness") == 2 and "picture" not in before1,
    "the ruling on H1: the blocks of a (the baseline's, its first) and b; its list of what was measured before has one line per simulation")
design2 = [u for u in sups if "THE SIMULATIONS PLANNED FOR IT:" in u and "THE HYPOTHESIS H2" in u]
planned = design2[0].split("THE SIMULATIONS PLANNED FOR IT:\n", 1)[1].split("\n\n", 1)[0] if design2 else ""
say(design2 and re.search(r"  b2 \{[^\n]*\(already run as " + sb["id"] + r": [^\n]*\n" + re.escape(blk(sb, "    ")), planned) and planned.count("its picture") == 1,
    "the design review of H2: the block of the earlier simulation it reuses (b) under b2's planned line, and no other")
ground2 = [u for u in sups if "THE RECORDS THE NEW GUESS CITES:" in u and "The guess of why: the routing decides how the uplinks fill" in u]
cites = ground2[0].split("THE RECORDS THE NEW GUESS CITES:\n", 1)[1].split("\n\nEVERY READING", 1)[0] if ground2 else ""
say(ground2 and f"    {la}\n{blk(s0, '      ')}\n    {lb}\n{blk(sb, '      ')}" in cites and cites.count("its picture, read by the harness") == 2,
    "the ground review of the guess citing E1: the blocks of the simulations E1 names, under their lines")
look0 = [u for u in sups if "THE RESULTS YOU ARE ASKED ABOUT (X0)" in u]
say(look0 and head(s0) in look0[0] and look0[0].count("its picture, read by the harness") == 1, "the findings look on X0: the baseline's block")
say(all("WHAT HAS BEEN MEASURED SO FAR:\n" not in u or "its picture" not in u.split("WHAT HAS BEEN MEASURED SO FAR:\n", 1)[1].split("\n\n", 1)[0] for u in sups),
    "the supervisor's lists of everything measured so far keep one line per simulation")

print("C  THE SAME SCRIPT WITH --picture off")
r = scripted("p0", "off")
S0_, led0, meta0, users0, sups0 = opened("p0")
sims0 = [x for x in led0 if x["type"] == "simulation"]
say(r.returncode == 0 and not any("picture" in x["body"] for x in sims0) and not any(p.name in (picture.FILE, "probe.csv", "probe.json") for p in (S0_ / "runs").rglob("*"))
    and "picture" not in (meta0.get("flags") or {}) and not any("its picture" in u for u in users0 + sups0) and len(sims0) == len(of("simulation")),
    "off: no picture stored, no probe record, no flag, no block in any request")
strip = lambda u: re.sub(r"\n *its picture: under S\d+", "", re.sub(r"\n( *)S\d+ \S+ \(r\d+\), its picture, read by the harness[^\n]*(\n\1(goodput|  |packets|longest|each flow)[^\n]*)*", "", u))
say(len(users0) == len(users) and all(strip(a) == b for a, b in zip(users, users0)) and len(sups0) == len(sups) and all(strip(a) == b for a, b in zip(sups, sups0)),
    f"every request of the session with the switch on, its blocks taken out, is the request with it off ({len(users)} to the researcher, {len(sups)} to the supervisor)")
say(meta.get("prompt") and meta.get("prompt") == meta0.get("prompt"), f"the researcher's instructions are the same on and off, byte for byte ({len(meta.get('prompt') or ''):,} characters)")

print("D  REFUSALS")
r = scripted("p2", "on", brief="two-hosts-open")
say(r.returncode == 2 and "--picture on is for a brief of an RDMA network only" in r.stderr and not (P / "sessions/p2").exists(),
    f"loop.py refuses --picture on for a two-host brief and leaves no folder: {r.stderr.strip().splitlines()[-1][:120] if r.stderr.strip() else r.returncode}")
r = scripted("p1", "off", script={"answers": []}, brief="rdma-pic-tiny")
say(r.returncode == 2 and "session p1 works with the pictures of its simulations, so --picture off does not apply to it" in r.stderr, "loop.py: a continued session keeps its pictures (--picture off refused)")
r = scripted("p0", "on", script={"answers": []}, brief="rdma-pic-tiny")
say(r.returncode == 2 and "session p0 works without the pictures of its simulations, so --picture on does not apply to it" in r.stderr, "loop.py: and one without keeps that (--picture on refused)")
code = ("import json, sys; sys.path.insert(0, sys.argv[1]); import control\n"
        "out = []\n"
        "for body in ({'brief': 'two-hosts-open', 'picture': True}, {'session': 'p0', 'picture': True}, {'picture': True}, {'brief': 'rdma-pic-tiny', 'picture': 'yes'}):\n"
        "    try:\n        control.start_session(body); out.append('started')\n"
        "    except control.Refused as e:\n        out.append([e.code, e.text])\n"
        "class Fake:\n    pid = 1\n    def poll(self): return 0\n"
        "cmds = []\n"
        "control.subprocess.Popen = lambda cmd, **k: (cmds.append(cmd), Fake())[1]\n"
        "control.running_now = lambda: []\n"
        "control.start_session({'brief': 'rdma-pic-tiny', 'picture': True, 'arm': 'supervised'})\n"
        "control.start_session({'brief': 'rdma-pic-tiny', 'arm': 'supervised'})\n"
        "print(json.dumps([out, cmds]))\n")
r3 = subprocess.run([sys.executable, "-I", "-c", code, str(P / "harness")], env={**os.environ, "HOME": str(SCR / "home")}, capture_output=True, text=True, timeout=120)
got, cmds = json.loads(r3.stdout.strip().splitlines()[-1]) if r3.stdout.strip() else ([], [])
say(len(got) == 4 and all(isinstance(g, list) and g[0] == 400 for g in got) and "RDMA brief only" in got[0][1] and "a session that is continued keeps its own setting" in got[1][1]
    and "RDMA brief only" in got[2][1] and "true or false" in got[3][1],
    f"control.py refuses picture for a two-host brief, a continued session, no brief, a value not true or false: {[g[1][:50] if isinstance(g, list) else g for g in got]}")
say(len(cmds) == 2 and " --picture on" in " ".join(cmds[0]) and "--picture" not in " ".join(cmds[1]), "control.py: a new RDMA session with picture true gets --picture on, one without gets no --picture")

print("RESULT:", "PASS" if not FAILED else "FAIL " + " | ".join(FAILED))
sys.exit(1 if FAILED else 0)
