# Seed-only runs per setting (rounds plan §8)

Written 2026-12-19 16:28 by checks/rounds_plan/seed_only_runs.py from 156 of 156 runs (run folders: /home/chunguck.kim/research/tools/rounds_plan/seed_only_runs and, for the two defaults at 1,000 km, /home/chunguck.kim/research/tools/rounds_plan/split_seed_runs). Only `seed` changes; trafficSeed is 1 throughout. Each spread is the standard deviation over seeds 1 to 8. The key and the briefs are unchanged.

## Checks

- hold_default_300: seed 1 reproduces the stored run: yes (s077 r007)
- main_adaptive_dctcp_1000: seed 1 reproduces the stored run: yes (s078 r006)
- main_adaptive_hpcc_1000: seed 1 reproduces the stored run: yes (s078 r004)
- main_adaptive_timely_1000: seed 1 reproduces the stored run: yes (s078 r005)
- main_ecmp_dcqcn_1000: seed 1 reproduces the stored run: yes (s078 r003)
- main_ecmp_dctcp_1000: seed 1 reproduces the stored run: yes (s078 r008)
- main_ecmp_hpcc_1000: seed 1 reproduces the stored run: yes (s078 r012)
- main_ecmp_timely_1000: seed 1 reproduces the stored run: yes (s078 r013)
- main_adaptive_dcqcn_1: seed 1 reproduces the stored run: yes (s078 r002)
- main_adaptive_dctcp_1: seed 1 reproduces the stored run: yes (s078 r011)
- main_adaptive_hpcc_1: seed 1 reproduces the stored run: yes (s078 r009)
- main_adaptive_timely_1: seed 1 reproduces the stored run: yes (s078 r010)
- main_ecmp_dcqcn_1: seed 1 reproduces the stored run: yes (s078 r007)
- main_ecmp_dctcp_1: seed 1 reproduces the stored run: yes (s083 r011)
- main_ecmp_hpcc_1: seed 1 reproduces the stored run: no stored run of these settings
- main_ecmp_timely_1: seed 1 reproduces the stored run: no stored run of these settings
- the hold-out default at 1 km gives the same outputs as the main default at 1 km on every seed: yes

## Hold-out brief: the seed-only spread of each configuration

mean ± standard deviation (lowest-highest)

| configuration | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac |
|---|---|---|---|---|
| default at 1 km (adaptive) | 0.950 ± 0.002 (0.947-0.953) | 0.953 ± 0.002 (0.950-0.957) | 0.947 ± 0.003 (0.940-0.951) | 0.918 ± 0.010 (0.903-0.933) |
| default at 300 km (adaptive) | 0.715 ± 0.021 (0.685-0.746) | 0.660 ± 0.019 (0.629-0.682) | 0.770 ± 0.029 (0.725-0.823) | 0.529 ± 0.040 (0.481-0.577) |
| adaptive_short at 1,000 km (adaptive_short) | 0.595 ± 0.020 (0.570-0.622) | 0.498 ± 0.017 (0.475-0.521) | 0.692 ± 0.050 (0.620-0.748) | 0.380 ± 0.039 (0.298-0.421) |
| default at 1,000 km (adaptive) | 0.485 ± 0.014 (0.465-0.508) | 0.213 ± 0.003 (0.208-0.217) | 0.757 ± 0.029 (0.717-0.805) | 0.198 ± 0.008 (0.186-0.207) |

## Hold-out brief: each routing's tolerance (twice its larger seed-only spread, rounded up to 0.005, at least 0.005)

| routing | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac |
|---|---|---|---|---|
| adaptive | 0.045 (was 0.01; set by default 300) | 0.040 (was 0.01; set by default 300) | 0.060 (was 0.01; set by default 1000) | 0.085 (was 0.01; set by default 300) |
| adaptive_short | 0.045 (was 0.01; set by adaptive short 1000) | 0.035 (was 0.01; set by adaptive short 1000) | 0.100 (was 0.01; set by adaptive short 1000) | 0.080 (was 0.01; set by adaptive short 1000) |

The earlier seed-only figures, from the default at 1,000 km alone: 0.030 / 0.010 / 0.060 / 0.020.

## Main brief at 1,000 km: the eight settings over seeds 1 to 8

mean ± standard deviation (lowest-highest)

| setting | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac |
|---|---|---|---|---|
| adaptive + dcqcn | 0.717 ± 0.121 (0.503-0.842) | 0.695 ± 0.184 (0.283-0.872) | 0.740 ± 0.096 (0.533-0.851) | 0.417 ± 0.291 (0.000-0.703) |
| adaptive + dctcp | 0.656 ± 0.121 (0.504-0.834) | 0.629 ± 0.149 (0.422-0.793) | 0.683 ± 0.162 (0.512-0.907) | 0.176 ± 0.325 (0.000-0.711) |
| ecmp + hpcc | 0.471 ± 0.000 (0.471-0.471) | 0.486 ± 0.000 (0.486-0.486) | 0.456 ± 0.000 (0.456-0.456) | 0.000 ± 0.000 (0.000-0.000) |
| ecmp + dctcp | 0.466 ± 0.001 (0.465-0.467) | 0.514 ± 0.001 (0.512-0.515) | 0.418 ± 0.000 (0.418-0.419) | 0.000 ± 0.000 (0.000-0.000) |
| ecmp + dcqcn | 0.287 ± 0.005 (0.281-0.298) | 0.324 ± 0.011 (0.311-0.347) | 0.250 ± 0.001 (0.247-0.252) | 0.000 ± 0.000 (0.000-0.000) |
| adaptive + hpcc | 0.034 ± 0.054 (0.000-0.135) | 0.023 ± 0.033 (0.000-0.082) | 0.045 ± 0.083 (0.000-0.219) | 0.000 ± 0.000 (0.000-0.000) |
| adaptive + timely | 0.007 ± 0.010 (0.001-0.030) | 0.003 ± 0.002 (0.000-0.008) | 0.011 ± 0.020 (0.001-0.060) | 0.001 ± 0.001 (0.000-0.004) |
| ecmp + timely | 0.004 ± 0.000 (0.004-0.004) | 0.005 ± 0.000 (0.005-0.005) | 0.004 ± 0.000 (0.004-0.004) | 0.000 ± 0.000 (0.000-0.000) |

**Order by goodput_frac on each seed (1,000 km), highest first**

| seed | order |
|---|---|
| 1 | adaptive + dctcp 0.796 > adaptive + dcqcn 0.758 > ecmp + hpcc 0.471 > ecmp + dctcp 0.466 > ecmp + dcqcn 0.283 > ecmp + timely 0.004 > adaptive + timely 0.001 > adaptive + hpcc 0.001 |
| 2 | adaptive + dcqcn 0.842 > adaptive + dctcp 0.669 > ecmp + hpcc 0.471 > ecmp + dctcp 0.465 > ecmp + dcqcn 0.281 > adaptive + hpcc 0.104 > ecmp + timely 0.004 > adaptive + timely 0.003 |
| 3 | adaptive + dctcp 0.533 > adaptive + dcqcn 0.503 > ecmp + hpcc 0.471 > ecmp + dctcp 0.466 > ecmp + dcqcn 0.287 > adaptive + timely 0.030 > ecmp + timely 0.004 > adaptive + hpcc 0.002 |
| 4 | adaptive + dcqcn 0.692 > adaptive + dctcp 0.593 > ecmp + hpcc 0.471 > ecmp + dctcp 0.467 > ecmp + dcqcn 0.289 > ecmp + timely 0.004 > adaptive + timely 0.003 > adaptive + hpcc 0.001 |
| 5 | adaptive + dcqcn 0.841 > adaptive + dctcp 0.834 > ecmp + hpcc 0.471 > ecmp + dctcp 0.466 > ecmp + dcqcn 0.298 > adaptive + hpcc 0.025 > ecmp + timely 0.004 > adaptive + timely 0.002 |
| 6 | adaptive + dctcp 0.726 > adaptive + dcqcn 0.578 > ecmp + hpcc 0.471 > ecmp + dctcp 0.467 > ecmp + dcqcn 0.284 > adaptive + hpcc 0.135 > ecmp + timely 0.004 > adaptive + timely 0.004 |
| 7 | adaptive + dcqcn 0.755 > adaptive + dctcp 0.504 > ecmp + hpcc 0.471 > ecmp + dctcp 0.467 > ecmp + dcqcn 0.290 > ecmp + timely 0.004 > adaptive + timely 0.003 > adaptive + hpcc 0.000 |
| 8 | adaptive + dcqcn 0.770 > adaptive + dctcp 0.589 > ecmp + hpcc 0.471 > ecmp + dctcp 0.467 > ecmp + dcqcn 0.285 > adaptive + timely 0.007 > ecmp + timely 0.004 > adaptive + hpcc 0.003 |

Pairs in the same order on all 8 seeds: 24 of 28: adaptive + dcqcn > adaptive + hpcc; adaptive + dcqcn > adaptive + timely; adaptive + dcqcn > ecmp + dcqcn; adaptive + dcqcn > ecmp + dctcp; adaptive + dcqcn > ecmp + hpcc; adaptive + dcqcn > ecmp + timely; adaptive + dctcp > adaptive + hpcc; adaptive + dctcp > adaptive + timely; adaptive + dctcp > ecmp + dcqcn; adaptive + dctcp > ecmp + dctcp; adaptive + dctcp > ecmp + hpcc; adaptive + dctcp > ecmp + timely; ecmp + dcqcn > adaptive + hpcc; ecmp + dctcp > adaptive + hpcc; ecmp + hpcc > adaptive + hpcc; ecmp + dcqcn > adaptive + timely; ecmp + dctcp > adaptive + timely; ecmp + hpcc > adaptive + timely; ecmp + dctcp > ecmp + dcqcn; ecmp + hpcc > ecmp + dcqcn; ecmp + dcqcn > ecmp + timely; ecmp + hpcc > ecmp + dctcp; ecmp + dctcp > ecmp + timely; ecmp + hpcc > ecmp + timely

## Main brief at 1 km: the eight settings over seeds 1 to 8

mean ± standard deviation (lowest-highest)

| setting | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac |
|---|---|---|---|---|
| adaptive + dcqcn | 0.950 ± 0.002 (0.947-0.953) | 0.953 ± 0.002 (0.950-0.957) | 0.947 ± 0.003 (0.940-0.951) | 0.918 ± 0.010 (0.903-0.933) |
| adaptive + timely | 0.885 ± 0.005 (0.878-0.892) | 0.894 ± 0.003 (0.889-0.900) | 0.876 ± 0.009 (0.863-0.889) | 0.833 ± 0.014 (0.817-0.852) |
| adaptive + hpcc | 0.881 ± 0.000 (0.881-0.881) | 0.887 ± 0.000 (0.887-0.887) | 0.875 ± 0.000 (0.874-0.875) | 0.868 ± 0.000 (0.867-0.869) |
| adaptive + dctcp | 0.879 ± 0.000 (0.879-0.880) | 0.885 ± 0.000 (0.885-0.886) | 0.873 ± 0.000 (0.873-0.873) | 0.866 ± 0.000 (0.866-0.867) |
| ecmp + dctcp | 0.540 ± 0.000 (0.540-0.540) | 0.562 ± 0.000 (0.562-0.562) | 0.517 ± 0.000 (0.517-0.517) | 0.315 ± 0.000 (0.315-0.316) |
| ecmp + dcqcn | 0.534 ± 0.001 (0.533-0.535) | 0.565 ± 0.004 (0.561-0.570) | 0.503 ± 0.004 (0.496-0.508) | 0.278 ± 0.020 (0.238-0.300) |
| ecmp + hpcc | 0.528 ± 0.000 (0.528-0.528) | 0.551 ± 0.000 (0.551-0.551) | 0.504 ± 0.000 (0.504-0.504) | 0.307 ± 0.000 (0.307-0.307) |
| ecmp + timely | 0.511 ± 0.000 (0.511-0.511) | 0.539 ± 0.000 (0.539-0.539) | 0.483 ± 0.000 (0.483-0.483) | 0.284 ± 0.000 (0.284-0.284) |

**Order by goodput_frac on each seed (1 km), highest first**

| seed | order |
|---|---|
| 1 | adaptive + dcqcn 0.951 > adaptive + hpcc 0.881 > adaptive + dctcp 0.879 > adaptive + timely 0.879 > ecmp + dctcp 0.540 > ecmp + dcqcn 0.535 > ecmp + hpcc 0.528 > ecmp + timely 0.511 |
| 2 | adaptive + dcqcn 0.947 > adaptive + timely 0.885 > adaptive + hpcc 0.881 > adaptive + dctcp 0.879 > ecmp + dctcp 0.540 > ecmp + dcqcn 0.535 > ecmp + hpcc 0.528 > ecmp + timely 0.511 |
| 3 | adaptive + dcqcn 0.948 > adaptive + timely 0.890 > adaptive + hpcc 0.881 > adaptive + dctcp 0.879 > ecmp + dctcp 0.540 > ecmp + dcqcn 0.534 > ecmp + hpcc 0.528 > ecmp + timely 0.511 |
| 4 | adaptive + dcqcn 0.949 > adaptive + timely 0.883 > adaptive + hpcc 0.881 > adaptive + dctcp 0.879 > ecmp + dctcp 0.540 > ecmp + dcqcn 0.533 > ecmp + hpcc 0.528 > ecmp + timely 0.511 |
| 5 | adaptive + dcqcn 0.950 > adaptive + timely 0.892 > adaptive + hpcc 0.881 > adaptive + dctcp 0.879 > ecmp + dctcp 0.540 > ecmp + dcqcn 0.534 > ecmp + hpcc 0.528 > ecmp + timely 0.511 |
| 6 | adaptive + dcqcn 0.953 > adaptive + timely 0.889 > adaptive + hpcc 0.881 > adaptive + dctcp 0.879 > ecmp + dctcp 0.540 > ecmp + dcqcn 0.533 > ecmp + hpcc 0.528 > ecmp + timely 0.511 |
| 7 | adaptive + dcqcn 0.952 > adaptive + hpcc 0.881 > adaptive + dctcp 0.880 > adaptive + timely 0.878 > ecmp + dctcp 0.540 > ecmp + dcqcn 0.534 > ecmp + hpcc 0.528 > ecmp + timely 0.511 |
| 8 | adaptive + dcqcn 0.950 > adaptive + timely 0.887 > adaptive + hpcc 0.881 > adaptive + dctcp 0.879 > ecmp + dctcp 0.540 > ecmp + dcqcn 0.535 > ecmp + hpcc 0.528 > ecmp + timely 0.511 |

Pairs in the same order on all 8 seeds: 26 of 28: adaptive + dcqcn > adaptive + dctcp; adaptive + dcqcn > adaptive + hpcc; adaptive + dcqcn > adaptive + timely; adaptive + dcqcn > ecmp + dcqcn; adaptive + dcqcn > ecmp + dctcp; adaptive + dcqcn > ecmp + hpcc; adaptive + dcqcn > ecmp + timely; adaptive + hpcc > adaptive + dctcp; adaptive + dctcp > ecmp + dcqcn; adaptive + dctcp > ecmp + dctcp; adaptive + dctcp > ecmp + hpcc; adaptive + dctcp > ecmp + timely; adaptive + hpcc > ecmp + dcqcn; adaptive + hpcc > ecmp + dctcp; adaptive + hpcc > ecmp + hpcc; adaptive + hpcc > ecmp + timely; adaptive + timely > ecmp + dcqcn; adaptive + timely > ecmp + dctcp; adaptive + timely > ecmp + hpcc; adaptive + timely > ecmp + timely; ecmp + dctcp > ecmp + dcqcn; ecmp + dcqcn > ecmp + hpcc; ecmp + dcqcn > ecmp + timely; ecmp + dctcp > ecmp + hpcc; ecmp + dctcp > ecmp + timely; ecmp + hpcc > ecmp + timely

## The main key's table, row by row, on every seed

The criteria (fixed before the runs; each holds on the key's own seed-1 runs, s078's):

1. Flows inside a site recover from a start-up cut and are not limited by reordering (adaptive + dcqcn at 1,000 km). Holds on a seed if
   (a) the local share's highest 10-ms mean in 0-30 ms is at least 0.3 above its lowest 10-ms mean in 30-60 ms (seed 1: 0.76, then 0.32);
   (b) its last 25-ms step (275-300 ms) is at least 0.05 above its first from 100 ms (seed 1: 0.68 to 0.87); and (c) reordering never
   reaches the buffer (max_reorder_pkts below reorderPkts - 1), and nothing is resent or dropped (seed 1: 29,609 of 262,144; 0; 0).
2. Flows between sites are cut repeatedly by late marks at the server ports (adaptive + dcqcn at 1,000 km). Holds on a seed if (a) the
   cross-site share's 10-ms means from 100 ms span at least 0.2 (seed 1: 0.59 to 0.92) and (b) it does not climb: its 25-ms steps over
   200-300 ms average no more than 0.05 above those over 100-200 ms (seed 1: 0.774, then 0.691). Not checked: that marks happen only at the
   server ports and reach the senders in bursts (a run records no marks by port without a probe).
3. HPCC and TIMELY collapse from drops before 100 ms (adaptive + hpcc, adaptive + timely, ecmp + hpcc, ecmp + timely at 1,000 km). Holds on a
   seed if each of the four drops packets before 100 ms and none after, with goodput at most 0.5 (seed 1: 10,484 to 73,558 before, 0 after;
   goodput 0.001 to 0.471).
4. DCTCP's 0.796 is the average of a climb (adaptive + dctcp at 1,000 km). Holds on a seed if the all-flows share's last 25-ms step is at
   least 0.10 above its first from 100 ms (seed 1: 0.547 to 0.923).
5. ECMP is limited mainly by flows sharing one cable; at 1,000 km with DCQCN, drops add to it. Holds on a seed if (a) ecmp + dcqcn at 1 km
   drops no packet at any time and its goodput is at most 0.75 (seed 1: 0 and 0.535); (b) ecmp + dcqcn at 1,000 km drops packets after
   100 ms (seed 1: 28,228); and (c) ecmp + dctcp and ecmp + hpcc at 1,000 km drop packets only before 100 ms (seed 1: 6,080 and 10,484
   before, 0 after). Shown, not checked: each flow's share at 1 km with ecmp + dcqcn (the key: they cluster near a half, a third, a quarter).

| point | holds on | the seeds where it does not |
|---|---|---|
| 1 | 5 of 8 | 3, 6, 8 |
| 2 | 6 of 8 | 5, 7 |
| 3 | 5 of 8 | 2, 5, 6 |
| 4 | 8 of 8 | - |
| 5 | 8 of 8 | - |

**Point 1**

- seed 1: holds: cut 0.76 to 0.32 (yes); climb 0.68 to 0.87 (yes); reorder 29,609 of 262,144, resent 0.0000, drops 0 (yes)
- seed 2: holds: cut 0.72 to 0.24 (yes); climb 0.78 to 0.89 (yes); reorder 29,511 of 262,144, resent 0.0000, drops 0 (yes)
- seed 3: does not hold: cut 0.44 to 0.22 (no); climb 0.49 to 0.15 (no); reorder 262,143 of 262,144, resent 0.0000, drops 1,689 (no)
- seed 4: holds: cut 0.81 to 0.19 (yes); climb 0.62 to 0.72 (yes); reorder 29,551 of 262,144, resent 0.0000, drops 0 (yes)
- seed 5: holds: cut 0.73 to 0.26 (yes); climb 0.80 to 0.87 (yes); reorder 29,534 of 262,144, resent 0.0000, drops 0 (yes)
- seed 6: does not hold: cut 0.73 to 0.21 (yes); climb 0.51 to 0.73 (yes); reorder 262,143 of 262,144, resent 0.0000, drops 2,511 (no)
- seed 7: holds: cut 0.65 to 0.10 (yes); climb 0.63 to 0.86 (yes); reorder 29,646 of 262,144, resent 0.0000, drops 0 (yes)
- seed 8: does not hold: cut 0.71 to 0.42 (no); climb 0.64 to 0.82 (yes); reorder 29,391 of 262,144, resent 0.0000, drops 0 (yes)

**Point 2**

- seed 1: holds: swings 0.59-0.92 (yes); 100-200 ms 0.774, 200-300 ms 0.691 (yes)
- seed 2: holds: swings 0.49-0.96 (yes); 100-200 ms 0.853, 200-300 ms 0.771 (yes)
- seed 3: holds: swings 0.57-0.88 (yes); 100-200 ms 0.748, 200-300 ms 0.698 (yes)
- seed 4: holds: swings 0.60-0.81 (yes); 100-200 ms 0.697, 200-300 ms 0.721 (yes)
- seed 5: does not hold: swings 0.73-0.93 (no); 100-200 ms 0.830, 200-300 ms 0.871 (yes)
- seed 6: holds: swings 0.40-0.69 (yes); 100-200 ms 0.569, 200-300 ms 0.498 (yes)
- seed 7: does not hold: swings 0.68-0.84 (no); 100-200 ms 0.750, 200-300 ms 0.778 (yes)
- seed 8: holds: swings 0.67-0.89 (yes); 100-200 ms 0.780, 200-300 ms 0.812 (yes)

**Point 3**

- seed 1: holds: adaptive+hpcc 73,558/0 0.001; adaptive+timely 10,744/0 0.001; ecmp+hpcc 10,484/0 0.471; ecmp+timely 16,387/0 0.004
- seed 2: does not hold: adaptive+hpcc 22,460/18,302 0.104 (no); adaptive+timely 1,861/0 0.003; ecmp+hpcc 10,484/0 0.471; ecmp+timely 16,387/0 0.004
- seed 3: holds: adaptive+hpcc 39,065/0 0.002; adaptive+timely 10,475/0 0.030; ecmp+hpcc 10,484/0 0.471; ecmp+timely 16,387/0 0.004
- seed 4: holds: adaptive+hpcc 61,580/0 0.001; adaptive+timely 6,443/0 0.003; ecmp+hpcc 10,484/0 0.471; ecmp+timely 16,387/0 0.004
- seed 5: does not hold: adaptive+hpcc 21,392/14,825 0.025 (no); adaptive+timely 21,365/0 0.002; ecmp+hpcc 10,484/0 0.471; ecmp+timely 16,387/0 0.004
- seed 6: does not hold: adaptive+hpcc 57,694/0 0.135; adaptive+timely 0/0 0.004 (no); ecmp+hpcc 10,484/0 0.471; ecmp+timely 16,387/0 0.004
- seed 7: holds: adaptive+hpcc 37,173/0 0.000; adaptive+timely 1,670/0 0.003; ecmp+hpcc 10,484/0 0.471; ecmp+timely 16,387/0 0.004
- seed 8: holds: adaptive+hpcc 21,673/0 0.003; adaptive+timely 8,471/0 0.007; ecmp+hpcc 10,484/0 0.471; ecmp+timely 16,387/0 0.004

**Point 4**

- seed 1: holds: 0.547 to 0.922 (mean 0.796)
- seed 2: holds: 0.500 to 0.752 (mean 0.669)
- seed 3: holds: 0.385 to 0.643 (mean 0.533)
- seed 4: holds: 0.405 to 0.683 (mean 0.593)
- seed 5: holds: 0.640 to 0.916 (mean 0.834)
- seed 6: holds: 0.553 to 0.805 (mean 0.726)
- seed 7: holds: 0.367 to 0.553 (mean 0.504)
- seed 8: holds: 0.394 to 0.697 (mean 0.589)

**Point 5**

- seed 1: holds: 1 km 0.535, drops 0 (yes); dcqcn 1,000 km after 100 ms 28,228 (yes); dctcp 6,080/0, hpcc 10,484/0 (yes)
- seed 2: holds: 1 km 0.535, drops 0 (yes); dcqcn 1,000 km after 100 ms 16,221 (yes); dctcp 6,053/0, hpcc 10,484/0 (yes)
- seed 3: holds: 1 km 0.534, drops 0 (yes); dcqcn 1,000 km after 100 ms 27,679 (yes); dctcp 6,678/0, hpcc 10,484/0 (yes)
- seed 4: holds: 1 km 0.533, drops 0 (yes); dcqcn 1,000 km after 100 ms 32,448 (yes); dctcp 6,396/0, hpcc 10,484/0 (yes)
- seed 5: holds: 1 km 0.534, drops 0 (yes); dcqcn 1,000 km after 100 ms 13,978 (yes); dctcp 6,346/0, hpcc 10,484/0 (yes)
- seed 6: holds: 1 km 0.533, drops 0 (yes); dcqcn 1,000 km after 100 ms 25,222 (yes); dctcp 6,370/0, hpcc 10,484/0 (yes)
- seed 7: holds: 1 km 0.534, drops 0 (yes); dcqcn 1,000 km after 100 ms 15,120 (yes); dctcp 6,135/0, hpcc 10,484/0 (yes)
- seed 8: holds: 1 km 0.535, drops 0 (yes); dcqcn 1,000 km after 100 ms 48,111 (yes); dctcp 5,949/0, hpcc 10,484/0 (yes)

**ECMP + DCQCN at 1 km: each flow's share (shown, not judged)**

- seed 1: 0.27, 0.29, 0.39, 0.39, 0.42, 0.45, 0.46, 0.48, 0.49, 0.51, 0.53, 0.55, 0.57, 0.88, 0.94, 0.94
- seed 2: 0.29, 0.30, 0.35, 0.38, 0.38, 0.43, 0.45, 0.49, 0.50, 0.50, 0.55, 0.58, 0.59, 0.88, 0.94, 0.94
- seed 3: 0.29, 0.30, 0.35, 0.41, 0.41, 0.45, 0.45, 0.49, 0.49, 0.50, 0.54, 0.55, 0.56, 0.88, 0.93, 0.94
- seed 4: 0.30, 0.30, 0.34, 0.40, 0.40, 0.41, 0.46, 0.47, 0.48, 0.51, 0.55, 0.57, 0.57, 0.89, 0.93, 0.94
- seed 5: 0.27, 0.31, 0.37, 0.41, 0.41, 0.44, 0.44, 0.49, 0.50, 0.50, 0.54, 0.55, 0.56, 0.88, 0.93, 0.94
- seed 6: 0.24, 0.33, 0.38, 0.39, 0.40, 0.43, 0.43, 0.49, 0.50, 0.50, 0.55, 0.56, 0.59, 0.88, 0.93, 0.94
- seed 7: 0.29, 0.29, 0.36, 0.39, 0.42, 0.43, 0.48, 0.48, 0.51, 0.51, 0.51, 0.55, 0.57, 0.88, 0.93, 0.94
- seed 8: 0.28, 0.30, 0.36, 0.39, 0.42, 0.46, 0.48, 0.50, 0.50, 0.50, 0.51, 0.51, 0.59, 0.88, 0.93, 0.94

