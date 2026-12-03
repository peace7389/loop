# What this repository is

A copy for reading and review (for example by Claude chat); this repository (peace7389/ns3-rdma-ooo) is private. The RDMA
model is Jakob Krebs' work (ns3-rdma-ooo). On 2026-12-03, at the operator's decision, the files that differ from stock ns-3.43
(his RDMA model and our changes) were also put in the public repository github.com/peace7389/loop, folder `rdma-sim/`, which
its `snapshot.sh` keeps up to date.

- The first commit is Jakob's ns3-rdma-ooo exactly as received: a GitHub archive of his commit `eac797c` (ns-3.43 with an
  RDMA model of the HPCC/SimAI lineage: RdmaHw, QbbNetDevice, SwitchNode, SwitchMmu; go-back-N or selective repeat; a receiver
  reorder buffer).
- The 8 commits after it are our changes for the long-cable experiments, which the harness of github.com/peace7389/loop
  (`harness/rdma.py`) runs:
  - a node's type initialised (a plain node's type was never set);
  - fat-tree adaptive routing in `SwitchNode`: each data packet takes the uplink with the fewest bytes queued (random among
    ties); everything else (ACKs, NACKs, congestion notifications) still follows the per-flow hash; drop counters;
  - `scratch/longcable/longcable.cc`: builds the fat tree and the traffic, every setting a flag; writes metrics.json,
    series.csv, summary.json, flows.csv, ports.csv;
  - routing `adaptive_short` (`--shortSlackUs`) and the true size of the gaps.

## Commit ids

Before the upload the author's address was changed (the files are identical, commit by commit), so the ids differ from the ones
our notes in peace7389/loop name:

| our notes | here | |
|---|---|---|
| 59360f1 | 346810f | Jakob's ns3-rdma-ooo as received |
| 1274a1d | bc7b9fc | node type initialised |
| c442eee | c39f74c | fat-tree adaptive routing, drop counters |
| 31fddca | 2b7844c | scratch/longcable |
| 2a5d428 | 39c1101 | longcable: 2 GB flows, controls |
| 3253cee | 84492fc | longcable: every setting a flag, summary.json |
| 5b40628 | 0915f21 | longcable: metrics.json and series.csv |
| a6ba461 | 011648b | longcable: the record's last row |
| 01a9ff9 | b7dc5d0 | longcable: adaptive_short, the true gaps |

## The faults (2026-12-02)

`plans/2026-12-02-rdma-feedback-controls-review.md` in peace7389/loop: fault A (go-back-N has no sender timer and NACKs only a
gap wider than the reorder buffer), fault B (selective repeat when the reorder buffer is overrun), fault C (feedback follows the
per-flow hash: our routing code).

## Our fixes (2026-12-02, branch `fixes`; plan: `plans/2026-12-02-simulator-fix-plan.md` in peace7389/loop)

**The loss recovery of this simulator is modified by us** when `--lossRecovery=ours` (RdmaHw attribute `LossFix`). With the
program's defaults (`as_received`, `--feedbackRouting=hash`) every result is the same as before: s074 r003 rerun with every fix
on but feedback as before gives identical metrics.json and series.csv.

- **A** (rdma-hw.cc): a sender resend timer (`SenderRtoNs`, 67.1 ms = 4.096 us x 2^14): runs while something is unconfirmed,
  restarts when snd_una moves; go-back-N goes back, selective repeat resends the oldest unconfirmed packet (`ArmSenderTimer`,
  `SenderTimerFired`). A receiver gap timer (`LossThresholdNs`, 20 ms): a gap older than this, counted from the arrival of the
  first segment held beyond it, is reported; arrivals that leave it open do not restart it; a report for the same gap repeats no
  sooner than `NACKGenerationInterval` (`UpdateGapTimer`, `GapTimerFired`; arrival times in RdmaRxQueuePair::m_reorderArr). A
  go-back-N sender ignores a stale report (older than snd_una, or a repeat of its last go-back's within one base RTT).
- **B** (rdma-hw.cc, rdma-queue-pair.cc): a report names the whole first gap; a plain SACK map never has bit 0 set (that segment
  is the missing one), so bit 0 set means "the first gap is (map >> 1) packets long" when its end lies beyond the map: the
  header keeps its size. The sender resends the whole first gap (up to the first held segment; with nothing held, everything
  unconfirmed), skipping segments sent within the loss threshold (`ResendGap`). Optionally (`HoldSender`, reorder buffer above
  0) the selective-repeat sender never has more in flight than the receiver's reorder buffer (`RdmaQueuePair::m_holdBytes`, in
  `IsWinBound`). With ours the selective-repeat silence timer (`RtoNs`) is the sender timer's value.
- **C** (switch-node.cc, ours): `SetFeedbackRouting`: 0 hash (as before), 1 like data, 2 short routes (the short table is then
  built for plain adaptive too, longcable.cc).
- Records (longcable.cc): summary.json `loss_recovery` (mode, gap reports, sender timeouts, stale reports ignored, gaps closed
  by age) and `feedback_routing`; per flow `feedback_long_per_pkt` (long cables its feedback crossed per packet) and
  `max_gap_age_ms`; run_info.txt says which loss recovery ran. Checks only: `--testDropFlow`, `--testDropPkt` (one packet dropped
  at the flow's first switch, its repair time in run_info.txt; SwitchNode::s_dropHook).
- The loss threshold was 12 ms in the plan (route difference 10 ms + 2 ms): measured with the gap timer off, gaps from
  reordering alone stayed open up to 11.8 ms (feedback like data) and 15.9 ms (feedback by hash, DCQCN), and under HPCC with
  feedback by hash 38,763 gaps lasted 12-20 ms; none 20-60 ms; real losses above 60 ms. So 20 ms.
- **The sender stall** (found in Claude chat's review of the build, 2026-12-02): `RdmaQueuePair::Acknowledge` moves snd_una but
  never snd_nxt. After a go-back (snd_nxt = snd_una) the receiver may hold the rest, so one cumulative ACK confirms beyond
  snd_nxt; then `GetOnTheFly` (unsigned snd_nxt - snd_una) wraps, `IsWinBound` stays true and the sender timer sees nothing
  unconfirmed: the flow stops for good (windowed congestion control: HPCC, DCTCP). With ours, ReceiveAck sets snd_nxt = snd_una
  when an ACK passes it. Counted in both modes (counting changes nothing): per flow `go_backs` and `ack_past_next` in
  summary.json. As received, s074 r005 gives the same numbers as before and counts 0 of each (its 8 stopped flows are fault A).
- **Lossy mode** (2026-12-03, the operator's decision): `--pfc on | off | off_long`. Off: no port sends or obeys pause frames
  (`QbbEnabled` false on both ends of the cable; as received the attribute gated only the receipt of pause frames, now also their
  sending, as its description says) and its headroom is 0, so the whole buffer is shared and a port over its share drops
  (SwitchMmu's ingress admission). off_long: the same on the long cables only. Default on: s074 r003 rerun gives identical
  metrics.json and series.csv. `scratch/longcable/repro.py`: the reproduction runs (brief long-cable-realistic).
