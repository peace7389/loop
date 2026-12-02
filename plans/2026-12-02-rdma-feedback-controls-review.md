# Review of the plan: Mark's and Jakob's feedback as controls on the RDMA form

2026-12-02. Status: reviewed twice, **not built**, no session run. First my review; then Claude chat's review (from the prompt
`2026-12-02-rdma-feedback-controls-review-prompt.md`), weighed against the code and the records of s069–s074 (reading only:
nothing was run). This file is the current view; the first version is in git (3323d2d).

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

## What changed in my view after Claude chat's review

1. **The simulator comes first.** Two faults in the network-card model distort past results, in lossless mode too: a flow that
   loses a packet can stop for good (go-back-N), and within-site flows collapse when the reorder buffer is smaller than the
   reordering (both resend modes). Both are shown below from the records. The form changes are worth little before they are fixed.
2. **The resend timer is needed in lossless mode too** (Claude chat was right; I had it off there). Lossless runs did drop
   packets: 8 past DCTCP/HPCC runs dropped 164–44,865 packets, mostly during start-up, and every one has a flow that delivered
   nothing or almost nothing. I differ on one point: a saved brief that does not name the new setting should run as before, so that past sessions
   stay comparable; new briefs get the timer by default.
3. **"Lossy only with selective repeat" is dropped as an alternative**: selective repeat has its own stall (Claude chat found it;
   confirmed below).
4. **The timer's length**: about 3 × the round trip of the *longest* path a flow's packets can take, not its shortest. Under plain
   adaptive routing a flow within a site can cross two long cables (20 ms round trip), so its timer is about 60 ms; between sites
   about 30 ms.
5. **Buffer: one value for all switches** (Claude chat), not one per switch from its ports (mine). The plan's formula (port speed
   × number of ports) shrinks the buffer with our small simulated switches; a real chip's buffer does not shrink with fewer ports.
   What should look real is how long one congested port can absorb traffic: the form should show that.
6. **The 1 MB floor matters less** than I said: at the 2–8 MB Claude chat suggests, the rule passes (mixed cables: 2 MB with a
   headroom cap of 256 KB, 4 MB with a cap up to about 1 MB); it refuses only around 1 MB.
7. **Two presets, not one**: "all short" and "all long" (Claude chat: all short shows whether the collapse at the defaults is about
   cable length at all).
8. **The flag tests the cause, not a symptom**: `max_reorder_pkts` above a capacity the operator sets, in any routing (Claude
   chat). I add a second flag, "a flow delivered nothing", and the drops of the whole run, since start-up drops do not show today.
9. **Correction**: my first version said s069 r006 fits the go-back-N stall. It does not: its windows (62.5 MB) were larger than
   its reorder buffer (8.2 MB), so a NACK could come. The evidence below replaces it.

## The two faults in the simulator

### A. Go-back-N: one lost packet can stop a flow for good

- The mechanism (Jakob's tree, `src/point-to-point/model/`): the sender resends only on a NACK; the receiver sends one only when a
  packet arrives whose gap is wider than the reorder buffer holds (`rdma-hw.cc:935`). ACKs carry only the in-order point
  (`rdma-hw.cc:621`), and the sender counts everything after it as in flight (`rdma-queue-pair.cc:215`, `snd_nxt - snd_una`).
  DCTCP and HPCC stop sending new data when the window is full (`IsWinBound`). No sender timeout exists (a comment mentions a
  PTO; none is implemented). So when the window is not larger than the reorder buffer, a drop stops the flow: later packets fit
  in the buffer (no NACK), the window fills, nothing more arrives, nothing times out. Claude chat's condition, confirmed.
- The windows are sized for the longest path: 31.3 MB between sites, 62.5 MB within a site (its 20 ms round trip). The reorder
  buffer of 65,536 packets holds 65.5 MB: larger than both.
- The records: with a reorder buffer of 65,536 and DCTCP or HPCC, the 6 runs that dropped packets (6,846–44,865, all before the
  measured part) each have a flow that delivered nothing in the measured part (slowest flow 0); the 5 runs without drops have
  slowest flows of 0.64–0.75. The page shows these 6 runs with 0 drops, because the measure counts the measured part only.
- **Suspect past results** (drops under DCTCP or HPCC; the measured goodput is lowered by stopped flows):

  | run | setup | goodput |
  |---|---|---|
  | s069 r006 | adaptive, go-back-N, 8192, HPCC (also fault B) | 0.324 |
  | s070 r006 | adaptive, selective repeat, 8192, HPCC (also fault B) | 0.188 |
  | s073 r005, s074 r005 | adaptive, go-back-N, 65536, HPCC | 0.480 |
  | s073 r008 | ECMP, go-back-N, 65536, DCTCP | 0.467 |
  | s074 r006 | ECMP, go-back-N, 65536, HPCC | 0.472 |
  | s074 r007 | adaptive_short, go-back-N, 65536, HPCC | 0.365 |
  | s074 r012 | adaptive, go-back-N, 65536, DCTCP, 8 MB buffer | 0.201 |

  So these conclusions of s073/s074 rest on stopped flows: "HPCC is worse than DCTCP", "ECMP is worse" (with DCTCP/HPCC),
  "adaptive_short loses with HPCC", "8 MB is much worse". The answer (0.848) and its close variants had no drops and stand as
  results of this simulator.

### B. Within-site flows collapse when the reorder buffer is smaller than the reordering

- Under plain adaptive routing a flow within a site can take a path over two long cables (10 ms one way) or over two short ones
  (10 µs): its packets can arrive up to about 10 ms apart, about 29,000 packets at 25 Gb/s.
- Selective repeat, reorder buffer 8,192 (s069 r005 and r012, s070 r004, r006, r008; DCQCN, HPCC, DCTCP): every within-site flow
  delivered only about 8,200–8,600 packets in 100 ms (a fair share is about 290,000), with its reorder buffer full (8,192);
  s069 r005 dropped no packet at all. Why it stops entirely is not yet explained (Claude chat: "explain or fix that first").
- Go-back-N, same buffer (s069 r004, DCQCN): within-site flows delivered 28,000–66,000 packets. One cause seen in the code: a
  NACK for the same gap may repeat every 500 µs (`nackIntervalUs`), each NACK sends the sender back to the gap (`RecoverQueue`:
  `snd_nxt = snd_una`, `rdma-hw.cc:986`), and the round trip is up to 20 ms: up to about 40 rewinds before the first resend arrives.
  This is one of the "timers tuned for microseconds".
- Consequence for item 4: 8,192 is the range where this simulator misbehaves for within-site flows under plain adaptive routing.
  With adaptive_short they stay on short paths (s074 r003 held at most 1,353 packets), where 8,192 is enough.

## The six items now

### 1. Lossless or lossy (PFC on/off): keep, after fault A is fixed

- The switch exists: `QbbNetDevice` attribute `QbbEnabled` (with it false a port ignores PAUSE frames; switches still send them).
  It needs a flag in `scratch/longcable/longcable.cc`, a setting in `harness/rdma.py`, the form.
- First a go-back-N sender timer in RdmaHw, about 3 × the round trip of the longest path the flow can take (the program already
  computes it: `rtt_us` in flows.csv), with a floor of about 1 ms (Claude chat). The selective-repeat receiver timeout (2 ms today,
  below the 10–20 ms round trips) scaled the same way. Claude chat: real cards use 4.096 µs × 2^n, often tens of ms.
- Default: on for new briefs; a saved brief that does not name it runs as before (the "as before" switch Claude chat asks for).
- In lossy mode: headroom 0 (the whole buffer shared), the headroom rows greyed, the pause measures left out (always 0), and the
  description the AI receives no longer says "lossless … tells the sender to pause".

### 2. Cable presets: two one-click buttons, "all short" and "all long"

- They set both lengths to the within-site or the between-site length and clear the single-cable exceptions; the site letters
  stay, so the within-site and between-site measures are still computed.
- The buffer rule, checked with `rdma.problems`: all long passes at long-cable's values (32 MB, cap 2,048 KB); with that cap it
  needs at least 10 MB (the knob's 8 MB minimum is refused); at 4 MB the cap must be at most about 750 KB. The form shows a refusal
  and the buffer needed before a run.

### 3. Buffer: one value for all switches, and what it means shown beside it

- Keep one `bufferMb` for every switch (leaf and spine are usually the same class of chip). Drop the per-Gb/s-of-ports formula.
- Show beside it how long one congested port can absorb traffic at its speed: (buffer − headroom − reserve) / 9 at the default
  threshold (1/8 of the free buffer), divided by the port's speed. At long-cable's 32 MB (cap 2,048 KB) that is about 1 ms; at
  4 MB (cap 1,024 KB) about 70 µs. Claude chat: a 64 MB chip with 400 Gb/s ports gives about 140 µs; the same at 25 Gb/s is
  about 4 MB a switch; suggested values 2, 4 and 8 MB (fairly sure of the chip figures, not of deep-buffer ones).
- Show beside the headroom what the long cables get against what they need (for example 512 KB of 47 MB: "drops expected
  after a pause"): with a few MB, a 1000 km cable cannot be lossless.
- The 1 MB floor: minor; lower it to a few packets when the program is changed anyway.

### 4. Reorder buffer: the form's pre-filled maximum 8,192, as a placeholder until Jakob confirms

- Only the form's pre-filled maximum (the program's limit stays, saved briefs keep their ranges). Results at 8,192 under plain
  adaptive routing wait for fault B.

### 5. Marks: four kinds

- Resources: switch buffer, reorder buffer, headroom (policy, cap, fixed).
- Physics: cable lengths, server cable, link speeds, fibre delay.
- Changes the question (Claude chat): servers per leaf, traffic pattern, which pairs, never to the same leaf, flow size, start
  spread.
- Changes the measurement (Claude chat): simulated time, measured from, the simulator's seed, the traffic seed.
- The warning shows whenever such a setting is open to the AI, also when a saved brief or a session fills the form (long-cable
  opens three resources), in the page's way (icon, word, hover box, in place). The same marks on a session's list of settings.

### 6. Results: resent_frac where it is missing, and three signs to check realism

- resent_frac is already beside the aim in each experiment's table of simulations; add it to the answer card and the "Best so
  far" hover box.
- Flag `max_reorder_pkts` above a capacity the operator sets (8,192 until Jakob says), in any routing: s073 r008 (ECMP) held
  19,687 packets after start-up drops.
- Flag "a flow delivered nothing in the measured part" (slowest flow exactly 0): 13 past runs, fault A (6), fault B (2) and all
  5 TIMELY runs.
- Show the drops of the whole run beside those of the measured part (s073 r005: 13,907 against 0).

## What the plan misses (Claude chat; I agree)

- **The reproduction** the lab asked for: all short, all long, mixed, each at the defaults and at the best settings so far, after
  the fixes. It needs runs: waiting for the operator's word.
- **A sanity check**: does all short reach about 1.0? The best so far (0.848, nothing resent) leaves 15 % unexplained.
- **Timers tuned for microseconds**: the NACK interval (500 µs), the receiver timeout (2 ms) and the DCQCN timers (`rpTimerUs`
  1,500, `alphaResumeUs` 55, `rateDecreaseUs` 4) against round trips of 10–20 ms. All 5 TIMELY runs collapsed (goodput
  0.006–0.03), each with a flow that got nothing.
- **One seed only**: every run used seed 1 and traffic seed 1.
- **Bit errors on long fibre**: losses with PFC on (ask Mark).
- **A realistic baseline** signed off by Jakob, as a new brief (saved briefs stay as they are).

## Order of work (proposed)

1. The simulator: the go-back-N timer; understand and fix fault B (code reading and one short run of a tiny network; Jakob may
   know at once).
2. The page signs that need no new setting: the two flags, the whole-run drops, resent_frac in the answer card (they also mark
   the suspect past runs).
3. The form: lossless/lossy, the two presets, the buffer's meaning, the 8,192 pre-fill, the marks.
4. With the operator's word: the reproduction runs and the sanity check.

## Questions to send

**For Jakob (the simulator)**

1. Go-back-N has no sender timeout (a comment mentions a PTO; none is implemented). With a reorder buffer larger than the
   window, one dropped packet stops a flow for good; in our runs every DCTCP/HPCC run with drops had a flow that delivered
   nothing or almost nothing. Was a timeout planned? Would you use about 3 × the round trip of the longest path?
2. With a reorder buffer of 8,192 packets and adaptive routing over 1 km and 1000 km paths, every within-site flow stopped after
   about 8,200 packets under selective repeat, with no switch drops. Is that expected, or a bug? How should selective repeat
   behave when its reorder buffer is full?
3. A NACK for the same gap may repeat every 500 µs and each one sends a go-back-N sender back, while our round trips are 10–20 ms.
   Should the NACK interval and the receiver timeout (2 ms) scale with the round trip? Which other timers assume microsecond
   round trips?
4. What reorder capacity is realistic for the card you model, in packets of 1,000 bytes? Is 8,192 a plausible upper end?
5. Is `QbbEnabled = false` the right way to model a lossy network in your code (switches still send PAUSE frames)?
6. Would you sign off a realistic baseline (switch buffer, headroom, reorder capacity, timers) for the long-cable problem?

**For Mark (the network)**

1. What loss from bit errors should we assume on 1000 km links (after FEC)? Should the simulation add random loss there?
2. Which switches do you have in mind: shallow buffer (about 5 KB per Gb/s, e.g. 64 MB at 12.8 Tb/s) or deep buffer for long
   links? A 1000 km link at 25 Gb/s needs about 47 MB of PFC headroom per port; with a few MB it cannot be lossless. Is "lossless
   only on the short cables" the realistic case?
3. In the setup you have in mind: lossless (PFC) or lossy RoCE; go-back-N or selective repeat; which congestion control?
4. Which settings must be fixed at realistic values for you to trust a result, and which may the AI change?
5. Is this the reproduction you want to see first: all short, all long and mixed, each at the defaults and at the best settings
   so far?

## Decisions open (recommendation first)

1. Order of work as above, the simulator first / the form first.
2. Saved briefs without the new timer: run as before (comparable with s069–s074) / get the timer too (Claude chat).
3. Fault B: I look into it now (code reading, one short run of a tiny network) / ask Jakob first.
4. Item 3 becomes "one value + how long a port can absorb", instead of the per-Gb/s formula: yes / no.
5. The reproduction runs after the fixes: as a session / as operator runs (not shown to an AI) / later.
