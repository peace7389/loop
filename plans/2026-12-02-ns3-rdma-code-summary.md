# The RDMA simulator, as a map (for review)

2026-12-02. The simulator the long-cable sessions run is Jakob's ns3-rdma-ooo with our changes. Its code is in the **private**
repository github.com/peace7389/ns3-rdma-ooo (main `bdeed16`): it is Jakob's unpublished work and stays private. This file
describes it **in our words, with no code from it**, so that a reviewer who cannot open that repository can follow the faults in
`2026-12-02-rdma-feedback-controls-review.md`. Line numbers are those of `bdeed16`.

## 1. What it is

- **ns-3.43** with an **RDMA model of the HPCC lineage** (Alibaba's HPCC simulator, later SimAI): a network card model (`RdmaHw`),
  ports with priority queues and PFC (`QbbNetDevice`), switches (`SwitchNode`) with a shared-buffer memory manager (`SwitchMmu`),
  congestion controls DCQCN, HPCC, TIMELY and DCTCP.
- **Jakob's additions** ("ooo", out of order): two ways to resend, go-back-N or selective repeat; a receiver reorder buffer that
  holds packets arriving ahead of a missing one; for selective repeat a 64-packet map of what is held, sent with every ACK and NACK,
  and a receiver timer; routing schemes for a torus (spray, adaptive, lease, and others).
- **Our additions** (8 commits): a node-type fix; adaptive routing for a fat tree; the program `scratch/longcable/longcable.cc`;
  the routing variant `adaptive_short` and the true size of the gaps.
- **How the harness uses it**: `harness/rdma.py` (in this repository) turns each setting into one command-line flag, runs the
  program, and reads `metrics.json` and `series.csv` (what the AI sees) and `summary.json`, `flows.csv`, `ports.csv` (for people).

## 2. The files that matter

| file (lines) | what it holds |
|---|---|
| `src/point-to-point/model/rdma-hw.cc` (2,051) | the network card: connections (queue pairs), sending, receiving, ACK and NACK, resending, congestion control |
| `src/point-to-point/model/rdma-queue-pair.cc` (365) | one connection's state: the sender's next byte and oldest unacknowledged byte, its window, what is outstanding; the receiver's in-order point and reorder buffer |
| `src/point-to-point/model/qbb-net-device.cc` (979) | a port: its queues, PFC pause and resume, which connection sends next |
| `src/point-to-point/model/switch-node.cc` (1,276) | a switch: choosing the outgoing port (routing), admission to its memory, PFC, ECN |
| `src/point-to-point/model/switch-mmu.cc` (208) | a switch's shared buffer: reserve, headroom, the pause threshold, drops, ECN marking |
| `scratch/longcable/longcable.cc` (1,547) | our program: builds the fat tree and the traffic, sets every option, writes the outputs |

## 3. The path of one data packet

1. **Sending card.** `GetNxtPacket` (rdma-hw.cc:1141) makes the next packet. The port (`DequeueAndTransmit`, qbb-net-device.cc:347)
   lets a connection send when it has data and its window is not full, or when it has a resend waiting: resends do not count
   against the window (qbb-net-device.cc:136–140). "In flight" is the next byte minus the oldest unacknowledged byte
   (rdma-queue-pair.cc:215); the window is full when in flight reaches it (rdma-queue-pair.cc:221). Only DCTCP and HPCC use a window
   here (longcable.cc:1191), sized from the round trip of the flow's longest path; the congestion control sets the rate.
2. **Each switch.** `SwitchReceiveFromDevice` (switch-node.cc:1051) and `GetOutDev` (switch-node.cc:842) choose the outgoing
   port: normally a hash of the flow over the routing table's next hops. With our fat-tree adaptive routing
   (`GetOutDevFatTreeAdaptive`, switch-node.cc:130), **data packets only** (switch-node.cc:865–869) take the uplink with the fewest
   bytes queued, at random among ties; ACKs, NACKs and congestion notifications keep the hash. Under `adaptive_short` every
   packet's choice, feedback too, is first narrowed to the next hops on short routes (switch-node.cc:855–861; the table is built
   in longcable.cc:807–822: toward a server of its own site a leaf keeps only the two spines of its site).
   Memory (switch-mmu.cc): a packet is dropped only when its port's headroom is used up and the port's use of the shared buffer is
   above the threshold (`CheckIngressAdmission`, :44); the threshold is the free shared buffer divided by 2^pfcShift (:148); a port
   asks for a pause when it reaches the threshold or uses headroom (:119); ECN marking between kmin and kmax (:161).
   PFC: the switch sends PAUSE through the port (`SendPfc`, qbb-net-device.cc:685, sent whatever `QbbEnabled` says); the port at the
   other end obeys it only when its `QbbEnabled` is true (checked on receipt, qbb-net-device.cc:598, 623).
3. **Receiving card.** `ReceiveUdp` (rdma-hw.cc:568) asks `ReceiverCheckSeq` (rdma-hw.cc:878):
   - the expected packet: the in-order point moves on and drains what the reorder buffer holds; an ACK goes back now and then;
   - a later packet that fits in the reorder buffer: kept, **no message** (so reordering is not taken for loss);
   - a later packet that does not fit: **not kept**, and a NACK goes back, at most one per NACK interval (500 µs) for the same gap.
   ACK and NACK carry the in-order point (rdma-hw.cc:621); under selective repeat they also carry the map of the next 64 packets
   held (rdma-hw.cc:633–644). Selective repeat only: a receive timer, restarted on **every** arrival (rdma-hw.cc:601–608), sends a
   NACK after a silence of `RtoNs` (rdma-hw.cc:686).
4. **Sending card gets the ACK or NACK** (`ReceiveAck`, rdma-hw.cc:761). The oldest unacknowledged byte moves to the in-order point
   (rdma-queue-pair.cc:194). Go-back-N: a NACK sends the sender back to the gap (`RecoverQueue`, rdma-hw.cc:986). Selective repeat:
   `ProcessSack` (rdma-hw.cc:998) notes what the map says is held, and a NACK resends **only the first missing packet**
   (`QueueForRetransmit`, rdma-hw.cc:992). **No sender timer exists** (a comment at rdma-hw.cc:1023 names one).
   Congestion control then reacts: DCQCN to congestion notifications (rdma-hw.cc:1344), HPCC to the load reports carried by ACKs
   (rdma-hw.cc:1526, 1541), TIMELY to delay, DCTCP to marked ACKs.

## 4. Where the three faults sit

- **A** (step 3 + step 1 + no sender timer): a NACK comes only for a gap wider than the reorder buffer; with a window not larger than
  the buffer the gap never gets that wide; nothing times out. One drop stops the flow for good.
- **B** (selective repeat; steps 1, 3, 4): the sender is not held back by the receiver's buffer, packets beyond it are thrown away,
  each NACK repairs one packet, and the receive timer cannot fire while packets keep arriving. With a buffer smaller than the
  reordering, a flow crawls (repairs every ~10.5 ms).
- **C** (step 2, our code): under plain adaptive, feedback follows the per-flow hash over all four spines, so for 6 of the 8
  flows within a site (counted 2026-12-02) it crosses two 1000 km cables, for the whole run. Not under `adaptive_short`: its feedback is hashed over the
  short routes only.
- Evidence, counts and the proposed fixes: `2026-12-02-rdma-feedback-controls-review.md`.

## 5. Our program, `scratch/longcable/longcable.cc`

| lines | part |
|---|---|
| 66–120 | the settings (one variable each) |
| 121–312 | the model's bookkeeping; the harness's measures and record |
| 313–530 | callbacks: sent and delivered bytes, PFC, drops, reorder depth and gaps |
| 531–841 | setup and the generators: the fat tree (sites, cable lengths), the traffic (permutation or all-to-all, start spread) |
| 842–1028 | `summary.json`: every flow's goodput against its own fair share, the drops of the whole run, the settings |
| 1029–1084 | `metrics.json`: one number per measure, over the measured part |
| 1085– | `main`: one flag per setting (1090–1150), checks, the switches' memory (headroom per port = 3 × rate × one-way delay + 4 packets, capped or fixed; at least 1 MB must stay shared, 1423), the run, the results |

## 6. Build and run

Built on the server with `/usr/bin/python3 ./ns3` (the conda Python breaks `./ns3`): optimized, with the modules point-to-point,
applications, internet and flow-monitor. The binary is `build/scratch/longcable/ns3.43-longcable-optimized`; the harness sets the
library path to `build/lib`. The tree is at `/research/silbmark/chunguck.kim/rdma/ns3-rdma` (that storage is over its quota:
moving it to the home folder is proposed).

## 7. Commits

| GitHub (`ns3-rdma-ooo`) | our older notes | what |
|---|---|---|
| 346810f | 59360f1 | Jakob's ns3-rdma-ooo as received (his commit eac797c) |
| bc7b9fc | 1274a1d | node type initialised |
| c39f74c | c442eee | fat-tree adaptive routing, drop counters |
| 2b7844c | 31fddca | scratch/longcable |
| 39c1101 | 2a5d428 | 2 GB flows, controls |
| 84492fc | 3253cee | every setting a flag, summary.json |
| 0915f21 | 5b40628 | metrics.json and series.csv |
| 011648b | a6ba461 | the record's last row |
| b7dc5d0 | 01a9ff9 | adaptive_short, the true gaps |
| bdeed16 | | NOTES-longcable.md |
