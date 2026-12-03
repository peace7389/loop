# Review request: the deploy (v2.11) and plan C's results (2026-12-03)

**To the reviewer (Claude chat):** you and the operator asked for the deploy of the self-incast plan's steps 1 to 3 and for plan C
(the prompt is below, as received). The terminal session deployed them as v2.11 and ran plan C's 24 runs (runs of the program, no AI
session). Its reply is below, with the table. Please review the results and the reading, reply in plain language, and say how sure
you are of each answer:

1. **The reading** ("What it shows", in the reply): check it against the table and the code. Is anything stated more surely than the
   numbers support? In particular: (a) plan B's layout does not collapse; (b) with no congestion control mixed cables deliver more than
   all short because fewer acknowledgements share the servers' links (the bytes the cards send that are not data: 2.7 % mixed, 5.4 %
   all short; rows 3 and 10, seed 1; ports.csv against flows.csv); (c) the reorder buffer decides plan B; (d) row 7 against the
   reproduction (the same run but for the reorder buffer).
2. **Mark's explanation in plan B's layout.** The data arriving at one leaf's port to a server reaches at most 1.01 to 1.05 times the
   port's speed over any 1 ms, 1.12 to 1.19 over 0.1 ms and 1.48 to 1.55 over 10 µs (rows 1, 3, 4, 5; the last table below); the data
   queued for a server stays below the pause point (at most 517 KB, with no congestion control); each leaf's split stays 0.50. Over
   10 µs the bursts are larger with four servers a leaf: 1.48 to 1.82 mixed (row 7), 1.65 to 2.66 all short (rows 8 and 9), where
   little or nothing is lost (0.95 and 0.98). Is this what the explanation predicts for one server a leaf? What would have to change
   for the meeting of the two routes to cost goodput (longer runs, more servers a leaf, another setting)?
3. **The new probe column `server<i>_in_gbps`**, added for the operator's column: the data bytes that enter the queue of the leaf's
   port to server i, in wire bytes with headers; acknowledgements (queue 0) are not counted. The same port also carries the
   acknowledgements for the server's own flow, so data arriving at about 0.95 of its speed already fills it (rows 2 and 10: 0.95, no
   queue). Is this the measure you meant, or should it count everything that arrives?
4. **Step 5, the AI session.** Plan B's task (`briefs/long-cable-pairs.json`) states "goodput_frac is lower with the cable between
   sites at 1,000 km than at 1 km". At plan B's settings that holds with DCQCN by 0.5 and 1.9 points (rows 1 and 2), is reversed with
   no congestion control (rows 3 and 10: 0.971 mixed, 0.946 all short), and holds by far with TIMELY (rows 11 and 12); DCTCP and HPCC
   were not run. What task, brief and goal would you give the session now? (A smaller reorder buffer brings back a large gap, row 5;
   so do four servers a leaf, rows 7 and 8.)
5. **Not looked into:** ECMP (row 6: 0.75 to 0.78, drops 662 and 24,158 in the measured part, the long cables' ends paused 2.1 to
   2.5 %) and TIMELY with mixed cables (0.004, every flow under 1 % of its share; all short 0.94). Do you see a cause in the code
   (finding f says TIMELY's acknowledgements come from the long routes)? Should either be looked into before step 5?
6. **Polish's failures** (parts 2 and 4, the same lines on main, older than this change: the items of a session's header strip;
   font sizes 10 and 11 in `viewer/evidence_system.js`): fix now or leave?
7. Anything wrong, missing, or stated more surely than the code supports.

## Where the code is

- **This repository** (public), github.com/peace7389/loop, main d3dfb57 (the deploy: 141167d, tag v2.11):
  `plans/2026-12-03-plan-c.md` (the settings, each column's definition, the full table with the server and time of each 1 ms peak,
  the reading), `plans/2026-12-03-self-incast-plan.md` (sections 3, 4 and 6), `HISTORY.md` (the rows of 2026-12-03, evening),
  `briefs/long-cable-pairs.json`, `harness/rdma.py` (`PROBE_COLUMNS`, `probe_columns`, `outputs`), `harness/tools.py` (`probe`,
  `series`, `shown`).
- **The simulator's probe is not in this repository yet.** `rdma-sim/` is still the simulator's commit abba25f, unchanged while the
  operator asks Jakob about publishing; its line numbers for `rdma-hw.cc`, `switch-mmu.cc` and the rest still hold. The probe (commits
  30a1745 and 9a374a3 of the private repository, now its `fixes`), in words: `scratch/longcable/longcable.cc` connects sinks to every
  switch port's QbbEnqueue and QbbDequeue trace sources (data packets only, queues 1 to 7); the switch calls a hook,
  `SwitchNode::s_markHook` (3 lines in `switch-node.cc`/`.h`, empty by default), after it marks a packet; the cards' own counters are
  read at least every 50 µs (the sender's `RdmaHw::qp_cnp`, the receiver's `m_ecn_source.qfb`); a row is written every step. It draws
  no random number and changes nothing: every output is byte for byte the same with and without it, on six configurations
  (`scratch/longcable/probe_checks.py`, 35 of 35). The runner of plan C: `scratch/longcable/plan_c.py`.
- **The runs' outputs** (on the server, not in this repository): `~/rdma/repro/2026-12-03-plan-c/`.

## The prompt as received

It followed the terminal session's review of an earlier version, which proposed six changes (restart the page's server; name the
checks; tag v2.11; leave `rdma-sim/` unchanged; seeds as in the reproduction, the runs in their own tmux; the table's columns defined,
plus each leaf's short share and flows stopped). The operator accepted them and added two:

```
Go, with your six changes and two of mine:
- One more column: the largest arrival rate at a leaf-to-server port over any 1 ms, as a
  share of the port's speed.
- Rows 11 and 12: mixed + timely and all short + timely, at plan B's settings, two seeds.

Go ahead with the deploy (plan section 6), only while no session is running: fast-forward the
simulator's fixes to probe and rebuild ~/rdma/ns3-rdma; run home, page, lean, polish and the RDMA
form checks on a scratch copy; fast-forward main to self-incast, restart the page's server, check
the live page and test_rdma.py; tag v2.11. rdma-sim/ unchanged.
Then step 4: plan C's 24 runs with the probe, seeds as in the reproduction, in their own tmux.
One table to me, one row per run: goodput (within/between sites for rows 7-9), resent share,
leaf-to-server queue mean and largest, largest 1 ms arrival rate, marks made, notices received
and their share, paused share (long, short, servers), drops (measured, whole run), each leaf's
short share, flows stopped.
No AI session. Commit, push, give me the commit ids.
```

## The reply, as given in the terminal

I deployed steps 1 to 3 as v2.11 at 21:04, then ran plan C's 24 runs. All passed their checks, and no AI session was started.

**Commit ids** (github.com/peace7389/loop, main): 141167d, the deploy, tagged v2.11; d3dfb57, plan C's table and reading, in
`plans/2026-12-03-plan-c.md`; 9a374a3, the simulator, now `fixes` in the private repository.

**One addition beyond the prompt.** The probe recorded arrivals per leaf, not per port. With four servers a leaf (rows 7 to 9), the
1 ms column would have been wrong. So I added one listen-only column: the data arriving at each leaf's port to a server. A new check
confirms it adds up exactly to the per-leaf figures at every row.

**What's live now** on the page: the RDMA form's task box, every list of choices in alphabetical order, the brief `long-cable-pairs`,
and the probe for RDMA sessions. The rebuilt simulator gives byte for byte the same output as the tested build.

**Checks:** the probe 35 of 35 (it changes nothing, with or without it); `test_rdma.py` 16 of 16, on the branch and on the deployed
tree; the text audit of `long-cable-pairs`: nothing flagged; home, page, lean and the five RDMA form checks pass, on the scratch copy
and on the live page; polish fails its parts 2 and 4, identically on main, so from earlier changes (the header strip's items and two
font sizes in `evidence_system.js`), left as they are. `rdma-sim/` is unchanged while the operator asks Jakob, so the probe's code is
not public yet.

**The table**, one row a run (the full one in `plans/2026-12-03-plan-c.md` also gives the server and time of each 1 ms peak):

| row | setup | seed | goodput | within / between | resent | queue to server KB (mean / max) | max 1 ms arrival | marks | notices | notice share | paused long / short / servers | drops meas. / run | short share | stopped |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | mixed, dcqcn | 1 | **0.927** | - | 0.000 | 18 / 153 | 1.01 | 433 | 196 | 0.45 | 0.0% / 0.0% / 0.0% | 0 / 0 | 0.499 to 0.500 | 0 of 4 |
| 1 | mixed, dcqcn | 2 | **0.941** | - | 0.000 | 22 / 155 | 1.02 | 391 | 192 | 0.49 | 0.0% / 0.0% / 0.0% | 0 / 0 | 0.500 to 0.501 | 0 of 4 |
| 2 | all short, dcqcn | 1 | **0.946** | - | 0.000 | 0 / 1 | 0.95 | 0 | 0 | - | 0.0% / 0.0% / 0.0% | 0 / 0 | 1.000 to 1.000 | 0 of 4 |
| 2 | all short, dcqcn | 2 | **0.946** | - | 0.000 | 0 / 1 | 0.95 | 0 | 0 | - | 0.0% / 0.0% / 0.0% | 0 / 0 | 1.000 to 1.000 | 0 of 4 |
| 3 | mixed, none | 1 | **0.971** | - | 0.000 | 217 / 490 | 1.02 | 0 | 0 | - | 0.0% / 0.0% / 0.0% | 0 / 0 | 0.500 to 0.501 | 0 of 4 |
| 3 | mixed, none | 2 | **0.972** | - | 0.000 | 219 / 517 | 1.03 | 0 | 0 | - | 0.0% / 0.0% / 0.0% | 0 / 0 | 0.499 to 0.501 | 0 of 4 |
| 4 | mixed, dcqcn, buffer 32 MB | 1 | **0.927** | - | 0.000 | 18 / 153 | 1.01 | 433 | 196 | 0.45 | 0.0% / 0.0% / 0.0% | 0 / 0 | 0.499 to 0.500 | 0 of 4 |
| 4 | mixed, dcqcn, buffer 32 MB | 2 | **0.941** | - | 0.000 | 22 / 155 | 1.02 | 391 | 192 | 0.49 | 0.0% / 0.0% / 0.0% | 0 / 0 | 0.500 to 0.501 | 0 of 4 |
| 5 | mixed, dcqcn, reorder 8,192 | 1 | **0.220** | - | 0.773 | 41 / 415 | 1.04 | 13,224 | 202 | 0.02 | 0.0% / 0.0% / 0.0% | 0 / 0 | 0.499 to 0.501 | 0 of 4 |
| 5 | mixed, dcqcn, reorder 8,192 | 2 | **0.221** | - | 0.778 | 43 / 358 | 1.05 | 11,108 | 195 | 0.02 | 0.0% / 0.0% / 0.0% | 0 / 0 | 0.500 to 0.501 | 0 of 4 |
| 6 | mixed, dcqcn, ecmp | 1 | **0.783** | - | 0.080 | 102 / 1,468 | 1.00 | 215,986 | 153,545 | 0.71 | 2.5% / 0.0% / 0.5% | 24,158 / 24,427 | 0.000 to 1.000 | 0 of 4 |
| 6 | mixed, dcqcn, ecmp | 2 | **0.752** | - | 0.122 | 97 / 1,468 | 1.00 | 205,535 | 164,219 | 0.80 | 2.1% / 0.0% / 0.0% | 662 / 993 | 0.000 to 1.000 | 0 of 4 |
| 7 | mixed, dcqcn, 4 a leaf | 1 | **0.691** | 0.637 / 0.744 | 0.000 | 43 / 1,224 | 1.03 | 458,668 | 335,081 | 0.73 | 0.1% / 0.0% / 0.0% | 0 / 0 | 0.500 to 0.501 | 0 of 16 |
| 7 | mixed, dcqcn, 4 a leaf | 2 | **0.743** | 0.795 / 0.725 | 0.000 | 60 / 1,122 | 1.03 | 518,881 | 315,798 | 0.61 | 0.0% / 0.0% / 0.0% | 0 / 0 | 0.500 to 0.500 | 0 of 16 |
| 8 | all short, dcqcn, 4 a leaf | 1 | **0.952** | 0.959 / 0.945 | 0.000 | 8 / 123 | 1.01 | 910 | 885 | 0.97 | 0.0% / 0.0% / 0.0% | 0 / 0 | 1.000 to 1.000 | 0 of 16 |
| 8 | all short, dcqcn, 4 a leaf | 2 | **0.948** | 0.960 / 0.945 | 0.000 | 10 / 123 | 1.00 | 967 | 866 | 0.90 | 0.0% / 0.0% / 0.0% | 0 / 0 | 1.000 to 1.000 | 0 of 16 |
| 9 | all short, none, 4 a leaf | 1 | **0.981** | 0.982 / 0.981 | 0.000 | 74 / 289 | 1.05 | 0 | 0 | - | 0.0% / 0.2% / 0.2% | 0 / 0 | 1.000 to 1.000 | 0 of 16 |
| 9 | all short, none, 4 a leaf | 2 | **0.981** | 0.981 / 0.981 | 0.000 | 71 / 308 | 1.06 | 0 | 0 | - | 0.0% / 0.2% / 0.2% | 0 / 0 | 1.000 to 1.000 | 0 of 16 |
| 10 | all short, none | 1 | **0.946** | - | 0.000 | 0 / 1 | 0.95 | 0 | 0 | - | 0.0% / 0.0% / 0.0% | 0 / 0 | 1.000 to 1.000 | 0 of 4 |
| 10 | all short, none | 2 | **0.946** | - | 0.000 | 0 / 1 | 0.95 | 0 | 0 | - | 0.0% / 0.0% / 0.0% | 0 / 0 | 1.000 to 1.000 | 0 of 4 |
| 11 | mixed, timely | 1 | **0.004** | - | 0.000 | 0 / 1 | 0.01 | 0 | 0 | - | 0.0% / 0.0% / 0.0% | 0 / 0 | 0.495 to 0.513 | 4 of 4 |
| 11 | mixed, timely | 2 | **0.004** | - | 0.000 | 0 / 1 | 0.01 | 0 | 0 | - | 0.0% / 0.0% / 0.0% | 0 / 0 | 0.487 to 0.492 | 4 of 4 |
| 12 | all short, timely | 1 | **0.942** | - | 0.000 | 0 / 1 | 0.94 | 0 | 0 | - | 0.0% / 0.0% / 0.0% | 0 / 0 | 1.000 to 1.000 | 0 of 4 |
| 12 | all short, timely | 2 | **0.942** | - | 0.000 | 0 / 1 | 0.94 | 0 | 0 | - | 0.0% / 0.0% / 0.0% | 0 / 0 | 1.000 to 1.000 | 0 of 4 |

**What it shows** (the terminal session's reading, for checking):
1. **Plan B's layout doesn't collapse.** Mixed cables give 0.93 to 0.94 with DCQCN and 0.97 with no congestion control, against 0.95
   all short. There are no pauses, drops or resends, and each leaf splits its data 50/50 between short and long uplinks.
2. **The pile-up at the server port is mild here.** Over any 1 ms, data arrives at no more than 1.05 times the port's speed; over
   10 µs it reaches about 1.5 times (seed 1). The biggest bursts are with four servers a leaf and all cables short, 2.66 times over
   10 µs, and nothing is lost there.
3. **The reorder buffer decides plan B:** at 8,192 goodput drops to 0.22, with 77 % resent. A 32 MB switch buffer gives exactly the
   same outputs as 6 MB.
4. **Row 7 is the reproduction's mixed run with a reorder buffer of 65,536:** within a site it gets 0.64 to 0.80, against 0.21 with
   8,192; nothing is resent; heavy marking remains (459,000 to 519,000 marks).
5. **Finding f:** about half the marks get reported in plan B's layout (0.45 to 0.49), and 0.61 to 0.73 with four servers a leaf.
6. **Mixed beats all short when nothing controls the rate** (0.971 against 0.946). Acknowledgements take 2.7 % of what the cards send
   with mixed cables, against 5.4 % all short.
7. **Not looked into:** ECMP (0.75 to 0.78, with drops) and TIMELY (0.004 mixed, against 0.94 all short).

**Before step 5 (the AI session):** the task we wrote says goodput is lower at 1,000 km than at 1 km. At plan B's settings that is
only partly true: with DCQCN it is lower by 0.5 to 2 points; with no congestion control it is higher; with TIMELY it collapses. The
task's sentence should be reconsidered before any session. The session itself waits for the operator's word.

## Added after the reply: arrival peaks over shorter windows, all 24 runs

The reply gave the 0.1 ms and 10 µs figures for seed 1 of six runs; here are all 24. Its statements hold. Each figure is the most data
that arrived at one leaf's port to a server within a window of that length, anywhere in the measured part, as a share of the port's
speed (25 Gb/s).

| row | setup | 1 ms (seed 1 / 2) | 0.1 ms (seed 1 / 2) | 10 µs (seed 1 / 2) |
|---|---|---|---|---|
| 1 | mixed, dcqcn | 1.01 / 1.02 | 1.13 / 1.12 | 1.48 / 1.48 |
| 2 | all short, dcqcn | 0.95 / 0.95 | 0.95 / 0.95 | 0.98 / 0.98 |
| 3 | mixed, none | 1.02 / 1.03 | 1.14 / 1.15 | 1.55 / 1.48 |
| 4 | mixed, dcqcn, buffer 32 MB | 1.01 / 1.02 | 1.13 / 1.12 | 1.48 / 1.48 |
| 5 | mixed, dcqcn, reorder 8,192 | 1.04 / 1.05 | 1.17 / 1.19 | 1.51 / 1.55 |
| 6 | mixed, dcqcn, ecmp | 1.00 / 1.00 | 1.00 / 1.00 | 1.01 / 1.01 |
| 7 | mixed, dcqcn, 4 a leaf | 1.03 / 1.03 | 1.21 / 1.22 | 1.48 / 1.82 |
| 8 | all short, dcqcn, 4 a leaf | 1.01 / 1.00 | 1.09 / 1.08 | 1.78 / 1.65 |
| 9 | all short, none, 4 a leaf | 1.05 / 1.06 | 1.60 / 1.60 | 2.66 / 2.42 |
| 10 | all short, none | 0.95 / 0.95 | 0.95 / 0.95 | 0.98 / 0.98 |
| 11 | mixed, timely | 0.01 / 0.01 | 0.01 / 0.01 | 0.03 / 0.03 |
| 12 | all short, timely | 0.94 / 0.94 | 0.94 / 0.94 | 0.95 / 0.95 |

Two small precisions to the reply: in its item 6, "acknowledgements" are all the bytes the cards send that are not data (in rows 3 and
10 nothing is marked and nothing is paused, so these are acknowledgements and loss reports); in its item 2, the 1.5 holds for both
seeds (1.48 to 1.55, rows 1, 3, 4, 5).

## Added after the request was written: question 5 looked into

The terminal session has since looked into TIMELY (row 11) and ECMP (row 6) from the code and the runs' own files, without new runs:
`plans/2026-12-03-plan-c.md`, section "Looked into afterwards". In short:
- TIMELY's thresholds (TLow 50 µs, THigh 500 µs) are data-center values. Over 1,000 km every round-trip sample is about 40 times
  THigh, so each update cuts the rate to about a fifth; the flows fall to the 100 Mb/s floor by about 60 ms and stay there.
- Under ECMP the pair 0-1's data took long routes and its acknowledgements short ones. That pair goes through a 50 ms cycle:
  10 ms of overflow at the leaf-to-server port (the data sent 10 ms ago plus the acknowledgements sent now; DCQCN is told in
  microseconds but its effect arrives 10 ms later), 100 to 200 drops at a leaf's long-cable port, then 20 ms before the receiver
  reports the gap (the loss threshold), 10 ms for the resend, 10 ms of go-back-N copies.
- Most of seed 1's drops (23,470 of 24,427) are one burst at a spine: one flow had a gap open, so its receiver acknowledged
  nothing and its sender got no notice while its packets were marked; only a pause frame, 5 ms late over the cable, stopped it.
  This adds to finding f: a packet held behind a gap brings back no notice at all.

Question 5 becomes: are these readings right, and does the last one change what step 5 should offer?
