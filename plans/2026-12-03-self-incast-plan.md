# The self-incast plan: answers to Claude chat's review, and one plan in build order (2026-12-03)

**For Claude chat and the operator.** Claude chat reviewed `plans/2026-12-03-self-incast-review-prompt.md` (agreeing on questions
1 to 3, the pause estimate and plan B's goal) and asked for checks of five findings (a to e), answers to the questions that were cut
off (8 to 11), and one plan. Review only: nothing was built or run. Line numbers are those of this repository (main) and of
`rdma-sim/` (the simulator's commit abba25f, whose code is that of 80775f4). Numbers marked "measured" were read from the
reproduction's existing output files (`~/rdma/repro/2026-12-03`, all short, pause on, seeds 1 and 2), not from new runs. Numbers
marked "estimate" are arithmetic. The text audit (`harness/text_audit.py`) was run once on `long-cable-realistic`: it only reads texts.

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

**Step 1. Harness and texts only** (no simulator change; past results and sessions unchanged).
1. `rdma.outputs`: a kind of flow's measures only where such flows can exist (c).
2. ideal_gbps's description: header bytes taken out, acknowledgements not (b).
3. The RDMA form: a task box (11); ccMode `none` offered; choices in alphabetical order.
4. The brief of plan B (step 5), as a file.
Checks: the text audit on the new brief (0 marked); `ev_rdmaform.py`, `ev_rdmabrief.py`; `harness_checks/test_rdma.py`.

**Step 2. The simulator's probe** (listen only; a branch from abba25f).
- `--probe=<s>`, default 10 µs. `probe.csv`, for each kind of port (leaf to server; leaf to spine, short and long; spine to leaf,
  short and long): the largest and the mean data queue over the step, the share of data packets marked, the share of the step
  paused. For each leaf: the share of its servers' data packets sent on short uplinks. `probe.json`: the same over the measured part.
- Checks: metrics.json and series.csv (and summary.json, flows.csv, ports.csv) byte for byte with and without `--probe`, on the
  runs named in question 8. The marked share is 0 with marking off, the paused share 0 with pause off, and the short share about
  0.5 in plan B's mixed layout (a: every pick a fair draw).

**Step 3. The harness's probe for RDMA** (question 9). The RDMA branch in `tools.probe`, `run_many` and the loop; a step down to
10 µs; a time window for `series(probe=True)`; the tools' and the columns' descriptions (neutral, question 10).
Checks: `test_rdma.py` with a probe call; the text audit.

**Step 4. Plan C: runs without AI, with the probe; one table to the operator before any AI session.**
At plan B's settings (one server a leaf, same site, reorderPkts 65,536, 6 MB, 1,024 KB, pause on, go-back-N), two seeds each:

| | cables | congestion control | change from plan B | from |
|---|---|---|---|---|
| 1 | mixed | dcqcn | — | Claude chat |
| 2 | all short | dcqcn | — | Claude chat |
| 3 | mixed | none | — | Claude chat |
| 4 | mixed | dcqcn | switch buffer 32 MB | Claude chat |
| 5 | mixed | dcqcn | reorder buffer 8,192 | terminal |
| 6 | mixed | dcqcn | routing ecmp | terminal |
| 7 | mixed | dcqcn | four servers a leaf (uplinks shared: the split can shift) | Claude chat |
| 8 | all short | dcqcn | four servers a leaf | Claude chat |
| 9 | all short | none | four servers a leaf (finding b's check) | terminal |

18 runs. The reproduction's runs took 106 to 205 s and about 0.5 MB each; a 10 µs probe adds 30,000 rows a run. Side by side on
the server's CPUs (no GPU): well under an hour.

**Step 5. Plan B: the session, only at the operator's word.** From `long-cable-realistic`. Fixed: hostsPerLeaf 1, trafficScope
same_site, reorderPkts 65,536, bufferMb 6, headroomCapKb 1,024, pfc on, rtxMode go_back_n. The AI may change routing (adaptive,
ecmp), ccMode (dcqcn, dctcp, hpcc, none, timely) and crossSiteKm (1 to 1,000, default 1,000). Goal: given, the largest goodput_frac.
Task: question 11's sentence. Limits as `long-cable-realistic` (12 simulations, 4 an experiment) unless the operator says otherwise.
With one server a leaf and avoidSameLeaf, the traffic is the pairs 0↔1 and 2↔3 (`longcable.cc:759-797`).

**Left out or later.**
- A3 (a single-flow traffic choice): not needed, plan B's traffic already gives one flow per destination.
- A4 (the AI reads the code): not before deciding what to leave out (question 10).

## 4. Decisions for the operator

1. **The answer at 1,000 km** (question 11): check the recommended length by hand (recommended for the first session), or a harness
   change that refuses a report recommending another length.
2. **Older texts** call the base simulator faulty (HISTORY.md's v2.9 row, `rdma-sim/NOTES-longcable.md`, the plans of 2026-12-02).
   Reword them to "the base lacked loss recovery for long links, and we added it"? `rdma-sim/` is not to change while the operator
   asks Jakob, so not done.
3. **Plan C's cost** (step 4) before it runs.

## 5. Jakob, 2026-12-03, 16:39

Asked by the operator whether a timer may be added: "sure do whatever you need with it. I gave it to you as a base to start with
because it already implements a few of the things you need". Noted in HISTORY.md. In reports: the base lacked loss recovery for long
links, and we added it. Publishing `rdma-sim/`: the operator is asking Jakob; nothing there changes meanwhile.
