"""The third kind of system (2026-11-30, the operator: "Go for 2", the RDMA network as a third card on the New session page): a lossless
RDMA data-center network, a two-level fat tree, simulated by Jakob's ns-3 (ns3-rdma-ooo, ns-3.43: RdmaHw, QbbNetDevice, SwitchNode,
SwitchMmu) through the setup program scratch/longcable/longcable.cc. That simulator stays outside this repository (it is Jakob's code).

A brief of this kind says "program": "rdma". Its settings are the program's own options (SETTINGS), each fixed (system) or left to the
AI (knobs), as in a brief of the two-host system. One simulation = one run of the program: it writes metrics.json (the measures, each over
the measured part of the simulation, from measureFromMs to the end), series.csv (the record over time) and summary.json and the files
beside it (for a person). flows.csv, ports.csv and summary.json (every flow's paths and their delays, every port's pauses) are for a person only:
no tool gives them to the AI (2026-12-01, the operator: "Don't show the AI per-flow path delays"); the AI reads metrics.json and series.csv."""
import json, math, os, re
from pathlib import Path

HOME = Path(os.environ.get("RDMA_SIM", "/home/chunguck.kim/rdma/ns3-rdma"))   # Jakob's simulator with our changes and the setup program
# (its own git: the private GitHub repository peace7389/ns3-rdma-ooo; moved from /research on 2026-12-02, that storage being over its quota).
# RDMA_SIM (as in rdma-sim/sync.sh) names another place: the Docker image builds it from stock ns-3.43 and rdma-sim/ (2026-12-14)
BIN = HOME / "build/scratch/longcable/ns3.43-longcable-optimized"
LIB = HOME / "build/lib"
RUN_TIMEOUT = 3600   # seconds for all the simulations of one experiment (they run at once): one run of a 16-server network takes minutes
SITE = r"[A-Z]{1,16}"

# what each routing choice does, the line the AI reads about it (adaptive_short, 2026-12-01, the operator: "Describe adaptive_short to the AI by what it
# does only, not by its effect"); the set-up form adds a choice's line to the knob's meaning when the choice is ticked
# (choices in alphabetical order here and in every list of choices below: an order is not a hint, 2026-12-03, plans/2026-12-03-self-incast-plan.md, question 10)
ROUTING_SAYS = {"adaptive": "each packet takes the uplink with the fewest bytes queued, so packets of one flow may take different paths",
                "adaptive_short": "each packet takes, of the uplinks on paths at most shortSlackUs longer (one-way delay) than the shortest path from that switch to the destination, the one with the fewest bytes queued",
                "ecmp": "a switch sends every packet of a flow on the same uplink (a hash of the flow)"}
# pause frames (2026-12-03, Mark's and Jakob's feedback, item 1; the program's --pfc): what each choice does
PFC_SAYS = {"off": "no port pauses or keeps headroom: the whole buffer is shared, and a port whose share of it is full drops packets (lossy)",
            "off_long": "the ports at both ends of a long leaf-spine cable neither pause nor keep headroom and drop packets when their share of the buffer is full; every other port pauses",
            "on": "every port tells the sender at the other end of its cable to pause when its queue grows too long, and keeps headroom for what is still on its way (no loss while the headroom suffices)"}
# the traffic (2026-12-30, the operator: "the two new traffic values in the list of choices, the checks that name them, and a list per brief of
# which traffic values its researcher may choose, so that sessions on the old briefs cannot pick the new ones"): what each choice does. A brief's
# researcher reads the lines of, and may choose, only the choices its brief allows (traffic_choices below): a brief without its own list allows
# the two there were before, and reads the very line it read before.
TRAFFIC_SAYS = {"all_to_all": "every server sends to every other",
                "fan_in": "the 12 servers outside leaf 0 each send one long flow to a server under leaf 0, three to each: server 0 from 5, 8 and 12, server 1 "
                          "from 4, 9 and 15, server 2 from 7, 10 and 14, server 3 from 6, 11 and 13 (a fixed list: a network of 4 leaves with 4 servers each, trafficScope any)",
                "multi_flow": "every server sends flowsInSite long flows to servers in its own site and flowsCrossSite to servers in the other site, never under "
                              "its own leaf, and receives flowsInSite from its own site; the cross-site flows go to crossSiteReceivers servers a site (8: all of "
                              "them, each receiving flowsCrossSite; 4: the 4 servers of leaf 0 and of leaf 2; 2: the two lowest servers of those leaves; 1: the "
                              "lowest), spread evenly, every chosen server receiving the same number; the in-site flows are the same at every value (a network "
                              "of 4 leaves with 4 servers each, leaves 0 and 1 in one site and 2 and 3 in the other, trafficScope any, avoidSameLeaf yes)",
                "permutation": "every server sends one long flow to one other server, each receiving one",
                "permutation_fan_in": "the flows of permutation and, beside them, those of fan_in (a pair that is in both has two flows)"}
TRAFFIC_OLD = ("all_to_all", "permutation")   # the choices before 2026-12-30: what a brief without traffic_choices (or a traffic knob) allows
FAN_IN_TRAFFIC = ("fan_in", "permutation_fan_in")   # the program's fixed list of fan-in flows (longcable.cc FAN_IN): 4 leaves of 4 servers only
# multi_flow (2026-12-30 ~23:00, the operator: "a traffic choice multi_flow with three settings: flowsInSite (default 2), flowsCrossSite (default 2),
# crossSiteReceivers (default 8; 8, 4, 2 or 1). Harness part as for fan_in: the old briefs cannot pick it and their texts stay byte for byte"):
# its three settings belong to a brief that allows multi_flow only. A brief that does not allows none of them (check), so that it, its texts and its
# simulations' settings stay as they were; the set-up form (/api/rdma) does not list them. crossSiteReceivers is a choice, its values written as
# text ("8"): a choice reaches the answer form as text (loop.py: a knob's choices are a string enum)
MULTI_FLOW_TRAFFIC = ("multi_flow",)
MULTI_FLOW_ONLY = ("flowsInSite", "flowsCrossSite", "crossSiteReceivers")
CHOICE_SAYS = {"routing": ROUTING_SAYS, "pfc": PFC_SAYS}
LATER = ("shortSlackUs", "feedbackRouting", "lossRecovery", "senderTimerMs", "lossThresholdMs", "repeatMs", "holdSender", "pfc", "ownNotice", "lossThresholdEcmpMs")   # settings added after the
# first briefs of this kind (2026-12-01, 2026-12-02, 2026-12-03): a brief that leaves one out has it fixed at its default, or at LATER_OLD's value
# (pfc's default, on, is how every earlier brief ran)
# fixes of the simulator (2026-12-02, plans/2026-12-02-simulator-fix-plan.md): a brief written before them runs as it did (these values);
# the form gives a new session the defaults (the fixes on) and says so
LATER_OLD = {"feedbackRouting": "hash", "lossRecovery": "as_received"}
# settings added later that a saved brief keeps as it ran, with no message: the form opens it unchanged (2026-12-03, the operator: "On for new
# briefs, saved briefs as before"; plans/2026-12-03-plan-c.md); unlike LATER_OLD, the form does not set them to the defaults for a new session
LATER_KEEP = {"ownNotice": "no", "lossThresholdEcmpMs": 0}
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
    "traffic": ("traffic", "choice", "traffic pattern", "", "; ".join(f"{c}: {t}" for c, t in TRAFFIC_SAYS.items()), "permutation", tuple(TRAFFIC_SAYS)),
    "trafficScope": ("traffic", "choice", "which pairs send", "", "any: any pair; cross_site: only pairs between sites; same_site: only pairs within a site", "any", ("any", "cross_site", "same_site")),
    "avoidSameLeaf": ("traffic", "choice", "never to a server under the same leaf", "", "yes: no flow stays inside one leaf switch", "yes", ("no", "yes")),
    "flowSizeMb": ("traffic", "number", "size of each flow (MB)", "RdmaHw AddQueuePair", "bytes each flow has to send; larger than a simulation can deliver keeps every flow busy to the end", 2000, (0.001, 3999)),
    "startSpreadUs": ("traffic", "number", "start spread (us)", "", "each flow starts at a random time between 0 and this (at most measureFromMs)", 10000, (0, 1000000)),
    "trafficSeed": ("traffic", "int", "seed of the traffic", "", "chooses who sends to whom (and the start times)", 1, (1, 1000000)),
    "flowsInSite": ("traffic", "int", "flows to the own site", "", "multi_flow: long flows each server sends to servers in its own site, never under its "
                    "own leaf (each server receives as many from its own site; drawn leaf to leaf from trafficSeed, trafficSeed + 1, ...)", 2, (0, 16)),
    "flowsCrossSite": ("traffic", "int", "flows to the other site", "", "multi_flow: long flows each server sends to servers in the other site (drawn "
                       "from trafficSeed, trafficSeed + 1, ...)", 2, (0, 16)),
    "crossSiteReceivers": ("traffic", "choice", "servers a site that take the cross-site flows", "", "multi_flow: 8: every server of the site; 4: the 4 servers "
                           "of leaf 0 (one site) and of leaf 2 (the other); 2: the two lowest servers of those leaves; 1: the lowest; each chosen server "
                           "receives the same number of cross-site flows", "8", ("8", "4", "2", "1")),
    # routing
    "routing": ("routing", "choice", "routing", "SwitchNode", "; ".join(f"{c}: {t}" for c, t in ROUTING_SAYS.items()), "adaptive", tuple(ROUTING_SAYS)),
    "feedbackRouting": ("routing", "choice", "routing of acknowledgements", "SwitchNode", "with adaptive or adaptive_short: data: each acknowledgement is routed as data is; hash: all acknowledgements of a flow take one route, chosen by a hash of the flow (the simulator before 2026-12-02); short: acknowledgements take only the shortest routes", "data", ("data", "hash", "short")),
    "shortSlackUs": ("routing", "number", "slack of adaptive_short (us)", "SwitchNode", "with adaptive_short: how much longer than the shortest path from a switch to the destination (one-way delay) a path may be and still be taken", 100, (0, 1000000)),
    # the network card
    "rtxMode": ("card", "choice", "resending after a gap", "RdmaHw RetransmitMode", "go_back_n: a gap at the receiver sends the sender back to the missing packet and everything after it is sent again; selective_repeat: only the missing packets are sent again", "go_back_n", ("go_back_n", "selective_repeat")),
    "reorderPkts": ("card", "int", "reorder buffer (packets)", "RdmaHw ReorderBufferPackets", "how many packets the receiving card may hold that arrived ahead of a missing one (0: none: any gap counts as a loss)", 0, (0, 1000000)),
    "rtoUs": ("card", "number", "receiver timeout (us)", "RdmaHw RtoNs", "with selective_repeat: after this long with nothing arriving, the receiver asks again for what is missing", 2000, (1, 1000000)),
    "nackIntervalUs": ("card", "number", "gap between two requests for the same packet (us)", "RdmaHw NACKGenerationInterval", "the least time between two requests to resend the same missing packet", 500, (1, 1000000)),
    "lossRecovery": ("card", "choice", "loss recovery", "RdmaHw LossFix", "as_received: the simulator's original loss recovery; ours (the simulator modified by us, 2026-12-02): a sender resend timer, a receiver that reports a gap once it is older than the loss threshold, stale reports ignored, a whole gap resent at once; with ours, senderTimerMs and repeatMs take the place of rtoUs and nackIntervalUs", "ours", ("as_received", "ours")),
    "senderTimerMs": ("card", "number", "sender resend timer (ms)", "RdmaHw SenderRtoNs", "with ours: when nothing has been confirmed for this long, the sender resends from its oldest unconfirmed packet (also the selective_repeat receiver's timeout); 67.1 ms is 4.096 us x 2^14", 67.1, (0.001, 100000)),
    "lossThresholdMs": ("card", "number", "loss threshold (ms)", "RdmaHw LossThresholdNs", "with ours: a gap at the receiver older than this is reported as a loss", 20, (0.001, 100000)),
    "lossThresholdEcmpMs": ("card", "number", "loss threshold under ecmp (ms)", "RdmaHw LossThresholdNs", "with ours and ecmp routing: a gap at the receiver older than this is reported as a loss (under ecmp a flow's packets keep one path, so a gap is a loss at once); 0: lossThresholdMs, as before 2026-12-03", 0.001, (0, 100000)),
    "repeatMs": ("card", "number", "repeat of a report (ms)", "RdmaHw NACKGenerationInterval", "with ours: the least time between two reports of the same gap", 20, (0.001, 100000)),
    "holdSender": ("card", "choice", "sender held to the receiver's buffer", "RdmaQueuePair", "with ours, selective_repeat and a reorder buffer above 0: yes: the sender never has more packets in flight than the receiver's reorder buffer holds", "yes", ("no", "yes")),
    "mtu": ("card", "int", "payload per packet (bytes)", "RdmaHw Mtu", "the data each packet carries", 1000, (256, 9000)),
    "ccMode": ("card", "choice", "congestion control", "RdmaHw CcMode", "how a sender sets its rate: dcqcn (marks on queues), dctcp (marks, a window), hpcc (precise load per hop), none (line rate), timely (delay)", "dcqcn", ("dcqcn", "dctcp", "hpcc", "none", "timely")),
    "ownNotice": ("card", "choice", "a notice for a marked packet that sends nothing back", "RdmaHw OwnNotice", "with dcqcn: yes: a marked packet the receiver holds in its reorder buffer, a duplicate, or one whose loss report is held back still sends the sender a congestion notice, as a packet of its own (at most one per 50 us a flow), as a real card does; no: a notice travels only on the acknowledgement a packet triggers (the simulator as received). dctcp, hpcc and timely take their feedback from acknowledgements either way", "yes", ("no", "yes")),
    "window": ("card", "choice", "sending window", "RdmaQueuePair m_win", "auto: a window of the path's bandwidth x round trip for dctcp and hpcc, none otherwise; bdp: always that window; off", "auto", ("auto", "bdp", "off")),
    # the switches
    "pfc": ("switch", "choice", "pause frames (PFC)", "QbbNetDevice QbbEnabled", "; ".join(f"{c}: {t}" for c, t in PFC_SAYS.items()), "on", tuple(PFC_SAYS)),
    "bufferMb": ("switch", "number", "buffer of each switch (MB)", "SwitchMmu buffer_size", "the packet memory of one switch, shared by its ports", 32, (1, 4000)),
    "headroom": ("switch", "choice", "headroom per port", "SwitchMmu headroom", "the room a port keeps for what still arrives after it says pause: fixed (headroomFixedKb on every port), per_cable (what its cable needs, any size), per_cable_capped (what it needs, at most headroomCapKb)", "per_cable_capped", ("fixed", "per_cable", "per_cable_capped")),
    "headroomCapKb": ("switch", "number", "most headroom per port (KB)", "SwitchMmu headroom", "with per_cable_capped: the most headroom one port gets", 2048, (1, 2000000)),
    "headroomFixedKb": ("switch", "number", "headroom per port when fixed (KB)", "SwitchMmu headroom", "with fixed: the headroom of every port", 512, (1, 2000000)),
    "pfcShift": ("switch", "int", "share of the free buffer a port may use before it pauses", "SwitchMmu pfc_a_shift", "a port says pause when its queue exceeds the free shared buffer divided by 2 to this power", 3, (0, 10)),
    "ecn": ("switch", "choice", "ECN marking", "SwitchNode EcnEnabled", "auto: on for dcqcn and dctcp; off; on", "auto", ("auto", "off", "on")),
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
    "clampTargetRate": ("dcqcn", "choice", "clamp the target rate", "RdmaHw ClampTargetRate", "dcqcn: whether a cut also lowers the rate it recovers towards", "no", ("no", "yes")),
    "rateOnFirstCnp": ("dcqcn", "number", "rate kept at the first mark", "RdmaHw RateOnFirstCnp", "dcqcn: the share of its rate a sender keeps at its first mark", 1.0, (0.01, 1)),
    # HPCC, in RdmaHw
    "targetUtil": ("hpcc", "number", "target load of a link", "RdmaHw TargetUtil", "hpcc: the share of a link's speed senders aim to fill", 0.95, (0.1, 1)),
    "miThresh": ("hpcc", "int", "steps before a larger increase", "RdmaHw MiThresh", "hpcc: additive steps before it increases faster", 5, (0, 100)),
    "fastReact": ("hpcc", "choice", "react to every acknowledgement", "RdmaHw FastReact", "hpcc: whether a sender reacts to every acknowledgement, not once a round trip", "yes", ("no", "yes")),
    "multiRate": ("hpcc", "choice", "a rate per hop", "RdmaHw MultiRate", "hpcc: whether a sender keeps a rate for each hop", "yes", ("no", "yes")),
    "sampleFeedback": ("hpcc", "choice", "react only to some feedback", "RdmaHw SampleFeedback", "hpcc: whether it reacts only once a round trip or when a queue is not empty", "no", ("no", "yes")),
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
           **{k: "question" for k in ("hostsPerLeaf", "traffic", "trafficScope", "avoidSameLeaf", "flowSizeMb", "startSpreadUs", "flowsInSite", "flowsCrossSite")},
           **{k: "measurement" for k in ("simTimeMs", "measureFromMs", "seed", "trafficSeed")}}
# the fixed settings a session with --change-fixed on may change, each with a reason (2026-12-11, plans/2026-12-11-change-fixed-settings-plan.md,
# section 8, the operator: the 28 whose safe range has no question mark, reorderPkts and simTimeMs; trafficScope and the network's shape stay closed).
# name -> None for a choice (all its choices), else (lowest, highest): a number, or the name of a bound worked out from the simulation's own values
# (SAFE_BOUND). One table: the check (fixed_ok), the researcher's request (safe_text) and the page (/api/rdma's "safe") read it.
SAFE = {"traffic": None, "avoidSameLeaf": None, "startSpreadUs": (0, "measureFromMs x 1000"), "trafficSeed": (1, 1000000), "feedbackRouting": None,
        "rtxMode": None, "reorderPkts": (0, 262144), "lossRecovery": None, "holdSender": None, "ownNotice": None, "window": None, "pfc": None, "headroom": None,
        "ecn": None, "kminKb": (5, "kmaxKb"), "kmaxKb": ("kminKb", "bufferMb x 1024"), "pmax": (0, 1), "minRateMbps": (1, "min(hostGbps, fabricGbps) x 1000"),
        "ewmaGain": (0.0039, 0.5), "clampTargetRate": None, "rateOnFirstCnp": (0.01, 1), "targetUtil": (0.5, 1), "fastReact": None, "multiRate": None,
        "sampleFeedback": None, "simTimeMs": (100, 1000), "measureFromMs": (10, "simTimeMs - 100"), "seed": (1, 1000000)}
SAFE_BOUND = {"measureFromMs x 1000": lambda v: v["measureFromMs"] * 1000, "kmaxKb": lambda v: v["kmaxKb"], "kminKb": lambda v: v["kminKb"],
              "bufferMb x 1024": lambda v: v["bufferMb"] * 1024, "min(hostGbps, fabricGbps) x 1000": lambda v: min(v["hostGbps"], v["fabricGbps"]) * 1000,
              "simTimeMs - 100": lambda v: v["simTimeMs"] - 100}
# flows per server (the operator, 2027-01-01 ~23:35, and ~23:38: "Range 1 to 8"): with loop.py --flows-per-server on, in a task whose traffic is
# multi_flow, they join SAFE at the session's start (loop.py main); off (the default), SAFE is as before. Never 0: the program writes 0 for the
# fraction of a kind of flow that has none (longcable.cc frac()), which reads as a collapse (flow_kinds, finding c of 2026-12-03)
FLOWS_SAFE = {"flowsInSite": (1, 8), "flowsCrossSite": (1, 8)}
WHY_MOST = 300   # characters of the reason of one change


def num_text(x):
    """A number as the texts of the mode write it: a whole number in full (1000000, not 1e+06), another as %g."""
    return str(int(x)) if float(x).is_integer() else f"{x:g}"


def traffic_choices(b):
    """The traffic choices a brief's researcher may read about and choose (2026-12-30): the brief's own list traffic_choices; without one, a
    traffic knob's choices; without that, TRAFFIC_OLD, so that a session of a brief written before fan_in reads and may pick what it could before.
    In the order of the program's choices (alphabetical)."""
    b = b if isinstance(b, dict) else {}
    kn = (b.get("knobs") or {}).get("traffic")
    own = b["traffic_choices"] if isinstance(b.get("traffic_choices"), list) else kn["choices"] if isinstance(kn, dict) and isinstance(kn.get("choices"), list) else TRAFFIC_OLD
    return tuple(c for c in SETTINGS["traffic"][6] if c in own)


def says(name, b=None):
    """What setting name is, in the words the agents read: its line in SETTINGS; for traffic only the lines of the choices brief b allows
    (traffic_choices), so that a brief written before fan_in reads the very line it read before."""
    if name == "traffic":
        return "; ".join(f"{c}: {TRAFFIC_SAYS[c]}" for c in traffic_choices(b))
    return SETTINGS[name][4]


def safe_text(name, b=None):
    """The allowed values of an opened fixed setting, in the words the researcher and the page read (traffic: those brief b allows)."""
    rule = SAFE[name]
    if rule is None:
        c = list(traffic_choices(b) if name == "traffic" else SETTINGS[name][6])
        return c[0] if len(c) == 1 else ", ".join(c[:-1]) + " or " + c[-1]
    lo, hi = rule
    return (num_text(lo) if not isinstance(lo, str) else lo) + " to " + (num_text(hi) if not isinstance(hi, str) else hi) + (", a whole number" if kind(name) == "int" else "") + (
        " (with this simulation's own values)" if isinstance(lo, str) or isinstance(hi, str) else "")


def fixed_ok(items, base, open_, b=None):
    """A design's changes of fixed settings (the mode --change-fixed on), checked: (accepted, refusals). items: [{setting, value, why}]; base: every
    setting of the simulation without them (the brief's fixed values, the knobs at the design's values); open_: the names this session may change.
    A value outside its allowed values is refused with them, never moved into them. A number written as text is read as a number, a whole number of
    a whole-number setting as int; a change to the value the simulation has anyway is no change and is left out. The bounds of a range are worked out
    from the simulation's own values, its other changes included. b: the brief (traffic takes only the choices it allows, traffic_choices)."""
    if not isinstance(items, list):
        return [], ["fixed must be a list of changes, each with setting, value and why"]
    bad, got, seen = [], [], set()
    for x in items:
        if not isinstance(x, dict) or not {"setting", "value", "why"} <= set(x):
            bad.append("each change in fixed states setting, value and why")
            continue
        k, val, why = x["setting"], x["value"], x["why"]
        if k not in open_:
            bad.append(f"{k!r} is not one of the fixed settings this session may change (they are listed under FIXED SETTINGS YOU MAY CHANGE); a knob is set in params")
            continue
        if k in seen:
            bad.append(f"{k} is changed twice in one simulation")
            continue
        seen.add(k)
        if not isinstance(why, str) or not why.strip() or len(why.strip()) > WHY_MOST:
            bad.append(f"{k}: a change needs why, one sentence (at most {WHY_MOST} characters): your reason for leaving the brief's value")
            continue
        if SAFE[k] is None:
            if val not in (traffic_choices(b) if k == "traffic" else SETTINGS[k][6]):
                bad.append(f"{k}={val!r} is not one of its allowed values: {safe_text(k, b)}")
                continue
        else:
            try:
                num = float(val) if isinstance(val, str) and val.strip() else val
            except ValueError:
                num = None
            if type(num) not in (int, float) or num != num:
                bad.append(f"{k}={val!r} is not a number; allowed: {safe_text(k)}")
                continue
            if kind(k) == "int":
                if num != int(num):
                    bad.append(f"{k}={val!r} is not a whole number; allowed: {safe_text(k)}")
                    continue
                num = int(num)
            val = num
        got.append({"setting": k, "value": val, "why": " ".join(why.split())})
    v, out = {**base, **{x["setting"]: x["value"] for x in got}}, set()
    for x in got:
        if SAFE[x["setting"]] is None:
            continue
        try:
            lo, hi = (SAFE_BOUND[b](v) if isinstance(b, str) else b for b in SAFE[x["setting"]])
        except (KeyError, TypeError):
            bad.append(f"{x['setting']}: its allowed values cannot be worked out for this simulation ({safe_text(x['setting'])})")
            out.add(x["setting"])
            continue
        if not lo <= x["value"] <= hi:
            bad.append(f"{x['setting']}={num_text(x['value'])} is outside its allowed values: {safe_text(x['setting'])}" + (f", here {num_text(lo)} to {num_text(hi)}" if any(isinstance(b, str) for b in SAFE[x["setting"]]) else "")
                       + "; it is not moved into them")
            out.add(x["setting"])
    same = lambda a, b: (float(a) == float(b)) if type(a) in (int, float) and type(b) in (int, float) else a == b
    return [x for x in got if x["setting"] not in out and not same(x["value"], base.get(x["setting"]))], bad


def combo_problems(v):
    """Settings the program takes but that do not fit together once fixed settings may change (the mode --change-fixed on; the plan's 2.A.6): marking
    starts below where it is certain, is certain within the switch's buffer, and the lowest rate is below the slower link's speed."""
    bad = []
    try:
        if v['kminKb'] > v['kmaxKb']:
            bad.append(f"kminKb ({num_text(v['kminKb'])} KB) must not exceed kmaxKb ({num_text(v['kmaxKb'])} KB)")
        if v['kmaxKb'] > v['bufferMb'] * 1024:
            bad.append(f"kmaxKb ({num_text(v['kmaxKb'])} KB) must not exceed the switch's buffer, bufferMb x 1024 ({num_text(v['bufferMb'] * 1024)} KB)")
        if v['minRateMbps'] > min(v['hostGbps'], v['fabricGbps']) * 1000:
            bad.append(f"minRateMbps ({num_text(v['minRateMbps'])}) must not exceed the slower link's speed ({num_text(min(v['hostGbps'], v['fabricGbps']) * 1000)} Mb/s)")
    except (KeyError, TypeError):
        pass
    return bad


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


# the probe (2026-12-03, plans/2026-12-03-self-incast-plan.md, steps 2 and 3): the program's --probe, a finer record that only listens
# (probe.csv, probe.json); the harness runs a simulation again with it and keeps it only if metrics.json and series.csv come out the same.
# Named by place and by what is counted, never by a cause (question 10).
PROBE_EVERY = 1e-5   # seconds between two rows when none is asked for: 10 us
PROBE_MIN = 1e-5     # the finest step the harness runs (300 ms at 10 us: 30,000 rows, about 9 MB)
PROBE_KINDS = {"down_long": "a spine's port to a leaf over a long cable", "down_short": "a spine's port to a leaf over a short cable",
               "to_server": "a leaf's port to one of its servers", "up_long": "a leaf's port to a spine over a long cable",
               "up_short": "a leaf's port to a spine over a short cable"}
PROBE_COLUMNS = {"<kind>_qmax_kb": "the most data bytes queued in any port of that kind during the step, in KB",
                 "<kind>_qmean_kb": "the data bytes queued in a port of that kind, averaged over the step and over those ports, in KB",
                 "<kind>_marked": "the share of the data packets that left ports of that kind during the step and were marked there (ECN); 0 when none left",
                 "<kind>_paused": "the share of the step those ports were told to pause (PFC), averaged over them (none for to_server: a server sends no pause)",
                 "leaf<j>_up_short_gbps": "the data leaf j put on its uplinks over short cables during the step, in Gb/s",
                 "leaf<j>_up_long_gbps": "the same over long cables",
                 "leaf<j>_up_spine<k>_gbps": "the data leaf j put on its uplink to spine k during the step, in Gb/s (one column for each of its uplinks)",
                 "leaf<j>_in_short_gbps": "the data that arrived at leaf j from the spines over short cables for its servers during the step, in Gb/s",
                 "leaf<j>_in_long_gbps": "the same over long cables",
                 "server<i>_marked": "the data packets server i sent that reached their receiver marked, during the step",
                 "server<i>_notices": "the acknowledgements carrying a congestion notice that server i received during the step",
                 "server<i>_in_gbps": "the data that arrived at the port of server i's leaf to server i during the step, in Gb/s"}
PROBE_ASK = ("A finer record (for each kind of switch port its data queue, marks and pauses; for each leaf its data on each uplink, and up and in by kind of cable; "
             "for each server its marked packets, the congestion notices it received and the data arriving at its leaf's port to it) is made by probe(run_id): ask for it first")


def probe_columns(b):
    """The columns of the probe's record (probe.csv) for a simulation of this brief, in the program's order: each kind of switch port (all five,
    0 where the network has none), each leaf (its four sums, then each of its uplinks, spine 0 first), each server (servers 0 to leaves x
    hostsPerLeaf - 1, at the most the AI may choose)."""
    v, kn = values(b), b.get("knobs") or {}
    leaves = v.get("leaves") or 0
    per = kn["hostsPerLeaf"]["max"] if isinstance(kn.get("hostsPerLeaf"), dict) and "max" in kn["hostsPerLeaf"] else v.get("hostsPerLeaf") or 0
    cols = [f"{k}_{m}" for k in ("to_server", "up_short", "up_long", "down_short", "down_long") for m in ("qmax_kb", "qmean_kb", "marked", "paused") if k != "to_server" or m != "paused"]
    # each leaf's uplinks one by one, after its four sums (2026-12-04, the operator: "add each leaf's rate per uplink, not only the sums by kind")
    cols += [f"leaf{j}_{m}" for j in range(leaves) for m in ("up_short_gbps", "up_long_gbps", "in_short_gbps", "in_long_gbps") + tuple(f"up_spine{k}_gbps" for k in range(v.get("spines") or 0))]
    cols += [f"server{i}_{m}" for i in range(leaves * per) for m in ("marked", "notices", "in_gbps")]
    import records   # A + B (--records on, 2026-12-13): each switch port's own columns after all the others (the program's --probePorts)
    return cols + (records.port_columns(b) if records.ON["on"] else [])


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


def flow_kinds(b):
    """The kinds of flow a simulation of this brief can have: "local" (within a site), "cross" (between sites). One site: only local; two
    or more: as trafficScope allows, fixed or at any of the choices the AI has (2026-12-03, Claude chat's finding c: the program writes 0 for
    a kind of flow that has none, which reads as a collapse)."""
    if not sites(b):
        return {"local"}
    kn = (b.get("knobs") or {}).get("trafficScope")
    can = set(kn["choices"]) if isinstance(kn, dict) and isinstance(kn.get("choices"), list) else {values(b).get("trafficScope") or "any"}
    return {k for k, scopes in (("local", {"any", "same_site"}), ("cross", {"any", "cross_site"})) if can & scopes}


def outputs(b, also=()):
    """The measures of a simulation, each with what it is ({name: meaning}); the ones of a kind of flow only where the brief can have such flows
    (flow_kinds), the ones of long cables only where the brief has them. also: fixed settings a simulation may change (--change-fixed on), counted
    as knobs (of them only pfc changes which measures exist)."""
    w = "over the measured part of the simulation (from measureFromMs to the end)"
    out = {"goodput_gbps": f"data delivered in order to the receiving servers, all flows together, in Gb/s, {w}",
           "ideal_gbps": ("the most the servers' links could deliver to these flows (each server's link shared fairly between its flows), in Gb/s, with the "
                          "bytes of each data packet's headers taken out (the acknowledgements that share the same links are not): what the fractions are of"),
           "goodput_frac": "goodput_gbps divided by ideal_gbps"}
    kinds = flow_kinds(b)
    if kinds == {"local", "cross"}:   # with flows of one kind only, its fraction would be goodput_frac again
        out["local_frac"] = "the same fraction for the flows within one site"
        out["cross_site_frac"] = "the same fraction for the flows between sites"
    out["slowest_flow_frac"] = "the lowest fraction any one flow got of its own fair share"
    out["drops"] = f"packets the switches dropped because no buffer was left, {w}"
    out["resent_frac"] = f"the share of the data packets the servers sent {w} that were sent again (resent)"
    # pause frames switched off (2026-12-03): no pause to measure where none can be sent; a brief that leaves pfc to the AI keeps them all
    pfc = None if "pfc" in (b.get("knobs") or {}) or "pfc" in also else values(b).get("pfc", "on")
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
    if "local" in kinds:
        who = ("over all flows (all are within one site)" if not sites(b) else "over all flows (all are within a site)" if kinds == {"local"}
               else "over the flows within a site")
        out["max_gap_local_pkts"] = gap.format(who=who, w=w)
    if "cross" in kinds:
        out["max_gap_cross_pkts"] = gap.format(who="over all flows (all are between sites)" if kinds == {"cross"} else "over the flows between sites", w=w)
    return out


def record_columns(b):
    """The columns of a simulation's record over time (series.csv), and of its finer record (the probe's, probe.csv)."""
    cols = [c for c in COLUMNS if (c not in ("local_gbps", "cross_site_gbps") or sites(b)) and (c != "paused_long" or has_long(b))]
    return cols, probe_columns(b)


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
    if v.get("traffic") in FAN_IN_TRAFFIC:
        bad += fan_in_problems(v, v["traffic"])
    if v.get("traffic") in MULTI_FLOW_TRAFFIC:
        bad += multi_flow_problems(v)
    if all(type(v.get(k)) in (int, float) for k in ("startSpreadUs", "measureFromMs")) and v["startSpreadUs"] > v["measureFromMs"] * 1000:
        bad.append(f"startSpreadUs ({v['startSpreadUs']} us) must not exceed measureFromMs ({v['measureFromMs']} ms): every flow has started before the measured part")
    if not bad:
        bad += headroom_problems(v)
    return bad


def fan_in_problems(v, value):
    """The program's own rule for a fan-in choice (longcable.cc GenerateTraffic, 2026-12-30): its flows are a fixed list for the built-in fat tree
    of 4 leaves with 4 servers each, and it takes trafficScope any only."""
    bad = []
    if (v.get("leaves"), v.get("hostsPerLeaf")) != (4, 4):
        bad.append(f"traffic {value} is a fixed list of flows for a network of 4 leaves with 4 servers each (this one: {v.get('leaves')} leaves with {v.get('hostsPerLeaf')} servers each)")
    if v.get("trafficScope") != "any":
        bad.append(f"traffic {value} takes trafficScope any only: its fan-in flows are a fixed list")
    return bad


def multi_flow_problems(v):
    """The program's own rules for multi_flow (longcable.cc GenerateMultiFlow, 2026-12-30): the built-in fat tree of 4 leaves with 4 servers each,
    leaves 0 and 1 in one site and 2 and 3 in the other, trafficScope any, avoidSameLeaf yes, crossSiteReceivers 8, 4, 2 or 1, and at least one
    flow a server."""
    bad = []
    if (v.get("leaves"), v.get("hostsPerLeaf")) != (4, 4):
        bad.append(f"traffic multi_flow is drawn for a network of 4 leaves with 4 servers each (this one: {v.get('leaves')} leaves with {v.get('hostsPerLeaf')} servers each)")
    ls = str(v.get("leafSites") or "")
    if len(ls) != 4 or ls[0] != ls[1] or ls[2] != ls[3] or ls[0] == ls[2]:
        bad.append(f"traffic multi_flow needs leaves 0 and 1 in one site and leaves 2 and 3 in the other (leafSites {ls!r})")
    if v.get("trafficScope", "any") != "any":
        bad.append("traffic multi_flow takes trafficScope any only: it draws its own in-site and cross-site flows")
    if v.get("avoidSameLeaf", "yes") != "yes":
        bad.append("traffic multi_flow takes avoidSameLeaf yes only: no flow stays under its own leaf")
    n_in, n_x = v.get("flowsInSite", SETTINGS["flowsInSite"][5]), v.get("flowsCrossSite", SETTINGS["flowsCrossSite"][5])
    if type(n_in) is int and type(n_x) is int and n_in + n_x < 1:
        bad.append("traffic multi_flow needs flowsInSite or flowsCrossSite above 0")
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


def task_problems(task, goal, outs):
    """What makes a task written by hand disagree with its brief (2026-12-03: the RDMA form has a box for it; on 2026-11-17 a typed task had
    contradicted its brief, session s031). With a given aim the task names the aim's measure and its direction (largest, highest or most for
    max; smallest, lowest or least for min); every measure it names is one of this brief's outputs. Whatever else it says, the operator checks."""
    words = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", task))
    low, bad = {w.lower() for w in words}, []
    t = goal.get("target") if goal.get("kind") == "given" and isinstance(goal.get("target"), dict) else None
    if t:
        if t.get("measure") not in words:
            bad.append(f"the task must name the aim's measure, {t.get('measure')}")
        if not low & ({"largest", "highest", "most"} if t.get("direction") == "max" else {"smallest", "lowest", "least"}):
            bad.append(f"the task must ask for the {'largest' if t.get('direction') == 'max' else 'smallest'} {t.get('measure')}, as the aim does")
    every = set(outputs({"system": {"leafSites": "AB", "sameSiteKm": 1, "crossSiteKm": 1000, "fiberUsPerKm": 5}}))   # every measure there is
    other = sorted(w for w in words if w in every and w not in outs)
    if other:
        bad.append(f"the task names {', '.join(other)}, which this brief does not measure")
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
    system = {**{k: {**LATER_OLD, **LATER_KEEP}.get(k, SETTINGS[k][5]) for k in LATER if k not in knobs and k not in system}, **system}   # a brief written before a setting existed: as it ran
    b = {**b, "system": system}
    multi = "multi_flow" in traffic_choices(b)   # its three settings: only in a brief that allows multi_flow (2026-12-30), given or at their defaults
    bad += [f"'{k}' is a setting of traffic multi_flow, which this brief does not allow (traffic_choices)" for k in MULTI_FLOW_ONLY if not multi and (k in knobs or k in system)]
    if multi:
        system = {**{k: SETTINGS[k][5] for k in MULTI_FLOW_ONLY if k not in knobs and k not in system}, **system}
        b = {**b, "system": system}
    bad += [f"'{k}' is missing: give it a fixed value (system) or make it a knob" for k in SETTINGS if k not in knobs and k not in system and (multi or k not in MULTI_FLOW_ONLY)]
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
    tc = b.get("traffic_choices")
    if tc is not None and not (isinstance(tc, list) and tc and all(isinstance(c, str) and c in SETTINGS["traffic"][6] for c in tc) and len(set(tc)) == len(tc)):
        bad.append(f"traffic_choices must be a list of different traffic choices ({', '.join(SETTINGS['traffic'][6])}), at least one: the ones this brief's researcher may choose")
    elif not bad:
        allowed = traffic_choices(b)
        if "traffic" in system and system["traffic"] not in allowed:
            bad.append(f"fixed setting 'traffic': {system['traffic']!r} is not one of the traffic choices this brief allows ({', '.join(allowed)}): "
                       + ("a brief without traffic_choices allows only the choices there were before 2026-12-30; list it in traffic_choices" if tc is None else "add it to traffic_choices"))
        if isinstance(knobs.get("traffic"), dict) and tc is not None and not set(knobs["traffic"]["choices"]) <= set(tc):
            bad.append("knob 'traffic': its choices must be among traffic_choices")
        fan = [c for c in allowed if c in FAN_IN_TRAFFIC]
        if fan:
            bad += [f"knob '{k}' cannot be a knob in a brief that allows traffic {fan[0]}: its flows are a fixed list for 4 leaves of 4 servers, trafficScope any"
                    for k in ("hostsPerLeaf", "trafficScope") if k in knobs]
            bad += [x for x in fan_in_problems(values(b), fan[0]) if x not in bad]
        if multi:
            bad += [f"knob '{k}' cannot be a knob in a brief that allows traffic multi_flow: its flows are drawn for 4 leaves of 4 servers in two sites, "
                    "trafficScope any, avoidSameLeaf yes" for k in ("hostsPerLeaf", "trafficScope", "avoidSameLeaf") if k in knobs]
            bad += [x for x in multi_flow_problems({**values(b), "traffic": "multi_flow"}) if x not in bad]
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
    if isinstance(b.get("task"), str) and b["task"].strip() and outs:   # a task of the brief's own must agree with it
        bad += task_problems(b["task"], goal, outs)
    bad += [f"limits.{k} must be a whole number of at least 1" for k in ("simulations", "simulations_per_experiment") if type(limits.get(k)) is not int or limits[k] < 1]
    used = set(re.findall(r"\{(\w+)\}", b["description"])) if isinstance(b.get("description"), str) else set()
    bad += [f"the description uses {{{k}}}, which is not one of the brief's settings" for k in sorted(used - set(system) - set(knobs))]
    if bad:
        raise ValueError(f"brief {brief_id}: " + "; ".join(bad))
    fill = lambda m: str(system[m.group(1)]) if m.group(1) in system else f"the knob {m.group(1)}"
    return {**b, "task": b["task"] if b.get("task") is not None else task_text(b), "description": re.sub(r"\{(\w+)\}", fill, b["description"])}


def tools_told(tools):
    """The manifest's lines about the tools, as they are true for this system: its record has a row every millisecond or so, the measured part
    is set by measureFromMs, its probe is its program's (2026-12-03), and it has no packet trace."""
    t = dict(tools)
    t["series"] = ("series(run_id, every_n, probe, t_from, t_to, columns): the simulation's record over time, a row every series step (1 ms, or longer for a simulation over 500 ms), "
                   "times in seconds of the simulation; at most 100 rows (every every_n-th, or further apart when there are more). probe=true: the probe's record instead (see probe). "
                   "t_from, t_to: only the rows after t_from, up to t_to (a row at time t stands for the step that ends at t). columns: only these columns (a list of names, or names "
                   "separated by commas), t first; an answer is cut at 6,000 characters. The series' columns: " + "; ".join(f"{c}: {m}" for c, m in COLUMNS.items()))
    if "measure" in t:
        t["measure"] = re.sub(r"from 2 s to the end", "from measureFromMs to the end", str(t["measure"]))
    if "probe" in t:
        t["probe"] = ("probe(run_id, every): a finer look at a simulation you already ran. The harness runs the same simulation again (same settings, same seeds) with a probe "
                      "that only listens, and keeps its record only if the measures and the series come out byte for byte those of the first run: no result can change by "
                      f"it, and it costs no simulation (it takes as long as one). A row every `every` seconds (left out: {PROBE_EVERY:g}; at least {PROBE_MIN:g}), each over "
                      "the step that ends at its time t. The kinds of switch port: " + "; ".join(f"{k}: {m}" for k, m in PROBE_KINDS.items()) + ". Its columns: "
                      + "; ".join(f"{c}: {m}" for c, m in PROBE_COLUMNS.items()) + ". A kind of port the network does not have has 0 in its columns. It answers with "
                      "the columns it recorded and the same measures over the measured part; read the record with measure (of: any of its columns) or "
                      "series(run_id, every_n, probe=true, t_from, t_to, columns)")
    if "grep_trace" in t:
        t["grep_trace"] = "grep_trace: not available for this system (its simulator writes no packet trace)"
    import records
    if records.ON["on"]:   # A + B (2026-12-13, plans/2026-12-12-measurement-design.md): the records every run writes, and each switch port's own columns
        t = records_told(t)
    return t


def records_told(t):
    """The tools' lines with --records on: series and measure read the records flow_rate, flows and ports; measure also over the flows or the
    ports, with a filter; the probe has each switch port's own columns and answers from a record kept at the step asked or a finer one."""
    import records
    t = dict(t)
    if "series" in t:
        t["series"] = (t["series"].replace("series(run_id, every_n, probe, t_from, t_to, columns)", "series(run_id, every_n, probe, t_from, t_to, columns, record, where)")
                       + ". record: series (left out), probe (as probe=true), flow_rate, flows or ports; where: with flows or ports, only the items a filter keeps (as in measure). "
                       "THE RECORDS every simulation writes, beside the series: flow_rate (a row at the series' times): " + records.FLOW_RATE_MEANING
                       + ". flows (a row per flow): " + "; ".join(f"{c}: {m}" for c, m in records.FLOWS_COLUMNS.items())
                       + ". ports (a row per link end): " + "; ".join(f"{c}: {m}" for c, m in records.PORTS_COLUMNS.items()))
    if "measure" in t:
        t["measure"] = (t["measure"].replace("measure(run_id, of, stat, t_from, t_to, level)", "measure(run_id, of, stat, t_from, t_to, level, over, where)")
                        + ". over: time (left out), flows or ports. Over the time, of may combine columns of the series, flow_rate and the probe where their rows have the "
                        "same times (the probe at the series' step). Over flows or ports: one statistic over the items, of a column of that record or arithmetic over its "
                        "columns (stat: " + ", ".join(records.ITEM_STATS) + "; min and max also say which item; t_from, t_to and level do not apply); where: a filter on "
                        "the items, key=value[,value...] parts joined by ; (flows: class, leaf, server; ports: kind, leaf, spine, server), for example kind=up_long or "
                        "class=cross_site; leaf=L2")
    if "probe" in t:
        t["probe"] = (t["probe"] + ". Each switch port's own columns too: " + records.PORT_COLUMNS_SAY + ". A record this simulation keeps at the step asked or a finer one "
                      "answers without running again; the answer names its own step")
    return t
