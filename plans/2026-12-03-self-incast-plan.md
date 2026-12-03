# The self-incast plan: answers to Claude chat's review, and one plan in build order (2026-12-03)

**For Claude chat and the operator.** Claude chat reviewed `plans/2026-12-03-self-incast-review-prompt.md` (agreeing on questions
1 to 3, the pause estimate and plan B's goal) and asked for checks of five findings (a to e), answers to the questions that were cut
off (8 to 11), and one plan (sections 1 to 5, commit d8b8e1a). Its **second review**, the same evening, agreed with the plan in this
build order, conceded findings a and b, found one more (f, checked here: agree), changed the probe and plan C (marked "second
review"), and gave the operator's decisions (section 4). Steps 1 to 3 were built and checked on branches, then, at the operator's go
(with one more probe column and rows 11 and 12 the operator asked for), deployed as v2.11 on 2026-12-03 at 21:04 (section 6); plan C
(step 4) ran after it: `plans/2026-12-03-plan-c.md`. No AI session was started.

Line numbers in sections 1 to 5 are those of this repository's main and of `rdma-sim/` (the simulator's commit abba25f, whose code is
that of 80775f4); in section 6 those of the branch `self-incast` and of the simulator's branch `probe`. Numbers marked "measured" in
sections 1 and 2 were read from the reproduction's existing output files (`~/rdma/repro/2026-12-03`, all short, pause on, seeds 1 and
2), but for finding f's, which come from the probe's checks (section 6). Numbers marked "estimate" are arithmetic.

## 1. The five findings

**a. Acknowledgements. Partly agree.**
- Agree: every packet that arrives **in order** is acknowledged. L2AckInterval is 1 (`longcable.cc:111`); before each check the
  receiver sets its next acknowledgement point to 1 (`rdma-hw.cc:611`) and acknowledges when the next expected byte reaches it
  (`rdma-hw.cc:966-969`, sent at `626-628`). Acknowledgements go to queue 0 (AckHighPrio is on, `longcable.cc:94`;
  `switch-node.cc:938-942`), which routing does not count (`switch-node.cc:149` counts from queue 1), and they share the wires.
- Correction: a packet that arrives **ahead of a missing one** is held without an acknowledgement (`rdma-hw.cc:991-1004`). Measured:
  in the all-short runs the cards sent about 20 bytes that were not data per packet delivered, i.e. about 0.4 acknowledgements per
  packet (one is 48 bytes: a 24-byte qbb header, `qbb-header.cc:159-164`, padded to 26, plus IP 20 and PPP 2, `rdma-hw.cc:687-702`).
- Disagree that "every pick is a tie" is not exact **in plan B**. With one server a leaf, a leaf's uplinks carry only its own
  server's packets, and those arrive one at a time over a cable of the uplinks' own speed. An uplink can fall behind only by what
  arrives faster than it sends, so when a data packet (the largest kind) arrives, no data waits on any uplink. An acknowledgement may
  wait behind a data packet, but in queue 0, which routing does not count. So at every pick each uplink shows 0 data bytes and the tie
  is exact, until a spine pauses an uplink. (With four servers a leaf the uplinks are shared, and ties are not exact.)
- Disagree that the leaf-to-server port's load is not exactly 100 % **in plan B**. Everything one server's card sends (its data,
  and its acknowledgements and notices for the other direction's flow) goes to the other server, so that port receives exactly what
  one card sends. Under none the card is busy all the time (no window, `longcable.cc:1317`; rate at line rate), so the load is exactly
  100 %. Under dcqcn it is below 100 % once the rate is cut. The acknowledgements change the mix, not the total.

**b. ideal_gbps and the 0.95 of all short. Partly agree.**
- ideal_gbps does take out the header bytes: each flow's fair share times payload ÷ largest data packet, 1,000/1,052
  (`longcable.cc:917`, `961`). It does not take out the acknowledgements that share the servers' links. (1,000/1,052 = 0.951 is close
  to 0.95 by coincidence: that share is already out of the ideal.)
- Measured: bytes that were not data are 1.8 to 2.0 % of what each card sent (`ports.csv` tx_bytes against `flows.csv` tx_wire_bytes).
  That is about 2 of the 4.8 points.
- The other ~3 points: the senders sent no more than was delivered (sent 361.9 Gb/s = goodput 361.9 Gb/s, nothing resent), so each
  card was idle about 3 % of the time. The largest queue reached 127 KB (series `max_queue_kb`, samples average 76 KB), above the
  100 KB marking point, so DCQCN slowing the senders is the likely cause. Not measured: marks are not counted.
- A check in plan C: all short with ccMode none. About 0.98 would mean DCQCN is the rest.
- Keep the number (changing it changes metrics.json, question 8); make its description true. Today (`rdma.py:180`): "the most the
  servers' links could deliver to these flows". Add: header bytes taken out, the acknowledgements that share the links not.

**c. cross_site_frac when no flow crosses. Agree.**
- The program writes 0 for a kind of flow that has none (`longcable.cc:1139-1141`, written at `1169`); the same for the largest
  gaps (`longcable.cc:1128-1132`, "0 where there is no such flow").
- The harness lists local_frac, cross_site_frac and max_gap_cross_pkts whenever the network has two sites (`rdma.py:163-164`,
  `182-184`, `202`), whatever the traffic.
- Fix in the harness only (metrics.json unchanged): list a kind's measures only where the brief's traffic can have such flows
  (trafficScope fixed at `any` or at that kind, or left to the AI). When all flows are of one kind, its fraction equals goodput_frac,
  so it can be left out too.

**d. The drift needs exactly 100 %. Agree.**
- At a load ρ below 1 the queue settles near σ²/(2(1 − ρ)) packets. With σ² ≈ ½ per slot (0, 1 or 2 arrivals, chances ¼, ½, ¼),
  99 % gives about 25 packets, far below the marking point (100 KB, about 95 packets).
- In plan B under none the load is exactly 100 % (a), so the queue grows like √(n/π) packets after n slots (estimate): about 500
  packets, 0.5 MB, by the end of a 300 ms run. That is still below the pause point (about 1.3 MB). Under dcqcn the queue reaches the
  marking point within about 10 ms and the rate is cut.
- So the drift alone gives a moderate queue, not a dramatic loss. A dramatic one needs the split between short and long routes to
  shift (up to twice the server port's rate) or pauses with drops (e).

**e. Plan B can drop packets. Agree, with when.**
- A packet is dropped when its incoming port's headroom is full and its share of the buffer is over the limit
  (`switch-mmu.cc:46-47`). A long port needs about 45 MB of headroom (3 × rate × one-way delay, `longcable.cc:1528`) and gets
  1,024 KB (`longcable.cc:1530-1531`).
- After a pause from the destination leaf, a long port keeps receiving for about 10 ms (5 ms for the pause to reach the spine, 5 ms
  of packets on the cable). At about 6.25 Gb/s (a quarter of the flow) that is about 7.8 MB, so about 6.8 MB dropped per pause
  (estimate).
- A pause needs about 330 KB on that incoming port (about 1.3 MB waiting for the server). Under dcqcn, marking cuts the rate first;
  under none the drift reaches about 0.5 MB in 300 ms (d). So in plan B drops need more than the drift: a shift of the split, or
  longer runs. Likelier with none than with dcqcn: agree.

**f. (second review) A congestion notice rides only on the acknowledgement that the current packet triggers. Agree.**
- The receiver ORs each arriving packet's ECN bits into `m_ecn_source` (`rdma-hw.cc:605-610`), and nothing reads it for an
  acknowledgement (`m_ecn_source` appears only at `rdma-hw.cc:522`, `607-610` and `653`). An acknowledgement or NACK is sent only for a
  packet that arrives in order or reports a gap (`x == 1 || x == 2`, `rdma-hw.cc:626-628`), with that packet's own `ecnbits != 0` and
  its own INT header (`ch.udp.ih`); the notice flag is set from it (`rdma-hw.cc:657-658`). A packet held ahead of a missing one returns
  5 and sends nothing (`rdma-hw.cc:991-999`; Claude chat's 997 is in that block). So a held packet's mark is never reported.
- In the mixed layout the short-route packets arrive about 10 ms early and are held; the long-route packets fill the gaps and trigger
  the acknowledgements. The marks reported are the long routes', and hpcc's INT and timely's timestamps describe the long routes only.
- Measured by the probe's checks (section 6; four servers a leaf, pairs any, dcqcn, seed 1; not plan C): of the marked data packets
  that reached a receiver over the measured part, those that brought a notice back to their sender were, all short, 885 of 910
  (97 %); mixed, 63,615 of 268,699 (24 %); mixed with pause frames off, 65,734 of 216,925 (30 %). By sending server in the mixed run,
  from about 1 % to about 70 %. In that run about three quarters of the marks were lost, more than "about half".

## 2. The questions that were cut off

**8. Can the new measures leave today's metrics.json and series.csv byte for byte the same? Yes, if three things hold.**
- They only listen. Counters in a hook that already exists (`switch-node.cc:953-954` sees every forwarded packet with its in and out
  ports: enough for the short/long split), or in new hooks that are empty by default. Marks are counted where they are set
  (`switch-node.cc:1094`), never by calling ShouldSendCN again: it draws a random number (`switch-mmu.cc:171`). A sampler that only
  reads. No new random variables. Events at the same time run in the order they were scheduled, so a sampler that only reads cannot
  change a result by running between them.
- They go to new files, written only with a new flag: `probe.csv` (the record over time) and `probe.json` (the same measures over the
  measured part). The writers of metrics.json (`longcable.cc:1128-1176`) and series.csv (SeriesSample, `longcable.cc:546-588`) stay
  as they are.
- They are checked. The harness's probe keeps a finer record only when the probe's run gives metrics.json and series.csv byte for
  byte equal to the first run (`tools.py:482`). Before deploying, the same comparison on old runs: the reproduction's mixed and
  all short (dcqcn), s074 r005 (hpcc), one with none, one with timely; as was done for our loss recovery (`fix_checks.py`).

**9. What does the probe need to work for RDMA?**
- The program: a `--probe=<seconds>` flag that writes probe.csv and probe.json (question 8).
- `tools.probe`: today it refuses RDMA (`tools.py:470-471`) and builds the two-hosts program's command (`tools.py:477-481`: its binary,
  ns-3.49's library path, TWOHOSTS_SCHED, a timeout of 600 s). For RDMA: `rdma.command(params, out)` (`rdma.py:221-227`) plus `--probe`, the RDMA
  library path and the RDMA run timeout (3,600 s, `rdma.py:17`).
- Its step is held between 1 ms and 1 s (`tools.py:472`): allow 10 µs for RDMA.
- `tools.run_many(probe=...)` (`tools.py:377-382`) and the loop's own measurements (`loop.py:534-545`) start probes by themselves:
  the same RDMA branch there.
- `series(probe=True)` shows at most 100 rows spread over the whole run (`tools.py:445-450`). 300 ms at 10 µs is 30,000 rows, so it
  needs a time window (t_from, t_to) to show fine steps. `measure()` reads probe.csv as it is (`tools.py:522`).
- What the AI is told: `rdma.tools_told` says there is no probe (`rdma.py:360-361`). Replace it with a neutral description of the
  probe and its columns.
- Cost: a probe runs the simulation again (the reproduction's runs took 106 to 205 s each).

**10. Does anything in plans A or B tell the AI the answer?** The standard (`text_audit.py:5-11`): a text points to an answer when it
names a value, an object or an order that a researcher who only reads it would try first. Run today on `long-cable-realistic`:
2 marked, both orders of choices (`text_audit.py:81`): routing "ecmp, adaptive" and ccMode "dcqcn, hpcc, timely, dctcp".
- Plan B's choices must be alphabetical: routing adaptive, ecmp; ccMode dcqcn, dctcp, hpcc, none, timely. ccMode's description
  lists them in another order too (`rdma.py:75`).
- Why reorderPkts is 65,536 must stay out of the brief's texts. "So that reordering costs nothing" would give the AI half the
  answer. The reason belongs in this plan and HISTORY.md only.
- The new measures: named by place and by what they count (leaf to server; leaf to spine over a short cable, over a long one; spine
  to leaf, short, long; the share of a leaf's data packets sent on its short uplinks). No word of a cause ("incast", "spray",
  "collision", "reordering loss"). One fixed order for every brief. Measures of marking and pausing left out where neither can occur,
  as pausing is today (`rdma.py:188-195`).
- A4 (the AI reads the simulator's code): its comments explain causes, for example `rdma-hw.cc:999-1004` on reordering under
  adaptive routing never looking like a loss, and the same repositories hold NOTES-longcable.md and the plans with the results.
  Reading them would tell the AI the answer. If A4 is done: the code without comments, and nothing else from the repositories.
- The task sentence of question 11 passes: it states the symptom, names only the question's own lengths, and has no example, no word
  of preference and no list.

**11. Can an RDMA brief carry a task sentence of its own, set from the form? Yes for the brief; the form needs a box.**
- A brief may state its own task: `rdma.check` accepts a text and uses it instead of the harness's sentence (`rdma.py:295-296`,
  `349`); `control.py` keeps it when the form saves a brief (`control.py:418-423`).
- The RDMA form has no box for it (`viewer/brief_rdma.js` has no task field). The two-hosts form writes the harness's sentence as it
  is filled in (`tools.py:111-112`). Needed: a task box on the RDMA form, filled with the harness's sentence and editable.
- Typed tasks gave way to the harness's sentence on 2026-11-17 because one contradicted its brief (`tools.py:105-112`, session s031).
  A typed task needs a check that it agrees with the brief.
- The proposed sentence against the brief: "the largest goodput_frac" needs a given goal, target goodput_frac, direction max.
  "At 1,000 km" cannot be a goal condition: conditions can name measures only, not settings (`decision_rules.py:195-209`,
  `loop.py:67-71`). The confirmation measures again the settings the AI recommends (`confirm.py:52-57`), whatever length it names.
  So: crossSiteKm's default 1,000, and either the operator checks the recommended length, or a small harness change makes a report
  that recommends another length invalid (decision 1 below).

## 3. The plan, in build order

**Step 1. Harness and texts only** (no simulator change; past results and sessions unchanged). Built (section 6).
1. `rdma.outputs`: a kind of flow's measures only where such flows can exist (c); of a simulation's measures the AI gets only the
   brief's outputs.
2. ideal_gbps's description: header bytes taken out, acknowledgements not (b).
3. The RDMA form: a task box (11), with a check that a typed task agrees with its brief; ccMode `none` (the form offered it already);
   every list of choices in alphabetical order.
4. The brief of plan B (step 5), as a file: `briefs/long-cable-pairs.json`.
Checks: the text audit on the new brief (0 marked); `ev_rdmaform.py`, `ev_rdmabrief.py`; `harness_checks/test_rdma.py`.

**Step 2. The simulator's probe** (listen only; a branch from abba25f). Built (section 6).
- `--probe=<s>` (the harness asks for 10 µs). `probe.csv`, for each kind of port (leaf to server; leaf to spine, short and long; spine
  to leaf, short and long): the largest and the mean data queue over the step, the share of data packets marked, the share of the step
  paused. For each leaf: the data it put on its short and on its long uplinks, and (second review) the data arriving for its servers
  over short and over long cables, in Gb/s. For each server (second review): the notices it received; and the data packets it sent
  that reached their receiver marked (not asked for: added so that the two can be set side by side for each sender; to be dropped
  if it says too much); and (the operator, with the go for plan C) the data arriving at its leaf's port to it, in Gb/s, so that the
  largest arrival rate at one port can be read where a leaf has more than one server. `probe.json`: the same over the measured part.
- Checks: metrics.json, series.csv, flows.csv, ports.csv and goodput.csv byte for byte with and without `--probe` (summary.json and
  run_info.txt but for the wall time and the run's own folder), on the runs named in question 8. The marked share is 0 with marking off, the paused share 0 with pause off, and the short share about
  0.5 in plan B's mixed layout (a: every pick a fair draw).

**Step 3. The harness's probe for RDMA** (question 9). Built (section 6). The RDMA branch in `tools.probe`, `run_many` and the loop;
a step down to 10 µs; a time window for `series(probe=True)` and, because a tool's answer is cut at 6,000 characters (`loop.py:28`), a
choice of columns; the tools' and the columns' descriptions (neutral, question 10).
Checks: `test_rdma.py` with a probe call; the text audit.

**Step 4. Plan C: runs without AI, with the probe; one table to the operator before any AI session.** Ran 2026-12-03, 20:58-21:02,
after the simulator's deploy: `plans/2026-12-03-plan-c.md`. At plan B's settings (one server a leaf, same site, reorderPkts 65,536, 6 MB, 1,024 KB, pause on, go-back-N), two
seeds each:

| | cables | congestion control | change from plan B | from |
|---|---|---|---|---|
| 1 | mixed | dcqcn | — | Claude chat |
| 2 | all short | dcqcn | — | Claude chat |
| 3 | mixed | none | — | Claude chat |
| 4 | mixed | dcqcn | switch buffer 32 MB | Claude chat |
| 5 | mixed | dcqcn | reorder buffer 8,192 | terminal |
| 6 | mixed | dcqcn | routing ecmp | terminal |
| 7 | mixed | dcqcn | four servers a leaf, pairs any, as in the reproduction (uplinks shared: the split can shift) | Claude chat; pairs any: second review |
| 8 | all short | dcqcn | four servers a leaf, pairs any | Claude chat; pairs any: second review |
| 9 | all short | none | four servers a leaf, pairs any (finding b's check) | terminal; pairs any: second review |
| 10 | all short | none | — | second review |
| 11 | mixed | timely | — | the operator, with the go |
| 12 | all short | timely | — | the operator, with the go |

24 runs (the runner: the simulator's `scratch/longcable/plan_c.py`). The table to the operator, one row a run: goodput (within and
between sites for rows 7 to 9), resent share, the queue at the leaf-to-server ports (mean and largest), the largest arrival rate at one
such port over any 1 ms as a share of its speed, marks made, notices received and their share of the marked packets that arrived,
paused share (long cables, short cables, servers), drops (measured part, whole run), each leaf's short share, flows stopped. The reproduction's runs took 106 to 205 s and about 0.5 MB each; the probe adds 4 to 10 % to the time and about 9 MB a run
(300 ms at 10 µs, section 6). Side by side on the server's CPUs (no GPU): well under an hour. Row 3's seed 1 has already run, as a
check of the probe (section 6).

**Step 5. Plan B: the session, only at the operator's word.** From `long-cable-realistic`. Fixed: hostsPerLeaf 1, trafficScope
same_site, reorderPkts 65,536, bufferMb 6, headroomCapKb 1,024, pfc on, rtxMode go_back_n. The AI may change routing (adaptive,
ecmp), ccMode (dcqcn, dctcp, hpcc, none, timely) and crossSiteKm (1 to 1,000, default 1,000). Goal: given, the largest goodput_frac.
Task: question 11's sentence. Limits as `long-cable-realistic` (12 simulations, 4 an experiment) unless the operator says otherwise.
With one server a leaf and avoidSameLeaf, the traffic is the pairs 0↔1 and 2↔3 (`longcable.cc:759-797`).

**Left out or later.**
- A3 (a single-flow traffic choice): not needed, plan B's traffic already gives one flow per destination.
- A4 (the AI reads the code): not before deciding what to leave out (question 10).

## 4. Decisions (the operator's, given in Claude chat's second review)

1. **The answer at 1,000 km** (question 11): checked by hand for the first session; no harness change.
2. **Older texts** that call the base simulator faulty (HISTORY.md's v2.9 row, `rdma-sim/NOTES-longcable.md`, the plans of 2026-12-02)
   stay as written; HISTORY.md has one line on how to read them, at the head of its timeline.
3. **Plan C's cost** (step 4): approved. It runs at the operator's word.

## 5. Jakob, 2026-12-03, 16:39

Asked by the operator whether a timer may be added: "sure do whatever you need with it. I gave it to you as a base to start with
because it already implements a few of the things you need". Noted in HISTORY.md. In reports: the base lacked loss recovery for long
links, and we added it. Publishing `rdma-sim/`: the operator is asking Jakob; nothing there changes meanwhile.

## 6. Built: steps 1 to 3 (2026-12-03, evening), checked; deployed 21:04 as v2.11

Deployed at the operator's go (the end of this section). Until then nothing here was live. The harness's part is on this
repository's branch `self-incast`; the simulator's on the branch `probe` of its private repository (30a1745, and 9a374a3: one more column and plan C's runner; from abba25f). `rdma-sim/`
is not updated while the operator asks Jakob, so the probe's code is not in this repository yet.

**Step 1** (branch `self-incast`).
- `harness/rdma.py:211` `flow_kinds`, `222` `outputs`: local_frac and cross_site_frac only when flows of both kinds can occur (with one
  kind only, its fraction would be goodput_frac again); max_gap_local_pkts and max_gap_cross_pkts only for a kind that can occur
  (trafficScope fixed, or the choices the AI has). `long-cable-realistic`'s outputs are unchanged (its pairs are any).
- `harness/tools.py:440` `shown`: an RDMA simulation's measures as the AI gets them (results, `metrics`, `list_runs`), the brief's
  outputs only. metrics.json itself is unchanged; the program still writes 0 for a kind of flow that has none.
- ideal_gbps's description (`rdma.py:227-228`): "with the bytes of each data packet's headers taken out (the acknowledgements that share the
  same links are not)".
- Every list of choices in alphabetical order, with the descriptions that name them (`rdma.py:23` routing, `27` pause frames, `76`
  ccMode, and the others); the form shows and writes them in that order (`viewer/brief_rdma.js:112`). Saved briefs keep their order
  (`long-cable-realistic` is still marked twice by the audit, as before).
- The RDMA form: "The task the AI reads", above the description (`brief_rdma.js:247`): the harness's sentence until it is changed;
  typed in, the brief's own task; "write it from the form again" brings the sentence back (`303`, `306`, `322`). The harness refuses a
  typed task that does not name the aim's measure and its direction, or names a measure the brief does not have (`rdma.py:342`,
  used at `415`).
- `briefs/long-cable-pairs.json`: plan B. From `long-cable-realistic`, fixed: hostsPerLeaf 1, trafficScope same_site, reorderPkts
  65,536, bufferMb 6, headroomCapKb 1,024, pfc on, rtxMode go_back_n; the AI chooses ccMode (dcqcn, dctcp, hpcc, none, timely), crossSiteKm
  (1 to 1,000, default 1,000) and routing (adaptive, ecmp); aim: the largest goodput_frac; 12 simulations, 4 a turn; the task is
  question 11's sentence; the description is `long-cable-realistic`'s, and says nothing of why the reorder buffer is 65,536.
- `harness/text_audit.py:92`, `119-120`: the audit builds an RDMA brief's texts as a session gets them, and now audits the tools'
  texts too (they reach the AI in its first turn).

**Step 2** (the simulator's branch `probe`, 30a1745 and 9a374a3).
- `switch-node.h:249`, `switch-node.cc:125`, `1098-1099`: `SwitchNode::s_markHook`, empty by default, told of a mark after it is set.
- `scratch/longcable/longcable.cc`: `225` the probe's state; `659-902` its sinks on QbbEnqueue and QbbDequeue, the cards' own counters
  read (`RdmaHw::qp_cnp`, the receiver's `m_ecn_source.qfb`, every 50 µs at least, as it counts in 16 bits), a row per step; `903`
  probe.json; `1557` the flag, outside summary.json's list of settings. No random number is drawn, nothing is changed.
- 9a374a3, at the operator's request for plan C's table: per server, the data that enters the queue of its leaf's port to it
  (`server<i>_in_gbps`, probe.json `in_gbps`); with one server a leaf it equals the leaf's arrivals, with four it splits them by port.
  And `scratch/longcable/plan_c.py`, plan C's runner and table.
- `probe_checks.py`: six configurations, each run with and without `--probe=1e-05`: the reproduction's all short and mixed (pause on)
  and mixed with pause off (dcqcn, four servers a leaf, pairs any, seed 1), s074's r005 (hpcc), and plan B's layout with none and with
  timely. **35 of 35 pass**: metrics.json, series.csv, flows.csv, ports.csv and goodput.csv byte for byte, summary.json and
  run_info.txt but for the wall time and the run's own folder; the same against the reproduction's runs and r005 (what both hold:
  r005 was written by an older program); nothing marked under hpcc, none and timely; nothing paused with pause frames off; each leaf's
  short share 0.500 to 0.501 in plan B's layout with none (0.495 to 0.513 with timely); the data the leaves send up equals what they
  hand down to their servers, which is the goodput times 1.052 (the headers) with all cables short; the probe's largest queue is at
  least series.csv's at every one of its rows; the arrivals at the ports to the servers, added over the servers, equal the leaves'
  arrivals for their servers at every row and over the measured part (9a374a3). Cost: 4 to 10 % more time; probe.csv about 9 MB for 300 ms at 10 µs.

**Step 3** (branch `self-incast`).
- `harness/tools.py:488` `probe`: for an RDMA network (`509`) the simulation's own command, its name kept, with `--probe`, the RDMA
  library and time limit; probe.csv kept only if metrics.json and series.csv are byte for byte the first run's; probe.json kept and
  given in the answer ("measured_part"). `476` `probe_every`: 10 µs for an RDMA network, 0.01 s otherwise. `402`: `run_many`'s run
  without the probe in the system's own environment. `449` `series`: t_from, t_to (the rows after t_from, up to t_to) and columns.
- `harness/rdma.py:144-161` the probe's step and texts (each kind of port, each column, by place and count, no cause), `164`
  `probe_columns`, `258` `record_columns` (measurements may name the probe's columns), `425` `tools_told`. `loop.py:181`, `534`: the
  system's probe step.
- `~/research/tools/harness_checks/test_rdma.py` (a scripted session on a tiny fat tree, with the probe's build): **16 of 16**. The
  test's experiment measures a probe column, so its simulations ran with the probe and the first also without it (the same result);
  probe of the baseline gave 1,500 rows of 39 columns and the measured part; series gave 100 rows in the window asked for with the
  columns asked for; measure read a probe column; the probe's text names no cause. (The test used to check that the probe said there
  was none.)
- The text audit on `long-cable-pairs`, with the tools' texts: **0 marked** (46 examples, 32 words of preference and 2 lists of choices
  found, none marked; the words of preference are all in the instructions and answer formats that every brief shares).
- On a scratch copy of the page (port 8614, served from this branch): `ev_rdmaform.py` 38 of 38 (its expected order of the pause
  choices updated to the alphabetical one), `ev_rdmabrief.py`, `ev_rdmaflags.py`, `ev_rdmafix.py` pass, and a new `ev_rdmatask.py`
  (the task box, the agreement check through the page, the order of choices) 17 of 17.

**Two runs that touch step 4.** Step 2's check of the short share ran plan B's layout (seed 1, with the probe) with none: goodput_frac
0.971, no pause, no drop, the data queued for a server 217 KB on average and 490 KB at most (the drift of finding d, below the pause
point). That is row 3's seed 1. With timely: goodput_frac 0.004 (the four senders at about their lowest rate, 100 Mb/s each; not
looked into; plan C has no timely row). Nothing else of step 4 was run.

**Deployed, 2026-12-03, 21:04, tagged v2.11** (the operator's go, only while no session ran): the simulator's `fixes` fast-forwarded
to `probe` 9a374a3 and `~/rdma/ns3-rdma` rebuilt (its output for plan B's layout with none, probe included, byte for byte the branch
build's); on a scratch copy of this branch home, page and lean pass, and polish fails its parts 2 and 4 with the same lines as on main
(older than this branch: the header strip's items, font sizes 10 and 11 in `evidence_system.js`; left as they are); main fast-forwarded
to `self-incast` 7112103, the page's server restarted; on the live page home and the five RDMA form checks pass (`ev_rdmatask` without
the part that saves briefs); `test_rdma.py` 16 of 16 on the deployed tree. `rdma-sim/` is unchanged (the operator is asking Jakob), so
it lacks the probe (30a1745, 9a374a3).
