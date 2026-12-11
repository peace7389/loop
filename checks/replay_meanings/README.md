# The replay of fix 1 (2026-12-11)

The operator, 2026-12-11: "Before the picture, give the supervisor the meanings of the measures and of the probe's columns (fix 1 of the
inputs review), with its own replay." Fix 1: `loop.meanings_part(brief)` in every supervisor request (3,856 characters for s078's brief:
14 measures, the probe's 5 kinds of port and 12 columns).

- `replay_meanings.py`: s078's 51 supervisor requests sent again as recorded ("same") and with the part added ("meanings"), DeepSeek V4 Flash
  on OpenRouter, temperature 0, the recorded providers and token limits; the answer format rebuilt from the harness by the recorded answer's
  fields. Only answers are read: the supervisor's draft is neither kept nor printed.
- `analyze.py runN`: the numbers. `run1`, `run2`: two rounds (2026-12-11 20:53 and 21:00), 102 calls each, no error, every answer readable.

Result. The parts of a decision (one box of a test, one guess's defect, one field of a ruling, the number of findings; 196 per round):
- chance alone (the same request twice): 84% agree (same r1 vs same r2), 79% (meanings r1 vs meanings r2);
- with against without the meanings: 79% to 82% in the four pairings;
- how strict: boxes failed 23/26 (round 1, same/meanings) and 21/22 (round 2); guesses with a defect 13/9 and 6/7; ruling results and
  findings alike.
So the meanings change no decision beyond what a fresh answer changes by chance, in either direction. The three reviews of H12 that the
wrong "2 s" text decided (n=65, 67, 69) come out the same with and without them. Time: median 11-13 s a call in both conditions.
Also seen: the identical request at temperature 0 gives a different part of a decision about one time in five.
