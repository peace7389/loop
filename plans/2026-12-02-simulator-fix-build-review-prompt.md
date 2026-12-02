# Review request: the simulator fixes, as built (2026-12-02, evening)

**To the reviewer (Claude chat):** you reviewed the plan (`plans/2026-12-02-simulator-fix-plan.md`, third version, your verdict:
ready to build). It is now built and most checks pass, but two do not. Please reply in plain language:

1. **Problem 1 below** (flows stop for good under go-back-N): what is the most likely cause, and what is the quickest way to
   prove it? Please read our timer code in the diff first.
2. **Problem 2 below** (selective repeat with a reorder buffer of 0): is this a bug in our fix, or the honest result of that
   setting under per-packet adaptive routing? Should the check's expectation ("flows move") change?
3. **The loss threshold** was raised from the planned 12 ms to 20 ms after measuring (below). Agree?
4. Anything in the results that looks wrong or too good (see "A surprise").
5. Is anything missing before the operator can deploy it?

Say how sure you are for each answer. Nothing is deployed; no session has run on it.

## Where the code is

- **Simulator** (private): github.com/peace7389/ns3-rdma-ooo, branch `fixes`, commit 40845f0.
  The whole change: https://github.com/peace7389/ns3-rdma-ooo/compare/main...fixes
  Our timer and report code is at the end of `src/point-to-point/model/rdma-hw.cc` (ArmSenderTimer, SenderTimerFired,
  UpdateGapTimer, GapTimerFired, ResendGap) and in ReceiveAck (stale reports, go-back) and ProcessSack (whole-gap resend).
  The check runs are defined in `scratch/longcable/fix_checks.py`.
- **Page** (this repo): branch `rdma-fix`. Six new settings on the RDMA form (`harness/rdma.py`, `viewer/brief_rdma.js`);
  saved briefs run as before (feedback `hash`, loss recovery `as_received`).
- The simulator moved from the lab storage (over quota) to `~/rdma/ns3-rdma` on the home disk.

## How the checks were run

Each check is a past run of session s074 with its exact settings and seed, plus only the named changes, 300 ms simulated,
measured from 100 ms. "Stopped" = a flow under 1 % of its fair share in the measured time. Base runs (all plain adaptive
routing, 32 MB switch buffer, reorder buffer 65,536 unless said):

| base | resend mode | congestion control | s074's result (old simulator) |
|---|---|---|---|
| r002 | go-back-N | DCQCN | 72.7 %, none stopped |
| r003 | go-back-N, adaptive_short routing | DCQCN | 59.6 %, none stopped |
| r005 | go-back-N | HPCC | 48.0 %, 8 stopped, 13,907 drops |
| r009 | go-back-N | DCTCP | 84.8 % (the answer of s073/s074) |
| r010 | selective repeat | DCQCN | 72.7 % |

## Results

| plan check | result | verdict |
|---|---|---|
| 1. After the move, same numbers | s074 r003 rerun: metrics and series identical | pass |
| 2. C: long cables crossed by feedback, per flow (r002) | as before: 6 of 8 flows within a site cross two long cables with every acknowledgement, 2 cross none (so "about half" was 3/4 here); like data: 0.99 per packet for each; short routes: 0. Between sites always 1. Totals 72.7 / 72.2 / 72.5 %, no resends | pass |
| 3a. A: the run where flows stopped (r005, feedback as before) | **25.5 %, 11 stopped** (old: 48.0 %, 8 stopped) | **fail** (problem 1) |
| 3b. One lost packet (r002, a test switch drops one packet at 10.1 ms) | repaired at 45.3 ms: 20 ms threshold + 5 ms until the next packet arrives + 10 ms round trip | pass (that it was exactly one go-back is not counted separately: 75,188 packets resent) |
| 3c. A lost last packet (10 MB flows) | the flow finishes at 88.9 ms (the others at 17-20 ms): the sender timer repaired it | pass |
| 4. B: selective repeat, buffer 8,192, sender held (r010) | 22.4 %, none stopped, no drops, no resends; between sites 27.6 % of a flow's fair share of 22.85 Gb/s (6.3 Gb/s; the plan said about 6.5) | pass |
| 4. same, hold off (comparison) | 26.8 %, 7 stopped, 18,955 drops | as expected |
| 4. reorder buffer 0, hold on | **0.0 %, all 16 stopped, 11 million resends** | **fail** (problem 2) |
| 5. Every fix on, feedback as before (r003) | identical to s074 r003 | pass |
| 6. No needless resends (r002, the heaviest reordering) | at 12 ms: 23,959 needless resends (feedback as before), 12,797 (short); at 20 ms: zero in all three | pass after the change below |
| 7. All cables short | buffer 8,192: 95.2 %; buffer 0: 5.9 % (12.6 million resends), recorded as planned | pass / recorded |
| The form | the six settings appear with their defaults (page check on a scratch copy) | pass, but run before the threshold changed to 20 ms: to rerun |

## The loss threshold: 12 ms -> 20 ms

With gap reports switched off (threshold 100 s) and no losses, we measured how long gaps stay open before the late
packets arrive. The longest:

| run | feedback | longest gap, within a site | between sites |
|---|---|---|---|
| r002 | like data | 10.3 ms | 0.9 ms |
| r002 | as before | **15.9 ms** | 2.5 ms |
| r005 | like data | 11.8 ms | 1.6 ms |
| r009 | like data | 10.3 ms | 0.9 ms |
| r010 (8,192) | like data | 10.0 ms | 0 |

12 ms (10 ms route difference + 2 ms) is too tight; 20 ms (10 ms + 10 ms) gives zero needless resends in every check.
Cost: a real loss is repaired about 8 ms later.

## Problem 1: flows stop for good (go-back-N, HPCC, feedback as before)

Facts from r005 with every fix on and feedback "as before" (`hash`), 20 ms threshold:

- 12 of 16 flows stop sending new data between 73 and 104 ms and never resume (about 200 ms with no progress); 11 count as
  stopped by the 1 % rule, the 12th stopped at 104 ms, just after measuring began.
- **For each stopped flow, the receiver has received everything the sender ever sent** (delivered bytes = highest byte
  sent). So nothing is missing at the receiver: the sender simply does not send more.
- **The sender timer (67.1 ms) never fires** in this run (0 timeouts), although it is meant to catch exactly a sender that
  hears nothing.
- The hosts were paused (PFC) only 0-3.5 ms in total each, so the hosts are not held by pause frames.
- Changing how often the receiver repeats a report changes nothing: once per gap, every 20 ms, or every 40 ms all give
  25.5-25.7 %, 11 stopped. 3,700-4,600 gap reports were sent.
- With gap reports off (sender timer only): 48.9 %, none stopped by the 1 % rule, 17 timeouts. But every flow has stalls
  of about 77 ms (the timer plus a round trip), and at the end 2 flows (f6, f7) have sat for 168 ms with no progress and,
  again, the receiver has everything they sent. So the timer has a hole there too.

Our guesses (not yet tested):

- (a) The receiver's last acknowledgement before the stop was lost. After a gap fills, one cumulative acknowledgement
  confirms up to a whole window (31,000-62,000 packets). If it is lost and the sender's window is full, the sender waits.
  The timer should then fire, but maybe it was cancelled: ReceiveAck calls ArmSenderTimer when the in-order point advanced.
  If that happens right after a go-back (snd_nxt = snd_una), "nothing unconfirmed" cancels the timer, and only a later send
  re-arms it.
- (b) The sender believes everything is confirmed (so the timer is correctly off) but is not allowed to send: HPCC's window
  or rate, fed by stale signals on acknowledgements that took a 10 ms route.

Our planned next step: trace one stopped sender (in-order point, next to send, window, rate, timer pending, last
acknowledgement and report seen). One short run, about 4 minutes.

## Problem 2: selective repeat with a reorder buffer of 0

r010's settings with buffer 0: every flow stops, 11 million resends. The receiver keeps nothing out of order, and under
plain adaptive routing within a site part of the packets take a 10 ms route and part a 10 us route, so almost every packet
arrives out of order and is thrown away; each report then resends a whole gap. For comparison: ECMP with buffer 0 gives
31.6 %, none stopped; all cables short with buffer 0 gives 5.9 %. Our view: probably the honest behaviour of that setting
(it is why per-packet spraying needs a reorder buffer), possibly made worse by whole-gap resends. Is the expectation
"flows move" right?

## A surprise (please check it is not too good)

r005's settings (HPCC) with feedback **like data** and gap reports off: **97.5 %**, no drops, none stopped (old simulator:
48.0 %). With feedback "as before" the same run gives 48.9 % and 29,440 drops. HPCC reads its load signals from
acknowledgements, so sending them over two 1000 km cables seems to wreck it; the plan expected HPCC and TIMELY to change.
Not yet run: r005 with all the defaults (like data **and** gap reports at 20 ms). DCTCP's answer barely moves: r009 like
data 85.6 % (s074: 84.8 %).

## What changed from the plan (third version)

- Loss threshold default 20 ms, not 12 ms (measured, above).
- A test switch that drops one chosen packet (`--testDropFlow`, `--testDropPkt`), for checks 3b and 3c.
- Each flow's record says how many long cables its feedback crossed (`feedback_long_per_pkt`), how long its gaps stayed
  open, and the run counts gap reports, sender timeouts and stale reports ignored.
