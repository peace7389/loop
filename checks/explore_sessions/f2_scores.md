# F2 reports (long-cable-explore) scored with compare-3's key, beside the 55 ordinary runs

The operator, 2026-12-30 ~21:50 (A): "Score each F2 report when its session ends: compare-3's key, the same blind scorer, stored apart from all other scores, nothing in counts.jsonl. Show its points beside the mean of the 55 ordinary runs."

Exploratory, not scored for the counts: nothing here is in counts.jsonl; the blind inputs and verdicts are outside the repo (/home/chunguck.kim/research/tools/autopilot/blind_f2). The 55: the compare-3 sessions s131-s212 in counts.jsonl (read only). Per point: yes 1, partly 0.5, no and not run 0; a mean per point is the 55's average of that value. Made by score_f2.py.

| point | the 55: mean, report only | the 55: mean, with b | s214 report only | s214 with b | s216 report only | s216 with b | s218 report only | s218 with b | s220 report only | s220 with b | s222 report only | s222 with b | s224 report only | s224 with b | s226 report only | s226 with b | s228 report only | s228 with b | s230 report only | s230 with b | s232 report only | s232 with b | s236 report only | s236 with b | s240 report only | s240 with b |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 0.11 | 0.18 | partly | partly | no | no | no | no | partly | partly | partly | partly | partly | partly | no | no | no | no | no | no | no | partly | partly | partly | no | partly |
| 2 | 0.48 | 0.51 | partly | partly | partly | partly | partly | partly | yes | yes | partly | partly | partly | partly | partly | partly | partly | partly | partly | partly | partly | partly | yes | yes | partly | partly |
| 3 | 0.95 | 0.96 | partly | partly | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | no | no | yes | yes | yes | yes | yes | yes |
| 4 | 0.61 | 0.61 | yes | yes | no | no | yes | yes | no | partly | no | no | yes | yes | partly | partly | partly | partly | no | no | partly | partly | no | no | partly | partly |
| 5 | 0.46 | 0.47 | partly | partly | partly | partly | yes | yes | partly | partly | partly | partly | no | no | yes | yes | partly | partly | no | no | partly | partly | partly | partly | partly | partly |
| sum (of 5) | 2.62 (sd 0.70) | 2.74 | 3.0 | 3.0 | 2.0 | 2.0 | 3.5 | 3.5 | 3.0 | 3.5 | 2.5 | 2.5 | 3.0 | 3.0 | 3.0 | 3.0 | 2.5 | 2.5 | 0.5 | 0.5 | 2.5 | 3 | 3.0 | 3.0 | 2.5 | 3 |

Scored: s214 at 2026-12-31 00:41 (470.1 s, $1.28); s216 at 2026-12-31 05:17 (396.6 s, $1.11); s218 at 2026-12-31 10:04 (391.8 s, $1.10); s220 at 2026-12-31 14:02 (409.1 s, $1.09); s222 at 2026-12-31 17:33 (292.8 s, $0.89); s224 at 2026-12-31 20:41 (354.4 s, $1.05); s226 at 2027-01-01 03:13 (170.0 s, $0.51); s228 at 2027-01-01 21:53 (333.0 s, $1.07); s230 at 2027-01-02 01:31 (212.3 s, $0.59); s232 at 2027-01-02 06:53 (331.2 s, $0.99); s236 at 2027-01-02 12:47 (345.8 s, $1.05); s240 at 2027-01-02 19:30 (231.3 s, $0.76).
