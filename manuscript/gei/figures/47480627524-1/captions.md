# Main manuscript figures

**Fig01.** Measurement-informed synthetic demand and causal joint scheduling. The rolling LP uses historical forecasts and observed states; FIFO and physical projection constrain executed requests. Thermal and work outcomes are conditional on supply adequacy.

**Fig02.** Session-level mean GPU board power from 32 measured H100/B200 node sessions. Points denote configurations and horizontal black lines denote medians. These are not facility-power observations. Source: Elsayed et al., doi:10.6084/m9.figshare.31654879; redistribution rights require clarification.

**Fig03.** Aggregate cost at 600 kW is shown only when all four alternative workload scenarios are feasible; 350 kW shortage is summed over all scenarios. Labels give feasible counts out of four. The heuristic flexible case at 600 kW is infeasible because of workload constraints despite zero electricity shortage. Fixed-IT MILP differs in workload flexibility.

**Fig04.** First 48 h of the 73-day evaluation, B200 75% LLM, 600 kW, 30% flexible IT and 4 h deadline. Window chosen by fixed position, not best performance. Requested facility demand and grid import are shown alongside IT scheduling and stored battery energy.

**Fig05.** Matched feasible fixed and 30%/4 h flexible cases at 600 kW. Ramps are calculated from successive 15-min averages. PV utilization is noncurtailed generation, not evidence of renewable battery discharge. All four alternatives show higher P95 ramps with flexible operation.

**Fig06.** Perfect-foresight LP and MILP optimize cooling up to 27°C; the causal controller targets 24°C. Thus the benchmark has an expanded feasible set. Crosses mark infeasible causal cases (not zero cost). Eight MILP incumbents have relative gaps at most 0.5%.

**Fig07.** Aggregate shortage and feasible case counts for six deterministic stress environments, fixed and flexible control. Ref. = reference; Under/Over = forecast biases; Hot/PV = hot and low PV; Grid = grid and forecast stress; Severe = compound stress. Grid ratings identify reference regimes; actual capacity is reduced in Grid and Severe. Panels (a) and (b) have different scales. Cost comparisons are confined to jointly feasible pairs and tabulated separately.

**Fig08.** Five-day later SMARD price replay, 22–27 November 2026 UTC. Daily instead of weekly IT persistence is used due to missing price observations. Synthetic demand derives from the same empirical session library; no independent measured facility validation.
