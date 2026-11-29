# EXP02a — component power and facility sizing

This intermediate experiment uses 32 node-scale traces only. RTX 3060 is deferred because 3 sessions rely on nominal timing and parsed workstation traces lose substantial intervals. The node model sums explicit CPU and eight GPU watt columns using a common valid-sample mask and integrates over valid timestamp intervals. It does not represent measured total node or facility power. Matched pairs use identical filenames after removal of hardware token. One diffusion setting per hardware is unmatched, so 15 pairs. No throughput claim is made.

Sizing scenarios use N simultaneous active nodes (16, 64, 128), empirical session-mean quantiles (10%, 50%, 90%), assumed additional IT power fractions (0, 10%, 20%), and assumed PUE (1.2, 1.4, 1.6). These are exploratory factors, not calibrated site parameters. Facility demand = measured component power per node × N × (1 + additional IT fraction) × PUE. Quantile ranges are descriptive, not confidence intervals. No annual trace, battery dispatch or thermal dynamics is inferred.

SMARD is audited for numeric ranges, timestamp labels, gaps and duplicates; timezone and DST convention must be verified before joining or dispatch. Raw inputs remain untouched. The workflow reruns EXP01 to preserve reproducibility and uploads independent EXP02a outputs.
