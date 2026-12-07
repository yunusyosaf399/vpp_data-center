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

## Table 4. Complete 600 kW 73-day factorial comparison (fixed IT and 30%/4 h)
Source: EXP11b run 47619719920-1 summary.json; all four workloads feasible per row; costs summed, ramp averaged.
| Controller | Cost (EUR) | Mean P95 ramp (kW/h) | Feasible |
|---|---:|---:|---:|
| Delivery-day cost-only, fixed IT | 109,430.51 | 770.48 | 4/4 |
| Delivery-day cost-only, flexible IT | 97,091.32 | 1,426.91 | 4/4 |
| Selected ramp-aware, fixed IT | 111,538.77 | 248.88 | 4/4 |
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

## Supplementary Table S3. Common flexibility configurations and service outcomes, EXP11b
Source: archived EXP11b test_results, four alternative workloads per row; cost shown only if all feasible. Ramps include all actual executed trajectories and are descriptive when shortage occurs.
| Grid (kW) | Flexibility | Policy | Feasible | Sum cost (EUR) | Mean P95 ramp (kW/h) | Shortage (MWh) |
|---|---|---|---:|---:|---:|---:|
| 350 | 0% | Cost-only | 3/4 | N/A | 683.20 | 0.057579 |
| 350 | 0% | Ramp-aware | 3/4 | N/A | 242.29 | 0.054296 |
| 350 | 10%/2 h | Cost-only | 2/4 | N/A | 718.42 | 0.105957 |
| 350 | 10%/2 h | Ramp-aware | 3/4 | N/A | 256.13 | 0.021137 |
| 350 | 30%/4 h | Cost-only | 0/4 | N/A | 898.67 | 0.563892 |
| 350 | 30%/4 h | Ramp-aware | 0/4 | N/A | 304.22 | 0.145916 |
| 600 | 0% | Cost-only | 4/4 | 109,430.51 | 770.48 | 0.000000 |
| 600 | 0% | Ramp-aware | 4/4 | 111,538.77 | 248.88 | 0.000000 |
| 600 | 10%/2 h | Cost-only | 4/4 | 106,549.48 | 905.53 | 0.000000 |
| 600 | 10%/2 h | Ramp-aware | 4/4 | 108,730.31 | 263.49 | 0.000000 |
| 600 | 30%/4 h | Cost-only | 4/4 | 97,091.32 | 1,426.91 | 0.000000 |
| 600 | 30%/4 h | Ramp-aware | 4/4 | 100,254.66 | 326.48 | 0.000000 |

## Supplementary Table S4. Robustness contrasts with ramp-aware flexible control at 600 kW
Source: EXP11c summary.json, 24 matched feasible pairs for each reference; mean and range of per-pair relative changes.
| Reference | Cost change mean (%) | Cost range (%) | Ramp change mean (%) | Ramp range (%) | Both improve |
|---|---:|---|---:|---|---:|
| fixed cost-only | -8.30 | -12.12 to 1.15 | -53.50 | -68.50 to -41.27 | 21/24 |
| flexible cost-only | 5.10 | 1.59 to 11.89 | -76.12 | -83.88 to -69.88 | 0/24 |
| fixed ramp-aware | -10.88 | -13.73 to -4.89 | 34.74 | -1.71 to 63.60 | 1/24 |

## Supplementary Table S5. Parameter provenance and interpretation
Source: EXP02a–c, EXP03–04, EXP11b–c methods; no unmeasured parameter is represented as site-calibrated.
| Parameter | Value / basis | Status |
|---|---|---|
| GPU power library | 32 eight-GPU H100/B200 sessions; normalized measured energy | Empirical device-level |
| Market price | German/Luxembourg quarter-hour day-ahead price | Empirical market |
| Nodes, LLM mix | 32/64; 25%/75% expected mix | Synthetic scenario |
| Non-GPU, auxiliary load | 30% of GPU; 5% of IT external | Assumption |
| Thermal capacitance, conductance | 40 kWh/K, 2 kW/K | Illustrative |
| Cooling capacity, setpoint | 600 kW thermal; 24 °C; 27 °C feasibility threshold | Illustrative |
| COP | clip(3.5 − 0.06 × (ambient − 20), 2, 6) | Assumption |
| Local PV, ambient | 500 kWp deterministic profile; synthetic ambient | Synthetic |
| Battery | 1 MWh, 250 kW; SOC 10–90%, efficiencies 95% | Illustrative |
| Wear | 20 EUR/MWh DC discharge | Assumption |
| Revised IT ceiling | 440 kW, 110% training maximum rounded upward | Training-derived proxy |
| Ramp weight | 0.02 EUR/kW change, validation selected | Engineering weight |
| Standby/correlation | 10% hardware median GPU mean; 35% shared type probability | Bundled sensitivity |

## Supplementary Table S6. Service and execution diagnostics, EXP11b
Source: archived test_results; shortage intervals summed across alternative scenarios, largest deficit among four cases; no delivered compute inferred during shortages.
| Grid (kW) | Flexibility | Policy | Shortage intervals | Max deficit (kW) | Fallback intervals |
|---|---|---|---:|---:|---:|
| 350 | 0% | Cost-only | 8 | 59.87 | 4 |
| 350 | 0% | Ramp-aware | 6 | 59.87 | 0 |
| 350 | 10%/2 h | Cost-only | 29 | 87.21 | 0 |
| 350 | 10%/2 h | Ramp-aware | 3 | 67.17 | 0 |
| 350 | 30%/4 h | Cost-only | 210 | 201.91 | 0 |
| 350 | 30%/4 h | Ramp-aware | 4 | 228.54 | 0 |
| 600 | 0% | Cost-only | 0 | 0.00 | 0 |
| 600 | 0% | Ramp-aware | 0 | 0.00 | 0 |
| 600 | 10%/2 h | Cost-only | 0 | 0.00 | 0 |
| 600 | 10%/2 h | Ramp-aware | 0 | 0.00 | 0 |
| 600 | 30%/4 h | Cost-only | 0 | 0.00 | 0 |
| 600 | 30%/4 h | Ramp-aware | 0 | 0.00 | 0 |

These working tables remain subject to author review and actual Word layout preflight.