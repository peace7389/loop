"""Each simulation's picture (loop.py --picture on; 2026-12-11, plans/2026-12-11-simulation-picture-plan.md; the operator: "Picture: replay
first. The supervisor sees only the simulations at hand. Longest queue split before and after the start of measuring."). RDMA briefs only.

Taken from the run's own files right after it ran, and stored as numbers in its simulation record (body.picture): goodput as a share of its
ideal every 25 ms from 0 ms (all flows, within a site, between sites: series.csv and summary.json), the packets dropped before and after
measureFromMs (series.csv's drops, a running total), the longest queue at each kind of port before and after measureFromMs (the probe's
<kind>_qmax_kb; short and long cables apart only where the network has long-cable ports), and each flow's share of its ideal over the measured
part with its largest gap (summary.json per_flow). text() writes it as the agents read it; the block explains itself in its first line."""
import csv, json, math
from pathlib import Path

STEP_MS = 25          # goodput: one number for each step of this many ms, from 0 ms
PROBE_S = 0.001       # the probe's step (s) for a simulation whose experiment asks for no finer one
FILE = "picture_probe.csv"   # where the picture's own probe record is kept: probe.csv stays the researcher's, made when it asks for one (probe)
FILE_JSON = "picture_probe.json"   # its measures over the measured part, kept with it so that a probe the researcher asks for at this step can take both (R1, 2026-12-12)
FLOWS_MOST = 32       # up to this many flows, one line each; above it, the EACH lowest shares, the EACH largest gaps, and a count
EACH = 8
CLASSES = (("goodput_gbps", "all", "all flows"), ("local_gbps", "local", "within a site"), ("cross_site_gbps", "cross_site", "between sites"))
PORTS = (("up", "leaf to spine"), ("down", "spine to leaf"))   # the kinds of a switch's port between leaves and spines (rdma.PROBE_KINDS)
QUEUES = ("up_short", "up_long", "down_short", "down_long", "to_server")


def _ms(row):
    return float(row["t"]) * 1000.0


def of_run(folder, probe=None):
    """The picture's numbers from one run's folder. probe: the path of its probe record, or None (none, or one that is not kept)."""
    d = Path(folder)
    p, s = json.loads((d / "params.json").read_text()), json.loads((d / "summary.json").read_text())
    T, mf = float(p["simTimeMs"]), float(p["measureFromMs"])
    with (d / "series.csv").open() as f:
        rows = list(csv.DictReader(f))
    n = max(1, math.ceil(T / STEP_MS - 1e-9))
    by_class = s.get("by_class") or {}
    goodput = {}
    for col, key, _ in CLASSES:
        ideal = s.get("ideal_gbps") if key == "all" else (by_class.get(key) or {}).get("ideal_gbps")
        if not ideal or not rows or col not in rows[0] or (key != "all" and not (by_class.get(key) or {}).get("flows")):
            continue   # a class with no flows has no line
        sums, counts = [0.0] * n, [0] * n
        for r in rows:   # a row at time t stands for the step that ends at t
            i = math.ceil(_ms(r) / STEP_MS - 1e-9) - 1
            if 0 <= i < n:
                sums[i] += float(r[col])
                counts[i] += 1
        goodput[key] = [round(sums[i] / counts[i] / ideal, 4) if counts[i] else None for i in range(n)]
    upto = [r for r in rows if _ms(r) <= mf + 1e-6]
    before = float(upto[-1]["drops"]) if upto else 0.0
    last = float(rows[-1]["drops"]) if rows else 0.0
    cables = s.get("cables") or {}
    used = {k: bool((cables.get(f"{k}_cables") or {}).get("port_ends")) for k in ("short", "long")}
    queue = None
    if probe is not None and Path(probe).is_file():
        with Path(probe).open() as f:
            q = list(csv.DictReader(f))
        most = lambda rs: {k: round(max((float(r.get(f"{k}_qmax_kb") or 0) for r in rs), default=0.0), 1) for k in QUEUES}
        queue = {"before": most([r for r in q if _ms(r) <= mf + 1e-6]), "after": most([r for r in q if _ms(r) > mf + 1e-6])}
    flows = [{"flow": x.get("flow"), "class": x.get("class"), "share": round(x["goodput_gbps"] / x["ideal_gbps"], 4) if x.get("ideal_gbps") else None,
              "gap": x.get("max_gap_pkts")} for x in s.get("per_flow") or [] if isinstance(x, dict)]
    return {"ms": T, "from_ms": mf, "spread_ms": float(p.get("startSpreadUs") or 0) / 1000.0, "step_ms": STEP_MS, "goodput": goodput,
            "drops": {"before": int(round(before)), "after": int(round(last - before))}, "cables": used, "queue": queue, "flows": flows}


def _g(v):
    return f"{v:g}"


def _flow(x, gap=None):
    share = "-" if x.get("share") is None else f"{x['share']:.2f}"
    where = {"cross_site": "between sites", "local": "within a site"}.get(x.get("class"), str(x.get("class")))
    more = f" {gap(x['gap'])}" if gap and type(x.get("gap")) in (int, float) else ""   # loop.py --gap-limit on: "of 262144 (11%)"
    return f"f{x.get('flow')} {where}: {share}, gap {x.get('gap')}{more}"


def text(pic, head, gap=None):
    """The picture as both agents read it, as lines without indent. head: the simulation's id, label and run, as "S2 km1 (r002)".
    gap (loop.py --gap-limit on): what follows each flow's gap, from the gap ("of 262144 (11%)": the run's reorder buffer); None: nothing."""
    if "unread" in pic:
        return [f"{head}: its picture could not be read from its files ({pic['unread']})"]
    f2 = lambda v: "-" if v is None else f"{v:.2f}"
    mf = _g(pic["from_ms"])
    spread = pic.get("spread_ms") or 0
    out = [f"{head}, its picture, read by the harness from the simulation's own files: {_g(pic['ms'])} ms, measured from {mf} ms; "
           + (f"the flows start in the first {_g(spread)} ms" if spread else "every flow starts at 0 ms")]
    if pic["goodput"]:
        out.append(f"goodput as a share of its ideal, every {pic['step_ms']} ms from 0 ms:")
        out += [f"  {name}: " + " ".join(f2(v) for v in pic["goodput"][key]) for _, key, name in CLASSES if key in pic["goodput"]]
    out.append(f"packets dropped: {pic['drops']['before']} before {mf} ms, {pic['drops']['after']} after")
    q, used = pic.get("queue"), pic.get("cables") or {}
    if q is None:
        out.append("longest queue: not recorded")
    else:
        def port(v, k):
            if used.get("long") and used.get("short"):
                return f"{v[k + '_short']:.0f} (short cables), {v[k + '_long']:.0f} (long)"
            if used.get("long"):
                return f"{v[k + '_long']:.0f} (long cables)"
            return f"{v[k + '_short']:.0f}"
        for when in ("before", "after"):
            v = q[when]
            out.append(f"longest queue {when} {mf} ms, KB: " + "; ".join(f"{name} {port(v, k)}" for k, name in PORTS) + f"; leaf to server {v['to_server']:.0f}")
    fl = pic.get("flows") or []
    if len(fl) <= FLOWS_MOST:
        out.append("each flow, over the measured part: share of its ideal, largest gap in packets:")
        out += ["  " + _flow(x, gap) for x in fl]
    else:
        low = sorted(fl, key=lambda x: (x["share"] is not None, x["share"] or 0))[:EACH]
        gaps = sorted(fl, key=lambda x: -(x.get("gap") or 0))[:EACH]
        out.append(f"each flow, over the measured part: share of its ideal, largest gap in packets; {len(fl)} flows, of which:")
        out += [f"  the {EACH} with the lowest share:"] + ["    " + _flow(x, gap) for x in low]
        out += [f"  the {EACH} with the largest gap:"] + ["    " + _flow(x, gap) for x in gaps]
        out.append(f"  and {len(fl) - len({id(x) for x in low + gaps})} more flows, not listed")
    return out
