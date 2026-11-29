# Phase 2.5 empirical audit

## Verified source content
The eight annual CSV/Alibaba Git blobs listed in source_audit.json were retrieved through the Git blob API and analyzed directly, not inferred from filenames. All five annual SMARD files have 35,040 rows and identical ordered start/end labels. Start times map to a continuous UTC range 2025-09-30T21:00Z to 2026-09-30T21:00Z (exclusive) assuming Europe/Berlin. At row 2416 (1-based data row), the local end label is Oct 26 2025 03:00 but the next interval starts 02:00; at row 17200 the end label is Mar 29 2026 02:00 but the next interval starts 03:00. These are pre-transition endpoint conventions; derive end UTC as start UTC + 15 min. Do not deduplicate the repeated autumn hours. Confirm source timezone metadata before releasing a final benchmark.

The primary DE/LU price, load, PV/wind and matching forecast signals are complete. Nuclear and obsolete DE/AT/LU columns are all missing and excluded; no replacement measurements fabricated. SMARD generation/load are MWh per quarter-hour; multiply by four for MW. Price in EUR/MWh divided by 1000 for EUR/kWh. Forecast error statistics are regional, not local site errors. Negative prices occur at 2052 intervals. Do not run Phase 2's positive-price LP unchanged; require exact import/export and charge/discharge exclusivity (e.g., MILP) and a disclosed site tariff.

Alibaba job and worker CSVs were parsed with quoted fields. 5180 unique jobs; 1564 succeeded jobs with valid ordered timestamps; 678 succeeded jobs fail this filter. Worker records contain repeated names and unmatched joins. The GPU-hours sum is unfiltered allocated GPU-hour arithmetic, not measured utilization, and may double-count records. Actual SLA deadlines are not present in this audit. Preserve status and missingness; deduplicate/reconcile execution attempts and perform sensitivity to exclusion. Separate 2023 job timing from 2025–26 grid conditions; do not claim co-located or simultaneous observations.

## Blocker
The AI power archive is present as a valid LFS pointer with SHA-256 and declared byte count 209685111. GitHub connector returned only pointer; direct media retrieval and direct original Figshare download failed. No ZIP contents or measurements inspected. No power calibration or empirical MPC experiment completed. audit_zip.py is a local inspection helper; it cannot be exercised against the archive here.

## Local ZIP inspection
On Windows PowerShell, from the main checkout with git-lfs installed:
```powershell
git lfs pull
git fetch origin
git restore --source=origin/gei-research-rebuild --worktree -- experiments/phase2_5/audit_zip.py
python experiments/phase2_5/audit_zip.py High-resolution-AI-Data-Center-Training-Workloads-Dataset_FigShare.zip --out ai_power_inventory.json
```
Share ai_power_inventory.json and preferably upload the original ZIP directly to ChatGPT for actual numerical calibration. If full upload is unavailable, provide extracted measurement files and source metadata, not screenshots. No new data download necessary.

## Next gate
Check archive integrity, session schemas, power units and measurement boundary (GPU vs node vs facility), actual sample time spacing and missingness. Split by session/platform group before fitting. Validate on held-out sessions; link to Alibaba allocated resources using transparent uncertain assumptions, not a measured joint trace. Then construct a benchmark, correct the dispatch optimizer for negative tariffs, and run held-out empirical comparisons.
