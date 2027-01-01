# Seed spread of the multi-flow results (reference runs, 2027-01-02)

The operator's GO of 2027-01-02 ~00:12. Each configuration with seed = trafficSeed = 1 to 8, everything else the brief's defaults; the harness's own command, lowest priority. Stored where no session's tools reach: /research/silbmark/chunguck.kim/tools/refruns/seeds_2027-01-02. Adopt nothing: no tolerance is changed and no key is written from this. SD: the sample standard deviation over the seeds run (n - 1).

## 1. long-cable-multi-flow-30, crossSiteKm 1000

Seed 1 against the stored runs with the same settings (18): reproduced exactly by 18: s221/r001 (project), s227/r001 (project), s229/r001 (project), s217/r001 (project), s223/r001 (project), s225/r001 (project), s219/r001 (project), s215/r001 (project), s221/r001 (trial), s227/r001 (trial), s217/r001 (trial), s223/r001 (trial), s225/r001 (trial), s219/r001 (trial), trial-picture-mf30-2/r001 (trial), s215/r001 (trial), trial-picture-ts30-2/r007 (trial), trial-picture-mf30-1/r001 (trial).

| seed | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac | drops | seconds |
|---|---|---|---|---|---|---|
| 1 | 0.0082 | 0.0122 | 0.0043 | 3.64e-04 | 29474 | 150 |
| 2 | 0.0799 | 0.1243 | 0.0354 | 4.38e-04 | 2423 | 150 |
| 3 | 0.0375 | 0.0664 | 0.0085 | 4.04e-04 | 35342 | 150 |
| 4 | 0.1128 | 0.0470 | 0.1787 | 3.50e-04 | 0 | 180 |
| 5 | 0.0072 | 0.0075 | 0.0069 | 3.37e-04 | 0 | 180 |
| 6 | 0.0584 | 0.0322 | 0.0847 | 4.51e-04 | 45081 | 150 |
| 7 | 0.0335 | 0.0378 | 0.0292 | 4.71e-04 | 57875 | 120 |
| 8 | 0.0066 | 0.0060 | 0.0071 | 2.90e-04 | 40240 | 150 |
| lowest | 0.0066 | 0.0060 | 0.0043 | 2.90e-04 | | |
| highest | 0.1128 | 0.1243 | 0.1787 | 4.71e-04 | | |
| SD | 0.0386 | 0.0394 | 0.0606 | 6.33e-05 | | |

## 2. long-cable-multi-flow-30, crossSiteKm 1

Seed 1 against the stored runs with the same settings (17): reproduced exactly by 17: s221/r002 (project), s227/r002 (project), s229/r002 (project), s217/r002 (project), s223/r002 (project), s225/r002 (project), s219/r002 (project), s215/r002 (project), s221/r002 (trial), s227/r002 (trial), s217/r002 (trial), s223/r002 (trial), s225/r002 (trial), s219/r002 (trial), trial-picture-mf30-2/r002 (trial), s215/r002 (trial), trial-picture-mf30-1/r002 (trial).

| seed | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac | drops | seconds |
|---|---|---|---|---|---|---|
| 1 | 0.9321 | 0.9333 | 0.9309 | 0.8346 | 0 | 270 |
| 2 | 0.9302 | 0.9314 | 0.9290 | 0.7917 | 0 | 270 |
| 3 | 0.9227 | 0.9228 | 0.9226 | 0.8063 | 0 | 271 |
| 4 | 0.9395 | 0.9419 | 0.9371 | 0.8487 | 0 | 271 |
| 5 | 0.9336 | 0.9370 | 0.9303 | 0.7195 | 0 | 271 |
| 6 | 0.9337 | 0.9344 | 0.9329 | 0.8286 | 0 | 270 |
| 7 | 0.9131 | 0.9168 | 0.9094 | 0.7217 | 0 | 270 |
| 8 | 0.9271 | 0.9149 | 0.9393 | 0.7957 | 0 | 271 |
| lowest | 0.9131 | 0.9149 | 0.9094 | 0.7195 | | |
| highest | 0.9395 | 0.9419 | 0.9393 | 0.8487 | | |
| SD | 0.0081 | 0.0098 | 0.0094 | 0.0489 | | |

## 3. long-cable-multi-flow-30, crossSiteKm 300

Seed 1 against the stored runs: no stored run of this configuration.

| seed | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac | drops | seconds |
|---|---|---|---|---|---|---|
| 1 | 0.4624 | 0.4007 | 0.5240 | 0.0020 | 0 | 240 |
| 2 | 0.7405 | 0.3804 | 1.1006 | 0.0017 | 0 | 240 |
| 3 | 0.5058 | 0.4985 | 0.5131 | 0.0021 | 0 | 241 |
| 4 | 0.5932 | 0.3872 | 0.7992 | 0.0019 | 0 | 240 |
| 5 | 0.2363 | 0.2545 | 0.2181 | 0.0015 | 0 | 210 |
| 6 | 0.3833 | 0.2513 | 0.5153 | 0.0016 | 0 | 240 |
| 7 | 0.5202 | 0.3915 | 0.6489 | 0.0014 | 0 | 210 |
| 8 | 0.5689 | 0.3817 | 0.7561 | 0.0016 | 0 | 240 |
| lowest | 0.2363 | 0.2513 | 0.2181 | 0.0014 | | |
| highest | 0.7405 | 0.4985 | 1.1006 | 0.0021 | | |
| SD | 0.1494 | 0.0809 | 0.2602 | 2.38e-04 | | |

## 4. long-cable-multi-flow-30, crossSiteKm 1000, routing ecmp, ccMode dctcp

Seed 1 against the stored runs with the same settings (4): reproduced exactly by 4: s227/r014 (project), s225/r015 (project), s227/r014 (trial), s225/r015 (trial).

| seed | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac | drops | seconds |
|---|---|---|---|---|---|---|
| 1 | 0.5119 | 0.5828 | 0.4411 | 1.95e-04 | 0 | 180 |
| 2 | 0.5911 | 0.7509 | 0.4313 | 2.09e-04 | 0 | 210 |
| 3 | 0.5828 | 0.8483 | 0.3173 | 2.69e-04 | 14803 | 210 |
| 4 | 0.6032 | 0.7761 | 0.4302 | 3.70e-04 | 19984 | 240 |
| 5 | 0.5111 | 0.6524 | 0.3697 | 1.89e-04 | 1438 | 180 |
| 6 | 0.5638 | 0.9281 | 0.1996 | 2.49e-04 | 0 | 210 |
| 7 | 0.6348 | 0.9251 | 0.3445 | 3.91e-04 | 0 | 240 |
| 8 | 0.5481 | 0.7678 | 0.3284 | 1.62e-04 | 0 | 210 |
| lowest | 0.5111 | 0.5828 | 0.1996 | 1.62e-04 | | |
| highest | 0.6348 | 0.9281 | 0.4411 | 3.91e-04 | | |
| SD | 0.0435 | 0.1218 | 0.0806 | 8.51e-05 | | |

## 5. long-cable-two-sites-30, crossSiteKm 1000

Seed 1 against the stored runs with the same settings (5): reproduced exactly by 5: s221/r010 (project), s229/r008 (project), s221/r010 (trial), trial-picture-ts30-1/r001 (trial), trial-picture-ts30-2/r001 (trial).

| seed | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac | drops | seconds |
|---|---|---|---|---|---|---|
| 1 | 0.0302 | 0.0474 | 0.0044 | 3.43e-04 | 69179 | 120 |
| 2 | 0.0104 | 0.0162 | 0.0017 | 3.74e-04 | 256990 | 120 |
| 3 | 0.0022 | 0.0027 | 0.0014 | 3.94e-04 | 0 | 150 |
| 4 | 0.0370 | 0.0611 | 8.22e-04 | 4.44e-04 | 354810 | 120 |
| 5 | 0.0069 | 0.0109 | 8.69e-04 | 4.44e-04 | 490919 | 90 |
| 6 | 0.0063 | 0.0098 | 0.0011 | 3.13e-04 | 439289 | 120 |
| 7 | 0.0106 | 0.0170 | 0.0012 | 3.48e-04 | 62227 | 120 |
| 8 | 0.0140 | 0.0226 | 0.0013 | 3.64e-04 | 264255 | 120 |
| lowest | 0.0022 | 0.0027 | 8.22e-04 | 3.13e-04 | | |
| highest | 0.0370 | 0.0611 | 0.0044 | 4.44e-04 | | |
| SD | 0.0123 | 0.0202 | 0.0012 | 4.72e-05 | | |

## 6. long-cable-two-sites-30, crossSiteKm 1

Seed 1 against the stored runs with the same settings (1): reproduced exactly by 1: trial-picture-ts30-2/r002 (trial).

| seed | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac | drops | seconds |
|---|---|---|---|---|---|---|
| 1 | 0.9426 | 0.9301 | 0.9614 | 0.6275 | 0 | 240 |
| 2 | 0.9444 | 0.9487 | 0.9379 | 0.6495 | 0 | 240 |
| 3 | 0.9503 | 0.9741 | 0.9145 | 0.6763 | 0 | 240 |
| 4 | 0.9453 | 0.9695 | 0.9091 | 0.6920 | 0 | 240 |
| 5 | 0.9511 | 0.9865 | 0.8981 | 0.6732 | 0 | 240 |
| 6 | 0.9556 | 0.9762 | 0.9247 | 0.6299 | 0 | 240 |
| 7 | 0.9442 | 0.9557 | 0.9269 | 0.6769 | 0 | 240 |
| 8 | 0.9391 | 0.9353 | 0.9447 | 0.6267 | 0 | 240 |
| lowest | 0.9391 | 0.9301 | 0.8981 | 0.6267 | | |
| highest | 0.9556 | 0.9865 | 0.9614 | 0.6920 | | |
| SD | 0.0053 | 0.0204 | 0.0205 | 0.0263 | | |

## 7. long-cable-multi-flow-30, crossSiteKm 1000, simTimeMs 600, measureFromMs 300

Seed 1 against the stored runs: no stored run of this configuration.

| seed | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac | drops | seconds |
|---|---|---|---|---|---|---|
| 1 | 0.0193 | 0.0363 | 0.0023 | 4.04e-04 | 2056 | 210 |
| 2 | 0.2224 | 0.3417 | 0.1031 | 4.26e-04 | 0 | 331 |
| 3 | 0.1340 | 0.2126 | 0.0554 | 4.71e-04 | 0 | 270 |
| 4 | 0.2384 | 0.1652 | 0.3116 | 3.95e-04 | 0 | 331 |
| 5 | 0.0012 | 0.0014 | 9.48e-04 | 3.41e-04 | 0 | 240 |
| 6 | 0.2133 | 0.1942 | 0.2325 | 4.08e-04 | 0 | 301 |
| 7 | 0.0982 | 0.1694 | 0.0270 | 4.35e-04 | 0 | 240 |
| 8 | 0.0074 | 0.0041 | 0.0108 | 4.17e-04 | 0 | 210 |
| lowest | 0.0012 | 0.0014 | 9.48e-04 | 3.41e-04 | | |
| highest | 0.2384 | 0.3417 | 0.3116 | 4.71e-04 | | |
| SD | 0.1005 | 0.1188 | 0.1174 | 3.72e-05 | | |

## 8. long-cable-multi-flow-30, crossSiteKm 1000, routing ecmp, ccMode dctcp, simTimeMs 600, measureFromMs 300

Seed 1 against the stored runs: no stored run of this configuration.

| seed | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac | drops | seconds |
|---|---|---|---|---|---|---|
| 1 | 0.5537 | 0.5821 | 0.5253 | 2.56e-04 | 14845 | 391 |
| 2 | 0.6302 | 0.7256 | 0.5348 | 3.10e-04 | 0 | 481 |
| 3 | 0.5867 | 0.7987 | 0.3747 | 3.32e-04 | 11521 | 451 |
| 4 | 0.6589 | 0.8103 | 0.5076 | 5.16e-04 | 5120 | 481 |
| 5 | 0.5315 | 0.6022 | 0.4607 | 2.02e-04 | 1672 | 391 |
| 6 | 0.6312 | 0.9668 | 0.2957 | 3.68e-04 | 0 | 421 |
| 7 | 0.6454 | 0.9058 | 0.3849 | 3.23e-04 | 11992 | 481 |
| 8 | 0.5660 | 0.7163 | 0.4156 | 1.84e-04 | 5852 | 391 |
| lowest | 0.5315 | 0.5821 | 0.2957 | 1.84e-04 | | |
| highest | 0.6589 | 0.9668 | 0.5348 | 5.16e-04 | | |
| SD | 0.0472 | 0.1350 | 0.0845 | 1.05e-04 | | |

## 9. long-cable-two-sites-30, crossSiteKm 1000, simTimeMs 600, measureFromMs 300

Seed 1 against the stored runs: no stored run of this configuration.

| seed | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac | drops | seconds |
|---|---|---|---|---|---|---|
| 1 | 0.0041 | 0.0057 | 0.0016 | 5.62e-04 | 0 | 210 |
| 2 | 0.0014 | 0.0011 | 0.0019 | 4.04e-04 | 0 | 210 |
| 3 | 0.0021 | 0.0024 | 0.0017 | 3.43e-04 | 28719 | 240 |
| 4 | 0.0302 | 0.0496 | 0.0011 | 3.47e-04 | 147456 | 210 |
| 5 | 0.0065 | 0.0101 | 0.0011 | 3.64e-04 | 403994 | 180 |
| 6 | 0.0061 | 0.0096 | 9.47e-04 | 3.50e-04 | 537074 | 210 |
| 7 | 0.0011 | 0.0011 | 0.0011 | 3.60e-04 | 9034 | 210 |
| 8 | 0.0180 | 0.0290 | 0.0016 | 2.79e-04 | 201101 | 210 |
| lowest | 0.0011 | 0.0011 | 9.47e-04 | 2.79e-04 | | |
| highest | 0.0302 | 0.0496 | 0.0019 | 5.62e-04 | | |
| SD | 0.0103 | 0.0172 | 3.55e-04 | 8.26e-05 | | |

## Paired differences per seed

### 1 minus 2: multi-flow-30: 1,000 km minus 1 km

| seed | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac |
|---|---|---|---|---|
| 1 | -0.9239 | -0.9212 | -0.9267 | -0.8342 |
| 2 | -0.8504 | -0.8071 | -0.8936 | -0.7912 |
| 3 | -0.8852 | -0.8564 | -0.9141 | -0.8059 |
| 4 | -0.8267 | -0.8950 | -0.7584 | -0.8483 |
| 5 | -0.9265 | -0.9295 | -0.9234 | -0.7192 |
| 6 | -0.8752 | -0.9022 | -0.8483 | -0.8281 |
| 7 | -0.8796 | -0.8790 | -0.8802 | -0.7212 |
| 8 | -0.9205 | -0.9089 | -0.9322 | -0.7954 |
| mean | -0.8860 | -0.8874 | -0.8846 | -0.7930 |
| lowest | -0.9265 | -0.9295 | -0.9322 | -0.8483 |
| highest | -0.8267 | -0.8071 | -0.7584 | -0.7192 |
| SD | 0.0363 | 0.0399 | 0.0583 | 0.0490 |

### 5 minus 6: two-sites-30: 1,000 km minus 1 km

| seed | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac |
|---|---|---|---|---|
| 1 | -0.9124 | -0.8827 | -0.9569 | -0.6272 |
| 2 | -0.9340 | -0.9325 | -0.9362 | -0.6491 |
| 3 | -0.9481 | -0.9714 | -0.9131 | -0.6759 |
| 4 | -0.9083 | -0.9084 | -0.9083 | -0.6915 |
| 5 | -0.9442 | -0.9756 | -0.8972 | -0.6728 |
| 6 | -0.9493 | -0.9664 | -0.9236 | -0.6296 |
| 7 | -0.9335 | -0.9387 | -0.9257 | -0.6766 |
| 8 | -0.9250 | -0.9128 | -0.9434 | -0.6263 |
| mean | -0.9319 | -0.9360 | -0.9256 | -0.6561 |
| lowest | -0.9493 | -0.9756 | -0.9569 | -0.6915 |
| highest | -0.9083 | -0.8827 | -0.8972 | -0.6263 |
| SD | 0.0156 | 0.0336 | 0.0196 | 0.0262 |

### 4 minus 1: multi-flow-30 at 1,000 km: ecmp + dctcp minus the defaults

| seed | goodput_frac | local_frac | cross_site_frac | slowest_flow_frac |
|---|---|---|---|---|
| 1 | 0.5037 | 0.5706 | 0.4368 | -1.68e-04 |
| 2 | 0.5113 | 0.6266 | 0.3959 | -2.29e-04 |
| 3 | 0.5454 | 0.7819 | 0.3088 | -1.35e-04 |
| 4 | 0.4904 | 0.7292 | 0.2515 | 2.02e-05 |
| 5 | 0.5039 | 0.6450 | 0.3628 | -1.48e-04 |
| 6 | 0.5054 | 0.8959 | 0.1149 | -2.02e-04 |
| 7 | 0.6013 | 0.8873 | 0.3153 | -8.08e-05 |
| 8 | 0.5415 | 0.7617 | 0.3213 | -1.28e-04 |
| mean | 0.5254 | 0.7373 | 0.3134 | -1.34e-04 |
| lowest | 0.4904 | 0.5706 | 0.1149 | -2.29e-04 |
| highest | 0.6013 | 0.8959 | 0.4368 | 2.02e-05 |
| SD | 0.0362 | 0.1188 | 0.0984 | 7.71e-05 |

## The measuring window: 100-300 ms beside 300-600 ms (simTimeMs 600, measureFromMs 300)

The same seeds; per measure the sample standard deviation over the seeds run (n - 1) and the lowest-highest range.

| configuration | window | goodput_frac SD | goodput_frac range | local_frac SD | local_frac range | cross_site_frac SD | cross_site_frac range | slowest_flow_frac SD | slowest_flow_frac range |
|---|---|---|---|---|---|---|---|---|---|
| 1. long-cable-multi-flow-30, crossSiteKm 1000 | 100-300 ms | 0.0386 | 0.0066 - 0.1128 (n 8) | 0.0394 | 0.0060 - 0.1243 (n 8) | 0.0606 | 0.0043 - 0.1787 (n 8) | 6.33e-05 | 2.90e-04 - 4.71e-04 (n 8) |
| 1. long-cable-multi-flow-30, crossSiteKm 1000 | 300-600 ms | 0.1005 | 0.0012 - 0.2384 (n 8) | 0.1188 | 0.0014 - 0.3417 (n 8) | 0.1174 | 9.48e-04 - 0.3116 (n 8) | 3.72e-05 | 3.41e-04 - 4.71e-04 (n 8) |
| 4. long-cable-multi-flow-30, crossSiteKm 1000, routing ecmp, ccMode dctcp | 100-300 ms | 0.0435 | 0.5111 - 0.6348 (n 8) | 0.1218 | 0.5828 - 0.9281 (n 8) | 0.0806 | 0.1996 - 0.4411 (n 8) | 8.51e-05 | 1.62e-04 - 3.91e-04 (n 8) |
| 4. long-cable-multi-flow-30, crossSiteKm 1000, routing ecmp, ccMode dctcp | 300-600 ms | 0.0472 | 0.5315 - 0.6589 (n 8) | 0.1350 | 0.5821 - 0.9668 (n 8) | 0.0845 | 0.2957 - 0.5348 (n 8) | 1.05e-04 | 1.84e-04 - 5.16e-04 (n 8) |
| 5. long-cable-two-sites-30, crossSiteKm 1000 | 100-300 ms | 0.0123 | 0.0022 - 0.0370 (n 8) | 0.0202 | 0.0027 - 0.0611 (n 8) | 0.0012 | 8.22e-04 - 0.0044 (n 8) | 4.72e-05 | 3.13e-04 - 4.44e-04 (n 8) |
| 5. long-cable-two-sites-30, crossSiteKm 1000 | 300-600 ms | 0.0103 | 0.0011 - 0.0302 (n 8) | 0.0172 | 0.0011 - 0.0496 (n 8) | 3.55e-04 | 9.47e-04 - 0.0019 (n 8) | 8.26e-05 | 2.79e-04 - 5.62e-04 (n 8) |

