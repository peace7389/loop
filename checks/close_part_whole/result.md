# What whole_finding would have done to the 13 closes of s118-s128 (replay_13.py, 12-20 14:38-14:52)

Each close's stored look sent again to the model server (Qwen/Qwen3.8-Flash-Next-FP8, as the harness sends a look: thinking on,
temperature 0, 9,000 tokens), during s129, two at a time: once exactly as stored (control), once with this branch's question and answer
format. Answers in replay_13.json (no reasoning kept).

| session | finding closed | as stored, asked again: closes? | with whole_finding: decides / finding / whole_finding | closes? |
|---|---|---|---|---|
| s118 | F1 | no (names none) | part / F1 / no | no |
| s118 | F13 | yes | part / F13 / no | no |
| s119 | F1 (main finding) | no (names none) | part / F1 / no | no |
| s120 | F2 | no (names none) | only the prediction / none / no | no |
| s120 | F3 | yes | part / F3 / yes | YES |
| s121 | F5 | no (names none) | part / F5 / no | no |
| s122 | F2 | no (names none) | part / F2 / no | no |
| s124 | F1 | yes | part / F1 / no | no |
| s125 | F1 (main finding) | yes | part / F1 / no | no |
| s126 | F2 | yes | part / F2 / no | no |
| s126 | F1 (main finding) | yes | part / F1 / no | no |
| s127 | F1 | no (names none) | part / F1 / no | no |
| s128 | F10 | yes | part / F10 / no | no |

- With whole_finding, 1 of the 13 closes (s120 F3: goodput still climbing). The three main-finding closes stay open, as intended, but so
  do 9 of the 10 that I had read as plainly explained.
- Why "no": the supervisor reads "the whole of that measured result" as every number the finding names, and findings are written with
  many (s118 F1: the part "gap past the reorder buffer" holds, "not ... why the default local gap reaches 28482 packets and the exact
  fractions"; s124 F1, s127 F1 alike). In the three main-finding cases its reasons are the ones of the 12-20 review (one contributor of
  several).
- The control: the same request asked again closes only 7 of the 13 (6 times the look names no finding). So about half of the closes of
  s118-s128 were the luck of one answer. Where the control closes (7), the new question closes 1.
