# GEI figure selection and preflight

Canonical data: frozen run 47480627524-1, source commit 9efc097165f3909cae6055bc184035b26b9d73ed, archive commit 8a7526f548bb09a0136576e3dca831c9fef17e82. No experiment reruns or selection of alternate training seeds for this package.

## Main manuscript figure plan
| Figure | Source | Narrative |
|---|---|---|
| 1 System architecture | Frozen EXP07b source | Inputs, rolling LP, FIFO, thermal replay, physical projection and feedback |
| 2 GPU session power | EXP02a node_gpu_metrics.csv | Measured session means, counts and medians; attribution and rights review required |
| 3 Controller comparison | EXP09 summary | 600 kW feasible cost; 350 kW shortage; feasibility counts including workload violations |
| 4 Dispatch example | EXP07b B200 75% LLM, 600 kW, 30%/4 h trajectory | First 48 h, fixed selection rule; not a claim of typical performance |
| 5 Grid trade-offs | EXP10d summary | Matched feasible peak, ramp, battery cycling and PV utilization |
| 6 Optimization benchmark | EXP10c summary | Lower bound and MILP incumbent, causal infeasibility, distinct cooling policy |
| 7 Compound stress | EXP10e summary | Shortage and feasible counts by reference grid capacity |
| 8 Later-period replay | EXP10b summary | Modified five-day price replay, not independent site validation |

## Supplementary figure candidates (original archived versions)
| Topic | Frozen archive directory / stem |
|---|---|
| Source GPU trace and distribution | exp01/exp01_example_gpu_power_traces, exp01_gpu_power_distribution |
| Matched hardware and sizing | exp02a/exp02a_matched_gpu_power, exp02a_facility_sizing_scenario |
| Price and workload chronology | exp02b/exp02b_annual_price_distribution, exp02b_market_and_scenario_load |
| Thermal sensitivities | exp02c/exp02c_capacity_stress_window, exp02c_energy_and_temperature |
| Baseline and storage sensitivity | exp03/exp03_grid_capacity_feasibility, exp04/exp04_wear_cost_sensitivity |
| Conventional and RL dispatch | exp05b/exp05b_mpc_dispatch, exp06/exp06_rl_dispatch |
| Learning dynamics and seed variability | exp06/exp06_learning_curves, exp06b/exp06b_training_history, exp09/exp09_sac_seeds, exp10f/exp10f_seed_feasibility |
| Workload flexibility sweep | exp07/exp07_max_overdue_kwh, exp07b/exp07b_unserved_mwh, exp07b/exp07b_objective_eur |
| Individual uncertainty | exp08/exp08_unserved_mwh, exp08_objective_eur |
| Physical residual audit | exp10a/exp10a_residuals (native units differ; use audit table for cross-metric precision) |
| Compound stress feasible costs | exp10e/exp10e_objective_eur (gaps indicate infeasible cases) |

All other original figures are retained in the immutable research archive; supplementary candidates are not yet all visually approved.

## Inspection findings
Manifest contains 53 PNG/PDF/TIFF triplets. Visually inspected original EXP02a GPU-by-workload, EXP09 cost comparison, EXP10c benchmark, EXP10d ramp and EXP10e shortage PNGs. Main issues: overlapping cost legend and N/A annotations; absent causal bars without explanation; code-style labels; different axis ranges and overplotted categorical stress lines. The new suite separates cost and reliability and labels feasibility, uses consistent typography and a provisional 7-inch width, vector PDF and SVG, 600 DPI PNG, 1000 DPI TIFF. Captions and input/output hash manifest generated with the package.

## Build and verification
Workflow .github/workflows/gei_figures.yml uses sparse checkout of the immutable data, verifies input SHA-256 against its manifest, generates figures with scripts/gei_figures.py and preserves the package on gei-publication branch. No simulations are rerun. Automated checks validate raster DPI and source identity, but do not substitute for visual review. Confirm the new workflow completion, inspect final rendered figures at manuscript size, resolve rights for data-derived figures and check the current journal template before submission. No licensing clearance is asserted.
