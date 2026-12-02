"""The third kind of system (2026-11-30, the operator: "Go for 2", the RDMA network as a third card on the New session page): a lossless
RDMA data-center network, a two-level fat tree, simulated by Jakob's ns-3 (ns3-rdma-ooo, ns-3.43: RdmaHw, QbbNetDevice, SwitchNode,
SwitchMmu) through the setup program scratch/longcable/longcable.cc. That simulator stays outside this repository (it is Jakob's code).

A brief of this kind says "program": "rdma". Its settings are the program's own options (SETTINGS), each fixed (system) or left to the
AI (knobs), as in a brief of the two-host system. One simulation = one run of the program: it writes metrics.json (the measures, each over
the measured part of the simulation, from measureFromMs to the end), series.csv (the record over time) and summary.json and the files
beside it (for a person). flows.csv, ports.csv and summary.json (every flow's paths and their delays, every port's pauses) are for a person only:
no tool gives them to the AI (2026-12-01, the operator: "Don't show the AI per-flow path delays"); the AI reads metrics.json and series.csv."""
import json, math, re
from pathlib import Path

HOME = Path("/home/chunguck.kim/rdma/ns3-rdma")   # Jakob's simulator with our changes and the setup program (its own git: the private GitHub
# repository peace7389/ns3-rdma-ooo; moved from /research on 2026-12-02, that storage being over its quota)
BIN = HOME / "build/scratch/longcable/ns3.43-longcable-optimized"
LIB = HOME / "build/lib"
RUN_TIMEOUT = 3600   # seconds for all the simulations of one experiment (they run at once): one run of a 16-server network takes minutes
SITE = r"[A-Z]{1,16}"

# what each routing choice does, the line the AI reads about it (adaptive_short, 2026-12-01, the operator: "Describe adaptive_short to the AI by what it
# does only, not by its effect"); the set-up form adds a choice's line to the knob's meaning when the choice is ticked
ROUTING_SAYS = {"ecmp": "a switch sends every packet of a flow on the same uplink (a hash of the flow)",
                "adaptive": "each packet takes the uplink with the fewest bytes queued, so packets of one flow may take different paths",
                "adaptive_short": "each packet takes, of the uplinks on paths at most shortSlackUs longer (one-way delay) than the shortest path from that switch to the destination, the one with the fewest bytes queued"}
# pause frames (2026-12-03, Mark's and Jakob's feedback, item 1; the program's --pfc): what each choice does
PFC_SAYS = {"on": "every port tells the sender at the other end of its cable to pause when its queue grows too long, and keeps headroom for what is still on its way (no loss while the headroom suffices)",
            "off": "no port pauses or keeps headroom: the whole buffer is shared, and a port whose share of it is full drops packets (lossy)",
            "off_long": "the ports at both ends of a long leaf-spine cable neither pause nor keep headroom and drop packets when their share of the buffer is full; every other port pauses"}
CHOICE_SAYS = {"routing": ROUTING_SAYS, "pfc": PFC_SAYS}
LATER = ("shortSlackUs", "feedbackRouting", "lossRecovery", "senderTimerMs", "lossThresholdMs", "repeatMs", "holdSender", "pfc")   # settings added after the
# first briefs of this kind (2026-12-01, 2026-12-02, 2026-12-03): a brief that leaves one out has it fixed at its default, or at LATER_OLD's value
# (pfc's default, on, is how every earlier brief ran)
# fixes of the simulator (2026-12-02, plans/2026-12-02-simulator-fix-plan.md): a brief written before them runs as it did (these values);
# the form gives a new session the defaults (the fixes on) and says so
LATER_OLD = {"feedbackRouting": "hash", "lossRecovery": "as_received"}
# name -> (group, kind, label, the ns-3 object and attribute it sets, what it is, default, rule)
# kind: int, number, choice, text. rule: (min, max) for a number, the choices for a choice, a pattern for a text.
# FIXED_ONLY: settings the AI may never be given (the shape of the network and where its parts are; the measures depend on them).
SETTINGS = {
    # the network
    "spines": ("network", "int", "spine switches", "SwitchNode", "the switches at the top of the fat tree; every leaf has one cable to each", 4, (1, 16)),
    "leaves": ("network", "int", "leaf switches", "SwitchNode", "the switches the servers hang off", 4, (2, 16)),
    "hostsPerLeaf": ("network", "int", "servers per leaf", "Node + RdmaHw", "how many servers each leaf switch has", 4, (1, 16)),
    "hostGbps": ("network", "number", "server link speed (Gb/s)", "QbbNetDevice DataRate", "the speed of each server's cable to its leaf", 25, (1, 800)),
    "fabricGbps": ("network", "number", "leaf-spine link speed (Gb/s)", "QbbNetDevice DataRate", "the speed of each leaf-spine cable", 25, (1, 800)),
    "leafSites": ("network", "text", "site of each leaf", "", "one letter per leaf: leaves with the same letter are in the same building", "AABB", SITE),
    "spineSites": ("network", "text", "site of each spine", "", "one letter per spine: a cable between a leaf and a spine of the same site is short, otherwise long", "AABB", SITE),
    "sameSiteKm": ("network", "number", "cable within a site (km)", "QbbChannel Delay", "the length of a leaf-spine cable within one site; light takes fiberUsPerKm per km", 1, (0.001, 20000)),
    "crossSiteKm": ("network", "number", "cable between sites (km)", "QbbChannel Delay", "the length of a leaf-spine cable between two sites", 1000, (0.001, 20000)),
    "cableKm": ("network", "text", "single cables of their own length", "QbbChannel Delay", "cables that differ from the rule above, e.g. L0-S2=1000,L1-S0=1 (empty: none)", "", r"(L\d+-S\d+=\d+(\.\d+)?(,L\d+-S\d+=\d+(\.\d+)?)*)?"),
    "hostCableM": ("network", "number", "server cable (m)", "QbbChannel Delay", "the length of a server's cable to its leaf", 10, (0.1, 10000)),
    "fiberUsPerKm": ("network", "number", "delay of fibre (us per km)", "QbbChannel Delay", "the time light takes for one km of fibre", 5, (1, 10)),
    # the traffic
    "traffic": ("traffic", "choice", "traffic pattern", "", "permutation: every server sends one long flow to one other server, each receiving one; all_to_all: every server sends to every other", "permutation", ("permutation", "all_to_all")),
    "trafficScope": ("traffic", "choice", "which pairs send", "", "any pair, only pairs within a site, or only pairs between sites", "any", ("any", "same_site", "cross_site")),
    "avoidSameLeaf": ("traffic", "choice", "never to a server under the same leaf", "", "yes: no flow stays inside one leaf switch", "yes", ("yes", "no")),
    "flowSizeMb": ("traffic", "number", "size of each flow (MB)", "RdmaHw AddQueuePair", "bytes each flow has to send; larger than a simulation can deliver keeps every flow busy to the end", 2000, (0.001, 3999)),
    "startSpreadUs": ("traffic", "number", "start spread (us)", "", "each flow starts at a random time between 0 and this (at most measureFromMs)", 10000, (0, 1000000)),
    "trafficSeed": ("traffic", "int", "seed of the traffic", "", "chooses who sends to whom (and the start times)", 1, (1, 1000000)),
    # routing
    "routing": ("routing", "choice", "routing", "SwitchNode", "; ".join(f"{c}: {t}" for c, t in ROUTING_SAYS.items()), "adaptive", tuple(ROUTING_SAYS)),
    "feedbackRouting": ("routing", "choice", "routing of acknowledgements", "SwitchNode", "with adaptive or adaptive_short: data: each acknowledgement is routed as data is; short: acknowledgements take only the shortest routes; hash: all acknowledgements of a flow take one route, chosen by a hash of the flow (the simulator before 2026-12-02)", "data", ("data", "short", "hash")),
    "shortSlackUs": ("routing", "number", "slack of adaptive_short (us)", "SwitchNode", "with adaptive_short: how much longer than the shortest path from a switch to the destination (one-way delay) a path may be and still be taken", 100, (0, 1000000)),
    # the network card
    "rtxMode": ("card", "choice", "resending after a gap", "RdmaHw RetransmitMode", "go_back_n: a gap at the receiver sends the sender back to the missing packet and everything after it is sent again; selective_repeat: only the missing packets are sent again", "go_back_n", ("go_back_n", "selective_repeat")),
    "reorderPkts": ("card", "int", "reorder buffer (packets)", "RdmaHw ReorderBufferPackets", "how many packets the receiving card may hold that arrived ahead of a missing one (0: none: any gap counts as a loss)", 0, (0, 1000000)),
    "rtoUs": ("card", "number", "receiver timeout (us)", "RdmaHw RtoNs", "with selective_repeat: after this long with nothing arriving, the receiver asks again for what is missing", 2000, (1, 1000000)),
    "nackIntervalUs": ("card", "number", "gap between two requests for the same packet (us)", "RdmaHw NACKGenerationInterval", "the least time between two requests to resend the same missing packet", 500, (1, 1000000)),
    "lossRecovery": ("card", "choice", "loss recovery", "RdmaHw LossFix", "ours (the simulator modified by us, 2026-12-02): a sender resend timer, a receiver that reports a gap once it is older than the loss threshold, stale reports ignored, a whole gap resent at once; with ours, senderTimerMs and repeatMs take the place of rtoUs and nackIntervalUs; as_received: the simulator's original loss recovery", "ours", ("ours", "as_received")),
    "senderTimerMs": ("card", "number", "sender resend timer (ms)", "RdmaHw SenderRtoNs", "with ours: when nothing has been confirmed for this long, the sender resends from its oldest unconfirmed packet (also the selective_repeat receiver's timeout); 67.1 ms is 4.096 us x 2^14", 67.1, (0.001, 100000)),
    "lossThresholdMs": ("card", "number", "loss threshold (ms)", "RdmaHw LossThresholdNs", "with ours: a gap at the receiver older than this is reported as a loss", 20, (0.001, 100000)),
    "repeatMs": ("card", "number", "repeat of a report (ms)", "RdmaHw NACKGenerationInterval", "with ours: the least time between two reports of the same gap", 20, (0.001, 100000)),
    "holdSender": ("card", "choice", "sender held to the receiver's buffer", "RdmaQueuePair", "with ours, selective_repeat and a reorder buffer above 0: yes: the sender never has more packets in flight than the receiver's reorder buffer holds", "yes", ("yes", "no")),
    "mtu": ("card", "int", "payload per packet (bytes)", "RdmaHw Mtu", "the data each packet carries", 1000, (256, 9000)),
    "ccMode": ("card", "choice", "congestion control", "RdmaHw CcMode", "how a sender sets its rate: dcqcn (marks on queues), hpcc (precise load per hop), timely (delay), dctcp (marks, a window), none (line rate)", "dcqcn", ("dcqcn", "hpcc", "timely", "dctcp", "none")),
    "window": ("card", "choice", "sending window", "RdmaQueuePair m_win", "auto: a window of the path's bandwidth x round trip for hpcc and dctcp, none otherwise; off; bdp: always that window", "auto", ("auto", "off", "bdp")),
    # the switches
    "pfc": ("switch", "choice", "pause frames (PFC)", "QbbNetDevice QbbEnabled", "; ".join(f"{c}: {t}" for c, t in PFC_SAYS.items()), "on", tuple(PFC_SAYS)),
    "bufferMb": ("switch", "number", "buffer of each switch (MB)", "SwitchMmu buffer_size", "the packet memory of one switch, shared by its ports", 32, (1, 4000)),
    "headroom": ("switch", "choice", "headroom per port", "SwitchMmu headroom", "the room a port keeps for what still arrives after it says pause: per_cable (what its cable needs, any size), per_cable_capped (what it needs, at most headroomCapKb), fixed (headroomFixedKb on every port)", "per_cable_capped", ("per_cable", "per_cable_capped", "fixed")),
    "headroomCapKb": ("switch", "number", "most headroom per port (KB)", "SwitchMmu headroom", "with per_cable_capped: the most headroom one port gets", 2048, (1, 2000000)),
    "headroomFixedKb": ("switch", "number", "headroom per port when fixed (KB)", "SwitchMmu headroom", "with fixed: the headroom of every port", 512, (1, 2000000)),
    "pfcShift": ("switch", "int", "share of the free buffer a port may use before it pauses", "SwitchMmu pfc_a_shift", "a port says pause when its queue exceeds the free shared buffer divided by 2 to this power", 3, (0, 10)),
    "ecn": ("switch", "choice", "ECN marking", "SwitchNode EcnEnabled", "auto: on for dcqcn and dctcp; on; off", "auto", ("auto", "on", "off")),
    "kminKb": ("switch", "number", "queue where marking starts (KB at 100 Gb/s)", "SwitchMmu kmin", "below this queue no packet is marked; scaled by the port's speed", 400, (1, 1000000)),
    "kmaxKb": ("switch", "number", "queue where marking is certain (KB at 100 Gb/s)", "SwitchMmu kmax", "above this queue every packet is marked; scaled by the port's speed", 1600, (1, 1000000)),
    "pmax": ("switch", "number", "marking chance at kmax", "SwitchMmu pmax", "the chance a packet is marked just below kmax", 0.2, (0, 1)),
    # DCQCN, in RdmaHw
    "rateAiMbps": ("dcqcn", "number", "rate increase step (Mb/s)", "RdmaHw RateAI", "dcqcn: how much a sender adds to its rate per step while it recovers", 5, (0.001, 100000)),
    "rateHaiMbps": ("dcqcn", "number", "fast rate increase step (Mb/s)", "RdmaHw RateHAI", "dcqcn: the larger step after a long time without marks", 50, (0.001, 100000)),
    "minRateMbps": ("dcqcn", "number", "lowest rate (Mb/s)", "RdmaHw MinRate", "the lowest rate a sender is slowed to", 100, (0.001, 100000)),
    "rpTimerUs": ("dcqcn", "number", "rate increase timer (us)", "RdmaHw RPTimer", "dcqcn: the time between two rate increases", 1500, (1, 10000000)),
    "alphaResumeUs": ("dcqcn", "number", "alpha update interval (us)", "RdmaHw AlphaResumInterval", "dcqcn: how often the estimate of congestion (alpha) is updated", 55, (1, 10000000)),
    "ewmaGain": ("dcqcn", "number", "alpha gain", "RdmaHw EwmaGain", "dcqcn: how strongly a new mark moves alpha", 0.0625, (0.0001, 1)),
    "rateDecreaseUs": ("dcqcn", "number", "rate decrease interval (us)", "RdmaHw RateDecreaseInterval", "dcqcn: the least time between two rate cuts", 4, (1, 10000000)),
    "fastRecoveryTimes": ("dcqcn", "int", "fast recovery steps", "RdmaHw FastRecoveryTimes", "dcqcn: steps of fast recovery before the rate increases", 5, (0, 100)),
    "clampTargetRate": ("dcqcn", "choice", "clamp the target rate", "RdmaHw ClampTargetRate", "dcqcn: whether a cut also lowers the rate it recovers towards", "no", ("yes", "no")),
    "rateOnFirstCnp": ("dcqcn", "number", "rate kept at the first mark", "RdmaHw RateOnFirstCnp", "dcqcn: the share of its rate a sender keeps at its first mark", 1.0, (0.01, 1)),
    # HPCC, in RdmaHw
    "targetUtil": ("hpcc", "number", "target load of a link", "RdmaHw TargetUtil", "hpcc: the share of a link's speed senders aim to fill", 0.95, (0.1, 1)),
    "miThresh": ("hpcc", "int", "steps before a larger increase", "RdmaHw MiThresh", "hpcc: additive steps before it increases faster", 5, (0, 100)),
    "fastReact": ("hpcc", "choice", "react to every acknowledgement", "RdmaHw FastReact", "hpcc: whether a sender reacts to every acknowledgement, not once a round trip", "yes", ("yes", "no")),
    "multiRate": ("hpcc", "choice", "a rate per hop", "RdmaHw MultiRate", "hpcc: whether a sender keeps a rate for each hop", "yes", ("yes", "no")),
    "sampleFeedback": ("hpcc", "choice", "react only to some feedback", "RdmaHw SampleFeedback", "hpcc: whether it reacts only once a round trip or when a queue is not empty", "no", ("yes", "no")),
    # the simulation
    "simTimeMs": ("run", "number", "simulated time (ms)", "Simulator::Stop", "how long the network is simulated", 300, (2, 5000)),
    "measureFromMs": ("run", "number", "measured from (ms)", "", "the measures count from this time to the end; what comes before is the start-up", 100, (0, 4999)),
    "seed": ("run", "int", "seed", "RngSeedManager", "the seed of the simulator's random numbers", 1, (1, 1000000)),
}
FIXED_ONLY = ("spines", "leaves", "leafSites", "spineSites", "cableKm", "hostCableM", "fiberUsPerKm")
# the four kinds of marks (2026-12-03, Mark's and Jakob's feedback, item 5), on the set-up form and on a session's settings: kind -> (icon, what the
# kind is, the warning shown while such a setting is left to the AI)
MARKS = {"resource": ("▤", "a resource: how much memory the hardware has",
                      "the AI may change a resource: its answer may rest on more memory than a real switch or card has"),
         "physics": ("∿", "physics: the cables, their lengths and speeds, and light in fibre",
                     "the AI may change the physics: its answer may be another network, not a way to run this one"),
         "question": ("⇄", "the question: how many servers send what, to whom and when",
                      "the AI may change the question: its answer may be to another workload"),
         "measurement": ("⏱", "the measurement: how long it is simulated, from when it is measured, and the random seeds",
                         "the AI may change the measurement: its answer may come from measuring otherwise, or from one lucky seed")}
MARK_OF = {**{k: "resource" for k in ("bufferMb", "reorderPkts", "headroom", "headroomCapKb", "headroomFixedKb")},
           **{k: "physics" for k in ("sameSiteKm", "crossSiteKm", "cableKm", "hostCableM", "hostGbps", "fabricGbps", "fiberUsPerKm")},
           **{k: "question" for k in ("hostsPerLeaf", "traffic", "trafficScope", "avoidSameLeaf", "flowSizeMb", "startSpreadUs")},
           **{k: "measurement" for k in ("simTimeMs", "measureFromMs", "seed", "trafficSeed")}}
GROUPS = {"network": "the network", "traffic": "the traffic", "routing": "routing", "card": "the network card (RdmaHw)", "switch": "the switches (SwitchMmu, SwitchNode)",
          "dcqcn": "DCQCN, the default congestion control (RdmaHw)", "hpcc": "HPCC (RdmaHw)", "run": "the simulation"}
CHOICE_FLAG = {"rtxMode": {"go_back_n": 0, "selective_repeat": 1}, "ccMode": {"none": 0, "dcqcn": 1, "hpcc": 3, "timely": 7, "dctcp": 8},
               "avoidSameLeaf": {"yes": "true", "no": "false"}, "clampTargetRate": {"yes": "true", "no": "false"}, "fastReact": {"yes": "true", "no": "false"},
               "multiRate": {"yes": "true", "no": "false"}, "sampleFeedback": {"yes": "true", "no": "false"}}
LONG_US = 100   # a cable with a longer one-way delay counts as long (the program's --longCableUs): 20 km of fibre
COLUMNS = {"goodput_gbps": "data delivered in order to the receivers, all flows, in Gb/s over the step that ends at t",
           "local_gbps": "the same for the flows within a site", "cross_site_gbps": "the same for the flows between sites",
           "sent_gbps": "data the servers sent over that step, resent packets included, in Gb/s",
           "drops": "packets the switches have dropped since the start (no buffer left)",
           "paused_long": "the share of the long leaf-spine cables' ends told to pause (PFC) at t",
           "paused_short": "the same for the short leaf-spine cables", "paused_server": "the same for the servers' cables",
           "max_queue_kb": "the longest data queue in any switch port at t, in KB"}


def kind(name):
    return SETTINGS[name][1] if name in SETTINGS else None


def ok(name, v):
    """Whether the program can be started with setting name = v."""
    if name not in SETTINGS:
        return False
    _, k, *_, rule = SETTINGS[name]
    if k == "int":
        return type(v) is int and rule[0] <= v <= rule[1]
    if k == "number":
        return type(v) in (int, float) and rule[0] <= v <= rule[1]
    if k == "choice":
        return v in rule
    return isinstance(v, str) and re.fullmatch(rule, v) is not None


def values(b):
    """Every setting of the brief at the value a simulation uses when nothing is chosen: the fixed ones, and each knob's default."""
    return {**(b.get("system") or {}), **{k: s.get("default") for k, s in (b.get("knobs") or {}).items() if isinstance(s, dict)}}


def sites(b):
    return len(set(str(values(b).get("leafSites") or ""))) > 1


def has_long(b):
    """Whether some leaf-spine cable can be long (a one-way delay above LONG_US) in a simulation of this brief."""
    v, kn = values(b), b.get("knobs") or {}
    per_km = v.get("fiberUsPerKm") or 5
    km = [kn[k]["max"] if k in kn and isinstance(kn[k], dict) and "max" in kn[k] else v.get(k) for k in ("sameSiteKm", "crossSiteKm")]
    over = [float(x.split("=")[1]) for x in str(v.get("cableKm") or "").split(",") if "=" in x]
    return any(isinstance(x, (int, float)) and x * per_km > LONG_US for x in km[:1] + (km[1:] if sites(b) else []) + over)


def outputs(b):
    """The measures of a simulation, each with what it is ({name: meaning}); the ones between sites and of long cables only where the brief has them."""
    w = "over the measured part of the simulation (from measureFromMs to the end)"
    out = {"goodput_gbps": f"data delivered in order to the receiving servers, all flows together, in Gb/s, {w}",
           "ideal_gbps": "the most the servers' links could deliver to these flows (each server's link shared fairly between its flows), in Gb/s: what the fractions are of",
           "goodput_frac": "goodput_gbps divided by ideal_gbps"}
    if sites(b):
        out["local_frac"] = "the same fraction for the flows within one site"
        out["cross_site_frac"] = "the same fraction for the flows between sites"
    out["slowest_flow_frac"] = "the lowest fraction any one flow got of its own fair share"
    out["drops"] = f"packets the switches dropped because no buffer was left, {w}"
    out["resent_frac"] = f"the share of the data packets the servers sent {w} that were sent again (resent)"
    # pause frames switched off (2026-12-03): no pause to measure where none can be sent; a brief that leaves pfc to the AI keeps them all
    pfc = None if "pfc" in (b.get("knobs") or {}) else values(b).get("pfc", "on")
    if has_long(b) and pfc not in ("off", "off_long"):
        out["paused_long_frac"] = f"the average share of the measured time an end of a long leaf-spine cable was told to pause (PFC)"
    if pfc != "off":
        out["paused_short_frac"] = ("the same for the ends of the short leaf-spine cables" if "paused_long_frac" in out   # as before (2026-11-30)
                                    else "the average share of the measured time an end of a short leaf-spine cable was told to pause (PFC)")
        out["paused_server_frac"] = "the same for the ends of the servers' cables"
    out["max_reorder_pkts"] = "the most packets any receiving card held that had arrived ahead of a missing one, over the whole simulation (0 where the card keeps no reorder buffer)"
    # the true size of the gaps (2026-12-01, the plan's 4.2): max_reorder_pkts stops at the reorder buffer's size; these do not
    gap = ("the largest gap, in packets, a receiving card saw between the packet it expected next and a later one that arrived, {who}, {w}; counted "
           "whatever its reorder buffer holds, also beyond it (after a loss, packets still on their way count too)")
    out["max_gap_local_pkts"] = gap.format(who="over the flows within a site" if sites(b) else "over all flows (all are within one site)", w=w)
    if sites(b):
        out["max_gap_cross_pkts"] = gap.format(who="over the flows between sites", w=w)
    return out


def record_columns(b):
    """The columns of a simulation's record over time (series.csv), and of its finer record (this system has none)."""
    cols = [c for c in COLUMNS if (c not in ("local_gbps", "cross_site_gbps") or sites(b)) and (c != "paused_long" or has_long(b))]
    return cols, []


def series_step_us(v):
    """The record's step: 1 ms, or longer so that a long simulation has at most 500 rows."""
    return max(1000, int(round((v.get("simTimeMs") or 100) * 1000 / 500)))


def measured_from_s(params):
    return float(params.get("measureFromMs", SETTINGS["measureFromMs"][5])) / 1000.0


def command(opts, out):
    """The command that runs one simulation with these settings into folder out; it first writes out/params.json (the settings used)."""
    (Path(out) / "params.json").write_text(json.dumps(opts) + "\n")
    # an empty text (no single cables of their own length) is left out: ns-3's CommandLine refuses an option with an empty value, and the
    # program's default is the same empty text
    flags = [f"--{k}={CHOICE_FLAG[k][v] if k in CHOICE_FLAG else v}" for k, v in opts.items() if k in SETTINGS and v != ""]
    return [str(BIN)] + flags + [f"--seriesUs={series_step_us(opts)}", f"--longCableUs={LONG_US}", f"--name={Path(out).name}", f"--out={out}"]


def problems(v):
    """What a simulation with these settings (every setting at a value) cannot be run with, in words."""
    bad = []
    for k in ("leafSites", "spineSites"):
        n = v.get("leaves" if k == "leafSites" else "spines")
        if isinstance(v.get(k), str) and type(n) is int and len(v[k]) != n:
            bad.append(f"{k} needs one letter for each of the {n} {'leaves' if k == 'leafSites' else 'spines'} ({v[k]!r} has {len(v[k])})")
    if all(type(v.get(k)) in (int, float) for k in ("measureFromMs", "simTimeMs")) and not v["measureFromMs"] < v["simTimeMs"]:
        bad.append("measureFromMs must be below simTimeMs")
    for x in str(v.get("cableKm") or "").split(","):
        m = re.fullmatch(r"L(\d+)-S(\d+)=.*", x)
        if m and (int(m.group(1)) >= (v.get("leaves") or 0) or int(m.group(2)) >= (v.get("spines") or 0)):
            bad.append(f"cableKm names {x.split('=')[0]}, which this network does not have")
    if all(type(v.get(k)) in (int, float) for k in ("startSpreadUs", "measureFromMs")) and v["startSpreadUs"] > v["measureFromMs"] * 1000:
        bad.append(f"startSpreadUs ({v['startSpreadUs']} us) must not exceed measureFromMs ({v['measureFromMs']} ms): every flow has started before the measured part")
    if not bad:
        bad += headroom_problems(v)
    return bad


def _llround(x):
    return int(math.floor(x + 0.5))   # C's llround for a value of at least 0 (Python's round goes to even at .5)


def headroom_problems(v):
    """The program's own rule (longcable.cc, 2026-12-01), so that a simulation it would refuse is refused before it is run. Each switch port keeps
    headroom for what can still arrive after it says pause: needed = 3 x its rate x its cable's one-way delay + 4 packets (mtu + 80 bytes each);
    per_cable gives what it needs, per_cable_capped at most headroomCapKb, fixed headroomFixedKb. One port's headroom stays below 2 GB; a switch's
    ports' headroom, a reserve of 4 KB a port and 1 MB to share must fit in its buffer (bufferMb). A leaf's ports: its servers' and one to each
    spine; a spine's: one to each leaf."""
    try:
        L, S, H, per_km, wire = v["leaves"], v["spines"], v["hostsPerLeaf"], v["fiberUsPerKm"], v["mtu"] + 80
        host, fab = _llround(v["hostGbps"] * 1e9), _llround(v["fabricGbps"] * 1e9)
        km = [[v["sameSiteKm"] if v["leafSites"][l] == v["spineSites"][sp] else v["crossSiteKm"] for sp in range(S)] for l in range(L)]
        for x in str(v.get("cableKm") or "").split(","):
            m = re.fullmatch(r"L(\d+)-S(\d+)=(.+)", x.strip())
            if m:
                km[int(m.group(1))][int(m.group(2))] = float(m.group(3))
        policy, cap, fixed, buf = v["headroom"], int(v["headroomCapKb"] * 1024), int(v["headroomFixedKb"] * 1024), _llround(v["bufferMb"] * 1048576)
        pfc = v.get("pfc", "on")
    except (KeyError, TypeError, ValueError, IndexError):
        return []   # what is missing or wrong is said by the other checks
    def given(rate, delay_ns):
        if pfc == "off" or (pfc == "off_long" and delay_ns > LONG_US * 1000):
            return 0   # a port without pause frames keeps no headroom (the program's --pfc, 2026-12-03)
        need = rate * delay_ns * 3 // (8 * 10 ** 9) + 4 * wire
        return min(need, cap) if policy == "per_cable_capped" else fixed if policy == "fixed" else need
    long_ns = lambda k: _llround(k * per_km * 1000)
    switches = [(f"leaf L{l}", [given(host, _llround(v["hostCableM"] / 1000 * per_km * 1000))] * H + [given(fab, long_ns(km[l][sp])) for sp in range(S)]) for l in range(L)]
    switches += [(f"spine S{sp}", [given(fab, long_ns(km[l][sp])) for l in range(L)]) for sp in range(S)]
    bad = []
    for name, ports in switches:
        if max(ports) >= 2 ** 31:
            bad.append(f"{name}: a port's headroom of {max(ports) >> 20} MB is more than the switch can count (below 2048 MB)")
        elif sum(ports) + 4096 * len(ports) + 1048576 > buf:
            bad.append(f"{name}: its ports' headroom ({sum(ports) / 1048576:.4g} MB) and reserve ({4096 * len(ports) / 1048576:.4g} MB) leave less than 1 MB of its "
                       f"{v['bufferMb']} MB buffer to share; bufferMb must be at least {(sum(ports) + 4096 * len(ports) + 1048576 + 1048575) // 1048576} with these headroom settings, or the headroom lower")
    return bad


def check(b, brief_id, task_text):
    """check_brief for a brief of this kind. Returns it with its description's {placeholders} filled and its task written."""
    knobs, system, goal, limits = (b.get(k) if isinstance(b.get(k), dict) else {} for k in ("knobs", "system", "goal", "limits"))
    bad = [] if b.get("id") == brief_id and re.fullmatch(r"[A-Za-z0-9_-]{1,60}", str(brief_id)) else ["id must equal the file name (letters, digits, - and _)"]
    bad += [f"'{k}' must be a text" for k in ("description",) if not isinstance(b.get(k), str) or not b[k].strip()]
    if b.get("task") is not None and (not isinstance(b["task"], str) or not b["task"].strip()):
        bad.append("'task' must be a text, or be left out: the harness then writes it from the aim and the settings")
    bad += [f"'{k}' is not a setting of the RDMA program" for k in list(knobs) + list(system) if k not in SETTINGS]
    bad += [f"'{k}' is both fixed (system) and adjustable (knobs)" for k in knobs if k in system]
    bad += [f"'{k}' can only be fixed: it is the shape of the network, which the measures depend on" for k in knobs if k in FIXED_ONLY]
    system = {**{k: LATER_OLD.get(k, SETTINGS[k][5]) for k in LATER if k not in knobs and k not in system}, **system}   # a brief written before a setting existed: as it ran
    b = {**b, "system": system}
    bad += [f"'{k}' is missing: give it a fixed value (system) or make it a knob" for k in SETTINGS if k not in knobs and k not in system]
    bad += [f"fixed setting '{k}': {v!r} is not a value the program accepts" for k, v in system.items() if k in SETTINGS and not ok(k, v)]
    for k, s in knobs.items():
        if k not in SETTINGS or k in FIXED_ONLY:
            continue
        if not isinstance(s, dict):
            bad.append(f"knob '{k}' must be an object (min, max, default or choices, meaning)")
            continue
        if not isinstance(s.get("meaning"), str) or not s["meaning"].strip():
            bad.append(f"knob '{k}' needs a meaning (one line the AI reads)")
        if kind(k) == "choice" or "choices" in s:
            if kind(k) != "choice" or not isinstance(s.get("choices"), list) or len(s["choices"]) < 2 or not all(ok(k, c) for c in s["choices"]) or s.get("default") not in s["choices"]:
                bad.append(f"knob '{k}' needs a list of at least two of its choices ({', '.join(SETTINGS[k][6])}) and a default that is one of them")
        elif kind(k) == "text":
            bad.append(f"knob '{k}' is a text and can only be fixed")
        elif not all(x in s and ok(k, s[x]) for x in ("min", "max", "default")):
            bad.append(f"knob '{k}' needs min, max and default, each a value the program accepts ({SETTINGS[k][6][0]} to {SETTINGS[k][6][1]}{', whole numbers' if kind(k) == 'int' else ''})")
        elif not s["min"] <= s["default"] <= s["max"] or s["min"] == s["max"]:
            bad.append(f"knob '{k}' needs min < max and a default between them")
        elif "step" in s and (type(s["step"]) not in (int, float) or not 0 < s["step"] <= s["max"] - s["min"] or (kind(k) == "int" and type(s["step"]) is not int)):
            bad.append(f"knob '{k}': a step is a number above 0 and at most max - min (a whole number for a whole-number setting)")
    if not bad:
        bad += problems(values(b))
        kn = {k: s for k, s in knobs.items() if isinstance(s, dict) and "max" in s}
        if "measureFromMs" in kn or "simTimeMs" in kn:   # the measured part must exist at every value the AI may choose
            lo_sim = kn["simTimeMs"]["min"] if "simTimeMs" in kn else system.get("simTimeMs")
            hi_from = kn["measureFromMs"]["max"] if "measureFromMs" in kn else system.get("measureFromMs")
            if type(lo_sim) in (int, float) and type(hi_from) in (int, float) and not hi_from < lo_sim:
                bad.append("measureFromMs must be below simTimeMs at every value the AI may choose")
    outs = outputs(b) if not bad else {}
    if goal.get("kind") == "given":
        t = goal.get("target") if isinstance(goal.get("target"), dict) else {}
        c = goal.get("conditions")
        if t.get("measure") not in outs or t.get("direction") not in ("max", "min"):
            bad.append("a given goal needs a target: a measure that is one of the outputs (" + ", ".join(outs) + "), and a direction max or min")
        if not isinstance(c, list) or not all(isinstance(x, str) and x.strip() for x in c):
            bad.append("a given goal needs a list of conditions, each a text (the list may be empty)")
        if "tolerance" in goal and (type(goal["tolerance"]) not in (int, float) or not 0 < goal["tolerance"] < 100):
            bad.append("goal.tolerance is a number of per cent above 0 and below 100: two results closer than this count as equal")
    elif goal.get("kind") != "open":
        bad.append("goal.kind must be open or given")
    bad += [f"limits.{k} must be a whole number of at least 1" for k in ("simulations", "simulations_per_experiment") if type(limits.get(k)) is not int or limits[k] < 1]
    used = set(re.findall(r"\{(\w+)\}", b["description"])) if isinstance(b.get("description"), str) else set()
    bad += [f"the description uses {{{k}}}, which is not one of the brief's settings" for k in sorted(used - set(system) - set(knobs))]
    if bad:
        raise ValueError(f"brief {brief_id}: " + "; ".join(bad))
    fill = lambda m: str(system[m.group(1)]) if m.group(1) in system else f"the knob {m.group(1)}"
    return {**b, "task": b["task"] if b.get("task") is not None else task_text(b), "description": re.sub(r"\{(\w+)\}", fill, b["description"])}


def tools_told(tools):
    """The manifest's lines about the tools, as they are true for this system: its record has a row every millisecond or so, the measured part
    is set by measureFromMs, and it has no probe and no packet trace."""
    t = dict(tools)
    t["series"] = ("series(run_id, every_n): the simulation's record over time, a row every series step (1 ms, or longer for a simulation over 500 ms), "
                   "times in seconds of the simulation; columns: " + "; ".join(f"{c}: {m}" for c, m in COLUMNS.items()))
    if "measure" in t:
        t["measure"] = re.sub(r"from 2 s to the end", "from measureFromMs to the end", str(t["measure"]))
    if "probe" in t:
        t["probe"] = "probe: not available for this system (its simulator has no probe); series and measure read what each simulation recorded"
    if "grep_trace" in t:
        t["grep_trace"] = "grep_trace: not available for this system (its simulator writes no packet trace)"
    return t
