# The notebook, the comparison with random choice, and settings on the system picture

To be done after FORMAT_FIX.md is finished. Read `viewer/evidence_page.js`,
`evidence_test.js`, `evidence_tree.js`, `evidence_best.js`, `evidence_system.js`,
`brief_editor.js` and section 12 of the specification first. Do the parts in
order; after each, run its "Done when" checks and commit. Report at the end
and stop.

Never open or print `drafts.jsonl`. Try everything on the scratch copy on port
8611. No new dependencies. Nothing is filled in: where a record lacks a field,
the page says "not recorded". Every line on the page is a recorded text or a
measured number; no text is rewritten or summarised by a model.

The page already has many views. Parts 1 and 3 replace or merge existing ones;
they must not simply be added beside them.

---

## Part 1 — The notebook is the main view of a session

### What it is
One card per **test** (one hypothesis put to one decision rule), grouped under
a light heading per turn ("Turn 2 · 28 simulations left"). An exploration is a
heading with its question and its simulations, without a card.

Each card has the same six lines, always in this order:

| Line | Taken from | Produced by |
|---|---|---|
| **Question** | the hypothesis's `question`; if absent, the hypothesis text | model |
| **Plan** | what differs between the simulations the decision rule names, in words built from their settings ("UDP rate 100 Mbps at ratio 0.5", "ratios 0.490 to 0.505") | model's design |
| **Expected** | the decision rule in readable form (see below), and the rival in one line | model |
| **Result** | the same rule with the measured numbers filled in, and "held" or "failed" | simulator and harness |
| **Conclusion** | the verdict and the first sentence of its "because"; "more" shows the rest | model |
| **So next** | the verdict's "next"; and a link to each hypothesis that follows from this one | model |

- A coloured left edge by outcome: expected and found (held); expected and not
  found (failed). A failed check is a result, not a warning.
- A mark "changed course here" on a card whose check failed and from which a
  later hypothesis follows.
- A void check (see the audit) shows "void: compared a simulation with
  itself" in the Result line and has a neutral edge.
- A test whose verdict has not come yet shows its last two lines as "not yet".
- Each line carries the small colour of who produced it.
- Clicking a card opens the test's flow chart in the detail pane, as a row of
  the Tests list does now. Clicking a number in Result opens that simulation.

### Readable numbers
Wherever a decision rule or a check is shown on the page, numbers are written
for reading: `tcp_goodput_bps@low_w50 > 800000000` is shown as "TCP goodput
at low_w50 > 800 Mbps"; a filled-in check as "483 Mbps > 800 Mbps: failed".
The exact text stays available on hover and in the flow chart's detail.

### What it replaces
- The notebook takes the place of the Tests list as the first thing in the
  left column under "The final report".
- The Tests list and the tree move behind one switch, "as a list / as a tree",
  closed by default. The session flow and the hypothesis map stay as they are.
- The replay greys cards recorded after the replay step, as it does rows.

**Done when:** s018 shows 11 cards under 6 turn headings; the card of H1 reads
"483 Mbps > 800 Mbps: failed" in Result and carries "changed course here";
s014 shows its void checks marked; a session recorded after FORMAT_FIX shows
the `question` text in the first line and an old one shows the hypothesis
text; in a 1500 by 1000 px window the first card is visible without scrolling
past more than the Overview and "The final report"; `ev_replay.py` passes;
every existing check passes or is updated, each listed.

---

## Part 2 — Best so far, against choosing at random

Operator columns only, and only for a brief with a given goal and a sweep.

- **The random method.** Draw N settings at random, where N is the number of
  simulations the session used. Each draw picks every knob evenly from the
  values of the **first, evenly spaced grid** of the sweep (not from the rows
  added later around the best point, which would favour it). Its result after
  k draws is the best value of the target among draws that meet the brief's
  conditions; before any draw meets them, it has no value. Repeat 2,000 times
  with a fixed seed.
- **On the chart.** A grey band from the 10th to the 90th percentile and a
  dashed line at the median, behind the session's line. The sweep's best row
  stays as the horizontal line.
- **One sentence under the chart**, computed: "Within 0.5% of the sweep's
  best: this session after k simulations; random choice after m in the
  median (never within 40 in p% of repetitions)." Use the words "not reached"
  where it applies.
- **In Compare**, the same band behind the overlaid lines of the ticked
  sessions.
- The legend says exactly what the band is and from which rows it is drawn.

**Done when:** for s006 and s012 the band and the sentence appear with
operator columns on and not with them off; the numbers in the sentence equal
a recount by a separate script from the sweep table; a session of
`two-hosts-open` shows "not applicable: the goal is chosen by the model".

---

## Part 3 — The system picture is where settings are read and set

Step A (page only):
- In a session, clicking a part of "The system" shows its settings as now,
  each with its value, its range and a label: "the model may change it" or
  "fixed by the operator", in two colours, with one legend.
- In the brief editor, the same picture is the form: clicking a part opens
  its settings for editing, each with a switch "fixed / the model may change
  it", a value or a range, and a default. "Save as new brief" as now. The
  existing form stays reachable as "all settings as a list".

Step A2 (what a brief can say, beyond today):
- For each numeric knob, an optional "step": the model's values are rounded to it and the
  rounding is recorded as a clamp. Shown to the model with the knob's range.
- In a given goal, an optional "tolerance" in per cent: two results closer than this count
  as equal. It is shown to the model in the brief, used by score.py when it compares the
  recommendation with the sweep's best ("at the best, within the tolerance"), and stated on
  the page beside the goal.
- The brief editor offers both, with a one-line explanation of each, and a short list of
  ready-made variations of the selected brief to start from: "no loss allowed", "coarse
  ratio (steps of 0.01)", "small budget (15 simulations)".
Done when: a brief with a ratio step of 0.01 makes a scripted design at 0.3034 run at 0.30
and records the clamp; a goal with a 1% tolerance scores s006 as "at the best, within the
tolerance"; the three variations can be opened, saved as new briefs and started.

Step B (settings the simulator already has): link rate, link delay and MTU
can be opened to the model by a brief. The answer format, `clamp` and the
prompt take the brief's knobs as they are (FORMAT_FIX Part 1 already builds
the format from the brief).

Step C (new settings, one at a time, each with an operator check that
predicts a number): separate queue lengths for UDP and TCP; the TCP initial
window; a maximum rate per flow; a third scheduling policy, strict priority.
With every new setting at its default, the outputs of operator checks 1 to 4
must be byte-identical to today's. Do Step C only if Steps A and B are done
and their checks pass; report before starting it.

**Done when (A and B):** a new brief with link delay as a knob can be written
on the picture, saved, and a scripted session run on it states `linkDelay` in
every design; the two colours on the picture agree with the brief for
`two-hosts-open` and `two-hosts-udp-demand`; `check_objects.py` passes.

---

## Report to give

- Each "Done when", one by one.
- Which existing views were moved behind a switch.
- Line count of each viewer file.
- Anything that looks wrong. Then stop.
