# Settings whose safe range we are not sure of (for Jakob, 2026-12-11)

We are adding a mode in which the AI researcher may change some of the settings an RDMA brief fixes, if it gives a
reason. In the first version it may change only settings whose safe range we are sure of. The settings below stay
fixed until we have better ranges. For each one: what it is, the value in our brief (long-cable-compare-3), what the
program accepts today, and our estimate of a range where the results still describe a realistic network.

Could you correct the estimates, or say "keep it fixed" where no range makes sense? The last row is a setting we open
anyway; it has a figure we would also like you to check.

| setting | what it is | brief | program accepts | our estimate | what we are unsure of |
|---|---|---|---|---|---|
| hostGbps | speed of each server's cable to its leaf (Gb/s) | 25 | 1–800 | 10, 25, 40, 50, 100, 200, 400 | the run time grows with the speed |
| fabricGbps | speed of each leaf-spine cable (Gb/s) | 25 | 1–800 | 10, 25, 40, 50, 100, 200, 400 | as hostGbps |
| sameSiteKm | length of a leaf-spine cable within one site (km) | 1 | 0.001–20000 | 0.001–10, below the cable between sites | the upper end |
| flowSizeMb | size of each flow (MB) | 2000 | 0.001–3999 | 1–3999 | below about 10 MB a flow ends inside the measured time, and the measure changes meaning |
| shortSlackUs | slack of adaptive_short routing (µs) | 100 | 0–1000000 | 0–5000 | |
| rtoUs | retransmission timeout (µs) | 2000 | 1–1000000 | 100–100000 | |
| nackIntervalUs | least time between two NACKs of one flow (µs) | 500 | 1–1000000 | 10–10000 | |
| senderTimerMs | sender's timer of the loss recovery we added for long links (ms) | 67.1 | 0.001–100000 | 1–1000 | |
| lossThresholdMs | time after which a gap counts as a loss (ms) | 20 | 0.001–100000 | 0.1–1000 | |
| lossThresholdEcmpMs | the same with ECMP routing (ms) | 0.001 | 0–100000 | 0–1000 | |
| repeatMs | least time between two repeats of a loss notice (ms) | 20 | 0.001–100000 | 0.1–1000 | |
| mtu | payload bytes of a data packet | 1000 | 256–9000 | 256–4096 | RoCE's largest MTU is 4096; does 1000 against 1024 matter to the program? |
| bufferMb | buffer of each switch (MB) | 6 | 1–4000 | 1–64 | should deep-buffer switches (GBs) be allowed at all? |
| headroomCapKb | the most headroom per port with per_cable_capped (KB) | 1024 | 1–2000000 | 64 to the buffer | |
| headroomFixedKb | headroom per port with fixed (KB) | 512 | 1–2000000 | 64 to the buffer | |
| pfcShift | PFC's dynamic threshold, as 2^-shift of the free buffer | 3 | 0–10 | 0–8 | |
| rateAiMbps | DCQCN additive increase (Mb/s) | 5 | 0.001–100000 | 1–1000 | |
| rateHaiMbps | DCQCN hyper increase (Mb/s) | 50 | 0.001–100000 | 1–5000 | |
| rpTimerUs | DCQCN rate-increase timer (µs) | 1500 | 1–10000000 | 10–10000 | |
| alphaResumeUs | DCQCN alpha update interval (µs) | 55 | 1–10000000 | 1–1000 | |
| rateDecreaseUs | DCQCN least time between two rate cuts (µs) | 4 | 1–10000000 | 1–1000 | |
| fastRecoveryTimes | DCQCN fast-recovery rounds | 5 | 0–100 | 1–20 | |
| miThresh | HPCC multiplicative-increase threshold | 5 | 0–100 | 0–20 | |
| reorderPkts (opened) | packets a receiving card can hold out of order | 262144 | 0–1000000 | 0–262144 | the page warns above 8,192 packets as "more than a card is likely to hold": a placeholder; what does a real card hold? |

Also kept fixed, by our own choice rather than for want of a range: trafficScope (which pairs send), because it decides
whose flows the brief measures; and the network's shape (spines, leaves, sites, cable list, server cables, fibre
delay, servers per leaf).
