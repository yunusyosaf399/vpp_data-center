# GEI research rebuild — development protocol, v0.1

## Status and reproducibility
The starting repository held only README.md. No original code, source traces, or learned checkpoints were available. Phase 0 is a deterministic synthetic numerical fixture, NOT evidence of field performance. Do not cite its output as measured data. No manuscript or author-identifying files are stored here. All parameters in this fixture are illustrative.

Run from the repository root:
```sh
node experiments/phase0/pilot.cjs
python -m pip install numpy scipy
python experiments/phase0/continuous_check.py
```
The JavaScript dynamic program and causal rule were executed in the JavaScript runtime; the independently implemented Python LP was executed locally with SciPy 1.17.0. JSON outputs are committed alongside the scripts. The DP uses a 25 kWh internal-energy grid, not a continuous optimum; the independent LP relaxes simultaneous charging/discharging, and the second-stage solutions exhibited no simultaneous charging/discharging above 1e-6 kW. The optimum claim is numerical and limited to this fixture, with a 1e-6 kWh allowance in the secondary optimization.

## Research question and design (proposed, not validated)
Quantify deliverable grid flexibility under workload deadlines, protected UPS reserves, and interconnection constraints. Compare (i) no flexibility, (ii) battery-only rules, (iii) workload-only, (iv) joint deterministic MPC, (v) scenario MPC, (vi) candidate RL with identical constraints, and (vii) perfect-information optimization. Do not retain RL as the principal contribution unless there is demonstrable incremental benefit. Do not assert novelty before completing the literature comparison.

Phase 0 objective is lexicographic: minimize total DR and non-event import-limit exceedance energy, then energy tariff plus throughput charge. A nonzero optimum in the continuous fixture identifies incompatible combined service requirements under that model, not universal physical infeasibility. DR percentage is a secondary diagnostic; it can rank controllers differently from shortfall energy. The causal rule uses only current observations and physics-only terminal viability; it is deliberately simple, not a tuned competitive baseline. The 30% reserve, 550/150 kW caps, 500 kW PV peak, tariffs and workload transformations are illustrative and require independent justification. The synthetic burst conserves IT energy but is not a job scheduler.

## Data and leakage controls
- Obtain and verify NLR AI workload profiles: https://doi.org/10.7799/3025227 ; distinguish measured power from modeled signals.
- Obtain time series from OPSD https://doi.org/10.25832/time_series/2020-10-06 ; use actual available resolution, record zone, data version, checksum, license, missingness and interpolation. If joining non-contemporaneous data, call the result a hybrid benchmark and avoid claiming a measured co-located site.
- Investigate job traces, e.g. https://github.com/alibaba/clusterdata ; derive workload arrivals and service durations, validate the power conversion and avoid inferring actual SLA deadlines from queue latency alone.
- Use separate job/profile groups and chronological grid partitions, training-only scalers, explicit forecast availability and a held-out distribution shift. Do not tile a trace across train and test as independent evidence. Real source files are not yet present; ingestion and provenance checks are mandatory before training.
- Use actual carbon intensity when licensed and available, otherwise label a proxy and avoid real emissions claims.

## Model and evaluation
Energy balance, charge/discharge exclusivity, inverter limits, ramp rate, hard reserve, queue conservation, task release/deadline/capacity and feeder constraints. Continuous battery state, no free midnight resets. Require cycle-neutral settlement or explicit residual energy valuation. Include recovery/rebound after each event. Use feeder model with disclosed parameters; no voltage claims without power-flow validation. Start single site and extend to aggregation if data justify it.

Predeclare primary metric: combined cap-exceedance energy and separate DR shortfall, with a service duration/firm capacity frontier. Report event-level compliance, peak and rebound, economic costs including degradation, protected reserve breaches, missed deadlines and delivered work, carbon indicator, throughput and solve time. For uncertainty use paired scenarios, block bootstrap across temporal units and multiple independent training seeds. Report all failed cases and solver statuses. Evaluate battery energy/power, reserve, DR duration, flexible workload fraction and forecast error. Use a converged continuous oracle and numerical checks as controls. All controllers share physics and external intervention rules. Disclose any policy repair separately. Do not tune on final test outcomes.

## Publication gate
Official author guide: https://www.keaipublishing.com/en/journals/global-energy-interconnection/guide-for-authors/
Official editorial instructions: https://www.gei-journal.com/en/Instruction/index.html
Template: https://www.elsevier.com/__data/promis_misc/GEI%20Template.doc
Use original research article, native Word single column (guide says LaTeX not accepted), editorial site indicates normally <=5000 words, check exact template and current submission portal before submission. Double-blind review: confirm separate identifying information and anonymized manuscript as required. Supply high-resolution figure sources, accurate references and DOI, CRediT, funding/role, competing interests, data/code and AI disclosure. Confirm all prior submissions closed and all authors approve. Verify actual template-specific details (abstract, keywords, artwork specifications) before final formatting; not verified here. Official publisher states no author publication charge. No similarity score has been measured.
AI policy: https://www.elsevier.com/about/policies-and-standards/generative-ai-policies-for-journals
AI-assisted research code and design must be described reproducibly in Methods and author-verified; manuscript assistance separately disclosed as applicable. No invented results, citations or originality claims.

## Initial related literature
- GEI constrained SAC scheduling: https://doi.org/10.1016/j.gloei.2024.04.001
- Data-center workload flexibility from Alibaba traces: https://www.sciencedirect.com/science/article/pii/S0142061526003820
- Real-time two-layer data-center MPC: https://doi.org/10.1016/j.apenergy.2026.129281
- Risk-aware AI workload and storage coordination: https://www.sciencedirect.com/science/article/pii/S0306261926014923
- Recent capacity-credit preprint, check peer-review status: https://arxiv.org/abs/2611.22814
This is an initial search, not a systematic review. Review full methods and data, compare contributions, verify bibliographic metadata, and revise hypothesis before freezing the confirmatory experiment.
