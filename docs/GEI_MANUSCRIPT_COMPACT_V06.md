# Economic and grid-demand trade-offs of coordinated workload and battery scheduling in GPU data centers under grid import constraints

**Compact author-review edition v0.6; 9 December 2026. Not submission-cleared.** Preserves the full v0.5 manuscript and all frozen evidence; original artwork numbering is mapped to the main and supplementary labels during assembly.

## Abstract
Cost-oriented workload deferral can increase data center import ramps despite reducing electricity costs. This study evaluates grid-aware workload and battery coordination using 32 measured eight-GPU training sessions, German/Luxembourg day-ahead prices and synthetic facility, photovoltaic and thermal profiles. An hourly rolling linear program penalizes absolute import changes, with deadline-aware execution and physical battery-action projection. A fixed 440 kW information technology (IT) capacity proxy and validation-selected ramp penalty are evaluated at 350 and 600 kW import limits. Across four alternative 73-day workloads at 600 kW, the ramp-aware controller with 30% flexibility and a four-hour deadline reduces summed energy-plus-wear cost by 8.39% and mean 95th-percentile (P95) absolute import ramp by 57.63% relative to fixed-IT cost-only control. Relative to flexible cost-only control, mean ramp falls 77.12% at a 3.26% cost premium; relative to fixed-IT ramp-aware control, cost falls 10.12% but mean ramp rises 31.18%. At 350 kW with 10% flexibility, ramp-aware dispatch improves feasibility from two to three of four cases and reduces summed shortage by 80.05% versus flexible cost-only dispatch. In 24 new 28-day synthetic workload realizations, both metrics improve in 21 cases relative to fixed-IT cost-only control, but only one relative to fixed-IT ramp-aware control. Numerical audits and corrected perfect-foresight references support the modeled results. Reused market dates and synthetic facility assumptions limit the conclusions to exploratory operational trade-offs.

**Keywords:** AI data centers; workload flexibility; battery energy storage; grid import constraints; ramp-aware scheduling; model predictive control

## 1. Introduction
Artificial intelligence (AI) training changes the electricity demand of data centers. Deferring computation and dispatching batteries can exploit low-price periods, but concentration of demand can increase connection-point peaks or ramps and compromise service. The economic value of flexibility must therefore be considered alongside its grid-facing consequences.

Prior studies coordinate photovoltaic (PV) generation and aggregated uninterruptible power supplies under backup requirements [1,2], integrate job-level quality-of-service and aggregator decisions [3], and quantify distribution-network capacity value under participation uncertainty [4]. Task-level deferral informed by Alibaba traces [5], robust computing/energy capacity sizing [6], multi-timescale connection assessment [7] and inter-site migration [8] address different aspects of flexibility. Xie et al. [9] combine hierarchical AI workload and battery scheduling with fast ramp-risk management. The present study does not reproduce these algorithms, estimate network capacity value or certify outage backup; its quarter-hour import changes cannot represent sub-second electrical dynamics.

The contribution is a controlled comparison, not a new optimization algorithm. First, measured GPU session power informs four synthetic facility loads, with assumptions separated from empirical inputs. Second, historical cost-oriented scheduling and corrected idealized optimization references identify limitations of flexibility under grid constraints. Third, a complete two-factor comparison separates temporal flexibility and a validation-selected ramp penalty at common IT capacity and price information, including frozen-policy robustness and explicit infeasible cases. The shared evaluation market was reused during development, so the results are exploratory.

## 2. Measurement-informed system model

### 2.1 Workload and prices
The graphics processing unit (GPU) data [10,11] include workstation and eight-GPU H100/B200 sessions. After duplicate removal, 32 node sessions provide the empirical library (Fig. 1 and Table 1). Integration uses valid adjacent intervals, excluding excessive gaps; minimum node-session coverage is 896.72 s of a nominal 900 s. The node recordings have a nominal 20 ms sampling interval, but only normalized session means are replayed. CPU measurements are unavailable. The median B200 increase over H100 across 15 matched configurations is 29.10% in GPU power, not efficiency or throughput. All 95 GPU CSV paths (72 unique sessions) were matched by SHA-256 and length to Figshare version 1, file ID 62953543; content identity does not confer redistribution permission.

Synthetic demand samples session means in hourly blocks, with 64 active nodes during local weekday 08:00–18:00 and 32 otherwise; expected large language model (LLM) shares are 25% or 75%. A 30% non-GPU IT overhead is assumed. The four hardware/mix cases are alternative facilities. The German/Luxembourg day-ahead price series [12] contains 35,040 quarter-hour intervals from 30 September 2025 21:00 to 30 September 2026 20:45 UTC after daylight-saving alignment. Prices are historical; annual workload, local PV and ambient temperature are synthetic. No site calibration is available.

[[FIG:2]]
[[TABLE:1]]

### 2.2 Thermal and electrical system
A single-zone thermal model relates room temperature T, ambient T_a, IT power P_IT, thermal removal Q, capacitance C and envelope conductance U_A:

C dT/dt = P_IT + U_A(T_a - T) - Q.    (1)

With piecewise constant inputs, interval Δt = 0.25 h and a = exp(-U_A Δt/C),

T_(t+1) = a T_t + (1-a)[T_(a,t) + (P_(IT,t)-Q_t)/U_A].    (2)

Illustrative parameters are C = 40 kWh/K, U_A = 2 kW/K and cooling capacity 600 kW thermal. A causal thermostat targets 24 °C; the feasibility threshold is 27 °C. Coefficient of performance (COP) is clip(3.5 − 0.06(T_a − 20), 2, 6). External auxiliaries are 5% of IT power:

P_(fac,t) = 1.05 P_(IT,t) + Q_t/COP_t.    (3)

The facility includes deterministic 500 kWp PV and a 1 MWh battery rated at 250 kW, with 10–90% state of charge (SOC) and 95% charging/discharging efficiencies. Grid import is limited to 350 or 600 kW; export is prohibited. Let c_t,d_t,g_t,k_t,u_t,v_t denote AC charge, discharge, import, PV curtailment, unserved facility power and available PV, respectively, in kW. Stored energy E_t is in kWh.

v_t + g_t + d_t = P_(fac,t) - u_t + c_t + k_t,    (4)

E_(t+1) = E_t + Δt(η_c c_t - d_t/η_d).    (5)

Executed actions exclude opposing battery flows and simultaneous import/curtailment. SOC starts and ends at 100 kWh; final-day charging is prohibited and greedy discharge is applied. Economic cost conditional on feasibility is

J = Σ_t Δt/1000 [λ_t g_t + w d_t/η_d],    (6)

with actual price λ_t in EUR/MWh and assumed linear wear w = 20 EUR/MWh discharged DC energy. Negative prices are retained; tariffs, capital costs, demand charges, tax and reserve revenue are excluded. Supplementary Table S5 distinguishes measured and assumed parameters.

### 2.3 Workload flexibility
For original IT power P^0_IT and assumed flexible fraction f, newly released deferrable work is A_t = f P^0_(IT,t) Δt in kWh. Backlog satisfies B_(t+1)=B_t+A_t-X_t, where X_t is executed flexible energy. A first-in-first-out (FIFO) queue assigns deadlines D intervals after release, truncated at the horizon boundary. Scheduled IT power is

P_(IT,t) = (1-f)P^0_(IT,t) + X_t/Δt.    (7)

The revised comparison fixes IT capacity at 440 kW (110% of the maximum training-prefix IT demand across four cases, rounded up to 10 kW). Mandatory overload invalidates feasibility. This fluid energy proxy does not represent job completion, checkpoint costs, latency or GPU allocation. The flexible share and deadline are engineering assumptions.

## 3. Control and evaluation

### 3.1 Grid-aware rolling scheduling
An hourly linear program (LP) plans 32 quarter-hours. IT uses previous-week persistence; ambient and COP use previous-day persistence, with current observations replacing the first forecast step. Deterministic PV is assumed known. Under the delivery-day assumption, prices for the current local delivery day are known from midnight; later-day prices use previous-day persistence. This is not a reconstruction of auction publication timestamps or actual market settlement. Forecast facility power uses scheduled IT multiplied by 1.05 + 1/COP_i, plus max(−P_mandatory,i, 2(T_a,i − 24))/COP_i. Actual thermal replay uses (2)–(3).

J_plan = J + shortage penalty + α Σ R_i + β Σ P_i + γ Σ S_i + tie-break terms.    (8)

The shortage penalty is EUR 1,000,000/MWh; tie-breaks are EUR 10^-5 per kW charged and −10^-6 per kWh executed per interval. For pending work W, cumulative releases and energy due D_i, enforce

D_i ≤ Σ_(j=0)^i X_j ≤ W + Σ_(j=0)^i A_j.    (9)

Execution is bounded by available work and nonnegative IT headroom. Nonnegative auxiliary variables satisfy R_i ≥ ±(g_i−g_(i−1)), P_i ≥ g_i−0.9G_max and S_i ≥ E_res−E_i for the combined policy. Initial ramp anchoring uses previous realized import (prior net-demand proxy at the first step). The reserve target is minimum SOC plus 25% usable capacity, disabled in the last day. The terminal planning window constrains SOC and clears all available work. Five variants use persistence cost-only, delivery-day cost-only, delivery-day ramp coefficients 0.005 or 0.02 EUR/kW change, and the combined variant (0.02 ramp, 0.05 EUR/kW interval peak excess, 0.01 EUR/kWh interval reserve deficit). These are soft penalties, not market charges or hard ramp guarantees, and are excluded from J.

The relaxed LP can request incompatible flows. At each actual quarter-hour, append arrivals; execute within backlog and IT headroom, prioritizing due work. If planning fails, request current arrivals and zero battery power; in the final deadline window request all headroom. Compute exact thermostat response, then project battery requests onto physical bounds with immediate shortage mitigation and final-day discharge. Record import, shortage, temperature, SOC and queue; replan after four steps. Independent postprocessing reconstructs electrical, thermal and workload balances. During shortage, temperature and execution are conditional on requested power, not delivered computing or cooling.

### 3.2 Historical comparisons and corrected references
Historical cost-oriented dispatch uses the same eight-hour rolling horizon with prior-day prices, an approximate cooling multiplier without envelope offset and a dynamic IT ceiling that accommodates larger realized baseline demand. Baselines include PV only, self-consumption, price rule, fixed-load model predictive control (MPC), Q-learning [13] and Soft Actor-Critic (SAC) [14]. These are implemented comparisons, not an isolated test of learning algorithms. Detailed settings and historical outcomes are retained in the supplement.

The corrected full-horizon mixed-integer linear program (MILP) enforces binary battery mode z_t and grid mode y_t: 0 ≤ c_t ≤ (1−z_t)P_max, 0 ≤ d_t ≤ z_tD_max,t, 0 ≤ g_t ≤ y_tG_max,t and 0 ≤ k_t ≤ (1−y_t)K_max,t. Bounds D_max,t,G_max,t,K_max,t are derived from load/PV envelopes. Also d_t ≤ P_fac,t−v_t+(1−z_t)K_max,t. Final 96 intervals require no charge and discharge equal to the minimum of rating, positive net demand and available AC discharge power above minimum SOC; selector binaries enforce the active branch. Shortage is prohibited. The LP relaxation relaxes these binary modes and is a lower-bound reference, not dispatch. The expanded thermal model permits 18–27 °C without terminal temperature equality; the matched variant uses the causal 24 °C thermostat only when initial temperature and cooling bounds certify affine equivalence. Historical dynamic-capacity oracle costs are not bounds for the revised fixed-capacity controller.

### 3.3 Evaluation
Chronological training, validation and test periods contain 219, 73 and 73 days. The 7,008-interval test starts on 19 July 2026 21:00 UTC and ends on 30 September 2026 20:45 UTC. Each revised grid limit uses common settings 0%, 10%/2 h and 30%/4 h. Validation compares 64 combinations (four delivery-day policies, four workloads, two limits, two nonzero flexibility settings). Select one candidate lexicographically by maximum feasible count, minimum total shortage, maximum jointly feasible baseline pairs, minimum equal-weight mean of relative feasible cost and P95 ramp ratios, then name. Retain all 120 test cases.

Feasibility requires zero shortage, overdue energy, terminal backlog, terminal SOC error and mandatory overload within 10^-5 in native units, and temperature ≤27 °C plus tolerance. Independent residuals must be <10^-4 in native units. P95 absolute ramp is the percentile of |g_t−g_(t−1)|/Δt excluding the initial boundary; it does not measure frequency response. Costs are summed only over all-feasible alternative workloads; paired contrasts require both cases feasible. Numerical audits establish model consistency, not physical calibration.

The frozen selected policy and cost-only comparator are additionally tested over the first 28 days of the same test market, with seven days of history. Three predeclared seeds and two workload profiles produce 24 realizations; both limits and three flexibility settings with two policies yield 288 evaluations. The synchronized profile uses hourly resampling and 32/64 active nodes. The bundled staggered profile adds 0–45 min phase offsets, 35% shared-type draw probability and inactive-node standby equal to 10% of hardware median GPU session power. This is a synthetic sensitivity using the same session library, prices, weather and PV; no retuning or independent empirical holdout is claimed.

## 4. Results

### 4.1 Historical evidence and corrected benchmark
At 600 kW all four historical joint fixed/flexible cases are feasible, with summed cost EUR 113,092.75 versus 105,117.36 (−7.05%); P95 ramps rise in every case. At 350 kW, feasibility decreases from three to two cases despite reduced shortage (0.094117 to 0.063054 MWh). Fixed-load learning baselines do not outperform the stronger conventional controllers. Historical settings were selected retrospectively and use different flexibility at each limit; the supplementary results retain all failures and comparisons, including deterministic stresses and later five-day price replay.

The corrected benchmarks (Fig. 2) produce 16 optimal LP relaxations and 15 audited MILP incumbents, with maximum incumbent gap 0.299%. At 600 kW, summed costs are EUR 89,961.48 (expanded thermostat range), 95,231.04 (matched thermostat) and 105,117.36 (historical causal). All eight thermostat certificates pass. At 350 kW the expanded model is feasible in four cases; B200 with 75% LLM and 10%/2 h is infeasible under the matched MILP despite a feasible LP relaxation (solver status infeasible, not timeout). Perfect foresight alone does not ensure modeled feasibility. The original flexible oracle allowed simultaneous import/curtailment and had different terminal/thermal conventions; its costs are superseded. Differences cannot be attributed solely to forecast information. Independent audits reconstruct 48 historical causal trajectories (34 feasible) and all 15 incumbents; historical maximum AC, SOC, temperature, queue and deadline residuals are 1.99e-13 kW, 1.49e-13 kWh, 7.11e-15 °C, 8.00e-10 kWh and 6.55e-10 kWh.

[[FIG:6]]

### 4.2 Complete grid-aware factorial comparison
Validation selects the 0.02 EUR/kW ramp-only candidate (16/16 feasible, no shortage, normalized score 0.646 versus 0.662 for combined peak/reserve). All four 600 kW workloads are feasible for every revised policy and flexibility setting. Table 2 and Fig. 3 compare both control factors at 0% and 30%/4 h. Relative to fixed-IT cost-only, selected flexible ramp-aware operation lowers summed cost by 8.39% and mean P95 ramp by 57.63%. Against flexible cost-only, ramps decline by 77.12% for a 3.26% cost premium; case-wise ramp reductions are 70.98–81.90%. Against fixed-IT ramp-aware, flexible operation lowers cost by 10.12% but raises mean P95 ramp by 31.18%; all four costs decrease and all four ramps rise. These contrasts are ratios of aggregate cost or mean ramp, not mean relative pair changes. The complete comparison avoids attributing the two-factor benefit to flexibility alone. Delivery-day rather than persistence prices reduce 600 kW flexible cost-only cost from EUR 102,270.44 to 97,091.32 under otherwise matched conditions.

[[TABLE:4]]
[[FIG:9]]

At 350 kW and 10%/2 h, selected ramp-aware dispatch improves feasibility from 2/4 to 3/4 relative to flexible cost-only; shortage decreases from 0.105957 to 0.021137 MWh. All 30%/4 h cases remain infeasible across every policy. Selected and cost-only shortages at that setting are 0.145916 and 0.563892 MWh; maximum selected interval deficit is 228.54 kW. Numerical queue, thermal and terminal checks pass in the four selected failures, but cannot establish delivered service under shortage. Supplementary Tables S3 and S6 retain all common configurations and service diagnostics. At 600 kW, 30%/4 h selected dispatch has zero fallback intervals, maximum per-case P95 solve time 9.39 ms on the workflow runner, and 2,128 battery-request overrides in 28,032 intervals. Four fallback intervals occur across all 120 cases. Timing is descriptive. Maximum reconstructed AC, SOC, temperature, thermal energy, queue and deadline residuals are 1.14e-13 kW, 5.68e-14 kWh, 1.78e-15 °C, 1.28e-13 kWh, 1.08e-9 kWh and 7.28e-10 kWh, respectively.

### 4.3 Frozen-policy robustness
All 288 evaluations complete. At 600 kW, all 24 realizations per setting/policy are feasible. Figure 4 and Supplementary Table S4 compare the selected 30%/4 h policy against three references. Against fixed-IT cost-only, mean paired cost change is −8.30% (−12.12% to +1.15%) and mean paired ramp change −53.50% (−68.50% to −41.27%); both improve in 21/24. Against flexible cost-only, mean cost increases 5.10% and ramp falls 76.12%. Against fixed-IT ramp-aware, all costs fall (mean −10.88%) but ramps increase in 23/24 (mean +34.74%); only one pair improves both. These are means of paired percentages, distinct from the aggregate ratios above.

At 350 kW, 10%/2 h feasibility increases 10/24→24/24 and shortage decreases 0.319822→0 MWh. For 30%/4 h, feasibility rises 0/24→22/24 and shortage falls 1.598647→0.006910 MWh (Table 3). No matched flexible cost-only cost comparison is eligible at the latter setting. The shorter horizon and new draws do not eliminate the longer evaluation failures. Maximum reconstructed AC, SOC, temperature, thermal energy, queue and deadline residuals are 1.14e-13 kW, 5.68e-14 kWh, 1.78e-15 °C, 1.28e-13 kWh, 3.30e-10 kWh and 1.53e-10 kWh, respectively.

[[FIG:10]]
[[TABLE:5]]

## 5. Discussion
The matched comparison reveals an economic–ramp trade-off: flexibility expands scheduling opportunities, while a ramp penalty mitigates the associated import concentration. A modest cost premium relative to flexible cost-only control suppresses ramps and retains a cost advantage over fixed-IT cost-only control. Fixed-IT ramp-aware control remains smoother but more expensive. Neither ramp-aware configuration universally dominates the other, and the discrete weight choices do not define an exact Pareto frontier. The finding is consistent with objective-specific flexibility and peak-creation risks discussed by Yang et al. [15]; peak power and P95 ramp are distinct metrics. Wang et al. [16] reshape LLM power through GPU reallocation and frequency control with computational-performance constraints; our conserved energy backlog cannot guarantee conserved training iterations. No head-to-head algorithm superiority is established.

Restricted-grid failures show that greater modeled deferrability need not increase reliability. The corrected matched oracle infeasibility depends on the entire modeled constraint set, not proof of a physical facility limit. The short robustness horizon gives terminal battery behavior greater relative weight; differences in reliability cannot be attributed to one factor alone.

Limitations include the small device-level library, unavailable CPU data, synthetic node activity, local PV and ambient, uncalibrated cooling and battery wear, assumed IT ceiling and workload flexibility, no measured job-level service or checkpoint overhead, and no prospective independent market or facility test. Reused market dates and correlated synthetic traces prevent treating cases as independent field observations. A single-site model omits network constraints, real settlement, backup adequacy, frequency, harmonics and ancillary-service revenue. Independent workload, weather, market and job-level evaluation remains necessary. The source and numerical archives retain chronological trajectories, seeds, dependency versions and hashes; an anonymous data-access arrangement and rights clearance require author approval.

## 6. Conclusions
Under the modeled 600 kW connection and shared 73-day evaluation, selected 30%/4 h ramp-aware scheduling lowers cost by 8.39% and mean P95 ramp by 57.63% against fixed-IT cost-only dispatch. It also lowers cost relative to fixed-IT ramp-aware control, but at higher ramps; the benefit against flexible cost-only is lower ramps at a cost premium. New synthetic realizations support this conditional trade-off, not universal dominance. At 350 kW, 10% flexibility with ramp-aware control improves shortage and case-level feasibility, while higher flexibility remains infeasible in the longer evaluation. Corrected references and independent numerical audits strengthen model transparency without establishing field-validated performance.

## Declaration of generative AI and AI-assisted technologies in the manuscript preparation process
ChatGPT assisted with Python simulation and analysis code development, debugging workflows, literature organization and drafting. Numerical outputs derive from executable simulation and optimization code. The authors must independently verify implementation, data, figures, interpretations and the disclosure before submission.
