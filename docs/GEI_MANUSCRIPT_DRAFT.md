# Economic and grid-demand trade-offs of coordinated workload and battery scheduling in GPU data centers under grid import constraints

**Original research — working manuscript, version 0.1, 5 December 2026. Not for submission yet.**  
Target: Global Energy Interconnection. Anonymous body; author information and declarations are maintained separately. All numerical findings refer to the immutable scientific run 47480627524-1; figure placeholders refer to the final polished figure package. This editorial status line is to be removed from the submission copy.

## Abstract
The integration of GPU-intensive computing with distributed energy resources creates opportunities for electricity-cost management, but cost-minimizing operation need not improve grid-facing demand or service reliability. This study develops a measurement-informed simulation of a GPU data center with photovoltaic generation, battery energy storage and thermal dynamics under grid import constraints. Empirical H100 and B200 training-session power measurements and historical German/Luxembourg electricity prices inform four synthetic annual workload scenarios. A causal rolling linear-programming controller coordinates temporal workload deferral and battery scheduling through a first-in-first-out deadline guard, exact lumped thermal replay and constrained battery execution. Its performance is compared with conventional dispatch, model predictive control, tabular and deep reinforcement learning, and perfect-foresight optimization references. Over a common 73-day exploratory evaluation at a 600 kW connection, coordinated flexible operation reduces the summed electricity-plus-wear objective across four alternative workloads by 7.05% relative to matched fixed-workload control and 10.97% relative to a price-threshold rule. However, the 95th-percentile absolute import ramp increases in every workload. At a 350 kW connection, total unserved energy decreases relative to the price rule, while the number of feasible cases falls from three to two. Compound engineering stresses and a short later-market replay reveal further reliability limitations. These results emphasize the distinction between economic load flexibility and grid-supportive operation; neither site-level validation nor universal reliability improvement is established.

**Keywords:** AI data centers; virtual power plant; workload flexibility; battery energy storage; grid import constraints; model predictive control

## 1. Introduction
The electrical demand associated with AI model training depends on hardware, model configuration and operating workload. Data center operators may be able to alter when energy is consumed by scheduling deferrable work, using on-site generation and dispatching storage. For the power system, however, the value of such operation depends not only on the energy bill but also on whether the facility respects its connection capacity and avoids abrupt changes in imported power. An economical policy that concentrates demand into inexpensive intervals can increase power ramps or exhaust the reserve required to cover unexpected demand.

Storage-supported data center energy management and workload coordination have been investigated in prior work [1–4]. More recent studies examine task-level deferral using traces, coupled electricity and computing capacity configuration, multi-timescale grid connection assessment, cross-site scheduling and ramp-aware AI/storage coordination [5–9]. These results motivate a comparison of cost-oriented operation and its grid-facing consequences, rather than a claim that combining data centers and batteries is novel. The present study does not estimate distribution-network capacity value, certify backup availability or model participation in an ancillary-service market.

This work addresses the following question: how does workload composition and bounded temporal deferral change operating cost, service feasibility, battery cycling and connection-point ramps under common import limits? Three contributions are developed. First, four synthetic facility-load scenarios are constructed from measured eight-GPU sessions, with explicit separation between empirical GPU power and assumed facility parameters. Second, a matched comparison of causal fixed and flexible scheduling is evaluated alongside storage controllers and reinforcement-learning baselines, with perfect-foresight models used only as idealized references. Third, the trade-offs between cost, reliability and quarter-hour ramps are quantified under deterministic perturbations and a short later-period price replay.

The evidence is exploratory. The evaluation period was reused during method development and flexibility configurations were selected retrospectively. The contribution is a transparent comparative investigation of operational trade-offs rather than an independently validated or universally superior scheduling algorithm.

## 2. Measurement-informed system model

### 2.1 Workload inputs and electricity prices
The GPU measurements originate from the publicly described training-session dataset and accompanying Scientific Data paper [10,11]. The dataset includes single-GPU workstation sessions and sessions on eight-GPU H100/B200 nodes. The present facility model uses 32 node sessions after byte-level duplicate removal and time-coverage checks. The recorded GPU channels are aggregated at node level; usable CPU power measurements were not available in the selected files. Session-energy integration accounts for valid adjacent time intervals and excludes excessive gaps. The smallest node-session coverage is approximately 896.72 s of the nominal 900 s duration. The normalized session means, rather than reconstructed continuous annual traces, form the empirical library.

The four combinations of hardware and diffusion/LLM workloads have the session mean GPU power distributions shown in Fig. 2. Table 1 provides the median values. Among 15 matched hardware/configuration pairs, the median increase in B200 GPU power relative to H100 is 29.10%. This is a power comparison, not an efficiency or throughput comparison.

Synthetic annual operating scenarios combine 64 active nodes during specified weekday daytime hours and 32 otherwise. The expected LLM share is either 25% or 75%. A seeded sampling procedure holds sampled session means over hourly blocks. The assumed non-GPU IT load is 30% of measured GPU load. Thus the modeled IT power is 1.3 times the sampled aggregate GPU power. Neither actual site-level demand nor job arrival traces are available to calibrate these assumptions.

Historical day-ahead Germany/Luxembourg prices are obtained from SMARD [12]. The annual series contains 35,040 quarter-hour values, aligned in UTC after explicit treatment of local daylight-saving changes. The annual interval starts run from 30 September 2025 21:00 UTC to 30 September 2026 20:45 UTC. Market prices are empirical; the annual workload, ambient temperature and local PV are synthetic. No national PV generation series is used as site-level PV output.

### 2.2 Facility and thermal dynamics
The IT and cooling components are coupled through a lumped thermal model. Let T denote modeled room temperature, T_a ambient temperature, P_IT IT electrical power, Q cooling thermal removal, C thermal capacitance and U_A envelope conductance. The governing equation is

C dT/dt = P_IT + U_A(T_a - T) - Q.    (1)

Inputs are piecewise constant within each 0.25 h interval. With a = exp(-U_A Δt/C), the exact temperature update is

T_(t+1) = a T_t + (1-a)[T_(a,t) + (P_(IT,t)-Q_t)/U_A].    (2)

C = 40 kWh/K, U_A = 2 kW/K and maximum cooling capacity 600 kW thermal are illustrative assumptions. The causal replay selects the nonnegative cooling required to approach 24 °C at the end of the interval, subject to capacity. A threshold of 27 °C is used for the modeled feasibility assessment, not as certification of actual rack inlet conditions. The coefficient of performance is an assumed ambient-dependent relation, clipped to [2,6]. Facility demand is

P_(fac,t) = 1.05 P_(IT,t) + Q_t/COP_t.    (3)

The additional 5% represents external auxiliaries outside the thermal zone. There is no additional fixed PUE multiplier. Ambient temperature and PV are deterministic seasonal and daily engineering profiles, not measured local weather. The single-zone model cannot resolve rack hotspots, humidity, coolant-loop dynamics or cooling performance during interruptions.

### 2.3 Battery and grid connection
Fig. 1 shows the coupled structure. The reference plant has 500 kWp synthetic PV and a 1 MWh battery with 250 kW charge/discharge capacity, 10–90% SOC limits and 95% charge/discharge efficiencies. Grid import is limited to 350 or 600 kW; export is prohibited. Let c_t and d_t be AC charging and discharging power, g_t grid import, k_t curtailed PV, u_t unserved facility power, and v_t available PV. The AC balance and stored DC energy evolution are

v_t + g_t + d_t = P_(fac,t) - u_t + c_t + k_t,    (4)

E_(t+1) = E_t + Δt(η_c c_t - d_t/η_d).    (5)

Executed actions respect power and SOC bounds and exclude simultaneous opposing battery flows and simultaneous import/curtailment. The horizon starts and ends at 100 kWh; charging is prohibited during the final 24 h in the causal dispatch. The economic objective, conditional on service feasibility, is

J = Σ_t Δt/1000 [λ_t g_t + w d_t/η_d],    (6)

where λ_t is the observed day-ahead price (EUR/MWh) and w = 20 EUR/MWh of discharged DC energy. This linear wear coefficient is assumed; it does not represent a calibrated degradation law. Negative market prices are retained. Capital cost, retail tariffs, demand charges, tax and reserve revenue are not modeled.

### 2.4 Fluid workload flexibility
Let A_t = f P^0_(IT,t) Δt represent arriving deferrable IT energy, where f is an assumed flexible fraction and P^0_IT is the original IT demand. Nondeferrable demand is (1-f)P^0_IT. The executed deferrable energy X_t is bounded by available queued work and execution headroom. The backlog obeys B_(t+1)=B_t+A_t-X_t. A first-in-first-out queue associates each arrival with a deadline D intervals after arrival, shortened at the horizon boundary. Due work is prioritized within available execution capacity. The effective IT power is

P_(IT,t) = (1-f)P^0_(IT,t) + X_t/Δt.    (7)

The execution ceiling is derived from the maximum pre-evaluation IT load, with the current baseline load accommodated when larger. This is an energy-equivalent fluid proxy, not a model of job completion, latency distributions, GPU allocation or checkpoint overhead. The flexible fraction and deadline are assumptions, not empirical estimates of task flexibility.

## 3. Control and evaluation

### 3.1 Causal joint scheduling
The main controller solves a linear program over an eight-hour horizon (32 intervals) and replans hourly. It uses the prior-week IT trajectory, prior-day prices and an approximate cooling multiplier based on historical COP. The first forecast interval is replaced by current observations. Synthetic PV is assumed known in advance. The LP schedules deferrable execution, charge, discharge, import and curtailment subject to cumulative workload availability/deadline and battery constraints. Shortage has a large penalty in the planning objective. The relaxed LP may propose opposing flows or actions inconsistent with realized demand; it is not a certified physically feasible joint MILP.

The execution layer applies a FIFO deadline guard, exact thermal replay using the realized interval conditions, and physical action projection. The projection clips requested battery power and prioritizes immediate grid-limit service where possible. Unserved energy is explicitly recorded when grid plus available battery and PV cannot satisfy facility demand. The thermal and workload trajectories are computed from requested execution and cooling; if electricity is insufficient they do not establish delivered compute or thermal safety. At the end of the evaluation, the queue is proactively cleared within available execution headroom. The controller records any residual backlog, overdue work or inventory mismatch.

The matched fixed variant uses f=0 and the same rolling controller. Selected flexible settings are f=0.30, four-hour deadline at 600 kW, and f=0.10, two-hour deadline at 350 kW. These settings were selected after inspecting the original evaluation, so the comparisons are exploratory. Other settings are retained in the archived ablation.

### 3.2 Reference controllers and learning
Fixed-IT reference methods include PV only, battery self-consumption, a price-threshold rule, a forecast-limited MILP MPC, tabular Q-learning and continuous-action Soft Actor-Critic (SAC). Thresholds and RL model selection use chronological training and validation partitions; all RL seed outcomes are retained. The fixed-load MILP oracle uses realized prices and demand for the full evaluation horizon and cannot be interpreted as a causal controller. The separate flexible MILP and LP relaxation also optimize cooling within a 27 °C bound; this expands the feasible set relative to the 24 °C causal thermostat. Their objective differences therefore combine information and thermal-policy advantages. Fixed-load oracle costs are not lower bounds for flexible-load operation.

### 3.3 Evaluation and metrics
Training, validation and test portions contain 219, 73 and 73 days, respectively. The main evaluation contains 7,008 interval starts from 19 July 2026 21:00 UTC to 30 September 2026 20:45 UTC. Reuse of this test period across development stages precludes an independent confirmation claim. At both grid limits the four workload cases are alternatives, not a simultaneous fleet. Summed cost is reported only when all included cases are feasible; matched deltas are restricted to pairs in which both cases satisfy the service conditions.

Feasibility requires zero unserved electricity within tolerance, no overdue work or terminal backlog, equal terminal SOC, and modeled temperature not above 27 °C. The grid metrics include peak and 95th-percentile import, curtailed PV, 95th-percentile absolute import ramp |g_t-g_(t-1)|/Δt, and equivalent full battery cycles (DC discharged energy divided by nominal battery capacity). Shifted IT energy is a conserved fluid proxy. Ramps characterize quarter-hour average changes, not frequency response. Seed variability is descriptive, conditional on shared traces and feasible seeds.

## 4. Results

### 4.1 Economic performance and service feasibility
At 600 kW all four matched joint fixed/flexible cases are feasible (Table 2, Fig. 3). The sum of energy-plus-wear costs falls from EUR 113,092.75 to EUR 105,117.36, a 7.05% reduction. Relative to the conventional price rule (EUR 118,069.48), the reduction is 10.97%. The forecast-limited fixed-IT MPC objective is EUR 111,110.38. The fixed-workload SAC and Q-learning objectives are EUR 125,468.39 and EUR 141,529.05, respectively. These are not evidence that RL outperforms optimization. The 600 kW heuristic flexible controller has zero reported unserved electricity but none of its four cases meet the full feasibility criteria; shortage alone is insufficient.

At 350 kW the selected joint flexible setting has two feasible cases of four, compared with three for joint fixed and three for the price rule. The sum of unserved energy decreases from 0.343052 MWh for the price rule to 0.063054 MWh for joint flexible. Relative to joint fixed (0.094117 MWh), shortage also decreases, but B200 with 25% LLM changes from feasible to infeasible. Consequently, lower summed shortage does not imply better case-level reliability. No all-case feasible cost comparison is reported for the restricted connection.

Figure 4 illustrates the first 48 h of one predefined B200 75% LLM trajectory under 600 kW and the 30%/4 h flexibility setting. It shows the movement of requested IT execution between intervals and the accompanying facility, grid and battery states. It is illustrative, not selected as proof of typical or optimal performance.

### 4.2 Grid-facing trade-offs
The matched 600 kW comparisons in Fig. 5 and Table 3 show that flexible operation increases the 95th-percentile absolute ramp for all four workloads. Peak import rises in three cases and remains at the 600 kW limit in the B200 75% LLM case. The summed battery equivalent cycles decrease from 294.64 to 254.30 (13.69%); the sum of shifted IT energy across the four alternatives is 163.96 MWh. The mean noncurtailed PV fraction changes from 94.21% to 94.07%. The results therefore support a cost and battery-cycling benefit, not a claim of peak shaving, ramp mitigation or increased renewable utilization. Across the full matched flexibility sweep, 27 of 40 pairs meet feasibility in both variants.

### 4.3 Perfect-foresight references
The flexible LP relaxations and MILP incumbents (Fig. 6) are available for all eight selected workload/grid configurations. At 600 kW the summed optimal LP relaxation objective is EUR 83,224.06 and the MILP incumbent is EUR 83,467.25, versus EUR 105,117.36 for the causal flexible controller. All MILP gaps are at most 0.5%. At 350 kW the MILP is feasible in all four scenarios, with a summed objective of EUR 92,250.33. The causal flexible controller remains feasible in two. The reference relaxes the causal cooling policy as well as providing perfect foresight. The difference cannot be attributed solely to imperfect forecasts or algorithmic quality.

### 4.4 Sensitivity and compound uncertainty
Individual engineering perturbations vary storage energy, PV rating, ambient conditions, COP, grid capacity and forecast bias. The compound assessment pairs fixed and flexible control under six deterministic settings at both reference capacities (Fig. 7). Of 96 scenarios, 68 are feasible; 32 of 48 fixed/flexible pairs are jointly feasible and all 32 have lower flexible cost. This conditional result does not establish a probability of economic improvement. In the severe 600 kW stress, fixed control is feasible in all four cases, while flexible control is feasible in three; the B200 75% LLM shortage is 0.515821 MWh. In the severe 350 kW stress, only one case per method is feasible, and summed shortage increases from 60.5724 MWh (fixed) to 62.2064 MWh (flexible). These cases identify potential failure mechanisms under the assumed joint perturbations.

### 4.5 Later-period price replay and numerical audit
The later price file contains 1,056 quarter-hours, 96 of which have invalid prices. No missing values are imputed. A contiguous five-day evaluation (480 intervals, 22 November 2026 23:00 to 27 November 22:45 UTC interval starts) uses one day of warmup. The IT persistence lag is modified to one day because of the short contiguous history. At 600 kW, all four fixed and flexible cases are feasible; summed cost decreases from EUR 24,824.40 to EUR 24,355.39 (1.89%). At 350 kW, two fixed and one flexible case are feasible; summed shortage decreases from 0.776794 to 0.684040 MWh (Fig. 8). The later market prices do not provide independent facility validation: the same GPU library and synthetic facility inputs are reused and the replay was not prospectively blinded.

The physical audit covers 48 joint-control scenarios, of which 34 satisfy the feasibility criteria. Maximum audited bus, SOC and queue residuals are 1.99e-13 kW, 1.49e-13 kWh and 3.78e-12 kWh respectively; terminal SOC error is zero. Thermal residuals are recorded rather than independently recomputed. The reproducibility audit hashes 168 files. Across training seeds, Q-learning is feasible in 21/24 and SAC in 35/40 seed-case evaluations; every seed fails the B200 75% LLM case at 350 kW. These counts characterize the archived runs, not independent statistical replicates.

## 5. Discussion
The matched comparison distinguishes three outcomes that should not be conflated: lower operating cost, reliable service, and favorable grid-facing demand. The first follows from the modeled price opportunities and bounded workload rescheduling. It is accompanied by fewer battery equivalent cycles in the four feasible 600 kW comparisons. However, workload accumulation and battery charging can concentrate import into economically attractive intervals. The observed increases in quarter-hour ramp and peak show why an energy-only objective does not guarantee a grid-supportive schedule. A future design should explicitly account for connection-point ramp or peak constraints, reserve adequacy and the reliability value of timely execution.

At 350 kW, the same flexibility mechanism can reduce the severity of a shortage while creating a new infeasible workload case. The oracle shows that service is possible in the modeled problem under its expanded assumptions, but the causal policies do not guarantee it. This distinction matters for interpreting a virtual power plant in an infrastructure context: an operational model with no network representation cannot establish system-wide security or ancillary-service capability.

The main limitations are the small empirical GPU-session library, absence of valid CPU power in the selected records, synthetic annual workloads, uncalibrated facility and weather parameters, and fluid rather than job-level flexibility. The retrospective setting selection and reused test period limit generalization. The short later market replay uses different persistence and shares the empirical workload library; the compound stresses are deterministic, not probabilistic. Storage wear and operating cost are illustrative, excluding capex and network charges. Comparison with the idealized flexible oracle is affected by its different cooling policy. No claims of measured site validation, real savings, carbon mitigation, throughput improvement or independent statistical significance are justified.

## 6. Conclusions
A measurement-informed data center model with coordinated workload and battery scheduling was evaluated under two grid import limits. For the four modeled 600 kW alternatives, the selected flexible controller reduces the summed energy-plus-wear objective by 7.05% relative to matched fixed control, while increasing the 95th-percentile absolute grid ramp in each case. At 350 kW, the aggregate shortage decreases but the number of feasible cases falls. Compound stresses and later-period price replay reproduce the need to evaluate feasibility separately from economics. These results indicate that economically useful workload flexibility does not automatically deliver favorable grid demand or reliable service. A next stage should test explicitly ramp-aware and reserve-aware policies with independent workload/weather evidence and job-level service constraints.

## References — working DOI list
The prior targeted literature review used abstracts and available previews; confirm full bibliographic metadata and complete full-text appraisal before final submission.

[1] Optimal operation of Internet Data Center with PV and energy storage type of UPS clusters. Global Energy Interconnection (2024). https://doi.org/10.1016/j.gloei.2024.01.006  
[2] Scheduling IDC-based virtual power plants considering backup power. Electric Power Systems Research (2024). https://doi.org/10.1016/j.epsr.2024.110673  
[3] Data center and load aggregator coordination towards electricity demand response. Sustainable Computing: Informatics and Systems (2024). https://doi.org/10.1016/j.suscom.2024.100957  
[4] Assessing the capacity value of demand flexibility from aggregated small Internet data centers in power distribution systems. Global Energy Interconnection (2025). https://doi.org/10.1016/j.gloei.2024.08.013  
[5] Data center workload flexibility for power system demand response: Evidence from Alibaba traces. IJEPES (2026). https://doi.org/10.1016/j.ijepes.2026.111940  
[6] Capacity optimization of data center microgrid coupling computing-power and electricity consumption. Global Energy Interconnection (2026). https://doi.org/10.1016/j.gloei.2026.06.003  
[7] Co-Located AI data centers, hydrogen production, and battery storage: a multi-timescale grid-connection assessment. Global Energy Interconnection (2026). https://doi.org/10.1016/j.gloei.2026.08.002  
[8] Collaborative optimization of multi-data centers energy system and energy storage scheduling strategy based on load migration. Energy and Buildings (2026). https://doi.org/10.1016/j.enbuild.2026.118451  
[9] Risk-aware coordinated scheduling of battery storage and AI data centers with decoupled multi-layer AI workload models. Applied Energy, available preview (2026; 2027 issue). https://doi.org/10.1016/j.apenergy.2026.128836  
[10] Elsayed AAE, Al-Obaidi AA, Farag HEZ. Characterization of high-resolution AI data center training workloads on single and multiple GPU nodes. Scientific Data 13 (2026), 1268. https://doi.org/10.1038/s41597-026-07496-6  
[11] Elsayed AAE, Al-Obaidi AA, Farag HEZ. High-resolution-AI-Data-Center-Training-Workloads-Dataset. Figshare (2026). https://doi.org/10.6084/m9.figshare.31654879.v1  
[12] Bundesnetzagentur | SMARD.de. Market data downloads, Germany/Luxembourg day-ahead prices. https://www.smard.de/en/downloadcenter/download-market-data/

## Editorial assembly notes (remove before submission)
Insert Tables 1–3 from GEI_MANUSCRIPT_TABLES.md and Figures 1–8 from the polished figure package. Add verified algorithm references (SAC, Q-learning, LP/MILP), final citation formatting, author-approved data availability and other declarations. No author identities, funding or conflicts have been invented. Use a separate title page and current journal Word template; do not submit this Markdown draft. Rights conflict on GPU data (Figshare CC BY versus GitHub CC BY-NC-ND) and SMARD wholesale price licensing remain unresolved. Do not republish source data or submit figures until clarified. See GEI_MANUSCRIPT_PREFLIGHT.md.