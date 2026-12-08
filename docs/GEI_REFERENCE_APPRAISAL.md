# GEI literature and methodology appraisal — 6 December 2026

Scope: targeted verification of the existing 14-reference list, publication records and accessible abstracts. This is not a systematic search or comprehensive full-text review. Several ScienceDirect/Nature full-text pages were inaccessible in this session. Do not state that the full literature appraisal is complete.

| Ref | Verified record / evidence accessed | Implication for the manuscript |
|---|---|---|
| 1 | Chen et al., doi:10.1016/j.gloei.2024.01.006, publisher record | PV/storage operation is established prior work; no priority claim. |
| 2 | Yong et al., doi:10.1016/j.epsr.2024.110673, publisher record | IDC VPP scheduling and backup reliability already studied; do not claim certified backup service. |
| 3 | Zhang et al., doi:10.1016/j.suscom.2024.100957, publisher record/abstract | Aggregator coordination and DR have precedent; our model excludes actual aggregator settlement. |
| 4 | Zeng, Xu, Yang, doi:10.1016/j.gloei.2024.08.013, journal abstract and metadata | Distribution capacity value includes network and participation uncertainty; our single connection does not quantify network capacity value. |
| 5 | Caprara et al., doi:10.1016/j.ijepes.2026.111940, publisher/institutional record | Trace-based deferral is prior work; assumed flexibility here is not empirical job latency. |
| 6 | Yang et al., doi:10.1016/j.gloei.2026.06.003, publisher record | Capacity sizing differs from our fixed-size operating comparison. |
| 7 | Shamseldein, doi:10.1016/j.gloei.2026.08.002, publisher record | Multi-timescale connection assessment differs from 15-min energy balance. |
| 8 | Li et al., doi:10.1016/j.enbuild.2026.118451, publisher record | Multi-site migration differs from temporal single-site deferral. |
| 9 | Xie et al., doi:10.1016/j.apenergy.2026.128836, publisher abstract/author record | Closest overlap: risk-aware AI/BESS coordination. Our cost-oriented ablation reveals ramp trade-offs, not a superior risk-aware algorithm. |
| 10 | Elsayed et al., Sci Data 2026;13(1):1268, 3 June, PubMed 42236483; doi:10.1038/s41597-026-07496-6 | Primary measurement source; 32 node sessions and 40 RTX sessions. Dataset article is published, not preprint. |
| 11 | Figshare record doi:10.6084/m9.figshare.31654879, 19 March 2026, CC BY 4.0 | Exact dataset version/rights conflict unresolved; upstream GitHub states CC BY-NC-ND. |
| 12 | SMARD source and previously documented data-use page | Attribute prices and UTC transformation; wholesale-price permissions unresolved. |
| 13 | Watkins and Dayan, Machine Learning 8:279–292, 1992, doi:10.1023/A:1022676722315, Springer record | Cite original tabular Q-learning method. |
| 14 | Haarnoja et al., PMLR 80:1861–1870, 2018, https://proceedings.mlr.press/v80/haarnoja18b.html | Cite original SAC method; no claim of new RL algorithm. |

Publisher records accessed via DOI or journal listing; full author lists in assembly script retained from previous metadata verification. In-press issue/volume information should be rechecked at final submission. For full-text appraisal, use institutional access, particularly for [2], [5], [6], [7], [8], [9], and compare actual assumptions and objective definitions, not just reported percentages.

## Methodology additions
Updated draft v0.2 explains the rolling LP workload availability/deadline constraints, approximate cooling multiplier, explicit shortage penalty and numerical tie-breaks, terminal condition, fallback, horizon selection, MPC and RL training details and reproducible AI-assisted development. These additions describe existing implementation; no new simulations, retuning, or altered frozen results. Retain all controller failures. Do not interpret the 7.05% as an actual field saving or a causal effect across arbitrary controller architectures.

## Submission requirements
GEI author guide https://www.keaipublishing.com/en/journals/global-energy-interconnection/guide-for-authors (accessed 6 December 2026): anonymous review, native single-column Word format, source files of graphics/tables, conflict and originality declarations, CRediT contributions. Separate cover letter, highlights and title page are prepared as practical submission materials; the current accessible guide did not explicitly list all as mandatory, so confirm actual portal requirements. Elsevier's policy https://www.elsevier.com/about/policies-and-standards/generative-ai-policies-for-journals requires AI-assisted research methods to be described reproducibly and manuscript-preparation assistance to be declared. The disclosure must reflect the actual use of ChatGPT for coding, analysis support and drafting, not merely grammar editing.

## Outstanding gates
Full-text comparison, data permissions, publisher template conformity, author information/approval and final verification of declarations. Independent facility/job-level validation is absent. The 73-day holdout was reused; do not claim prospective blind validation. Public raw-data copies and repository identity links require owner review before submission. No submission or emails have been sent.

## 7 December 2026 — v0.4 literature additions
Added Yang et al., Advances in Applied Energy 2026, 100322, doi:10.1016/j.adapen.2026.100322 (publisher search record: authors/title/DOI); Wang, Guo and Chen, Advances in Applied Energy 2025;19:100232, doi:10.1016/j.adapen.2025.100232 (publisher abstract and indexed author metadata). The former addresses objective-specific flexibility/coordination risks; the latter reshapes LLM power through GPU frequency and allocation while accounting for computational performance. The manuscript distinguishes its energy-equivalent fluid proxy and matched factorial comparison. Publisher full-text pages were inaccessible during this update; no claim of complete full-text appraisal. Verify final volume/issue metadata and full methods before submission.

## 8 December 2026 — targeted article-text appraisal
See [GEI_LITERATURE_APPRAISAL_V05.md](GEI_LITERATURE_APPRAISAL_V05.md) for per-reference evidence levels, links and distinctions. Accessible journal and manuscript texts support stronger scope positioning, not superiority claims. Remaining full-text access and independent human verification are required. The exact GPU dataset version is verified by workflow 47894691884; rights still unresolved.
