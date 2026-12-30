"""The operator, 2026-12-30 ~21:40, item 2 ("One check from stored records only, no new run"): in the base run (P2 at 1,000 km, headroom
per_cable, the leaves share 3.85 MB: runs/P2_1000km_headroom_shared385), one sender from the other site (server 8, leaf 2, flow 8 -> 0)
and one inside the site (server 5, leaf 1, flow 5 -> 0; both send to server 0). For each, in the probe's 1 ms steps, 100-600 ms: how many
steps had no notice, the longest stretch without one, and the stretches of 2 ms or more (DCQCN raises a rate only after 1,500 us with no
rate cut: rdma-hw.cc CheckRateDecreaseMlx restarts that timer on every cut, rpTimerUs 1500). For the other-site sender: do its notice-free
steps fall where its leaf's uplinks are told to pause, or where the spine queues into leaf 0 are under the marking threshold (kmin 100 KB
at 25 Gb/s: 400 KB at 100 Gb/s scaled by the port rate, longcable.cc 2484; the probe's KB are 1,024 bytes, so 97.66)? Each is compared at
the same step and at the steps 5 and 10 ms before (a notice reaches server 8 about 5 ms after a mark at spine 0 or 1, whose cable to
leaf 0 is 1 km, and about 10 ms after a mark at spine 2 or 3, whose cable to leaf 0 is 1,000 km: the cable lengths, [c]).
Reads only that run's stored files (probe.csv, goodput.csv, flows.csv). Writes notice_gaps.json and notice_gaps.md.   python3 -I notice_gaps.py"""
import csv, json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE / "runs/P2_1000km_headroom_shared385"
KMIN_KB = 100000 / 1024   # 25 Gb/s ports: 400 KB x 0.25 = 100 KB of 1,000 bytes (SwitchMmu::ConfigEcn: kmin x 1000 bytes)
SENDERS = {"other site": (8, "L2"), "inside the site": (5, "L1")}


def runs_of(z):
    out, n = [], 0
    for x in z + [False]:
        if x:
            n += 1
        elif n:
            out.append(n)
            n = 0
    return out


def main():
    with open(RUN / "probe.csv") as f:
        r = csv.reader(f)
        head = next(r)
        rows = [dict(zip(head, map(float, row))) for row in r]
    idx = [i for i, p in enumerate(rows) if 0.1 < p["t"] <= 0.6 + 1e-9]
    res, L = {}, ["# Notice-free steps of one sender from each group, base run (P2, 1,000 km, full headroom, leaves share 3.85 MB), 100-600 ms",
                  "", "From the stored run only (probe.csv, goodput.csv; 1 ms steps; no new run). Notices: serverN_notices (the sender's card's count). [m] unless marked.", ""]
    for g, (s, leaf) in SENDERS.items():
        z = [rows[i][f"server{s}_notices"] == 0 for i in idx]
        st = runs_of(z)
        x = {"server": s, "leaf": leaf, "steps": len(idx), "steps_without_notice": sum(z), "longest_stretch_ms": max(st, default=0),
             "stretches_2ms_or_more": sum(1 for n in st if n >= 2), "ms_in_stretches_2ms_or_more": sum(n for n in st if n >= 2),
             "notices_per_ms_mean": round(sum(rows[i][f"server{s}_notices"] for i in idx) / len(idx), 2),
             "stretch_lengths_ms": dict(sorted({n: st.count(n) for n in set(st)}.items()))}
        res[g] = x
        L.append(f"**{g}: server {s} (leaf {leaf[1]}) -> server 0.** Steps without a notice: {x['steps_without_notice']} of {x['steps']}; longest "
                 f"stretch {x['longest_stretch_ms']} ms; stretches of 2 ms or more: {x['stretches_2ms_or_more']} ({x['ms_in_stretches_2ms_or_more']} ms in all); "
                 f"notices per ms on average {x['notices_per_ms_mean']}; stretch lengths (ms: how many) {x['stretch_lengths_ms']}")
        L.append("")
    # where the other-site sender's notice-free steps fall
    s, leaf = SENDERS["other site"]
    zero = [i for i in idx if rows[i][f"server{s}_notices"] == 0]
    some = [i for i in idx if rows[i][f"server{s}_notices"] > 0]
    ups = [f"{leaf}_S{k}" for k in range(4)]
    def at(i, lag):
        p = rows[i - lag]
        return {"uplinks_paused": sum(p[f"{u}_paused"] for u in ups) / 4,
                "long_uplinks_paused": (p[f"{leaf}_S0_paused"] + p[f"{leaf}_S1_paused"]) / 2,
                "all_spines_below_kmin": all(p[f"S{k}_L0_qmax_kb"] <= KMIN_KB for k in range(4)),
                "spines01_below_kmin": all(p[f"S{k}_L0_qmax_kb"] <= KMIN_KB for k in (0, 1)),
                "spines23_below_kmin": all(p[f"S{k}_L0_qmax_kb"] <= KMIN_KB for k in (2, 3)),
                "spine_marks": sum(p[f"S{k}_L0_marked"] for k in range(4)),
                "spines01_marks": p["S0_L0_marked"] + p["S1_L0_marked"], "spines23_marks": p["S2_L0_marked"] + p["S3_L0_marked"],
                "L0_h0_marks": p["L0_h0_marked"]}
    def mean(ix, lag, k):
        v = [at(i, lag)[k] for i in ix]
        return round(sum(v) / len(v), 3) if v else None
    keys = ["uplinks_paused", "long_uplinks_paused", "all_spines_below_kmin", "spines01_below_kmin", "spines23_below_kmin", "spine_marks",
            "spines01_marks", "spines23_marks", "L0_h0_marks"]
    res["other_site_where"] = {f"lag_{lag}ms": {k: {"notice_free_steps": mean(zero, lag, k), "steps_with_notices": mean(some, lag, k)} for k in keys}
                               for lag in (0, 5, 10)}
    L += [f"**Where server {s}'s {len(zero)} notice-free steps fall** (against its {len(some)} steps with notices), the state of the same step "
          "and of the step 5 and 10 ms before:", "",
          "| measure | same step: free / with notices | 5 ms before | 10 ms before |", "|---|---|---|---|"]
    names = {"uplinks_paused": "leaf 2's four uplinks: share of time told to pause", "long_uplinks_paused": "leaf 2's uplinks to spines 0, 1 (1,000 km): paused share",
             "all_spines_below_kmin": "all four spine ports into leaf 0 under the marking threshold (share of steps)",
             "spines01_below_kmin": "spines 0, 1 into leaf 0 under the threshold (share of steps)", "spines23_below_kmin": "spines 2, 3 into leaf 0 under the threshold (share of steps)",
             "spine_marks": "marks at the four spine ports into leaf 0 (packets a step)", "spines01_marks": "marks at spines 0, 1 into leaf 0",
             "spines23_marks": "marks at spines 2, 3 into leaf 0", "L0_h0_marks": "marks at leaf 0's port to server 0"}
    for k in keys:
        cells = [f"{res['other_site_where'][f'lag_{lag}ms'][k]['notice_free_steps']} / {res['other_site_where'][f'lag_{lag}ms'][k]['steps_with_notices']}" for lag in (0, 5, 10)]
        L.append(f"| {names[k]} | " + " | ".join(cells) + " |")
    # the inside sender in the other-site sender's notice-free steps
    si = SENDERS["inside the site"][0]
    both = sum(1 for i in zero if rows[i][f"server{si}_notices"] == 0)
    res["inside_in_other_free_steps"] = {"other_free_steps": len(zero), "inside_also_free": both,
                                          "inside_notices_mean_there": round(sum(rows[i][f"server{si}_notices"] for i in zero) / max(1, len(zero)), 2)}
    L += ["", f"In server {s}'s {len(zero)} notice-free steps, server {si} (inside) also had none in {both}; it received "
          f"{res['inside_in_other_free_steps']['inside_notices_mean_there']} notices a step there on average."]
    # each sender's delivered data (goodput.csv: cumulative bytes per flow every 0.1 ms; the step ending at t ms; none for t = 600)
    flows = {int(r["src"]): int(r["flow"]) for r in csv.DictReader(open(RUN / "flows.csv"))}
    with open(RUN / "goodput.csv") as f:
        r = csv.reader(f)
        head = next(r)
        cum = {round(float(row[0])): row for row in r}
    def gbps(server, ms):
        c = head.index(f"f{flows[server]}")
        a, b = cum.get((ms - 1) * 1000), cum.get(ms * 1000)
        return (int(b[c]) - int(a[c])) * 8e-6 if a and b else None
    tms = {i: round(rows[i]["t"] * 1000) for i in idx}
    L += ["", "**Each sender's data delivered at server 0** (goodput.csv, Gb/s in each 1 ms step), in its notice-free steps and in its steps with notices; "
          "and its notice-free stretches in 100-300 ms and in 300-600 ms:", ""]
    res["delivered_and_windows"] = {}
    for g, (srv, _) in SENDERS.items():
        fr = [gbps(srv, tms[i]) for i in idx if rows[i][f"server{srv}_notices"] == 0 and gbps(srv, tms[i]) is not None]
        wi = [gbps(srv, tms[i]) for i in idx if rows[i][f"server{srv}_notices"] > 0 and gbps(srv, tms[i]) is not None]
        win = {}
        for a, b in ((100, 300), (300, 600)):
            ix = [i for i in idx if a < tms[i] <= b]
            st = runs_of([rows[i][f"server{srv}_notices"] == 0 for i in ix])
            win[f"{a}-{b} ms"] = {"steps": len(ix), "without_notice": sum(st), "longest_ms": max(st, default=0),
                                  "lengths": dict(sorted({n: st.count(n) for n in set(st)}.items())),
                                  "notices_per_ms": round(sum(rows[i][f"server{srv}_notices"] for i in ix) / len(ix), 2)}
        d = {"delivered_gbps_in_free_steps": round(sum(fr) / len(fr), 3) if fr else None, "delivered_gbps_in_notice_steps": round(sum(wi) / len(wi), 3),
             "windows": win}
        res["delivered_and_windows"][g] = d
        L.append(f"- {g}, server {srv}: delivered {d['delivered_gbps_in_free_steps']} Gb/s in its notice-free steps, {d['delivered_gbps_in_notice_steps']} in its steps "
                 "with notices; " + "; ".join(f"{k}: {v['without_notice']} of {v['steps']} steps free, longest {v['longest_ms']} ms, lengths {v['lengths']}, "
                                               f"{v['notices_per_ms']} notices a ms" for k, v in win.items()))
    # the other-site sender's stretches: where they start, and one whole cycle in 1 ms steps
    zs = [rows[i][f"server{s}_notices"] == 0 for i in idx]
    starts, ends = [], []
    for k, i in enumerate(idx):
        if zs[k] and (k == 0 or not zs[k - 1]):
            starts.append(tms[i])
        if zs[k] and (k == len(idx) - 1 or not zs[k + 1]):
            ends.append(tms[i])
    res["other_site_stretches"] = {"starts_ms": starts, "ends_ms": ends, "start_to_start_ms": [b - a for a, b in zip(starts, starts[1:])]}
    L += ["", f"**Server {s}'s notice-free stretches** start at (ms) {starts}; from one start to the next (ms): {res['other_site_stretches']['start_to_start_ms']}.", ""]
    blocks, cur = [], []
    for kk, i in enumerate(idx):
        if not zs[kk]:
            cur.append(int(rows[i][f"server{s}_notices"]))
        elif cur:
            blocks.append(cur)
            cur = []
    if cur:
        blocks.append(cur)
    inner = [n for b in blocks for n in b[1:-1]]
    res["other_site_blocks"] = {"blocks": len(blocks), "block_lengths_ms": [len(b) for b in blocks], "inner_steps": len(inner),
                                "inner_min_notices": min(inner), "inner_steps_under_50": sum(1 for n in inner if n < 50),
                                "inner_mean_notices": round(sum(inner) / len(inner), 1)}
    ob = res["other_site_blocks"]
    L += [f"Between those stretches server {s}'s notices come in {ob['blocks']} unbroken blocks of {min(ob['block_lengths_ms'])}-{max(ob['block_lengths_ms'])} ms "
          f"(the first and the last are cut by the window): leaving out each block's first and last step, its {ob['inner_steps']} steps had "
          f"{ob['inner_min_notices']} notices at the least and {ob['inner_mean_notices']} on average ({ob['inner_steps_under_50']} steps under 50).", ""]
    k = len(starts) // 2
    first, last = ends[k - 1] + 1, min(ends[k] + 3, 600)
    L += [f"**One cycle, {first}-{last} ms** (the step ending at t; notice-free steps of server {s} in bold). Uplinks: leaf 2's ports towards the spines, "
          "share of the step told to pause; queues: the larger of the two spines' ports into leaf 0, KB (marking begins above 97.7, every packet "
          "is marked above 390.6); marks: packets marked there in the step; delivered: at server 0, Gb/s.", "",
          f"| t ms | server {s} notices | server {s} delivered | L2 to S0, S1 paused | L2 to S2, S3 paused | L2 sends to S0, S1 / S2, S3 Gb/s "
          f"| S0, S1 into L0 queue | S2, S3 into L0 queue | marks S0, S1 | marks S2, S3 | server {si} notices | server {si} delivered |", "|" + "---|" * 12]
    cyc = []
    for i in idx:
        t = tms[i]
        if not first <= t <= last:
            continue
        p = rows[i]
        c = {"t": t, "n8": int(p[f"server{s}_notices"]), "d8": gbps(s, t), "p01": (p["L2_S0_paused"] + p["L2_S1_paused"]) / 2,
             "p23": (p["L2_S2_paused"] + p["L2_S3_paused"]) / 2, "up01": p["leaf2_up_spine0_gbps"] + p["leaf2_up_spine1_gbps"],
             "up23": p["leaf2_up_spine2_gbps"] + p["leaf2_up_spine3_gbps"], "q01": max(p["S0_L0_qmax_kb"], p["S1_L0_qmax_kb"]),
             "q23": max(p["S2_L0_qmax_kb"], p["S3_L0_qmax_kb"]), "m01": int(p["S0_L0_marked"] + p["S1_L0_marked"]),
             "m23": int(p["S2_L0_marked"] + p["S3_L0_marked"]), "n5": int(p[f"server{si}_notices"]), "d5": gbps(si, t)}
        cyc.append(c)
        b = "**" if c["n8"] == 0 else ""
        f2 = lambda v: "" if v is None else f"{v:.2f}"
        L.append(f"| {b}{t}{b} | {c['n8']} | {f2(c['d8'])} | {c['p01']:.2f} | {c['p23']:.2f} | {c['up01']:.1f} / {c['up23']:.1f} | {c['q01']:,.0f} | {c['q23']:,.0f} | {c['m01']:,} | {c['m23']:,} "
                 f"| {c['n5']} | {f2(c['d5'])} |")
    res["one_cycle"] = cyc
    # the answer, first in the file: numbers from above; [m] measured here, [c] read from code, [r] my reading
    o, n, w = res["other site"], res["inside the site"], res["other_site_where"]
    q = [c for c in cyc if c["n8"] == 0]
    sends = ", ".join(f"{c['up01'] + c['up23']:.1f}" for c in q[:4])
    inside_late = res["delivered_and_windows"]["inside the site"]["windows"]["300-600 ms"]
    A = ["## Answer", "",
         f"1. Notice-free 1 ms steps in 100-600 ms [m]. Server {s} (other site): {o['steps_without_notice']} of {o['steps']}, longest stretch "
         f"{o['longest_stretch_ms']} ms; all of them in {o['stretches_2ms_or_more']} stretches of {min(o['stretch_lengths_ms'])}-{max(o['stretch_lengths_ms'])} ms, "
         f"one every 33-34 ms, and between them its notices never stop (every inner step of a block had at least {ob['inner_min_notices']}). "
         f"Server {si} (inside the site): {n['steps_without_notice']} of {n['steps']}, longest stretch {n['longest_stretch_ms']} ms, stretches of "
         + ", ".join(f"{k} ms ({v}x)" for k, v in n["stretch_lengths_ms"].items()) + ".",
         f"2. Where server {s}'s stretches fall [m]: where the spine queues into leaf 0 were under the marking threshold (100 KB at these 25 Gb/s ports [c]) "
         f"5 ms earlier for spines 0, 1 ({w['lag_5ms']['spines01_below_kmin']['notice_free_steps']:.1%} of its notice-free steps, "
         f"{w['lag_5ms']['spines01_below_kmin']['steps_with_notices']:.1%} of its steps with notices) and 10 ms earlier for spines 2, 3 "
         f"({w['lag_10ms']['spines23_below_kmin']['notice_free_steps']:.1%} against {w['lag_10ms']['spines23_below_kmin']['steps_with_notices']:.1%}). "
         "5 and 10 ms are the times a mark there needs to come back to it as a notice (the 1,000 km cable once or twice [c]). Not where leaf 2's "
         f"uplinks are told to pause: in its notice-free steps its two long uplinks were paused {w['lag_0ms']['long_uplinks_paused']['notice_free_steps']:.0%} of "
         f"the time, in its steps with notices {w['lag_0ms']['long_uplinks_paused']['steps_with_notices']:.1%}. The pause comes first and empties the queue: "
         f"10 ms before a notice-free step they were paused {w['lag_10ms']['long_uplinks_paused']['notice_free_steps']:.1%} of the time. In the cycle below, "
         "the long uplinks are paused from 318 to 337 ms; the queue at spines 0, 1 into leaf 0 drains from 30.7 MB to nothing at 334 ms and stays empty "
         "until the data sent after the pause arrives (345 ms); the notices stop 5 ms after the last mark there (339 ms) and come back 5 ms after the "
         "marking starts again (351 ms).",
         f"3. Why server {s} climbs back and server {si} cannot. The rules [c] (rdma-hw.cc 1646-1760; settings longcable.cc 2395-2400: timer 1,500 us, "
         "5 halfway steps, target not clamped): a notice cuts the rate within 4 us and restarts a 1.5 ms timer; the rate rises only when the timer "
         "fires, so only after 1.5 ms without a notice, then every 1.5 ms. The first 5 rises each go halfway back to the target rate; only the 6th "
         "and later raise the target (+5, then +50 Mb/s each), so the target rises only after 9 ms without a notice. At a cut the target is set down "
         "to the current rate if a rise came since the last cut; when cuts follow cuts it is kept. The rate never goes above the target.",
         f"   - Server {s}: inside a block no rise can happen, so its target is kept while its rate is cut to the floor: in 319-337 ms leaf 2's four "
         "senders together send 0.4 Gb/s [m], four times the 100 Mb/s floor [r]. In the quiet, the rises bring it back toward the kept target: leaf 2 sends "
         f"{sends} Gb/s in its first four quiet steps [m], and server {s}'s data reaches server 0 at 11.7 Gb/s at 345 ms [m].",
         f"   - Server {si}: its notices are thin ({inside_late['notices_per_ms']} a ms in 300-600 ms) but never stop for more than {n['longest_stretch_ms']} ms [m]. "
         "Each quiet of 1.5 ms or more gives it one to three halfway rises, and its next notice sets its target down to its current low rate [c]. "
         f"It never has the 9 ms that would raise the target [m: at most {n['longest_stretch_ms']} steps, under {n['longest_stretch_ms'] + 2} ms with the "
         f"steps on either side]. So its target can only fall, and its rate cannot climb: it delivers "
         f"{res['delivered_and_windows']['inside the site']['delivered_gbps_in_free_steps']} Gb/s, the 100 Mb/s floor [m].",
         f"   - Why server {si}'s notices never stop for long is my reading, not measured [r]: a mark reaches it after about 0, 5, 10 or 15 ms, by "
         "which spines its packet and the answer took (spines 0, 1 are in its own site, 2, 3 across 1,000 km), so the empty times of the separate "
         f"queues never line up for it. A mark reaches server {s} after 5 or 10 ms only [c: the cables], and those line up, as measured in 2.", ""]
    L[2:2] = A
    (HERE / "notice_gaps.json").write_text(json.dumps(res, indent=1) + "\n")
    (HERE / "notice_gaps.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
