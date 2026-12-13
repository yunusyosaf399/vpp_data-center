# GEI v0.9 — author clearance handoff, 13 December 2026

**Decision: HOLD for external distribution and submission.** Freeze v0.9 as the technical author-review candidate; further editorial cycles are not justified without specific review findings. This record is AI-assisted and is not independent human approval.

## Immutable candidate and verified results
- Workflow 48935862738 succeeded on 12 December 2026; source 0bdacf570b86a6d55f3234e10842760a4786af75.
- Artifact 16599179649, 8,814,383 bytes, SHA-256 412ef0dae5bfa59d6add9d6b1b7cff2a3178ce7e4ea7fbeabbd207d8aea8e394. Archive 4208066ac44cf48c9f0455c574297866d1b5d62b, manuscript/gei/author-review-v09/48935862738-1/.
- The actual CPU audit rescanned all 32 byte-identical selected node sessions from official Figshare file 62953543. Each of utilization and frequency has 1,440,000 valid nonnegative finite samples; power and temperature have zero. Only the CPU power limitation was clarified in the manuscript; no CPU metrics newly enter the model.
- All five permitted editorial replacements verified; three bibliography entries updated and two CPU-power statements narrowed. Outside these replacements the Word XML and all other ZIP members are unchanged. Supplement and figures unchanged.
- Main manuscript 10 pages, equations 1–9 detected; no out-of-page extracted blocks. Five main page PNG hashes match v0.8.1 (1,4,5,6,7). Direct inspection of changed pages 2,3,8,9,10 found the revised wording, equations and bibliography visible without obvious clipping. Supplement byte-identical to v0.8.1; no new independent human visual review.
- Headline cost/ramp contrasts and 350 kW feasibility counts verified against pinned EXP11b/c summary rows; 24 matched robustness cases per reference, both metrics improve in 21,0,1 cases respectively. No independent simulation rerun or measured facility validation.

## Release gate register (all open unless stated)
| Gate | Required decision-maker | Required evidence before closure |
|---|---|---|
| Technical assembly | Author with assistant QA | Verified v0.9 archive above; technical checks passed, no submission implication |
| Scientific ownership | Authors and supervisor | Written review of implementation, numerical results, literature and limitations; independently reproduce representative cases; assess need for additional empirical validation |
| GPU data rights | Dataset rights holder / institutional adviser | Clarify conflict between version-specific DataCite CC BY 4.0 and embedded/repository CC BY-NC-ND; confirm separate permissions for aggregate figures, simulation results, transformed data and original redistribution |
| SMARD data rights | Bundesnetzagentur / institutional adviser | Clarify applicable wholesale-price terms for the two frozen downloads and derived outputs; document attribution |
| GEI AI eligibility | Editorial office and authors | Written clarification of actual AI-assisted code, analysis, literature and writing; no signing of incompatible commitment |
| Authorship | All proposed authors | Agreed author order, contributions, affiliations, corresponding author, funding, conflicts, thesis/publication history and final approval |
| Institutional clearance | Relevant institution | Confirm required confidentiality, ethics and release review; do not assume exemption |
| Format and anonymity | Authors / editor | Confirm single-column template-informed layout deviations, author acknowledgments/disclosure placement and blind-review access; remove internal QA and identity-bearing links from submission copy |
| Final release | Corresponding author | Signed approval after previous gates, approved data-availability statement, release-only file list and journal-required forms |

No gate is closed by a draft email, assistant-generated assessment, successful CI, or an unsigned declaration. Prior public repository copies of raw data and derived outputs must be reviewed with the institution and rights holders; do not distribute additional copies or change repository visibility/history without an explicit author decision.

## Current policy recheck (13 December 2026)
- https://gei-journal.com/en/elsePage/submit.html — submission commitment limits AI assistance to supportive non-creative work and requires tool/version/stage/purpose disclosure in acknowledgments and identification of related generated content. It also restricts uploading complete editorial/reviewer reports to open AI tools. Our documented AI assistance in simulation development and manuscript drafting may exceed that scope. Do not sign unless eligibility and truthful compliance are established.
- https://www.keaipublishing.com/en/journals/global-energy-interconnection/guide-for-authors/ — single-column review text and author contribution requirements. Ask editor how to reconcile the legacy template with the review layout and anonymized disclosure.
- https://www.smard.de/en/datennutzung — general CC BY 4.0 terms and continuing wholesale-price licensing review. This is not a new permission for the particular downloads.
- Exact Figshare version DOI: https://doi.org/10.6084/m9.figshare.31654879.v1; registry evidence in the archived audit.

## Human scientific review protocol
Use the immutable candidate, not the changing main branch. Independently check (1) input selection and units, including selected CPU columns and GPU-only power; (2) RC thermal balance, cooling convention and SOC efficiency; (3) causal forecast vintages, queue releases/deadlines, fixed 440 kW IT capacity and physical action projection; (4) corrected MILP feasible sets and LP lower bounds, including 350 kW infeasibility; (5) reproduce a matched 600 kW factorial case and a 350 kW failure from frozen inputs with recorded dependencies and tolerances; (6) verify 24-case robustness matching and aggregation denominators; (7) ensure all interpretation is conditional on synthetic facility inputs and reused market dates; (8) independently read closest literature and assess novelty and sufficiency for GEI. Record reviewer, date, method, actual evidence and objections; unresolved objections block release. Existing source/audit records: docs/EXP11a_RESULTS_REVIEW.md, docs/EXP11b_RESULTS_REVIEW.md, docs/EXP11c_RESULTS_REVIEW.md, docs/GEI_V09_EDITORIAL_EVIDENCE.md.

## Unsent editorial inquiry (author to complete)
To: journal-gei@geidco.org
Subject: Pre-submission clarification of AI assistance and review format

Dear Editorial Office,

We are considering Global Energy Interconnection for a computational study of economic and grid-demand trade-offs in coordinated workload and battery scheduling for GPU data centers.

ChatGPT has assisted with Python simulation and analysis code, workflow debugging, literature organization, numerical review, figure preparation through reproducible plotting code, and manuscript drafting/editing. Results originate from executable simulations and numerical optimization. The authors are responsible for independent verification and will document the actual scope of assistance and known tool versions. We have not yet signed the submission commitment.

Could you clarify whether this scope of assistance is eligible under your current commitment, and how the required disclosure and identification of generated content should be presented? We also seek guidance on the appropriate anonymous Word review layout: the legacy template uses mixed columns, whereas the author guide specifies single-column text. Our current draft adopts selected template typography with a single-column A4 layout.

We will not proceed with submission unless we can truthfully meet all applicable conditions.

Kind regards,
[Confirmed corresponding author]
[Institution]

## Next author actions
Existing unsent GPU/SMARD/supervisor drafts: docs/gei_submission/GEI_clearance_correspondence.md. Declaration fields: docs/gei_submission/GEI_author_declarations.md. Complete identities privately, verify recipient details, send inquiries without attachments where appropriate, retain written responses and obtain all author approvals. Review rights before sharing manuscript or data externally. If GEI policy is incompatible with the actual workflow, select an appropriate venue rather than conceal assistance or sign a false declaration.

Do not place responses containing personal or confidential information in a public repository. No emails were sent, no rights were granted, no new simulation was run, no manuscript was submitted, and no author declaration was signed in this review.