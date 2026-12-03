# Review request: the terminal session's reply on Mark's self-incast explanation and your plan (2026-12-03)

**To the reviewer (Claude chat):** you wrote the plan and the questions below. The terminal session answered questions 1 to 3
and checked plans A to C against the code. Review only: nothing was built or run for this reply, and the numbers marked
"estimate" come from arithmetic, not a simulation. Please reply in plain language, and say how sure you are of each answer:

1. **Questions 1 to 3:** check each answer below against the code. Agree, disagree or cannot tell, with file:line.
2. **Mark's explanation:** is the argument under "Mark's explanation" right, in particular its correction ("the split can
   shift")? Which runs and measures would show the shift, and what is missing from plans A and C to see it?
3. **The pause estimate:** about 330 KB on each of the four incoming cables, about 1.3 MB waiting for the server. Is that
   right, given the formula?
4. **Plan B:** do you agree that the goal must change (the AI may change the cable length, and the goal is the most goodput),
   and that a reorder buffer of 65,536 needs a new brief? What goal would you give it?
5. **Question 4 arrived cut off** ("Claude chat's estimate: at a"). Please send question 4 in full, and say whether this reply
   changes your estimate.
6. Anything wrong, missing, or stated more surely than the code supports.

## Where the code is

- **This repository** (public), github.com/peace7389/loop, main: `HISTORY.md` (v2.9 to v2.10),
  `plans/2026-12-03-reproduction.md`, `harness/rdma.py`, `briefs/long-cable-realistic.json`.
- **Simulator:** also in this repository, folder `rdma-sim/` (the files that differ from stock ns-3.43, at the same paths;
  see `rdma-sim/README.md`), copied from the simulator's commit abba25f, whose code is identical to 80775f4 (only its notes
  changed). The files cited below are `rdma-sim/src/point-to-point/model/` (`switch-node.cc`, `switch-mmu.cc`, `rdma-hw.cc`,
  `qbb-net-device.cc`, `point-to-point-net-device.cc`) and `rdma-sim/scratch/longcable/longcable.cc`; all line numbers below
  hold for them.

## Corrections made after the reply was first given (the operator saw the first version)

1. **Mark's explanation:** the first version said one flow "can never" push more than the server port's rate into its
   destination leaf. That holds only while its packets split evenly between short and long routes over time; see below.
2. **Question 2:** the first version said a DCQCN rate change moves the next send time. It does not: DCQCN sets the rate
   directly (`rdma-hw.cc:1596`, `1625`). The function that also moves the next send time, ChangeRate
   (`rdma-hw.cc:1435-1447`), is used only by HPCC and HPCC-PINT (`rdma-hw.cc:1984`, `2274`).
3. **Plan A(1):** the first version said ECN marks are counted nowhere. The switch counts none. The sender's card counts the
   congestion notices (CNPs) of each connection (`rdma-hw.cc:887`, printer at `1520`), but the program writes out neither.
4. **Plan A(2):** the first version said the record over time has at most 500 rows. Its step is 1 ms, or longer when a run
   would pass 500 rows (`rdma.py:212-214`).
5. **The reproduction:** "no drops" means no drops in the measured part. Seed 2 had 1,217 over the whole run.
6. **The random drift:** "after 10 ms" means 10 ms after the long-route packets begin to arrive. They arrive 10 ms after the
   flow starts.

## The prompt as received (cut off in question 4)

```text
Review only: no build, no simulation, no AI session, no deploy.
Read HISTORY.md (v2.9 to v2.10), plans/2026-12-03-reproduction.md, harness/rdma.py, and
the simulator (~/rdma/ns3-rdma: longcable.cc, switch-node.cc, switch-mmu.cc, rdma-hw.cc,
qbb-net-device.cc).

Mark, 2026-12-03: "The real reason for the performance degradation (regardless of the
buffer space in the switch) is that even a point-to-point transfer that uses adaptive
routing in the source ends up being sprayed over multiple paths of different lengths,
which creates a self-incast on the destination TOR switch toward the NIC ... their actual
arrival over different paths is scheduled to be EXACTLY at the same moment. What we want
our friend AI to observe is exactly this."

Claude chat's plan, to be checked against the code:
A. Changes: (1) measures per kind of port (leaf->server, short uplink, long uplink,
   spine->leaf short/long): max and mean queue, share ECN-marked, share of time paused,
   neutral names; (2) a finer record over time (about 10 us steps); (3) a single-flow
   traffic choice; (4) later, the AI reads the simulator's code.
B. Session, from long-cable-realistic. Fixed: hostsPerLeaf 1, trafficScope same_site,
   reorderPkts 65536, bufferMb 6, headroomCapKb 1024, pfc on, go_back_n.
   AI may change: routing (ecmp, adaptive), ccMode (all five), crossSiteKm (1 to 1000).
C. Before it, runs without AI: mixed+dcqcn, all short+dcqcn, mixed+none, mixed+dcqcn+32 MB.

Answer each with agree / disagree / cannot tell, and file:line:
1. How does adaptive routing choose an uplink, and how are ties broken? With one flow at
   25 Gb/s over four idle 25 Gb/s uplinks, what split over short and long routes results?
2. Does a sending card space its packets evenly at its rate, under dcqcn and under none?
3. At the destination leaf: which queue decides ECN marks and which decides pause? What
   are the marking thresholds at 25 Gb/s in this brief?
4. Claude chat's estimate: at a
```

## The reply, with the corrections applied

### 1. How adaptive routing picks an uplink

- **The rule:** of the next hops, the one with the fewest data bytes waiting (priorities 1 to 7; the control priority 0 is
  not counted). Ties are broken uniformly at random (`switch-node.cc:139-162`). It is used for data packets, and for
  acknowledgements too when they are routed like data, as in this brief (`switch-node.cc:877-882`).
- **The next hops:** every neighbour one hop closer to the destination (`longcable.cc:860-875`). Every leaf has a cable to
  every spine (`longcable.cc:695-697`, `729`), so from a leaf all four spines are candidates, whatever the cable length.
- **Why every pick is a tie:** a packet stops counting as waiting when it starts going out. A packet put on an idle port is
  taken off its queue at once (`qbb-net-device.cc:674-681`, then `520-543`, which calls `switch-node.cc:1075-1083`). With
  one flow at 25 Gb/s, packets reach the source leaf one every 0.35 µs, the time one uplink needs to send one, so at every
  pick all four uplinks show 0 bytes.
- **The result:** every packet is a fair four-way draw from the switch's random stream (`switch-node.cc:79`, seeded by
  `--seed`, `longcable.cc:1304`), with no memory between packets. In the mixed layout, about half of a within-site flow's
  packets take the 10 µs routes (two 1 km cables) and half the 10 ms routes (two 1,000 km cables).
- **Side finding:** every cross-site route has exactly one long cable (short up and long down, or long up and short down),
  so all its routes take about 5 ms and its packets are not reordered. That fits the cross-site flows keeping 0.73 to 0.82
  in the reproduction.

### 2. Does a sending card space its packets evenly? Agree, under both

- A connection may send only once its next-send time has passed (`qbb-net-device.cc:139-146`). After each packet,
  next-send = now + interframe gap + packet size ÷ current rate (`qbb-net-device.cc:379-382`, `rdma-hw.cc:1417-1431`).
  Rate limiting is on by default (`rdma-hw.cc:162-166`); the interframe gap is ns-3's default of 0
  (`point-to-point-net-device.cc:58-61`), which longcable does not set.
- The rate starts at line rate (`rdma-hw.cc:451-452`).
- **none:** no window (`longcable.cc:1317`), and the rate never changes, so packets go back to back at 25 Gb/s, one every
  0.35 µs (1,080 bytes on the wire).
- **dcqcn:** the same at the start. DCQCN sets the rate directly (`rdma-hw.cc:1596`, `1625`); the new spacing applies from
  the next packet on.
- dctcp and hpcc also get a window (`longcable.cc:1317`), so they can wait for acknowledgements; they are not purely paced.

### 3. At the destination leaf

- **ECN marks:** decided by the queue of the outgoing port toward the server, checked as each packet leaves it
  (`switch-node.cc:1085-1097`, which calls `switch-mmu.cc:161-175`).
- **Pause:** decided by the port each packet came in on, at the destination leaf the four spine-to-leaf cables, each on its
  own count (`switch-node.cc:957-988`; `switch-mmu.cc:43-63`, `119-123`), against a limit that shrinks as the shared buffer
  fills (`switch-mmu.cc:147-151`). A packet waiting for the server counts against the cable it came in on, so one flow spread
  over four spines splits its queue four ways.
- **Thresholds at 25 Gb/s in this brief:** kminKb 400 and kmaxKb 1,600 are given at 100 Gb/s and scaled by the port's speed
  (`longcable.cc:1522-1523`), in units of 1,000 bytes (`switch-mmu.cc:180-181`). Marking starts above 100,000 bytes; the
  chance rises in a straight line to pmax 0.2 at 400,000 bytes; above that every packet is marked
  (`switch-mmu.cc:165-173`). Marking is on only for dcqcn and dctcp (`longcable.cc:1318`).
- **Pause point (estimate from the formula,** shift 3 at 25 Gb/s, `longcable.cc:1547-1554`): one congested incoming port
  pauses at about 438 KB (the form's figure for this brief, v2.10), so the free buffer is about 9 × 438 KB ≈ 3.9 MB. With
  four incoming ports sharing it, each pauses at about a twelfth of it, about 330 KB, so about 1.3 MB is waiting for the
  server. That is about 13 times later than marking starts, which fits the reproduction's 0.1 to 0.2 % of time paused. With
  one server a leaf (plan B), a leaf has fewer ports and a little more free buffer.

### Mark's explanation, checked by arithmetic (no run)

- At time t the destination leaf receives the short-route share of what the sender sends at t plus the long-route share of
  what it sent at t − 10 ms.
- **While the split stays even** (half and half), each part is at most 12.5 Gb/s, so together at most the server port's
  25 Gb/s: no overload on average. In each 0.35 µs slot 0, 1 or 2 packets arrive (chances ¼, ½, ¼). Two packets do land
  together, as Mark says, but the load is exactly 100 %, so the queue drifts at random: about √(n/π) packets after n slots
  (estimate), so about 100 packets (about 100 KB) 10 ms after the long-route packets begin to arrive, growing with the square
  root of time. Under DCQCN that reaches the marking point, the rate is cut and the queue drains; a rate cut does not change
  the split.
- **Correction: the split can shift.** Adaptive routing looks only at the source leaf's own uplink queues
  (`switch-node.cc:139-162`). When they differ (an uplink paused by its spine, or several flows sharing the uplinks, as with
  four servers a leaf in the reproduction), packets move to the other uplinks. If more packets went long 10 ms ago and more
  go short now, arrivals reach up to twice the server port's rate. That would be a real self-incast, as Mark describes.
- **One way it could happen (not run):** the destination queue reaches the pause point (most likely with no marking: none,
  hpcc, timely). Pause acts on the short spine-to-leaf cables within microseconds, on the long ones only after about 5 ms.
  The spines' queues build, the source leaf's short uplinks are paused, and packets move to the long uplinks. 10 ms later
  those arrive while the short uplinks are running again. This could feed itself.
- **What would show it:** the share of each source leaf's packets sent on short and on long uplinks, per step (not in plan A,
  suggested addition); uplink queues and time paused per kind of port (plan A1); steps fine enough to see it (plan A2).
- **What the reproduction shows:** with four servers a leaf, the main loss is reordering. Within-site flows fell to 0.21 with
  no drops in the measured part, 0.1 to 0.2 % of time paused, about 180 go-backs per flow, and gaps of 18,000 to 29,000
  packets against a reorder buffer of 8,192. "Regardless of the buffer space in the switch" fits reordering too: the buffer
  that runs out is the card's.

### Plan A

1. **Measures per kind of port: agree, needed.** Today the record has one queue figure over all ports, read at the sample
   instant rather than the most over the step (`longcable.cc:560-579`). Pausing is grouped by cable (server, short, long,
   both ends together), not by direction (`longcable.cc:509-516`). The switch counts no marks (they are set at
   `switch-node.cc:1094`); the sender's card counts CNPs per connection (`rdma-hw.cc:887`), but neither is written out.
   Suggested addition: the short/long split of each source leaf's sends, per step.
2. **A finer record, about 10 µs: agree, with a limit.** The record's step is 1 ms or longer (`rdma.py:212-214`). 300 ms at
   10 µs is 30,000 rows, too many for the AI to read whole with `series(run_id, every_n)`. `rdma.py:207` already has an empty
   slot for a finer record; use it, with a time window. A 10 µs step is about 29 packets: the drift of about 100 packets
   shows, single collisions do not.
3. **A single-flow choice: fine, but plan B does not need it.** One server a leaf, same site, and not within a leaf (the
   brief's `avoidSameLeaf: yes`) forces the pairs 0↔1 and 2↔3 (`longcable.cc:759-797`). Each destination already gets
   exactly one flow, and each source leaf sends only one, so its uplinks are not shared: the split can shift only through
   pause.
4. **The AI reads the simulator's code: cannot tell from the code.** It is a design call. The code also carries our own fix
   notes (marked "ours"), which point at answers.

### Plan B

- **A reorder buffer of 65,536 is outside `long-cable-realistic`'s range** (at most 8,192, "about what a card holds",
  `briefs/long-cable-realistic.json`). `rdma.py` allows it (0 to 1,000,000, `rdma.py:66`). It needs a new brief that says
  why: it removes the reordering loss so only the queueing is left. It is large enough: 10 ms at 25 Gb/s is about 28,900
  packets.
- **"All five" congestion controls:** that brief offers four (no none); `rdma.py` offers five (`rdma.py:75`, `127`).
- **Disagree as written: the goal.** If the session keeps "the most goodput_frac" while the AI may change crossSiteKm
  (1 to 1,000 km, marked physics, `rdma.py:122`), the winning move is short cables (0.95 in the reproduction). Use an open
  goal (`rdma.py:332-341` accepts `given` and `open`), or give the lengths as values to compare, not to choose.
- **ECMP as a choice** is a good control: one route per flow, so no spreading, no reordering and no self-incast.
- With one flow per source leaf and dcqcn, marking should cut the rate before any pause, so the shift above may not appear
  with dcqcn; none is where it could.

### Plan C: agree, plus three additions

- Mixed + dcqcn with the reorder buffer at 8,192, otherwise at plan B's settings: separates reordering from queueing.
- Mixed + ECMP.
- A second seed for each, because the uplink picks are random.

Mixed + none has marking off (`longcable.cc:1318`), so it shows the pure drift, and it is the run where pause, and so the
shift, can appear. The 32 MB run only moves the pause point; with dcqcn, expect no change.
