# Next improvements for the RDMA brief `long-cable`, after session s069 (for review)

Written 2026-11-30 for review before anything is built. Nothing in this file is implemented yet.

## 1. Context, for a reviewer who has not followed this

**The lab's question (the professor's).** A lossless two-level fat tree with adaptive routing, whose leaf-spine cables on the
same spine switch are of very different lengths (1 km and 1000 km), loses a lot of bandwidth in experiments. Why, and how to fix
it? First step: reproduce it.

**What exists (since v2.7, 2026-11-30).** The harness has a third kind of system next to the two-host system and the network
builder: an RDMA data-center network, simulated by Jakob's ns-3.43 fork (ns3-rdma-ooo: `RdmaHw`, `QbbNetDevice`, `SwitchNode`,
`SwitchMmu`, descended from HPCC and SimAI). Jakob's code is **not** in this repository, and neither is our setup program
`scratch/longcable/longcable.cc`, which lives in his tree. In this repository:

- `harness/rdma.py`: the program's settings (one list: group, kind, label, ns-3 object, meaning, default, allowed values), the
  brief check, the measures, the record over time, the command line;
- `harness/tools.py`: the branches for a brief with `"program": "rdma"`;
- `viewer/brief_rdma.js`: the set-up form (the third card on New session);
- `briefs/long-cable.json`: the brief of the lab's problem;
- `HARNESS_SPEC.md` section 6.6;
- `sessions/s069/`: the first real session on it (ledger, report, every simulation's `metrics.json`, `series.csv`, `summary.json`).

**The brief `long-cable`.** Two sites, A and B. 4 spine switches (2 per site), 4 leaf switches (2 per site), 4 servers per leaf
(16 servers), every link 25 Gb/s. Every leaf has one cable to every spine: 1 km to a spine of its own site, 1000 km to a spine of
the other site (5 us per km: 5 ms one way). Traffic: a permutation, each server sends one long flow to one other server (never under
its own leaf). Simulated 100 ms; the measures count from 40 ms to the end. Measures include `goodput_frac` (delivered in order /
the servers' fair share), `local_frac` (flows within a site), `cross_site_frac` (flows between sites), `resent_frac`, `drops`,
PFC pause shares by cable kind, `max_reorder_pkts`.

The AI may change six settings: `routing` (ecmp | adaptive), `rtxMode` (go_back_n | selective_repeat), `reorderPkts` (receiver
reorder buffer, 0 to 8192 packets), `ccMode` (dcqcn | hpcc | timely | dctcp), `bufferMb` (switch buffer, 8 to 128), `headroomCapKb`
(PFC headroom per port, 256 to 16384). Aim: the largest `goodput_frac`.

**What "adaptive" means here.** Our fat-tree adaptive routing in `SwitchNode`: for each packet, among the next hops on the
fewest-hop routes to the destination, the uplink with the fewest bytes queued (random tie-break). Cable length is not considered.
"ecmp": one uplink per flow (a hash of the flow).

## 2. What s069 found

Session s069 (the operator's, arm "supervised"): researcher = the local Qwen model (Qwen3.8-Flash-Next-FP8) on the lab server;
supervisor = DeepSeek V4 Flash on OpenRouter. 58 minutes, 8 turns, 12 simulations (7 more reused). Key results:

| settings (others at the brief's defaults) | goodput_frac | within a site | between sites | resent_frac |
|---|---|---|---|---|
| defaults: adaptive, go_back_n, no reorder buffer | 0.005 | 0.002 | 0.008 | ~1.00 |
| ecmp | 0.283 | 0.298 | 0.269 | 0.026 (2,541 drops) |
| adaptive, reorder buffer 8192 | 0.411 | 0.147 | 0.674 | 0.419 |
| the same with 128 MB switch buffers (**the report's recommendation**) | **0.455** | 0.159 | 0.752 | 0.398 |
| selective_repeat, reorder buffer 8192 | 0.395 | **0.0004** | 0.789 | 0.0006 |
| ecmp, reorder 8192, 128 MB | 0.335 | 0.358 | 0.311 | 0.070 (6,476 drops) |

Ruled out by its tests: hpcc, timely and dctcp all lower than dcqcn; PFC headroom 16384 KB gives exactly the same result as 2048 KB
(no pause in those runs); a 128 MB buffer gives less than +0.05. Its report: the recommendation above; the limit it names is the
starvation of flows within a site and the remaining resends; finding F4 (flows within a site almost starve under selective_repeat)
is left unexplained.

## 3. Our reading of the data (to be checked)

- A flow **within a site** (A to A) has four routes of equal hop count: two through site A's spines (about 2 km) and two through
  site B's spines (1000 km up and 1000 km down: about 10 ms longer one way). Adaptive routing spreads the flow's packets over all
  four by queue length, so its packets arrive about 10 ms apart. At 25 Gb/s, 10 ms is about 31,000 packets of 1000 bytes; a run
  at 100 Gb/s outside the harness saw gaps of 124,000 packets. That is far beyond the 8192-packet reorder buffer, so the receiver
  asks for the missing packets, go-back-N resends from the gap: resent_frac 0.4, within-site goodput 0.16.
- A flow **between sites** has exactly one long cable on every route (up long and down short, or the reverse), so all four
  routes are equally long: little reordering, cross_site_frac 0.75.
- In the best runs there is **no PFC pause and no drop**: with these settings the loss comes from reordering, not from lossless
  back-pressure or headroom. Caveat: only 60 ms are measured, a few round trips of the long paths.
- Not explained: why selective_repeat starves the flows within a site almost completely (0.0004). A guess: once a gap exceeds
  the buffer, the receiver only asks again after its timeout (2 ms) and in-order delivery stalls; unverified.

## 4. Proposed improvements

### 4.1 A routing choice that keeps packets on (nearly) the shortest routes

- **What.** A third value of `routing`: `adaptive_short`. Per packet, the least-queued uplink **among the next hops whose route
  to the destination is at most a slack longer than the shortest one** (a new setting, e.g. `shortSlackUs`, default 100 us).
  A flow within a site then uses only its own site's two spines; a flow between sites keeps all four routes (they are equally
  long).
- **Why.** None of the six settings changes which routes a packet may take, so the most likely fix cannot even be tried. Today
  the AI can only choose between "spread everything everywhere" (adaptive) and "one route per flow" (ecmp, with hotspots: drops).
- **How.** The setup program already computes, per destination, the shortest and longest delay from every node (used for the
  round-trip and window maths). For each switch and destination it would compute, for each next hop, cable delay + the next hop's
  shortest delay to the destination, and install the next hops within the slack as a second table in `SwitchNode`; the new
  routing mode picks the least-queued uplink in that table. `rdma.py` gets the new choice and `shortSlackUs`; the form follows
  from `rdma.py`.
- **Expected.** Within-site goodput rises sharply (the detour is gone). **Risk / trade-off:** same-site traffic now has 2 uplinks
  instead of 4, so more queueing and possibly PFC on the local spines. That trade-off is what the AI should find.
- **Check.** One run of `adaptive_short` against `adaptive` at the report's recommendation; the existing scripted check of the
  RDMA kind (`test_rdma.py`) still passes.

### 4.2 Measure the true size of the gaps

- **What.** New measures `max_gap_local_pkts` and `max_gap_cross_pkts`: the largest gap (in packets) a receiving card saw
  between the packet it expected and the one that arrived, **even beyond its reorder buffer**, for flows within a site and
  between sites. `max_reorder_pkts` stays as it is.
- **Why.** `max_reorder_pkts` is capped by the buffer: it read 8192 in every reorder run of s069, so the researcher could not tell
  a gap of 9,000 from one of 100,000, and never connected the starvation to the detour. With the true gap, split by class, the
  cause becomes visible in the data, and the AI can find it rather than be told.
- **How.** `RdmaHw::ReceiverCheckSeq` already computes the gap; a counter of its largest value per receiving queue pair (a
  two-line change in Jakob's code), read by the setup program.

### 4.3 Simulate longer

- **What.** `simTimeMs` 300 and `measureFromMs` 100 in the brief (fixed, not for the AI to change).
- **Why.** A round trip over the long cables takes 10 to 20 ms; 60 measured milliseconds are 3 to 6 round trips. DCQCN's rate
  recovery works in steps of milliseconds, so the senders have not settled: an earlier run showed delivered bandwidth swinging
  between 310 and 1165 Gb/s from one 10 ms slice to the next.
- **Cost.** Each simulation takes about 2 to 3 minutes instead of 38 to 56 seconds; a turn's simulations still run at the same time.

## 5. Not proposed now, but open

- **Realistic values from Jakob or the professor:** the network cards' reorder capacity, link speed, switch buffer, the real
  layout (how many sites, which cables are long), and the traffic (AI-training collectives rather than a permutation?). Today
  these are our guesses, and the conclusion depends on them (a card that holds 100,000 packets would change the picture).
- **Time.** The local Qwen model's replies took 66 % of s069's 58 minutes (7 replies, 132 to 218 s each); the supervisor 24 %,
  the simulations 10 %. The length limit of the local Qwen model's replies is a lever, not proposed here.
- **The answer measured again with more seeds:** `confirm.py` does not support RDMA briefs yet.

## 6. Questions for the reviewer

1. Is the reading in section 3 consistent with `sessions/s069` (its `ledger.jsonl`, `report.json` and the runs' `summary.json`,
   which hold every flow's paths, delays, resends and reordering)? Does anything contradict it?
2. Is `adaptive_short` the right first lever? Or should the brief also offer, or offer instead, a reordering-tolerant alternative
   (for example flowlet switching), or separate traffic classes for local and cross-site flows?
3. Does adding `adaptive_short` as a choice give the answer away, so that the session no longer tests whether the AI can find the
   cause? If so, should 4.2 (the true gaps) come first, alone, in one session, and 4.1 only in a later one?
4. Are 300 ms simulated and 100 ms of start-up enough, given 10 to 20 ms round trips?
5. Anything else that would make the next session's result unfair or misleading?
