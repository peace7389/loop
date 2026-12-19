# Split seed runs: which seed moves the outcome at 1,000 km (rounds plan §8, Split)

Written 2026-12-19 02:16 by checks/rounds_plan/split_seed_runs.py from 28 of 28 runs (run folders: /home/chunguck.kim/research/tools/rounds_plan/split_seed_runs). Each spread is the standard deviation over 8 runs: seed 1 with trafficSeed 1 (the copied run) and the 7 others. Nothing is adopted.

## main, default at 1,000 km (copied from s116 r001)

| measure | only seed changed | only trafficSeed changed | both changed |
|---|---|---|---|
| goodput_frac | 0.1210 (0.503-0.842) | 0.0531 (0.662-0.805) | 0.0865 (0.488-0.758) |
| local_frac | 0.1844 (0.283-0.872) | 0.0797 (0.600-0.801) | 0.0932 (0.516-0.828) |
| cross_site_frac | 0.0965 (0.533-0.851) | 0.0535 (0.636-0.809) | 0.1005 (0.471-0.763) |
| slowest_flow_frac | 0.2909 (0.000-0.703) | 0.0996 (0.296-0.631) | 0.2608 (0.000-0.631) |

standard deviation (lowest to highest)

**seed only**

| seed | trafficSeed | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac |
|---|---|---|---|---|---|
| 1 | 1 | 0.758 | 0.784 | 0.733 | 0.631 |
| 2 | 1 | 0.842 | 0.872 | 0.812 | 0.703 |
| 3 | 1 | 0.503 | 0.283 | 0.723 | 0.000 |
| 4 | 1 | 0.692 | 0.674 | 0.709 | 0.244 |
| 5 | 1 | 0.841 | 0.830 | 0.851 | 0.569 |
| 6 | 1 | 0.578 | 0.623 | 0.533 | 0.000 |
| 7 | 1 | 0.755 | 0.747 | 0.764 | 0.617 |
| 8 | 1 | 0.770 | 0.744 | 0.796 | 0.573 |

**trafficSeed only**

| seed | trafficSeed | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac |
|---|---|---|---|---|---|
| 1 | 1 | 0.758 | 0.784 | 0.733 | 0.631 |
| 1 | 2 | 0.686 | 0.600 | 0.714 | 0.296 |
| 1 | 3 | 0.785 | 0.786 | 0.785 | 0.517 |
| 1 | 4 | 0.714 | 0.655 | 0.733 | 0.480 |
| 1 | 5 | 0.744 | 0.673 | 0.768 | 0.534 |
| 1 | 6 | 0.662 | 0.706 | 0.636 | 0.419 |
| 1 | 7 | 0.673 | 0.616 | 0.707 | 0.445 |
| 1 | 8 | 0.805 | 0.801 | 0.809 | 0.540 |

## hold-out, default at 1,000 km (copied from s118 r001)

| measure | only seed changed | only trafficSeed changed | both changed |
|---|---|---|---|
| goodput_frac | 0.0145 (0.465-0.508) | 0.0669 (0.471-0.638) | 0.0528 (0.471-0.639) |
| local_frac | 0.0028 (0.208-0.217) | 0.0157 (0.168-0.216) | 0.0085 (0.191-0.218) |
| cross_site_frac | 0.0291 (0.717-0.805) | 0.0523 (0.658-0.813) | 0.0469 (0.681-0.834) |
| slowest_flow_frac | 0.0082 (0.186-0.207) | 0.0194 (0.146-0.207) | 0.0144 (0.170-0.216) |

standard deviation (lowest to highest)

**seed only**

| seed | trafficSeed | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac |
|---|---|---|---|---|---|
| 1 | 1 | 0.471 | 0.216 | 0.726 | 0.205 |
| 2 | 1 | 0.482 | 0.208 | 0.756 | 0.197 |
| 3 | 1 | 0.491 | 0.217 | 0.765 | 0.205 |
| 4 | 1 | 0.476 | 0.212 | 0.740 | 0.186 |
| 5 | 1 | 0.490 | 0.215 | 0.765 | 0.207 |
| 6 | 1 | 0.465 | 0.213 | 0.717 | 0.204 |
| 7 | 1 | 0.498 | 0.214 | 0.782 | 0.193 |
| 8 | 1 | 0.508 | 0.211 | 0.805 | 0.188 |

**trafficSeed only**

| seed | trafficSeed | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac |
|---|---|---|---|---|---|
| 1 | 1 | 0.471 | 0.216 | 0.726 | 0.205 |
| 1 | 2 | 0.622 | 0.168 | 0.773 | 0.146 |
| 1 | 3 | 0.585 | 0.210 | 0.810 | 0.207 |
| 1 | 4 | 0.638 | 0.208 | 0.781 | 0.196 |
| 1 | 5 | 0.628 | 0.209 | 0.768 | 0.193 |
| 1 | 6 | 0.484 | 0.194 | 0.658 | 0.181 |
| 1 | 7 | 0.579 | 0.207 | 0.802 | 0.194 |
| 1 | 8 | 0.514 | 0.215 | 0.813 | 0.196 |

## The rule of §8 applied to the seed-only spread, beside 0.01

Twice the spread with only seed changed, rounded up to a multiple of 0.005, at least 0.005 (adaptive routing, the default, at 1,000 km).

| brief | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac |
|---|---|---|---|---|
| main | 0.245 (was 0.01) | 0.370 (was 0.01) | 0.195 (was 0.01) | 0.585 (was 0.01) |
| hold-out | 0.030 (was 0.01) | 0.010 (was 0.01) | 0.060 (was 0.01) | 0.020 (was 0.01) |
