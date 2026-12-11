# One frame per experiment: review of s078's page and a proposal (2026-12-11)

The operator, 2026-12-11: "On a session's page, how easily does a reader see which simulations belong to one
experiment, which one is the reference, what each other one changes, and which hypothesis (or none) the experiment
serves? Judge it on s078 ... Then propose changes so that a group is visible at a glance: one frame per experiment with
its simulations inside, the reference marked, the one differing setting on each other simulation, the hypotheses under
it (or "a plain look"), and a reused simulation marked as not run again. Viewer only ... Do not build yet."

Looked at on the live page (8600), s078, lean and full page, with screenshots. No code changed for the proposal.

## s078's experiments, from its records

| exp | turn | serves | simulations (label; reused from) |
|---|---|---|---|
| X0 | 0 | the baseline | S0 default |
| X1 | 1 | H2 | S1 default (↩ S0), S2 km1 |
| X2 | 2 | H1 | S3 default (↩ S0), S4 ecmp |
| X3 | 4 | H5 and H6 | S5 hpcc, S6 timely, S7 dctcp, S8 ecmp_km1 |
| X4 | 5 | H8 | S9 dctcp (↩ S7), S10 ecmp_dctcp |
| X5 | 5 | H7 | S11 ecmp_dctcp (↩ S10), S12 adaptive_dctcp (↩ S7) |
| X6 | 6 | H9 | S13 hpcc_km1, S14 timely_km1 |
| X7 | 8 | none (explore) | S15 dctcp_km1 |
| X8 | 12 | H12 | S16 dcqcn_km1 (↩ S2), S17 dctcp_km1 (↩ S15) |
| X9 | 13 | H13 | S18 ecmp_hpcc_1000 |
| X10 | 14 | none (explore) | S19 ecmp_timely_1000 |

20 simulations, 7 of them returned from an earlier one and not run again.

## How the page shows them today

Three places show experiments: the board at the top of "What it needed to find out", the notebook ("The work, step
by step": one card per test), and the simulation pane on the right.

1. **Which simulations belong to one experiment: hard to see.**
   - The board puts each turn's simulation chips in its column, with no frame and no experiment name. Turn 4 draws
     X3's four in two rows (S5 S6 / S7 S8); turn 5 draws X4's and X5's four in two rows too (S9 S10 / S11 S12). The
     same picture means one experiment in turn 4 and two in turn 5.
   - The notebook has one card per test, so X3 shows as two cards: H5's ("3 simulations: ccMode hpcc, timely,
     dctcp") and H6's ("1 simulation: crossSiteKm 1, routing ecmp"). Nothing says they were one batch of four. The
     simulation ids, which the board and the results use, are not in the plan line.
   - **A fault, fixed and live (2026-12-11):** the notebook drew only the first experiment of a turn, so X5 (H7's test
     in turn 5: ran, its check failed, ruled inconclusive) had no card at all. See the HISTORY row.
2. **Which one is the reference: not shown.** For a comparison the Expected line implies it ("at least goodput_frac
   + 0.01 at routing ecmp (ecmp_dctcp)"). A one-simulation test (X3's H6, X9) is compared with a number. The
   simulation pane picks its own comparison (`simRef`: the simulation closest to the defaults), which can differ from
   the rule's.
3. **What each other simulation changes: partly.** The plan line lists the values of the setting that varies
   ("routing adaptive, ecmp at ccMode dctcp"), but not which simulation has which. On the board, only on hover.
4. **Which hypothesis it serves: clear for one test, unclear for a shared experiment.** On the board, H5 and H6 stand
   above S5-S8 in the same column with no line to the chips. In the notebook each card names its hypothesis, but X3 is
   split. The explore runs read well: "▣ X7 explores: “...”" and the same for X10. X0 has another look: "Start · the
   harness's baseline: 1 simulation".
5. **A reused simulation: on the board only.** The board draws it with a dashed edge (legend: "returned, not run
   again"). The notebook's plan does not say it; X4's result notes "the rule names a simulation that had already run
   when it was stated (S7)", and the turn's record has the harness's notes N6-N8.

So a reader can tell which hypothesis a single-test experiment serves. They cannot see at a glance the group, the
reference or what each simulation changes. For X3 and turn 5 they need hovering and the turn's record.

## The proposal: one frame per experiment

One drawing, `EV.expFrame(x)`, used in the notebook. The board gets a small version of it.

```
┌ ▣ X3 · turn 4 · 4 simulations · tests H5 and H6 ───────────────────────────┐
│  ◎ S7  dctcp       the reference                                           │
│    S5  hpcc        ccMode hpcc                                             │
│    S6  timely      ccMode timely                                           │
│    S8  ecmp_km1    crossSiteKm 1 · routing ecmp  (2 settings)              │
│  ┌ H5 ... its test card as today, plan line "uses S5 S6 S7" ┐              │
│  ┌ H6 ... its test card as today, plan line "uses S8"       ┐              │
└────────────────────────────────────────────────────────────────────────────┘
┌ ▣ X5 · turn 5 · 2 simulations · test H7 ───────────────────────────────────┐
│  ◎ S12 adaptive_dctcp   the reference  · ↩ returned from S7, not run again  │
│    S11 ecmp_dctcp       routing ecmp   · ↩ returned from S10, not run again │
│  ┌ H7 ... ┐                                                                │
└────────────────────────────────────────────────────────────────────────────┘
┌ ▣ X7 · turn 8 · 1 simulation · a plain look: “Does dctcp at crossSiteKm=1 ...” ┐
│  ◎ S15 dctcp_km1   the reference                                            │
└──────────────────────────────────────────────────────────────────────────────┘
```

What each part shows (all of it from the records that exist; no harness, brief or session change):

1. **The group**: the experiment's simulations, in the order of its plan. The header gives the experiment, the turn,
   how many simulations and the tests it serves, or "a plain look" and its question for an explore run. X0 gets the
   same frame: "the harness's baseline · a plain look".
2. **The reference**: one simulation per frame marked ◎, with a hover box saying why it is the reference. The rule is
   in unsure item 1.
3. **What each other simulation changes**: the settings in which it differs from the reference. Normally one, shown
   plainly ("routing ecmp"). Two or more are shown and marked "2 settings". Equal settings with another seed say
   "the same settings, seed 2". In a session with fixed settings open, a changed fixed setting counts too.
4. **The hypotheses under it**: its tests' cards inside the frame, as today. Each card's plan line adds the ids of the
   frame's simulations it uses ("uses S5 S6 S7"), so the shared X3 reads as one batch serving two tests.
5. **Reused**: the chip with the board's dashed edge and "↩ returned from S7, not run again" on the same line.
6. **The board**: a thin frame around the chips of one experiment with its id under it (X3; X4 and X5 as two framed
   pairs in turn 5), and ◎ on the reference chip.
7. **The simulation pane**: one line at its head, "S11 · in ▣ X5 with S12 · the reference: S12".
8. **The legend**: three entries more (the frame, ◎ the reference, ↩ reused).

The test cards themselves, the records and the replay are unchanged.

## What I am unsure about

1. **Which simulation is the reference.** I propose the page's existing rule everywhere: the one closest to the
   brief's defaults (`simRef`). Then the frame, the board and the pane always agree, and it works for explore runs,
   for X3 serving two tests, and for one-simulation tests. The other way, taking the simulation a comparison rule
   compares against, gives the rule's own view but has no answer for explore runs, for one-simulation tests, or for
   two tests whose rules compare against different simulations. Your call. With (b), X5's reference is S12
   (adaptive_dctcp, the default routing), while H7's rule reads "at routing adaptive ... above routing ecmp".
2. **Length.** About one line per simulation more in the notebook (s078: about 25 lines).
3. **The board's width.** A frame adds a few pixels per experiment. The board checks have caught overflows of this
   kind before (37 px at 900 px), so the board check runs on every stored session.
4. **The plan line.** Once the frame lists the simulations, the card's plan line repeats them. I propose to keep it
   and add "uses S5 S6 S7": dropping it would change every card of every session.
5. **Order with the change-fixed page work.** That branch also edits evidence_notebook.js and the simulation pane.
   Build this after it is merged, or on top of it.

## The checks it would get

A new check on s078: X3 one frame with four simulations and two cards; turn 5 two frames; X0, X7 and X10 "a plain
look"; one ◎ per frame; the differing setting on each other simulation; the 7 reused marked. Then the page of every
stored session (no script error, every test in a frame, every simulation in exactly one frame), the board check on
every session, and the home, page, lean and polish checks.
