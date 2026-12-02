# Review of the plan: Mark's and Jakob's feedback as controls on the RDMA form

2026-12-02. Status: reviewed, **not built**. Waiting for the operator's choices (the end of this file) and for a review by Claude
chat (its prompt: `2026-12-02-rdma-feedback-controls-review-prompt.md`). No session was run.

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

## In short

Most of the plan is sound and small. Items 2, 4 and 5 are page changes, and half of item 6 is already on the page. Item 1
(lossy) has a trap in the simulator's network card that would give false results if built as written. Item 3 needs a choice
first: leaves and spines have different total port speeds, but the program gives every switch the same buffer. Items 1 and 3
also change Jakob's program (rebuilt while no session runs).

## 1. Lossless or lossy (PFC on/off)

- The switch exists: ns-3's `QbbNetDevice` attribute `QbbEnabled` (default true). In Jakob's tree it is checked where a port
  receives a PAUSE frame: with it false the port ignores PAUSE frames (switches still send them). Our program
  `scratch/longcable/longcable.cc` does not set it, so the option needs a flag there, a setting in `harness/rdma.py`, and the form.
- **Trap: go-back-N has no resend timer.** The sender resends only on a NACK; the receiver sends one only when a packet arrives
  whose gap is wider than the reorder buffer holds (Jakob's tree, `src/point-to-point/model/rdma-hw.cc:935`). DCTCP and HPCC
  (window "auto") send no new data while the window is full (`RdmaQueuePair::IsWinBound`). So with go-back-N, a reorder buffer
  larger than the window, and DCTCP or HPCC, one dropped packet stops the flow for good: the later packets fit in the reorder
  buffer, the window fills, nothing more arrives, nothing times out. A code comment mentions a sender timeout (PTO); none is
  implemented. Selective repeat has a receiver timeout (`RtoNs`, 2 ms in long-cable) and recovers.
- One past run fits this (not proof): s069 r006, HPCC, go-back-N, reorder buffer 8192, 705 drops: its slowest flow got 0 of its
  fair share. s073's answer (go-back-N, reorder 65536, DCTCP) is exactly the risky combination; it had no drops, lossy mode
  makes drops normal.
- Recommended: a go-back-N sender timeout in RdmaHw (real RDMA cards have a retransmission timeout), used in lossy mode and off in
  lossless mode so past results stay the same. Alternative: allow lossy only with selective repeat.
- Also for lossy: a packet is dropped when its port's headroom is used up and its shared use is over the threshold
  (`SwitchMmu::CheckIngressAdmission`), so with PFC off headroom is only extra room per port before drops. Recommended: headroom
  0 (the whole buffer shared) with the headroom rows greyed; the three pause measures left out of the outputs (always 0); the
  description the AI receives must not say "lossless … tells the sender to pause" (`BRIEF_RDMA.descText`).

## 2. "All cables the same length"

- Easy. Recommended: one field "all cables: [ ] km", filled with the within-site length; it sets both lengths and clears the
  single-cable exceptions. The site letters stay, so the within-site and between-site measures are still computed.
- All long (1000 km everywhere) is the informative control for the lab's question: is it the mix of lengths, or the length?

## 3. Buffer per Gb/s of total port speed

- One `bufferMb` for every switch. A leaf's ports total 200 Gb/s (4 servers + 4 uplinks at 25 Gb/s), a spine's 100 Gb/s (4
  leaves), so the formula gives two values. Choose: each switch its own buffer from its own ports (a program change;
  recommended), or one value for all from the leaf.
- Unit: KB per Gb/s, the same number as MB per Tb/s (the way switch chips are quoted).
- Only one in force: a choice "buffer given as: MB per switch / per Gb/s"; saved briefs stay in MB.
- **Second trap:** the program refuses a switch whose ports' headroom + 4 KB a port + 1 MB shared exceed its buffer (Jakob's tree,
  `scratch/longcable/longcable.cc:1423`; `harness/rdma.py` `headroom_problems`; added 11-30 against the silent wrap of the
  pause threshold). The 1 MB floor is our own choice. Shallow-buffer switches (a few MB per Tb/s) give a leaf about 1 MB in all,
  so every realistic value would be refused. Lower the floor to a few packets.

## 4. Reorder buffer

- The range is already editable (the from/to fields of a setting the AI may change).
- "Back to 8192" cannot be long-cable itself: it holds 0–65536 since 11-30, and saved briefs stay unchanged. It can be the form's
  pre-filled maximum when "the AI may change it" is ticked (today the program's limit, 1,000,000). A saved brief or a copy of a
  session keeps its own range (8192 for s069/s070, 65536 for s073/s074); the operator sets it there.
- Do not lower the program's limit in `rdma.SETTINGS`: long-cable and copies of its sessions would be refused.

## 5. Marks for resources and physics

- Resources: switch buffer (and the new per-Gb/s field), reorder buffer, headroom (policy, cap, fixed). Physics: cable lengths
  (within, between, single), server cable, link speeds, fibre delay.
- Locked today (`FIXED_ONLY`): spines, leaves, site letters, single-cable lengths, server cable, fibre delay. Link speeds and the
  within/between-site lengths can be opened to the AI, so the warning matters there.
- long-cable already opens three resources (reorder buffer, switch buffer, headroom cap): show the warning whenever such a setting
  is open to the AI, also when a saved brief or a session fills the form, not only at the click.
- Not in the list: servers per leaf, traffic pattern and flow size can be opened too; they change the question itself. Mark them
  as well? (the operator's choice)
- In the page's way: an icon with a word and a hover box, the warning in place, nothing moves. The same mark on a session's list
  of settings (`EV.rdmaPic`), which is what Mark and Jakob will read.

## 6. resent_frac beside goodput_frac, and the "check realism" flag

- Already there: each experiment's table of simulations shows the aim's measure and resent_frac (`EV.rdmaTwo`,
  `viewer/evidence_panels.js`); each simulation's panel shows every measure. The aim only: the "Best so far" chart, the answer
  card, the Compare page.
- On the real runs (s073 + s074, 24 simulations): 20 used adaptive or adaptive_short, and 15 of those resent exactly 0, including
  the 0.848 answer (its cards held up to 32,210 packets). So the flag marks the headline result, as intended. It would also mark
  s074 r003 (adaptive_short, DCQCN): resent 0 with at most 1,353 packets held, which fits an 8192 buffer: a false alarm. Three
  ECMP runs resent 0 as well (no reordering, no drops); the rule does not flag them.
- "0 resent" means the reorder buffer absorbed every gap; the direct number is `max_reorder_pkts`. Recommended: show it beside the
  flag ("0 resent · the cards held up to 32,210 packets"), and decide whether adaptive_short counts as adaptive.

## Saved briefs and past sessions stay as they are

Every new setting joins `rdma.LATER` with a default that is today's behaviour (PFC on, buffer in MB, no sender timeout), so
long-cable, long-cable-adaptive-short and copies of s069–s074 load and run as before; old sessions' pages show the new settings
at those defaults.

## Checks and sessions

No sessions. Item 1 needs one short simulation of a tiny network (seconds) to see PFC off drop packets and the timer recover:
a check, not a session.

## Decisions open (recommendation first)

1. Lossy with go-back-N: a sender timeout in RdmaHw / lossy only with selective repeat.
2. Buffer per Gb/s: each switch its own / one value for all from the leaf.
3. The flag: adaptive_short counts too, with `max_reorder_pkts` beside it / adaptive only.
4. resent_frac also in: the answer card and the "Best so far" hover box / other places.
