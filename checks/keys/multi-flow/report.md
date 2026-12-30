# Multi-flow reference runs (2026-12-30): all numbers measured [m] from the runs' own records; the lines marked [r] are my reading

Runs: 600 ms, adaptive, dcqcn, every other setting as compare-3's reference run (sessions/s212/runs/r001), the listening probe (--probe=0.001 --probePorts=1). Cases: the cable between sites 1 km, 100 km and 1,000 km with today's headroom (per_cable_capped, 1,024 KB, bufferMb 6), and 1,000 km with the corrected headroom (per_cable, bufferMb 93.41520690917969: every port's headroom equals its need, the leaves share 3.85 MB). Traffic: 4 flows a server = in-site seeds 1 and 2 (leaf to leaf) + cross-site seeds 1 and 2 (the program's own permutation, cross_site); 2 = in-site seed 1 + cross-site seed 1; 1 = the program's own permutation, seed 1, scope any (at 1,000 km the stored run sessions/s140/runs/r013, one of 26 stored runs with exactly its settings); 12 = all_to_all (the fan-in runs P1_1km, P1_100km, P1_1000km; flows12_1000km_shared385 new). The dial (crossSiteReceivers): the 4-flow traffic with its cross-site flows re-aimed by position to the n lowest servers of leaf 0 and of leaf 2; n = 8 is the 4-flow traffic itself.

Shares: goodput over the ideal the program used (each server's link shared fairly among its flows; the fabric assumed non-blocking), from goodput.csv. Into the chosen = the flows whose receiver is a chosen server (with 8: every flow; into the others then has none, —); slowest = the lowest single flow's share.

## 1, 2, 4 and 12 flows a server, side by side

| case | flows a server | runs | 100-300 ms: all / inside a site / between sites / into the chosen / into the others / slowest | 300-600 ms: all / inside / between / chosen / others / slowest | flows below 1% of ideal (100-600) | drops after 100 ms |
|---|---|---|---|---|---|---|
| 1 km | 1 | 16 | 0.951 / 0.954 / 0.948 / 0.951 / — / 0.933 | 0.952 / 0.955 / 0.949 / 0.952 / — / 0.935 | 0 | 0 |
| 1 km | 2 | 32 | 0.947 / 0.948 / 0.945 / 0.947 / — / 0.886 | 0.941 / 0.941 / 0.940 / 0.941 / — / 0.880 | 0 | 0 |
| 1 km | 4 | 64 | 0.932 / 0.933 / 0.931 / 0.932 / — / 0.835 | 0.947 / 0.946 / 0.948 / 0.947 / — / 0.903 | 0 | 0 |
| 1 km | 12 | 192 | 0.929 / 0.913 / 0.938 / 0.929 / — / 0.556 | 0.940 / 0.937 / 0.942 / 0.940 / — / 0.793 | 0 | 0 |
| 100 km | 1 | 16 | 0.866 / 0.877 / 0.856 / 0.866 / — / 0.798 | 0.862 / 0.876 / 0.848 / 0.862 / — / 0.819 | 0 | 0 |
| 100 km | 2 | 32 | 0.826 / 0.796 / 0.855 / 0.826 / — / 0.644 | 0.786 / 0.747 / 0.826 / 0.786 / — / 0.608 | 0 | 0 |
| 100 km | 4 | 64 | 0.818 / 0.687 / 0.948 / 0.818 / — / 0.396 | 0.742 / 0.642 / 0.842 / 0.742 / — / 0.428 | 0 | 0 |
| 100 km | 12 | 192 | 0.792 / 0.627 / 0.875 / 0.792 / — / 0.037 | 0.772 / 0.632 / 0.842 / 0.772 / — / 0.516 | 0 | 0 |
| 1,000 km | 1 | 16 | 0.758 / 0.784 / 0.733 / 0.758 / — / 0.631 | 0.814 / 0.871 / 0.757 / 0.814 / — / 0.682 | 0 | 0 |
| 1,000 km | 2 | 32 | 0.238 / 0.253 / 0.222 / 0.238 / — / 0.000 | 0.362 / 0.476 / 0.249 / 0.362 / — / 0.000 | 19 | 0 |
| 1,000 km | 4 | 64 | 0.008 / 0.012 / 0.004 / 0.008 / — / 0.000 | 0.019 / 0.036 / 0.002 / 0.019 / — / 0.000 | 49 | 33311 |
| 1,000 km | 12 | 192 | 0.030 / 0.056 / 0.016 / 0.030 / — / 0.001 | 0.040 / 0.077 / 0.021 / 0.040 / — / 0.001 | 102 | 265016 |
| 1,000 km, corrected headroom | 1 | 16 | 0.758 / 0.784 / 0.733 / 0.758 / — / 0.631 | 0.814 / 0.871 / 0.757 / 0.814 / — / 0.682 | 0 | 0 |
| 1,000 km, corrected headroom | 2 | 32 | 0.718 / 0.561 / 0.876 / 0.718 / — / 0.233 | 0.778 / 0.631 / 0.924 / 0.778 / — / 0.387 | 0 | 0 |
| 1,000 km, corrected headroom | 4 | 64 | 0.562 / 0.132 / 0.992 / 0.562 / — / 0.046 | 0.747 / 0.383 / 1.110 / 0.747 / — / 0.152 | 0 | 0 |
| 1,000 km, corrected headroom | 12 | 192 | 0.551 / 0.192 / 0.731 / 0.551 / — / 0.081 | 0.545 / 0.156 / 0.740 / 0.545 / — / 0.093 | 0 | 0 |

## The dial (crossSiteReceivers), 4 flows a server

| case | chosen servers a site | runs | 100-300 ms: all / inside a site / between sites / into the chosen / into the others / slowest | 300-600 ms: all / inside / between / chosen / others / slowest | flows below 1% of ideal (100-600) | drops after 100 ms |
|---|---|---|---|---|---|---|
| 1 km | 8 (all) | 64 | 0.932 / 0.933 / 0.931 / 0.932 / — / 0.835 | 0.947 / 0.946 / 0.948 / 0.947 / — / 0.903 | 0 | 0 |
| 1 km | 4 (h0, h1, h2, h3, h8, h9, h10, h11) | 64 | 0.943 / 0.930 / 0.961 / 0.917 / 0.981 / 0.628 | 0.947 / 0.951 / 0.941 / 0.922 / 0.983 / 0.782 | 0 | 0 |
| 1 km | 2 (h0, h1, h8, h9) | 64 | 0.944 / 0.943 / 0.948 / 0.933 / 0.948 / 0.534 | 0.947 / 0.952 / 0.929 / 0.930 / 0.953 / 0.757 | 0 | 0 |
| 1 km | 1 (h0, h8) | 64 | 0.941 / 0.941 / 0.938 / 0.937 / 0.941 / 0.618 | 0.952 / 0.953 / 0.940 / 0.938 / 0.954 / 0.738 | 0 | 0 |
| 1,000 km | 8 (all) | 64 | 0.008 / 0.012 / 0.004 / 0.008 / — / 0.000 | 0.019 / 0.036 / 0.002 / 0.019 / — / 0.000 | 49 | 33311 |
| 1,000 km | 4 (h0, h1, h2, h3, h8, h9, h10, h11) | 64 | 0.030 / 0.047 / 0.004 / 0.010 / 0.061 / 0.000 | 0.004 / 0.006 / 0.002 / 0.002 / 0.008 / 0.001 | 47 | 69179 |
| 1,000 km | 2 (h0, h1, h8, h9) | 64 | 0.002 / 0.002 / 0.002 / 0.002 / 0.002 / 0.000 | 0.001 / 0.001 / 0.002 / 0.002 / 0.001 / 0.000 | 63 | 640949 |
| 1,000 km | 1 (h0, h8) | 64 | 0.004 / 0.005 / 0.002 / 0.002 / 0.004 / 0.000 | 0.001 / 0.000 / 0.004 / 0.004 / 0.000 / 0.000 | 64 | 578913 |
| 1,000 km, corrected headroom | 8 (all) | 64 | 0.562 / 0.132 / 0.992 / 0.562 / — / 0.046 | 0.747 / 0.383 / 1.110 / 0.747 / — / 0.152 | 0 | 0 |
| 1,000 km, corrected headroom | 4 (h0, h1, h2, h3, h8, h9, h10, h11) | 64 | 0.650 / 0.601 / 0.725 / 0.681 / 0.603 / 0.125 | 0.764 / 0.731 / 0.813 / 0.702 / 0.857 / 0.261 | 0 | 0 |
| 1,000 km, corrected headroom | 2 (h0, h1, h8, h9) | 64 | 0.333 / 0.203 / 0.791 / 0.653 / 0.211 / 0.008 | 0.327 / 0.200 / 0.773 / 0.642 / 0.206 / 0.007 | 2 | 0 |
| 1,000 km, corrected headroom | 1 (h0, h8) | 64 | 0.240 / 0.158 / 0.839 / 0.795 / 0.154 / 0.014 | 0.293 / 0.211 / 0.898 / 0.807 / 0.213 / 0.007 | 0 | 0 |

## f: the 4-flow traffic at 1,000 km, one change each

| case | change | runs | 100-300 ms: all / inside a site / between sites / into the chosen / into the others / slowest | 300-600 ms: all / inside / between / chosen / others / slowest | flows below 1% of ideal (100-600) | drops after 100 ms |
|---|---|---|---|---|---|---|
| 1,000 km | none (adaptive, dcqcn) | 64 | 0.008 / 0.012 / 0.004 / 0.008 / — / 0.000 | 0.019 / 0.036 / 0.002 / 0.019 / — / 0.000 | 49 | 33311 |
| 1,000 km | ccMode dctcp | 64 | 0.001 / 0.001 / 0.001 / 0.001 / — / 0.000 | 0.001 / 0.001 / 0.001 / 0.001 / — / 0.000 | 64 | 0 |
| 1,000 km | ccMode hpcc | 64 | 0.001 / 0.001 / 0.002 / 0.001 / — / 0.000 | 0.001 / 0.001 / 0.001 / 0.001 / — / 0.001 | 64 | 0 |
| 1,000 km | ccMode timely | 64 | 0.002 / 0.002 / 0.001 / 0.002 / — / 0.000 | 0.001 / 0.001 / 0.001 / 0.001 / — / 0.000 | 64 | 322297 |
| 1,000 km | routing ecmp | 64 | 0.219 / 0.172 / 0.266 / 0.219 / — / 0.000 | 0.290 / 0.231 / 0.349 / 0.290 / — / 0.000 | 22 | 111785 |
| 1,000 km, corrected headroom | none (adaptive, dcqcn) | 64 | 0.562 / 0.132 / 0.992 / 0.562 / — / 0.046 | 0.747 / 0.383 / 1.110 / 0.747 / — / 0.152 | 0 | 0 |
| 1,000 km, corrected headroom | ccMode dctcp | 64 | 0.758 / 0.569 / 0.947 / 0.758 / — / 0.444 | 0.741 / 0.610 / 0.871 / 0.741 / — / 0.428 | 0 | 0 |
| 1,000 km, corrected headroom | ccMode hpcc | 64 | 0.960 / 0.959 / 0.962 / 0.960 / — / 0.947 | 0.961 / 0.961 / 0.961 / 0.961 / — / 0.936 | 0 | 0 |
| 1,000 km, corrected headroom | ccMode timely | 64 | 0.016 / 0.016 / 0.016 / 0.016 / — / 0.016 | 0.016 / 0.016 / 0.016 / 0.016 / — / 0.016 | 0 | 0 |
| 1,000 km, corrected headroom | routing ecmp | 64 | 0.513 / 0.454 / 0.573 / 0.513 / — / 0.124 | 0.537 / 0.489 / 0.585 / 0.537 / — / 0.030 | 0 | 0 |

## Drops, pauses, marks, queues (every run)

| run | drops: all / before 100 ms / after | drops by port where the packets arrived (km; headroom given/needed KB) | switch ports short of headroom | marked packets by kind of port, 100-600 ms | ports held by pauses (sender>receiver, whole run, ms) | longest queue KB, 100-600 ms: spine to leaf / leaf to server (port) | resent share | largest gap (local / cross) | run s / MB |
|---|---|---|---|---|---|---|---|---|---|
| flows1_1km | 0 / 0 / 0 | none | 0 | to_server 61, up_short 0, up_long 0, down_short 2180, down_long 0 | none | 172 (S2_L0) / 123 (L2_h9) | 0.0000 | 165 / 163 | 468 / 1014 |
| flows2_1km | 0 / 0 / 0 | none | 0 | to_server 3087, up_short 0, up_long 0, down_short 3860, down_long 0 | none | 220 (S2_L0) / 229 (L0_h0) | 0.0000 | 101 / 102 | 481 / 1050 |
| flows4_1km | 0 / 0 / 0 | none | 0 | to_server 8165, up_short 0, up_long 0, down_short 6121, down_long 0 | none | 196 (S2_L0) / 242 (L3_h13) | 0.0000 | 61 / 61 | 518 / 1142 |
| flows12_1km | 0 / 0 / 0 | none | 0 | to_server 26706, up_short 0, up_long 0, down_short 16947, down_long 0 | S0>L0 0.0; S3>L0 0.0; S0>L3 0.0; S2>L0 0.0; S1>L0 0.0 | 240 (S2_L0) / 227 (L0_h3) | 0.0000 | 28 / 30 | 574 / 1204 |
| flows1_100km | 0 / 0 / 0 | none | 16 | to_server 4490, up_short 0, up_long 0, down_short 2018, down_long 3036 | none | 210 (S1_L3) / 190 (L0_h2) | 0.0000 | 3065 / 200 | 523 / 960 |
| flows2_100km | 0 / 0 / 0 | none | 16 | to_server 108544, up_short 0, up_long 0, down_short 2111, down_long 14673 | S1>L3 1.3; S0>L3 1.2; S2>L0 0.9; S3>L0 0.9; S2>L1 0.4; +9 more | 714 (S1_L3) / 697 (L3_h14) | 0.0000 | 1919 / 472 | 529 / 998 |
| flows4_100km | 5104 / 5104 / 0 | S0 from L2 (100 km; 1024/4582): 2222; S1 from L2 (100 km; 1024/4582): 1980; S3 from L1 (100 km; 1024/4582): 310; S2 from L1 (100 km; 1024/4582): 291; L3 from S1 (100 km; 1024/4582): 161; L3 from S0 (100 km; 1024/4582): 140 | 16 | to_server 130244, up_short 0, up_long 0, down_short 402, down_long 979 | S0>L3 5.5; S1>L3 5.3; L2>S0 5.1; L2>S1 5.0; L0>S2 4.7; +41 more | 354 (S3_L0) / 581 (L2_h10) | 0.0001 | 86257 / 204723 | 531 / 1070 |
| flows12_100km | 14603 / 14603 / 0 | S3 from L1 (100 km; 1024/4582): 3668; S2 from L1 (100 km; 1024/4582): 3278; S1 from L3 (100 km; 1024/4582): 2211; S0 from L3 (100 km; 1024/4582): 1805; S3 from L0 (100 km; 1024/4582): 1772; S2 from L0 (100 km; 1024/4582): 1553; +2 more | 16 | to_server 128234, up_short 0, up_long 0, down_short 48272, down_long 74152 | L1>S2 13.9; L1>S3 13.9; L3>S1 12.5; L3>S0 12.4; L0>S3 12.3; +43 more | 737 (S3_L0) / 471 (L0_h0) | 0.0002 | 26910 / 54338 | 575 / 1072 |
| flows1_1000km | 0 / 0 / 0 | none | 16 | to_server 639872, up_short 0, up_long 0, down_short 81, down_long 2084 | L1>S3 5.3 | 334 (S2_L0) / 1072 (L0_h1) | 0.0000 | 29648 / 323 | — |
| flows2_1000km | 19359 / 19359 / 0 | S3 from L0 (1000 km; 1024/45781): 4592; S3 from L1 (1000 km; 1024/45781): 4511; S2 from L1 (1000 km; 1024/45781): 4042; S2 from L0 (1000 km; 1024/45781): 3877; S0 from L3 (1000 km; 1024/45781): 1233; S1 from L3 (1000 km; 1024/45781): 1067; +1 more | 16 | to_server 387, up_short 0, up_long 0, down_short 0, down_long 0 | L1>S2 17.6; L1>S3 17.5; L2>S1 15.2; S2>L0 14.9; L2>S0 14.5; +42 more | 27 (S3_L3) / 191 (L1_h5) | 0.0002 | 262143 / 262143 | 284 / 1626 |
| flows4_1000km | 125786 / 92475 / 33311 | S0 from L2 (1000 km; 1024/45781): 31766; S1 from L2 (1000 km; 1024/45781): 27372; S3 from L0 (1000 km; 1024/45781): 15250; S2 from L0 (1000 km; 1024/45781): 12707; S3 from L1 (1000 km; 1024/45781): 11068; S0 from L3 (1000 km; 1024/45781): 10242; +2 more | 16 | to_server 416007, up_short 23249, up_long 11539, down_short 258579, down_long 362569 | L2>S1 77.8; L2>S0 76.6; L3>S1 68.4; L3>S0 66.9; L0>S2 59.8; +43 more | 2923 (S1_L0) / 2285 (L3_h13) | 0.0010 | 114282 / 262143 | 192 / 2540 |
| flows12_1000km | 372354 / 107338 / 265016 | S2 from L1 (1000 km; 1024/45781): 97845; S3 from L1 (1000 km; 1024/45781): 95820; S2 from L0 (1000 km; 1024/45781): 60938; S3 from L0 (1000 km; 1024/45781): 57501; S0 from L3 (1000 km; 1024/45781): 18834; S0 from L2 (1000 km; 1024/45781): 14155; +6 more | 16 | to_server 1529592, up_short 94843, up_long 57124, down_short 974575, down_long 946377 | L1>S2 140.3; L0>S2 136.5; L1>S3 135.6; L0>S3 133.6; L3>S0 122.1; +43 more | 3251 (S3_L2) / 3512 (L3_h12) | 0.0014 | 41296 / 201253 | 320 / 3594 |
| flows1_1000km_shared385 | 0 / 0 / 0 | none | 0 | to_server 639872, up_short 0, up_long 0, down_short 81, down_long 2084 | L1>S3 5.3 | 334 (S2_L0) / 1072 (L0_h1) | 0.0000 | 29648 / 323 | 506 / 1072 |
| flows2_1000km_shared385 | 0 / 0 / 0 | none | 0 | to_server 36412, up_short 0, up_long 0, down_short 60, down_long 807 | L2>S1 20.2; L2>S0 20.0; L1>S2 16.6; L1>S3 16.4; L3>S0 15.2; +43 more | 351 (S1_L2) / 745 (L2_h10) | 0.0000 | 14510 / 252 | 505 / 1154 |
| flows4_1000km_shared385 | 0 / 0 / 0 | none | 0 | to_server 440519, up_short 12619, up_long 9700, down_short 239778, down_long 175105 | L2>S0 87.3; L3>S0 86.4; L3>S1 71.6; L2>S1 69.5; L2>S3 50.3; +43 more | 13517 (S1_L0) / 3480 (L0_h0) | 0.0000 | 6995 / 10916 | 492 / 1224 |
| flows12_1000km_shared385 | 0 / 0 / 0 | none | 0 | to_server 1131287, up_short 98486, up_long 73253, down_short 1339193, down_long 1529874 | L0>S3 153.3; L1>S3 138.9; L1>S2 137.6; L2>S0 137.2; L0>S2 135.5; +43 more | 9982 (S2_L2) / 2817 (L0_h0) | 0.0000 | 3532 / 6313 | 434 / 1038 |
| dial4_1km | 0 / 0 / 0 | none | 0 | to_server 5746, up_short 0, up_long 0, down_short 3614, down_long 0 | none | 210 (S0_L2) / 182 (L0_h1) | 0.0000 | 36 / 71 | 475 / 1066 |
| dial2_1km | 0 / 0 / 0 | none | 0 | to_server 7351, up_short 0, up_long 0, down_short 2023, down_long 0 | none | 175 (S3_L2) / 226 (L2_h8) | 0.0000 | 93 / 29 | 507 / 1122 |
| dial1_1km | 0 / 0 / 0 | none | 0 | to_server 8321, up_short 0, up_long 0, down_short 0, down_long 0 | S3>L2 1.0; S1>L2 1.0; S2>L2 0.8; S0>L2 0.8 | 86 (S1_L0) / 165 (L0_h0) | 0.0000 | 48 / 5 | 551 / 1166 |
| dial4_1000km | 310826 / 241647 / 69179 | S2 from L1 (1000 km; 1024/45781): 58275; S3 from L1 (1000 km; 1024/45781): 54841; S2 from L0 (1000 km; 1024/45781): 48949; S3 from L0 (1000 km; 1024/45781): 48862; S1 from L3 (1000 km; 1024/45781): 33152; S0 from L3 (1000 km; 1024/45781): 28306; +2 more | 16 | to_server 454428, up_short 4236, up_long 8501, down_short 485269, down_long 361013 | L1>S2 117.8; L1>S3 117.2; L0>S2 115.1; L0>S3 111.5; S1>L2 67.5; +35 more | 2891 (S2_L2) / 1561 (L2_h9) | 0.0021 | 262143 / 262142 | 216 / 2808 |
| dial2_1000km | 1358854 / 717905 / 640949 | S2 from L0 (1000 km; 1024/45781): 195509; S3 from L0 (1000 km; 1024/45781): 191986; S0 from L2 (1000 km; 1024/45781): 176935; S1 from L2 (1000 km; 1024/45781): 174459; S0 from L3 (1000 km; 1024/45781): 136232; S1 from L3 (1000 km; 1024/45781): 135304; +6 more | 16 | to_server 1469538, up_short 9450, up_long 20335, down_short 467404, down_long 228753 | S3>L0 169.4; S2>L0 169.2; S0>L2 166.8; S1>L2 166.7; L3>S3 158.5; +35 more | 2998 (S3_L2) / 3416 (L0_h1) | 0.0017 | 250076 / 228365 | 150 / 2164 |
| dial1_1000km | 1529154 / 950241 / 578913 | S0 from L2 (1000 km; 1024/45781): 189681; S1 from L2 (1000 km; 1024/45781): 189215; S2 from L0 (1000 km; 1024/45781): 158478; S3 from L0 (1000 km; 1024/45781): 158164; S1 from L3 (1000 km; 1024/45781): 141014; S0 from L3 (1000 km; 1024/45781): 140852; +6 more | 16 | to_server 1017340, up_short 5588, up_long 2582, down_short 214237, down_long 67742 | S3>L0 144.6; S2>L0 143.9; S1>L2 143.2; S0>L2 141.8; L3>S1 139.9; +35 more | 3177 (S0_L0) / 3451 (L2_h8) | 0.0032 | 262143 / 139028 | 141 / 1864 |
| dial4_1000km_shared385 | 0 / 0 / 0 | none | 0 | to_server 209266, up_short 5214, up_long 8440, down_short 136631, down_long 78578 | L3>S1 80.7; L3>S0 80.1; L2>S1 76.7; L2>S0 75.2; L1>S2 50.7; +35 more | 18098 (S0_L0) / 2308 (L0_h3) | 0.0000 | 14861 / 4180 | 410 / 1004 |
| dial2_1000km_shared385 | 0 / 0 / 0 | none | 0 | to_server 1841211, up_short 47732, up_long 92638, down_short 1305029, down_long 636937 | L1>S3 397.9; L1>S2 397.6; L0>S3 397.6; L0>S2 397.1; L1>S1 238.8; +35 more | 49876 (S3_L2) / 7965 (L2_h9) | 0.0005 | 12398 / 12885 | 215 / 656 |
| dial1_1000km_shared385 | 0 / 0 / 0 | none | 0 | to_server 2320587, up_short 15438, up_long 68931, down_short 1422620, down_long 131394 | L1>S0 466.9; L1>S1 466.4; L2>S0 462.2; L2>S1 461.4; L3>S0 459.5; +35 more | 46751 (S1_L0) / 28704 (L0_h0) | 0.0056 | 24275 / 12733 | 161 / 592 |
| flows4_1000km_dctcp | 106702 / 106702 / 0 | S2 from L0 (1000 km; 1024/45781): 16466; S3 from L0 (1000 km; 1024/45781): 16156; S1 from L2 (1000 km; 1024/45781): 15656; S0 from L2 (1000 km; 1024/45781): 15293; S3 from L1 (1000 km; 1024/45781): 12654; S2 from L1 (1000 km; 1024/45781): 10969; +3 more | 16 | to_server 0, up_short 0, up_long 0, down_short 0, down_long 0 | L0>S2 26.0; L0>S3 26.0; h2>L0 25.9; L0>S1 23.5; L1>S3 23.1; +43 more | 2 (S0_L1) / 4 (L1_h6) | 0.2204 | 33205 / 15643 | 34 / 904 |
| flows4_1000km_hpcc | 86614 / 86614 / 0 | S3 from L1 (1000 km; 1024/45781): 18033; S2 from L1 (1000 km; 1024/45781): 13416; S0 from L2 (1000 km; 1024/45781): 12618; S1 from L2 (1000 km; 1024/45781): 11680; S1 from L3 (1000 km; 1024/45781): 9071; S3 from L0 (1000 km; 1024/45781): 7951; +2 more | 16 | to_server 0, up_short 0, up_long 0, down_short 0, down_long 0 | L1>S3 33.4; L0>S2 32.2; L0>S3 31.7; h0>L0 29.5; h2>L0 28.6; +43 more | 558 (S2_L1) / 48 (L1_h4) | 0.2352 | 62505 / 31286 | 55 / 1310 |
| flows4_1000km_timely | 441766 / 119469 / 322297 | S0 from L2 (1000 km; 1024/45781): 125057; S1 from L2 (1000 km; 1024/45781): 83395; S2 from L1 (1000 km; 1024/45781): 67498; S3 from L1 (1000 km; 1024/45781): 53268; S2 from L0 (1000 km; 1024/45781): 45845; S3 from L0 (1000 km; 1024/45781): 45070; +2 more | 16 | to_server 0, up_short 0, up_long 0, down_short 0, down_long 0 | L2>S1 161.2; L0>S2 152.7; L0>S3 151.3; L2>S0 142.8; h2>L0 135.4; +43 more | 2227 (S3_L0) / 1729 (L3_h14) | 0.0008 | 262143 / 262143 | 259 / 3510 |
| flows4_1000km_ecmp | 189308 / 77523 / 111785 | S1 from L2 (1000 km; 1024/45781): 64331; S0 from L2 (1000 km; 1024/45781): 34066; S2 from L0 (1000 km; 1024/45781): 30948; S3 from L0 (1000 km; 1024/45781): 18212; S0 from L3 (1000 km; 1024/45781): 15230; S2 from L1 (1000 km; 1024/45781): 9487; +6 more | 16 | to_server 207356, up_short 981523, up_long 696157, down_short 67405, down_long 1512073 | h1>L0 230.5; h11>L2 225.9; h9>L2 155.9; L0>S2 155.7; h2>L0 155.5; +41 more | 2870 (S0_L1) / 2171 (L1_h7) | 0.0011 | 262142 / 262142 | 290 / 1832 |
| flows4_1000km_shared385_dctcp | 0 / 0 / 0 | none | 0 | to_server 897108, up_short 241133, up_long 183815, down_short 1100531, down_long 890797 | L0>S3 96.6; L0>S2 95.8; L2>S1 87.6; L2>S0 87.4; L2>S2 86.4; +43 more | 12086 (S2_L1) / 1547 (L3_h15) | 0.0001 | 12074 / 8082 | 509 / 1160 |
| flows4_1000km_shared385_hpcc | 0 / 0 / 0 | none | 0 | to_server 0, up_short 0, up_long 0, down_short 0, down_long 0 | L1>S2 44.1; L3>S0 39.9; L3>S1 31.1; L0>S3 30.9; L0>S2 26.7; +42 more | 997 (S3_L1) / 729 (L2_h9) | 0.0000 | 11859 / 4980 | 578 / 1096 |
| flows4_1000km_shared385_timely | 0 / 0 / 0 | none | 0 | to_server 0, up_short 0, up_long 0, down_short 0, down_long 0 | L0>S2 21.9; L0>S3 21.3; L3>S0 19.5; h3>L0 19.3; h0>L0 18.9; +43 more | 1 (S0_L0) / 1 (L0_h0) | 0.0000 | 117 / 0 | 40 / 646 |
| flows4_1000km_shared385_ecmp | 0 / 0 / 0 | none | 0 | to_server 310849, up_short 700094, up_long 871871, down_short 193801, down_long 834031 | h1>L0 117.5; h6>L1 114.3; h7>L1 112.8; h9>L2 111.9; h2>L0 107.0; +40 more | 8287 (S0_L1) / 1392 (L1_h7) | 0.0000 | 0 / 0 | 399 / 1044 |

Checks [m]: all flows over 100-599.9 ms from goodput.csv against the program's goodput_frac (100-600 ms): agree within 0.002 in every run; the probe's row step in these runs: [0.001] s.

## Reading [r] (mine, from the tables above; written 2026-12-30 23:50 for these runs)

- [r] 1 flow a server drops nothing at 1,000 km even with today's headroom, and the corrected headroom gives the same numbers: its long-cable ports never fill. From 2 flows a server today's headroom drops packets at the long-cable ports (1,024 KB given against 45,781 KB needed), and the share over 300-600 ms falls to 0.362 (2 flows), 0.019 (4) and 0.040 (12).
- [r] With today's headroom at 1,000 km, dctcp and hpcc have all their drops before 100 ms and afterwards every flow is below 1% of its ideal with nearly small queues (at most 558 KB): the flows stop after their early losses and do not come back (as in the 12-11 finding of dead flows after loss).
- [r] With the corrected headroom nothing is dropped and pausing limits goodput. The dial does not act in one direction: at 4 the longest pause of a leaf-to-spine port (81 ms of the 600 ms run) is about that at 8 (87 ms) and the flows inside a site do best (0.731 against 0.383 over 300-600 ms); at 2 and 1 the longest pauses reach 398 and 467 ms and the flows inside a site fall to 0.200 and 0.211, although most of them go to servers that are not chosen (into the others 0.206 and 0.213).
- [r] At 1,000 km with the corrected headroom, hpcc keeps every flow near its ideal (0.961, slowest 0.936); timely holds every flow at 0.016 with empty queues, as in the fan-in runs: its rate falls while the delay it measures is above its THigh of 500 us [c: the default, longcable.cc does not set it], and the 1,000 km cable alone gives 10 ms there and back.
- [r] At 100 km only 4 and 12 flows a server drop, all before 100 ms, and no flow dies; goodput falls with more flows (0.862, 0.786, 0.742, 0.772 over 300-600 ms), the flows inside a site losing most.
