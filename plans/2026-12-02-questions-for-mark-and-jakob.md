# Questions for Mark and Jakob (2026-12-02), ready to send

From the review of the long-cable simulations (`2026-12-02-rdma-feedback-controls-review.md`). Two messages, one each.

---

**To Jakob** (not to be sent: the operator's decision, 2026-12-02 evening)

Hi Jakob, thanks again for the simulator. We ran the long-cable problem on it (two sites, leaf-spine cables of 1 km and 1000 km,
25 Gb/s, our fat-tree driver and per-packet adaptive routing on top of your tree) and found a few things in the network card's
loss recovery that we would like to check with you before changing anything:

1. Go-back-N has no sender timer (a comment mentions a PTO, but none is implemented), and the receiver sends a NACK only when a
   packet arrives more than a reorder buffer past the gap. With a window not larger than the reorder buffer (DCTCP, HPCC), one
   dropped packet stops a flow for good: in our runs 1 to 12 flows of 16 stopped this way. Should we add a timer? We would use one
   fixed value, 67.1 ms (4.096 µs × 2^14). As it would be slow, we would also call a gap lost once it is older than the largest
   difference in route delay. Does that fit your design?
2. Under selective repeat, as we read your code: the sender is not held back by the receiver's reorder buffer, packets beyond the
   buffer are thrown away, a NACK makes the sender resend only the first missing packet, and the receive timer restarts on every
   arrival. With a buffer smaller than the reordering (10 ms of packets here), a flow then gets repairs of a few packets every
   ~10.5 ms. Is that reading right? Which fix do you intend: hold the sender to the receiver's buffer, resend several missing
   packets per NACK (from the 64-packet map), or both?
3. A NACK for the same gap may repeat every 500 µs, and each one sends a go-back-N sender back, while our round trips are 10–20 ms.
   Should a gap get one NACK, repeated no sooner than one round trip? Which other timers assume microsecond round trips?
4. What reorder capacity is realistic for the card you model, in packets of 1,000 bytes? Is 8,192 a plausible upper end?
5. Is `QbbEnabled = false` the right way to model a lossy network (switches still send PAUSE frames)? We would also like pause off
   on the long cables only.
6. In our fat-tree adaptive routing only data packets are routed adaptively; ACKs, NACKs and congestion notifications follow the
   per-flow hash over all four spines, so for about half the flows within a site (two of the four spines are in the other site; we have not counted it per flow) all feedback crosses two 1000 km cables. Does your model route feedback
   adaptively in the torus, and would you do so here?
7. Would you approve this as a realistic baseline for the problem: switch buffer 6 MB; headroom cap 1,024 KB a port (so the long
   cables are not lossless; or pause off on them); reorder buffer 8,192 packets; resend timer 67.1 ms in both modes; one NACK per
   gap; ECN marking certain before the pause point (for example kmax 200 KB at 25 Gb/s); and your values for the DCQCN timers at
   10–20 ms round trips?

---

**To Mark**

Hi Mark, we have started reproducing the long-cable problem in simulation and would like to match your setup:

1. Your experiment: how many switches and links, which speeds and cable lengths, and how large was the loss of bandwidth?
2. Are the spines spread over the two sites (we assume half the spines in each site)?
3. Lossless (PFC) or lossy RoCE; go-back-N or selective repeat; which congestion control?
4. Which switches: shallow buffer (about 5 KB per Gb/s, e.g. 64 MB at 12.8 Tb/s) or deep buffer for the long links? A 1000 km
   link at 25 Gb/s needs about 47 MB of PFC headroom per port; with a few MB it cannot be lossless. Is "lossless only on the short
   cables" your case?
5. In your network, are ACKs and congestion notifications routed adaptively like data, or by the ECMP hash?
6. What loss from bit errors should we assume on 1000 km links (after FEC)?
7. Did "recent fraction" in your message mean the resent fraction?
