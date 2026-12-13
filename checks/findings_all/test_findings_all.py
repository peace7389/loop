"""The supervisor's findings without a cap (2026-12-13, --findings-all; the operator: "Remove the limit of two findings per look for the supervisor
(SUP_FINDINGS). It may raise as many as it sees. Ask it to list them with the most important first: the one that concerns the largest part of the
result on top. Show them to the researcher in that order. Keep everything else about findings as it is. With the switch for this off, stored
requests rebuild byte for byte."): checks before any session.
    python3 -I test_findings_all.py SCRATCH_DIR
A1  the texts: off, the asking text and the answer format as before (at most 2, maxItems 2); on, the text asks for as many as it sees, listed with
    the most important first, and the format has no cap; nothing else in the text differs
A2  the look (sup_findings_of, with a stand-in): off keeps the first 2 of 5, on all 5 in the order given; the format sent says so; the same with
    the parts the look may carry (claims, parks)
A3  recording (take_sup_findings, on s085's ledger): off records 2, on all 4 valid ones in the order given; one without a number is still left out
    with its note; the researcher's FINDINGS list shows them in that order
A4  start and server: session.json's flags get findings_all; a continued session keeps its own (--findings-all on on one without it: refused);
    the server sends --findings-all on for findings_all true, nothing when it is left out, refuses a non-boolean, never for a continued session
A5  a scripted session (real ns-3, two-hosts-open-2, no rival), on and off: the supervisor's look after turn 1 names 3 findings: on, all 3 recorded
    in that order, and turn 2's FINDINGS list shows them in that order; off, the first 2
The stored requests with every switch off are rebuilt, byte for byte, by the rebuild check of the merged tree."""
import json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREE = HERE.parent.parent
REAL = Path("/home/chunguck.kim/project")
PY = "/home/chunguck.kim/miniforge3/bin/python3"
SCR = Path(sys.argv[1]).resolve()
assert "scratch" in str(SCR) or "scr_" in str(SCR)
shutil.rmtree(SCR, ignore_errors=True)
FAILED = []
sys.argv = sys.argv[:1]
sys.path.insert(0, str(TREE / "harness"))
import loop  # noqa: E402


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


print("A1  THE TEXTS")
ask0, sch0, cap0 = loop.sup_findings_now()
say(cap0 == 2 and ask0 is loop.SUP_FINDINGS_ASK and ask0.startswith("FINDINGS (findings, at most 2, or none): ") and sch0 is loop.FINDINGS_SCHEMA
    and sch0["properties"]["findings"]["maxItems"] == 2, "off: the asking text and the answer format as before (at most 2, maxItems 2)")
loop.FINDINGS_ALL["on"] = True
ask1, sch1, cap1 = loop.sup_findings_now()
loop.FINDINGS_ALL["on"] = False
head = "FINDINGS (findings, as many as you see, or none; list them with the most important first: the one that concerns the largest part of the result on top): "
say(cap1 is None and ask1.startswith(head) and ask1[len(head):] == ask0[len("FINDINGS (findings, at most 2, or none): "):] and "maxItems" not in sch1["properties"]["findings"]
    and sch1["properties"]["findings"]["items"] == sch0["properties"]["findings"]["items"] and sch1["required"] == sch0["required"],
    "on: as many as it sees, the most important first; no cap in the format; the rest of the text and the format unchanged")
print("     on: " + ask1[:len(head) + 40] + "...")

print("A2  THE LOOK")
L = [json.loads(l) for l in (REAL / "sessions/s085/ledger.jsonl").read_text().splitlines() if l.strip()]
L = [r for r in L if r["type"] not in ("draft", "scratch")]
brief = json.loads((REAL / "sessions/s085/session.json").read_text()).get("brief") or {}
if isinstance(brief, str):
    brief = json.loads((REAL / f"briefs/{brief}.json").read_text())
five = [{"about": ["T5"], "text": f"finding {k}: the cross-site goodput is {k}0% below the within-site one", "name": f"gap {k}"} for k in range(1, 6)]
for on in (False, True):
    loop.FINDINGS_ALL["on"] = on
    asked = []
    def stand_in(model, user, schema, asked=asked):
        asked.append((user, schema))
        return {"findings": [dict(f) for f in five], "readings": [], "parks": []}
    due = [r["id"] for r in L if r["type"] == "experiment"][-1:]
    items, saw = loop.sup_findings_of("m", brief, L, due, ask_fn=stand_in)
    u, sch = asked[-1]
    items2, saw2, whole = loop.sup_findings_of("m", brief, L, due, ask_fn=stand_in, also=("THE EXTRA PART", {"parks": loop.PARK_ANSWERS}))
    u2, sch2 = asked[-1]
    want = five if on else five[:2]
    say([f["name"] for f in items] == [f["name"] for f in want] and [f["name"] for f in items2] == [f["name"] for f in want]
        and (("maxItems" not in sch["properties"]["findings"] and "maxItems" not in sch2["properties"]["findings"]) if on else
             (sch["properties"]["findings"]["maxItems"] == 2 and sch2["properties"]["findings"]["maxItems"] == 2))
        and ((head in u and head in u2) if on else ("at most 2, or none" in u and "at most 2, or none" in u2)) and sch2["required"] == ["findings", "parks"],
        f"{'on' if on else 'off'}: {len(items)} of 5 kept, in the order given; the format sent {'has no cap' if on else 'caps at 2'}, also with the look's other parts")
loop.FINDINGS_ALL["on"] = False

print("A3  RECORDING")
loop.LEDGER = SCR / "a3_ledger.jsonl"   # append() writes each record there too, as in a session
SCR.mkdir(parents=True, exist_ok=True)
four = [dict(f) for f in five[:4]]
four.insert(2, {"about": ["T5"], "text": "a finding with no measured number", "name": "no number"})
turn = max(r["turn"] for r in L) + 1
for on in (False, True):
    loop.FINDINGS_ALL["on"] = on
    Lx = [dict(r) for r in L]
    n0 = len(Lx)
    got = loop.take_sup_findings(Lx, turn, [dict(f) for f in four], "X1")
    new = Lx[n0:]
    fnd = [r for r in new if r["type"] == "finding"]
    notes = [r for r in new if r["type"] == "note"]
    want = ["gap 1", "gap 2"] if not on else ["gap 1", "gap 2", "gap 3", "gap 4"]
    block = loop.findings_block(Lx, turn + 1, None)
    pos = [block.find(f"[{i}] raised by the supervisor in turn {turn}") for i in got]
    say([r["body"].get("name") for r in fnd] == want and got == [r["id"] for r in fnd] and all(p >= 0 for p in pos) and pos == sorted(pos)
        and (len(notes) == (1 if on else 0)) and (not on or "it states no measured number" in notes[0]["body"]["text"]),
        f"{'on' if on else 'off'}: recorded {[r['id'] for r in fnd]} ({', '.join(want)}), {len(notes)} left out with its note; the FINDINGS list shows them in that order")
loop.FINDINGS_ALL["on"] = False

print("A4  START AND SERVER")
src = (TREE / "harness/loop.py").read_text()
flags_line = next(l for l in src.splitlines() if '"flags": {"budget": a.budget' in l)
say('**({"findings_all": True} if FINDINGS_ALL["on"] else {})' in flags_line and 'FINDINGS_ALL["on"] = kept_fa if was else a.findings_all == "on"' in src,
    "session.json's flags get findings_all when it is on; a continued session keeps its own")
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
for name, body in (("on", {**base, "findings_all": True}), ("left out", base), ("not a boolean", {**base, "findings_all": "on"}),
                   ("continued", {**base, "findings_all": True, "session": "s084"})):
    got.clear()
    try:
        control.start_session(body, who="test")
        out[name] = {"cmd": got[0] if got else None}
    except control.Refused as e:
        out[name] = {"refused": [e.args[0], str(e.args[1])[:160]] if len(e.args) > 1 else str(e)}
    control.STARTED.clear(); control.SESSION.clear()
print(json.dumps(out))
'''
h4 = home("server")
shutil.copytree(REAL / "sessions/s084", h4 / "project/sessions/s084", ignore=shutil.ignore_patterns("runs"))
r = subprocess.run([PY, "-I", "-c", probe, str(h4 / "project/harness")], cwd=h4 / "project/harness", env={**os.environ, "HOME": str(h4), "PYTHONDONTWRITEBYTECODE": "1"},
                   capture_output=True, text=True, timeout=120)
try:
    o = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    print(r.stdout[-1500:], r.stderr[-2500:])
    o = {}
cmd = lambda k: " ".join((o.get(k) or {}).get("cmd") or [])
say("--findings-all on" in cmd("on") and "--findings-all" not in cmd("left out") and (o.get("not a boolean") or {}).get("refused", [None])[0] == 400
    and (o.get("continued") or {}).get("cmd") and "--findings-all" not in cmd("continued"),
    f"the server: on sends --findings-all on; left out nothing; \"on\" refused ({(o.get('not a boolean') or {}).get('refused')}); a continued session never gets it")

KN = dict(udpRate="2Gbps", queuePkts=100, tcpVariant="TcpCubic", duration=2, seed=1)
d = lambda label, w: {"label": label, "params": {"weightUdp": w, **KN}}
def turn_(**k): return {"observations": "read", "findings": [], "requests": [], "drop": [], "decisions": [], "report": None, "whys": [], "hypotheses": [], "experiment": None, **k}
REPORT = {"goal": "the largest UDP goodput", "recommendation": {"weightUdp": 0.7, "udpRate": "2Gbps", "queuePkts": 100, "tcpVariant": "TcpCubic", "duration": 2},
          "limit": "the part of the link: C1 shows it", "explanation": "a larger part gives UDP more", "claims": [{"text": "UDP gets more with a larger part", "evidence": ["C1", "V1"]}], "open_questions": []}
ANS = [turn_(whys=[{"about": ["E0"], "result": "UDP gets about half of the link at the default part", "guess": "the scheduler gives each flow its part", "revises": None, "competes_with": None}],
             hypotheses=[{"from_why": "Y1", "text": "UDP goodput rises with its part"}],
             experiment={"kind": "test", "tests": ["H1"], "question": "", "runs": [d("a", 0.3), d("b", 0.7)], "measurements": [],
                         "decision_rules": [{"for": "H1", "decision_rule": "udp_goodput_bps@b > udp_goodput_bps@a"}]}),
       turn_(decisions=[{"id": f, "action": "close", "refs": ["E0"], "reason": ""} for f in ("F1", "F2", "F3")],
             hypotheses=[{"from_why": "Y1", "text": "UDP goodput at the part 0.7 is above 1 Gbps"}]),
       turn_(report=REPORT)]
THREE = {"findings": [{"about": ["E0"], "text": f"{t}", "name": n} for t, n in (("TCP's goodput is 40% below its half of the link", "the largest"),
                                                                               ("the queue is full for the last 1.2 s", "the second"),
                                                                               ("UDP's goodput varies by 3% between seconds", "the third"))]}
if "--no-a5" not in sys.argv:
    print("A5  A SCRIPTED SESSION, ON AND OFF")
    for on in (True, False):
        sid = "fa1" if on else "fa0"
        h = home(f"session_{sid}")
        f = SCR / f"{sid}.answers.json"
        f.write_text(json.dumps({"answers": ANS, "supervisor": {"findings": [THREE]}}))
        env = {**os.environ, "HOME": str(h), "SCRIPTED_SET": json.dumps({"BATCH_FIRST": False}), "NR_UNEXPECTED": str(SCR / f"{sid}.unexpected.jsonl"), "PYTHONDONTWRITEBYTECODE": "1"}
        r = subprocess.run([PY, "-I", str(TREE / "checks/no_rival/scripted_nr.py"), str(f), "--brief", "two-hosts-open-2", "--session", sid, "--budget", "8", "--arm", "supervised",
                            "--no-rival", "on", "--ideas", "on", *(["--findings-all", "on"] if on else [])], env=env, capture_output=True, text=True, timeout=3000)
        S = h / f"project/sessions/{sid}"
        led = [json.loads(l) for l in (S / "ledger.jsonl").read_text().splitlines() if l.strip()] if (S / "ledger.jsonl").is_file() else []
        meta = json.loads((S / "session.json").read_text()) if (S / "session.json").is_file() else {}
        users = json.loads((S / "users_sent.json").read_text()) if (S / "users_sent.json").is_file() else []
        sup = json.loads((S / "supervisor_sent.json").read_text()) if (S / "supervisor_sent.json").is_file() else []
        unexpected = (SCR / f"{sid}.unexpected.jsonl").read_text() if (SCR / f"{sid}.unexpected.jsonl").is_file() else ""
        if "Traceback" in r.stderr or not led:
            print(r.stdout[-1500:], r.stderr[-3000:])
        say(bool(meta.get("flags", {}).get("findings_all")) == on and meta.get("how") == "done by the model" and not unexpected,
            f"{sid}: ran to its report (how: {meta.get('how')}; flags findings_all {meta.get('flags', {}).get('findings_all')}; unexpected requests: {unexpected[:120] or 'none'})")
        fs = [r for r in led if r["type"] == "finding" and r.get("by") == "supervisor"]
        want = ["the largest", "the second", "the third"] if on else ["the largest", "the second"]
        looks = [x for x in sup if "THE RESULTS YOU ARE ASKED ABOUT" in x]
        say([r["body"].get("name") for r in fs] == want and all(r["turn"] == 1 for r in fs) and looks and ((head in looks[0]) if on else ("at most 2, or none" in looks[0])),
            f"{sid}: the look after turn 1 asked {'for as many as it sees, the most important first' if on else 'for at most 2'}; recorded {[(r['id'], r['body'].get('name')) for r in fs]}")
        blk = users[1].split("FINDINGS", 1)[1] if len(users) > 1 and "FINDINGS" in users[1] else ""
        pos = [blk.find(f"[{r['id']}] raised by the supervisor in turn 1") for r in fs]
        say(len(users) > 1 and all(p >= 0 for p in pos) and pos == sorted(pos), f"{sid}: turn 2's FINDINGS list shows them in that order ({[r['id'] for r in fs]} at {pos})")

print(f"\n{'PASS' if not FAILED else 'FAIL: ' + '; '.join(FAILED)}")
sys.exit(1 if FAILED else 0)
