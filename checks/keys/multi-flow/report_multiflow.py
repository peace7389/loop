"""The multi-flow reference runs' report (the operator, 2026-12-30 ~23:00, item 4: "Report as fan-in's report.md, with goodput shares for: all /
inside a site / between sites / into the chosen servers / into the others / slowest. Drops by port with headroom given against needed, pauses,
marks, longest queues. One table with 1, 2, 4 and 12 flows per server side by side, one for the dial, one for f. Facts only; mark what is
measured and what is your reading."). From the runs' own records only, as ../fan-in/report_fanin.py (whose functions it uses unchanged):
goodput.csv (shares per group and window), summary.json (each flow's class and ideal), ports.csv (drops, pauses, headroom given and needed per
port), series.csv (drops before and after 100 ms), probe.json (marks by kind of port, 100-600 ms), probe.csv (each port's own queue),
metrics.json, meta/<run>.json.
Runs: runs/<name> (made by run_multiflow.py); 1 flow a server at 1,000 km is the stored session run sessions/s140/runs/r013 (one of 26 stored
runs with exactly its settings, not rerun); 12 flows a server at 1, 100 and 1,000 km are the fan-in runs ../fan-in/runs/P1_* (all_to_all, the
same base, 600 ms, the same probe). The chosen servers: crossSiteReceivers n = the n lowest servers of leaf 0 and of leaf 2 (n = 8: all 16).
    python3 -I report_multiflow.py      writes report.json and report.md beside it, prints report.md"""
import csv, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "fan-in"))
import report_fanin as rf  # noqa: E402  (rows_at, share, NAME, W, f3: read only)

STORED_1 = P / "sessions/s140/runs/r013"
CASES = ("1km", "100km", "1000km", "1000km_shared385")
CASE_SAYS = {"1km": "1 km", "100km": "100 km", "1000km": "1,000 km", "1000km_shared385": "1,000 km, corrected headroom"}


def where(name):
    """(run folder, meta file or None, chosen servers) of a run of the report"""
    if name == "flows1_1000km":
        return STORED_1, None, set(range(16))
    if name.startswith("flows12_") and name != "flows12_1000km_shared385":
        k = name.split("_", 1)[1]
        return HERE.parent / "fan-in/runs" / f"P1_{k}", HERE.parent / "fan-in/meta" / f"P1_{k}.json", set(range(16))
    n = int(name[4]) if name.startswith("dial") else 8
    return HERE / "runs" / name, HERE / "meta" / f"{name}.json", set(range(16)) if n == 8 else {x for base in (0, 8) for x in range(base, base + n)}


def run(name):
    d, meta_p, chosen = where(name)
    s = json.loads((d / "summary.json").read_text())
    m = json.loads((d / "metrics.json").read_text())
    meta = json.loads(meta_p.read_text()) if meta_p else {}
    pf = s["per_flow"]
    ideal = [f["ideal_gbps"] for f in pf]
    n = len(pf)
    groups = {"all": list(range(n)), "local": [i for i in range(n) if pf[i]["class"] == "local"], "cross": [i for i in range(n) if pf[i]["class"] == "cross_site"],
              "chosen": [i for i in range(n) if int(pf[i]["dst"]) in chosen], "others": [i for i in range(n) if int(pf[i]["dst"]) not in chosen]}
    at = rf.rows_at(d / "goodput.csv", [t for w in rf.W.values() for t in w])
    out = {"run": name, "folder": str(d.relative_to(P)), "flows": n, "chosen": sorted(chosen), "ideal_per_flow": sorted({round(x, 3) for x in ideal}), "shares": {}, "slowest": {}}
    for w, (t0, t1) in rf.W.items():
        out["shares"][w] = {g: (rf.share(at[t0], at[t1], ideal, idx, (t1 - t0) / 1e6)[0] if idx else None) for g, idx in groups.items()}
        out["slowest"][w] = rf.share(at[t0], at[t1], ideal, groups["all"], (t1 - t0) / 1e6)[1]
    b0, b1 = rf.rows_at(d / "goodput.csv", [100000.0, 599900.0]).values()
    out["check_all_100_600"] = (rf.share(b0, b1, ideal, groups["all"], 0.4999)[0], m["goodput_frac"])
    ports = list(csv.DictReader(open(d / "ports.csv")))
    drops, pauses = [], []
    for p in ports:
        node, peer = int(p["node"]), int(p["peer"])
        km = float(p["cable_delay_us"]) / 5
        if int(p["drop_pkts"]):
            drops.append({"port": f"{rf.NAME[node]} from {rf.NAME[peer]}", "km": km, "pkts": int(p["drop_pkts"]), "headroom_kb": float(p["headroom_kb"]), "needed_kb": float(p["headroom_needed_kb"])})
        if int(p["paused_times"]):
            pauses.append({"port": f"{rf.NAME[node]}>{rf.NAME[peer]}", "km": km, "times": int(p["paused_times"]), "ms": float(p["paused_us"]) / 1000})
    ser = list(csv.DictReader(open(d / "series.csv")))
    before = max((int(float(r["drops"])) for r in ser if float(r["t"]) <= 0.1 + 1e-9), default=0)
    total = s["drops_pkts"]
    short = [p for p in ports if int(p["is_switch"]) and float(p["headroom_needed_kb"]) > float(p["headroom_kb"]) + 1e-9]
    out.update(drops_total=total, drops_before_100=before, drops_after_100=total - before, drops_by_port=sorted(drops, key=lambda x: -x["pkts"]),
               pauses_by_port=sorted(pauses, key=lambda x: -x["ms"]), ports_short_of_headroom=len(short))
    pj = json.loads((d / "probe.json").read_text())
    out["marks"] = {k: {"marked_pkts": v.get("marked_pkts"), "share": v.get("marked")} for k, v in pj["ports"].items()}
    out["probe_window_s"] = (pj["from_s"], pj["to_s"])
    with open(d / "probe.csv") as f:
        r = csv.reader(f)
        head = next(r)
        sl = {h: i for i, h in enumerate(head) if h.endswith("_qmax_kb") and h[0] == "S" and "_L" in h}
        ls = {h: i for i, h in enumerate(head) if h.endswith("_qmax_kb") and h[0] == "L" and "_h" in h}
        best = {"spine_to_leaf": (0.0, None), "leaf_to_server": (0.0, None)}
        ts = []
        for row in r:
            t = float(row[0])
            ts.append(t)
            if t <= 0.1 + 1e-9:
                continue
            for key, cols in (("spine_to_leaf", sl), ("leaf_to_server", ls)):
                for h, i in cols.items():
                    if float(row[i]) > best[key][0]:
                        best[key] = (float(row[i]), h[:-len("_qmax_kb")])
    out["queues_kb"] = {k: {"kb": v[0], "port": v[1]} for k, v in best.items()} if sl and ls else "not recorded"
    out["probe_step_s"] = round(ts[1] - ts[0], 6) if len(ts) > 1 else None
    out.update(resent=m["resent_frac"], max_reorder=m["max_reorder_pkts"], gap_local=m["max_gap_local_pkts"], gap_cross=m["max_gap_cross_pkts"],
               wall_s=meta.get("wall_seconds"), mem_mb=meta.get("max_rss_mb"), dead_flows=sum(1 for f in pf if f["goodput_gbps"] < 0.01 * f["ideal_gbps"]))
    return out


def cells(r, w):
    x = r["shares"][w]
    return " / ".join(rf.f3(x.get(g)) for g in ("all", "local", "cross", "chosen", "others")) + f" / {rf.f3(r['slowest'][w])}"


def main():
    flows_tab = [(c, k) for c in CASES for k in (1, 2, 4, 12)]
    names = [f"flows{k}_{c}" for c, k in flows_tab]
    dial_tab = [(c, n) for c in ("1km", "1000km", "1000km_shared385") for n in (8, 4, 2, 1)]
    names += [f"dial{n}_{c}" for c, n in dial_tab if n != 8]
    f_tab = [(c, t) for c in ("1000km", "1000km_shared385") for t in ("", "dctcp", "hpcc", "timely", "ecmp")]
    names += [f"flows4_{c}_{t}" for c, t in f_tab if t]
    res = {n: run(n) for n in names}
    (HERE / "report.json").write_text(json.dumps(list(res.values()), indent=1) + "\n")
    head = ("| case | flows a server | runs | 100-300 ms: all / inside a site / between sites / into the chosen / into the others / slowest | "
            "300-600 ms: all / inside / between / chosen / others / slowest | flows below 1% of ideal (100-600) | drops after 100 ms |")
    L = ["# Multi-flow reference runs (2026-12-30): all numbers measured [m] from the runs' own records; the lines marked [r] are my reading",
         "",
         "Runs: 600 ms, adaptive, dcqcn, every other setting as compare-3's reference run (sessions/s212/runs/r001), the listening probe (--probe=0.001 "
         "--probePorts=1). Cases: the cable between sites 1 km, 100 km and 1,000 km with today's headroom (per_cable_capped, 1,024 KB, bufferMb 6), and "
         "1,000 km with the corrected headroom (per_cable, bufferMb 93.41520690917969: every port's headroom equals its need, the leaves share 3.85 MB). "
         "Traffic: 4 flows a server = in-site seeds 1 and 2 (leaf to leaf) + cross-site seeds 1 and 2 (the program's own permutation, cross_site); "
         "2 = in-site seed 1 + cross-site seed 1; 1 = the program's own permutation, seed 1, scope any (at 1,000 km the stored run "
         f"{STORED_1.relative_to(P)}, one of 26 stored runs with exactly its settings); 12 = all_to_all (the fan-in runs P1_1km, P1_100km, P1_1000km; "
         "flows12_1000km_shared385 new). The dial (crossSiteReceivers): the 4-flow traffic with its cross-site flows re-aimed by position to the n lowest "
         "servers of leaf 0 and of leaf 2; n = 8 is the 4-flow traffic itself.",
         "",
         "Shares: goodput over the ideal the program used (each server's link shared fairly among its flows; the fabric assumed non-blocking), from "
         "goodput.csv. Into the chosen = the flows whose receiver is a chosen server (with 8: every flow; into the others then has none, —); slowest "
         "= the lowest single flow's share.",
         "",
         "## 1, 2, 4 and 12 flows a server, side by side",
         "", head, "|---|---|---|---|---|---|---|"]
    for c, k in flows_tab:
        r = res[f"flows{k}_{c}"]
        L.append(f"| {CASE_SAYS[c]} | {k} | {r['flows']} | {cells(r, '100-300')} | {cells(r, '300-600')} | {r['dead_flows']} | {r['drops_after_100']} |")
    L += ["", "## The dial (crossSiteReceivers), 4 flows a server", "", head.replace("| flows a server |", "| chosen servers a site |"), "|---|---|---|---|---|---|---|"]
    for c, n in dial_tab:
        r = res[f"dial{n}_{c}" if n != 8 else f"flows4_{c}"]
        L.append(f"| {CASE_SAYS[c]} | {n} ({', '.join(f'h{x}' for x in r['chosen']) if n != 8 else 'all'}) | {r['flows']} | {cells(r, '100-300')} | {cells(r, '300-600')} | {r['dead_flows']} | {r['drops_after_100']} |")
    L += ["", "## f: the 4-flow traffic at 1,000 km, one change each", "", head.replace("| flows a server |", "| change |"), "|---|---|---|---|---|---|---|"]
    for c, t in f_tab:
        r = res[f"flows4_{c}_{t}" if t else f"flows4_{c}"]
        L.append(f"| {CASE_SAYS[c]} | {({'': 'none (adaptive, dcqcn)', 'dctcp': 'ccMode dctcp', 'hpcc': 'ccMode hpcc', 'timely': 'ccMode timely', 'ecmp': 'routing ecmp'})[t]} | "
                 f"{r['flows']} | {cells(r, '100-300')} | {cells(r, '300-600')} | {r['dead_flows']} | {r['drops_after_100']} |")
    L += ["", "## Drops, pauses, marks, queues (every run)", "",
          "| run | drops: all / before 100 ms / after | drops by port where the packets arrived (km; headroom given/needed KB) | switch ports short of headroom | "
          "marked packets by kind of port, 100-600 ms | ports held by pauses (sender>receiver, whole run, ms) | longest queue KB, 100-600 ms: spine to leaf / leaf to server (port) | "
          "resent share | largest gap (local / cross) | run s / MB |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for n, r in res.items():
        dp = "; ".join(f"{x['port']} ({x['km']:g} km; {x['headroom_kb']:.0f}/{x['needed_kb']:.0f}): {x['pkts']}" for x in r["drops_by_port"][:6]) + (
            f"; +{len(r['drops_by_port']) - 6} more" if len(r["drops_by_port"]) > 6 else "")
        mk = ", ".join(f"{k} {v['marked_pkts']}" for k, v in r["marks"].items())
        pa = "; ".join(f"{x['port']} {x['ms']:.1f}" for x in r["pauses_by_port"][:5]) + (f"; +{len(r['pauses_by_port']) - 5} more" if len(r["pauses_by_port"]) > 5 else "")
        q = r["queues_kb"]
        qs = q if isinstance(q, str) else f"{q['spine_to_leaf']['kb']:.0f} ({q['spine_to_leaf']['port']}) / {q['leaf_to_server']['kb']:.0f} ({q['leaf_to_server']['port']})"
        ws = "—" if r["wall_s"] is None else f"{r['wall_s']:.0f} / {r['mem_mb']:.0f}"
        L.append(f"| {n} | {r['drops_total']} / {r['drops_before_100']} / {r['drops_after_100']} | {dp or 'none'} | {r['ports_short_of_headroom']} | {mk} | {pa or 'none'} | {qs} | "
                 f"{r['resent']:.4f} | {r['gap_local']} / {r['gap_cross']} | {ws} |")
    bad = [(r["run"], r["check_all_100_600"]) for r in res.values() if abs(r["check_all_100_600"][0] - r["check_all_100_600"][1]) > 0.002]
    steps = sorted({r["probe_step_s"] for r in res.values()})
    L += ["", f"Checks [m]: all flows over 100-599.9 ms from goodput.csv against the program's goodput_frac (100-600 ms): "
              + ("agree within 0.002 in every run" if not bad else f"DIFFER in {bad}") + f"; the probe's row step in these runs: {steps} s."]
    L += ["", "## Reading [r] (mine, from the tables above; written 2026-12-30 23:50 for these runs)", ""] + [f"- [r] {x}" for x in READING]
    (HERE / "report.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


READING = [
    "1 flow a server drops nothing at 1,000 km even with today's headroom, and the corrected headroom gives the same numbers: its long-cable ports never "
    "fill. From 2 flows a server today's headroom drops packets at the long-cable ports (1,024 KB given against 45,781 KB needed), and the share over "
    "300-600 ms falls to 0.362 (2 flows), 0.019 (4) and 0.040 (12).",
    "With today's headroom at 1,000 km, dctcp and hpcc have all their drops before 100 ms and afterwards every flow is below 1% of its ideal with nearly "
    "small queues (at most 558 KB): the flows stop after their early losses and do not come back (as in the 12-11 finding of dead flows after loss).",
    "With the corrected headroom nothing is dropped and pausing limits goodput. The dial does not act in one direction: at 4 the longest pause of a "
    "leaf-to-spine port (81 ms of the 600 ms run) is about that at 8 (87 ms) and the flows inside a site do best (0.731 against 0.383 over 300-600 "
    "ms); at 2 and 1 the longest pauses reach 398 and 467 ms and the flows inside a site fall to 0.200 and 0.211, although most of them go to servers "
    "that are not chosen (into the others 0.206 and 0.213).",
    "At 1,000 km with the corrected headroom, hpcc keeps every flow near its ideal (0.961, slowest 0.936); timely holds every flow at 0.016 with empty "
    "queues, as in the fan-in runs: its rate falls while the delay it measures is above its THigh of 500 us [c: the default, longcable.cc does not set "
    "it], and the 1,000 km cable alone gives 10 ms there and back.",
    "At 100 km only 4 and 12 flows a server drop, all before 100 ms, and no flow dies; goodput falls with more flows (0.862, 0.786, 0.742, 0.772 over "
    "300-600 ms), the flows inside a site losing most.",
]


if __name__ == "__main__":
    main()
