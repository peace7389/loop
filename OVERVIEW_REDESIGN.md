# The Overview: the answer first, the claims beside the detail pane

Written from the repository at 458cf42. Read `viewer/evidence_page.js`
(`overview()`, `sessionTab()`) and section 12.1 of the specification first.

## Why

The Overview is now first on a session's page, at full width, so that a reader
meets the conclusion first. That aim is kept. Three things are wrong with how
it is done. Measured on s012 in a 1500 by 1000 px window:

1. **It fills the whole first screen.** The card is 955 px tall. "The system"
   starts 1,078 px down and "What this session is made of" 1,380 px down, so
   the two cards that show what a session is about and what it is made of are
   no longer on the first screen.
2. **A click on a claim shows nothing.** The claims are the only part of the
   card a reader can click. The click opens the claim's test in the detail
   pane, which is 1,800 px down, and marks its evidence in "What this session
   is made of", which is also off the screen. The page does not move, so the
   reader sees no result at all.
3. **A selected claim cannot be read while the pointer is on it**, which is
   the moment right after every click: light text on a light ground
   (contrast 1.07; with the pointer away, 19.17).

## What to build

### Part 1 — The Overview is one band

The card stays first and at full width, and holds only the answer:

- The introduction and its "dismiss" button, as now.
- Four columns side by side (two by two under 900 px):
  1. **The goal**, as now, cut to four lines when longer (the open-goal
     sessions state a long one); the full text is in Part 2's card.
  2. **Recommended settings**, as now, with its lines "at the brief's
     default" and "not named in the report".
  3. **Expected result**, short: the row of the goal's target measure and the
     rows of the measures the brief's conditions name, each with "the brief
     allows ..." as now. Where the brief gives no goal: the first three rows
     the report lists. Then one line, "n more in the final report", when rows
     are left out.
  4. **Its claims**, in numbers only: the counts the card prints today under
     the claims, one per line. Under them, as plain text, not a link: "Each
     claim, with the evidence it cites, is in The final report, beside the
     detail pane."
- The share bar, as now.
- A session without a final report: "No final report" and how it ended, as
  now; in the replay "No final report by this step", as now.

### Part 2 — A new card, "The final report", at the head of the left column

Before "Highlights", so that it stands beside the detail pane. Its small
heading text: "the model's own words: its claims with the evidence each one
cites, then its explanation". In this order:

1. **Its claims**: the same buttons as now, with the counts line and the
   "print evidence sheet" button under them.
2. **Explanation**, cut to six lines with "more" and "less", as now.
3. **Expected result**, the full table, as now.
4. **Holds when**, then **Breaks when**.
5. The line "open on the right: the full final report · the brief · the
   session's summary", moved here from the Overview.

- The card has the model's colour on its left edge, as every part the model
  produced has elsewhere.
- A session without a final report has no such card. In the replay the card
  appears at the step of the final report, not before.
- The Overview and this card are both printed: together they are what the
  page printed as "the overview" before. Both cut texts are printed in full.

### Part 3 — A selected claim can be read

With the pointer on a selected claim, its text and ground keep the contrast
they have with the pointer away.

## Rules

- Never open or print `drafts.jsonl`. Everything is tried on the scratch copy
  on port 8611, never on the real sessions.
- Only the words of section 2 of the specification.
- A click never moves the page. Nothing is filled in.
- Keep the ids the checks use (`ov-goal`, `ov-rec`, `ov-def`, `ov-expl`,
  `ov-none`); `ov-exp` is the full table in the new card. New ids: `s-report`
  (the card), `ov-exp-top` (the short table), `ov-claims` (the counts).
- Nothing else on the page changes: not the header strip, not "The system",
  not "What this session is made of", not the detail pane.

## Done when

In a 1500 by 1000 px window, unless said otherwise:

- **s012.** The Overview is at most 300 px tall. "The system" and the top of
  "What this session is made of" are on the first screen. The band shows:
  the goal on one line; 0.3029 and 400; TCP goodput 671.6 Mbps and UDP loss
  0.009658 with "the brief allows udp_loss_frac <= 0.01", then "5 more in the
  final report"; 5 claims, 3 / 1 / 1 / 0 / 0.
- **s014** (open goal). The goal is cut to four lines. The short table shows
  UDP goodput 485.6 Mbps, TCP goodput 485.9 Mbps, UDP loss 0.757195, then
  "1 more in the final report".
- **s001, s002, s003, s007** (no final report). The Overview says so; there
  is no card "The final report".
- **The click.** On s012, with "The final report" scrolled to the top of the
  window, a click on claim 2 opens "Test of H10" in the detail pane, the pane
  is on the screen, and the page has moved 0 px. The same in a 1440 by 800 px
  window.
- **The selected claim.** With the pointer on it, the contrast of its text
  against its ground is at least 4.5.
- **The replay**, s006 and s014: before the step of the final report there is
  no card "The final report" and the Overview shows no goal, setting, expected
  value or count of claims. `ev_replay.py` passes.
- **Print.** The printed page holds the Overview and "The final report", with
  the explanation and the goal in full.
- Every existing check passes. A check that fails only because a part moved
  from the Overview to the new card is updated; list each one.
- The specification (12.1, and the file table of 17) and the comment at the
  head of `evidence_page.js` describe the new order.

Commit and push when the checks pass.

## Report to give

- The "Done when" results, one by one.
- The height of the Overview before and after, for s012 and s014.
- Every check you changed, and why.
- Anything that looks wrong. Then stop.
