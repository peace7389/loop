# long-cable-multi-flow reports scored with the operator's key (KEY_multi_flow.md, six points)

The operator, 2026-12-31 ~15:00: "Then score s215, s217 and s219 blind with it, the same way s218 was scored, and report the points and the score of each. Use it for every later session on this brief."

Exploratory, nothing here is in counts.jsonl; the blind inputs and verdicts are outside the repo (/home/chunguck.kim/research/tools/autopilot/blind_mf). Per point: yes 1, partly 0.5, no and not run 0. Made by score_mf.py.

| point | s215 (Flash-Next) report only | s215 with b | s217 (Flash-Next) report only | s217 with b | s219 (Flash-Next) report only | s219 with b | s221 (Qwen4) report only | s221 with b | s223 (Qwen4) report only | s223 with b | s225 (meta-models/Muse-Glimmer-1.5-30B) report only | s225 with b | s227 (Qwen4) report only | s227 with b | s229 (thinkingmachines/Inkling-2-Mini) report only | s229 with b | s231 (Qwen4) report only | s231 with b | s237 (Qwen4) report only | s237 with b | s239 (Qwen4) report only | s239 with b |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | partly | partly | partly | yes | partly | partly | partly | partly | partly | partly | partly | partly | partly | yes | partly | partly | partly | partly | partly | partly | partly | yes |
| 2 | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes |
| 3 | no | no | no | no | no | no | no | no | no | partly | no | no | no | no | no | no | no | no | no | no | no | partly |
| 4 | partly | partly | partly | partly | partly | partly | yes | yes | partly | partly | no | no | no | no | partly | partly | yes | yes | partly | partly | partly | partly |
| 5 | no | no | partly | partly | partly | partly | yes | yes | partly | partly | partly | partly | partly | partly | partly | partly | partly | partly | partly | partly | partly | partly |
| 6 | partly | partly | partly | partly | partly | partly | partly | partly | partly | partly | partly | partly | partly | partly | yes | yes | partly | partly | partly | yes | partly | partly |
| sum (of 6) | 2.5 | 2.5 | 3.0 | 3.5 | 3.0 | 3.0 | 4.0 | 4.0 | 3.0 | 3.5 | 2.5 | 2.5 | 2.5 | 3.0 | 3.5 | 3.5 | 3.5 | 3.5 | 3.0 | 3.5 | 3.0 | 4.0 |

Scored: s215 at 2026-12-31 16:09 (210.5 s, $0.63); s217 at 2026-12-31 16:18 (528.7 s, $1.44); s219 at 2026-12-31 16:21 (210.6 s, $0.67); s221 at 2026-12-31 17:50 (450.1 s, $1.27); s223 at 2026-12-31 19:57 (310.4 s, $0.94); s225 at 2027-01-01 04:06 (154.3 s, $0.50); s227 at 2027-01-01 22:03 (194.8 s, $0.69); s229 at 2027-01-02 03:26 (233.9 s, $0.67); s231 at 2027-01-02 06:35 (318.9 s, $0.96); s237 at 2027-01-02 16:04 (342.7 s, $1.05); s239 at 2027-01-02 19:17 (591.4 s, $1.66).
