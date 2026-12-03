#!/usr/bin/env python3
"""Run one long-cable fat-tree experiment from a plain settings file.

    run.py SETTINGS.conf [--set key=value ...] [--name NAME] [--dry-run]
    run.py keys                      list every setting, its default and meaning
    run.py summarize RUN_FOLDER      rebuild summary.txt from a finished run
    run.py compare RUN_FOLDER ...    one table across finished runs

A run writes everything into runs/<name>/ (next to the ns-3 tree by default):
settings.conf (every setting actually used), topology.txt, flows.txt,
nodes.csv, the program's raw outputs (goodput.csv, flows.csv, ports.csv,
run_info.txt), run.log and summary.txt. See README.md in this folder.
Standard library only; run it with any Python 3.8+.
"""

import argparse
import csv
import datetime
import difflib
import json
import math
import os
import random
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent          # .../ns3-rdma/scratch/longcable
NS3_ROOT = HERE.parent.parent                   # .../ns3-rdma
DEFAULT_RUNS = NS3_ROOT.parent / "runs"         # .../rdma/runs

# --------------------------------------------------------------------------
# Every setting: name -> (kind, default, allowed values or None, meaning)
# kind: int | float | str | bool | choice | words
SETTINGS = {
    # what
    "name": ("str", "", None, "run folder name under runs/ (default: settings file name). "
                              "A settings file may start with 'based_on = other.conf' to take "
                              "everything from that file and change only what it lists"),
    # network layout (ignored when topology_file is set)
    "spines": ("int", 4, None, "number of spine switches"),
    "leaves": ("int", 4, None, "number of leaf switches"),
    "hosts_per_leaf": ("int", 4, None, "servers under each leaf"),
    "host_link_gbps": ("float", 100.0, None, "server-to-leaf link speed (Gb/s)"),
    "fabric_link_gbps": ("float", 100.0, None, "leaf-to-spine link speed (Gb/s)"),
    "leaf_sites": ("words", "A A B B", None, "site letter of each leaf, in order (one per leaf)"),
    "spine_sites": ("words", "A A B B", None, "site letter of each spine, in order (one per spine)"),
    "same_site_km": ("float", 1.0, None, "leaf-spine cable length when both are at the same site (km)"),
    "cross_site_km": ("float", 1000.0, None, "leaf-spine cable length between sites (km)"),
    "cable_km": ("str", "", None, "per-cable overrides, e.g. 'L0-S2=1000, L1-S0=1' (leaf L<i> to spine S<j>, km)"),
    "host_cable_m": ("float", 10.0, None, "server-to-leaf cable length (m)"),
    "fiber_us_per_km": ("float", 5.0, None, "propagation delay in fibre (microseconds per km)"),
    "topology_file": ("str", "", None, "hand-written topology file instead of the layout above (format: README)"),
    # traffic (ignored when flows_file is set)
    "traffic": ("choice", "permutation", ["permutation", "all_to_all"],
                "permutation: every server sends one flow to a different random server; "
                "all_to_all: every server sends to every other server"),
    "traffic_scope": ("choice", "any", ["any", "same_site", "cross_site"],
                      "which destinations are allowed (sites from leaf_sites)"),
    "avoid_same_leaf": ("bool", True, None, "never pick a destination under the sender's own leaf"),
    "flow_size_mb": ("float", 2000.0, None, "bytes per flow (MB); keep above sim time x link rate so flows never run out of data (max 4000)"),
    "start_spread_us": ("float", 0.0, None, "flows start at random times in [0, this] (0 = all at once)"),
    "traffic_seed": ("int", 1, None, "random seed for picking destinations and start times"),
    "flows_file": ("str", "", None, "hand-written flow file instead of the traffic above (format: README)"),
    # routing
    "routing": ("choice", "adaptive", ["ecmp", "adaptive"],
                "ecmp: each flow hashed onto one path; adaptive: every packet takes the "
                "least-queued uplink"),
    # network card
    "nic_retransmit": ("choice", "go_back_n", ["go_back_n", "selective_repeat"],
                       "go_back_n: a gap makes the sender resend everything after it (classic "
                       "RoCE); selective_repeat: only the missing packets"),
    "nic_reorder_buffer_pkts": ("int", 0, None,
                                "receiver may hold this many out-of-order packets before "
                                "calling it a loss (0 = off: any gap is a loss)"),
    "nic_receive_timeout_us": ("float", 2000.0, None,
                               "selective_repeat only: receiver asks again after this long with "
                               "nothing arriving"),
    "nack_interval_us": ("float", 500.0, None, "minimum gap between two loss reports for the same hole"),
    "mtu_bytes": ("int", 1000, None, "data bytes per packet"),
    "congestion_control": ("choice", "dcqcn", ["dcqcn", "hpcc", "timely", "dctcp", "none"],
                           "sender rate control"),
    "window": ("choice", "auto", ["auto", "off", "bdp"],
               "cap on unacknowledged bytes: bdp = one round trip's worth; auto = bdp for "
               "hpcc/dctcp, off otherwise"),
    "ack_high_priority": ("bool", True, None, "acks/loss reports travel in a class PFC never pauses"),
    # switches
    "switch_buffer_mb": ("float", 32.0, None, "packet buffer per switch (MB)"),
    "headroom": ("choice", "per_cable_capped", ["per_cable", "per_cable_capped", "fixed"],
                 "PFC headroom per port: per_cable = what the cable length needs (lossless); "
                 "per_cable_capped = that, but at most headroom_kb; fixed = headroom_kb everywhere"),
    "headroom_kb": ("float", 2048.0, None, "cap (per_cable_capped) or value (fixed) of headroom per port (KB)"),
    "pfc_alpha_shift": ("int", 3, None, "PFC pause threshold = free shared buffer / 2^this (per port)"),
    "ecn": ("choice", "auto", ["auto", "on", "off"], "ECN marking in switches (auto: on for dcqcn/dctcp)"),
    "ecn_kmin_kb": ("float", 400.0, None, "ECN marking starts at this queue (KB, at 100 Gb/s; scaled by rate)"),
    "ecn_kmax_kb": ("float", 1600.0, None, "ECN marks everything above this queue (KB, at 100 Gb/s)"),
    "ecn_pmax": ("float", 0.2, None, "ECN marking probability at ecn_kmax_kb"),
    # DCQCN details (defaults = the simulator's own)
    "dcqcn_rate_ai_mbps": ("float", 5.0, None, "DCQCN additive increase step (Mb/s)"),
    "dcqcn_rate_hai_mbps": ("float", 50.0, None, "DCQCN hyper increase step (Mb/s)"),
    "dcqcn_min_rate_mbps": ("float", 100.0, None, "lowest sending rate (Mb/s)"),
    "dcqcn_rp_timer_us": ("float", 1500.0, None, "DCQCN rate increase timer (us)"),
    "dcqcn_alpha_resume_us": ("float", 55.0, None, "DCQCN alpha update interval (us)"),
    "dcqcn_ewma_gain": ("float", 1.0 / 16, None, "DCQCN g"),
    "dcqcn_rate_decrease_us": ("float", 4.0, None, "DCQCN rate decrease check interval (us)"),
    "dcqcn_fast_recovery_times": ("int", 5, None, "DCQCN fast recovery stages"),
    "dcqcn_clamp_target_rate": ("bool", False, None, "DCQCN clamp target rate"),
    "dcqcn_rate_on_first_cnp": ("float", 1.0, None, "DCQCN fraction of rate kept on the first congestion notice"),
    # HPCC details (defaults = the simulator's own)
    "hpcc_target_util": ("float", 0.95, None, "HPCC target link utilisation"),
    "hpcc_mi_thresh": ("int", 5, None, "HPCC additive steps before a multiplicative one"),
    "hpcc_fast_react": ("bool", True, None, "HPCC reacts on every ack"),
    "hpcc_multi_rate": ("bool", True, None, "HPCC keeps one rate per hop"),
    "hpcc_sample_feedback": ("bool", False, None, "HPCC reacts only once per RTT unless queued"),
    # run
    "sim_time_ms": ("float", 50.0, None, "simulated time (ms)"),
    "measure_from_ms": ("float", 20.0, None, "goodput is averaged from here to the end (ms)"),
    "sample_us": ("float", 100.0, None, "how often delivered bytes are recorded (us)"),
    "seed": ("int", 1, None, "random seed inside the simulator (tie-breaks, ECN marking)"),
}

CC_MODE = {"none": 0, "dcqcn": 1, "hpcc": 3, "timely": 7, "dctcp": 8}


def die(msg):
    print(f"run.py: {msg}", file=sys.stderr)
    sys.exit(2)


def parse_value(key, raw):
    kind, _default, allowed, _ = SETTINGS[key]
    raw = raw.strip()
    try:
        if kind == "int":
            return int(raw)
        if kind == "float":
            return float(raw)
        if kind == "bool":
            low = raw.lower()
            if low in ("yes", "true", "on", "1"):
                return True
            if low in ("no", "false", "off", "0"):
                return False
            raise ValueError
        if kind == "choice":
            if raw not in allowed:
                die(f"{key} = {raw}: must be one of {', '.join(allowed)}")
            return raw
        return raw  # str, words
    except ValueError:
        die(f"{key} = {raw}: not a valid {kind}")


def unknown_key(key, where):
    close = difflib.get_close_matches(key, SETTINGS.keys(), n=3)
    hint = f" (did you mean {', '.join(close)}?)" if close else ""
    die(f"{where}: unknown setting '{key}'{hint}. 'run.py keys' lists them all.")


def read_settings_file(path, chain=()):
    """Settings from one file; 'based_on = other.conf' first loads that file
    (path relative to this one), then this file's lines change it."""
    path = Path(path).resolve()
    if path in chain:
        die(f"{path}: based_on loops back to itself")
    if not path.is_file():
        die(f"no settings file {path}")
    lines, base, seen = [], None, {}
    for n, line in enumerate(path.read_text().splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        if "=" not in line:
            die(f"{path}:{n}: expected 'key = value', got '{line}'")
        key, raw = (x.strip() for x in line.split("=", 1))
        if key == "based_on":
            base = path.parent / raw
            continue
        if key not in SETTINGS:
            unknown_key(key, f"{path}:{n}")
        if key in seen:
            die(f"{path}:{n}: '{key}' already set on line {seen[key]}")
        seen[key] = n
        lines.append((key, raw))
    s = read_settings_file(base, chain + (path,)) if base else {k: v[1] for k, v in SETTINGS.items()}
    if base:  # file names inside the base are relative to the base's folder
        for k in ("topology_file", "flows_file"):
            if s[k] and k not in seen and not Path(s[k]).is_absolute():
                s[k] = str((Path(base).resolve().parent / s[k]).resolve())
        if "name" not in seen:
            s["name"] = ""
    for key, raw in lines:
        s[key] = parse_value(key, raw)
    return s


def load_settings(path, overrides):
    s = read_settings_file(path)
    for ov in overrides:
        if "=" not in ov:
            die(f"--set {ov}: expected key=value")
        key, raw = (x.strip() for x in ov.split("=", 1))
        if key not in SETTINGS:
            unknown_key(key, f"--set {ov}")
        s[key] = parse_value(key, raw)
    return s


def resolve(path_str, base):
    p = Path(path_str).expanduser()
    return p if p.is_absolute() else (base / p)


def fmt_value(v):
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float) and v == int(v) and abs(v) < 1e15:
        return str(int(v))
    return str(v)


def write_settings(s, path, source):
    lines = [f"# settings actually used for this run (from {source}, plus --set overrides)"]
    for k, v in s.items():
        lines.append(f"{k} = {fmt_value(v)}")
    Path(path).write_text("\n".join(lines) + "\n")


# -------------------------------------------------------------------- layout
def build_fat_tree(s):
    """Returns (topology text, nodes list) for a 2-level fat tree with sites."""
    L, S, H = s["leaves"], s["spines"], s["hosts_per_leaf"]
    if min(L, S, H) < 1:
        die("leaves, spines and hosts_per_leaf must be at least 1")
    leaf_sites = s["leaf_sites"].split()
    spine_sites = s["spine_sites"].split()
    if len(leaf_sites) != L:
        die(f"leaf_sites has {len(leaf_sites)} entries but leaves = {L}")
    if len(spine_sites) != S:
        die(f"spine_sites has {len(spine_sites)} entries but spines = {S}")
    km = {}
    for li in range(L):
        for si in range(S):
            km[(li, si)] = s["same_site_km"] if leaf_sites[li] == spine_sites[si] else s["cross_site_km"]
    for part in filter(None, (p.strip() for p in s["cable_km"].split(","))):
        try:
            pair, val = part.split("=")
            a, b = pair.strip().upper().split("-")
            li, si = int(a.lstrip("L")), int(b.lstrip("S"))
            if (li, si) not in km:
                raise ValueError
            km[(li, si)] = float(val)
        except ValueError:
            die(f"cable_km: cannot read '{part}' (expected like L0-S2=1000 with existing leaf/spine)")
    us_per_km = s["fiber_us_per_km"]
    n_hosts = L * H
    nodes = []
    for h in range(n_hosts):
        li = h // H
        nodes.append({"id": h, "role": "host", "name": f"h{h}", "site": leaf_sites[li], "leaf": li})
    for li in range(L):
        nodes.append({"id": n_hosts + li, "role": "leaf", "name": f"L{li}", "site": leaf_sites[li], "leaf": li})
    for si in range(S):
        nodes.append({"id": n_hosts + L + si, "role": "spine", "name": f"S{si}", "site": spine_sites[si], "leaf": ""})
    links = []
    host_ns = round(s["host_cable_m"] / 1000.0 * us_per_km * 1000)
    for h in range(n_hosts):
        links.append((h, n_hosts + h // H, s["host_link_gbps"], host_ns, 0))
    for li in range(L):
        for si in range(S):
            links.append((n_hosts + li, n_hosts + L + si, s["fabric_link_gbps"],
                          round(km[(li, si)] * us_per_km * 1000), 0))
    switches = [n["id"] for n in nodes if n["role"] != "host"]
    out = [f"# 2-level fat tree: {S} spines, {L} leaves, {H} servers per leaf",
           "# servers h0..: ids 0..%d, leaves L0..: %d..%d, spines S0..: %d..%d" % (
               n_hosts - 1, n_hosts, n_hosts + L - 1, n_hosts + L, n_hosts + L + S - 1),
           "# leaf-spine cable km (leaf: spine0 spine1 ...):"]
    for li in range(L):
        out.append(f"#   L{li} ({leaf_sites[li]}): " + " ".join(fmt_value(km[(li, si)]) for si in range(S)))
    out.append(f"{len(nodes)} {len(switches)} {len(links)}")
    out.append(" ".join(map(str, switches)))
    out.append("# a b rate_gbps delay_ns error_rate")
    for a, b, g, d, e in links:
        out.append(f"{a} {b} {fmt_value(g)} {d} {e}")
    return "\n".join(out) + "\n", nodes


def read_topology_file(path):
    tokens = []
    for line in Path(path).read_text().splitlines():
        tokens += line.split("#", 1)[0].split()
    try:
        n, ns, nl = int(tokens[0]), int(tokens[1]), int(tokens[2])
        switches = set(int(t) for t in tokens[3:3 + ns])
        links = []
        pos = 3 + ns
        for _ in range(nl):
            a, b, g, d, e = tokens[pos:pos + 5]
            links.append((int(a), int(b), float(g), int(d), float(e)))
            pos += 5
    except (IndexError, ValueError):
        die(f"topology_file {path}: does not follow the format in README.md")
    nodes = [{"id": i, "role": "switch" if i in switches else "host",
              "name": (f"sw{i}" if i in switches else f"h{i}"), "site": "", "leaf": ""} for i in range(n)]
    for a, b, *_ in links:  # a host's "leaf" = the switch it hangs off
        for x, y in ((a, b), (b, a)):
            if nodes[x]["role"] == "host":
                nodes[x]["leaf"] = y
    return nodes


# -------------------------------------------------------------------- traffic
def build_flows(s, nodes):
    hosts = [n for n in nodes if n["role"] == "host"]
    rng = random.Random(s["traffic_seed"])
    size = int(s["flow_size_mb"] * 1e6)
    if size <= 0 or size >= 2 ** 32:
        die("flow_size_mb must be between 0 and 4000 (the simulator's NACK bookkeeping is 32-bit)")
    scope, avoid = s["traffic_scope"], s["avoid_same_leaf"]

    def allowed(a, b):
        if a["id"] == b["id"]:
            return False
        if avoid and a["leaf"] == b["leaf"]:
            return False
        if scope == "same_site" and a["site"] != b["site"]:
            return False
        if scope == "cross_site" and a["site"] == b["site"]:
            return False
        return True

    pairs = []
    note = ""
    if s["traffic"] == "all_to_all":
        pairs = [(a["id"], b["id"]) for a in hosts for b in hosts if allowed(a, b)]
    else:
        dests = list(hosts)
        for _ in range(200000):
            rng.shuffle(dests)
            if all(allowed(a, b) for a, b in zip(hosts, dests)):
                pairs = [(a["id"], b["id"]) for a, b in zip(hosts, dests)]
                break
        if not pairs:  # big networks: shift whole leaves instead (always valid if any leaf mapping is)
            note = "# random search failed; used a leaf-to-leaf shift\n"
            by_leaf = {}
            for h in hosts:
                by_leaf.setdefault(h["leaf"], []).append(h)
            leaves = list(by_leaf)
            for _ in range(200000):
                perm = leaves[:]
                rng.shuffle(perm)
                if all(allowed(by_leaf[a][0], by_leaf[b][0]) and len(by_leaf[a]) == len(by_leaf[b])
                       for a, b in zip(leaves, perm)):
                    for a, b in zip(leaves, perm):
                        dst = by_leaf[b][:]
                        rng.shuffle(dst)
                        pairs += [(x["id"], y["id"]) for x, y in zip(by_leaf[a], dst)]
                    break
        if not pairs:
            die("traffic: no permutation satisfies traffic_scope / avoid_same_leaf for this layout")
    if not pairs:
        die("traffic: no allowed (sender, receiver) pair")
    lines = [f"# {s['traffic']} ({scope}{', not within a leaf' if avoid else ''}), "
             f"{len(pairs)} flows of {fmt_value(s['flow_size_mb'])} MB, seed {s['traffic_seed']}",
             note.rstrip(), str(len(pairs)), "# src dst size_bytes start_us"]
    for a, b in pairs:
        start = rng.uniform(0, s["start_spread_us"]) if s["start_spread_us"] > 0 else 0.0
        lines.append(f"{a} {b} {size} {start:.3f}")
    return "\n".join(l for l in lines if l) + "\n"


# -------------------------------------------------------------------- run
def find_binary(profile):
    d = NS3_ROOT / "build" / "scratch" / "longcable"
    cands = sorted(d.glob("ns3.*-longcable-*"), key=lambda p: p.stat().st_mtime, reverse=True)
    if profile:
        cands = [c for c in cands if c.name.endswith("-" + profile)]
    if not cands:
        die(f"no built program in {d}{' for profile ' + profile if profile else ''}; build first "
            "(README.md: 'Build')")
    return cands[0]


def driver_args(s, run_dir):
    b = lambda v: "1" if v else "0"
    return [
        f"--topology={run_dir / 'topology.txt'}", f"--flows={run_dir / 'flows.txt'}", f"--out={run_dir}",
        f"--simTimeMs={s['sim_time_ms']}", f"--sampleUs={s['sample_us']}", f"--seed={s['seed']}",
        f"--routing={s['routing']}", f"--ccMode={CC_MODE[s['congestion_control']]}",
        f"--window={s['window']}", f"--mtu={s['mtu_bytes']}", f"--ackHighPrio={b(s['ack_high_priority'])}",
        f"--rtxMode={0 if s['nic_retransmit'] == 'go_back_n' else 1}",
        f"--reorderPkts={s['nic_reorder_buffer_pkts']}", f"--rtoUs={s['nic_receive_timeout_us']}",
        f"--nackIntervalUs={s['nack_interval_us']}",
        f"--bufferMb={s['switch_buffer_mb']}", f"--headroom={s['headroom']}",
        f"--headroomCapKb={s['headroom_kb']}", f"--headroomFixedKb={s['headroom_kb']}",
        f"--pfcShift={s['pfc_alpha_shift']}", f"--ecn={s['ecn']}", f"--kminKb={s['ecn_kmin_kb']}",
        f"--kmaxKb={s['ecn_kmax_kb']}", f"--pmax={s['ecn_pmax']}",
        f"--rateAiMbps={s['dcqcn_rate_ai_mbps']}", f"--rateHaiMbps={s['dcqcn_rate_hai_mbps']}",
        f"--minRateMbps={s['dcqcn_min_rate_mbps']}", f"--rpTimerUs={s['dcqcn_rp_timer_us']}",
        f"--alphaResumeUs={s['dcqcn_alpha_resume_us']}", f"--ewmaGain={s['dcqcn_ewma_gain']}",
        f"--rateDecreaseUs={s['dcqcn_rate_decrease_us']}",
        f"--fastRecoveryTimes={s['dcqcn_fast_recovery_times']}",
        f"--clampTargetRate={b(s['dcqcn_clamp_target_rate'])}",
        f"--rateOnFirstCnp={s['dcqcn_rate_on_first_cnp']}",
        f"--targetUtil={s['hpcc_target_util']}", f"--miThresh={s['hpcc_mi_thresh']}",
        f"--fastReact={b(s['hpcc_fast_react'])}", f"--multiRate={b(s['hpcc_multi_rate'])}",
        f"--sampleFeedback={b(s['hpcc_sample_feedback'])}",
    ]


def new_run_dir(runs, name):
    d = runs / name
    k = 2
    while d.exists():
        d = runs / f"{name}-{k}"
        k += 1
    d.mkdir(parents=True)
    return d


def cmd_run(args):
    conf = Path(args.settings).resolve()
    if not conf.is_file():
        die(f"no settings file {conf}")
    s = load_settings(conf, args.set or [])
    name = args.name or s["name"] or conf.stem
    s["name"] = name
    if not 0 <= s["measure_from_ms"] < s["sim_time_ms"]:
        die("measure_from_ms must be >= 0 and below sim_time_ms")
    runs = Path(args.runs_dir).resolve() if args.runs_dir else DEFAULT_RUNS
    run_dir = new_run_dir(runs, name)
    write_settings(s, run_dir / "settings.conf", conf)
    if s["topology_file"]:
        src = resolve(s["topology_file"], conf.parent)
        shutil.copy(src, run_dir / "topology.txt")
        nodes = read_topology_file(src)
    else:
        topo, nodes = build_fat_tree(s)
        (run_dir / "topology.txt").write_text(topo)
    with open(run_dir / "nodes.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "role", "name", "site", "leaf"])
        w.writeheader()
        w.writerows(nodes)
    if s["flows_file"]:
        shutil.copy(resolve(s["flows_file"], conf.parent), run_dir / "flows.txt")
    else:
        (run_dir / "flows.txt").write_text(build_flows(s, nodes))
    binary = find_binary(args.profile)
    cmd = [str(binary)] + driver_args(s, run_dir)
    (run_dir / "command.txt").write_text(" \\\n  ".join(cmd) + "\n")
    print(f"run folder: {run_dir}")
    print(f"program:    {binary.name}")
    if args.dry_run:
        print("dry run: files written, simulator not started")
        return
    t0 = datetime.datetime.now()
    with open(run_dir / "run.log", "w") as log:
        proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.PIPE, text=True)
        for line in proc.stderr:
            log.write(line)
            log.flush()
            if line.startswith("longcable:"):
                print("  " + line.rstrip(), flush=True)
        rc = proc.wait()
    if rc != 0:
        die(f"simulator exited with code {rc}; see {run_dir / 'run.log'}")
    summary = summarize(run_dir)
    print(summary)
    print(f"({(datetime.datetime.now() - t0).seconds} s; summary saved in {run_dir / 'summary.txt'})")


# -------------------------------------------------------------------- summary
def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def read_settings_used(run_dir):
    s = {k: v[1] for k, v in SETTINGS.items()}
    for line in (run_dir / "settings.conf").read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if "=" in line:
            k, v = (x.strip() for x in line.split("=", 1))
            if k in SETTINGS:
                s[k] = parse_value(k, v)
    return s


def maxmin_fair(flows, cap_out, cap_in):
    """Water-filling over server links only (the fabric is assumed non-blocking)."""
    rate = {i: 0.0 for i in flows}
    active = set(flows)
    out_left, in_left = dict(cap_out), dict(cap_in)
    while active:
        best = None
        for res, left, key in (("out", out_left, 0), ("in", in_left, 1)):
            for node, cap in left.items():
                users = [i for i in active if flows[i][key] == node]
                if users:
                    share = cap / len(users)
                    if best is None or share < best[0]:
                        best = (share, res, node, key)
        share, res, node, key = best
        users = [i for i in active if flows[i][key] == node]
        for i in users:
            rate[i] = share
            out_left[flows[i][0]] -= share
            in_left[flows[i][1]] -= share
            active.discard(i)
        (out_left if res == "out" else in_left)[node] = 0.0
    return rate


def summarize(run_dir):
    run_dir = Path(run_dir)
    s = read_settings_used(run_dir)
    info = {}
    for line in (run_dir / "run_info.txt").read_text().splitlines():
        parts = line.split(None, 1)
        if len(parts) == 2 and not line.startswith("switch"):
            info[parts[0]] = parts[1]
    switch_lines = [l for l in (run_dir / "run_info.txt").read_text().splitlines() if l.startswith("switch")]
    nodes = {int(r["id"]): r for r in read_csv(run_dir / "nodes.csv")}
    flows = read_csv(run_dir / "flows.csv")
    ports = read_csv(run_dir / "ports.csv")
    sim_ms = float(info["sim_time_ms"])
    mtu = s["mtu_bytes"]
    wire = int(info.get("data_packet_wire_bytes", 0)) or mtu
    eff = mtu / wire

    # goodput in the measuring window, from the sampled delivered bytes
    with open(run_dir / "goodput.csv", newline="") as f:
        rows = list(csv.reader(f))
    times = [float(r[0]) for r in rows[1:]]
    t_from = s["measure_from_ms"] * 1000
    i0 = min(range(len(times)), key=lambda i: abs(times[i] - t_from))
    i1 = len(times) - 1
    dt = (times[i1] - times[i0]) / 1e6  # s
    gp = []
    for k in range(len(flows)):
        b0, b1 = int(rows[1 + i0][1 + k]), int(rows[1 + i1][1 + k])
        gp.append((b1 - b0) * 8 / dt / 1e9 if dt > 0 else 0.0)
    # timeline: total goodput per bucket (about 10 buckets)
    nb = 10
    step = max(1, (len(times) - 1) // nb)
    timeline = []
    for a in range(0, len(times) - step, step):
        b = a + step
        tot = sum(int(rows[1 + b][1 + k]) - int(rows[1 + a][1 + k]) for k in range(len(flows)))
        timeline.append((times[a] / 1000, times[b] / 1000, tot * 8 / ((times[b] - times[a]) / 1e6) / 1e9))

    # ideal: max-min fair share of the server links (fabric assumed non-blocking)
    host_rate = {}
    for p in ports:
        if p["is_switch"] == "0":
            host_rate[int(p["node"])] = float(p["rate_gbps"])
    fl = {i: (int(f["src"]), int(f["dst"])) for i, f in enumerate(flows)
          if float(f["start_us"]) <= t_from}
    ideal_raw = maxmin_fair(fl, host_rate, host_rate) if fl else {}
    ideal = {i: r * eff for i, r in ideal_raw.items()}

    def flow_class(f):
        a, b = nodes[int(f["src"])], nodes[int(f["dst"])]
        if a.get("site") and b.get("site"):
            if a["leaf"] == b["leaf"]:
                return "same leaf"
            return "same site" if a["site"] == b["site"] else "cross site"
        lo, hi = float(f["min_path_delay_us"]), float(f["max_path_delay_us"])
        return "mixed paths" if hi > 10 * max(lo, 1e-9) and hi - lo > 100 else "equal paths"

    classes = {}
    for i, f in enumerate(flows):
        classes.setdefault(flow_class(f), []).append(i)

    tx_wire = sum(int(f["tx_wire_bytes"]) for f in flows)
    delivered = sum(int(f["delivered_bytes"]) for f in flows)
    tx_pkts = sum(int(f["tx_data_pkts"]) for f in flows)
    new_pkts = sum(math.ceil(int(f["max_sent_bytes"]) / mtu) for f in flows)
    resent_frac = max(0.0, 1 - new_pkts / tx_pkts) if tx_pkts else 0.0
    pending = sum(int(f["max_sent_bytes"]) - int(f["delivered_bytes"]) for f in flows)

    def port_kind(p):
        d = float(p["cable_delay_us"])
        if p["is_switch"] == "0" or nodes[int(p["peer"])]["role"] == "host":
            return "server cables"
        return "long cables" if d > 100 else "short cables"

    kinds = {}
    for p in ports:
        k = kinds.setdefault(port_kind(p), {"ports": 0, "pauses": 0, "paused_us": 0.0, "max_paused_us": 0.0,
                                             "drop_pkts": 0, "drop_bytes": 0, "hdrm_kb": [], "need_kb": []})
        k["ports"] += 1
        k["pauses"] += int(p["paused_times"])
        k["paused_us"] += float(p["paused_us"])
        k["max_paused_us"] = max(k["max_paused_us"], float(p["paused_us"]))
        k["drop_pkts"] += int(p["drop_pkts"])
        k["drop_bytes"] += int(p["drop_bytes"])
        if p["is_switch"] == "1":
            k["hdrm_kb"].append(float(p["headroom_kb"]))
            k["need_kb"].append(float(p["headroom_needed_kb"]))

    def mb(x):
        return f"{x / 1e6:,.1f} MB" if x < 1e9 else f"{x / 1e9:,.2f} GB"

    def kbtxt(x):
        return f"{x:,.0f} KB" if x < 1024 else f"{x / 1024:,.1f} MB"

    out = []
    out.append(f"Run {s['name']}  ({run_dir})")
    if s["topology_file"]:
        out.append(f"Network: hand-written topology ({s['topology_file']})")
    else:
        out.append(f"Network: {s['spines']} spines, {s['leaves']} leaves, {s['hosts_per_leaf']} servers per leaf; "
                   f"servers {fmt_value(s['host_link_gbps'])} Gb/s, fabric {fmt_value(s['fabric_link_gbps'])} Gb/s")
        out.append(f"  leaf sites {s['leaf_sites']}, spine sites {s['spine_sites']}; leaf-spine cables "
                   f"{fmt_value(s['same_site_km'])} km within a site, {fmt_value(s['cross_site_km'])} km between sites"
                   + (f"; overrides: {s['cable_km']}" if s["cable_km"] else ""))
    out.append(f"Routing: {s['routing']}"
               + (" (every data packet takes the least-queued uplink; acks hashed per flow)"
                  if s["routing"] == "adaptive" else " (each flow hashed onto one path)"))
    rb = s["nic_reorder_buffer_pkts"]
    out.append(f"Network card: {s['nic_retransmit'].replace('_', '-')}, reorder buffer "
               f"{'off (any gap counts as a loss)' if rb == 0 else str(rb) + ' packets'}; "
               f"congestion control {s['congestion_control']}; window {info.get('window')}; ECN {info.get('ecn')}")
    out.append(f"Switches: {fmt_value(s['switch_buffer_mb'])} MB buffer; PFC headroom {s['headroom']}"
               + (f" ({fmt_value(s['headroom_kb'])} KB)" if s["headroom"] != "per_cable" else ""))
    for kname in ("short cables", "long cables", "server cables"):
        k = kinds.get(kname)
        if k and k["hdrm_kb"]:
            out.append(f"  {kname}: headroom given {kbtxt(min(k['hdrm_kb']))}"
                       + (f"-{kbtxt(max(k['hdrm_kb']))}" if max(k['hdrm_kb']) != min(k['hdrm_kb']) else "")
                       + f", needed for no loss {kbtxt(max(k['need_kb']))}")
    out.append(f"Traffic: {len(flows)} flows ({s['traffic'] if not s['flows_file'] else 'from ' + s['flows_file']});"
               f" simulated {fmt_value(sim_ms)} ms, longest round trip "
               f"{(format(float(info['max_rtt_us']) / 1000, '.2f') + ' ms') if float(info['max_rtt_us']) >= 1000 else (format(float(info['max_rtt_us']), '.1f') + ' us')};"
               f" took {float(info['wall_seconds']):.0f} s")
    out.append("")
    total_gp = sum(gp)
    total_ideal = sum(ideal.values())
    out.append(f"GOODPUT (data delivered in order, {fmt_value(s['measure_from_ms'])}-{fmt_value(sim_ms)} ms)")
    pct = lambda a, b: f"{100 * a / b:5.1f} %" if b > 0 else "   -  "
    out.append(f"  all flows      {total_gp:8.1f} Gb/s of {total_ideal:8.1f} possible  {pct(total_gp, total_ideal)}")
    for cname in ("same leaf", "same site", "cross site", "equal paths", "mixed paths"):
        if cname in classes:
            idx = classes[cname]
            g, i_ = sum(gp[i] for i in idx), sum(ideal.get(i, 0) for i in idx)
            out.append(f"  {cname:<14} {g:8.1f} Gb/s of {i_:8.1f} possible  {pct(g, i_)}  ({len(idx)} flows)")
    out.append("  over time (all flows, Gb/s): " +
               "  ".join(f"{a:.0f}-{b:.0f}ms {v:.0f}" for a, b, v in timeline))
    ran_out = [i for i, f in enumerate(flows)
               if float(f["data_done_us"]) < 0 and int(f["tx_data_pkts"]) * mtu >= int(f["size_bytes"])]
    if ran_out:
        out.append(f"  NOTE: flows {', '.join(map(str, ran_out))} had sent all their bytes before the end, so their"
                   f" goodput is cut short; raise flow_size_mb above sim time x link rate")
    done = [(i, f) for i, f in enumerate(flows) if float(f["data_done_us"]) >= 0]
    if done:
        out.append(f"  {len(done)} of {len(flows)} flows finished before the end (goodput above counts only "
                   f"the measuring window); completion times:")
        for i, f in done[:20]:
            fct = float(f["data_done_us"]) - float(f["start_us"])
            best = int(f["size_bytes"]) / eff * 8 / (min(host_rate[int(f['src'])], host_rate[int(f['dst'])]) * 1e3) \
                + float(f["min_path_delay_us"])
            out.append(f"    flow {i}: {fct / 1000:.3f} ms (alone on an empty network: about {best / 1000:.3f} ms)")
    out.append("")
    out.append("LOSS AND WASTE (whole run)")
    tot_drop_p = sum(k["drop_pkts"] for k in kinds.values())
    tot_drop_b = sum(k["drop_bytes"] for k in kinds.values())
    out.append(f"  dropped in switches: {tot_drop_p:,} packets ({mb(tot_drop_b)})"
               + ("" if tot_drop_p == 0 else "  -- by the cable the packet arrived on: " +
                  ", ".join(f"{n} {kinds[n]['drop_pkts']:,}" for n in kinds if kinds[n]['drop_pkts'])))
    out.append(f"  data packets sent by servers: {tx_pkts:,}, of which resent copies: {100 * resent_frac:.1f} %")
    out.append(f"  delivered in order: {mb(delivered)}; sent once but not yet delivered in order at the end "
               f"(in flight, dropped, or waiting behind a gap): {mb(pending)}")
    if info.get("no_route_drops", "0") != "0":
        out.append(f"  WARNING: {info['no_route_drops']} packets dropped for lack of a route")
    out.append("")
    out.append("PFC PAUSES (a port told by its neighbour to stop sending)")
    for kname in ("short cables", "long cables", "server cables"):
        k = kinds.get(kname)
        if k:
            out.append(f"  {kname:<14} {k['ports']:3d} port ends: {k['pauses']:,} pauses, "
                       f"paused {100 * k['paused_us'] / (k['ports'] * sim_ms * 1000):.1f} % of the time on average "
                       f"(worst port {100 * k['max_paused_us'] / (sim_ms * 1000):.1f} %)")
    out.append("")
    out.append("PER FLOW")
    out.append("  flow  from -> to    class        paths  path delay ms   goodput Gb/s  of possible  sent pkts  resent  max reorder pkts")
    for i, f in enumerate(flows):
        a, b = nodes[int(f["src"])]["name"], nodes[int(f["dst"])]["name"]
        txp = int(f["tx_data_pkts"])
        w = max(0.0, (1 - math.ceil(int(f["max_sent_bytes"]) / mtu) / txp) * 100) if txp else 0.0
        out.append(f"  {i:4d}  {a:>4} -> {b:<5} {flow_class(f):<12} {int(f['paths']):5d}  "
                   f"{float(f['min_path_delay_us']) / 1000:6.2f}-{float(f['max_path_delay_us']) / 1000:<6.2f} "
                   f"{gp[i]:10.1f}  {pct(gp[i], ideal.get(i, 0)):>12}  {txp:9d}  {w:5.1f} %  {f['max_reorder_pkts']:>6}")
    out.append("")
    out.append("Switch buffers: " + "; ".join(l.split(": ", 1)[1] for l in switch_lines[:1])
               + (f" (first of {len(switch_lines)} switches; all in run_info.txt)" if len(switch_lines) > 1 else ""))
    text = "\n".join(out) + "\n"
    (run_dir / "summary.txt").write_text(text)
    js = {"name": s["name"], "goodput_gbps": total_gp, "ideal_gbps": total_ideal,
          "by_class": {c: [sum(gp[i] for i in idx), sum(ideal.get(i, 0) for i in idx)] for c, idx in classes.items()},
          "drop_pkts": tot_drop_p, "drop_bytes": tot_drop_b, "resent_frac": resent_frac, "pending_bytes": pending,
          "pauses": {n: {"count": k["pauses"], "paused_frac": k["paused_us"] / (k["ports"] * sim_ms * 1000)}
                     for n, k in kinds.items()},
          "timeline": timeline, "wall_seconds": float(info["wall_seconds"])}
    (run_dir / "summary_runpy.json").write_text(json.dumps(js, indent=1))  # summary.json is the program's
    return text


def cmd_compare(args):
    print(f"{'run':<28} {'goodput Gb/s':>12} {'% possible':>10} {'same-site %':>11} {'cross-site %':>12} "
          f"{'drops':>12} {'resent':>7} {'pauses long/short':>18}")
    for d in args.runs:
        d = Path(d)
        if not (d / "summary_runpy.json").exists():
            summarize(d)
        j = json.loads((d / "summary_runpy.json").read_text())
        pc = lambda a, b: f"{100 * a / b:.1f}" if b else "-"
        bc = j["by_class"]
        ss = pc(*bc["same site"]) if "same site" in bc else "-"
        cs = pc(*bc["cross site"]) if "cross site" in bc else "-"
        pl = j["pauses"].get("long cables", {}).get("count", 0)
        ps = j["pauses"].get("short cables", {}).get("count", 0)
        print(f"{j['name']:<28} {j['goodput_gbps']:12.1f} {pc(j['goodput_gbps'], j['ideal_gbps']):>10} {ss:>11} "
              f"{cs:>12} {j['drop_pkts']:12,} {100 * j['resent_frac']:6.1f}% {pl:>8,}/{ps:<8,}")


def cmd_keys(_args):
    for k, (kind, default, allowed, meaning) in SETTINGS.items():
        extra = f" [{'|'.join(allowed)}]" if allowed else ""
        print(f"{k} = {fmt_value(default)}{extra}\n    {meaning}")


def main():
    argv = sys.argv[1:]
    if argv and argv[0] in ("keys", "summarize", "compare"):
        p = argparse.ArgumentParser(prog=f"run.py {argv[0]}")
        if argv[0] == "summarize":
            p.add_argument("run")
            a = p.parse_args(argv[1:])
            print(summarize(a.run))
        elif argv[0] == "compare":
            p.add_argument("runs", nargs="+")
            cmd_compare(p.parse_args(argv[1:]))
        else:
            cmd_keys(p.parse_args(argv[1:]))
        return
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("settings", help="settings file (key = value lines)")
    p.add_argument("--set", action="append", metavar="KEY=VALUE", help="override one setting for this run")
    p.add_argument("--name", help="run folder name (default: the 'name' setting or the file name)")
    p.add_argument("--runs-dir", help=f"where run folders go (default {DEFAULT_RUNS})")
    p.add_argument("--profile", choices=["optimized", "default", "debug", "release"],
                   help="which build of the program to use (default: the newest)")
    p.add_argument("--dry-run", action="store_true", help="write the run folder but do not simulate")
    cmd_run(p.parse_args(argv))


if __name__ == "__main__":
    main()
