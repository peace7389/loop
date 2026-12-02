# Review of the plan: Mark's and Jakob's feedback as controls on the RDMA form

2026-12-02. Status: reviewed three times, **not built**, no session run. My review; Claude chat's first review (prompt:
`2026-12-02-rdma-feedback-controls-review-prompt.md`); Claude chat's second review (prompt: `...-prompt-2.md`), each weighed
against the code and the records of s069–s074 (reading only: nothing was run). This file is the current view; earlier versions
are in git (3323d2d, 9dab8e9).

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

## What changed after Claude chat's second review

1. **Fault A is larger than this file said**: Claude chat's counts of stopped flows are exact (8, 8, 8, 12, 2 and 1 flows of 16).
   A test that does not depend on the window finds them: everything the sender sent past the in-order point sits in the
   receiver's reorder buffer.
2. **Fault B is explained by the code** (Claude chat's four questions, answered below): under selective repeat the sender is not
   held back by the receiver's buffer, the receiver throws away what does not fit, each NACK repairs one packet, and the receive
   timer restarts on every arrival. So the question for Jakob is no longer "why" but "which fix".
3. **One fixed resend timer, 67.1 ms** (4.096 µs × 2^14, as a real card is set), instead of one per flow: it is above 3 × the
   longest round trip in long-cable (60 ms). Old briefs keep running without it; when the form loads one for a new session, it
   ticks the timer and says so.
4. **The suspect list grows** (TIMELY runs, every selective-repeat run at 8,192, s069 r008 and r009), with what to withdraw, what
   stands and what to repeat.
5. **Flags**: "a flow got less than 1 % of its fair share" (not exactly 0: selective-repeat flows trickle at 0.00005) and "the
   reorder buffer was full".
6. **Buffer**: to match a real chip's ~140 µs for one congested port after headroom, a switch needs about 5–6 MB, not 4.
7. **Wording of fault B**: not "8,192 misbehaves" but any reorder buffer smaller than the reordering (about 31,000 packets) under
   plain adaptive routing; and a prediction to test after a fix.
8. **Order**: the page flags first (cheap; they mark the suspect runs), then the simulator.
9. Where I differ from Claude chat: the TIMELY collapses are not fault A (only 1 flow per run fits it); and fault B needs no
   digging before asking Jakob, since the code already shows the mechanism (details below).

## The two faults in the simulator

### A. Go-back-N notices a lost packet only when a packet arrives more than a reorder buffer past it

- The code (Jakob's tree, `src/point-to-point/model/`): the receiver sends a NACK only when a packet arrives whose gap is wider
  than its reorder buffer (`rdma-hw.cc:935`); ACKs carry only the in-order point (`rdma-hw.cc:621`); the sender counts
  everything after that point as in flight (`rdma-queue-pair.cc:215`); there is no sender timer (a comment names a PTO; none
  exists).
- With a window not larger than the reorder buffer (DCTCP, HPCC; the windows are 31.3 MB between sites and 62.5 MB within a site,
  the buffer of 65,536 holds 65.5 MB) the gap can never get wide enough: **one drop stops the flow for good**. Without a window
  the NACK comes after a full buffer of later packets (65,536 packets: about 23 ms at full speed, much longer at a low rate).
- Stopped flows in the records (signature: what was sent past the in-order point all sits in the reorder buffer):
  s073 r005 and s074 r005 (HPCC): 8 of 16; s074 r007 (adaptive_short, HPCC): 8; s074 r012 (DCTCP, 8 MB): 12; s074 r006 (ECMP,
  HPCC): 2; s073 r008 (ECMP, DCTCP): 1. All their drops happened at start-up, so the page showed 0 drops for them. The 5 DCTCP
  runs with the same buffer and no drops have slowest flows of 0.64–0.75.

### B. Selective repeat: a reorder buffer smaller than the reordering stalls the flow

- Under plain adaptive routing a flow within a site can cross two long cables (10 ms one way) or two short ones (10 µs): its
  packets can arrive up to 10 ms apart, about 31,000 packets at 25 Gb/s. Any reorder buffer smaller than that is overrun.
- The records, s069 r005 flow 3 (Claude chat's reading, checked): 2 packets until 10 ms (the next one took the long route),
  8,197 packets by 13 ms, then 17 more in the next 86 ms (about one per 5 ms), while the sender sent 207 MB.
- The code answers Claude chat's four questions:
  1. The sender is **not** held back by the receiver's buffer: only a window (DCTCP, HPCC) or its rate limits it.
  2. A NACK names the first missing packet, with a map of the next 64 the receiver holds; on a NACK the sender resends **only
     that one** (`ProcessSack`).
  3. A packet beyond the buffer is **thrown away** at the receiver; it may trigger a NACK (at most one per 500 µs for the same
     gap).
  4. The receive timer (2 ms) restarts on **every** arrival, kept or thrown away (`ArmReceiveTimeout` at the end of
     `ReceiveUdp`), so it cannot fire while the sender keeps sending.
  So once the buffer is full, everything new is thrown away, and each thrown-away packet later costs one NACK and one resend
  across routes of up to 10 ms: about one packet per 5 ms.
- Go-back-N with 8,192 is not stalled but slowed (s069 r004: 28,000–66,000 packets of a fair share of about 290,000): each NACK
  sends the sender back to the gap (`RecoverQueue`), a NACK may repeat every 500 µs, and round trips are up to 20 ms.
- **Prediction to test after a fix** (Claude chat): if the sender is held to the receiver's buffer, a flow moves at most one
  buffer-full per long-route delay: 8,192 × 1,000 bytes per 10 ms is about 6.5 Gb/s, a quarter of its link. The reorder
  capacity divided by the difference in route delay caps the speed (65,536 allows 52 Gb/s: no cap; adaptive_short: a small
  difference, no cap).

## Past results

**Suspect** (a flow stopped or nearly stopped by fault A or B, or unexplained):

| runs | setup | goodput | why |
|---|---|---|---|
| s073 r005, s074 r005 | adaptive, go-back-N, 65536, HPCC | 0.480 | A: 8 flows stopped |
| s074 r007 | adaptive_short, go-back-N, 65536, HPCC | 0.365 | A: 8 stopped |
| s074 r012 | adaptive, go-back-N, 65536, DCTCP, 8 MB | 0.201 | A: 12 stopped |
| s074 r006 | ECMP, go-back-N, 65536, HPCC | 0.472 | A: 2 stopped |
| s073 r008 | ECMP, go-back-N, 65536, DCTCP | 0.467 | A: 1 stopped |
| s069 r005, r012; s070 r004 | adaptive, selective repeat, 8192, DCQCN | 0.395 | B: 8 flows |
| s070 r006, r008 | adaptive, selective repeat, 8192, HPCC / DCTCP | 0.188 / 0.328 | B |
| s069 r013, s070 r005 | ECMP, selective repeat, 8192, DCQCN (drops) | 0.322 / 0.271 | 1 flow below 1 %; 1 flow's buffer full |
| s069 r006, r009 | adaptive, go-back-N, 8192, HPCC / DCTCP | 0.324 / 0.330 | flows below 1 % (r009: 5, no drops) |
| s069 r008; s070 r007; s073 r006, r009; s074 r008 | TIMELY | 0.006–0.030 | 2–9 flows below 1 % |

TIMELY: in the two go-back-N runs at 65,536 (s073 r006, s074 r008) only 1 flow each fits fault A's signature; in 8 flows the
reorder buffer did fill, so a NACK came. Their collapse is not explained (likely TIMELY's own reaction to round trips of
10–20 ms; not checked).

**Withdraw for now** (Claude chat; I agree): HPCC against DCTCP; "ECMP is worse" under DCTCP or HPCC; "adaptive_short loses with
HPCC"; "8 MB is much worse"; "TIMELY collapses"; every selective-repeat result at 8,192.

**Stand** (no drops in the whole run, no reorder buffer full; checked): 0.848 (adaptive, go-back-N, 65536, DCTCP), 0.727 (DCQCN),
0.596 (adaptive_short, DCQCN). They stand as results of this simulator with a reorder buffer of 65,536, which may not be realistic.

**Repeat after the fixes**: HPCC with adaptive and adaptive_short; adaptive_short with DCTCP (never run); ECMP with DCTCP; the 8 MB
run; both resend modes at 8,192.

## The six items now

### 1. Lossless or lossy (PFC on/off): keep, after fault A is fixed

- `QbbNetDevice` attribute `QbbEnabled` (with it false a port ignores PAUSE frames; switches still send them): a flag in
  `scratch/longcable/longcable.cc`, a setting in `harness/rdma.py`, the form.
- First a go-back-N resend timer in RdmaHw: one fixed value, default 67.1 ms (4.096 µs × 2^14); the selective-repeat receive timer
  the same. The form shows the longest round trip beside it.
- Saved briefs that do not name it run as before (comparable with s069–s074). When the form loads such a brief for a new session,
  it ticks the timer and says so; unticking it gives the saved brief back, which can then be started as it is.
- In lossy mode: headroom 0 (the whole buffer shared) with the headroom rows greyed; the pause measures left out (always 0); the
  description the AI receives no longer says "lossless … tells the sender to pause".

### 2. Cable presets: two one-click buttons, "all short" and "all long"

- They set both lengths to the within-site or the between-site length and clear the single-cable exceptions; the site letters
  stay. All long passes the buffer rule at long-cable's values (32 MB, cap 2,048 KB); with that cap it needs at least 10 MB; at
  4 MB the cap must be at most about 750 KB; at 6 MB a cap of 1,024 KB passes for mixed, all long and all short.

### 3. Buffer: one value for all switches, and what it means shown beside it

- One `bufferMb` for every switch; the per-Gb/s-of-ports formula is dropped (it shrinks the buffer with our small switches).
- Beside it, how long one congested port can absorb at its speed: (buffer − headroom − reserve) / 9 / port speed, at the
  default threshold (1/8 of the free buffer) (Claude chat: right for one congested port). At 32 MB (cap 2,048 KB) about 1 ms; at
  6 MB (cap 1,024 KB) about 144 µs, close to a 64 MB chip with 400 Gb/s ports (about 140 µs).
- Beside the headroom, what the long cables get against what they need (1,024 KB of 47 MB: "drops expected after a pause").
- The 1 MB floor of the rule: minor; lower it when the program is changed anyway.

### 4. Reorder buffer: the form's pre-filled maximum 8,192, a placeholder until Jakob confirms

- Only the form's pre-filled maximum; the program's limit and saved briefs stay. Under plain adaptive routing any buffer below
  about 31,000 packets meets fault B until it is fixed.

### 5. Marks: four kinds

- Resources: switch buffer, reorder buffer, headroom. Physics: cable lengths, server cable, link speeds, fibre delay. Changes the
  question: servers per leaf, traffic pattern, which pairs, never to the same leaf, flow size, start spread. Changes the
  measurement: simulated time, measured from, the two seeds.
- The warning shows whenever such a setting is open to the AI, also when a saved brief or a session fills the form, in the
  page's way (icon, word, hover box, in place); the same marks on a session's list of settings.

### 6. Results: resent_frac where it is missing, and four signs

- resent_frac beside the aim in the answer card and the "Best so far" hover box (it is already in each experiment's table).
- "A flow got less than 1 % of its fair share" (27 past runs, including every run at the defaults, where nearly all is resent).
- "The reorder buffer was full" (`max_reorder_pkts` equals the setting).
- "`max_reorder_pkts` above a realistic capacity" the operator sets (8,192 until Jakob says), in any routing.
- The drops of the whole run beside those of the measured part (s073 r005: 13,907 against 0).

## What the plan misses (Claude chat; I agree)

- **The reproduction**: all short, all long, mixed, each at the defaults and at the best settings so far, after the fixes.
- **Two small checks of the fixes**: one flow loses one packet and recovers; an all-short network reaches about 1.0 (the best so
  far, 0.848 with nothing resent, leaves 15 % unexplained).
- **Timers tuned for microseconds**: the NACK interval (500 µs), the receive timer (2 ms), the DCQCN timers (`rpTimerUs` 1,500,
  `alphaResumeUs` 55, `rateDecreaseUs` 4), against round trips of 10–20 ms.
- **One seed only**: every run used seed 1 and traffic seed 1.
- **Bit errors on long fibre** (ask Mark); **a realistic baseline** signed off by Jakob, as a new brief.

## Order of work (proposed)

1. The page flags and the whole-run drops (no new setting; they mark the suspect runs on the live page).
2. Send Jakob the questions below; fault B's fix is his design choice.
3. The simulator: the resend timer (fault A); fault B's fix as Jakob chooses; the two small checks.
4. The form: lossless/lossy, the two presets, the buffer's meaning, the 8,192 pre-fill, the marks.
5. With the operator's word: the reproduction runs, then the runs to repeat.

## Questions to send

**For Jakob (the simulator)**

1. Go-back-N has no sender timer (a comment names a PTO; none is implemented), and the receiver sends a NACK only when a packet
   arrives more than a reorder buffer past the gap. With a window not larger than the buffer, one drop stops a flow for good: in
   our runs 1 to 12 flows of 16 stopped this way. Should we add a timer? We would use one fixed value, 67.1 ms (4.096 µs × 2^14).
2. Under selective repeat, as we read your code: the sender is not held back by the receiver's reorder buffer, packets beyond the
   buffer are thrown away, a NACK makes the sender resend only the first missing packet, and the receive timer restarts on every
   arrival. With a buffer smaller than the reordering (10 ms of packets here), a flow then moves about one packet per 5 ms. Is
   that reading right? Which fix do you intend: hold the sender to the receiver's buffer, or resend several missing packets per
   NACK?
3. A NACK for the same gap may repeat every 500 µs, and each one sends a go-back-N sender back, while our round trips are 10–20
   ms. Should a gap get one NACK, repeated only by the timer? Which other timers assume microsecond round trips?
4. What reorder capacity is realistic for the card you model, in packets of 1,000 bytes? Is 8,192 a plausible upper end?
5. Is `QbbEnabled = false` the right way to model a lossy network in your code (switches still send PAUSE frames)?
6. Would you approve this realistic baseline for the long-cable problem: switch buffer 6 MB, headroom cap 1,024 KB a port, reorder
   buffer 8,192 packets, resend timer 67.1 ms in both modes, one NACK per gap; DCQCN timers: your values for 10–20 ms round trips?

**For Mark (the network)**

1. Your experimental setup: how many switches and links, which speeds, which cable lengths, and how large was the loss of
   bandwidth?
2. Are the spines spread over the sites, as we assume (two sites, half the spines in each)?
3. What loss from bit errors should we assume on 1000 km links (after FEC)? Should the simulation add random loss there?
4. Which switches do you have in mind: shallow buffer (about 5 KB per Gb/s, e.g. 64 MB at 12.8 Tb/s) or deep buffer for long
   links? A 1000 km link at 25 Gb/s needs about 47 MB of PFC headroom per port; with a few MB it cannot be lossless. Is "lossless
   only on the short cables" the realistic case?
5. Lossless (PFC) or lossy RoCE; go-back-N or selective repeat; which congestion control?
6. Did "recent fraction" in your message mean the resent fraction?

## Decisions open (recommendation first)

1. Order of work as above (page flags first) / the simulator first.
2. The resend timer: one fixed 67.1 ms / per flow from the longest route.
3. Fault B: wait for Jakob's choice of fix / we choose (hold the sender to the receiver's buffer).
4. Item 3 becomes "one value + how long a port can absorb", instead of the per-Gb/s formula: yes / no.
5. The reproduction runs after the fixes: as operator runs (not shown to an AI) / as a session / later.
