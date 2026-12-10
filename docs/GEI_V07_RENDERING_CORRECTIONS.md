# GEI v0.7 rendering and numbering corrections — 10 December 2026

**Internal author review; NOT submission-cleared.**

Workflow 48493350048 passed and archived 14,113,655-byte artifact 16376540108 (SHA-256 56b9e64c43b4844109160d3d7cdfdcadfe114214c2eeac168c993956f11c3879). Actual archived preflight report, not workflow status alone, shows ten main and nine supplementary rendered pages, all 16 references cited, 9 native OMML equations, correct embedded figure hashes and zero text blocks outside page boundaries. Both templates retrieved but style extraction failed on WD_PARAGRAPH_ALIGNMENT value 'start'. Supplementary table caption order was S7,S8,S1–S6.

Direct visual inspection of main pages 1, 3, 6 and supplementary page 9 revealed blank equation spaces on main page 3 despite native OMML objects. Main page 1, benchmark figure/table on page 6, and supplementary tables on page 9 appeared legible at preview scale. This is a representative inspection, not complete page-by-page signoff.

## Corrections
- fdc014d: historical supplementary tables now S1–S2, former S1–S6 now S3–S8; references in compact text and mapping updated at build time. v0.6 source and scientific data unchanged. Manifest edition v0.7.
- 2769a93: raw XML alignment/spacing extraction handles legacy 'start', template style metadata without sample text; sequential figure/table labels and ordered figure hashes enforced.
- ee56c9b: install LibreOffice Math and OpenSymbol fonts; likely missing rendering dependency, not yet proven to resolve blank equations.
- e83cbd9: PDF equation label extraction diagnostic; missing labels explicitly block visual clearance. Label presence is necessary but does not prove complete equation rendering.

Intermediate run 48546565971 failed because old QA expected v0.6 manifest; corrected by 2769a93. Run 48546608756 cancelled. Full correction run 48546740804 includes all changes; verify actual report and rendered pages before declaring success. Previous archives retained.

## Remaining
Confirm actual style inventory and rendered math, reconcile template layout with current author guidance, apply justified compatible styling, independently inspect every new page and verify actual equation content. External reference metadata, editorial AI eligibility, dataset permissions, human scientific review and author approvals remain unresolved. No simulations rerun; no submission or permissions requested.
