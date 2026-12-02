Please review, critically, the plan to fix the RDMA simulator in my public repository github.com/peace7389/loop:
plans/2026-12-02-simulator-fix-plan.md (branch main). Answer in plain language.

CONTEXT
You reviewed the plan for Mark's and Jakob's feedback three times (plans/2026-12-02-rdma-feedback-controls-review.md, which
holds the three faults A, B and C with their evidence). Since then: (1) your note on adaptive_short was checked against the code:
adaptive_short narrows every packet's next hops, feedback too, to the short routes, so fault C does not touch it; its loss to
plain adaptive in s074 is capacity (three within-site flows on two short uplinks at leaves 1 and 2); 0.596 stands, 0.848 and
0.727 stand but are affected by fault C. (2) I will not send questions to Jakob, so the choices the review left to him are
mine. (3) The simulator cannot be rebuilt where it is (the lab's storage is over its quota), so the plan moves it first.
Jakob's code is in a private repository; plans/2026-12-02-ns3-rdma-code-summary.md describes it in our words, with line
numbers. Nothing in the plan is built yet and no session has been run.

WHAT I'D LIKE FROM YOU
1. Fault C: is "short" (feedback over the short routes) the right default for new sessions, against "like data" or "hash"?
2. Fault A: the sender timer (67.1 ms), the receiver's gap timer, the loss threshold (largest route-delay difference + 2 ms:
   12 ms under plain adaptive, 2 ms otherwise) and the NACK repeat (one longest round trip, 20 ms). Sound? Any case where they
   fire when they should not, or never fire?
3. Fault B: holding the sender to the receiver's reorder buffer caps a flow at one buffer per round trip even without loss
   (8,192 packets: about 6.5 Gb/s between sites). Is that how a real card with selective repeat behaves (IRN-like,
   Falcon-like), or too strict? And the NACK that names where the first gap ends: needed, or is the 64-packet map enough?
4. The checks (sections 1-5): enough to show each fix works and that nothing else changed? What would you add or drop?
5. The settings: two new ones (feedback routing; the card's loss recovery), saved briefs running as before, the AI not allowed
   to change them. Right?
6. Section 8, the choices that were Jakob's: which would you change, and to what?
7. Is the plan ready to act on? If not, what must change first? A short verdict per section.

Say how sure you are. Don't assume details of Jakob's code beyond what the files state; where an answer depends on one, say
what to check. Keep it short: a few lines per point.
