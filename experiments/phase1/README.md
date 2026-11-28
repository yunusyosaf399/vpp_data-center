# Phase 1 — Causal MPC and ingestion gates

Status: 15 synthetic 72-hour runs executed locally, test_phase1.py passed. NO raw empirical data ingested; HTTP requests failed at DNS resolution in the execution environment. No real workload adapter or deadline scheduler implemented. No RL training.

Run from this directory:
```sh
python -m pip install -r requirements.txt
python test_phase1.py
python mpc.py
```
mpc_results.json records actual results, with machine-precision SOC values rounded to the nominal bound when applicable. mpc.py regenerates full precision.

## Data gates
- OPSD hourly CSV: https://data.open-power-system-data.org/time_series/2020-10-06/time_series_60min_singleindex.csv ; uses documented DE-LU day-ahead prices, German solar profile and German load (regional PV proxy, not local measurements). 2019 chronological split. Hourly interval values repeated over four 15-minute intervals, not higher-frequency measurements; actual grid/PV values must not be exposed prospectively to a controller. Negative prices retained.
- NLR: https://data.openei.org/submissions/8651 and https://doi.org/10.7799/3025227 ; obtain raw trace metadata and independently construct normalized IT CSV with profile_id, source_group, split, interval_index (zero-based contiguous), it_kW and provenance (measured_node_scaled or modeled_IT). Confirm interval means, units, scaling factors and grouping in a source-level manifest. This adapter contract is not the raw NLR schema.
- Alibaba: https://github.com/alibaba/alibaba-lingjun-dataset-2023 ; job/worker metadata not power measurements or contractual deadlines. Need separate workload execution model.
- Do not mix profiles across groups, fabricate missing values or tile independent test periods. prepare.py ingests two local files separately, does not join them, produces SHA256 and training-only scales. Run python prepare.py --grid /path/to/OPSD.csv --it /path/to/normalized_it.csv --out processed. Tests use synthetic CSVs only. Group checks cannot detect mislabeled/duplicated source content; independent source audit needed.

## MPC protocol
Positive-tariff synthetic fixture inherited from phase 0. 4 MWh, 750 kW, 30–90% SOC, 95% efficiencies, 300 kW/interval ramp, no resets, terminal 55% and zero final power. Lexicographic minimum combined cap exceedance then tariff plus throughput cost. LP relaxation aborts if simultaneous charge and discharge is detected above 1e-6 kW. This formulation is NOT ready for negative tariffs: simultaneous import/export could be unbounded; require explicit exclusivity or a validated tariff formulation before using empirical prices. No hard grid cap: service slack allowed, so model does not certify network safety. The seasonal forecast uses observations available up to the current interval, otherwise persistence; no future actual net load. Current observation, announced event schedule and tariff known. Full foresight comparator uses identical horizon-end constraints. MPC enforces 55% terminal energy and zero terminal power at each rolling horizon end, which is conservative and can cause rebound; compare a reachability-based terminal constraint in the next phase. No empirical hyperparameter selection. Forecast future-mutation test confirms invariance for both methods at tested time.

## Findings
12-hour seasonal MPC shortfall 338.77/5607.18/783.19 kWh for reference/high/burst; full-information optimum 125.06/4681.38/749.06. Reference DR compliance 84.375%, but peak import 833.42 kW vs no-battery 634.04 kW. High-load DR compliance 0% despite partial energy shortfall reductions. Do not interpret synthetic findings as field evidence. Next: validated source adapters, physical grid cap/rebound formulation, deadline-aware workload scheduling, and scenario MPC before RL. No submission-ready novelty claims.
