# Verified results — EXP01–EXP02c
Source run: https://github.com/yunusyosaf399/vpp_data-center/actions/runs/46295638753 ; source commit 0891abbcf1c209427edd4c1bc2fd2bf1216b5246. All experiment steps succeeded; 13 tests passed.
## Measured workload results
107 CSV paths, 83 unique contents, 72 training sessions (16 H100, 16 B200, 40 RTX 3060). Node GPU power medians by workload (H100/B200): diffusion 1.730/2.814 kW; LLM 4.118/5.262 kW. 15 matched configurations, median paired increase 29.10% B200 over H100; no throughput inference. CPU node measurements missing; RTX timing limitations. GPU power is not facility power.
## Annual replay and market
35,040 complete UTC quarter-hours; 2,052 negative price intervals; -499.99 to 747.10 EUR/MWh; median 103.96. Four synthetic workload scenarios; 32/64 active nodes; 25%/75% expected LLM share; 30% non-GPU IT assumption. Fixed-PUE scenario results in EXP02b are distinct from dynamic cooling results in EXP02c.
## Thermal model
12 annual scenarios, 420,480 rows; independently verified no missing values, annual energy and cost recomputed within 4.55e-13 MWh and 5.83e-11 EUR; thermal residual <= 2.85e-13 kWh. At reference 600 kW thermal capacity: H100 25/75% LLM annual facility energy 1449.748/1982.720 MWh; B200 25/75% LLM 2148.083/2625.336 MWh. Reference effective PUE 1.264–1.283. +5 C ambient sensitivity raises annual facility energy 2.48–3.13%. Under 300 kW cooling capacity B200 75% LLM reaches 37.796 C, 7939 intervals touching above 27 C and 12655 saturated cooling intervals. Intervals touching threshold are not exact duration. Do not equate thermal stress with observed service failure. Synthetic outdoor weather, illustrative RC/COP parameters, perfect within-step load knowledge, no measured thermal validation. Reduced cooling is not a valid energy-saving strategy when constraints violated.
## Figure captions and revision notes
- EXP01 GPU distribution: descriptive session-level GPU means. Separate workstation and node scale in final layout.
- EXP01 traces: illustrative measured sessions; label actual workload configuration and move overlapping legends.
- EXP02a matched GPU power: exactly matched configurations; identity line; n=15; no throughput claim.
- EXP02a GPU by workload: median of session mean GPU power, add individual observations in final layout.
- EXP02a facility sizing: sensitivity to active nodes and assumed PUE/non-GPU overhead; bands represent descriptive session quantiles, not confidence intervals.
- EXP02b annual market distribution: historical SMARD prices, 15-minute intervals; label source.
- EXP02b market and scenario load: measured price and synthetic facility demand; reposition legend.
- EXP02c energy and temperature: stacked annual modeled IT, cooling and auxiliary energy, maximum modeled room temperature by capacity scenario. Categorical scenarios should use markers rather than connecting lines in final layout.
- EXP02c stress window: scenario thermal response and cooling electricity for B200 LLM75 under three assumptions. State synthetic weather and illustrative 27 C threshold.
PNG 600 dpi and TIFF 1000 dpi verified for EXP02c, PDF exports present. Final journal-specific requirements and licensing must still be checked.
