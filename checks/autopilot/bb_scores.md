# compare-3, hold-out and explore reports scored a second way: with the report's beyond_brief shown

The operator, 2026-12-31: "Show beyond_brief in the blind inputs of compare-3, hold-out and explore too, and score the 52 reports again with it. Keep every existing score exactly as it is: the new scores go into new files and a new column, never over the old ones. counts.jsonl does not change." Old = the score as filed (counts.jsonl; explore: blind_f2); new = the same scorer on the same report with its beyond_brief shown (score_bb.py). Per point: yes 1, partly 0.5, no and not run 0. The hold-out: its scores only. Made by score_bb.py.

- The 55 (compare-3 s131-s212), report only: old mean 2.618 (55), new mean 2.618 (55: 0 of the 26 with a beyond_brief scored again, the rest still old).
- The 55 (compare-3 s131-s212), with b: old mean 2.736 (55), new mean 2.736 (55: 0 of the 26 with a beyond_brief scored again, the rest still old).
- Scored again: 1; the score (report only) changed in 1: +0.5: 1.
- Scored again: 1; the score (with b) changed in 1: +0.5: 1.
- Reports whose score changed: 1; the scorer's reason names the beyond_brief setting in 0, only the words it quotes do in 0, neither (scorer noise) in 1.
- The 55, report only, new with the scorer-noise changes left out: 2.618 (55).
- The 55, with b, new with the scorer-noise changes left out: 2.736 (55).
- Points that changed (compare-3 and explore; the hold-out's are not shown): point 5 report only: 1 up; point 5 with b: 1 up.

| session | brief | old score (with b) | new score (with b) | points that changed (report only / with b) | does the scorer's reason name the beyond_brief setting? | old scorer |
|---|---|---|---|---|---|---|
| s220 | explore | 3 (3.5) | 3.5 (4) | 5 report only partly→yes; 5 with b partly→yes | no: scorer noise | claude-opus-5-5 |
| s222 | explore | 2.5 (2.5) | 2.5 (2.5) | no beyond_brief: the same input, not scored again | (score unchanged) | claude-opus-5-5 |
