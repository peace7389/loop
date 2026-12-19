# Re-scoring with the runner's headless scorer (checks/rescore/)

Written 2026-12-19 16:51 by checks/rescore/rescore.py. Old = the stored verdict (s088-s116 by subagent scorers, 12-15 to 12-18; s118 and s121 by the runner's headless scorer when filed); new = the runner's headless scorer now, on the same input under a new name, in a fresh folder. Points: Y yes, p partly, n no, - not run.

## main

| session | old | new | old with b | new with b | points report only, old > new | points with b, old > new |
|---|---|---|---|---|---|---|
| s088 | 2.0 | 2.0 | 2.5 | 2.5 | p p n>p p p>n | p p p p p |
| s092 | 1.5 | 1.5 | 2.0 | 2.0 | n p Y - n | n p Y - p |
| s093 | 2.5 | 2.5 | 2.5 | 2.5 | n p Y p p | n p Y p p |
| s095 | 2.0 | 2 | 3.0 | 3 | n n Y Y n | p p Y Y n |
| s096 | 2.0 | 1.5 | 2.5 | 2.5 | n p>n Y n p | p p Y n p |
| s098 | 1.5 | 1.5 | 2.0 | 2 | n p Y n n | n p Y n p |
| s099 | 2.5 | 2.5 | 2.5 | 2.5 | n p Y p p | n p Y p p |
| s101 | 1.0 | 1.0 | 2.0 | 2.0 | n p n p n | n p p p p |
| s102 | 1.5 | 1.5 | 2.0 | 2.0 | n p Y n n | n p Y n p |
| s104 | 2.0 | 2.0 | 2.0 | 2.0 | n p Y n p | n p Y n p |
| s105 | 3.5 | 3.0 | 3.5 | 3.0 | p p Y Y>p p | p p Y Y>p p |
| s107 | 0.5 | 0.5 | 1.5 | 1.5 | p n n n n | p p n n p |
| s108 | 0.5 | 0.5 | 2.0 | 2.0 | n p n n n | p p p n p |
| s110 | 3.0 | 3.0 | 3.5 | 3.5 | p Y Y p n | p Y Y p p |
| s111 | 1.0 | 1.0 | 2.0 | 2.0 | n p n p n | n p p p p |
| s113 | 2.0 | 2.0 | 2.5 | 2.5 | p p Y n n | p p Y n p |
| s114 | 2.5 | 2.5 | 2.5 | 2.5 | p p p p p | p p p p p |
| s116 | 2.0 | 2.0 | 2.5 | 2.0 | n p Y n p | p>n p Y n p |

**main** (18 of 18 re-scored):

- report only: old mean 1.86, new mean 1.81; mean difference (new - old) -0.06; up 0, down 2, same 16
- with b: old mean 2.39, new mean 2.33; mean difference (new - old) -0.06; up 0, down 2, same 16
- points (report only): 86 the same, 4 changed; 'partly' 37 old, 37 new

## hold-out

| session | old | new | old with b | new with b | points report only, old > new | points with b, old > new |
|---|---|---|---|---|---|---|
| s091 | 5.0 | 5.0 | 5.0 | 5.0 | p p Y Y Y p p | p p Y Y Y p p |
| s094 | 4.0 | 4.0 | 4.0 | 4.0 | p p Y p p p p | p p Y p p p p |
| s100 | 5.0 | 5.0 | 5.0 | 5.0 | p p Y Y Y p p | p p Y Y Y p p |
| s103 | 5.0 | 4.5 | 5.0 | 4.5 | p Y>p Y Y Y n p | p Y>p Y Y Y n p |
| s106 | 6.0 | 6.0 | 6.0 | 6.0 | Y Y Y Y Y p p | Y Y Y Y Y p p |
| s109 | 5.5 | 4.5 | 5.5 | 4.5 | Y Y>p Y Y>p p p p | Y Y>p Y Y>p p p p |
| s112 | 5.0 | 5 | 5.0 | 5 | p p Y Y Y p p | p p Y Y Y p p |
| s115 | 4.5 | 5.0 | 4.5 | 5.0 | p p Y p Y p p>Y | p p Y p Y p p>Y |
| s118 | 4.0 | 4.0 | 4.0 | 4.0 | p p Y p p p p | p p Y p p p p |
| s121 | 4.0 | 4.0 | 4.0 | 4.0 | p p Y p p p p | p p Y p p p p |

**kept hold-outs (s091-s115)** (8 of 8 re-scored):

- report only: old mean 5.00, new mean 4.88; mean difference (new - old) -0.12; up 1, down 2, same 5
- with b: old mean 5.00, new mean 4.88; mean difference (new - old) -0.12; up 1, down 2, same 5
- points (report only): 52 the same, 4 changed; 'partly' 30 old, 32 new

**bundle hold-outs (s118, s121)** (2 of 2 re-scored):

- report only: old mean 4.00, new mean 4.00; mean difference (new - old) +0.00; up 0, down 0, same 2
- with b: old mean 4.00, new mean 4.00; mean difference (new - old) +0.00; up 0, down 0, same 2
- points (report only): 14 the same, 0 changed; 'partly' 12 old, 12 new

