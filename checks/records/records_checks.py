"""A + B (plans/2026-12-12-measurement-design.md, section 6): the new records against the numbers already known, on stored runs; no model, no
simulation.
  A1 flow_rate: the flows' rates summed = the series' goodput_gbps, every row of every run
  A2 flows: goodput and ideal summed = summary.json's; by class = its by_class; the lowest share = metrics' slowest_flow_frac; the largest gap of
     the flows of a class = metrics' max_gap_local_pkts / max_gap_cross_pkts
  A3 ports: drops summed = summary.json's drops_pkts; the ports of each switch kind counted = probe.json's; the largest headroom needed of the long
     cables' ends = summary.json's cables
  B  (OUT_DIR of program_proof.py, the runs made with --probePorts): each switch port's columns against the probe's own columns by kind: the
     kind's qmax = the largest of its ports' (the same text), the kind's paused = the average of its ports', the marks summed over the measured
     part = probe.json's marked_pkts; the data each leaf put on an uplink (enqueued) against the data that left that port (sent): the queue
     they imply never below 0 and never above the largest the port held
    python3 -I records_checks.py SESSIONS_DIR PROOF_OUT_DIR SID [SID ...]"""
import csv, json, math, re, sys
from pathlib import Path

HARNESS = Path(__file__).resolve().parents[2] / "harness"
sys.path.insert(0, str(HARNESS))
import records  # noqa: E402

SESS, PROOF, SIDS = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:]
bad, n_runs, n_rows = [], 0, 0


def close(a, b, rel=1e-4, absol=2e-3):
    return a is not None and b is not None and abs(a - b) <= max(absol, rel * max(abs(a), abs(b)))


for sid in SIDS:
    for rd in sorted((SESS / sid / "runs").glob("r[0-9][0-9][0-9]")):
        if not (rd / "metrics.json").is_file() or not (rd / "goodput.csv").is_file():
            continue
        n_runs += 1
        tag = f"{sid}/{rd.name}"
        s, m = json.loads((rd / "summary.json").read_text()), json.loads((rd / "metrics.json").read_text())
        cols, rows = records.flow_rate(rd)
        ser = [l.split(",") for l in (rd / "series.csv").read_text().splitlines() if l.strip()]
        gi = ser[0].index("goodput_gbps")
        st = {round(float(r[0]), 9): float(r[gi]) for r in ser[1:]}
        n_rows += len(rows)
        off = [(r[0], sum(r[1:]), st.get(round(r[0], 9))) for r in rows if not close(sum(r[1:]), st.get(round(r[0], 9)), absol=0.002 * len(r))]
        if len(rows) != len(st) or off:
            bad.append(f"{tag} A1: {len(rows)} rows of {len(st)}; {off[:2]}")
        fl = records.flows(rd)
        if not (close(sum(f["goodput_gbps"] for f in fl), s["goodput_gbps"], absol=0.01) and close(sum(f["ideal_gbps"] for f in fl), s["ideal_gbps"], absol=0.01)):
            bad.append(f"{tag} A2 sums")
        for c, v in (s.get("by_class") or {}).items():
            if not close(sum(f["goodput_gbps"] for f in fl if f["class"] == c), v["goodput_gbps"], absol=0.01):
                bad.append(f"{tag} A2 class {c}")
        if "slowest_flow_frac" in m and not close(min(f["share"] for f in fl if f["share"] is not None), m["slowest_flow_frac"], absol=1e-5):
            bad.append(f"{tag} A2 slowest {min(f['share'] for f in fl)} vs {m['slowest_flow_frac']}")
        for c, k in (("local", "max_gap_local_pkts"), ("cross_site", "max_gap_cross_pkts")):
            mine = [f["max_gap_pkts"] for f in fl if f["class"] == c]
            if k in m and mine and max(mine) != m[k]:
                bad.append(f"{tag} A2 {k} {max(mine)} vs {m[k]}")
        po = records.ports(rd)
        if sum(p["drop_pkts"] for p in po) != s["drops_pkts"]:
            bad.append(f"{tag} A3 drops")
        pj = rd / "probe.json"
        if pj.is_file():
            pk = json.loads(pj.read_text()).get("ports") or {}
            for k, v in pk.items():
                if sum(1 for p in po if p["kind"] == k) != v.get("ports"):
                    bad.append(f"{tag} A3 ports of kind {k}")
        lc = (s.get("cables") or {}).get("long_cables")
        if lc and lc.get("port_ends"):
            longs = [p for p in po if p["cable_delay_us"] > records.rdma.LONG_US]
            if len(longs) != lc["port_ends"] or not close(max(p["headroom_needed_kb"] for p in longs), lc["headroom_needed_kb_max"], absol=0.01):
                bad.append(f"{tag} A3 long cables")
print(f"A: {n_runs} stored runs of {', '.join(SIDS)}, {n_rows} rows of flow rates")

# B: the runs made with each switch port's own columns
n_b = 0
for d in sorted(PROOF.glob("*_P3")):
    p = d / "probe.csv"
    if not p.is_file():
        continue
    n_b += 1
    lines = [l.split(",") for l in p.read_text().splitlines() if l.strip()]
    head, body = lines[0], lines[1:]
    ix = {c: i for i, c in enumerate(head)}
    ports = [c[:-len("_qmax_kb")] for c in head if re.fullmatch(r"(L\d+|S\d+)_(L\d+|S\d+|h\d+)_qmax_kb", c)]
    kind = {pt: records.port_kind(pt.split("_")[0], pt.split("_")[1], 0) for pt in ports}
    # the cable's length decides short or long: from the run's ports.csv (records.ports)
    lens = {q["port"]: q["kind"] for q in records.ports(d)}
    kind = {pt: lens.get(pt, kind[pt]) for pt in ports}
    pj = json.loads((d / "probe.json").read_text())
    marked = {k: 0 for k in records.rdma.PROBE_KINDS}
    frm = pj.get("from_s")
    step = float(body[1][0]) - float(body[0][0])
    worst = []
    for r in body:
        t = float(r[0])
        for k in records.rdma.PROBE_KINDS:
            mine = [pt for pt in ports if kind[pt] == k]
            if not mine:
                continue
            qs = [r[ix[f"{pt}_qmax_kb"]] for pt in mine]
            if max(qs, key=float) != r[ix[f"{k}_qmax_kb"]] and not close(max(map(float, qs)), float(r[ix[f"{k}_qmax_kb"]]), rel=1e-5, absol=1e-6):
                worst.append((t, k, "qmax"))
            if k != "to_server":
                pa = sum(float(r[ix[f"{pt}_paused"]]) for pt in mine) / len(mine)
                if not close(pa, float(r[ix[f"{k}_paused"]]), rel=1e-4, absol=1e-6):
                    worst.append((t, k, "paused", pa, r[ix[f"{k}_paused"]]))
            if frm is not None and t - step >= frm - 1e-12:
                marked[k] += sum(int(r[ix[f"{pt}_marked"]]) for pt in mine)
    for k, v in (pj.get("ports") or {}).items():
        if frm is not None and v.get("ports") and marked[k] != v.get("marked_pkts"):
            worst.append(("measured part", k, "marked", marked[k], v.get("marked_pkts")))
    # each leaf's uplinks: data put on it (enqueued, leaf<j>_up_spine<k>_gbps) and data that left it (L<j>_S<k>_gbps)
    for pt in ports:
        a, b = pt.split("_")
        if not (a.startswith("L") and b.startswith("S")):
            continue
        cin, cout, q = f"leaf{a[1:]}_up_spine{b[1:]}_gbps", f"{pt}_gbps", f"{pt}_qmax_kb"
        held, most = 0.0, max(float(r[ix[q]]) for r in body) * 1024
        for r in body:
            held += (float(r[ix[cin]]) - float(r[ix[cout]])) * step * 1e9 / 8
            if held < -2048 or held > most * 1.02 + 2048:
                worst.append((r[0], pt, "queue implied", round(held), round(most)))
                break
    if worst:
        bad.append(f"{d.name} B: {worst[:3]}")
    print(f"B: {d.name}: {len(ports)} switch ports, {len(body)} rows: {'as the kinds say' if not worst else 'DIFFERS'}")
print(f"B: {n_b} runs with each switch port's own columns")
for b in bad[:20]:
    print("  FAIL", b)
print("PASS" if not bad else f"FAIL: {len(bad)}")
sys.exit(1 if bad else 0)
