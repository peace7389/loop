"""The fan-in runs of the operator's message of 2026-12-30 ~22:20 ("NOW, no GPU"), from the runs' own records only (report_fanin.run: goodput.csv,
summary.json, ports.csv, series.csv, probe.json, probe.csv, metrics.json):
  1. P2 with today's capped headroom, everything else as the core runs, at 1, 5, 10, 20, 30, 50, 100, 200, 300, 500 and 1,000 km (1, 100 and
     1,000 km are the core runs): goodput shares, drops by port with headroom given against needed, pauses; where drops begin and where
     goodput collapses.
  2. P2 at 1,000 km with the corrected headroom (the leaves share 3.85 MB), one change each: ccMode hpcc; ccMode timely; dctcp with ecmp (beside
     the base and the earlier single changes dctcp and ecmp).
    python3 -I report_lengths.py      writes lengths.json and lengths.md beside it, prints lengths.md"""
import csv, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import report_fanin as rf  # noqa: E402

KMS = (1, 5, 10, 20, 30, 50, 100, 200, 300, 500, 1000)
CC = ("P2_1000km_headroom_shared385", "P2_1000km_shared385_dctcp", "P2_1000km_shared385_ecmp", "P2_1000km_shared385_hpcc",
      "P2_1000km_shared385_timely", "P2_1000km_shared385_dctcp_ecmp")
CC_SAYS = {"P2_1000km_headroom_shared385": "base: dcqcn, adaptive", "P2_1000km_shared385_dctcp": "dctcp (earlier run)", "P2_1000km_shared385_ecmp": "ecmp (earlier run)",
           "P2_1000km_shared385_hpcc": "hpcc", "P2_1000km_shared385_timely": "timely", "P2_1000km_shared385_dctcp_ecmp": "dctcp with ecmp"}


def long_headroom(name):
    """The headroom given and needed at the switch ends of the cables between sites (ports.csv: a cable's delay is crossSiteKm x fiberUsPerKm),
    and how many such ends there are; None when crossSiteKm equals sameSiteKm (no cable is longer than the others)."""
    v = json.loads((rf.RUNS / name / "params.json").read_text())
    if float(v["crossSiteKm"]) == float(v["sameSiteKm"]):
        return None
    d = float(v["crossSiteKm"]) * float(v["fiberUsPerKm"])
    rows = [p for p in csv.DictReader(open(rf.RUNS / name / "ports.csv")) if int(p["is_switch"]) and abs(float(p["cable_delay_us"]) - d) < 1e-6 * d]
    g = sorted({float(p["headroom_kb"]) for p in rows})
    n = sorted({float(p["headroom_needed_kb"]) for p in rows})
    return {"ends": len(rows), "given_kb": g, "needed_kb": n, "short_of_need": sum(1 for p in rows if float(p["headroom_kb"]) < float(p["headroom_needed_kb"]))}


def paused_total(r):
    return sum(x["ms"] for x in r["pauses_by_port"])


def row(r, label):
    a, b = r["shares"]["100-300"], r["shares"]["300-600"]
    cell = lambda x, w: " / ".join(rf.f3(x.get(g)) for g in ("all", "local", "cross")) + f" / {rf.f3(r['slowest'][w])}"
    dp = "; ".join(f"{x['port']} ({x['km']:g} km; {x['headroom_kb']:.0f}/{x['needed_kb']:.0f}): {x['pkts']}" for x in r["drops_by_port"][:4]) + (
        f"; +{len(r['drops_by_port']) - 4} more ports" if len(r["drops_by_port"]) > 4 else "")
    pa = "; ".join(f"{x['port']} {x['ms']:.1f}" for x in r["pauses_by_port"][:3]) + (f"; +{len(r['pauses_by_port']) - 3} more" if len(r["pauses_by_port"]) > 3 else "")
    h = r.get("long_headroom")
    hs = "the same as inside a site (1 km)" if not h else f"{'/'.join(f'{x:.0f}' for x in h['given_kb'])} / {'/'.join(f'{x:.0f}' for x in h['needed_kb'])} ({h['short_of_need']} of {h['ends']} ends short)"
    q = r["queues_kb"]
    qs = q if isinstance(q, str) else f"{q['spine_to_L0_window']:.0f}"
    return (f"| {label} | {cell(a, '100-300')} | {cell(b, '300-600')} | {r['dead_flows']} | {r['drops_total']} / {r['drops_before_100']} / {r['drops_after_100']} | "
            f"{dp or 'none'} | {hs} | {paused_total(r):.1f}: {pa or 'none'} | {qs} | "
            f"{r['resent']:.4f} | {r['wall_s']:.0f} |")


HEAD = ("| run | 100-300 ms: all / inside a site / between sites / slowest | 300-600 ms: all / inside / between / slowest | flows below 1% of ideal | "
        "drops: all / before 100 ms / after | drops by port where they arrived (km; headroom given/needed KB): packets | long cables' ends: headroom given / needed KB | "
        "pauses, ms held in all: the most held ports (sender>receiver) | longest queue, spines into L0, 100-600 ms (KB) | resent share | wall s |")


def main():
    res = {}
    for km in KMS:
        n = f"P2_{km}km"
        if (rf.RUNS / n / "summary.json").is_file():
            res[n] = {**rf.run(n), "km": km, "long_headroom": long_headroom(n)}
    cc = {}
    for n in CC:
        if (rf.RUNS / n / "summary.json").is_file():
            cc[n] = {**rf.run(n), "long_headroom": long_headroom(n)}
    (HERE / "lengths.json").write_text(json.dumps({"lengths": res, "cc_1000": cc}, indent=1) + "\n")
    L = ["# P2 by cable length (today's capped headroom) and P2 at 1,000 km with other rate control (2026-12-30 ~22:20, the operator's NOW 1 and 2)", "",
         "All numbers measured from the runs' own records (report_fanin.run). Shares: goodput over the ideal the program used, per window, from goodput.csv; "
         "inside a site = the 4 senders under leaf 1 (leaf 0's own site), between sites = the 8 under leaves 2 and 3; slowest = the lowest single flow. "
         "Drops are counted where the packet arrived; headroom given/needed from ports.csv. 600 ms simulated; the probe listens only.", ""]
    s = [res[n] for n in res]
    if s:
        L += ["## 1. P2 by cable length, today's capped headroom (everything else as the core runs)", "", HEAD, "|" + "---|" * 12]
        L += [row(r, f"{r['km']:g} km") for r in s]
        first_drop = next((r for r in s if r["drops_total"] > 0), None)
        last_clean = max((r["km"] for r in s if r["drops_total"] == 0 and (first_drop is None or r["km"] < first_drop["km"])), default=None)
        base = next((r for r in s if r["km"] == 1), None)
        L += ["", "**Where drops begin [m]:** " + ("no run dropped a packet." if not first_drop else
              f"none up to {last_clean:g} km; the first drops at {first_drop['km']:g} km ({first_drop['drops_total']} packets, "
              f"{first_drop['drops_after_100']} after 100 ms), at " + "; ".join(f"{x['port']} (headroom given {x['headroom_kb']:.0f} of {x['needed_kb']:.0f} KB needed): {x['pkts']}"
                                                                          for x in first_drop["drops_by_port"][:4]) + ". Drops by length: "
              + ", ".join(f"{r['km']:g} km {r['drops_total']}" for r in s) + ".")]
        if base:
            curve = ", ".join(f"{r['km']:g} km {r['shares']['300-600']['all']:.3f}" for r in s)
            half = next((r for r in s if r["shares"]["300-600"]["all"] < 0.5 * base["shares"]["300-600"]["all"]), None)
            steps = [(a, b, a["shares"]["300-600"]["all"] - b["shares"]["300-600"]["all"]) for a, b in zip(s, s[1:])]
            big = max(steps, key=lambda x: x[2]) if steps else None
            L += ["", f"**Goodput by length [m]** (all flows, 300-600 ms): {curve}.",
                  f"**Where it collapses:** by the rule I use here [r] (the first length at which the share of all flows over 300-600 ms is below half "
                  f"its 1 km value, {base['shares']['300-600']['all']:.3f}): " + (f"{half['km']:g} km ({half['shares']['300-600']['all']:.3f})" if half else "none of these lengths")
                  + (f"; the largest single fall between neighbouring lengths is from {big[0]['km']:g} to {big[1]['km']:g} km "
                     f"({big[0]['shares']['300-600']['all']:.3f} to {big[1]['shares']['300-600']['all']:.3f}) [m]" if big else "") + "."]
    if cc:
        L += ["", "## 2. P2 at 1,000 km, the corrected headroom (the leaves share 3.85 MB), one change each", "", HEAD, "|" + "---|" * 12]
        L += [row(r, CC_SAYS[n]) for n, r in cc.items()]
    (HERE / "lengths.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
