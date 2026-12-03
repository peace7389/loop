# Plan C for Mark: what the simulations without AI show (2026-12-03)

**The question.** You said the collapse with long cables comes from adaptive routing spraying one point-to-point transfer over
paths of very different lengths, so that its packets meet at the destination ToR's port to the NIC: a self-incast. Plan C put
exactly that situation into the simulator and measured it, without any AI. Details and every number:
`plans/2026-12-03-plan-c.md`.

**The simulator.** Jakob's ns3-rdma-ooo (ns-3.43). Its base lacked loss recovery for long links, and we added it (a sender
timer, and a receiver that reports a gap once it is older than a threshold, 20 ms here). The probe that measures the ports
only listens.

**The layout.** A two-level fat tree: 4 spines and 4 leaves in two sites. Leaf-spine cables are 1 km within a site and 1,000 km
between sites, so a path is about 10 µs or 10 ms one way. There is one server per leaf at 25 Gb/s, and the two pairs talk within
a site. So every flow is one point-to-point transfer, and adaptive routing (each packet takes the uplink with the fewest bytes
queued) sends about half of it the long way round. The switches are lossless (PFC). The receiver can hold 65,536 packets out of
order, and the congestion control is DCQCN. Each run simulates 300 ms, measured from 100 ms, with two seeds.

**What it shows**
1. **The self-incast is there, but only for microseconds.** The data arriving at the ToR's port to the NIC peaks at 1.48 to
   1.55 times the port's speed over 10 µs, but only 1.00 to 1.05 times over 1 ms. The queue there stays small: about 20 KB on
   average and at most 155 KB with DCQCN. There is no pause and no drop.
2. **This layout does not collapse.** Goodput is 0.93 and 0.94 of the ideal with DCQCN and 0.97 with no congestion control,
   against 0.95 with all cables at 1 km.
3. **What decides it is how much the receiver can hold out of order, not the switch buffer.** With room for 8,192 packets
   instead of 65,536, goodput falls to 0.22 and 77 % of the data is sent again. Packets that arrive too early overflow the
   receiver's buffer and are resent. That is the collapse we reproduced earlier, with four servers a leaf: 0.21 within a site.
   With four servers a leaf and 65,536 packets, goodput is 0.69 and 0.74. A 32 MB switch buffer changes nothing at all.
4. **ECMP (one route per flow): 0.75 and 0.78.** The flows whose route is short are fine. A flow whose data hashed onto a long
   route while its acknowledgements took a short one goes through a 50 ms cycle:
   - its data, sent 10 ms ago, meets its acknowledgements, sent now, and overflows the port to the NIC;
   - a few packets are lost;
   - the loss is reported only after our 20 ms threshold;
   - the resend takes another 10 ms.

   Under ECMP the threshold will now be close to zero, since there a gap is always a loss.
5. **TIMELY collapses over 1,000 km (0.004).** Its thresholds (50 and 500 µs) are data-center values, so every round trip of
   10 or 20 ms cuts its rate to the floor.

**A simulator detail we are changing.** In this simulator, a congestion notice travels only on the acknowledgement a packet
triggers, and a packet held out of order triggers none. So DCQCN hears only about half of the marks in this layout (0.45 to
0.49). A real NIC sends a notice (CNP) of its own for a marked packet, at most one per about 50 µs a flow, whatever its order.
We are adding that as a setting. In a first check on this layout, the share of marks heard rose to 0.66 and goodput was
unchanged (0.928). Rows 1, 5, 6 and 7 will be run again with it.

**Our question to you.** How does your switch's adaptive routing pick a port? Does it choose for every packet (as the
simulator does: the uplink with the fewest bytes queued), or does it keep one port for a flow for a while (flowlets, or a
re-pick after some time or idle gap)? Per packet, a flow is spread evenly over the short and long paths, and the receiver must
hold about 10 ms of data out of order. One port for a while sends whole bursts down one path, which changes both the
self-incast and how much the receiver must hold.
