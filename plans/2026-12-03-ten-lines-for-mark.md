# For Mark, in ten lines (2026-12-03)

**Reproduction** (the brief at its defaults: 4 servers a leaf, adaptive routing per packet, receiver reorder buffer 8,192 packets, DCQCN; goodput against the ideal, seeds 1 / 2):

| leaf-spine cables | pause on | pause off |
|---|---|---|
| all 1 km | 0.95 / 0.95 | 0.95 / 0.95 |
| 1 km within a site, 1,000 km between | 0.48 / 0.67 (flows within a site: 0.21) | 0.51 / 0.63 (within a site: 0.20 to 0.21) |
| all 1,000 km | 0.19 / 0.16 | 0.54 / 0.49 |

**Mixed collapses from reordering, not pausing.** A flow within a site is sprayed over 10 µs and 10 ms paths. Gaps of 18,000 to 29,000 packets were measured, more than the receiver's 8,192, so the receiver treats them as losses and the sender goes back, with no drops at all. All long with pause on is short of headroom: a 1,000 km port needs about 45 MB and has 1 MB.

**Plan C** (one server a leaf, pairs within a site, receiver buffer 65,536):
- Your self-incast is there but brief. It reaches 1.48 to 1.55 times the NIC port's speed over 10 µs and 1.00 to 1.05 times over 1 ms. The queue stays at most 155 KB, with no pause and no drop.
- Goodput is 0.93 to 0.94 with DCQCN and 0.97 with none, against 0.95 with all cables short.
- With a receiver buffer of 8,192 it falls to 0.22, with 77 % resent. A 32 MB switch buffer changes nothing.
- Four servers a leaf, pairs any: 0.69 to 0.76 with DCQCN, and 0.58 to 0.60 with no congestion control, with drops and pauses (all short: 0.98).
- ECMP 0.74 to 0.78. TIMELY 0.004 over 1,000 km, because its 50 and 500 µs thresholds are data-center values.

**Added to the simulator:** a NIC's own CNP for a marked packet that triggers no ACK, at most one per 50 µs a flow. With it DCQCN hears 0.66 of the marks instead of 0.45, and goodput is unchanged (0.93). Details: `plans/2026-12-03-plan-c.md`.

**An AI session on the same question** (s075, 2026-12-04; researcher and supervisor both the local model Qwen3.8-Flash-Next, 12 simulations): the same reading as the reproduction, found by the AI in turn 2: a flow within a site is split over short and long paths about 10 ms apart (gaps up to 28,482 packets against the buffer's 8,192; 0.95 at 1 km, 0.47 at 1,000 km). One claim it did not support: that its best settings share a common 0.47 ceiling, set by the senders over the long round trip; it never measured that.

**Our question:** how does your switch's adaptive routing pick a port? Does it pick for every packet (as the simulator does: the uplink with the fewest bytes queued), or keep one port for a flow for a while (flowlets, or a re-pick after a time or an idle gap)? Per packet, a receiver must hold about 10 ms of data out of order. One port for a while moves whole bursts down one path, which changes both the self-incast and that need.
