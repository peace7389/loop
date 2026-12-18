# Seed runs for the "same" tolerance (rounds plan §8)

Written 2026-12-19 01:57 by checks/rounds_plan/seed_runs.py from 48 of 48 runs (run folders: /home/chunguck.kim/research/tools/rounds_plan/seed_runs). The rule (fixed before the runs): spread = the standard deviation over the 8 seeds; tolerance per brief, measure and routing = twice the larger spread among that routing's configurations, rounded up to a multiple of 0.005, at least 0.005; a routing not measured takes the brief's largest; a comparison uses the larger of its two runs' tolerances.

## Checks

- main, default at 1,000 km (copied from s116 r001): seed 1 reproduces the stored outputs: yes; all 8 seeds ran: yes
- main, default at 1 km (copied from s116 r002): seed 1 reproduces the stored outputs: yes; all 8 seeds ran: yes
- main, ECMP at 1,000 km (copied from s116 r003): seed 1 reproduces the stored outputs: yes; all 8 seeds ran: yes
- hold-out, default at 1,000 km (copied from s118 r001): seed 1 reproduces the stored outputs: yes; all 8 seeds ran: yes
- hold-out, default at 1 km (copied from s118 r002): seed 1 reproduces the stored outputs: yes; all 8 seeds ran: yes
- hold-out, adaptive_short at 1,000 km (copied from s118 r007): seed 1 reproduces the stored outputs: yes; all 8 seeds ran: yes

## Spread of each share over the 8 seeds

standard deviation (mean; lowest to highest)

| brief | configuration | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac |
|---|---|---|---|---|---|
| main | default at 1,000 km | 0.0865 (0.679; 0.488-0.758) | 0.0932 (0.693; 0.516-0.828) | 0.1005 (0.672; 0.471-0.763) | 0.2608 (0.298; 0.000-0.631) |
| main | default at 1 km | 0.0022 (0.949; 0.945-0.951) | 0.0061 (0.947; 0.937-0.954) | 0.0031 (0.949; 0.945-0.953) | 0.0112 (0.924; 0.901-0.933) |
| main | ECMP at 1,000 km | 0.0843 (0.306; 0.176-0.422) | 0.1457 (0.307; 0.083-0.490) | 0.0854 (0.301; 0.200-0.451) | 0.0568 (0.020; 0.000-0.161) |
| hold-out | default at 1,000 km | 0.0528 (0.547; 0.471-0.639) | 0.0085 (0.206; 0.191-0.218) | 0.0469 (0.741; 0.681-0.834) | 0.0144 (0.192; 0.170-0.216) |
| hold-out | default at 1 km | 0.0022 (0.949; 0.945-0.951) | 0.0061 (0.947; 0.937-0.954) | 0.0031 (0.949; 0.945-0.953) | 0.0112 (0.924; 0.901-0.933) |
| hold-out | adaptive_short at 1,000 km | 0.0759 (0.601; 0.470-0.717) | 0.0414 (0.532; 0.499-0.615) | 0.1194 (0.650; 0.442-0.784) | 0.1350 (0.350; 0.074-0.479) |

## The tolerances, beside the 0.01 they replace

| brief | routing | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac |
|---|---|---|---|---|---|
| main | adaptive | 0.175 (was 0.01) | 0.190 (was 0.01) | 0.205 (was 0.01) | 0.525 (was 0.01) |
| main | ecmp | 0.170 (was 0.01) | 0.295 (was 0.01) | 0.175 (was 0.01) | 0.115 (was 0.01) |
| main | (not measured) | 0.175 (was 0.01) | 0.295 (was 0.01) | 0.205 (was 0.01) | 0.525 (was 0.01) |
| hold-out | adaptive | 0.110 (was 0.01) | 0.020 (was 0.01) | 0.095 (was 0.01) | 0.030 (was 0.01) |
| hold-out | adaptive_short | 0.155 (was 0.01) | 0.085 (was 0.01) | 0.240 (was 0.01) | 0.270 (was 0.01) |
| hold-out | (not measured) | 0.155 (was 0.01) | 0.085 (was 0.01) | 0.240 (was 0.01) | 0.270 (was 0.01) |

## Paired differences, seed by seed

**main: 1,000 km minus 1 km (default)**

| seed | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac |
|---|---|---|---|---|
| 1 | -0.1927 | -0.1702 | -0.2152 | -0.3018 |
| 2 | -0.2483 | -0.2998 | -0.2311 | -0.5760 |
| 3 | -0.2307 | -0.2536 | -0.2170 | -0.4075 |
| 4 | -0.3181 | -0.1168 | -0.3852 | -0.9295 |
| 5 | -0.1981 | -0.2365 | -0.1852 | -0.4786 |
| 6 | -0.2696 | -0.2834 | -0.2612 | -0.4657 |
| 7 | -0.4589 | -0.4316 | -0.4753 | -0.9121 |
| 8 | -0.2414 | -0.2356 | -0.2471 | -0.9308 |
| mean | -0.2697 | -0.2534 | -0.2772 | -0.6252 |
| spread | 0.0862 | 0.0933 | 0.1001 | 0.2590 |

**main: ECMP minus the default, at 1,000 km**

| seed | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac |
|---|---|---|---|---|
| 1 | -0.4752 | -0.4694 | -0.4810 | -0.6311 |
| 2 | -0.4310 | -0.1642 | -0.5200 | -0.3249 |
| 3 | -0.2947 | -0.1941 | -0.3552 | -0.5163 |
| 4 | -0.2296 | -0.5672 | -0.1171 | -0.0003 |
| 5 | -0.5198 | -0.5635 | -0.5053 | -0.4506 |
| 6 | -0.3257 | -0.3145 | -0.3325 | -0.3026 |
| 7 | -0.3115 | -0.4329 | -0.2386 | -0.0001 |
| 8 | -0.3997 | -0.3821 | -0.4174 | -0.0001 |
| mean | -0.3734 | -0.3860 | -0.3709 | -0.2782 |
| spread | 0.0991 | 0.1534 | 0.1405 | 0.2523 |

**hold-out: 1,000 km minus 1 km (default)**

| seed | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac |
|---|---|---|---|---|
| 1 | -0.4804 | -0.7385 | -0.2222 | -0.7284 |
| 2 | -0.3465 | -0.7311 | -0.2183 | -0.6851 |
| 3 | -0.4173 | -0.7285 | -0.2306 | -0.7411 |
| 4 | -0.3904 | -0.7435 | -0.2727 | -0.7380 |
| 5 | -0.3067 | -0.7352 | -0.1639 | -0.7355 |
| 6 | -0.4217 | -0.7486 | -0.2255 | -0.7496 |
| 7 | -0.4184 | -0.7566 | -0.2155 | -0.7417 |
| 8 | -0.4288 | -0.7419 | -0.1156 | -0.7353 |
| mean | -0.4013 | -0.7405 | -0.2080 | -0.7318 |
| spread | 0.0535 | 0.0092 | 0.0476 | 0.0199 |

**hold-out: adaptive_short minus the default, at 1,000 km**

| seed | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac |
|---|---|---|---|---|
| 1 | +0.1418 | +0.2834 | +0.0002 | +0.2165 |
| 2 | -0.1339 | +0.3371 | -0.2909 | -0.1423 |
| 3 | +0.0972 | +0.3531 | -0.0563 | +0.2667 |
| 4 | -0.0301 | +0.4137 | -0.1780 | +0.0634 |
| 5 | +0.0780 | +0.3124 | -0.0002 | +0.2855 |
| 6 | +0.1226 | +0.3016 | +0.0152 | +0.1262 |
| 7 | +0.1021 | +0.3094 | -0.0223 | +0.2065 |
| 8 | +0.0491 | +0.2993 | -0.2011 | +0.2426 |
| mean | +0.0534 | +0.3262 | -0.0917 | +0.1581 |
| spread | 0.0922 | 0.0416 | 0.1155 | 0.1420 |

## The 228 stored main-brief runs against their session's default

The 12 chosen runs of the 18 baseline sessions and s117 (228 runs), each against its session's r001.

| measure | within the new tolerance | within 0.01 |
|---|---|---|
| goodput_frac | 110 | 5 |
| local_frac | 137 | 9 |
| cross_site_frac | 117 | 2 |
| slowest_flow_frac | 131 | 0 |

## D1's example: s116 r006 (dctcp) against r001

| measure | r001 | r006 | change | tolerance | reads | at 0.01 it read |
|---|---|---|---|---|---|---|
| goodput_frac | 0.758 | 0.796 | +0.0377 | 0.175 | same | up |
| local_frac | 0.784 | 0.771 | -0.0128 | 0.190 | same | down |
| cross_site_frac | 0.733 | 0.821 | +0.0883 | 0.205 | same | up |
| slowest_flow_frac | 0.631 | 0.711 | +0.0803 | 0.525 | same | up |

## The two stored long-cable runs with another seed (checks: each is its default with only seed changed)

**s110 r013**

| measure | default | this run | change | tolerance | reads |
|---|---|---|---|---|---|
| goodput_frac | 0.758 | 0.755 | -0.0027 | 0.175 | same |
| local_frac | 0.784 | 0.747 | -0.0370 | 0.190 | same |
| cross_site_frac | 0.733 | 0.764 | +0.0315 | 0.205 | same |
| slowest_flow_frac | 0.631 | 0.617 | -0.0139 | 0.525 | same |

**s106 r011**

| measure | default | this run | change | tolerance | reads |
|---|---|---|---|---|---|
| goodput_frac | 0.471 | 0.482 | +0.0114 | 0.110 | same |
| local_frac | 0.216 | 0.208 | -0.0078 | 0.020 | same |
| cross_site_frac | 0.726 | 0.756 | +0.0307 | 0.095 | same |
| slowest_flow_frac | 0.205 | 0.197 | -0.0076 | 0.030 | same |

