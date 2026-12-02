# Review of the plan: Mark's and Jakob's feedback as controls on the RDMA form

2026-12-02. Status: reviewed four times (mine; Claude chat's first, second and third reviews, prompts `...-prompt.md`, `-2`, `-3`),
each weighed against the code and the records of s069–s074 (reading only; no session run). Claude chat's third verdict: ready to
act on; build the page flags and prepare the questions; the simulator fixes wait for Jakob's answers. The questions, ready to
send: `2026-12-02-questions-for-mark-and-jakob.md`. Earlier versions of this file: 3323d2d, 9dab8e9, d22bd8f. Since then, one note
of Claude chat's on adaptive_short, weighed below. A map of the simulator in our words: `2026-12-02-ns3-rdma-code-summary.md`.
**2026-12-02, evening: the operator sends no questions to Jakob.** Where this file says "Jakob's choice", "until Jakob confirms"
or "after Jakob's answers", the choice is now the operator's.

Jakob's simulator with our 8 changes is in the **private** repository github.com/peace7389/ns3-rdma-ooo (2026-12-02, for Claude
chat to read; not public without Jakob's consent). Its commit ids differ from the ones named here (the author's address was
changed before the upload; the files are the same): c442eee here is c39f74c there; the full list is in its `NOTES-longcable.md`.

## The plan (the operator's text)

> Apply Mark's and Jakob's feedback as controls on the New session page (RDMA form).
> Don't change any saved brief; I'll set the values myself.
>
> 1. Add a setting: lossless or lossy (PFC on/off).
> 2. Add a one-click preset next to the cable lengths: "all cables the same length".
> 3. Switch buffer: add a field "buffer per Gb/s of total port speed" and show the
>    resulting MB (port speed × number of ports × this value). "The AI may change it"
>    off by default.
> 4. Reorder buffer: keep the range editable on the form; set the default maximum
>    back to 8192.
> 5. Mark on the form which settings are resources or physics (buffers, reorder buffer,
>    headroom, cable lengths, link speeds, fibre delay), and warn when I open one of
>    them to the AI.
> 6. On the results pages, show resent_frac next to goodput_frac, and flag exactly 0
>    under adaptive routing as "check realism".
>
> Don't run any sessions. Note it in HISTORY.md.

## What changed after Claude chat's note on adaptive_short

Claude chat asked to move 0.596 (adaptive_short, DCQCN) from "stand" to "repeat after fault C is fixed": adaptive_short keeps
data on short routes, but about half its within-site flows would still send all feedback over two 1000 km cables, which would
likely explain why it scored below plain adaptive. And to label 0.848 and 0.727 "stand, but affected by fault C".

1. **Fault C does not touch adaptive_short (the code).** adaptive_short narrows the next hops of every packet, data and feedback,
   to its short-route table, before the data-only branch (`switch-node.cc:855–861`, then `865–869`). At a leaf, toward a server of
   its own site, that table holds only the two spines of its site (`longcable.cc:807–822`; s074 r003's `run_info.txt`: 240 of 272
   next-hop entries kept; the 32 dropped are the two remote spines of each leaf toward the 4 servers of its sister leaf). So the
   feedback of a within-site flow is hashed over the two short routes: it stays short. Fault C touches plain adaptive routing only.
2. **Why adaptive_short lost (the records, s074 r003 against r002: both DCQCN, go-back-N, 65,536, no drops).** All eight
   within-site flows fell, from 76.6 % to 49.6 % of their fair share (each 0.34–0.57); the cross-site flows did not change (68.7 %,
   69.5 %). In this traffic leaves 1 and 2 each send three of their four flows to the sister leaf of their site (flows 4, 6, 7 and
   9, 10, 11). adaptive_short keeps them on the two short uplinks and, at the far leaf, the two short downlinks: 50 Gb/s for 75 Gb/s
   of demand, at most 2/3 of the fair share each before congestion control; they got 0.49–0.57. Plain adaptive spreads them over
   all four spines and pays with reordering of up to 32,252 packets, which the 65,536 buffer absorbs (under adaptive_short at most
   86). So the loss is the capacity adaptive_short gives up in this permutation, not fault C.
3. **So**: 0.596 stands, and it is the one of the three that fault C does not touch. 0.848 and 0.727: "stand, but affected by fault
   C" (agreed). The comparison of the two routings is repeated after fault C is fixed, because the plain-adaptive side changes, and
   with the reorder buffer Jakob gives: at 8,192 plain adaptive overruns the buffer of every within-site flow, adaptive_short does
   not. One permutation says nothing yet about other traffic.
4. Corrected below: fault C's section, the past results, and my "it touches every run" in the third review's list.

## What changed after Claude chat's third review

1. **Fault A, counted with the lost packets**: a stopped flow has sent past its in-order point what its reorder buffer holds plus
   the few packets that were lost (3 to 199). With that test the TIMELY runs at 65,536 have 4 stopped flows each, not 1 (Claude
   chat was right; my test required exact equality). 3 more TIMELY flows are stuck although their buffer filled: unexplained.
2. **Fault B's rhythm**: repairs come in groups of 1–6 packets every 10.0–12.5 ms, mostly 10.5 ms (s069 r005 flows 3 and 4), not
   one packet per 5 ms: one 10 ms trip plus the 500 µs NACK interval.
3. **New, fault C: feedback is not routed adaptively.** Claude chat asked how adaptive routing breaks ties; it breaks them at
   random, but only data packets are routed adaptively: ACKs, NACKs and congestion notifications follow the per-flow hash over all
   four spines. So for about half of the flows within a site, all feedback crosses two long cables (10 ms one way) for the whole
   run. This explains the 10.5 ms rhythm and slows every feedback loop of those flows. It is our own code (commit c442eee, which
   we added to Jakob's tree), and it touches every run under plain adaptive routing, including two of the three that stand
   (corrected after the note on adaptive_short: not adaptive_short, whose feedback takes the short routes).
4. **The 67.1 ms timer is a safety net, not the recovery**: with a window not larger than the reorder buffer it would be the only
   recovery (67 ms per loss, a third of the measured part). The fix needs a faster way to call a gap a loss (see fault A).
5. **The baseline for Jakob**: say plainly that long cables are not lossless with it; offer pause off on the long ports; marking
   (ECN) must start well before the pause point; "one NACK per gap" with a repeat no sooner than one longest round trip.
6. **Flags**: the one broad flag is split into "some flows starved" and "the whole run collapsed", both from the per-flow results
   in summary.json (each flow's goodput against its own fair share), which also settles "fair share or best flow".
7. **Questions**: one more for Jakob (feedback routing in his model) and one for Mark (how his network routes feedback).

## The three faults in the simulator

### A. Go-back-N notices a lost packet only when a packet arrives more than a reorder buffer past it

- The code (Jakob's tree, `src/point-to-point/model/`): the receiver sends a NACK only when a packet arrives whose gap is wider
  than its reorder buffer (`rdma-hw.cc:935`); ACKs carry only the in-order point (`rdma-hw.cc:621`); the sender counts
  everything after it as in flight (`rdma-queue-pair.cc:215`); no sender timer exists.
- With a window not larger than the buffer (DCTCP, HPCC: windows of 31.3 and 62.5 MB, the 65,536 buffer holds 65.5 MB), one drop
  stops the flow for good. Without a window the NACK comes after a buffer-full of later packets (65,536 packets: about 23 ms at
  full speed, much longer at a low rate).
- Stopped flows (sent past the in-order point = held in the reorder buffer + 1 to 200 lost): s073 r005, s074 r005 (HPCC): 8 of
  16; s074 r007 (adaptive_short, HPCC): 8; s074 r012 (DCTCP, 8 MB): 12; s074 r006 (ECMP, HPCC): 2; s073 r008 (ECMP, DCTCP): 1;
  TIMELY s073 r006, s074 r008, s073 r009: 4 each. All their drops came at start-up, so the page showed 0 drops for them.
- Fix: a resend timer as the safety net (one fixed value, 67.1 ms = 4.096 µs × 2^14, as a real card is set) **and** a faster way
  to call a gap a loss, for example a gap older than the largest difference in route delay (about 10 ms here) counts as lost.
  Jakob's choice.

### B. Selective repeat: a reorder buffer smaller than the reordering stalls the flow

- Under plain adaptive routing a flow within a site can cross two long cables or two short ones: its packets can arrive up to
  10 ms apart, about 31,000 packets at 25 Gb/s. Any reorder buffer smaller than that is overrun.
- The code: the sender is not held back by the receiver's buffer; packets beyond the buffer are thrown away; a NACK makes the
  sender resend only the first missing packet (it carries a map of the next 64 held); the 2 ms receive timer restarts on every
  arrival, so it cannot fire while the sender keeps sending.
- The records, s069 r005 flow 3: 2 packets until 10 ms, 8,197 by 13 ms, then repairs of 1–6 packets every 10.0–12.5 ms (mostly
  10.5) to the end, 17 packets in 86 ms, while the sender sent 207 MB. The rhythm is one 10 ms trip (fault C) plus the 500 µs
  NACK interval.
- Fix (Claude chat; I agree): hold the sender to the receiver's reorder buffer (essential), and resend several missing packets
  per NACK from the 64-packet map (faster). Claude chat: IRN limits unconfirmed packets to about what the path holds (fairly
  sure); Falcon-like designs use bounded windows with bitmaps (less sure). Jakob's choice.
- Prediction to test after the fix: a flow moves at most one buffer-full per long-route delay: 8,192 × 1,000 bytes per 10 ms is
  about 6.5 Gb/s, a quarter of its link.

### C. Under plain adaptive routing, feedback (ACKs, NACKs, congestion notifications) follows the per-flow hash

- `SwitchNode` (our fat-tree routing, commit c442eee): "data packets only (UDP = RDMA data); everything else falls through to the
  per-flow hash". Ties among data uplinks are broken at random.
- A leaf has four uplinks toward a leaf of its own site: two to spines of its site (short) and two to spines of the other site (two
  long cables). So the hash puts the feedback of some flows within a site on a 10 ms route, for the whole run; between sites every
  route has one long cable anyway. **Counted 2026-12-02** (the program's new per-flow record, `feedback_long_per_pkt`): **6 of the 8
  flows within a site** (flows 3, 4, 9, 10, 11, 15; not 6 and 7), in both traffic sets (s069–s070 and s073–s074).
- **Not under adaptive_short** (commit 01a9ff9): it narrows the next hops of every packet, feedback too, to the short routes
  before the data-only branch (`switch-node.cc:855–861`); toward a server of its own site a leaf keeps only the two spines of its
  site (`longcable.cc:807–822`). Its feedback stays short.
- It slows those flows' congestion control, ACK clock and loss repair (fault B's rhythm). Whether a real fabric routes feedback
  adaptively is a question for Mark; the fix (route feedback like data, or keep the hash on purpose) is ours to make.

## Past results

**Suspect** (a flow stopped or starved by fault A or B, or unexplained):

| runs | setup | goodput | why |
|---|---|---|---|
| s073 r005, s074 r005 | adaptive, go-back-N, 65536, HPCC | 0.480 | A: 8 flows stopped |
| s074 r007 | adaptive_short, go-back-N, 65536, HPCC | 0.365 | A: 8 stopped |
| s074 r012 | adaptive, go-back-N, 65536, DCTCP, 8 MB | 0.201 | A: 12 stopped |
| s074 r006 | ECMP, go-back-N, 65536, HPCC | 0.472 | A: 2 stopped |
| s073 r008 | ECMP, go-back-N, 65536, DCTCP | 0.467 | A: 1 stopped |
| s069 r005, r012; s070 r004 | adaptive, selective repeat, 8192, DCQCN | 0.395 | B: 8 flows |
| s070 r006, r008 | adaptive, selective repeat, 8192, HPCC / DCTCP | 0.188 / 0.328 | B |
| s069 r013, s070 r005 | ECMP, selective repeat, 8192, DCQCN (drops) | 0.322 / 0.271 | 1 flow starved; 1 buffer full |
| s069 r006, r009 | adaptive, go-back-N, 8192, HPCC / DCTCP | 0.324 / 0.330 | flows starved (r009: no drops) |
| s069 r008; s070 r007; s073 r006, r009; s074 r008 | TIMELY | 0.006–0.030 | A: 4 stopped in three of them; the rest unexplained |

**Withdraw for now**: HPCC against DCTCP; "ECMP is worse" under DCTCP or HPCC; "adaptive_short loses with HPCC"; "8 MB is much
worse"; "TIMELY collapses"; every selective-repeat result at 8,192.

**Stand, but affected by fault C** (no drops in the whole run, no reorder buffer full; plain adaptive, so 6 of the 8
within-site flows get their feedback over two long cables): 0.848 (adaptive, go-back-N, 65536, DCTCP), 0.727 (adaptive, go-back-N,
65536, DCQCN).

**Stands, not affected by fault C**: 0.596 (adaptive_short, go-back-N, 65536, DCQCN; no drops): its feedback takes the short
routes. It lost to 0.727 by capacity, in this permutation (three within-site flows on two short uplinks, at leaves 1 and 2).

All three are results of this simulator with a reorder buffer of 65,536 (maybe not realistic).

**Repeat after the fixes**: HPCC with adaptive and adaptive_short; adaptive_short with DCTCP (never run); ECMP with DCTCP; the 8 MB
run; both resend modes at 8,192; and, after fault C, the two plain-adaptive results that stand, with adaptive_short run beside
them as the comparison.

## The six items now

### 1. Lossless or lossy (PFC on/off): after the fixes

- `QbbNetDevice` attribute `QbbEnabled`: a flag in `scratch/longcable/longcable.cc`, a setting in `harness/rdma.py`, the form.
  Three choices: on, off, off on the long cables only (the program knows each port's cable).
- The resend timer: one fixed value, default 67.1 ms; the selective-repeat receive timer the same. Saved briefs that do not name it
  run as before; when the form loads one for a new session it ticks the timer and says so; unticking gives the saved brief back.
- In lossy mode: headroom 0 (the whole buffer shared), headroom rows greyed, the pause measures left out, and the description the
  AI receives no longer says "lossless … tells the sender to pause".

### 2. Cable presets: "all short" and "all long"

- Both lengths set to the within-site or the between-site length, single-cable exceptions cleared, site letters kept. The buffer
  rule passes all long at long-cable's values (32 MB, cap 2,048 KB; at least 10 MB with that cap); at 6 MB a cap of 1,024 KB passes
  for mixed, all long and all short.

### 3. Buffer: one value for all switches, and what it means shown beside it

- One `bufferMb` for every switch; beside it how long one congested port can absorb: (buffer − headroom − reserve) / 9 / port
  speed at the default threshold (Claude chat: right for one congested port). At 6 MB with a cap of 1,024 KB about 144 µs, like
  a 64 MB chip with 400 Gb/s ports (about 140 µs).
- Beside the headroom, what the long cables get against what they need (1,024 KB of 47 MB: not lossless on the long cables).
- Marking against pausing: at 6 MB one congested port pauses at about 440 KB, and marking is certain at 400 KB (`kmaxKb` 1,600 at
  100 Gb/s, scaled to 25 Gb/s); with several congested ports pausing comes first. Show both points beside the ECN settings.

### 4. Reorder buffer: the form's pre-filled maximum 8,192, a placeholder until Jakob confirms

- Only the pre-filled maximum; the program's limit and saved briefs stay. Under plain adaptive routing any buffer below about
  31,000 packets meets fault B until it is fixed.

### 5. Marks: four kinds

- Resources (switch buffer, reorder buffer, headroom); physics (cable lengths, server cable, link speeds, fibre delay); changes the
  question (servers per leaf, traffic pattern, which pairs, never to the same leaf, flow size, start spread); changes the
  measurement (simulated time, measured from, the two seeds). The warning shows whenever such a setting is open to the AI, also
  when a saved brief or a session fills the form; the same marks on a session's list of settings.

### 6. Results: the page flags (building now)

From each simulation's summary.json (per flow: goodput and its own fair share), params.json and metrics.json; for a person only
(no agent reads them). Counts over the 51 past RDMA simulations:

- **Some flows starved**: the slowest flow got less than 1 % of what the median flow got (19 runs).
- **The whole run collapsed**: the median flow got less than 10 % of its fair share (13 runs; the next lowest median is 24.5 %).
- **Reorder buffer full**: `max_reorder_pkts` reached the setting (24 runs).
- **Reorder buffer above 8,192 packets**: more than a card is likely to hold (20 runs; 8,192 until Jakob says).
- **Drops before the measured part**: the whole run dropped more than the measured part shows (27 runs; s073 r005: 13,907
  against 0).
- resent_frac beside the aim where it is missing (the answer card, the "Best so far" hover box).

## What the plan misses (Claude chat; I agree)

- **The reproduction**: all short, all long, mixed, at the defaults and at the best settings, after the fixes.
- **Checks of the fixes**: one flow loses one packet and recovers, by NACK (fast) and by the timer (about 67 ms; run long enough
  to see it); an all-short network reaches about 1.0.
- **Timers tuned for microseconds**: NACK interval 500 µs, receive timer 2 ms, DCQCN timers, against round trips of 10–20 ms.
- **One seed only**; **bit errors on long fibre** (ask Mark); **a realistic baseline** signed off by Jakob, as a new brief.

## Order of work

1. Now: the page flags (item 6), live; the questions file, for the operator to send.
2. After Jakob's answers: faults A and B in his model; fault C in our routing; the checks of the fixes.
3. The form: lossless/lossy, the presets, the buffer's meaning, the 8,192 pre-fill, the marks.
4. With the operator's word: the reproduction runs, then the runs to repeat.

## Decisions open

1. Fault C: route feedback adaptively like data / keep the hash on purpose (after Mark's answer).
2. The faster loss call for fault A: a gap older than the largest route-delay difference / another rule (Jakob).
3. The reproduction runs after the fixes: as operator runs (not shown to an AI) / as a session.
