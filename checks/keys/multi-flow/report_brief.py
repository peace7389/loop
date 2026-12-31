"""The report of run_brief.py's runs (the operator, 2026-12-31 ~09:10: "reported as the earlier ones ... Facts only; mark what is measured and
what is your reading"): the columns and the drops/pauses/marks/queues table of report_multiflow.py (its run() and cells(), unchanged), from the
runs' own records only. Tables: g1 (1,000 km, one change each, then g4: the two best together), g2 + the two ends (the cable between sites from
1 to 1,000 km with the defaults), g3 (1 km). A check: b_1000km_defaults and b_1km_defaults beside the earlier flows4_1000km and flows4_1km (the
program before the 01:05 deploy, the same settings with --flows flows4.txt and traffic permutation).
    python3 -I report_brief.py [READING_FILE]   writes report_brief.json and report_brief.md beside it, prints report_brief.md
                                                (READING_FILE: lines of my reading, each printed as "- [r] ...", added under the tables)"""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import report_multiflow as rm  # noqa: E402  (run, cells: read only)
import run_brief as rb  # noqa: E402  (plan: the runs and their changes)

HEAD = ("| {what} | 100-300 ms: all / inside a site / between sites / into the chosen / into the others / slowest | "
        "300-600 ms: all / inside / between / chosen / others / slowest | goodput_frac (100-600 ms, the program's) | flows below 1% of ideal (100-600) | drops after 100 ms |")
SEP = "|---|---|---|---|---|---|"


def says(change):
    return ", ".join(f"{k} {rb.rdma.num_text(v) if isinstance(v, (int, float)) else v}" for k, v in change.items()) or "none (the brief's defaults)"


def line(label, r):
    return f"| {label} | {rm.cells(r, '100-300')} | {rm.cells(r, '300-600')} | {r['check_all_100_600'][1]:.3f} | {r['dead_flows']} | {r['drops_after_100']} |"


def main():
    plan = {**rb.plan()}
    g4 = sorted(p.name for p in rm.HERE.joinpath("runs").glob("b_1000km_*+*"))
    for n in g4:
        a, c = n.replace("b_1000km_", "").split("+")
        plan.update({k: v for k, v in rb.plan((f"b_1000km_{a}", f"b_1000km_{c}")).items() if v["group"] == "g4"})
    done = {n: r for n, r in plan.items() if (rm.HERE / "runs" / n / "summary.json").is_file()}
    res = {n: rm.run(n) for n in done}
    for n in res:
        res[n]["change"] = done[n]["change"]
        res[n]["km"] = done[n]["km"]
    old = {n: rm.run(n) for n in ("flows4_1000km", "flows4_1km")}
    (HERE / "report_brief.json").write_text(json.dumps({"runs": list(res.values()), "earlier": list(old.values())}, indent=1) + "\n")
    missing = [n for n in plan if n not in res]
    L = ["# Multi-flow reference runs with the brief's own defaults (2026-12-31): all numbers measured [m] from the runs' own records; the lines "
         "marked [r] are my reading", "",
         "Runs (run_brief.py): briefs/long-cable-multi-flow.json, system + every knob's default (traffic multi_flow: 4 flows a server, 2 inside its "
         "site and 2 to the other, crossSiteReceivers 8; the program's own list equals flows/flows4.txt; adaptive, dcqcn, pfc on, today's headroom "
         "per_cable_capped 1,024 KB, bufferMb 6: the buffer closed, as in the brief), 600 ms, the listening probe (--probe=0.001 --probePorts=1), "
         "one change each as the tables say; allowed values from harness/rdma.py SAFE (highest startSpreadUs = measureFromMs x 1000 = 100,000; "
         "lowest minRateMbps 1, rateOnFirstCnp 0.01). Shares as in report.md: goodput over the ideal the program used, from goodput.csv; with "
         "crossSiteReceivers 8 every flow goes to a chosen server (into the others: —).", ""]
    g1 = [n for n in plan if plan[n]["group"] in ("g1", "g4") and n in res]
    if g1:
        L += ["## 1. flows4 at 1,000 km, one change each" + (" (and the two best together)" if g4 else ""), "", HEAD.format(what="change"), SEP]
        L += [line(says(res[n]["change"]) + (" (g4)" if plan[n]["group"] == "g4" else ""), res[n]) for n in g1]
    km = sorted((n for n in res if not res[n]["change"]), key=lambda n: res[n]["km"])
    if km:
        L += ["", "## 2. flows4 with the defaults, the cable between sites from 1 to 1,000 km", "", HEAD.format(what="km"), SEP]
        L += [line(f"{res[n]['km']:,}", res[n]) for n in km]
    g3 = [n for n in plan if plan[n]["group"] == "g3" and n in res]
    if g3:
        L += ["", "## 3. flows4 at 1 km", "", HEAD.format(what="change"), SEP] + [line(says(res[n]["change"]), res[n]) for n in g3]
    L += ["", "## Check: the defaults beside the earlier runs (program before the 01:05 deploy, --flows flows4.txt)", "", HEAD.format(what="run"), SEP]
    for new, was in (("b_1000km_defaults", "flows4_1000km"), ("b_1km_defaults", "flows4_1km")):
        if new in res:
            L += [line(new, res[new]), line(f"{was} (earlier)", old[was])]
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
    L += ["", "Checks [m]: all flows over 100-599.9 ms from goodput.csv against the program's goodput_frac (100-600 ms): "
          + ("agree within 0.002 in every run" if not bad else f"DIFFER in {bad}") + "." + (f" Not yet run or not ended: {missing}." if missing else "")]
    if len(sys.argv) > 1:
        L += ["", "## Reading [r] (mine, from the tables above)", ""] + [f"- [r] {x.strip()}" for x in Path(sys.argv[1]).read_text().splitlines() if x.strip()]
    (HERE / "report_brief.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
