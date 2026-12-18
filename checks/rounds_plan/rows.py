"""The rounds mode's result row, computed by the plan's rule from a stored run's own files (metrics.json, params.json, series.csv)
against a comparison run. Usage: rows.py SID COMPARISON RUN[:QUESTION:EXPECT] ..."""
import os, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
import sys, json, csv, math
from pathlib import Path
REAL = Path("/home/chunguck.kim/project/sessions")
STEP_MS = 25
COUNTERS = ("early_drops", "drops", "resent_frac", "paused_long_frac", "paused_short_frac", "paused_server_frac")
OTHERS = ("max_reorder_pkts", "max_gap_local_pkts", "max_gap_cross_pkts")
SHORT = {"early_drops": "early_drops", "drops": "drops", "resent_frac": "resent", "paused_long_frac": "paused_long", "paused_short_frac": "paused_short",
         "paused_server_frac": "paused_server", "max_reorder_pkts": "reorder", "max_gap_local_pkts": "gap_local", "max_gap_cross_pkts": "gap_cross"}
FLOOR = {"early_drops": 1, "drops": 1, "max_reorder_pkts": 1, "max_gap_local_pkts": 1, "max_gap_cross_pkts": 1}   # fractions: 0.001
SAME = 0.01
MOST = 2
def load(sid, run):
    d = REAL / sid / "runs" / run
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
            sums[i] += float(r["goodput_gbps"]); cnt[i] += 1
    steps = [sums[i] / cnt[i] / m["ideal_gbps"] for i in range(n) if cnt[i]]
    first = int(round(mf / STEP_MS))   # the steps from measureFromMs on
    return m, p, steps[first:]
def shape(w):
    q = max(1, len(w) // 4)
    a, b = sum(w[:q]) / q, sum(w[-q:]) / q
    if b < 0.1:
        return "collapsed", a, b
    if b - a >= 0.1:
        return "climbing", a, b
    if a - b >= 0.1:
        return "falling", a, b
    return "steady", a, b
def num(v):
    if v == 0:
        return "0"
    if float(v).is_integer() or abs(v) >= 100:
        return f"{v:.0f}"
    if abs(v) >= 0.01:
        return f"{v:.3f}".rstrip("0").rstrip(".")
    return f"{v:.4f}"
ROOM = 50   # characters of the unusual column; at least one item, then "+N" for the items left out
def unusual(m, c):
    items = [f"{SHORT[k]} 0→{num(m[k])}" for k in COUNTERS if not c.get(k) and m.get(k)]
    movers = []
    for k in COUNTERS + OTHERS:
        if k in COUNTERS and not c.get(k) and m.get(k):
            continue
        fl = FLOOR.get(k, 0.001)
        x, y = max(abs(c.get(k) or 0), fl), max(abs(m.get(k) or 0), fl)
        r = max(x, y) / min(x, y)
        if r >= 2:
            movers.append((r, f"{SHORT[k]} {num(c.get(k) or 0)}→{num(m.get(k) or 0)}"))
    items += [t for _, t in sorted(movers, key=lambda z: -z[0])]
    shown = []
    for i, t in enumerate(items):
        if shown and len(", ".join(shown + [t])) > ROOM:
            return shown + [f"+{len(items) - i}"]
        shown.append(t)
    return shown
def row(sid, comp, run, q="Q1", expect="down"):
    c, cp, _ = load(sid, comp)
    m, p, w = load(sid, run)
    diff = [f"{k} {num(v) if isinstance(v, (int, float)) else v}" for k, v in p.items() if cp.get(k) != v and k not in ("name", "out", "topology", "flows")]
    g, d = m["goodput_frac"], m["goodput_frac"] - c["goodput_frac"]
    went = "same" if abs(d) <= SAME else "up" if d > 0 else "down"
    sh, a, b = shape(w)
    mark = "! " if went != expect else ""
    text = (f"{mark}{run} {q} {expect}|{', '.join(diff) or 'as ' + comp}|{num(g)} {'+' if d >= 0 else '-'}{num(abs(d))}|"
            f"{num(m.get('local_frac', 0))} {num(m.get('cross_site_frac', 0))} {num(m['slowest_flow_frac'])}|{sh}|" + ", ".join(unusual(m, c)))
    return text, (round(a, 3), round(b, 3), len(w))
if __name__ == "__main__":
    sid, comp = sys.argv[1], sys.argv[2]
    for spec in sys.argv[3:]:
        run, q, ex = (spec.split(":") + ["Q1", "down"])[:3]
        t, extra = row(sid, comp, run, q, ex)
        print(len(t), t, "   [first/last quarter, window steps:", extra, "]")
