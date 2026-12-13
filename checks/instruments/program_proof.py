"""The simulator with the instrument glue (simulator branch `instrument`), proved on stored runs before any model-written code runs:
    python3 -I program_proof.py SCRATCH BIN LIBDIR [P3_DIR]
P1  each run again with the new program, plainly: every file as stored (tools.same_files)
P2  each run again with three instruments written for this check (not by a model), built and run under the sandbox's limits: every file
    as stored but the instrument's record, and the record reproduces what the run already says:
      ports  (enqueue, dequeue, mark, drop, pause, forward, start, end): its drops = ports.csv drop_pkts, its pauses = paused_times;
             with P3_DIR (A + B's proof of s084/r001 with each port in the probe): the most queued, the marks and the bytes that left each
             switch port = the probe's own columns over the run
      flows  (send, done, end, sent(), delivered()): packets sent and wire bytes = flows.csv tx_data_pkts and tx_wire_bytes, delivered
             at the end = delivered_bytes, the time its data was all there = data_done_us, resends = summary.json's resent_pkts
      time   (tick every 1 ms, delivered(), queued(), paused()): one row per ms (300); the goodput from its delivered bytes = series.csv's
             goodput_gbps, row by row"""
import csv, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "harness"))
import instruments, rdma, tools

SCR, BIN, LIB = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve()
P3 = Path(sys.argv[4]).resolve() if len(sys.argv) > 4 else None
assert "scratch" in str(SCR)
SESS = Path.home() / "project/sessions"
RUNS = [tuple(x.split("/")) for x in os.environ["PROOF_RUNS"].split()] if os.environ.get("PROOF_RUNS") else [("s083", "r001"), ("s084", "r001"), ("s085", "r001")]
# PROOF_RUNS="s075/r006 s075/r013 s076/r004": runs with resends and drops (the default three have none of either)
FAILED = []

PORTS = """std::vector<double> qmax, out_bytes, marks, drops, pauses, fwd;
void start() {
    int n = ports();
    qmax.assign(n, 0); out_bytes.assign(n, 0); marks.assign(n, 0); drops.assign(n, 0); pauses.assign(n, 0); fwd.assign(n, 0);
    columns("port,qmax_kb,out_bytes,marks,drops,pauses,forwarded");
}
void enqueue(double t, const Port& p, const Pkt& k) { qmax[p.id] = std::max(qmax[p.id], queued(p) / 1024); }
void dequeue(double t, const Port& p, const Pkt& k) { out_bytes[p.id] += k.bytes; }
void mark(double t, const Port& p) { marks[p.id] += 1; }
void drop(double t, const Port& in, const Pkt& k) { drops[in.id] += 1; }
void pause(double t, const Port& p, bool on) { if (on) pauses[p.id] += 1; }
void forward(double t, const Port& in, const Port& out, const Pkt& k) { fwd[out.id] += 1; }
void end(double t) { for (int i = 0; i < ports(); i++) row({(double)i, qmax[i], out_bytes[i], marks[i], drops[i], pauses[i], fwd[i]}); }
"""
FLOWS = """std::vector<double> pkts, resent, done_t;
void start() {
    pkts.assign(flows(), 0); resent.assign(flows(), 0); done_t.assign(flows(), -1);
    columns("flow,pkts_sent,resent_pkts,delivered_bytes,sent_bytes,done_s");
}
void send(double t, const Flow& f, const Pkt& k, bool resend) { pkts[f.id] += 1; if (resend) resent[f.id] += 1; }
void done(double t, const Flow& f) { done_t[f.id] = t; }
void end(double t) { for (int i = 0; i < flows(); i++) row({(double)i, pkts[i], resent[i], delivered(i), sent(i), done_t[i]}); }
"""
TIME = """void start() { columns("t,delivered,long_queued_kb,paused_ports"); }
void tick(double t) {
    double d = 0, q = 0, np = 0;
    for (int i = 0; i < flows(); i++) d += delivered(i);
    for (int i = 0; i < ports(); i++) { const Port& p = port(i); if (p.kind == 2) q += queued(p) / 1024; if (paused(p)) np += 1; }
    row({t, d, q, np});
}
"""


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:70])


def plain(sid, rid):
    stored = SESS / sid / "runs" / rid
    out = SCR / f"P1_{sid}_{rid}"
    out.mkdir(parents=True)
    params = json.loads((stored / "params.json").read_text())
    cmd = [str(BIN)] + rdma.command(params, out)[1:]
    t0 = time.time()
    with open(SCR / f"P1_{sid}_{rid}.log", "w") as log:
        r = subprocess.run(cmd, cwd=out, env={"PATH": "/usr/bin:/bin", "LD_LIBRARY_PATH": str(LIB)}, stdout=log, stderr=log, timeout=1800)
    return r.returncode, round(time.time() - t0)


def listened(name, lib, every, sid, rid):
    stored = SESS / sid / "runs" / rid
    params = json.loads((stored / "params.json").read_text())
    return instruments.run(params, lib, every, SCR / f"P2_{name}_{sid}_{rid}", bin_path=BIN, lib_dir=LIB, time_s=1500)


print("BUILD (the check's own instruments, under the build limits)")
libs = {}
for name, text in (("ports", PORTS), ("flows", FLOWS), ("time", TIME)):
    lib, why = instruments.build(text, SCR / f"build_{name}")
    say(lib is not None, f"{name}: {'built' if lib else why}")
    libs[name] = lib
if FAILED:
    sys.exit(1)

print(f"RUNS (at once: {len(RUNS)} plain, {3 * len(RUNS)} with an instrument)")
with ThreadPoolExecutor(4 * len(RUNS)) as ex:
    fp = {(sid, rid): ex.submit(plain, sid, rid) for sid, rid in RUNS}
    fl = {(n, sid, rid): ex.submit(listened, n, libs[n], 0.001 if n == "time" else None, sid, rid) for n in libs for sid, rid in RUNS}
    rp = {k: f.result() for k, f in fp.items()}
    rl = {k: f.result() for k, f in fl.items()}

print("P1  PLAIN: THE NEW PROGRAM WITHOUT --instrument")
for (sid, rid), (rc, s) in rp.items():
    say(rc == 0 and tools.same_files(SESS / sid / "runs" / rid, SCR / f"P1_{sid}_{rid}"), f"{sid}/{rid}: every file as stored ({s} s)")

print("P2  WITH AN INSTRUMENT, UNDER THE SANDBOX")
num = lambda x: float(x) if x not in ("", None) else None
for (n, sid, rid), (rc, stopped, s) in rl.items():
    stored, d = SESS / sid / "runs" / rid, SCR / f"P2_{n}_{sid}_{rid}"
    same = rc == 0 and not stopped and tools.same_files(stored, d)
    rows, info = instruments.read_record(d) if rc == 0 else (None, f"exit {rc}, {stopped}")
    if rows is None:
        say(False, f"{n} on {sid}/{rid}: {info} (exit {rc}, {stopped}, {s} s)")
        continue
    bad = []
    if n == "ports":
        pc = list(csv.DictReader((stored / "ports.csv").open()))
        ports = list(csv.DictReader((d / "instrument.csv").open()))
        for i, (a, b) in enumerate(zip(ports, pc)):
            if float(a["drops"]) != float(b["drop_pkts"]) or float(a["pauses"]) != float(b["paused_times"]):
                bad.append((i, a["drops"], b["drop_pkts"], a["pauses"], b["paused_times"]))
        known = f"drops {sum(float(r['drops']) for r in ports):.0f} and pauses {sum(float(r['pauses']) for r in ports):.0f} over {len(ports)} ports = ports.csv"
        if P3 and sid == "s084" and (P3 / "probe.csv").exists():
            pr = list(csv.DictReader((P3 / "probe.csv").open()))
            step_ns = (float(pr[1]["t"]) - float(pr[0]["t"])) * 1e9
            named = {r["port"]: r for r in rows}
            worst = {"qmax": 0.0, "marks": 0.0, "bytes": 0.0}
            for p in [m.group(1) for c in pr[0] for m in [re.fullmatch(r"((?:L\d+|S\d+)_(?:L\d+|S\d+|h\d+))_qmax_kb", c)] if m]:
                r = named[p]
                qm = max(float(x[f"{p}_qmax_kb"]) for x in pr)
                mk = sum(float(x[f"{p}_marked"]) for x in pr)
                by = sum(float(x[f"{p}_gbps"]) * step_ns / 8 for x in pr)
                worst["qmax"] = max(worst["qmax"], abs(qm - float(r["qmax_kb"])) / max(1, qm))
                worst["marks"] = max(worst["marks"], abs(mk - float(r["marks"])))
                worst["bytes"] = max(worst["bytes"], abs(by - float(r["out_bytes"])) / max(1, by))
            ok3 = worst["qmax"] < 1e-5 and worst["marks"] == 0 and worst["bytes"] < 1e-4
            known += f"; the 48 switch ports against the probe's own columns: largest difference qmax {worst['qmax']:.1e}, marks {worst['marks']:.0f}, bytes {worst['bytes']:.1e}"
            if not ok3:
                bad.append(("probe", worst))
    elif n == "flows":
        fc = list(csv.DictReader((stored / "flows.csv").open()))
        pf = json.loads((stored / "summary.json").read_text()).get("per_flow")
        pf = pf if isinstance(pf, list) else list(pf.values()) if isinstance(pf, dict) else []
        mine = list(csv.DictReader((d / "instrument.csv").open()))
        for i, (a, b) in enumerate(zip(mine, fc)):
            if (float(a["pkts_sent"]), float(a["sent_bytes"]), float(a["delivered_bytes"])) != (float(b["tx_data_pkts"]), float(b["tx_wire_bytes"]), float(b["delivered_bytes"])):
                bad.append((i, "sent/delivered"))
            if (float(b["data_done_us"]) < 0) != (float(a["done_s"]) < 0) or (float(b["data_done_us"]) >= 0 and abs(float(a["done_s"]) * 1e6 - float(b["data_done_us"])) > 1e-3):
                bad.append((i, "done", a["done_s"], b["data_done_us"]))
            if i < len(pf) and float(a["resent_pkts"]) != float(pf[i]["resent_pkts"]):
                bad.append((i, "resent", a["resent_pkts"], pf[i]["resent_pkts"]))
        known = (f"{len(mine)} flows: packets {sum(float(r['pkts_sent']) for r in mine):.0f}, resends {sum(float(r['resent_pkts']) for r in mine):.0f}, "
                 f"delivered {sum(float(r['delivered_bytes']) for r in mine):.0f} bytes, done times = flows.csv and summary.json")
    else:
        sr = list(csv.DictReader((stored / "series.csv").open()))
        mine = [{k: float(v) for k, v in r.items()} for r in csv.DictReader((d / "instrument.csv").open())]
        gp = {round(b["t"], 6): (b["delivered"] - a["delivered"]) * 8 / (b["t"] - a["t"]) / 1e9 for a, b in zip(mine, mine[1:])}
        diffs = [abs(gp[round(float(r["t"]), 6)] - float(r["goodput_gbps"])) for r in sr if round(float(r["t"]), 6) in gp]
        worst = max(diffs) if diffs else None
        if len(mine) != 300 or not diffs or worst > 0.01:
            bad.append(("series", len(mine), len(diffs), worst))
        known = f"{len(mine)} rows; goodput from its delivered bytes against series.csv on {len(diffs)} rows: largest difference {worst} Gb/s"
    say(same and not bad, f"{n} on {sid}/{rid}: every file as stored {'yes' if same else 'NO'}; {known} ({s} s, {info.get('rows')} rows)"
        + (f"; differ: {bad[:3]}" if bad else ""))

print(f"\n{'PASS' if not FAILED else 'FAIL'}: {len(FAILED)} failed" + (f": {FAILED}" if FAILED else ""))
sys.exit(1 if FAILED else 0)
