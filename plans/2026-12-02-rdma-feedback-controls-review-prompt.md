I'd like a critical review of a plan for my simulation project. Please answer in plain language.

BACKGROUND
I study whether an AI "researcher", with an AI "supervisor" that reviews its tests, can work on a real networking problem: on a web page I set up a session, and the researcher runs ns-3 simulations within a budget and proposes the best settings. In the recent sessions both were the local Qwen model on our server.

The problem comes from my lab: a two-level fat-tree RDMA network, lossless (PFC), with adaptive routing, where the cables from one spine switch to the leaves have very different lengths (1 km and 1000 km). Experiments show a dramatic loss of bandwidth.

The simulator is Jakob's ns-3.43 RDMA code (HPCC/SimAI lineage: the RdmaHw network-card model, QbbNetDevice with PFC, SwitchNode, SwitchMmu with a shared buffer and per-port headroom; go-back-N or selective-repeat resending; a receiver reorder buffer), plus our own setup program that builds the fat tree from options. We added per-packet adaptive routing for the fat tree (each packet takes the uplink with the fewest bytes queued) and a variant, adaptive_short (only uplinks whose path is at most a set slack longer than the shortest).

A session runs a "brief": every setting is either fixed or left to the AI within a range I set. The saved brief "long-cable": 4 spines, 4 leaves, 4 servers per leaf, all links 25 Gb/s, two sites (leaves AABB, spines AABB), leaf-spine cables 1 km within a site and 1000 km between sites, fibre 5 us/km, every server sends one long flow to another server, 300 ms simulated, measured from 100 ms. Aim: the largest goodput_frac (in-order data delivered / the ideal). The AI may change: routing (ecmp, adaptive), resend mode (go-back-N, selective repeat), reorder buffer (0-65536 packets), congestion control (DCQCN, HPCC, TIMELY, DCTCP), switch buffer (8-128 MB), headroom cap per port (256-32768 KB). 12 simulations, 4 per turn.

Results so far: at the current brief's defaults (adaptive, go-back-N, no reorder buffer, DCQCN, 32 MB) goodput_frac is 0.002: nearly every packet is resent, because adaptive routing reorders packets and go-back-N treats every gap as a loss. The best so far is 0.848 (adaptive, go-back-N, reorder buffer 65536, DCTCP, 32 MB): 0 packets resent, while the receiving cards held up to about 32,000 packets out of order. The current brief has not been run with the reorder buffer at 8192. An earlier version of the brief (100 ms simulated, measured from 40 ms, all flows starting at once, reorder buffer at most 8192) gave at best 0.455.

Two lab colleagues, Mark and Jakob (Jakob wrote the simulator), gave feedback about realism. My plan turns it into controls on the set-up page:

THE PLAN
Apply Mark's and Jakob's feedback as controls on the New session page (RDMA form).
Don't change any saved brief; I'll set the values myself.

1. Add a setting: lossless or lossy (PFC on/off).
2. Add a one-click preset next to the cable lengths: "all cables the same length".
3. Switch buffer: add a field "buffer per Gb/s of total port speed" and show the
   resulting MB (port speed x number of ports x this value). "The AI may change it"
   off by default.
4. Reorder buffer: keep the range editable on the form; set the default maximum
   back to 8192.
5. Mark on the form which settings are resources or physics (buffers, reorder buffer,
   headroom, cable lengths, link speeds, fibre delay), and warn when I open one of
   them to the AI.
6. On the results pages, show resent_frac next to goodput_frac, and flag exactly 0
   under adaptive routing as "check realism".

Don't run any sessions. Note it in HISTORY.md.

FACTS CHECKED IN THE CODE AND THE RESULTS
Item 1
- QbbNetDevice has an attribute QbbEnabled (default true). In this code it is checked only where a port receives a PAUSE frame: when false, the port ignores PAUSE frames (switches still send them). Our setup program does not set it yet.
- SwitchMmu: a port asks for PAUSE when its use of the shared buffer reaches a threshold (the free shared buffer / 2^pfcShift, pfcShift = 3) or its headroom is in use; a packet is dropped only when the port's headroom is also used up. With PFC off, headroom would just be extra room per port before drops.
- Loss recovery (RdmaHw): there is no sender retransmission timeout in either mode (a code comment mentions one; none is implemented). go-back-N: the sender resends only on a NACK, and the receiver sends a NACK only when a packet arrives whose gap from the next expected one is larger than the reorder buffer holds (without a reorder buffer: any gap). Selective repeat: the receiver also has a timeout (default 2 ms): after that long with nothing arriving for a flow, it NACKs what is missing.
- DCTCP and HPCC run with a window of about the path's bandwidth x round trip; the sender sends no new data while the window is full. DCQCN and TIMELY have no window.
- Inference to check: with go-back-N, a reorder buffer larger than the window and DCTCP or HPCC, one dropped packet stops a flow for good: later packets fit in the reorder buffer (no NACK), the window fills, nothing more arrives, nothing times out. Lossless runs so far had few drops; a lossy mode makes drops normal. Scale: a 1000 km path at 25 Gb/s has about 10 ms round trip, about 31 MB (31,000 packets of 1000 bytes) in flight. One past run fits the inference (not proof): HPCC, go-back-N, reorder buffer 8192, 705 drops, and its slowest flow got 0 of its fair share.
Item 2
- Cable lengths are three settings: within a site, between sites, and a list of single-cable exceptions. With all lengths equal the site letters stay, so the within-site and between-site measures are still computed.
Item 3
- One buffer size for every switch. A leaf's ports total 200 Gb/s (4 servers + 4 uplinks), a spine's 100 Gb/s (4 leaves).
- Headroom per port = 3 x rate x one-way cable delay + 4 packets, capped or fixed by policy; uncapped, a 1000 km cable at 25 Gb/s needs about 47 MB per port.
- The program refuses a switch whose ports' headroom + 4 KB reserve per port + 1 MB shared exceed its buffer (added after we found that the MMU's 32-bit pause threshold wrapped silently, i.e. no PFC at all). The 1 MB floor is our own choice.
Item 4
- The program accepts 0-1,000,000 packets. long-cable gives the AI 0-65536 (0-8192 until 2026-11-30). On the form, ticking "the AI may change it" fills in 0 to 1,000,000; the range can be edited either way. I want saved briefs left unchanged.
Item 5
- Settings the AI can never be given: number of spines and leaves, site letters, single-cable exceptions, server cable length, fibre delay. All others can be opened, including link speeds, the within/between-site cable lengths, servers per leaf, traffic pattern and flow size. long-cable already opens three resources: reorder buffer, switch buffer, headroom cap.
Item 6
- Each experiment's table of simulations already shows the aim's measure and resent_frac side by side; each simulation's panel shows every measure. The "Best so far" chart, the answer card and the Compare page show only the aim.
- Another measure exists: max_reorder_pkts, the most packets any receiving card held.
- In the two latest sessions (24 simulations), 20 used adaptive or adaptive_short routing; 15 of those resent exactly 0, including the 0.848 answer (cards held up to about 32,000 packets). One adaptive_short run resent 0 with at most 1,353 packets held. Three ECMP runs also resent 0 (no reordering, no drops).
General
- A saved brief that leaves out a setting added later gets that setting's default, so every new setting must default to today's behaviour (PFC on, buffer in MB) to keep saved briefs and past sessions unchanged.

PROPOSALS FROM CLAUDE CODE (which will build it); please critique, don't just accept
1. Add a go-back-N sender timeout to RdmaHw (off in lossless mode, so past results stay the same); or allow lossy only with selective repeat. In lossy mode: headroom 0 (the whole buffer shared) with the headroom rows greyed, the pause measures left out (always 0), and the network description the AI receives no longer says "lossless".
2. One field "all cables: [ ] km", filled with the within-site length; it also clears the exceptions. All long (1000 km) is the informative control: is it the mix of lengths, or the length?
3. Each switch gets a buffer from its own ports (a program change), or one value for all from the leaf. Unit: KB per Gb/s (the same number as MB per Tb/s). A choice "buffer given as MB per switch / per Gb/s", so only one is in force. Lower the 1 MB floor to a few packets, or realistic shallow buffers are all refused.
4. Change only the form's pre-filled maximum to 8192; keep the program's limit and the saved brief.
5. Show the warning whenever such a setting is open to the AI, also when a saved brief or a past session fills the form; maybe mark the workload settings (servers per leaf, traffic, flow size) as "changes the question"; the same marks on a session's results page.
6. Show max_reorder_pkts beside the flag; decide whether adaptive_short counts as adaptive; add resent_frac to the answer card and the "Best so far" hover box.

WHAT I'D LIKE FROM YOU
1. Your own view of each of the six items, from the facts above, before you read the proposals: keep / change / drop, why, and the concrete change.
2. Which proposals you disagree with, and why.
3. Is the stall inference in item 1 right? If a timeout is the fix, what value is realistic for an RDMA NIC when the long paths have a 10 ms round trip?
4. What a realistic lossy RoCE setup looks like (headroom, drop threshold, ECN), and what else must change for lossy results to be credible.
5. Buffer per Gb/s: per switch or one value? Typical ranges for shallow-buffer and deep-buffer switches? Is "the ports used in this small simulated network" the right base, when a real switch chip has many more ports sharing its buffer?
6. A realistic reorder-buffer capacity for an RDMA NIC, in packets of 1000 bytes; is 8192 reasonable?
7. The flag rule: "exactly 0 resent under adaptive routing", a rule on max_reorder_pkts against a realistic capacity, or both?
8. What the plan misses, if the goal is results Mark and Jakob would accept as realistic.
9. Questions I should ask Mark and Jakob.

Say how sure you are about hardware numbers. Don't assume code details beyond these facts; where an answer depends on one, say what to check. Keep it short: one short paragraph per item, then the lists.
