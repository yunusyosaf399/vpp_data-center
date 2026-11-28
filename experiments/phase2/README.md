# Phase 2: deadline-aware computing and battery flexibility

Status: 24 corrected synthetic development runs executed with NumPy 2.3.5, SciPy 1.17.0. Aggregate replay and forecast-mutation checks passed. No measured job trace or empirical grid source was available; not publication evidence.

## Reproduce
From this directory:
```sh
python -m pip install numpy==2.3.5 scipy==1.17.0
python workload.py
python audit.py
```
The simulator writes full-precision results.json and traces.json. summary.csv is the locally executed 24-run summary rounded to six decimal places. Mode A is no controller despite the mpc label; B battery only; C compute only; D joint. Oracle sees all arrivals and net demand; MPC sees current releases, lagged IT/PV observations, and announced tariffs/events. Future predicted arrivals enter as fixed immediate load in its horizon, not schedulable jobs. Peak weight 1 EUR/kW is an illustrative secondary objective coefficient, not an observed demand tariff. Reported cost excludes that penalty and includes energy and throughput charge. The different LP basis/forecast decomposition can change secondary metrics relative to Phase 1, even where primary objective matches.

## Model
Three-day fixture inherited from Phase 1; same 72h total IT energy in reference and burst. Preemptible divisible work measured in equivalent IT kWh; 20% nominal flexible admissions until the last 15 intervals, which must execute immediately to avoid admitting work with deadlines outside the study. Each admitted cohort has 16 execution intervals, 850 kW IT and 220 kW flexible capacity. 4 MWh/750 kW battery, 30–90% SOC, initial and terminal 55%, 300 kW ramp, 95% efficiencies, zero final power. 12h MPC, lexicographic service shortfall then energy/throughput cost plus optional peak term and tiny early-execution tie-break. No simultaneous charge/discharge or import/export above tolerance accepted. Grid import limits are soft, not physical feeder ratings. No formal recursive feasibility guarantee, no thermal dynamics, no actual SLA, no nonlinear server efficiency, positive synthetic tariffs only.

## Failure and correction
First run with clipped deadlines failed in high-load C MPC at interval 283 (HiGHS model_status infeasible) after 12 configurations. Multiple future arrivals shared compressed end-of-study deadlines not anticipated by causal controller. Corrected by admitting only cohorts whose full 16-slot window lies inside the study; all later work is immediate, not discarded. Applied consistently to all configurations and reran all 24. This was a development-set correction; subsequent empirical held-out studies must freeze admission policy in advance, use carryover queues or a settlement period. Actual flexible energy is 5656.441064 kWh reference/burst and 7636.195437 kWh high load (about 19.02% of total), not exactly 20% over the full horizon.

## Findings and limits
Reference B/D MPC combined shortfall 338.77/239.81 kWh; burst 783.19/713.55; high load 5604.76/5713.87. High load joint improves DR shortfall but worsens non-DR shortfall. Peak-aware joint reduces realized peaks versus unpenalized joint (815.54 to 606.11; 1215.78 to 875.12; 830.17 to 667.89 kW) at a shortfall/cost tradeoff. Joint full-foresight primary optimum is lower than both single-resource optima, not proof of superadditivity or real-world benefit. All 24 runs preserve work, satisfy simulated deadlines and battery constraints, and return to 55% SOC; no claim of field SLA or UPS reliability. Future work: actual trace adapter, job-specific deadlines, robust terminal/queue constraints, uncertainty, hard interconnection limit with explicit infeasibility and negative-price-safe optimization before RL.
