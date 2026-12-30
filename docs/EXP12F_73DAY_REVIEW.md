# EXP12F: audited 73-day matched LP–MILP evaluation (internal scientific review)

**Evidence:** GitHub Actions run [52541281903](https://github.com/yunusyosaf399/vpp_data-center/actions/runs/52541281903), successful audit, four case jobs and aggregation. Aggregate artifact `18155280546` (contains `summary.json` and `pairs.csv`). Source workflow commit `2040013800cd7e912b77d354758092232e1f0a1a`. Results were computed directly from the downloaded aggregate artifact. This review is **not** an independent field validation.

## Scope and feasibility

Full 73-day test window, four workload cases, 350/600 kW connections, IT flexibility 0%, 10% (2 h) and 30% (4 h), delivery-day cost-only and high-ramp objectives, LP versus mode-constrained MILP: **96 runs, 48 matched pairs, 672,768 simulated 15-minute intervals and 168,192 optimization calls**. The first 28 days overlap the pilot and must not be presented as an independent holdout.

| Connection and configuration | LP feasible | MILP feasible |
|---|---:|---:|
| 350 kW, fixed IT, cost-only | 3/4 | 3/4 |
| 350 kW, fixed IT, ramp-aware | 3/4 | 3/4 |
| 350 kW, 10% flexible, cost-only | 2/4 | 2/4 |
| 350 kW, 10% flexible, ramp-aware | 3/4 | 3/4 |
| 350 kW, 30% flexible, cost-only | 0/4 | 0/4 |
| 350 kW, 30% flexible, ramp-aware | 0/4 | 0/4 |
| 600 kW, all six configurations | 24/24 | 24/24 |
| **Total** | **35/48** | **35/48** |

All 96 executed trajectories passed the programmed physical residual bound (1e-4); maximum recorded residual was 9.75e-10 LP and 2.11e-9 MILP. These checks cover model consistency, not external calibration or measured system validation.

## LP against mode-constrained MILP

**Only 35 jointly feasible matched pairs** may contribute to cost-comparison aggregates. Summed realized import plus battery wear across those pairs: **LP EUR 879,784.62; MILP EUR 879,137.05**; MILP difference **EUR -647.57 (-0.0736%)**. Mean paired MILP-minus-LP P95 absolute ramp: **+4.22 kW/h**. These sums combine alternative scenarios, *not* energy costs attributable to one actual physical system.

| Audit/computation | LP | MILP |
|---|---:|---:|
| Feasible runs | 35/48 | 35/48 |
| Executed-plan fallback intervals | 4 | 140 |
| Mean solver seconds (mean of run-level means) | 0.007283 | 0.041893 |
| Proposed simultaneous import/curtailment intervals | 124,303 | 0 |
| Proposed simultaneous battery opposing-mode intervals | 0 | 0 |
| Rejected nonexclusive MILP solutions | 0 | 35 |

The MILP solver averages **5.75 times** the LP runtime and records more fallbacks. The largest rejected MILP simultaneous import/curtailment magnitude was 0.000599734 kW (about 0.600 W), and opposing battery overlap 1.59e-7 kW. Do not silently relax the numerical threshold or label these rejected plans physically feasible. Distinguish proposed LP solutions from physical execution; the physical projection operates with further restrictions.

## The scheduling objective matters more than MILP exclusivity here

At **600 kW and 30% flexible IT** (all four workload cases feasible), the cost-only LP has total realized cost **EUR 97,091.32** and mean P95 ramp **1,426.91 kW/h**; the ramp-aware LP has total cost **EUR 100,254.66** and mean P95 ramp **326.48 kW/h**. That is a **77.12% ramp reduction** for **3.26% higher cost**. These results compare the same four modeled workload scenarios.

At **350 kW and 10% flexibility**, the cost-only LP is feasible for 2/4 cases (total shortage 0.105957 MWh), whereas the ramp-aware LP is feasible for 3/4 (total shortage 0.021137 MWh; **80.05% less unserved energy**). At 350 kW and 30% flexibility **neither model is feasible in any of four cases over 73 days**, even when ramp-aware; shortage falls from 0.563892 to 0.145916 MWh (74.12% less), but remains positive. Do not extrapolate the 28-day pilot's feasibility to the full 73-day horizon.

## Publication safeguards and work remaining

1. Report *executed* realized cost and ramp separately from LP/MILP proposed-plan objective and mode violations.
2. Keep infeasible cases in shortage/feasibility tables and **exclude** them from feasible cost-benefit comparisons.
3. Discuss the numerical scale of rejected MILP solutions, extra fallback behavior, and computational cost; MILP is not uniformly better.
4. Distinguish deterministic 28-day forecast-bias stress tests from measured forecast-error distributions or stochastic optimization.
5. The 350 kW strict connection is often not service-feasible in the full 73-day experiment, especially at 30% flexibility.
6. Thermal/facility, PV and flexible workload assumptions, 440 kW capacity proxy, input dataset provenance and price-use rights still need author verification. No external hardware validation is demonstrated.
7. Subject the full source, computed graphs, manuscript claims and data rights to independent scientific review before journal submission.

These values are reproducible from EXP12F `summary.json` and `pairs.csv`. The presentation figure-generation workflow should retain the raw archive and a machine-readable metric table.
