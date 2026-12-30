# P2 by cable length (today's capped headroom) and P2 at 1,000 km with other rate control (2026-12-30 ~22:20, the operator's NOW 1 and 2)

All numbers measured from the runs' own records (report_fanin.run). Shares: goodput over the ideal the program used, per window, from goodput.csv; inside a site = the 4 senders under leaf 1 (leaf 0's own site), between sites = the 8 under leaves 2 and 3; slowest = the lowest single flow. Drops are counted where the packet arrived; headroom given/needed from ports.csv. 600 ms simulated; the probe listens only.

## 1. P2 by cable length, today's capped headroom (everything else as the core runs)

| run | 100-300 ms: all / inside a site / between sites / slowest | 300-600 ms: all / inside / between / slowest | flows below 1% of ideal | drops: all / before 100 ms / after | drops by port where they arrived (km; headroom given/needed KB): packets | long cables' ends: headroom given / needed KB | pauses, ms held in all: the most held ports (sender>receiver) | longest queue, spines into L0, 100-600 ms (KB) | resent share | wall s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 km | 0.972 / 0.938 / 0.989 / 0.821 | 0.977 / 0.965 / 0.983 / 0.858 | 0 | 0 / 0 / 0 | none | the same as inside a site (1 km) | 0.0: none | 180 | 0.0000 | 119 |
| 5 km | 0.972 / 0.965 / 0.976 / 0.757 | 0.976 / 0.991 / 0.968 / 0.801 | 0 | 0 / 0 / 0 | none | 233 / 233 (0 of 16 ends short) | 0.0: none | 177 | 0.0000 | 119 |
| 10 km | 0.962 / 0.897 / 0.994 / 0.675 | 0.971 / 0.923 / 0.995 / 0.755 | 0 | 0 / 0 / 0 | none | 462 / 462 (0 of 16 ends short) | 0.0: none | 195 | 0.0000 | 122 |
| 20 km | 0.954 / 0.793 / 1.035 / 0.635 | 0.962 / 0.853 / 1.016 / 0.723 | 0 | 0 / 0 / 0 | none | 920 / 920 (0 of 16 ends short) | 0.0: none | 193 | 0.0000 | 127 |
| 30 km | 0.939 / 0.859 / 0.978 / 0.544 | 0.936 / 0.895 / 0.956 / 0.688 | 0 | 0 / 0 / 0 | none | 1024 / 1378 (16 of 16 ends short) | 0.0: S2>L0 0.0 | 201 | 0.0000 | 128 |
| 50 km | 0.896 / 0.790 / 0.948 / 0.451 | 0.923 / 0.835 / 0.966 / 0.563 | 0 | 0 / 0 / 0 | none | 1024 / 2293 (16 of 16 ends short) | 1.8: S3>L0 0.6; S2>L0 0.6; S0>L0 0.3; +1 more | 214 | 0.0000 | 131 |
| 100 km | 0.815 / 0.691 / 0.877 / 0.327 | 0.811 / 0.681 / 0.875 / 0.392 | 0 | 161 / 161 / 0 | S1 from L3 (100 km; 1024/4582): 88; S0 from L3 (100 km; 1024/4582): 73 | 1024 / 4582 (16 of 16 ends short) | 12.6: L3>S1 1.9; S2>L0 1.7; L3>S0 1.7; +9 more | 242 | 0.0000 | 124 |
| 200 km | 0.867 / 0.714 / 0.944 / 0.486 | 0.796 / 0.652 / 0.868 / 0.481 | 0 | 379 / 379 / 0 | S1 from L3 (200 km; 1024/9159): 236; S0 from L3 (200 km; 1024/9159): 143 | 1024 / 9159 (16 of 16 ends short) | 37.3: S3>L0 6.4; S2>L0 5.9; L3>S3 3.8; +15 more | 296 | 0.0000 | 118 |
| 300 km | 0.402 / 0.440 / 0.383 / 0.001 | 0.824 / 0.953 / 0.759 / 0.001 | 3 | 5909 / 5909 / 0 | S1 from L3 (300 km; 1024/13737): 2875; S0 from L3 (300 km; 1024/13737): 2706; S3 from L1 (300 km; 1024/13737): 176; S2 from L1 (300 km; 1024/13737): 152 | 1024 / 13737 (16 of 16 ends short) | 85.3: S3>L0 9.0; S2>L0 8.3; L2>S1 7.0; +21 more | 1593 | 0.0003 | 111 |
| 500 km | 0.191 / 0.571 / 0.001 / 0.001 | 0.417 / 1.249 / 0.001 / 0.001 | 8 | 23646 / 23646 / 0 | S1 from L3 (500 km; 1024/22892): 8622; S0 from L3 (500 km; 1024/22892): 7362; S1 from L2 (500 km; 1024/22892): 4034; S0 from L2 (500 km; 1024/22892): 3628 | 1024 / 22892 (16 of 16 ends short) | 75.2: L3>S2 6.5; L2>S1 6.5; L3>S0 6.4; +19 more | 150 | 0.0006 | 79 |
| 1000 km | 0.004 / 0.010 / 0.000 / 0.000 | 0.232 / 0.696 / 0.001 / 0.000 | 8 | 523294 / 235289 / 288005 | S0 from L2 (1000 km; 1024/45781): 132237; S1 from L2 (1000 km; 1024/45781): 132103; S0 from L3 (1000 km; 1024/45781): 129488; S1 from L3 (1000 km; 1024/45781): 129344; +2 more ports | 1024 / 45781 (16 of 16 ends short) | 923.7: L2>S1 113.9; L2>S0 113.2; L3>S1 112.9; +19 more | 2894 | 0.0004 | 53 |

**Where drops begin [m]:** none up to 50 km; the first drops at 100 km (161 packets, 0 after 100 ms), at S1 from L3 (headroom given 1024 of 4582 KB needed): 88; S0 from L3 (headroom given 1024 of 4582 KB needed): 73. Drops by length: 1 km 0, 5 km 0, 10 km 0, 20 km 0, 30 km 0, 50 km 0, 100 km 161, 200 km 379, 300 km 5909, 500 km 23646, 1000 km 523294.

**Goodput by length [m]** (all flows, 300-600 ms): 1 km 0.977, 5 km 0.976, 10 km 0.971, 20 km 0.962, 30 km 0.936, 50 km 0.923, 100 km 0.811, 200 km 0.796, 300 km 0.824, 500 km 0.417, 1000 km 0.232.
**Where it collapses:** by the rule I use here [r] (the first length at which the share of all flows over 300-600 ms is below half its 1 km value, 0.977): 500 km (0.417); the largest single fall between neighbouring lengths is from 300 to 500 km (0.824 to 0.417) [m].

## 2. P2 at 1,000 km, the corrected headroom (the leaves share 3.85 MB), one change each

| run | 100-300 ms: all / inside a site / between sites / slowest | 300-600 ms: all / inside / between / slowest | flows below 1% of ideal | drops: all / before 100 ms / after | drops by port where they arrived (km; headroom given/needed KB): packets | long cables' ends: headroom given / needed KB | pauses, ms held in all: the most held ports (sender>receiver) | longest queue, spines into L0, 100-600 ms (KB) | resent share | wall s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| base: dcqcn, adaptive | 0.517 / 0.034 / 0.759 / 0.021 | 0.518 / 0.012 / 0.771 / 0.012 | 0 | 0 / 0 / 0 | none | 45781 / 45781 (0 of 16 ends short) | 2157.6: L3>S1 351.2; L3>S0 350.9; L2>S1 350.6; +23 more | 30738 | 0.0000 | 89 |
| dctcp (earlier run) | 0.813 / 0.531 / 0.954 / 0.511 | 0.793 / 0.561 / 0.908 / 0.555 | 0 | 0 / 0 / 0 | none | 45781 / 45781 (0 of 16 ends short) | 1123.7: L3>S0 87.9; L2>S0 86.4; L3>S1 80.5; +25 more | 7265 | 0.0000 | 123 |
| ecmp (earlier run) | 0.454 / 0.590 / 0.386 / 0.154 | 0.501 / 0.655 / 0.424 / 0.079 | 0 | 0 / 0 / 0 | none | 45781 / 45781 (0 of 16 ends short) | 1582.7: L3>S0 198.0; L2>S0 191.9; L1>S2 135.3; +16 more | 22968 | 0.0000 | 92 |
| hpcc | 0.902 / 0.956 / 0.875 / 0.849 | 0.925 / 0.799 / 0.988 / 0.792 | 0 | 0 / 0 / 0 | none | 45781 / 45781 (0 of 16 ends short) | 10248.4: L1>S0 494.7; L1>S1 494.3; L2>S3 467.2; +25 more | 24032 | 0.0004 | 129 |
| timely | 0.012 / 0.012 / 0.012 / 0.012 | 0.012 / 0.012 / 0.012 / 0.012 | 0 | 0 / 0 / 0 | none | 45781 / 45781 (0 of 16 ends short) | 1013.3: L3>S3 50.0; L3>S2 48.4; L2>S3 47.6; +25 more | 1 | 0.0000 | 13 |
| dctcp with ecmp | 0.670 / 1.353 / 0.329 / 0.057 | 0.725 / 1.498 / 0.338 / 0.053 | 0 | 0 / 0 / 0 | none | 45781 / 45781 (0 of 16 ends short) | 1050.2: L2>S3 96.3; h10>L2 73.7; h11>L2 71.2; +19 more | 11361 | 0.0000 | 120 |
