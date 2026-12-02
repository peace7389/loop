Please review, critically, the updated plan review in my public repository github.com/peace7389/loop:
plans/2026-12-02-rdma-feedback-controls-review.md (branch main, from commit 9dab8e9). Answer in plain language.

CONTEXT
You reviewed the first version of this plan earlier (the prompt you answered is plans/2026-12-02-rdma-feedback-controls-review-prompt.md). Claude Code, which builds the project, weighed your review against the code and the run records and rewrote the file. Its main change: two faults in the simulator's network-card model come first, before any change to the form, because they distort past results even with PFC on. Nothing has been built or run since; the new evidence comes from records already in the repository.

WHERE TO CHECK
- Run records: sessions/s069 to s074, runs/rNNN/: params.json (the settings), metrics.json (the measures over the measured part), summary.json (the whole run, including drops_pkts), flows.csv (per flow: min and max path delay, rtt_us, window_bytes, delivered_bytes, max_reorder_pkts). s069 and s070 ran an earlier brief: 100 ms simulated, measured from 40 ms, all flows starting at once.
- Our harness: harness/rdma.py (the list of settings; the buffer and headroom rule, headroom_problems), viewer/brief_rdma.js (the form), viewer/evidence_panels.js (the table that shows resent_frac).
- Jakob's simulator is not in the repository (it is his code). The file cites it as file:line in his tree; check the logic as the file describes it, and say what you would want quoted where a claim depends on a detail.

WHAT CHANGED IN CLAUDE CODE'S VIEW (a summary; the details are in the file)
1. Fault A: under go-back-N, a lost packet stops a flow for good when the reorder buffer is at least the window (DCTCP, HPCC). Evidence: with the 65,536 buffer, the 6 DCTCP/HPCC runs that dropped packets (all at start-up, so the page showed 0 drops) each have a flow that delivered nothing in the measured part; the 5 such runs without drops have slowest flows of 0.64-0.75.
2. Fault B (you found it): with a reorder buffer of 8,192 and plain adaptive routing, flows within a site collapse. Under selective repeat they stop after about 8,200 packets with no switch drops; under go-back-N they get 28,000-66,000 packets of a fair share of about 290,000. The cause is not explained; one mechanism seen in the code: a NACK for the same gap may repeat every 500 us and each one sends a go-back-N sender back to the gap, while round trips are 10-20 ms.
3. Suspect past results: 8 runs (a table in the file). The conclusions "HPCC is worse than DCTCP", "ECMP is worse" (with DCTCP or HPCC), "adaptive_short loses with HPCC" and "8 MB is much worse" rest on stopped flows; the 0.848 answer had no drops.
4. Agreed with you: the resend timer is needed in lossless mode too; no "lossy only with selective repeat"; one buffer value for all switches, with "how long one congested port can absorb" shown beside it; two presets (all short, all long); the flag on max_reorder_pkts above a capacity I set, in any routing; marks for "changes the question" and "changes the measurement".
5. Two points where it differs from you: (a) a saved brief that does not name the new timer runs as before, so past sessions stay comparable; new briefs get the timer by default. (b) The timer uses the round trip of the longest path a flow can take: under plain adaptive routing a flow within a site can cross two long cables (a 20 ms round trip), so about 60 ms, not 30.
6. Two corrections of its own first version: its earlier evidence run (s069 r006) does not fit fault A (window 62.5 MB, larger than the 8.2 MB buffer); the 1 MB floor of the buffer rule matters less than it said.
7. New: a second flag, "a flow delivered nothing in the measured part" (13 past runs: fault A 6, fault B 2, all 5 TIMELY runs), and the whole run's drops shown beside the measured part's.

WHAT I'D LIKE FROM YOU
1. Check the evidence for faults A and B in the run records. Is each explanation right? Does anything in the records contradict it?
2. Fault B: what could make selective repeat stop completely once its reorder buffer is full? List what to look for in the code, the most likely first.
3. The two points where Claude Code differs from you (5a, 5b): who is right, and why?
4. The suspect list: complete and right? Which conclusions of s073 and s074 should be withdrawn now, and which runs are worth repeating after the fixes?
5. The "absorb time" formula, (buffer - headroom - reserve) / 9 / port speed for a pause threshold of 1/8 of the free buffer: right? Are "slowest flow exactly 0" and "max_reorder_pkts above a capacity" the right tests, or would you set them differently?
6. The order of work (the simulator, then the page signs, then the form, then the reproduction runs): agree?
7. The questions for Mark and Jakob at the end of the file: clear, correct, complete? Rewrite any you would send differently, and cut what they cannot answer.
8. Anything still missing or wrong in the file.

Say how sure you are. Don't assume details of Jakob's code beyond what the file states; where an answer depends on one, say what to check. Keep it short: a few lines per point.
