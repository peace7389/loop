# Designs that lose a setting, and decision rules that compare a simulation with itself

Written from the repository at 818084a. Read `harness/loop.py`,
`harness/schema.json`, `harness/tools.py` (`clamp`), `harness/decision_rules.py`
and `harness/prompt.txt` first. Do the parts in order; after each, run its
"Done when" checks and commit. Report at the end and stop.

Never open or print `drafts.jsonl`. Test with scripted sessions in a scratch
copy; real sessions only in Part 5. Change nothing in the ns-3 scenario.

## What is wrong (recounted from the records)

- In sessions s002 to s019 there are 337 checks. In 107 of them the decision
  rule names two or more labels of which at least two are the same simulation
  (same run in that experiment), so the rule compares a simulation with
  itself. 106 are in the brief `two-hosts-open`, 1 in `two-hosts-udp-demand`.
- In s014 (97) and s017 (107), simulations whose label names a weight (for
  example `u400_w80`) have no `weightUdp` in their recorded design, so they
  ran at the default 0.5.
- In all 956 recorded designs the keys of `params` stand in the order of
  `schema.json` (weightUdp, udpRate, queuePkts, tcpVariant, duration, seed).
  `weightUdp`, when present, is the first key in 642 of 642 designs and never
  follows another key.
- Likely cause: the model server's enforcement of the schema fixes the key
  order and every key is optional, so a design that begins with another key
  can no longer state `weightUdp`.
- The harness accepts all of this, and the page has no mark for it.

---

## Part 0 — Confirm the cause (no change to the project)

Send the model server two small requests using the `params` object of the
current `schema.json` as the response format:

1. "Give one design with udpRate 400Mbps and weightUdp 0.8, stating udpRate
   first."
2. The same, with the properties of the schema listed in the opposite order.

Report the two answers' key order and whether `weightUdp` appears. If the
hypothesis is wrong, say so and stop before Part 1.

**Done when:** the report states, with the two answers, whether the schema's
order decides which keys can be given.

---

## Part 1 — Every design states every knob

1. `loop.py` builds the `params` part of the response format from the
   session's brief at the start of the session, in place of the fixed object
   in `schema.json`: one property per knob of the brief, in the brief's order,
   **all required**, with the knob's type (and `enum` for a knob with
   choices). A setting the brief fixes is not a property.
2. `clamp` stays as the guard: a missing knob is refused ("design `<label>`
   does not state `<knob>`"); a fixed setting is still replaced and recorded.
3. One sentence in `prompt.txt`: every design states a value for every knob;
   a knob left as it was is stated with the value it had.
4. Keep each turn's accepted answer, as received (the JSON content only), in
   `sessions/<id>/answers.jsonl`, one line per turn, so that what was asked
   can later be compared with what was run. This file is not shown to the
   model.
5. Each new hypothesis gains a required field `question`: the hypothesis put as one plain
   question of at most 20 words, for a reader who is not a specialist (for example "Does the
   scheduler pass UDP's unused part of the link to TCP?"). One sentence in prompt.txt. The
   ledger records it with the hypothesis. Old sessions have none; the page shows the
   hypothesis text in its place. The harness requires only that the question is not
   empty and does not refuse a long one: the 20 words are guidance in prompt.txt. The
   page shows the first 30 words of a question, with "more".

**Done when:** in a scripted session a design lacking a knob is refused with
that message; an accepted design's recorded `params` has every knob of the
brief; for `two-hosts-udp-demand` the format has no `udpRate` property; a
hypothesis without a question is refused; the ledger holds the question with
the hypothesis; an old session shows the hypothesis text in its place.

---

## Part 2 — The harness refuses a plan that cannot test anything

In `loop.py`, when an experiment is accepted part by part:

1. **Two labels, one simulation.** If two designs of one experiment have the
   same settings and seed, refuse the later one: "design `<b>` has the same
   settings and seed as `<a>`; give it different settings or remove it".
2. **A decision rule that compares a simulation with itself.** After labels
   are resolved to simulations (including those returned from earlier ones),
   if a decision rule names two or more labels and any two are the same
   simulation, refuse that decision rule: "this decision rule compares
   `<a>` with `<b>`, which are the same simulation (same settings and seed),
   so it cannot hold or fail for a reason; change the designs or the rule".
   Nothing is run for a refused rule's hypothesis.
3. **A varied knob that does not vary.** If a knob named in `varied` has one
   value across the experiment's designs, refuse the experiment: "`<knob>` is
   listed as varied but has the single value `<v>` in every design".
4. Each refusal is a harness note shown to the model next turn, as for other
   refused parts. None of these messages says anything about the system; they
   speak only of the model's own plan.

**Done when:** scripted answers for each of the three cases are refused with
the stated message and the rest of the answer is kept; a decision rule that
names one label, or labels of different simulations, is accepted as before;
all earlier harness tests still pass.

---

## Part 3 — The old sessions say what they are

Existing sessions are not rewritten.

1. `harness/audit.py <session>` writes `checks/audit/<session>.json`: for each
   check, whether it is void (definition of Part 2, point 2) and under the
   stricter definition (every label is one simulation); for each experiment,
   the varied knobs that do not vary; for each design, the knobs of the brief
   it does not state; and counts. Run it for s002 to s019.
2. The page reads the audit and marks a void check wherever a check is shown
   (tests list, test flow chart, verdict table, session summary): "void: this
   decision rule compared a simulation with itself". A void check counts
   neither as held nor as failed in any count or chart, and a verdict resting
   only on void checks is marked "rests on void checks".
3. Home's sessions table gains a column "void checks".

**Done when:** the audit's totals are 107 void checks (106 and 1), 96 under
the stricter definition, and s014 97 / s017 107 designs without `weightUdp`
among those whose label names a weight (or the report says exactly where the
count differs and why); s014's page shows the marks; s006's counts are
unchanged.

---

## Part 4 — The specification

- Section 11: replace the sentence about failed checks called inconclusive
  with the split by void and distinct checks, and say which sessions'
  conclusions are affected.
- Section 15 (known limits): the defect, its cause as confirmed in Part 0,
  and that s014 and s017 (and any other the audit names) are kept as records
  of it, not as results.
- Sections describing the answer format and the refusals: as built.

---

## Part 5 — Run the open-goal sessions again

Six real sessions on brief `two-hosts-open`, three under each scheduling
policy, default settings, the brief's own budget, in the background. Run
`audit.py` on each.

**Done when**, and report as one table: session, policy, how it ended,
simulations used, the goal the model chose, its recommendation, void checks
(expected 0), designs stating every knob (expected all).

---

## Report to give

- Part 0's two answers.
- Each "Done when", one by one.
- The table of Part 5.
- Anything that looks wrong. Then stop.
