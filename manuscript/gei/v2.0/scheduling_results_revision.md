# Rolling-horizon economic dispatch of a flexible data-center virtual power plant

## Abstract replacement draft

Flexible data-center demand can support grid interaction, but shifting computation solely in response to electricity prices may increase power ramps and compromise service feasibility under a restricted grid connection. This study evaluates a rolling-horizon economic dispatch model coordinating flexible IT demand, photovoltaic generation and battery storage. A linear programming (LP) formulation and a mixed-integer linear programming (MILP) comparator with mutually exclusive operating modes are evaluated using common physical execution and accounting models. The 73-day evaluation comprises 96 simulations across four modeled workloads, two connection limits, three flexibility settings and two scheduling objectives. At 600 kW and 30% flexibility, ramp-aware LP reduces the mean 95th-percentile absolute grid ramp by 77.12% relative to flexible cost-only LP, with a 3.26% increase in realized operating cost. At 350 kW and 10% flexibility, ramp-aware LP reduces unserved energy by 80.05%, but at 30% flexibility neither objective achieves service feasibility across the full test window. LP and MILP each achieve feasibility in 35 of 48 configurations. The MILP yields a 0.074% aggregate cost reduction across jointly feasible pairs, with higher mean solver time and more fallback intervals. The results identify the scheduling objective and connection capacity as important determinants of modeled operational performance.

## Methods: scheduling and economic dispatch

### Information and decision timing

The controller solves an eight-hour horizon of 32 fifteen-minute intervals every hour, executing four intervals before replanning. IT forecasts use previous-week persistence; ambient temperature and coefficient of performance (COP) use previous-day persistence. The first interval is updated using observations. Prices within the current local delivery day are assumed available from midnight; later delivery-day prices use previous-day persistence. PV is deterministic in the reference experiment. This information convention is an assumption rather than a model of market bidding or settlement.

### Planning formulation

Let Δ = 0.25 h, f be the flexible fraction, I_t forecast IT power, m_t=(1−f)I_t mandatory power and a_t=f I_t Δ flexible energy arrival. Decision variables are flexible energy execution x_t (kWh); charge c_t, discharge d_t, grid import g_t, PV curtailment k_t, unserved power u_t (kW); end-of-interval stored energy e_t (kWh); and absolute grid change r_t (kW). All are nonnegative.

The forecast facility power is approximated by

L_t = (1.05 + 1/COP_t)(m_t + x_t/Δ) + max(−m_t, 2(T_amb,t − 24))/COP_t.  (1)

The objective for the two principal policies is

min Σ_t [ Δ(π_t g_t + w d_t/η_d)/1000 + 1000Δ u_t + α r_t + 10⁻⁵ c_t − 10⁻⁶ x_t ].  (2)

Here π is the electricity price in EUR/MWh, w is the battery wear coefficient, η_d is discharge efficiency and α is the grid-change penalty in EUR/kW. The small charge and execution terms break ties. Cost-only scheduling sets α=0; ramp-aware scheduling sets α=0.02. The implementation also supports peak and reserve slacks, whose weights are zero in these comparisons. The shortage penalty is a modeling coefficient, not an observed interruption tariff.

The electrical and storage balances are

g_t + PV_t + d_t + u_t = L_t + c_t + k_t,  (3)

e_t = e_(t−1) + Δ(η_c c_t − d_t/η_d).  (4)

Bounds are 100 ≤ e_t ≤ 900 kWh, 0 ≤ c_t,d_t ≤ 250 kW, 0 ≤ g_t ≤ G_max, 0 ≤ k_t ≤ PV_t, and 0 ≤ x_t ≤ max(0,(440−m_t)Δ). G_max is 350 or 600 kW. The common 440 kW IT capacity is a training-derived proxy, not a measured site rating. Mandatory overload is recorded as infeasible.

Let Q be pending flexible energy at the replan and D_t the cumulative energy due by interval t, including previously queued work. Then

D_t ≤ Σ_(j=0)^t x_j ≤ Q + Σ_(j=0)^t a_j.  (5)

The due bound uses the implementation's discrete deadline indexing and the terminal horizon requires execution of all available work. The modeled deferral windows are two hours for 10% flexibility and four hours for 30% flexibility. This aggregate energy queue does not represent individual job completion times.

r_t ≥ g_t − g_(t−1),   r_t ≥ g_(t−1) − g_t.  (6)

The first ramp constraint is anchored to the last realized import. The initial stored energy is 100 kWh; the terminal planning horizon fixes final stored energy at 100 kWh. Charging is prohibited in the last 96 intervals. The ramp term penalizes changes, rather than imposing a hard ramp-rate limit.

### Mode-constrained comparator

The LP relaxes mutually exclusive operating modes. The MILP adds binary variables z_t,y_t and constraints

c_t ≤ C_max,t z_t,  d_t ≤ 250(1−z_t),  (7)

g_t ≤ G_max y_t,  k_t ≤ PV_t(1−y_t).  (8)

C_max,t is 250 kW except during the final no-charge period. Both formulations retain the same forecast model and execution logic. MILP is solved with a 10 s limit and relative gap target 10⁻⁴; successful solutions exhibiting mode overlap above 10⁻⁵ kW are rejected. The fallback is not an LP substitution.

### Physical execution and evaluation

The controller uses realized arrivals, prioritizes due flexible energy, and executes the queue in first-in-first-out order subject to IT capacity. A first-order thermal model with 40 kWh/K thermal capacitance, 2 kW/K envelope conductance, 24 °C thermostat target and 600 kW thermal cooling limit determines cooling demand. Realized facility power equals 1.05 times scheduled IT power plus cooling thermal power divided by realized COP. The battery projection enforces operating bounds, no export, exclusive operating modes and discharge limited to net demand. Failed plans request immediate arrivals and zero battery power before projection. The final day uses common greedy discharge without charging.

Realized cost is the sum of electricity import and battery wear, excluding optimization penalties. P95 ramp is the 95th percentile of absolute consecutive realized grid-power changes divided by Δ. Feasibility requires no unserved demand, overdue work, terminal backlog, terminal SOC error, mandatory overload or room temperature above 27 °C within the implemented tolerances. Algebraic replay checks electrical, thermal, storage, queue and accounting consistency. It does not constitute empirical site validation.

## Results: full 73-day evaluation

The factorial evaluation includes four workloads, two grid limits, three flexibility fractions, two objectives and two solvers (96 simulations; 48 matched solver pairs). The 28-day pilot is contained within this window and is not independent evidence.

| Configuration | LP feasible | MILP feasible |
|---|---:|---:|
| 350 kW, fixed IT, cost-only | 3/4 | 3/4 |
| 350 kW, fixed IT, ramp-aware | 3/4 | 3/4 |
| 350 kW, 10% flexible, cost-only | 2/4 | 2/4 |
| 350 kW, 10% flexible, ramp-aware | 3/4 | 3/4 |
| 350 kW, 30% flexible, cost-only | 0/4 | 0/4 |
| 350 kW, 30% flexible, ramp-aware | 0/4 | 0/4 |
| 600 kW, all configurations | 24/24 | 24/24 |

At 600 kW and 30% flexibility, the summed cost across four alternative workload cases increases from EUR 97,091.32 to EUR 100,254.66 when the ramp penalty is introduced, while mean P95 ramp falls from 1426.91 to 326.48 kW/h. The reduction in ramp is therefore obtained at a cost premium, not a simultaneous improvement relative to flexible cost-only dispatch.

At 350 kW and 10% flexibility, ramp-aware LP improves feasibility from two to three of four cases and reduces total shortage from 0.105957 to 0.021137 MWh. At 30% flexibility, shortage falls from 0.563892 to 0.145916 MWh, but all four cases remain infeasible. These results indicate that flexibility cannot substitute for sufficient connection capacity.

### Solver comparison

Across 35 jointly feasible pairs, summed LP and MILP costs are EUR 879,784.62 and EUR 879,137.05, respectively. The MILP cost reduction is 0.074%, while mean paired P95 ramp increases by 4.22 kW/h. Mean planning times are 7.28 and 41.89 ms, respectively. LP records four fallback intervals and MILP 140. The LP proposes 124,303 simultaneous import/curtailment horizon intervals (including overlapping replans); accepted MILP plans record none. Both executed trajectory sets pass the physical replay checks. Thirty-five MILP plans are rejected for mode overlap; the largest grid-mode overlap is approximately 0.000600 kW. Thus the comparator improves planning-mode consistency but does not demonstrate uniformly better realized operation.

## Discussion and limitations

The results distinguish objective design from solver choice. The ramp penalty substantially changes grid interaction, while explicit mode exclusivity has a smaller aggregate cost effect in this modeled evaluation. The 28-day sensitivity and deterministic forecast-bias experiments provide supplementary evidence only; their feasibility cannot be extrapolated to the full 73-day period. The LP remains a computationally efficient planning relaxation coupled to physical projection. Neither formulation is a field-validated dispatch controller. Synthetic workload, ambient and PV assumptions, aggregate service representation, assumed price availability and capacity proxy limit generalization. The test period has been reused during research development; no untouched external holdout is claimed.

## Conclusion replacement draft

Rolling-horizon coordination of flexible IT demand and battery storage can reduce modeled grid ramps when the dispatch objective explicitly penalizes import changes. The benefit is conditional on the connection capacity and the cost–ramp trade-off. Mode-constrained MILP improves planning exclusivity but increases computational effort and fallback frequency, without a substantial aggregate cost advantage in the jointly feasible cases. Further work should evaluate measured facility demand, job-level service requirements and independently calibrated forecasts.

---

## Internal integration notes (exclude from submitted manuscript)

Source: scripts/exp11b.py and scripts/exp12b.py; full evaluation run 52541281903, artifact 18155280546; figures run 52672618602, artifact 18208756956; docs/EXP12F_73DAY_REVIEW.md. Use figures 01–04 from EXP12G for cost–ramp trade-off, restricted-grid feasibility, shortage and matched solver differences. Preserve the existing bibliography and AI disclosure; reconcile equation numbering and existing claims against the original manuscript before replacing sections. Verify exact battery wear coefficient, dataset rights, validation-selection record and all figure captions before submission. This is a replacement-section draft, not a complete revised manuscript or an independent scientific approval.
