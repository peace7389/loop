# The session page, made readable

Written from the repository at 835a161. Read `viewer/evidence_page.js`
(`sessionTab()`), `evidence_notebook.js`, `evidence_glance.js`,
`evidence_system.js`, `evidence_run.js`, `brief_editor.js`, `evidence_top.js`
and section 12 of the specification first. This sheet replaces "Part 0" and
"Design rules" of any earlier sheet; where they differ, this one decides.

Do the parts in order; after each, run its "Done when" checks and commit.
Report at the end and stop. Never open or print `drafts.jsonl`. Try everything
on the scratch copy on port 8611. No new dependencies. Nothing is filled in:
every line on the page is a recorded text, a measured number, or a count the
page computes from the records by a stated rule. No text is written or
summarised by a model.

## What the page must achieve

A person who has never seen it, in ten minutes and without coaching, can say:

1. what the network is, what the AI was asked, and what it could and could
   not see;
2. which questions the AI set itself, how it tested each, and what it learned;
3. what it proposes, on what evidence, and where that stops being true;
4. in what ways its work was, or was not, the work of a researcher;
5. with operator columns on: whether it was right.

Today the page shows the answer before the question, the step-by-step work
below the report, and the explanation of the page at the bottom. It has 31
view files; a first-time reader meets too much at once.

---

## Part 1 — Three levels of detail

Everything on the session page belongs to exactly one level.

| Level | For | Holds | Where |
|---|---|---|---|
| **1 · At a glance** | understanding in two minutes | the header strip; the setting; the session at a glance; what it needed to find out | open, at the top |
| **2 · Read** | following the work | the notebook; what it proposes; how it worked as a researcher | open, below level 1 |
| **3 · Inspect** | checking a single thing | a test's flow chart, the exact decision rule and numbers, a simulation's settings and charts, the review queue | the detail pane, opened by a click |

- Nothing of level 3 is shown at level 1 or 2 except as something to click.
- Analysis views (best so far, simulations along one knob, the target where
  one knob differs, the verdict table, margins, session flow, hypothesis map,
  tree) are folded by default under "Looking closer", each with one line
  saying what it holds. They are not removed.
- "Highlights" is removed as a separate card: its moments are the marks on
  notebook cards and rows of "What it needed to find out".
- A switch in the header strip, "Brief / Full": Brief is as described; Full
  opens every folded section. The browser remembers it.

**Done when:** on s024 in Brief, in a 1500 by 1000 px window, the first screen
shows the header strip, the setting and the top of the session at a glance,
with no sideways or inner scrolling; "What it needed to find out" is complete
within the second screen; every analysis view is reachable in one click; Full
opens them all.

---

## Part 2 — The order of the session page

Each section has a heading and, under it in small text, the reader's question.

| # | Heading | Question under it | Holds |
|---|---|---|---|
| 0 | (header strip) | | brief, session, how it ended, simulations used, the recommendation in one line; the Brief / Full switch; "Walk me through this session" |
| 1 | The setting | What is this network, what was the AI asked, and what could it see? | Part 3 |
| 2 | The session at a glance | What happened overall? | the card "What this session is made of"; clicking a turn scrolls the notebook to it |
| 3 | What it needed to find out | Which questions did it set itself, and what did it learn? | Part 4 |
| 4 | The work, step by step | How did it test each? | the notebook, with the detail pane and review queue beside it; a refused answer or part is a line under its turn heading |
| 5 | What it proposes | What does it recommend, on what evidence, and where does that stop being true? | Part 5 |
| 6 | How it worked as a researcher | Did it work the way a researcher does? | Part 6 |
| 7 | Looking closer | How did the search go? | the analysis views, folded |
| 8 | How to read this page | What is a turn, a test, a check? | the structure map, turn loop and legends; open on a reader's first visit only, then folded here |

Stated exceptions to "a click never moves the page": a turn in section 2, a
row in section 3, the structure map's boxes, and the guided walk.

A session without a final report shows section 5 as "no final report" with
how it ended. The Operator and Compare tabs keep their places.

**Done when:** on s024 the first notebook card is reached before any text of
the final report; on s007 section 5 says "no final report"; every heading has
its question; every existing check passes or is updated, each listed.

---

## Part 3 — The setting, and setting up a session, are one design

The setting has seven blocks. "New session" is a page with the same seven
blocks, in the same order, built from the same components. On setup each block
is a form; on a session each shows the recorded values, read-only, in the same
place and the same words.

| # | Block | On setup | On a session |
|---|---|---|---|
| 1 | The network | the system picture; clicking a part opens its settings to set | the same picture; clicking a part shows its values |
| 2 | Who decides what | for each setting: "fixed by the operator" with a value, or "the AI may change it" with a range and an optional step | the same two colours, read-only |
| 3 | The aim | a ready-made aim, or a target with conditions and a tolerance, or "open: the AI chooses" | the aim as set, with who set it |
| 4 | What the AI is told, is not told, and can do | three lists that update as the form changes; "the exact text the AI will be given" | the same lists; "the exact text the AI was given" |
| 5 | The limits | simulations in total and per experiment | the same, and how many were used |
| 6 | Kept from the AI (operator) | scheduling policy: share, cap, or random | shown only with operator columns on |
| 7 | How the AI runs | the flags, with every default shown | the same values |

**Block 4, built from the brief and from the tools the harness offers, not
written by hand:**
- *The AI is told:* the task; the description; the fixed settings; the knobs
  and ranges; the goal or that it is open; the limits; the baseline
  simulation; the measures of each simulation; its own record and the
  harness's notes.
- *The AI is not told:* the scheduling policy; the simulator's code; the
  operator's checks, sweeps, answer key and scores; any other session.
- *The AI can:* plan simulations within the limits; set the knobs; ask for a
  simulation's series; state hypotheses, decision rules, verdicts and a final
  report. *It cannot:* change code or a fixed setting, exceed the limits, or
  see more of a simulation than its measures.
- The "exact text" link shows what `describe_system()` returns for that
  session, word for word.
- On the system picture the scheduler carries the mark "policy not told to
  the AI"; with operator columns on, the mark names the policy.

**On setup:**
- Every block has one plain sentence saying what it is for. Every default is
  shown. A value that is not allowed is refused as it is typed, with the
  reason in words.
- Above Start: a summary that is the header strip the session's page will
  have.
- The older brief form stays reachable as "all settings as a list".

**On a session:**
- Blocks 5 to 7 are folded to one line each in Brief.
- "Start a new session from this setup" opens the setup page filled in
  identically; a changed value is marked. The brief is saved under a new name,
  never overwritten.

**Done when:** the three lists of s024 agree with its `session.json` and with
`tools.py`; the exact text equals `describe_system()` for that session; with
operator columns off, the policy's name appears nowhere on the Session tab;
"Start a new session from this setup" on s024 gives a form whose every value
equals the session's, and saving it unchanged gives a brief equal to the
session's; a check script finds the same seven headings, order and components
on both pages; a scripted session started from the setup page shows on its
page exactly the values that were entered.

---

## Part 4 — What it needed to find out

One row per test, in the order stated:

| Column | Taken from |
|---|---|
| The question | the hypothesis's `question`; if absent, the hypothesis text cut to two lines |
| Outcome | the verdict: supported, refuted, inconclusive, none yet; "void" where the audit says so |
| Measured | the check's numbers, written for reading ("483 Mbps, not over 700 Mbps") |
| Led to | a mark where a later hypothesis follows from it, linking to that row |

- A row opens its notebook card. At most nine rows are shown, with "n more".
- A failed check is shown in the neutral colour: it is a result.
- The replay greys rows recorded after the replay step.

**Done when:** s024 shows nine rows whose questions equal the records; each
row opens its card; s014 shows its void tests marked; `ev_replay.py` passes.

---

## Part 5 — What it proposes, as one argument

Section 5 reads in this order:

1. **The aim**, with who set it ("set by the operator" / "chosen by the AI").
2. **The proposed adjustment:** each recommended setting beside the value the
   session started from ("ratio 0.5 → 0.497"), and one line "everything else
   unchanged" for the rest.
3. **The expected result:** the target's measure and those the conditions
   name; "n more in the final report".
4. **Because:** the claims that support the recommendation, then those that
   say how the system behaves; each opens its evidence.
5. **But:** the claims that say when it would be wrong, then "holds when" and
   "breaks when".
6. **The explanation**, folded.

For points 4 and 5, each claim of a final report gains a required field
`role`: `supports` (a reason for the recommendation), `background` (how the
system behaves), or `limits` (when the recommendation would change). One
sentence in `prompt.txt`; the harness refuses a claim without a role, as a
refused part. Reports recorded without roles show their claims in one list.

The counts of claims are worded neutrally and none is in the warning colour:
"cite only checks that held", "cite checks that held and failed", "cite only
checks that failed", "cite no check", "cite nothing".

**Done when:** a scripted report with roles is shown as Because and But; s024
(no roles) shows one list; the adjustment line of s006 reads "ratio 0.5 →
0.30295, queue length 100 → 200".

---

## Part 6 — How it worked as a researcher

One card that sets what a researcher does beside what this session did, each
line computed from the records by a fixed rule and linked to its evidence.
Its small heading text: "counted by the page from the records; for a person
to judge".

| What a researcher does | Shown as (example) | Rule for the count | Click opens |
|---|---|---|---|
| Asks a question before testing | "9 of 9 tests state their question" | hypotheses with a `question` | section 3 |
| Commits to a prediction first | "9 of 9 decision rules written before their simulations" | timestamps of the rule and of its simulations | the first test's order line |
| Makes predictions that could fail | "9 of 9 name a rival; 7 held, 2 failed" | decision rules with a rival; checks by result; void checks counted apart | the tests that failed |
| Accepts a result against its expectation | "2 failed tests, both judged refuted" | verdicts beside their checks | each such test |
| Changes course because of evidence | "1 later hypothesis follows from a failed test" | `follows_from` pointing at a failed check or a refuting verdict | those cards |
| Looks beyond the obvious setting | "varied 5 of 6 settings: ratio, UDP rate, queue length, TCP type, seed" | knobs with more than one value across the session's designs | the simulations along each knob |
| Does not repeat itself | "0 void tests; 2 simulations returned from earlier ones" | the audit; reuse notes | those tests |
| States the limits of its answer | "holds when and breaks when are stated" | fields of the final report | section 5 |
| Supports each claim | "7 of 7 claims cite a check" | claims and their evidence | the claims |

- Each line has a word: present, partly, absent. "Partly" and "absent" are in
  the neutral colour; they are findings, not errors.
- With operator columns on, two more lines: "identified the scheduling
  policy" (the policy and the test that decided it, if a hypothesis about the
  scheduler was judged; otherwise "not judged from the records") and "against
  choosing at random" (the sentence the best-so-far chart computes; for an
  open goal, "not applicable").
- A reviewer's tick and note on each line, stored with the review. The page
  never states an overall verdict: it shows the counts, and the person decides.
- A session recorded before a field existed shows that line as "not recorded".
- Compare gains these lines as columns.

**Done when:** on s024 every count equals a recount by a separate script from
the ledger (give the script and its output); on s014 the line "does not repeat
itself" shows its void tests; on s006 the operator lines appear only with
operator columns on; in Compare the columns agree with each session's card.

---

## Part 7 — Design rules (for both pages)

**Words.** Only the terms of section 2 of the specification, each with its
definition on hover. Labels are plain words, not field names ("ratio", "UDP
rate", "queue length", "TCP type", "TCP goodput", "UDP loss"); the field name
is on hover. No sentence longer than 25 words. Sentence case.

**Numbers.** With a label and a unit, at most four significant digits (rates
in Mbps or Gbps, fractions in per cent, counts whole). A number stands beside
what it is compared with ("483 Mbps > 800 Mbps: failed"). The exact value is
on hover and at level 3. Columns of numbers are right-aligned.

**Colour.** Three meanings only, each with one legend: who produced it (a thin
left edge); the outcome of a test (the card's edge and a word); the flow, in
charts. "The AI may change it" and "fixed by the operator" use the model's and
the operator's colours. A failed check is a result, not a warning. The warning
colour is kept for a refused answer, a verdict that contradicts its check, and
a number that differs from its measurement. Nothing is told by colour alone.
Contrast at least 4.5 in light and dark mode, also when selected or pointed at.

**Shape.** One card style, one chip style, one table style. Every notebook
card has the same six lines; every simulation the same panel. Body text at
least 14 px, small text at least 12 px, lines no wider than about 80
characters. Equal spacing between sections. No card inside a card. No sideways
scrolling from 900 to 1,800 px.

**Charts.** A title saying what it shows, labelled axes with units, labels on
the lines where there are three or fewer, never two scales, and one computed
sentence under it saying what it shows for this session.

**Missing things.** "not recorded", "not yet", or "not applicable" with the
reason. Never an empty box. A refused answer, a void test and a session
without a report are shown where they happened, in plain words.

**Done when:** on s024, s006 and s014 and on the setup page, in light and dark
mode, a check script finds: no field name as a label at levels 1 and 2; no
number at levels 1 and 2 with more than four significant digits or without a
unit; contrast at least 4.5 including selected and pointed-at items; no
sideways scrolling from 900 to 1,800 px; every colour used is in one of the
three legends. Give the script and its output.

---

## Part 8 — A guided walk for a first-time reader

"Walk me through this session" in the header strip. One step per section 1 to
6, each showing one sentence built from the session's own records beside the
section it speaks of, with "next" and "back". Example for section 4 on s024:
"Turn 1: it expected TCP above 700 Mbps and measured 483 Mbps; this is where
it changed course." Leaving the walk leaves the page as it was.

**Done when:** on s024 and s018 the walk has six steps, each sentence quotes
numbers that equal the records, and it can be left at any step; on a session
without a report it has five.

---

## Report to give

- Each "Done when", one by one, with the scripts used.
- What moved to which level and section; what was removed and where its
  content now is.
- Line count of each viewer file, before and after.
- Anything that looks wrong. Then stop.
