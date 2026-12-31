"""The compact record's card row (--compact-record on, the operator, 2026-12-31): the rounds plan's result row (plans/2026-12-18-rounds-plan.md,
section 2), computed by its mechanical rule from a run's own files (metrics.json, params.json, series.csv) against a comparison run. The same
rule as checks/rounds_plan/rows.py (column 1, the question's mark, and the question are left out; column 2 is the run id and its experiment)."""
import csv, json, math
from pathlib import Path

STEP_MS = 25
COUNTERS = ("early_drops", "drops", "resent_frac", "paused_long_frac", "paused_short_frac", "paused_server_frac")
OTHERS = ("max_reorder_pkts", "max_gap_local_pkts", "max_gap_cross_pkts")
SHORT = {"early_drops": "early_drops", "drops": "drops", "resent_frac": "resent", "paused_long_frac": "paused_long", "paused_short_frac": "paused_short",
         "paused_server_frac": "paused_server", "max_reorder_pkts": "reorder", "max_gap_local_pkts": "gap_local", "max_gap_cross_pkts": "gap_cross"}
FLOOR = {"early_drops": 1, "drops": 1, "max_reorder_pkts": 1, "max_gap_local_pkts": 1, "max_gap_cross_pkts": 1}   # shares: 0.001
ROOM = 50   # characters of the unusual column; at least one item, then "+N"
LEFT_OUT = ("name", "out", "topology", "flows")


def load(d):
    """(metrics with early_drops, params, goodput shares of ideal per 25 ms step over the measured part) of the run folder d."""
    d = Path(d)
    m = json.loads((d / "metrics.json").read_text())
    p = json.loads((d / "params.json").read_text())
    with (d / "series.csv").open() as f:
        rows = list(csv.DictReader(f))
    T, mf = float(p["simTimeMs"]), float(p["measureFromMs"])
    upto = [r for r in rows if float(r["t"]) * 1000 <= mf + 1e-6]
    m["early_drops"] = float(upto[-1]["drops"]) if upto else 0.0
    n = max(1, math.ceil(T / STEP_MS - 1e-9))
    sums, cnt = [0.0] * n, [0] * n
    for r in rows:
        i = math.ceil(float(r["t"]) * 1000 / STEP_MS - 1e-9) - 1
        if 0 <= i < n:
            sums[i] += float(r["goodput_gbps"])
            cnt[i] += 1
    steps = [sums[i] / cnt[i] / m["ideal_gbps"] for i in range(n) if cnt[i]]
    return m, p, steps[int(round(mf / STEP_MS)):]


def shape(w):
    q = max(1, len(w) // 4)
    a, b = sum(w[:q]) / q, sum(w[-q:]) / q
    if b < 0.1:
        return "collapsed"
    if b - a >= 0.1:
        return "climbing"
    if a - b >= 0.1:
        return "falling"
    return "steady"


def num(v):
    if v == 0:
        return "0"
    if float(v).is_integer() or abs(v) >= 100:
        return f"{v:.0f}"
    if abs(v) >= 0.01:
        return f"{v:.3f}".rstrip("0").rstrip(".")
    return f"{v:.4f}"


def unusual(m, c):
    items = [f"{SHORT[k]} 0→{num(m[k])}" for k in COUNTERS if not c.get(k) and m.get(k)]
    movers = []
    for k in COUNTERS + OTHERS:
        if k in COUNTERS and not c.get(k) and m.get(k):
            continue
        fl = FLOOR.get(k, 0.001)
        x, y = max(abs(c.get(k) or 0), fl), max(abs(m.get(k) or 0), fl)
        if max(x, y) / min(x, y) >= 2:
            movers.append((max(x, y) / min(x, y), f"{SHORT[k]} {num(c.get(k) or 0)}→{num(m.get(k) or 0)}"))
    items += [t for _, t in sorted(movers, key=lambda z: -z[0])]
    shown = []
    for i, t in enumerate(items):
        if shown and len(", ".join(shown + [t])) > ROOM:
            return shown + [f"+{len(items) - i}"]
        shown.append(t)
    return shown


def row(base_dir, run_dir, base_id):
    """The row's columns 3 to 7, each after a "|": the settings that differ from the base (or "as <base_id>"), goodput_frac and its change,
    local_frac cross_site_frac slowest_flow_frac, the shape, unusual."""
    c, cp, _ = load(base_dir)
    m, p, w = load(run_dir)
    diff = [f"{q} {num(v) if isinstance(v, (int, float)) else v}" for q, v in p.items() if cp.get(q) != v and q not in LEFT_OUT]
    g, d = m["goodput_frac"], m["goodput_frac"] - c["goodput_frac"]
    return (f"|{', '.join(diff) or 'as ' + base_id}|{num(g)} {'+' if d >= 0 else '-'}{num(abs(d))}|"
            f"{num(m.get('local_frac', 0))} {num(m.get('cross_site_frac', 0))} {num(m['slowest_flow_frac'])}|{shape(w)}|" + ", ".join(unusual(m, c)))
