"""The fan-in reference runs' table (the operator, 2026-12-30 ~20:10, part B), from the runs' own records only (no new instrument):
goodput.csv (every flow's in-order delivered bytes, every 100 us: shares per group and window), summary.json (each flow's class and the
ideal the program used), ports.csv (whole-run drops, pauses, headroom given and needed per port), series.csv (drops since the start: the split
at 100 ms), probe.json (the probe over 100-600 ms: marks by kind of port), probe.csv (each port's own queue, with --probePorts), metrics.json
(resent share, reordering gaps), meta/<run>.json (wall time and largest memory of the process).
    python3 -I report_fanin.py          writes report.json and report.md beside it, prints report.md"""
import csv, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
W = {"100-300": (100000.0, 300000.0), "300-600": (300000.0, 599900.0)}   # goodput.csv's last sample is at 599.9 ms
ORDINARY = 16   # P4 and P5: the 16 ordinary flows come first in the list
NAME = {**{i: f"h{i}" for i in range(16)}, **{16 + l: f"L{l}" for l in range(4)}, **{20 + s: f"S{s}" for s in range(4)}}
KIND = {"P1": "all_to_all", "P2": "fan-in into leaf 0", "P3": "3 into server 0", "P4": "P2 + 16 ordinary", "P5": "P3 + 16 ordinary"}


def rows_at(path, times):
    """goodput.csv's rows at the given times (us): {t: [bytes of each flow]}"""
    want, out = set(times), {}
    with open(path) as f:
        r = csv.reader(f)
        next(r)
        for row in r:
            t = float(row[0])
            if t in want:
                out[t] = [int(x) for x in row[1:]]
    missing = want - set(out)
    if missing:
        sys.exit(f"{path}: no row at {sorted(missing)}")
    return out


def share(b0, b1, ideal, idx, secs):
    gp = [(b1[i] - b0[i]) * 8 / secs / 1e9 for i in idx]
    tot = sum(ideal[i] for i in idx)
    return (sum(gp) / tot if tot else None), (min(g / ideal[i] for g, i in zip(gp, idx)) if idx else None)


def run(name):
    d = RUNS / name
    s = json.loads((d / "summary.json").read_text())
    m = json.loads((d / "metrics.json").read_text())
    meta = json.loads((HERE / "meta" / f"{name}.json").read_text())
    pf = s["per_flow"]
    ideal = [f["ideal_gbps"] for f in pf]
    n = len(pf)
    pat = name.split("_")[0]
    groups = {"all": list(range(n)), "local": [i for i in range(n) if pf[i]["class"] == "local"], "cross": [i for i in range(n) if pf[i]["class"] == "cross_site"]}
    if pat in ("P4", "P5"):
        groups["ordinary"], groups["fanin"] = list(range(ORDINARY)), list(range(ORDINARY, n))
    elif pat in ("P2", "P3"):
        groups["fanin"] = list(range(n))
    at = rows_at(d / "goodput.csv", [t for w in W.values() for t in w])
    out = {"run": name, "pattern": pat, "flows": n, "ideal_per_flow": sorted({round(x, 3) for x in ideal}), "shares": {}, "slowest": {}}
    for w, (t0, t1) in W.items():
        out["shares"][w] = {g: share(at[t0], at[t1], ideal, idx, (t1 - t0) / 1e6)[0] for g, idx in groups.items()}
        out["slowest"][w] = share(at[t0], at[t1], ideal, groups["all"], (t1 - t0) / 1e6)[1]
    # a check against the program's own measure (100-600 ms): all flows from goodput.csv, 100 to 599.9 ms
    b0, b1 = rows_at(d / "goodput.csv", [100000.0, 599900.0]).values()
    out["check_all_100_600"] = (share(b0, b1, ideal, groups["all"], 0.4999)[0], m["goodput_frac"])
    # drops and pauses by port (whole run), headroom given and needed
    ports = list(csv.DictReader(open(d / "ports.csv")))
    drops, pauses = [], []
    for p in ports:
        node, peer = int(p["node"]), int(p["peer"])
        km = float(p["cable_delay_us"]) / 5
        tag = f"{NAME[node]}>{NAME[peer]}"   # pauses: this port's sending toward peer was held (longcable.cc OnPfc, type 1)
        if int(p["drop_pkts"]):   # drops: counted where the packet arrived (switch-node.cc: m_dropAdmissionPkts[inDev]), here at node from peer
            drops.append({"port": f"{NAME[node]} from {NAME[peer]}", "km": km, "pkts": int(p["drop_pkts"]), "headroom_kb": float(p["headroom_kb"]), "needed_kb": float(p["headroom_needed_kb"])})
        if int(p["paused_times"]):
            pauses.append({"port": tag, "km": km, "times": int(p["paused_times"]), "ms": float(p["paused_us"]) / 1000})
    ser = list(csv.DictReader(open(d / "series.csv")))
    before = max((int(float(r["drops"])) for r in ser if float(r["t"]) <= 0.1 + 1e-9), default=0)
    total = s["drops_pkts"]
    out.update(drops_total=total, drops_before_100=before, drops_after_100=total - before, drops_by_port=sorted(drops, key=lambda x: -x["pkts"]),
               pauses_by_port=sorted(pauses, key=lambda x: -x["ms"]))
    pj = json.loads((d / "probe.json").read_text())
    out["marks"] = {k: {"marked_pkts": v.get("marked_pkts"), "share": v.get("marked")} for k, v in pj["ports"].items()}
    out["probe_window_s"] = (pj["from_s"], pj["to_s"])
    # the longest queue at the spines' ports into leaf 0 and at leaf 0's ports to its servers (each port's own column), 100-600 ms and whole run
    with open(d / "probe.csv") as f:
        r = csv.reader(f)
        head = next(r)
        col = {h: i for i, h in enumerate(head)}
        sp = [col[f"S{s_}_L0_qmax_kb"] for s_ in range(4) if f"S{s_}_L0_qmax_kb" in col]
        sv = [col[f"L0_h{h}_qmax_kb"] for h in range(4) if f"L0_h{h}_qmax_kb" in col]
        q = {"spine_to_L0_window": 0.0, "L0_to_servers_window": 0.0, "spine_to_L0_run": 0.0, "L0_to_servers_run": 0.0}
        for row in r:
            t = float(row[0])
            a, b = max(float(row[i]) for i in sp), max(float(row[i]) for i in sv)
            q["spine_to_L0_run"], q["L0_to_servers_run"] = max(q["spine_to_L0_run"], a), max(q["L0_to_servers_run"], b)
            if t > 0.1 + 1e-9:
                q["spine_to_L0_window"], q["L0_to_servers_window"] = max(q["spine_to_L0_window"], a), max(q["L0_to_servers_window"], b)
    out["queues_kb"] = q if sp and sv else "not recorded"
    out.update(resent=m["resent_frac"], max_reorder=m["max_reorder_pkts"], gap_local=m["max_gap_local_pkts"], gap_cross=m["max_gap_cross_pkts"],
               wall_s=meta["wall_seconds"], mem_mb=meta["max_rss_mb"], dead_flows=sum(1 for f in pf if f["goodput_gbps"] < 0.01 * f["ideal_gbps"]))
    return out


def f3(x):
    return "—" if x is None else f"{x:.3f}"


def main():
    order = [f"{p}_{k}km" for p in ("P1", "P2", "P3", "P4", "P5") for k in (1, 100, 1000)]
    order += [f"P{i}_1000km_draw{s}" for i in (2, 3) for s in (2, 3)]
    order += [f"P{i}_1000km_headroom" for i in (2, 3, 4, 5)]
    order += [f"P{i}_1000km_headroom_shared385" for i in (2, 3, 4, 5)]
    order += [f"P{i}_{k}km_ecmp" for i in (2, 4) for k in (1, 1000)]
    res = [run(n) for n in order if (RUNS / n / "summary.json").is_file()]
    (HERE / "report.json").write_text(json.dumps(res, indent=1) + "\n")
    L = ["# Fan-in reference runs (2026-12-30): one row per run, all numbers measured from the runs' own records",
         "",
         "Shares are goodput over the ideal the program used (each server's link shared fairly among its flows, out of the sender and into the "
         "receiver; the fabric assumed non-blocking), per window, from goodput.csv (300-600 ends at its last sample, 599.9 ms). fan-in = the "
         "fan-in flows (P2, P3: all of them; P4, P5: the 12 or 3 after the 16 ordinary ones); slowest = the lowest single flow's share. "
         "\"shared 1.00 MB\": headroom per_cable with bufferMb 90.5624 (every port's headroom equals its need; the leaves then share 1.00 MB "
         "instead of 3.85 MB). \"shared 3.85 MB\": headroom per_cable with bufferMb 93.41520690917969 (every port's headroom equals its need and "
         "the leaves share 3.85284 MB, the spines 3.88673 MB, as in the reference run).",
         "",
         "| run | flows | ideal per flow (Gb/s) | 100-300: all / fan-in / ordinary / inside a site / between sites / slowest | 300-600: all / fan-in / ordinary / inside / between / slowest | flows below 1% of ideal (100-600) |",
         "|---|---|---|---|---|---|"]
    for r in res:
        a, b = r["shares"]["100-300"], r["shares"]["300-600"]
        cell = lambda x, w: " / ".join(f3(x.get(g)) for g in ("all", "fanin", "ordinary", "local", "cross")) + f" / {f3(r['slowest'][w])}"
        L.append(f"| {r['run']}{' (shared 1.00 MB)' if r['run'].endswith('headroom') else ' (shared 3.85 MB)' if r['run'].endswith('shared385') else ''} | {r['flows']} | {', '.join(f'{x:g}' for x in r['ideal_per_flow'])} | {cell(a, '100-300')} | {cell(b, '300-600')} | {r['dead_flows']} |")
    L += ["", "| run | drops: all / before 100 ms / after | drops by port where the packets arrived (km; headroom given/needed KB) | marked packets by kind of port, 100-600 ms | ports held by pauses (sender>receiver, whole run, ms) | longest queue KB, 100-600 ms: spines into L0 / L0 to its servers | resent share | largest gap (local / cross) | run s / MB |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in res:
        dp = "; ".join(f"{x['port']} ({x['km']:g} km; {x['headroom_kb']:.0f}/{x['needed_kb']:.0f}): {x['pkts']}" for x in r["drops_by_port"][:6]) + (f"; +{len(r['drops_by_port']) - 6} more" if len(r["drops_by_port"]) > 6 else "")
        mk = ", ".join(f"{k} {v['marked_pkts']}" for k, v in r["marks"].items())
        pa = "; ".join(f"{x['port']} {x['ms']:.1f}" for x in r["pauses_by_port"][:5]) + (f"; +{len(r['pauses_by_port']) - 5} more" if len(r["pauses_by_port"]) > 5 else "")
        q = r["queues_kb"]
        qs = q if isinstance(q, str) else f"{q['spine_to_L0_window']:.0f} / {q['L0_to_servers_window']:.0f}"
        L.append(f"| {r['run']} | {r['drops_total']} / {r['drops_before_100']} / {r['drops_after_100']} | {dp or 'none'} | {mk} | {pa or 'none'} | {qs} | {r['resent']:.4f} | {r['gap_local']} / {r['gap_cross']} | {r['wall_s']:.0f} / {r['mem_mb']:.0f} |")
    bad = [(r["run"], r["check_all_100_600"]) for r in res if abs(r["check_all_100_600"][0] - r["check_all_100_600"][1]) > 0.002]
    L += ["", f"Check: all flows over 100-599.9 ms from goodput.csv against the program's goodput_frac (100-600 ms): "
              + ("agree within 0.002 in every run" if not bad else f"DIFFER in {bad}")]
    (HERE / "report.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
