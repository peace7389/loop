# Plan: fix the RDMA simulator (third version: built, checks pass, not deployed)

**To the reviewer:** please review this plan critically and reply in plain language. Is each fix right and realistic? Are the
checks enough? What would you change? Is it ready to act on? Say how sure you are. The faults and their evidence are in
`plans/2026-12-02-rdma-feedback-controls-review.md`; the simulator's code is private, described in our words in
`plans/2026-12-02-ns3-rdma-code-summary.md`. This version takes in your reviews of the first two (what changed: at the end).
Claude chat's verdict on the second: ready to build, with six additions (now in). Building started 2026-12-02, evening.

## Where we are

- The simulator the long-cable sessions use (Jakob's, with our changes) has three faults that distort results.
- No questions go to Jakob, so the choices below are ours.
- It cannot be rebuilt where it is (the lab's storage is over its quota), so it first moves to the home folder.
- Built 2026-12-02 evening (simulator branch `fixes`, page branch `rdma-fix`); every check passes after Claude chat's review
  of the build (results at the end). Not deployed; no session has been run on it.

## The faults and the fixes

| fault | what goes wrong | fix |
|---|---|---|
| **A** go-back-N | One lost packet can stop a flow for good: the receiver reports a gap only when a packet arrives more than a reorder buffer past it, and the sender has no timer. | A sender timer (67.1 ms) as a safety net. The receiver reports a gap once it is older than the loss threshold, in both resend modes; a report for the same gap repeats no sooner than the repeat interval. The sender ignores a stale report (today every NACK sends a go-back-N sender back, even one older than what it already knows arrived). |
| **B** selective repeat | The sender sends more than the receiver can hold, the excess is thrown away, and each report repairs only one packet: flows crawl. | A report names the whole gap, and the sender resends it at once. Optionally (a setting) the sender never has more in flight than the receiver's buffer holds. |
| **C** our routing | Under plain adaptive routing, data is routed by queue length but acknowledgements by a fixed route per flow; for about half the flows inside a site it crosses two 1000 km cables. | Acknowledgements routed like data (the default). "Short routes" is an option, as a candidate solution; "as before" too. |

**The sender timer's action**: go-back-N goes back to the oldest unconfirmed packet; selective repeat resends that packet. It
restarts whenever the in-order point advances and runs only while something is unconfirmed.

**Reorder buffer 0**: the receiver keeps nothing out of order, so holding the sender to it would allow nothing in flight. The
hold applies only above 0; at 0 selective repeat resends whole gaps, much like go-back-N.

## Settings (on the form, one default each)

| setting | default | note |
|---|---|---|
| feedback routing | like data | like data / short routes / as before (per-flow hash) |
| loss recovery | ours (modified) | ours / as received (Jakob's, unchanged) |
| sender timer | 67.1 ms | 4.096 µs × 2^14, a card's timeout setting at 14 |
| loss threshold | 12 ms | this network's routes differ by up to 10 ms, plus 2 ms for queues; not switched by routing (a card does not know the routing) |
| report repeat interval | 20 ms | the longest round trip here; today 0.5 ms |
| hold the sender to the receiver's buffer | yes | selective repeat only; with "no", whole-gap repair still applies |

- Beside the loss threshold and the repeat interval the form shows what the cables give: the largest difference in route
  delay and the longest round trip (10 ms and 20 ms for the long-cable brief).
- Saved briefs and past sessions run exactly as before (as before / as received).
- The AI may change none of these unless the operator opens them, as with other settings.

## To weigh

1. Holding the sender to the receiver's buffer limits a flow to one buffer per round trip, even with no loss, as with credits:
   8,192 packets give about 6.5 Gb/s between sites, a quarter of the link; full speed needs about 31,000. A note for Mark:
   speed ≤ buffer / round trip, the same law as PFC headroom over 1000 km.
2. The loss threshold: too short gives needless resends (costly in go-back-N), too long slows repair. Under adaptive_short or
   ECMP a lower value repairs faster: the operator's choice.
3. Routed like data, acknowledgements reach the sender out of order; hence the stale-report rule in A.
4. TIMELY and HPCC read their signals from acknowledgements, so their results will change with feedback routed like data.

## Checks (short simulations, not sessions; the same seed before and after)

1. After the move, a past run gives the same numbers (s074 r003).
2. C: a new record counts, per flow, the acknowledgements that crossed a long cable. As before: all or none per flow (the exact
   count for past runs, instead of "about half"); like data: spread per packet; short routes: none inside a site
   (s074 r002's settings, all three).
3. A: the run where 8 flows stopped: none stops (s074 r005). One lost packet: repaired within the loss threshold plus a round
   trip, with exactly one go-back. A lost last packet: repaired by the sender timer.
4. B: selective repeat with an 8,192 buffer (s074 r010's settings): no crawl, nothing thrown away, flows between sites at about
   6.5 Gb/s and about a quarter overall (flows within a site are held too: their in-order point waits for the packets that took
   the long way); then with "hold" off, for comparison. And with a reorder buffer of 0 and "hold" on: recorded as it comes, near 0 (changed after the build: the honest
   behaviour of that setting under per-packet adaptive routing; the old simulator gave 0.01 % in s069 r003).
5. No change: s074 r003 with every fix on but feedback "as before": the same numbers.
6. No needless resends: s074 r002's settings (plain adaptive, reordering up to 32,000 packets, no drops) with the new timers:
   zero resends. The hardest case for the loss threshold: 2 ms of margin is tight at 32 MB (about 1 ms of queue per switch);
   if needless resends appear, the threshold is raised (tuning, not a failed fix).
7. All cables short, with a reorder buffer of 0 and of 8,192: close to full speed at 8,192; 0 recorded as it comes.

## Records

Every record says the simulator's loss recovery was modified by us: HISTORY.md, reports, and each simulation's settings.

## Order and time

Move (about 30 min), then C, A, B, each with its checks, then the settings and the form; deploy when the operator says. About
4 hours. After that: the six form items from the review; repeat runs only when the operator says.

Not included: DCQCN's timers for long round trips, a lossless/lossy switch, bit errors on long fibre, more than one seed.

## What changed after the review of the first version

1. Feedback routed like data by default: under plain adaptive the switches do not know which routes are short, so "short
   routes" would hide part of the problem; it stays as an option (a candidate solution).
2. Loss threshold and repeat interval: plain settings, one default each, not switched by the routing mode.
3. Holding the sender to the receiver's buffer: its own setting. The gap-age report applies to selective repeat too. The
   credit note for Mark.
4. Checks: 5 runs with feedback "as before"; 4 adds 6.5 Gb/s; 7 runs at 0 and 8,192; 6 is new (on plain adaptive's heavy
   reordering, where needless resends would show first).
5. Records say "modified by us".
6. Added by us: the stale-report rule. In the code a go-back-N sender goes back on every NACK, even one older than what it
   already knows arrived; with acknowledgements routed like data such late reports become common.

## What changed after the review of the second version (verdict: ready to build)

1. Reorder buffer 0: the hold applies only above 0; a check.
2. The sender timer's action stated.
3. Check 4 expects about a quarter overall at 8,192 under plain adaptive.
4. Check 6: a tight margin is tuned, not a failed fix.
5. The form shows the route-delay difference and the longest round trip beside the two settings.
6. TIMELY and HPCC expected to change with feedback routed like data.

A longer first version with code line numbers: commit 1874147 of this file.

## Built: results (2026-12-02, after Claude chat's review of the build)

The review prompt: `plans/2026-12-02-simulator-fix-build-review-prompt.md`. Each check is an s074 run's settings and seed with
only the named changes (simulator `scratch/longcable/fix_checks.py`, commit 484f2c3).

- **Problem 1 found and fixed** (Claude chat's diagnosis, confirmed in the code): after a go-back, one cumulative acknowledgement
  could confirm beyond the sender's next packet; "packets in flight" (unsigned) wrapped, the window looked full for good and the
  sender timer saw nothing unconfirmed. Now the sender resumes from the confirmed point. Counted per flow (`go_backs`,
  `ack_past_next`). Not the cause of the old s074 r005 stops: as received that run counts 0 of both (fault A).
- r005 (go-back-N, HPCC), feedback as before: **63.0 %, none stopped** (before the stall fix 25.5 %, 11; old simulator 48.0 %, 8).
- r005, sender timer only: 58.1 %, none stopped (the 2 flows stuck before had `ack_past_next` 2).
- r005 with the page's defaults (feedback like data, 20 ms): **97.5 %**, no drops, no resends; with congestion control
  **none: 98.1 %**: this traffic needs no control once feedback stays off the long cables, so 97.5 % is not a win for HPCC.
- One lost packet under HPCC and under DCTCP (feedback like data): exactly one go-back, repaired 35 ms after the drop (20 ms
  threshold + 5 ms until the next packet arrives + 10 ms round trip); 28,005 and 14,875 packets resent (DCQCN: 75,188).
  For Mark: under go-back-N one lost packet costs a whole round trip of packets.
- As received (r005) and every fix on with feedback as before (r003): identical to s074.
- The loss threshold 20 ms (not 12): agreed by the review. The sender timer (67.1 ms) stays above threshold + longest round trip
  (20 + 20 ms).
- The form at 20 ms: page check passes (scratch copy).

Open, for the operator: Claude chat proposes (a) the long-cable brief's default reorder buffer 8,192 instead of 0, since at 0
the collapse happens with all cables short too (selective repeat: 5.9 % all short), so it is not about cable length; then
compare all short vs mixed at 8,192 for the reproduction; (b) a warning on the form for selective repeat with buffer 0.
