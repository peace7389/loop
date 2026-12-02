# Plan: fix the RDMA simulator (for review)

**To the reviewer:** please review this plan critically and reply in plain language. Is each fix right and realistic? Are the
checks enough? What would you change? Is it ready to act on? Say how sure you are. The faults and their evidence are in
`plans/2026-12-02-rdma-feedback-controls-review.md`; the simulator's code is private, described in our words in
`plans/2026-12-02-ns3-rdma-code-summary.md`.

## Where we are

- The simulator the long-cable sessions use (Jakob's, with our changes) has three faults that distort results.
- No questions go to Jakob, so the choices below are ours.
- It cannot be rebuilt where it is (the lab's storage is over its quota), so it first moves to the home folder.
- Nothing is built yet; no session has been run.

## The faults and the fixes

| fault | what goes wrong | fix |
|---|---|---|
| **A** go-back-N | One lost packet can stop a flow for good: the receiver reports a gap only when a packet arrives more than a reorder buffer past it, and the sender has no timer. | A sender timer (67.1 ms) as a safety net. The receiver reports a gap once it is older than the loss threshold: 12 ms under plain adaptive routing (its routes differ by 10 ms), 2 ms otherwise. |
| **B** selective repeat | The sender sends more than the receiver can hold, the excess is thrown away, and each report repairs only one packet: flows crawl. | The sender never has more in flight than the receiver's buffer holds. A report names the whole gap, and the sender resends it at once. |
| **C** our routing | Under plain adaptive routing, acknowledgements follow a fixed route per flow; for about half the flows inside a site it crosses two 1000 km cables. | Acknowledgements take the short routes. A setting: short (new default) / as before / like data. |

## To weigh

1. Fix B limits a flow to one buffer-full per round trip, even with no loss. At 8,192 packets that is about 6.5 Gb/s between
   sites, a quarter of the link. IRN-style designs limit what is in flight the same way, so the buffer size becomes the key
   number for selective repeat over 1000 km.
2. A report for the same gap repeats no sooner than one round trip (20 ms), not every 0.5 ms as now.
3. The loss threshold: too short gives needless resends (costly in go-back-N), too long slows repair.

## Settings

- Two new settings: feedback routing, and the card's loss recovery (as before / fixed).
- Past sessions and saved briefs run exactly as before; new sessions start with the fixes on.
- The AI cannot change these two.

## Checks (short simulations, not sessions; the same seed before and after)

1. After the move, a past run gives the same numbers (s074 r003).
2. C: no within-site flow's acknowledgements cross a long cable (s074 r002's settings).
3. A: the run where 8 flows stopped: none stops (s074 r005). One lost packet: repaired within the loss threshold plus a
   round trip. A lost last packet: repaired by the timer.
4. B: selective repeat with an 8,192 buffer: no crawl, nothing thrown away (s074 r010's settings).
5. A run that lost nothing gives the same numbers with every fix on (s074 r003).
6. All cables short: close to full speed.

## Order and time

Move (about 30 min), then C, A, B, each with its check, then the settings and the form; deploy when the operator says. About
3–4 hours. After that: the six form items from the review; repeat runs only when the operator says.

Not included: DCQCN's timers for long round trips, a lossless/lossy switch, bit errors on long fibre, more than one seed.
A longer version with code line numbers: commit 1874147 of this file.
