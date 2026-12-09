# GEI manuscript preflight — 5 December 2026
Status: first anonymous scientific text draft, NOT submission-ready. No experiment reruns or new claims. Draft and tables in docs to avoid triggering simulation CI on editorial edits.

## Immutable evidence and figures
- Scientific archive: https://github.com/yunusyosaf399/vpp_data-center/tree/8a7526f548bb09a0136576e3dca831c9fef17e82/runs/47480627524-1 ; workflow 47480627524; source 9efc097165f3909cae6055bc184035b26b9d73ed.
- Polished artwork: https://github.com/yunusyosaf399/vpp_data-center/tree/206606c5dd32f8a5a47078aee990ae93c19bcdaf/manuscript/gei/figures/47480627524-1 ; workflow 47510718643; 8 figures, 32 format exports.
- Fig01_system: section 2.3; Fig02_gpu_sessions: section 2.1; Fig03_controller_comparison: section 4.1; Fig04_dispatch: section 4.1; Fig05_grid_tradeoffs: section 4.2; Fig06_benchmark: section 4.3; Fig07_compound_stress: section 4.4; Fig08_later_period: section 4.5. Use published caption and manifest files in this directory.
- Source numerical tables: exp02a/summary.json, exp09/controller_comparison.csv and aggregate_comparison.csv, exp10d/summary.json. Derived percentage changes use unrounded values.
- Main draft: GEI_MANUSCRIPT_DRAFT.md. Tables: GEI_MANUSCRIPT_TABLES.md. This is not yet a Word submission file.

## Blocking source rights
On 2026-12-05, Figshare https://doi.org/10.6084/m9.figshare.31654879 lists CC BY 4.0 and authors Ahmed Abdelaziz Elsayed, Abdullah Azhar Al-Obaidi, Hany E. Z. Farag. The upstream repository https://github.com/Ahmed-Elsayed95/High-resolution-AI-Data-Center-Training-Workloads-Dataset explicitly states CC BY-NC-ND 4.0. The journal article DOI https://doi.org/10.1038/s41597-026-07496-6 is now published and should replace the preprint-only citation. Verify exact dataset version and bytes, clarify permission to share derived material and source data, and review existing public raw-data copies with the authors. Do not presume permission or delete repository contents without author decision. SMARD wholesale price rights also need confirmation (https://www.smard.de/en/datennutzung).
A new potentially relevant independent source surfaced in the publisher search: Measurement of generative AI workload power profiles for whole-facility data center infrastructure planning, https://www.sciencedirect.com/science/article/pii/S2666792426000594 ; associated dataset DOI 10.7799/3025227. This is a candidate for independent workload sensitivity, not used in frozen results. Verify compatibility, license, units, workload scale and coverage before using. Do not infer independently measured validation from its existence.

## Editorial checklist
- [x] Frozen evidence identified; final simulation and figure workflows checked successful.
- [x] Anonymous narrative, abstract, equations, main results, limitations and working references drafted.
- [x] Main figure placements and numerical tables mapped to immutable archive.
- [ ] Full-text literature appraisal and verified complete author/title/volume/pages/DOI metadata; add algorithm references.
- [ ] Reconcile data rights and author-approved data availability; confirm review anonymity implications of public repository links.
- [ ] Actual publisher Word template, editable equation/table formatting, figure insertion, font embedding and page-level visual inspection.
- [ ] Confirm target journal latest submission requirements: https://www.keaipublishing.com/en/journals/global-energy-interconnection/guide-for-authors/ . Word template and length guidance require final verification.
- [ ] Separate author title page, affiliation, correspondence, CRediT, funding and conflicts; no invented values. Prepare cover letter and applicable AI-use disclosure accurately describing actual assistance, reviewed by authors.
- [ ] Confirm manuscript scope with supervisor; no first/novelty or field-validation claims. Decide whether further independent and ramp-aware experiments are required before submission.
- [ ] Explicit author approval; no submission performed.

## Highlights candidates (author review)
- GPU measurements inform four synthetic data-center load scenarios.
- Coordinated workload deferral reduces modeled cost at 600 kW.
- Cost savings coincide with higher quarter-hour grid-import ramps.
- Reduced aggregate shortage does not ensure case-level feasibility.
- Compound stresses reveal limitations of cost-oriented dispatch.


## Update 6 December 2026
Word v0.1 was built, rendered and archived successfully in workflow 47613061038. Draft v0.2 adds methodological detail and AI disclosure. Targeted reference audit: GEI_REFERENCE_APPRAISAL.md. Separate editable cover letter, highlights, title page, declarations and unsent rights requests are built from docs/gei_submission. No author facts or signatures invented. Full-text appraisal and rights clearance remain open. Final author review and template check remain required.

## Version 0.3 revision
EXP11a/b/c successfully archived; see EXP11a_RESULTS_REVIEW.md, EXP11b_RESULTS_REVIEW.md and EXP11c_RESULTS_REVIEW.md. Main draft updated with corrected oracle, fixed-capacity grid-aware methodology, delivery-day information ablation, frozen-policy robustness, two additional tables, corrected Fig. 6 and new Figs. 9–10. Build verifies every embedded PNG hash against original/revision manifests. Original figures other than Fig. 6 retain historical comparison scope; new figures in original PDF/PNG/TIFF revision archives. Cover and highlights updated. Full text literature appraisal, rights, publisher template, independent measured workload/weather/market validation, author approval and page-level review of new build remain open. No submission.
## Version 0.4 revision
Full four-way comparison derived from unchanged EXP11b/c summaries; Figs. 9–10 regenerated with all relevant references; 9 editable equations, 5 main and 6 supplementary tables expected; two new verified bibliographic records. Runtime, native-unit residuals and service failures reported. Machine-readable 120-case diagnostics, all 72 robustness contrasts, input/output SHA256 records included. No new experiment or policy tuning. Remaining: final page-level QA, full-text appraisal, source rights, independent empirical validation, actual journal template and author approval. No submission.


## Final v0.4 audit, 7 December 2026
Successful run 47782491857; seven Word files and ten embedded PNGs verified, all 26 rendered pages reviewed at overview scale. Complete four-way comparisons, 72 robustness contrasts, 120 diagnostic records checked. See [GEI_FINAL_PREFLIGHT_V04.md](GEI_FINAL_PREFLIGHT_V04.md) for precise evidence and remaining gates. Status: internal author review; NOT submission-cleared. No author statements invented and no submission.

## Version 0.5 revision (8 December 2026)
Targeted accessible-text literature appraisal, compact abstract, explicit oracle constraints, forecast formula and causal execution sequence, historical architecture caption, version-specific dataset provenance and updated permission draft. See GEI_LITERATURE_APPRAISAL_V05.md. Frozen numerical evidence and 16 references retained. Word assembly must be checked before using new draft; no submission clearance granted.

## v0.5 quality check, 9 December 2026
Word run 48058217049 passed and permanently archived. All seven Word files and ten embedded artwork bytes verified. All 27 rendered pages inspected at overview scale. Consolidated 58-file internal author review package created locally; see [GEI_V05_QA_REPORT.md](GEI_V05_QA_REPORT.md). Remaining layout refinement, template, rights, human review and author approvals prevent submission clearance.

## Compact v0.6 editorial edition
See [GEI_COMPACT_V06_EDITORIAL.md](GEI_COMPACT_V06_EDITORIAL.md). Public journal length guidance suggests about 5,000 words; separate compact main and expanded supplement are assembled from unchanged evidence. Official template probe records retrieval only, not conformity. Previous v0.5 remains the comprehensive research draft. Await build and document QA; submission remains blocked by rights and author approval.
