"""A and B of plans/2026-12-12-measurement-design.md (--records on, 2026-12-13): what every RDMA run already writes, opened as records the
researcher reads by name, and each switch port's own columns in the probe (the program's --probePorts).

  flow_rate  rows over time, at the series' times: flow<i>_gbps, each flow's data delivered in order during the step (from goodput.csv)
  flows      one row per flow (summary.json's per_flow, flows.csv)
  ports      one row per link end (ports.csv), named <at>_<to>: L<j> leaf j, S<k> spine k, h<n> server n (as the probe names them)

Nothing is written into a run's folder: the harness reads these from the run's own files when asked. A statistic over a set of items (the
flows, the ports) is the new reading; min and max also say which item (the operator, 2026-12-12)."""
import ast
import csv
import json
import math
import re
from pathlib import Path

import rdma

ON = {"on": False}   # --records on (loop.py sets it, as IDEAS and LOOK_FOR)

ITEM_RECORDS = ("flows", "ports")
TIME_RECORDS = ("series", "flow_rate", "probe")
ITEM_STATS = {"min": "the lowest value over the items (and which item)", "max": "the highest value over the items (and which item)", "mean": "the average over the items",
              "sum": "the sum over the items", "p05": "the value 5 % of the items lie below", "p50": "the median item", "p95": "the value 95 % of the items lie below"}
WHERE_KEYS = {"flows": ("class", "leaf", "server"), "ports": ("kind", "leaf", "spine", "server")}
CLASS_SAYS = {"local": "within a site", "cross_site": "between sites"}
KIND_SAYS = {"server": "a server's port to its leaf", **rdma.PROBE_KINDS}

FLOW_RATE_MEANING = ("flow<i>_gbps: the data of flow i delivered in order to its receiver during the step that ends at t, in Gb/s; a row at the series' "
                     "times, so its columns combine with the series' in arithmetic (the flows' columns summed give goodput_gbps)")
FLOWS_COLUMNS = {
    "flow": "its name (flow0, flow1, ...)", "class": "local (within a site) or cross_site (between sites)",
    "src": "the sending server (h<n>)", "dst": "the receiving server (h<n>)", "src_leaf": "the sending server's leaf (L<j>)", "dst_leaf": "the receiving server's leaf (L<j>)",
    "paths": "how many equal paths the network has between its two servers", "path_delay_min_us": "the shortest of those paths' one-way cable delay, in us",
    "path_delay_max_us": "the longest of them, in us", "rtt_us": "its round trip with no queue, in us",
    "goodput_gbps": "its data delivered in order over the measured part, in Gb/s", "ideal_gbps": "its fair share of the servers' links over the measured part, in Gb/s",
    "share": "goodput_gbps divided by ideal_gbps", "pkts_sent": "the data packets its sender sent, over the whole simulation",
    "resent_pkts": "of them those sent again, over the whole simulation", "max_reorder_pkts": "the most packets its receiving card held that had arrived ahead of a missing one, over the whole simulation",
    "max_gap_pkts": "the largest gap it saw between the packet expected next and a later one that arrived, over the measured part",
    "max_gap_age_ms": "the longest a gap stayed open, in ms, over the whole simulation", "go_backs": "how often its sender went back to resend from a missing packet, over the whole simulation"}
PORTS_COLUMNS = {
    "port": "its name, <at>_<to>: L2_S1 is leaf 2's port to spine 1, S1_L2 spine 1's port to leaf 2, L2_h9 leaf 2's port to server 9, h9_L2 server 9's port to leaf 2",
    "kind": "server, to_server, up_short, up_long, down_short or down_long (" + "; ".join(f"{k}: {v}" for k, v in KIND_SAYS.items()) + ")",
    "at": "the switch or server the port belongs to", "to": "the switch or server at the cable's other end",
    "rate_gbps": "the cable's rate, in Gb/s", "cable_delay_us": "the cable's one-way delay, in us", "sent_bytes": "the bytes it sent (data, acknowledgements and notices), over the whole simulation",
    "pauses": "how often it was told to pause (PFC), over the whole simulation", "paused_us": "how long it was paused, in us, over the whole simulation",
    "paused_frac": "paused_us as a share of the whole simulation", "drop_pkts": "the packets dropped at it because no buffer was left, over the whole simulation",
    "drop_bytes": "the same in bytes", "headroom_kb": "the headroom the switch keeps for it, in KB (0 for a server's port)",
    "headroom_needed_kb": "the headroom its cable needs to stop losses after a pause, in KB"}
TEXT_COLUMNS = {"flows": ("flow", "class", "src", "dst", "src_leaf", "dst_leaf"), "ports": ("port", "kind", "at", "to")}
PORT_COLUMNS_SAY = ("<port>_qmax_kb: the most data bytes queued in that switch port during the step, in KB; <port>_marked: its data packets marked there during the step "
                    "(a count); <port>_paused: the share of the step it was told to pause (none for a leaf's port to a server: a server sends no pause); <port>_gbps: "
                    "the data that left its queue during the step, in Gb/s. A port is named <at>_<to>: L2_S1 is leaf 2's port to spine 1, S1_L2 spine 1's port to leaf 2, "
                    "L2_h9 leaf 2's port to server 9")


# ------------------------------------------------------------------------------------------------ the names of a network's nodes and ports
def node_names(run_dir):
    """{node id: name} as the program's probe names them: leaves (switches with a server's cable) L0, L1, ... and the other switches S0, S1, ...
    in the order of their node ids; servers h<node id>."""
    rows = list(csv.DictReader((Path(run_dir) / "ports.csv").open()))
    sw = {int(r["node"]) for r in rows if r["is_switch"] == "1"}
    leaves = sorted({int(r["node"]) for r in rows if r["is_switch"] == "1" and int(r["peer"]) not in sw})
    spines = sorted(sw - set(leaves))
    nm = {n: f"L{i}" for i, n in enumerate(leaves)}
    nm.update({n: f"S{i}" for i, n in enumerate(spines)})
    nm.update({int(r["node"]): f"h{r['node']}" for r in rows if int(r["node"]) not in sw})
    return nm


def port_kind(at, to, delay_us):
    if at.startswith("h"):
        return "server"
    if at.startswith("L"):
        return "to_server" if to.startswith("h") else "up_long" if delay_us > rdma.LONG_US else "up_short"
    return "down_long" if delay_us > rdma.LONG_US else "down_short"


def brief_ports(b):
    """The switch ports of a simulation of this brief, in the program's order of their columns (--probePorts): each leaf's ports to its servers,
    then to the spines; then each spine's to the leaves. Servers numbered as the generated fat tree numbers them (leaf j: j x hostsPerLeaf on),
    at the most servers the AI may choose (as rdma.probe_columns)."""
    v, kn = rdma.values(b), b.get("knobs") or {}
    leaves, spines = v.get("leaves") or 0, v.get("spines") or 0
    per = kn["hostsPerLeaf"]["max"] if isinstance(kn.get("hostsPerLeaf"), dict) and "max" in kn["hostsPerLeaf"] else v.get("hostsPerLeaf") or 0
    out = []
    for j in range(leaves):
        out += [(f"L{j}_h{j * per + i}", "to_server") for i in range(per)] + [(f"L{j}_S{k}", "up") for k in range(spines)]
    for k in range(spines):
        out += [(f"S{k}_L{j}", "down") for j in range(leaves)]
    return out


def port_columns(b):
    """The probe's columns of each switch port (--probePorts), in the program's order."""
    return [f"{p}_{m}" for p, k in brief_ports(b) for m in ("qmax_kb", "marked") + (() if k == "to_server" else ("paused",)) + ("gbps",)]


# ------------------------------------------------------------------------------------------------ the records
def _series_times(run_dir):
    rows = (Path(run_dir) / "series.csv").read_text().splitlines()
    return [float(r.split(",", 1)[0]) for r in rows[1:] if r.strip()]


def flow_rate(run_dir):
    """(columns, rows): t and flow<i>_gbps at the series' times, each flow's in-order delivery over the step that ends at t (goodput.csv holds
    each flow's running total of bytes delivered in order, every sampleUs; at the run's end, flows.csv's delivered_bytes)."""
    d = Path(run_dir)
    lines = (d / "goodput.csv").read_text().splitlines()
    head = lines[0].split(",")
    at = {}
    for ln in lines[1:]:
        if ln.strip():
            p = ln.split(",")
            at[round(float(p[0]))] = [int(x) for x in p[1:]]
    ts = _series_times(d)
    if ts and round(ts[-1] * 1e6) not in at and (d / "flows.csv").is_file():   # the run's end: goodput.csv's last sample is one sampleUs before it; flows.csv holds each flow's bytes at the end
        fc = {int(r["flow"]): int(r["delivered_bytes"]) for r in csv.DictReader((d / "flows.csv").open())}
        at[round(ts[-1] * 1e6)] = [fc.get(int(h[1:]), 0) for h in head[1:]]
    cols = ["t"] + [f"flow{h[1:]}_gbps" for h in head[1:]]
    rows, prev_t = [], 0.0
    for t in ts:
        a, b = round(prev_t * 1e6), round(t * 1e6)
        if a in at and b in at and b > a:
            rows.append([t] + [round((y - x) * 8 / ((b - a) * 1e-6) / 1e9, 3) for x, y in zip(at[a], at[b])])
        prev_t = t
    return cols, rows


def flows(run_dir):
    """The flows of a run, one dict each (FLOWS_COLUMNS)."""
    d = Path(run_dir)
    s = json.loads((d / "summary.json").read_text())
    fc = {int(r["flow"]): r for r in csv.DictReader((d / "flows.csv").open())}
    nm = node_names(d)
    leaf_of = {int(r["node"]): nm[int(r["peer"])] for r in csv.DictReader((d / "ports.csv").open()) if r["is_switch"] == "0"}
    out = []
    for f in s.get("per_flow") or []:
        i, row = f["flow"], fc.get(f["flow"], {})
        pd = f.get("path_delay_us") or [None, None]
        out.append({"flow": f"flow{i}", "class": f.get("class"), "src": f"h{f['src']}", "dst": f"h{f['dst']}", "src_leaf": leaf_of.get(f["src"]), "dst_leaf": leaf_of.get(f["dst"]),
                    "paths": f.get("paths"), "path_delay_min_us": pd[0], "path_delay_max_us": pd[1], "rtt_us": float(row["rtt_us"]) if row.get("rtt_us") else None,
                    "goodput_gbps": f.get("goodput_gbps"), "ideal_gbps": f.get("ideal_gbps"),
                    "share": round(f["goodput_gbps"] / f["ideal_gbps"], 6) if f.get("ideal_gbps") else None,
                    "pkts_sent": f.get("pkts_sent"), "resent_pkts": f.get("resent_pkts"), "max_reorder_pkts": f.get("max_reorder_pkts"), "max_gap_pkts": f.get("max_gap_pkts"),
                    "max_gap_age_ms": f.get("max_gap_age_ms"), "go_backs": f.get("go_backs")})
    return out


def ports(run_dir):
    """The link ends of a run, one dict each (PORTS_COLUMNS)."""
    d = Path(run_dir)
    nm = node_names(d)
    sim_us = float(json.loads((d / "params.json").read_text()).get("simTimeMs", rdma.SETTINGS["simTimeMs"][5])) * 1000
    out = []
    for r in csv.DictReader((d / "ports.csv").open()):
        at, to, delay = nm[int(r["node"])], nm[int(r["peer"])], float(r["cable_delay_us"])
        out.append({"port": f"{at}_{to}", "kind": port_kind(at, to, delay), "at": at, "to": to, "rate_gbps": float(r["rate_gbps"]), "cable_delay_us": delay,
                    "sent_bytes": int(r["tx_bytes"]), "pauses": int(r["paused_times"]), "paused_us": float(r["paused_us"]),
                    "paused_frac": round(float(r["paused_us"]) / sim_us, 9) if sim_us else None, "drop_pkts": int(r["drop_pkts"]), "drop_bytes": int(r["drop_bytes"]),
                    "headroom_kb": float(r["headroom_kb"]), "headroom_needed_kb": float(r["headroom_needed_kb"])})
    return out


def items(run_dir, record):
    return flows(run_dir) if record == "flows" else ports(run_dir)


def item_says(record, it):
    """An item in words, for "which"."""
    if record == "flows":
        return f"{it['flow']} ({CLASS_SAYS.get(it['class'], it['class'])}, {it['src']} to {it['dst']})"
    return f"{it['port']} ({KIND_SAYS.get(it['kind'], it['kind'])})"


# ------------------------------------------------------------------------------------------------ the filter
def parse_where(where, record):
    """where: None, or "key=value[,value...]" parts joined by ";" (keys WHERE_KEYS[record]). Returns ({key: [values]}, None) or (None, what is wrong)."""
    if where in (None, ""):
        return {}, None
    if not isinstance(where, str):
        return None, f"where is a text like \"{WHERE_KEYS[record][0]}=...; leaf=L2\" (or null: all the {record})"
    out = {}
    for part in [p.strip() for p in where.split(";") if p.strip()]:
        k, _, v = part.partition("=")
        k, vals = k.strip(), [x.strip() for x in v.split(",") if x.strip()]
        if k not in WHERE_KEYS[record] or not vals:
            return None, f"where: {part!r} is not a filter of the {record}: key=value[,value...] with the keys {', '.join(WHERE_KEYS[record])}, parts joined by ;"
        out[k] = vals
    return out, None


def keep(record, it, flt):
    """Whether an item passes the filter: each key given matches one of its values."""
    for k, vals in flt.items():
        if record == "flows":
            have = {"class": {it["class"]}, "leaf": {it["src_leaf"], it["dst_leaf"]}, "server": {it["src"], it["dst"]}}[k]
        else:
            ends = {it["at"], it["to"]}
            have = {"kind": {it["kind"]}, "leaf": {e for e in ends if e.startswith("L")}, "spine": {e for e in ends if e.startswith("S")},
                    "server": {e for e in ends if e.startswith("h")}}[k]
        if not have & set(vals):
            return False
    return True


# ------------------------------------------------------------------------------------------------ the reading over items
def numeric_columns(record):
    return [c for c in (FLOWS_COLUMNS if record == "flows" else PORTS_COLUMNS) if c not in TEXT_COLUMNS[record]]


def over_items(run_dir, record, tree, of, stat, where):
    """One statistic over the items of a record that pass the filter. Returns a dict for the tool's answer, or a text beginning "error".
    An instrument's record by port or by flow that this run keeps adds its columns to each item (I<k>_<column>; instrument_items)."""
    flt, bad = parse_where(where, record)
    if bad:
        return "error: " + bad
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} - {"abs", "min", "max"}
    extra = instrument_items(run_dir, record) if any(INSTR_COLUMN.match(x) for x in names) else {}
    cols = numeric_columns(record) + sorted({c for v in extra.values() for c in v})
    if not names <= set(cols):
        return (f"error: {', '.join(sorted(names - set(cols)))}: not a number of the {record}. Its numbers: {', '.join(cols)}"
                + ("" if extra or not any(INSTR_COLUMN.match(x) for x in names) else f". No instrument's record by {record[:-1]} is kept for this simulation"))
    if stat not in ITEM_STATS:
        return f"error: over the {record}, stat is one of {', '.join(ITEM_STATS)}"
    funcs = {"abs": abs, "min": min, "max": max}

    def val(n, row):
        if isinstance(n, ast.Expression):
            return val(n.body, row)
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return float(n.value)
        if isinstance(n, ast.Name):
            x = row.get(n.id)
            return float("nan") if x is None else float(x)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -val(n.operand, row)
        if isinstance(n, ast.BinOp):
            a, b = val(n.left, row), val(n.right, row)
            return a + b if isinstance(n.op, ast.Add) else a - b if isinstance(n.op, ast.Sub) else a * b if isinstance(n.op, ast.Mult) else (a / b if b else float("nan"))
        if isinstance(n, ast.Call):
            return funcs[n.func.id](*[val(a, row) for a in n.args])
        raise ValueError("that")

    its = [{**it, **extra.get(it["port" if record == "ports" else "flow"], {})} if extra else it for it in items(run_dir, record) if keep(record, it, flt)]
    if not its:
        return f"error: no {record[:-1]} passes the filter {where!r}"
    vals = [(it, val(tree, it)) for it in its]
    vals = [(it, x) for it, x in vals if not math.isnan(x)]
    if not vals:
        return f"error: {of} has no value for any of the {len(its)} {record} kept (it divides by zero there, or reads a number they lack)"
    xs = sorted(x for _, x in vals)
    n = len(xs)
    pct = lambda q: xs[min(n - 1, max(0, round(q * (n - 1))))]
    value = {"min": xs[0], "max": xs[-1], "mean": sum(xs) / n, "sum": sum(xs), "p05": pct(0.05), "p50": pct(0.5), "p95": pct(0.95)}[stat]
    out = {"value": round(value, 6), "items": n}
    if stat in ("min", "max"):
        best = (min if stat == "min" else max)(vals, key=lambda q: q[1])
        out["which"] = item_says(record, best[0])
    return out


# ------------------------------------------------------------------------------------------------ the records over time read together
def time_record(run_dir, name):
    """(columns, rows) of a record over time: series, flow_rate or probe; rows are lists of floats, t first. None if the run has none."""
    d = Path(run_dir)
    if name == "flow_rate":
        return flow_rate(d) if (d / "goodput.csv").is_file() else None
    f = d / ("series.csv" if name == "series" else "probe.csv")
    if not f.is_file():
        return None
    lines = f.read_text().splitlines()
    return lines[0].split(","), [[float(x) for x in ln.split(",")] for ln in lines[1:] if ln.strip()]


# ------------------------------------------------------------------------------------------------ an instrument's record (--instruments on)
# An instrument I<k> (harness/instruments.py) that was proved on a run leaves its record in the run's folder: I<k>.csv (as the program wrote
# it, a port's and a flow's row named as the ports and flows records name them) and I<k>.json (what the harness checked). Its columns are read
# as I<k>_<column>: over the time beside the series, the flows' rates and the probe (at the same times), or over the ports or the flows beside
# their own numbers, when its rows are the ports' or the flows'.
INSTR = re.compile(r"^I[0-9]+$")
INSTR_COLUMN = re.compile(r"^(I[0-9]+)_([a-z][a-z0-9_]*)$")


def instruments_kept(run_dir):
    """The instruments whose record this run keeps, in their order (I1, I2, ...)."""
    return sorted((p.stem for p in Path(run_dir).glob("I*.csv") if INSTR.match(p.stem) and (Path(run_dir) / f"{p.stem}.json").is_file()), key=lambda n: int(n[1:]))


def instrument_record(run_dir, name):
    """(by, columns, rows) of an instrument's record kept in a run: by is "t" (rows over the time, floats), "port" or "flow" (a row per port or
    flow, the first value its name); columns as the instrument named them, the first t, port or flow. None if the run keeps none."""
    f = Path(run_dir) / f"{name}.csv"
    if not INSTR.match(str(name)) or not f.is_file() or not (Path(run_dir) / f"{name}.json").is_file():
        return None
    lines = f.read_text().splitlines()
    cols = lines[0].split(",")
    by = cols[0] if cols[0] in ("port", "flow") else "t"
    rows = []
    for ln in lines[1:]:
        if ln.strip():
            v = ln.split(",")
            rows.append(([v[0]] if by != "t" else [float(v[0])]) + [float(x) for x in v[1:]])
    return by, cols, rows


def proved(runs_dir):
    """{name: (by, [its columns])} of every instrument proved on some simulation of the session (a record kept in a run's folder)."""
    out = {}
    for f in sorted(Path(runs_dir).glob("r[0-9]*/I*.csv")):
        if INSTR.match(f.stem) and f.with_suffix(".json").is_file() and f.stem not in out:
            cols = f.open().readline().strip().split(",")
            out[f.stem] = (cols[0] if cols[0] in ("port", "flow") else "t", cols[1:])
    return out


def instrument_columns(runs_dir, by):
    """The columns I<k>_<column> of the proved instruments whose rows are by (t, port or flow)."""
    return [f"{n}_{c}" for n, (b, cols) in proved(runs_dir).items() if b == by for c in cols]


def instrument_items(run_dir, record):
    """{item name: {I<k>_<column>: value}} from the instruments this run keeps whose rows are the record's items (ports or flows)."""
    out = {}
    for n in instruments_kept(run_dir):
        got = instrument_record(run_dir, n)
        if got and got[0] == record[:-1]:
            by, cols, rows = got
            for r in rows:
                out.setdefault(r[0], {}).update({f"{n}_{c}": x for c, x in zip(cols[1:], r[1:])})
    return out


def step_of(rows):
    return round(rows[1][0] - rows[0][0], 9) if len(rows) > 1 else None


def say_columns(cols, b=None):
    """A long list of a record's columns in fewer words: per-port, per-flow, per-server and per-leaf columns by their pattern."""
    pats = [(r"^(L\d+|S\d+)_(L\d+|S\d+|h\d+)_(qmax_kb|marked|paused|gbps)$", "<port>_qmax_kb, <port>_marked, <port>_paused, <port>_gbps for each switch port"),
            (r"^flow\d+_gbps$", "flow<i>_gbps for each flow"), (r"^server\d+_(marked|notices|in_gbps)$", "server<i>_marked, server<i>_notices, server<i>_in_gbps for each server"),
            (r"^leaf\d+_", "leaf<j>_up_short_gbps, leaf<j>_up_long_gbps, leaf<j>_in_short_gbps, leaf<j>_in_long_gbps, leaf<j>_up_spine<k>_gbps for each leaf")]
    out, seen = [], set()
    for c in cols:
        for rx, said in pats:
            if re.match(rx, c):
                if said not in seen:
                    seen.add(said)
                    first = [x for x in cols if re.match(rx, x)]
                    out.append(f"{said} ({first[0]} ... {first[-1]})")
                break
        else:
            out.append(c)
    return ", ".join(out)
