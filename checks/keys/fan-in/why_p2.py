"""Item 3 of the operator's paste of 2026-12-30 ~20:58: why P2's senders inside the site starve. Five runs, each changing one thing against
the corrected base (P2 at 1,000 km, headroom per_cable, bufferMb 93.41520690917969: the leaves share 3.85 MB, as in the reference run):
a. only the 4 senders inside the site, b. only the 8 senders from the other site, c. ccMode dctcp, d. routing ecmp, e. the cable 100 km with
the headroom each port needs (the shared part kept: bufferMb 12.948936462402344). Per run and per sender group, from the program's own
records only (nothing was added to the simulator):
  - goodput per 50 ms step: goodput.csv (in-order bytes per flow), in Gb/s and as a share of the group's ideal (summary.json per_flow);
  - notices received: probe.csv serverN_notices (the senders' cards' count of notices, per flow credited to its sender), and the group's
    data packets that arrived marked (serverN_marked), per 50 ms step;
  - on the group's way: the data its leaf sends toward each spine (probe.csv <leaf>_S<k>_gbps), the share of time its uplinks were told to
    pause (<leaf>_S<k>_paused), the longest queue at the spines' ports into leaf 0 (S<k>_L0_qmax_kb) and at leaf 0's ports to the receivers
    (L0_h<n>_qmax_kb), the receivers' incoming rate (server0-3_in_gbps); for the whole run: the senders' own pauses (ports.csv, the server
    rows), each flow's paths and their one-way delays, reordering and gaps (flows.csv).
Writes why_p2.json and why_p2.md.    python3 -I why_p2.py"""
import csv, json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
ORDER = [("base", "P2_1000km_headroom_shared385"), ("a: only the 4 inside", "P2_1000km_shared385_inside"),
         ("b: only the 8 from the other site", "P2_1000km_shared385_other"), ("c: ccMode dctcp", "P2_1000km_shared385_dctcp"),
         ("d: routing ecmp", "P2_1000km_shared385_ecmp"), ("e: cable 100 km", "P2_100km_shared385")]
GROUPS = {"inside": ("inside the site (servers 4-7, leaf 1)", range(4, 8), ["L1"]),
          "other": ("from the other site (servers 8-15, leaves 2, 3)", range(8, 16), ["L2", "L3"])}
STEP_MS, END_MS = 50, 600
SITE_SPINES = {"L1": ("S0", "S1"), "L2": ("S2", "S3"), "L3": ("S2", "S3")}   # the spines in the leaf's own site (spineSites AABB)


def steps():
    return [(k * STEP_MS, min((k + 1) * STEP_MS, END_MS)) for k in range(END_MS // STEP_MS)]


def one(name):
    d = RUNS / name
    s = json.loads((d / "summary.json").read_text())
    m = json.loads((d / "metrics.json").read_text())
    pf = s["per_flow"]
    flows = list(csv.DictReader(open(d / "flows.csv")))
    with open(d / "goodput.csv") as f:
        r = csv.reader(f)
        next(r)
        gp = {round(float(row[0])): [int(x) for x in row[1:]] for row in r}
    with open(d / "probe.csv") as f:
        r = csv.reader(f)
        head = next(r)
        probe = [dict(zip(head, (float(x) for x in row))) for row in r]
    ports = list(csv.DictReader(open(d / "ports.csv")))
    out = {"run": name, "goodput_frac": m["goodput_frac"], "groups": {}}
    for g, (what, senders, leaves) in GROUPS.items():
        idx = [i for i, fl in enumerate(flows) if int(fl["src"]) in senders]
        if not idx:
            continue
        ideal = sum(pf[i]["ideal_gbps"] for i in idx)
        rows = []
        for t0, t1 in steps():
            u0, u1 = t0 * 1000, (t1 * 1000 if t1 < END_MS else 599900)
            secs = (u1 - u0) / 1e6
            gbps = sum(gp[u1][i] - gp[u0][i] for i in idx) * 8 / secs / 1e9
            pr = [p for p in probe if t0 / 1000 < p["t"] <= t1 / 1000 + 1e-9]
            ups = [f"{l}_S{k}" for l in leaves for k in range(4)]
            near = [u for u in ups if u.split("_")[1] in SITE_SPINES[u.split("_")[0]]]
            far = [u for u in ups if u not in near]
            mean = lambda col: sum(p[col] for p in pr) / len(pr)
            rows.append({"ms": f"{t0}-{t1}", "gbps": round(gbps, 3), "share": round(gbps / ideal, 3),
                         "notices": int(sum(p[f"server{n}_notices"] for p in pr for n in senders)),
                         "marked": int(sum(p[f"server{n}_marked"] for p in pr for n in senders)),
                         "to_near_spines_gbps": round(sum(mean(f"{u}_gbps") for u in near), 3),
                         "to_far_spines_gbps": round(sum(mean(f"{u}_gbps") for u in far), 3),
                         "uplinks_paused": round(sum(mean(f"{u}_paused") for u in ups) / len(ups), 3),
                         "spine_to_L0_qmax_kb": round(max(p[f"S{k}_L0_qmax_kb"] for p in pr for k in range(4))),
                         "L0_to_receivers_qmax_kb": round(max(p[f"L0_h{n}_qmax_kb"] for p in pr for n in range(4))),
                         "receivers_in_gbps": round(sum(mean(f"server{n}_in_gbps") for n in range(4)), 3)})
        sp = [p for p in ports if p["is_switch"] == "0" and int(p["node"]) in senders]
        out["groups"][g] = {"what": what, "flows": len(idx), "ideal_gbps": round(ideal, 3), "steps": rows,
                            "senders_paused_times": sum(int(p["paused_times"]) for p in sp),
                            "senders_paused_ms": round(sum(float(p["paused_us"]) for p in sp) / 1000, 1),
                            "paths_one_way_us": sorted({(float(flows[i]["min_path_delay_us"]), float(flows[i]["max_path_delay_us"])) for i in idx}),
                            "max_reorder_pkts": max(int(flows[i]["max_reorder_pkts"]) for i in idx),
                            "max_gap_pkts": max(int(flows[i]["max_gap_pkts"]) for i in idx),
                            "delivered_mb": round(sum(int(flows[i]["delivered_bytes"]) for i in idx) / 1e6, 1),
                            "per_flow_share_100_600": [round((gp[599900][i] - gp[100000][i]) * 8 / 0.4999 / 1e9 / pf[i]["ideal_gbps"], 3) for i in idx]}
    # the ports on the way, 100-600 ms: each spine's port into leaf 0 and each leaf's port up to a spine (mean Gb/s, longest queue, paused share)
    win = [p for p in probe if 0.1 < p["t"] <= 0.6 + 1e-9]
    mean = lambda col: sum(p[col] for p in win) / len(win)
    port = lambda name: {"gbps": round(mean(f"{name}_gbps"), 2), "qmax_kb": round(max(p[f"{name}_qmax_kb"] for p in win)),
                         "qmean_of_step_max_kb": round(mean(f"{name}_qmax_kb")), "paused": round(mean(f"{name}_paused"), 3)}
    out["ports_100_600"] = {**{f"S{k}_L0": port(f"S{k}_L0") for k in range(4)}, **{f"L{l}_S{k}": port(f"L{l}_S{k}") for l in (1, 2, 3) for k in range(4)}}
    return out


def main():
    res = [(label, one(name)) for label, name in ORDER if (RUNS / name / "summary.json").is_file()]
    (HERE / "why_p2.json").write_text(json.dumps([{"label": l, **r} for l, r in res], indent=1) + "\n")
    L = ["# Why P2's senders inside the site starve: five runs, each changing one thing (12-30, item 3)", "",
         "Base: P2 at 1,000 km, headroom per_cable, bufferMb 93.41520690917969 (the leaves share 3.85 MB, as in the reference run). "
         "a/b: P2's own lines of one sender group only (start times unchanged). c: ccMode dctcp. d: routing ecmp. e: the cable 100 km, headroom "
         "per_cable, bufferMb 12.948936462402344 (every switch keeps the reference's shared part). Everything below is read from the program's "
         "own records [measured]; a cause is named only in the text that goes with the table, marked there as measured or as a reading.", "",
         "Columns per 50 ms step: the group's goodput (Gb/s, share of its ideal); notices its senders received; its data packets that "
         "arrived marked; the data its leaf sent toward the spines of its own site and of the other site (Gb/s); the share of time its "
         "uplinks were told to pause; the longest queue at a spine's port into leaf 0 and at a leaf 0 port to a receiver (KB); the four "
         "receivers' incoming rate (Gb/s).", ""]
    for label, r in res:
        L.append(f"## {label} ({r['run']}; goodput_frac 100-600 ms {r['goodput_frac']:.3f})")
        for g, x in r["groups"].items():
            L.append(f"**{x['what']}**: {x['flows']} flows, ideal {x['ideal_gbps']} Gb/s; paths one way (shortest, longest) us {x['paths_one_way_us']}; "
                     f"senders held by their leaf: {x['senders_paused_times']} times, {x['senders_paused_ms']} ms in all; most packets out of order "
                     f"{x['max_reorder_pkts']}, largest gap {x['max_gap_pkts']}; delivered {x['delivered_mb']} MB")
            L.append("")
            L.append("| ms | Gb/s | share | notices | marked | to own-site spines Gb/s | to other-site spines Gb/s | uplinks paused | spine->L0 qmax KB | L0->receiver qmax KB | receivers in Gb/s |")
            L.append("|---|---|---|---|---|---|---|---|---|---|---|")
            for s in x["steps"]:
                L.append(f"| {s['ms']} | {s['gbps']} | {s['share']} | {s['notices']} | {s['marked']} | {s['to_near_spines_gbps']} | {s['to_far_spines_gbps']} | "
                         f"{s['uplinks_paused']} | {s['spine_to_L0_qmax_kb']} | {s['L0_to_receivers_qmax_kb']} | {s['receivers_in_gbps']} |")
            L.append("")
        L.append("Ports on the way, 100-600 ms (mean Gb/s; longest queue KB; mean of each 1 ms step's longest queue KB; share of time told to pause): "
                 + "; ".join(f"{k} {v['gbps']} / {v['qmax_kb']} / {v['qmean_of_step_max_kb']} / {v['paused']}" for k, v in r["ports_100_600"].items()))
        L.append("")
        L.append("Each flow's share of its ideal, 100-600 ms: " + "; ".join(f"{g} {x['per_flow_share_100_600']}" for g, x in r["groups"].items()))
        L.append("")
    (HERE / "why_p2.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
