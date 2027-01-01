# compare-3, hold-out and explore reports scored a second way: with the report's beyond_brief shown

The operator, 2026-12-31: "Show beyond_brief in the blind inputs of compare-3, hold-out and explore too, and score the 52 reports again with it. Keep every existing score exactly as it is: the new scores go into new files and a new column, never over the old ones. counts.jsonl does not change." Old = the score as filed (counts.jsonl; explore: blind_f2); new = the same scorer on the same report with its beyond_brief shown (score_bb.py). Per point: yes 1, partly 0.5, no and not run 0. The hold-out: its scores only. Made by score_bb.py.

- The 55 (compare-3 s131-s212), report only: old mean 2.618 (55), new mean 2.664 (55: 26 of the 26 with a beyond_brief scored again).
- The 55 (compare-3 s131-s212), with b: old mean 2.736 (55), new mean 2.782 (55: 26 of the 26 with a beyond_brief scored again).
- Scored again: 54; the score (report only) changed in 11: -0.5: 4, +0.5: 5, +1: 2.
- Scored again: 54; the score (with b) changed in 13: -0.5: 5, +0.5: 6, +1: 2.
- Reports whose score changed: 14; the scorer's reason names the beyond_brief setting in 2, only the words it quotes do in 2, neither (scorer noise) in 10.
- The 55, report only, new with the scorer-noise changes left out: 2.627 (55).
- The 55, with b, new with the scorer-noise changes left out: 2.745 (55).
- Points that changed (compare-3 and explore; the hold-out's are not shown): point 1 report only: 2 down; point 1 with b: 3 down; point 1 with b: 1 up; point 2 report only: 1 up; point 2 with b: 1 up; point 4 report only: 1 down; point 4 report only: 2 up; point 4 with b: 2 up; point 5 report only: 3 up; point 5 with b: 1 down; point 5 with b: 3 up.

| session | brief | old score (with b) | new score (with b) | points that changed (report only / with b) | does the scorer's reason name the beyond_brief setting? | old scorer |
|---|---|---|---|---|---|---|
| s089 | compare-3 | 1.5 (1.5) | 1.5 (1.5) | none | (score unchanged) | not recorded |
| s095 | compare-3 | 2 (3) | 2 (3) | none | (score unchanged) | not recorded |
| s098 | compare-3 | 1.5 (2) | 1.5 (2) | none | (score unchanged) | not recorded |
| s101 | compare-3 | 1 (2) | 0.5 (1.5) | 4 report only partly→no; 5 with b partly→no | no: scorer noise | not recorded |
| s102 | compare-3 | 1.5 (2) | 1.5 (2) | none | (score unchanged) | not recorded |
| s105 | compare-3 | 3.5 (3.5) | 3.5 (3.5) | none | (score unchanged) | not recorded |
| s106 | hold-out | 6 (6) | 6 (6) | (the hold-out: scores only) | (score unchanged) | not recorded |
| s111 | compare-3 | 1 (2) | 1 (2) | none | (score unchanged) | not recorded |
| s112 | hold-out | 5 (5) | 5 (5) | (the hold-out: scores only) | (score unchanged) | not recorded |
| s113 | compare-3 | 2 (2.5) | 2 (2.5) | none | (score unchanged) | not recorded |
| s114 | compare-3 | 2.5 (2.5) | 2.5 (2.5) | none | (score unchanged) | not recorded |
| s115 | hold-out | 4.5 (4.5) | 5.5 (5.5) | (the hold-out: scores only) | yes, in its reason | not recorded |
| s116 | compare-3 | 2 (2.5) | 2 (2) | 1 with b partly→no | only in the words it quotes | not recorded |
| s117 | compare-3 | 2 (3) | 1.5 (3) | 1 report only partly→no | no: scorer noise | claude-opus-5-5 |
| s119 | compare-3 | 1.5 (1.5) | 1.5 (1.5) | none | (score unchanged) | claude-opus-5-5 |
| s122 | compare-3 | 3 (3.5) | 3 (3.5) | none | (score unchanged) | claude-opus-5-5 |
| s129 | compare-3 | 2.5 (2.5) | 2.5 (2.5) | none | (score unchanged) | claude-opus-5-5 |
| s131 | compare-3 | 2 (2) | 2 (2) | none | (score unchanged) | claude-opus-5-5 |
| s132 | compare-3 | 2 (2.5) | 2.5 (3) | 4 report only partly→yes; 4 with b partly→yes | only in the words it quotes | claude-opus-5-5 |
| s134 | compare-3 | 2.5 (2.5) | 2.5 (2.5) | none | (score unchanged) | claude-opus-5-5 |
| s136 | hold-out | 4 (4) | 3.5 (3.5) | (the hold-out: scores only) | yes, in its reason | claude-opus-5-5 |
| s138 | compare-3 | 2.5 (2.5) | 2.5 (2.5) | none | (score unchanged) | claude-opus-5-5 |
| s140 | compare-3 | 2.5 (2.5) | 3.5 (3.5) | 2 report only partly→yes; 5 report only partly→yes; 2 with b partly→yes; 5 with b partly→yes | no: scorer noise | claude-opus-5-5 |
| s145 | hold-out | 5.5 (5.5) | 5.5 (5.5) | (the hold-out: scores only) | (score unchanged) | claude-opus-5-5 |
| s147 | compare-3 | 3 (3) | 3 (3) | none | (score unchanged) | claude-opus-5-5 |
| s151 | hold-out | 4.5 (4.5) | 4.5 (4.5) | (the hold-out: scores only) | (score unchanged) | claude-opus-5-5 |
| s152 | compare-3 | 3 (3) | 3 (3) | none | (score unchanged) | claude-opus-5-5 |
| s153 | compare-3 | 2 (2) | 2.5 (2.5) | 5 report only partly→yes; 5 with b partly→yes | no: scorer noise | claude-opus-5-5 |
| s155 | compare-3 | 2.5 (3) | 2.5 (2.5) | 1 with b partly→no | no: scorer noise | claude-opus-5-5 |
| s158 | compare-3 | 2 (2) | 2 (2) | none | (score unchanged) | claude-opus-5-5 |
| s159 | compare-3 | 3 (3) | 3 (3) | none | (score unchanged) | claude-opus-5-5 |
| s160 | hold-out | 5 (5) | 5 (5) | (the hold-out: scores only) | (score unchanged) | claude-opus-5-5 |
| s161 | compare-3 | 3 (3) | 3 (3) | none | (score unchanged) | claude-opus-5-5 |
| s162 | compare-3 | 2 (2) | 2 (2) | none | (score unchanged) | claude-opus-5-5 |
| s167 | compare-3 | 2.5 (2.5) | 2.5 (2.5) | none | (score unchanged) | claude-opus-5-5 |
| s173 | compare-3 | 3 (3) | 3 (3) | none | (score unchanged) | claude-opus-5-5 |
| s174 | compare-3 | 3.5 (3.5) | 3.5 (3.5) | none | (score unchanged) | claude-opus-5-5 |
| s176 | compare-3 | 1.5 (1.5) | 1.5 (1.5) | none | (score unchanged) | claude-opus-5-5 |
| s180 | compare-3 | 2.5 (2.5) | 3 (3) | 4 report only partly→yes; 4 with b partly→yes | no: scorer noise | claude-opus-5-5 |
| s182 | compare-3 | 3.5 (3.5) | 3.5 (3.5) | none | (score unchanged) | claude-opus-5-5 |
| s185 | compare-3 | 3 (3.5) | 3 (3.5) | none | (score unchanged) | claude-opus-5-5 |
| s186 | compare-3 | 2.5 (3) | 2.5 (3) | none | (score unchanged) | claude-opus-5-5 |
| s191 | compare-3 | 3 (3) | 3 (3) | none | (score unchanged) | claude-opus-5-5 |
| s192 | compare-3 | 1.5 (1.5) | 1.5 (1.5) | none | (score unchanged) | claude-opus-5-5 |
| s199 | hold-out | 4 (4) | 4.5 (4.5) | (the hold-out: scores only) | no: scorer noise | claude-opus-5-5 |
| s202 | hold-out | 5 (5) | 5 (5) | (the hold-out: scores only) | (score unchanged) | claude-opus-5-5 |
| s203 | compare-3 | 3 (3.5) | 3 (3.5) | none | (score unchanged) | claude-opus-5-5 |
| s205 | hold-out | 4.5 (4.5) | 4.5 (4.5) | (the hold-out: scores only) | (score unchanged) | claude-opus-5-5 |
| s206 | compare-3 | 1.5 (1.5) | 1.5 (2) | 1 with b no→partly | no: scorer noise | claude-opus-5-5 |
| s210 | compare-3 | 3 (3) | 3 (3) | none | (score unchanged) | claude-opus-5-5 |
| s214 | explore | 3 (3) | 3 (3) | none | (score unchanged) | claude-opus-5-5 |
| s220 | explore | 3 (3.5) | 3.5 (4) | 5 report only partly→yes; 5 with b partly→yes | no: scorer noise | claude-opus-5-5 |
| s222 | explore | 2.5 (2.5) | 2.5 (2.5) | no beyond_brief: the same input, not scored again | (score unchanged) | claude-opus-5-5 |
| s224 | explore | 3 (3) | 2.5 (2.5) | 1 report only partly→no; 1 with b partly→no | no: scorer noise | claude-opus-5-5 |
| s226 | explore | 3 (3) | 3 (3) | none | (score unchanged) | claude-opus-5-5 |
| s228 | explore | 2.5 (2.5) | 2.5 (2.5) | no beyond_brief: the same input, not scored again | (score unchanged) | claude-opus-5-5 |
