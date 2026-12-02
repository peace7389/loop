# The long-cable problem reproduced (runs by the program, no AI), 2026-12-03

The operator's decision 4 (HISTORY.md, 2026-12-02): the brief `long-cable-realistic` at its defaults, three cable layouts, pause
frames (PFC) on and off, two seeds. Shown to the operator before any AI session.

**Settings** (the same in every run): 4 spines, 4 leaves, 4 servers a leaf, 25 Gb/s everywhere, sites AABB/AABB, each server
sends one 2 GB flow to another server (never under its own leaf), plain adaptive routing (each packet takes the uplink with the
fewest bytes queued), go-back-N, reorder buffer 8,192 packets, DCQCN, switch buffer 6 MB, headroom cap 1,024 KB a port, the
simulator's fixes on (acknowledgements routed like data, our loss recovery). 300 ms simulated, measured from 100 ms.
**Layouts:** all short = every leaf-spine cable 1 km; mixed = 1 km within a site, 1000 km between sites (so every spine has short
and long cables: the lab's problem); all long = every leaf-spine cable 1000 km. **Pause off** = no port sends or obeys pause
frames, no headroom, a port over its share of the buffer drops (simulator `--pfc=off`, new). **Seed 2** = other server pairs
and other randomness (seed 1: 8 flows within a site and 8 between; seed 2: 4 and 12).

| cables | pause | seed | goodput_frac | within a site | between sites | resent_frac | drops (measured / whole run) | paused long / short / server | flows stopped |
|---|---|---|---|---|---|---|---|---|---|
| all short | on | 1 | **0.952** | 0.959 | 0.945 | 0.000 | 0 / 0 | 0.0 % / 0.0 % / 0.0 % | 0 of 16 |
| all short | on | 2 | **0.948** | 0.960 | 0.945 | 0.000 | 0 / 0 | 0.0 % / 0.0 % / 0.0 % | 0 of 16 |
| all short | off | 1 | **0.952** | 0.959 | 0.945 | 0.000 | 0 / 0 | 0.0 % / 0.0 % / 0.0 % | 0 of 16 |
| all short | off | 2 | **0.948** | 0.960 | 0.945 | 0.000 | 0 / 0 | 0.0 % / 0.0 % / 0.0 % | 0 of 16 |
| mixed | on | 1 | **0.475** | 0.217 | 0.733 | 0.425 | 0 / 0 | 0.1 % / 0.0 % / 0.0 % | 0 of 16 |
| mixed | on | 2 | **0.666** | 0.206 | 0.820 | 0.166 | 0 / 1,217 | 0.2 % / 0.0 % / 0.0 % | 0 of 16 |
| mixed | off | 1 | **0.507** | 0.211 | 0.803 | 0.369 | 0 / 7,512 | 0.0 % / 0.0 % / 0.0 % | 0 of 16 |
| mixed | off | 2 | **0.629** | 0.198 | 0.773 | 0.161 | 1,227 / 11,097 | 0.0 % / 0.0 % / 0.0 % | 0 of 16 |
| all long | on | 1 | **0.186** | 0.219 | 0.153 | 0.552 | 506,271 / 750,115 | 19.4 % / 0.0 % / 13.4 % | 0 of 16 |
| all long | on | 2 | **0.164** | 0.120 | 0.179 | 0.671 | 1,037,362 / 1,256,127 | 24.1 % / 0.0 % / 14.0 % | 0 of 16 |
| all long | off | 1 | **0.539** | 0.514 | 0.564 | 0.173 | 6,241 / 43,280 | 0.0 % / 0.0 % / 0.0 % | 0 of 16 |
| all long | off | 2 | **0.493** | 0.481 | 0.497 | 0.237 | 17,048 / 96,436 | 0.0 % / 0.0 % / 0.0 % | 0 of 16 |

goodput_frac: the goodput of all flows against the ideal; within a site / between sites: the same for those flows; resent_frac:
the share of data packets sent that were resends; paused: the share of time the ports of each kind were paused; flows stopped:
under 1 % of their fair share. Runs: `~/rdma/repro/2026-12-03/` (simulator 80775f4, `scratch/longcable/repro.py`).

## What it shows

1. **All short: no problem.** 0.95, no drops, no pauses; pause on and off give the same run.
2. **Mixed: the lab's problem, reproduced, and it is reordering, not pausing.** Flows within a site collapse to about 0.21 while
   flows between sites keep 0.73-0.82. A flow within a site has two routes over its own site's spines (10 us) and two over the
   other site's (10 ms), so its packets arrive up to about 31,000 packets out of order (measured gaps 18,000-29,000), more than the
   reorder buffer of 8,192 holds; the card then treats the gap as a loss and the sender goes back (about 180 go-backs per flow,
   about half a million packets resent per flow, with no drops at all). Flows between sites cross one long cable on every route,
   so their gaps stay at a few hundred packets and they never go back. Pause on or off barely matters (0.475 / 0.507, 0.666 / 0.629).
   The two seeds differ mainly in how many flows stay within a site (8 against 4).
3. **All long: pausing with too little headroom makes it worse.** With pause on, 0.16-0.19: a 1000 km port needs about 45 MB (MB of 1,024 x 1,024 bytes, as the simulator counts; 47 million bytes) of
   headroom to be lossless and has 1 MB, so 0.5-1 million packets are dropped anyway, and the long ports are paused 19-24 % of the
   time. With pause off, 0.49-0.54 and far fewer drops (the whole 6 MB is shared instead of 4 MB held back as headroom). Even then
   half the bandwidth is lost: DCQCN's timers are tuned for microseconds, not 20 ms round trips, and every loss costs a go-back
   of a round trip of packets.

## Limits

One congestion control (DCQCN) and one resend mode (go-back-N), the brief's defaults; 16 servers, one flow each; 300 ms; two
seeds; the reorder buffer of 8,192 is a placeholder until Jakob gives a figure; the adaptive routing is ours (least-queued uplink
per packet). The best settings are not tried here (decision 4 asked for the defaults).
