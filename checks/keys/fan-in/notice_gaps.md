# Notice-free steps of one sender from each group, base run (P2, 1,000 km, full headroom, leaves share 3.85 MB), 100-600 ms

## Answer

1. Notice-free 1 ms steps in 100-600 ms [m]. Server 8 (other site): 180 of 500, longest stretch 13 ms; all of them in 15 stretches of 11-13 ms, one every 33-34 ms, and between them its notices never stop (every inner step of a block had at least 234). Server 5 (inside the site): 67 of 500, longest stretch 5 ms, stretches of 1 ms (22x), 2 ms (4x), 3 ms (9x), 5 ms (2x).
2. Where server 8's stretches fall [m]: where the spine queues into leaf 0 were under the marking threshold (100 KB at these 25 Gb/s ports [c]) 5 ms earlier for spines 0, 1 (99.4% of its notice-free steps, 0.0% of its steps with notices) and 10 ms earlier for spines 2, 3 (100.0% against 43.8%). 5 and 10 ms are the times a mark there needs to come back to it as a notice (the 1,000 km cable once or twice [c]). Not where leaf 2's uplinks are told to pause: in its notice-free steps its two long uplinks were paused 0% of the time, in its steps with notices 91.5%. The pause comes first and empties the queue: 10 ms before a notice-free step they were paused 77.3% of the time. In the cycle below, the long uplinks are paused from 318 to 337 ms; the queue at spines 0, 1 into leaf 0 drains from 30.7 MB to nothing at 334 ms and stays empty until the data sent after the pause arrives (345 ms); the notices stop 5 ms after the last mark there (339 ms) and come back 5 ms after the marking starts again (351 ms).
3. Why server 8 climbs back and server 5 cannot. The rules [c] (rdma-hw.cc 1646-1760; settings longcable.cc 2395-2400: timer 1,500 us, 5 halfway steps, target not clamped): a notice cuts the rate within 4 us and restarts a 1.5 ms timer; the rate rises only when the timer fires, so only after 1.5 ms without a notice, then every 1.5 ms. The first 5 rises each go halfway back to the target rate; only the 6th and later raise the target (+5, then +50 Mb/s each), so the target rises only after 9 ms without a notice. At a cut the target is set down to the current rate if a rise came since the last cut; when cuts follow cuts it is kept. The rate never goes above the target.
   - Server 8: inside a block no rise can happen, so its target is kept while its rate is cut to the floor: in 319-337 ms leaf 2's four senders together send 0.4 Gb/s [m], four times the 100 Mb/s floor [r]. In the quiet, the rises bring it back toward the kept target: leaf 2 sends 10.2, 49.3, 67.9, 76.9 Gb/s in its first four quiet steps [m], and server 8's data reaches server 0 at 11.7 Gb/s at 345 ms [m].
   - Server 5: its notices are thin (3.59 a ms in 300-600 ms) but never stop for more than 5 ms [m]. Each quiet of 1.5 ms or more gives it one to three halfway rises, and its next notice sets its target down to its current low rate [c]. It never has the 9 ms that would raise the target [m: at most 5 steps, under 7 ms with the steps on either side]. So its target can only fall, and its rate cannot climb: it delivers 0.096 Gb/s, the 100 Mb/s floor [m].
   - Why server 5's notices never stop for long is my reading, not measured [r]: a mark reaches it after about 0, 5, 10 or 15 ms, by which spines its packet and the answer took (spines 0, 1 are in its own site, 2, 3 across 1,000 km), so the empty times of the separate queues never line up for it. A mark reaches server 8 after 5 or 10 ms only [c: the cables], and those line up, as measured in 2.

From the stored run only (probe.csv, goodput.csv; 1 ms steps; no new run). Notices: serverN_notices (the sender's card's count). [m] unless marked.

**other site: server 8 (leaf 2) -> server 0.** Steps without a notice: 180 of 500; longest stretch 13 ms; stretches of 2 ms or more: 15 (180 ms in all); notices per ms on average 243.37; stretch lengths (ms: how many) {11: 1, 12: 13, 13: 1}

**inside the site: server 5 (leaf 1) -> server 0.** Steps without a notice: 67 of 500; longest stretch 5 ms; stretches of 2 ms or more: 15 (45 ms in all); notices per ms on average 11.65; stretch lengths (ms: how many) {1: 22, 2: 4, 3: 9, 5: 2}

**Where server 8's 180 notice-free steps fall** (against its 320 steps with notices), the state of the same step and of the step 5 and 10 ms before:

| measure | same step: free / with notices | 5 ms before | 10 ms before |
|---|---|---|---|
| leaf 2's four uplinks: share of time told to pause | 0.188 / 0.47 | 0.26 / 0.429 | 0.387 / 0.358 |
| leaf 2's uplinks to spines 0, 1 (1,000 km): paused share | 0.0 / 0.915 | 0.356 / 0.715 | 0.773 / 0.48 |
| all four spine ports into leaf 0 under the marking threshold (share of steps) | 0.172 / 0.228 | 0.583 / 0.0 | 0.578 / 0.003 |
| spines 0, 1 into leaf 0 under the threshold (share of steps) | 0.583 / 0.228 | 0.994 / 0.0 | 0.578 / 0.234 |
| spines 2, 3 into leaf 0 under the threshold (share of steps) | 0.172 / 0.903 | 0.589 / 0.669 | 1.0 / 0.438 |
| marks at the four spine ports into leaf 0 (packets a step) | 6637.289 / 4729.372 | 2077.006 / 7270.631 | 2203.4 / 7199.531 |
| marks at spines 0, 1 into leaf 0 | 2087.489 / 4409.184 | 0.006 / 5559.494 | 2203.4 / 4320.081 |
| marks at spines 2, 3 into leaf 0 | 4549.8 / 320.188 | 2077.0 / 1711.138 | 0.0 / 2879.45 |
| marks at leaf 0's port to server 0 | 104.794 / 434.244 | 0.0 / 493.191 | 0.0 / 494.253 |

In server 8's 180 notice-free steps, server 5 (inside) also had none in 52; it received 4.2 notices a step there on average.

**Each sender's data delivered at server 0** (goodput.csv, Gb/s in each 1 ms step), in its notice-free steps and in its steps with notices; and its notice-free stretches in 100-300 ms and in 300-600 ms:

- other site, server 8: delivered 5.048 Gb/s in its notice-free steps, 6.678 in its steps with notices; 100-300 ms: 71 of 200 steps free, longest 12 ms, lengths {11: 1, 12: 5}, 243.74 notices a ms; 300-600 ms: 109 of 300 steps free, longest 13 ms, lengths {12: 8, 13: 1}, 243.13 notices a ms
- inside the site, server 5: delivered 0.096 Gb/s in its notice-free steps, 0.263 in its steps with notices; 100-300 ms: 26 of 200 steps free, longest 5 ms, lengths {1: 8, 2: 2, 3: 3, 5: 1}, 23.74 notices a ms; 300-600 ms: 41 of 300 steps free, longest 5 ms, lengths {1: 14, 2: 2, 3: 6, 5: 1}, 3.59 notices a ms

**Server 8's notice-free stretches** start at (ms) [105, 138, 171, 205, 238, 272, 305, 339, 372, 406, 439, 472, 506, 539, 573]; from one start to the next (ms): [33, 33, 34, 33, 34, 33, 34, 33, 34, 33, 33, 34, 33, 34].

Between those stretches server 8's notices come in 16 unbroken blocks of 4-22 ms (the first and the last are cut by the window): leaving out each block's first and last step, its 288 steps had 234 notices at the least and 404.7 on average (0 steps under 50).

**One cycle, 317-353 ms** (the step ending at t; notice-free steps of server 8 in bold). Uplinks: leaf 2's ports towards the spines, share of the step told to pause; queues: the larger of the two spines' ports into leaf 0, KB (marking begins above 97.7, every packet is marked above 390.6); marks: packets marked there in the step; delivered: at server 0, Gb/s.

| t ms | server 8 notices | server 8 delivered | L2 to S0, S1 paused | L2 to S2, S3 paused | L2 sends to S0, S1 / S2, S3 Gb/s | S0, S1 into L0 queue | S2, S3 into L0 queue | marks S0, S1 | marks S2, S3 | server 5 notices | server 5 delivered |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 317 | 7 | 8.76 | 0.00 | 0.50 | 49.8 / 25.0 | 14,818 | 812 | 5,935 | 5,934 | 1 | 0.08 |
| 318 | 530 | 8.78 | 0.68 | 0.14 | 3.8 / 1.3 | 17,880 | 811 | 5,935 | 2,456 | 2 | 0.10 |
| 319 | 401 | 8.99 | 1.00 | 0.00 | 0.0 / 0.4 | 20,944 | 1 | 5,934 | 0 | 1 | 0.14 |
| 320 | 384 | 8.87 | 1.00 | 0.00 | 0.0 / 0.4 | 24,009 | 1 | 5,935 | 0 | 9 | 0.24 |
| 321 | 366 | 8.75 | 1.00 | 0.00 | 0.0 / 0.4 | 27,070 | 1 | 5,935 | 0 | 10 | 0.20 |
| 322 | 381 | 8.90 | 1.00 | 0.00 | 0.0 / 0.4 | 30,132 | 1 | 5,935 | 0 | 9 | 0.26 |
| 323 | 369 | 9.86 | 1.00 | 0.00 | 0.0 / 0.4 | 30,674 | 1 | 5,934 | 0 | 8 | 0.25 |
| 324 | 382 | 8.70 | 1.00 | 0.00 | 0.0 / 0.4 | 28,195 | 1 | 5,935 | 0 | 6 | 0.10 |
| 325 | 391 | 9.00 | 1.00 | 0.00 | 0.0 / 0.4 | 25,159 | 1 | 5,935 | 0 | 7 | 0.10 |
| 326 | 359 | 8.87 | 1.00 | 0.00 | 0.0 / 0.4 | 22,123 | 1 | 5,934 | 0 | 9 | 0.11 |
| 327 | 343 | 9.04 | 1.00 | 0.00 | 0.0 / 0.4 | 19,090 | 1 | 5,935 | 0 | 7 | 0.09 |
| 328 | 362 | 8.58 | 1.00 | 0.00 | 0.0 / 0.4 | 16,057 | 1 | 5,935 | 0 | 7 | 0.09 |
| 329 | 361 | 8.89 | 1.00 | 0.00 | 0.0 / 0.4 | 13,021 | 1 | 5,935 | 0 | 9 | 0.10 |
| 330 | 407 | 8.68 | 1.00 | 0.00 | 0.0 / 0.4 | 9,982 | 1 | 5,934 | 0 | 10 | 0.12 |
| 331 | 354 | 8.86 | 1.00 | 0.00 | 0.0 / 0.4 | 6,946 | 1 | 5,935 | 0 | 6 | 0.10 |
| 332 | 383 | 8.90 | 1.00 | 0.00 | 0.0 / 0.4 | 3,905 | 1 | 5,935 | 0 | 10 | 0.10 |
| 333 | 347 | 2.19 | 1.00 | 0.00 | 0.0 / 0.4 | 870 | 1 | 921 | 0 | 3 | 0.10 |
| 334 | 362 | 0.00 | 1.00 | 0.00 | 0.0 / 0.4 | 1 | 1 | 0 | 0 | 2 | 0.09 |
| 335 | 350 | 0.00 | 1.00 | 0.00 | 0.0 / 0.4 | 1 | 1 | 0 | 0 | 0 | 0.10 |
| 336 | 374 | 0.00 | 1.00 | 0.00 | 0.0 / 0.4 | 1 | 1 | 0 | 0 | 2 | 0.10 |
| 337 | 382 | 0.00 | 0.98 | 0.00 | 0.0 / 0.4 | 1 | 1 | 0 | 0 | 4 | 0.09 |
| 338 | 75 | 0.00 | 0.00 | 0.00 | 0.2 / 0.2 | 1 | 1 | 0 | 0 | 1 | 0.10 |
| **339** | 0 | 0.00 | 0.00 | 0.00 | 5.2 / 5.0 | 1 | 22 | 0 | 0 | 2 | 0.09 |
| **340** | 0 | 0.00 | 0.00 | 0.00 | 24.6 / 24.7 | 1 | 33 | 0 | 0 | 1 | 0.10 |
| **341** | 0 | 0.00 | 0.00 | 0.11 | 36.3 / 31.6 | 1 | 836 | 0 | 3,079 | 2 | 0.09 |
| **342** | 0 | 1.86 | 0.00 | 0.50 | 50.6 / 26.3 | 1 | 835 | 0 | 5,935 | 1 | 0.10 |
| **343** | 0 | 0.10 | 0.00 | 0.50 | 53.9 / 28.8 | 1 | 809 | 0 | 5,935 | 0 | 0.10 |
| **344** | 0 | 2.23 | 0.00 | 0.50 | 49.9 / 24.9 | 13 | 811 | 0 | 5,935 | 0 | 0.10 |
| **345** | 0 | 11.73 | 0.00 | 0.50 | 49.9 / 24.9 | 28 | 810 | 0 | 5,934 | 0 | 0.09 |
| **346** | 0 | 11.61 | 0.00 | 0.50 | 50.0 / 24.8 | 1,312 | 810 | 2,849 | 5,935 | 2 | 0.09 |
| **347** | 0 | 9.54 | 0.00 | 0.50 | 49.9 / 24.9 | 4,128 | 809 | 5,935 | 5,935 | 7 | 0.11 |
| **348** | 0 | 8.90 | 0.00 | 0.51 | 50.0 / 24.8 | 7,190 | 810 | 5,935 | 5,935 | 5 | 0.09 |
| **349** | 0 | 9.02 | 0.00 | 0.50 | 49.9 / 24.9 | 10,249 | 810 | 5,934 | 5,934 | 3 | 0.10 |
| **350** | 0 | 9.05 | 0.00 | 0.51 | 49.9 / 24.8 | 13,311 | 810 | 5,935 | 5,935 | 3 | 0.10 |
| 351 | 178 | 8.82 | 0.19 | 0.38 | 27.3 / 13.0 | 16,374 | 810 | 5,935 | 5,275 | 4 | 0.10 |
| 352 | 374 | 9.02 | 1.00 | 0.00 | 0.0 / 0.4 | 19,438 | 41 | 5,934 | 0 | 3 | 0.10 |
| 353 | 408 | 8.90 | 1.00 | 0.00 | 0.0 / 0.4 | 22,499 | 1 | 5,935 | 0 | 3 | 0.09 |
