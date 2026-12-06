# GEI manuscript working tables
Tables 1–3 and S1–S2 are historical frozen run 47480627524-1 (archive 8a7526f548bb09a0136576e3dca831c9fef17e82); Tables 4–5 are EXP11b and EXP11c revised experiments. Round for presentation only. Four workload cases are alternatives, not a simultaneous fleet.

## Table 1. Median session-mean GPU power by measured hardware and workload
Source: exp02a/summary.json, gpu_summary. Eight GPU channels summed; CPU power unavailable.
| Hardware | Training application | Sessions | Median mean GPU power (kW) |
|---|---|---:|---:|
| H100 | Image generation (diffusion) | 7 | 1.730 |
| H100 | Text generation (LLM) | 9 | 4.118 |
| B200 | Image generation (diffusion) | 7 | 2.814 |
| B200 | Text generation (LLM) | 9 | 5.262 |

## Table 2. Matched causal fixed/flexible comparison over 73 days at 600 kW
Source: exp09/controller_comparison.csv. Flexible setting 30%/4 h; all eight cases feasible.
| Hardware / LLM share | Fixed cost (EUR) | Flexible cost (EUR) | Reduction (%) |
|---|---:|---:|---:|
| H100 / 25% | 14,575.76 | 13,417.41 | 7.95 |
| H100 / 75% | 26,288.22 | 24,439.46 | 7.03 |
| B200 / 25% | 30,276.63 | 28,016.30 | 7.47 |
| B200 / 75% | 41,952.15 | 39,244.19 | 6.46 |
| Sum across alternatives | 113,092.75 | 105,117.36 | 7.05 |

## Table 3. Matched grid-demand and storage metrics at 600 kW
Source: exp10d/summary.json, results. Fixed vs 30%/4 h, all jointly feasible.
| Hardware / LLM share | Fixed peak (kW) | Flexible peak (kW) | Fixed P95 absolute ramp (kW/h) | Flexible P95 absolute ramp (kW/h) | Fixed EFC | Flexible EFC |
|---|---:|---:|---:|---:|---:|---:|
| H100 / 25% | 403.39 | 558.98 | 840.26 | 1016.05 | 62.84 | 50.29 |
| H100 / 75% | 515.99 | 600.00 | 999.77 | 1308.24 | 74.22 | 65.39 |
| B200 / 25% | 525.01 | 600.00 | 999.97 | 1447.15 | 76.46 | 66.99 |
| B200 / 75% | 600.00 | 600.00 | 1000.51 | 1702.89 | 81.12 | 71.63 |

## Table 4. Revised 600 kW 73-day comparison with 30%/4 h flexible setting
Source: EXP11b run 47619719920-1 summary.json; all four workloads feasible per row; costs summed, ramp averaged.
| Controller | Cost (EUR) | Mean P95 ramp (kW/h) | Feasible |
|---|---:|---:|---:|
| Delivery-day cost-only, fixed IT | 109,430.51 | 770.48 | 4/4 |
| Delivery-day cost-only, flexible IT | 97,091.32 | 1,426.91 | 4/4 |
| Selected ramp-aware, flexible IT | 100,254.66 | 326.48 | 4/4 |

## Table 5. Robustness at 350 kW, 24 synthetic realizations per row
Source: EXP11c run 47626671761-1 summary.json; 28-day evaluation.
| Flexibility | Cost-only feasible | Ramp-aware feasible | Cost-only shortage (MWh) | Ramp-aware shortage (MWh) |
|---|---:|---:|---:|---:|
| 0% | 24/24 | 24/24 | 0 | 0 |
| 10%/2 h | 10/24 | 24/24 | 0.319822 | 0 |
| 30%/4 h | 0/24 | 22/24 | 1.598647 | 0.006910 |

## Supplementary Table S1. 350 kW matched joint service outcomes
Source: exp09/controller_comparison.csv. Flexible setting 10%/2 h.
| Hardware / LLM share | Fixed feasible | Flexible feasible | Fixed unserved (MWh) | Flexible unserved (MWh) |
|---|---|---|---:|---:|
| H100 / 25% | Yes | Yes | 0 | 0 |
| H100 / 75% | Yes | Yes | 0 | 0 |
| B200 / 25% | Yes | No | 0 | 0.001299 |
| B200 / 75% | No | No | 0.094117 | 0.061756 |
| Total | 3/4 | 2/4 | 0.094117 | 0.063054 |

## Supplementary Table S2. Controller aggregate comparison
Source: exp09/aggregate_comparison.csv. Costs only if all four cases feasible. Shortage rounded to six decimals. Fixed oracle is not a lower bound for flexible scheduling.
| Controller | 600 kW feasible | 600 kW cost (EUR) | 350 kW feasible | 350 kW unserved (MWh) |
|---|---:|---:|---:|---:|
| PV only | 4/4 | 141,858.31 | 3/4 | 0.445936 |
| Self-consumption | 4/4 | 131,325.78 | 3/4 | 0.445936 |
| Price rule | 4/4 | 118,069.48 | 3/4 | 0.343052 |
| MPC | 4/4 | 111,110.38 | 3/4 | 0.100273 |
| Q-learning | 4/4 | 141,529.05 | 3/4 | 0.117316 |
| SAC | 4/4 | 125,468.39 | 3/4 | 0.144929 |
| Joint fixed | 4/4 | 113,092.75 | 3/4 | 0.094117 |
| Joint flexible | 4/4 | 105,117.36 | 2/4 | 0.063054 |
| Heuristic flexible | 0/4 | N/A | 3/4 | 0.148845 |
| Fixed MILP oracle | 4/4 | 107,060.97 | 4/4 | 0 |

These working tables remain subject to author review and actual Word layout preflight.