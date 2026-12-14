"""B5 of s088's review (--idle-note on; the operator, 2026-12-14): a run's record and measure's readings over time say when every flow had all its
data, when that is before the end of their window. On s088's stored runs; nothing is simulated.
    python3 -I test_b5.py SCRATCH_DIR
B5.1  the last finish time from flows.csv: r010 0.986 s and r011 0.825 s (runs of 1 s); the 300 ms runs have flows still sending: none
B5.2  the run's record: r010's and r011's simulation records get the note and their evidence line says it; the 300 ms runs' do not
B5.3  measure's readings: off as before; on: over the whole measured part of r011 and r010, noted; over 0.25-0.75 s of r011 (before its flows
      finished), not noted; a 300 ms run, not noted; both measure and measure with --records
B5.4  start and server: --idle-note on with a brief of no RDMA network refused, no folder left; the server sends it when asked"""
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import say, setup, session, server, start, end, runs  # noqa: E402

loop, tools, rdma = setup(sys.argv[1])
meta, led, rep, brief = session(loop, tools, rdma, "s088")

print("B5.1  THE LAST FINISH TIME")
done = {r: tools.flows_done_s(r) for r in ("r001", "r002", "r010", "r011", "r012")}
say(done == {"r001": None, "r002": None, "r010": 0.985979, "r011": 0.8247, "r012": None}, f"{done}")

print("B5.2  THE RUN'S RECORD")
loop.IDLE_NOTE["on"] = True
sims = [r for r in led if r["type"] == "simulation" and "metrics" in r["body"]]
noted = {r["id"]: (r["body"]["run_id"], loop.run_idle(r["body"])) for r in sims}
long_ = sorted({run for run, n in noted.values() if n})
say(long_ == ["r010", "r011"], f"runs noted: {long_} (of {len({r['body']['run_id'] for r in sims})} runs)")
n11 = next(n for run, n in noted.values() if run == "r011")
say(abs(n11["idle_s"] - 0.1753) < 1e-6 and "the measured part" in n11["note"], f"r011: {n11['note']}")
short = [r["body"]["run_id"] for r in sims if float(r["body"]["params"].get("simTimeMs", 300)) <= 300]
say(short and not any(noted[r["id"]][1] for r in sims if r["body"]["run_id"] in short), f"the 300 ms runs ({len(set(short))}): none noted")
src = Path(loop.__file__).read_text()
say('+ (f" NOTE: {body[\'idle\'][\'note\']}" if "idle" in body else ""))' in src and 'body["idle"] = run_idle(body)' in src, "the experiment puts the note on the record and on its evidence line")

print("B5.3  MEASURE'S READINGS")
def read(fn, *a):
    out = fn(*a)
    return json.loads(out) if out.startswith("{") else {"error": out}
loop.IDLE_NOTE["on"] = False
off = read(tools.measure, "r011", "goodput_gbps", "mean")
say("idle" not in off and "NOTE" not in off.get("note", ""), f"off: r011 over its measured part, no note ({off.get('value')}, {off.get('from_s')}-{off.get('to_s')} s)")
loop.IDLE_NOTE["on"] = True
for fn in (tools.measure, tools.measure_r):
    name = fn.__name__
    a = read(fn, "r011", "goodput_gbps", "mean")
    b = read(fn, "r011", "goodput_gbps", "mean", 0.25, 0.75)
    c = read(fn, "r010", "goodput_gbps", "mean")
    d = read(fn, "r002", "goodput_gbps", "mean")
    say(a.get("idle", {}).get("all_done_s") == 0.8247 and a.get("value") == off.get("value") and "NOTE: every flow of r011" in a["note"], f"{name}: r011 {a.get('from_s')}-{a.get('to_s')} s noted, the value unchanged ({a.get('value')})")
    say("idle" not in b and "NOTE" not in b.get("note", ""), f"{name}: r011 0.25-0.75 s, not noted ({b.get('value')})")
    say(c.get("idle", {}).get("all_done_s") == 0.985979, f"{name}: r010 {c.get('from_s')}-{c.get('to_s')} s noted")
    say("idle" not in d and "error" not in d, f"{name}: r002 (300 ms), not noted")
print("  the note r011's reading gets:", a["note"][a["note"].index("NOTE"):])
loop.IDLE_NOTE["on"] = False

print("B5.4  START AND SERVER")
nordma = next((p.stem for p in (Path(os.environ["HOME"]) / "project/briefs").glob("*.json") if not tools.is_rdma(json.loads(p.read_text()))), None)
code, err, left = start(["--brief", nordma, "--arm", "plain", "--idle-note", "on", "--budget", "1"])
say(code != 0 and "--idle-note on is for a brief of an RDMA network only" in err and not left, f"--idle-note on with {nordma}: refused, no folder left ({err.strip().splitlines()[-1][:80] if err.strip() else '-'})")
base = {"brief": "long-cable-compare-3", "arm": "supervised", "no_rival": True, "ideas": True}
o = server({"on": {**base, "idle_note": True}, "not a boolean": {**base, "idle_note": "on"}, "left out": base})
cmd = lambda k: " ".join((o.get(k) or {}).get("cmd") or [])
ref = lambda k: (o.get(k) or {}).get("refused", [None])[0]
say("--idle-note on" in cmd("on") and ref("not a boolean") == 400 and "--idle-note" not in cmd("left out"), "the server: sent when asked; refused as a non-boolean; left out: not sent")
end()
