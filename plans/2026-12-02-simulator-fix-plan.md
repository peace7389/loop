# Plan: fix the RDMA simulator (faults A, B, C), for review

2026-12-02, evening. Nothing in this plan is built yet; no session is run by it.

**Background.** The review `2026-12-02-rdma-feedback-controls-review.md` found three faults in the simulator the long-cable
sessions run (Jakob's ns3-rdma-ooo with our changes; map in our words: `2026-12-02-ns3-rdma-code-summary.md`):

- **A** go-back-N: the receiver sends a NACK only when a packet arrives more than a reorder buffer past a gap, and the sender
  has no timer. With a window not larger than the buffer (DCTCP, HPCC), one drop stops a flow for good.
- **B** selective repeat: the sender is not held back by the receiver's buffer (packets beyond it are thrown away), a NACK
  resends only the first missing packet, and the receive timer restarts on every arrival. With a buffer smaller than the
  reordering, a flow crawls.
- **C** our routing: under plain adaptive routing only data packets are routed adaptively; feedback follows the per-flow hash
  over all four spines, so about half the flows within a site get their feedback over two 1000 km cables. Not under
  adaptive_short (its feedback stays on the short routes).

**What changed.** The operator sends no questions to Jakob, so the choices the review left to him are the operator's. And
the simulator cannot be rebuilt where it is: /research is over its quota (the lab's project: 6.2 TB against a 10 GB limit).
Sessions can still run (the built program is only read from there; results go to the home folder), but they would meet the
faults again. This plan fixes the faults first; the six form items and the repeat runs come after.

## 1. Move the simulator to the home folder

- Clone the private repository (github.com/peace7389/ns3-rdma-ooo, main `bdeed16`) to `~/rdma/ns3-rdma`, so the commit ids
  match GitHub; build it there (optimized; the tree is about 60 MB of history and 150 MB of build).
- `harness/rdma.py`: one line (the simulator's folder). The page server is restarted only when no session is running.
- The /research copy stays as it is (nothing deleted there without the operator's word).
- **Check**: rerun s074 r003 with the new build: the same numbers in metrics.json and summary.json.

## 2. Fault C: feedback routing becomes a setting

- Three values: **hash** (as before), **short** (feedback over the short routes only, as adaptive_short already does),
  **like data** (least-queued next hop, as data). Applies to plain adaptive; adaptive_short is already "short"; ECMP unchanged
  (hashing everything is what ECMP is).
- Code: the short-route table (`longcable.cc:807–822`) is built for plain adaptive too; the switch narrows feedback to it when the
  setting says so (`switch-node.cc:855–869`, our code).
- Why "short" is proposed as the default for new sessions: feedback is small and time-critical. "Like data" picks the uplink
  with the shortest data queue, at random among equal ones, so feedback would still often take a long uplink, per packet
  instead of per flow. Whether real fabrics route feedback adaptively was a question for Mark.
- New record: per flow, how many long cables its feedback crosses (summary.json), found at setup by asking each switch which next
  hop it gives the flow's acknowledgements ("like data": not fixed, not recorded). With "hash" this counts past runs exactly
  (two traffic sets: s069–s070 and s073–s074), which the review could only estimate ("about half").
- **Check**: s074 r002's settings with "hash" and with "short": under "short" no within-site flow's feedback crosses a long
  cable; the goodput of both, side by side.

## 3. Fault A: a sender timer, and a faster loss call at the receiver

- **Sender resend timer** (both resend modes; new): if the oldest unacknowledged byte has not moved for 67.1 ms
  (4.096 µs × 2^14, a card's timeout setting at 14) while data is outstanding, go-back-N goes back to it
  (`RecoverQueue`, `rdma-hw.cc:986`) and selective repeat resends it. A safety net: lost NACKs, lost last packets.
- **Receiver gap timer** (both modes; new): when a gap opens (a packet is held beyond the in-order point), note the time; if
  the gap is still open after the **loss threshold**, send a NACK (go-back-N: the sender goes back; selective repeat: see B).
  Arrivals that leave the gap open do not restart it.
- **Loss threshold**, one value per run, from the routing in use: the largest difference in one-way delay between two routes a
  flow's packets may take, plus 2 ms for queueing (at 32 MB a congested port queues about 1 ms before it pauses; a long
  cable's headroom holds about 0.7 ms more). Here: 12 ms under plain adaptive (10 µs or 10,000 µs routes), 2 ms under
  adaptive_short and ECMP. A setting, "auto" by default. Too short gives needless NACKs, which cost much under go-back-N.
- **NACK repeat**: a NACK for the same gap repeats no sooner than the longest round trip in the network (20 ms here), so the
  resend has time to arrive; today 500 µs. Also for go-back-N's existing NACK beyond the buffer (`rdma-hw.cc:935`).
- **Checks**: s074 r005's settings (adaptive, go-back-N, 65,536, HPCC; 8 flows stopped): after the fix none stops. One flow,
  one lost packet (a test flag drops the n-th data packet): repaired in about the loss threshold plus one round trip; with the
  gap timer off, by the sender timer (about 67 ms); the last packet lost: by the sender timer.

## 4. Fault B: selective repeat held to the receiver's buffer, whole gaps resent

- **The sender is held to the receiver's reorder buffer**: a second limit beside the window, checked where the window is
  (`rdma-queue-pair.cc:221`): no more unacknowledged packets than the buffer holds. Nothing is thrown away at the receiver any
  more. Consequence: a flow moves at most one buffer per round trip, **even without loss**: 8,192 × 1,000 bytes per 10 ms is
  about 6.5 Gb/s, a quarter of a 25 Gb/s link between sites; 65,536 is no limit at 10–20 ms. IRN sizes its sender limit and
  receiver bitmap to the path's capacity; Falcon-like designs bound the window by the bitmap (less sure). So the reorder capacity is the
  number that decides selective repeat over 1000 km, and it is now the operator's figure (the form's 8,192 was a placeholder
  for Jakob).
- **A NACK names where the first gap ends** (like a TCP SACK block: one more number in the NACK) and the sender resends the
  whole gap at once, plus what the 64-packet map shows missing after it. With the map alone a burst of lost packets wider
  than 64 would need one round trip per 64 packets (a 1,000-packet burst: 16 round trips, 160–320 ms; the measured part is
  200 ms). Changes `ProcessSack` (`rdma-hw.cc:998`), which today resends only the first missing packet.
- **The receive timer**: the gap timer of fix A does the fast work. The existing silence timer (a NACK after silence,
  `rdma-hw.cc:601–608`, `686`) stays for a lost last packet, at 67.1 ms like the sender's (the review's item 1), not 2 ms.
- **Check**: s074 r010's settings (adaptive, selective repeat, DCQCN) with a reorder buffer of 8,192: before the fix the flows
  crawl; after it nothing is thrown away at the receiver and each flow is near one buffer per round trip.

## 5. Checks across the fixes

- **No change where nothing went wrong**: s074 r003 (adaptive_short, go-back-N, DCQCN; no drop, reordering at most 86 packets)
  with every fix on: the same numbers (no timer should fire).
- **All short**: every fix on, all cables 1 km: about 1.0 of the fair share (the review's "what the plan misses").
- Each check runs the program directly (not a session), before and after, same seed: about 12 short simulations of about
  2 minutes each. Results go into this file.

## 6. Settings, the form, the records

- `harness/rdma.py`: **feedback routing** (hash / short / like data) and **the card's loss recovery** (as received / fixed),
  with its values shown beside it (sender timer 67.1 ms, loss threshold auto, NACK repeat auto). The program keeps one flag
  per fix, so each check can switch one at a time.
- Saved briefs and past sessions run exactly as before ("hash", "as received"). When the form loads a brief for a new
  session it selects "short" and "fixed" and says so; changing them back gives the saved brief.
- Proposed: the AI may not change these two (they are how the card and the fabric behave, not tuning knobs); the operator sets
  them on the form.
- The changes to the simulator go to the private repository (a branch, then main); the harness to this repository.

## 7. Order and time

1. Move (about 30 minutes, most of it the build).
2. C, then A, then B, each with its checks; then section 5's checks.
3. The settings and the form; the page checks; deploy at the operator's word.
4. Then the review's six form items; then the repeat runs, with the operator's word.

About 3–4 hours of work for 1–3, most of it A and B (the card's resend logic; the least certain part).

## 8. Choices for the operator (were Jakob's), with the proposal

1. Selective repeat held to the receiver's buffer, so a flow moves at most one buffer per round trip: **yes**.
2. The reorder buffer's pre-filled figure on the form: 8,192 stays a placeholder; with fix B it caps selective repeat between
   sites at about 6.5 Gb/s.
3. Loss threshold: **largest route-delay difference + 2 ms** (12 ms here under plain adaptive).
4. NACK repeat: **one longest round trip** (20 ms here).
5. Timers: **67.1 ms** for the sender and for the silence timer.
6. Feedback routing for new sessions: **short**.
7. The AI may not change feedback routing or loss recovery: **yes**.

Not in this plan: DCQCN's timers against 10–20 ms round trips, lossless/lossy (the review's item 1, next), bit errors on
long fibre, more than one seed.
