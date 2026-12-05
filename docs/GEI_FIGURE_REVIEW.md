# GEI visual preflight and accessibility review

Original frozen archive: 47480627524-1. First successful figure build: 47510561719, artifact 15928737016; immutable publication-branch commit 35907041922e05c11c3b62f30f19a434abbbc28b. All eight PNGs retrieved and visually inspected. Seven numerical input files checked against the frozen manifest; 32 output graphics recorded (PDF, SVG, 600 DPI PNG, 1000 DPI TIFF). Width 7 inches is a working manuscript layout decision, not a journal-specified dimension.

The GEI guide (https://www.keaipublishing.com/en/journals/global-energy-interconnection/guide-for-authors) requests high-resolution figure files in addition to embedded figures and source files of figures and tables. It specifies a single-column word-processing manuscript, not a double-column Word layout. Confirm fit in the actual template and journal artwork policy; the selected 600/1000 DPI targets are engineering export settings, not a guarantee of acceptance.

## Review
| Figure | Visual inspection of build 47510561719 | Correction committed 952257fc |
|---|---|---|
| Fig01 | Legible diagram, feedback arrow distinct | None |
| Fig02 | All groups and counts visible; median and session points distinguishable | None; rights approval required |
| Fig03 | No ambiguous missing cost bars, feasible counts explicit | None |
| Fig04 | Legible traces; legends obscure portions of lines | Reserve legend headroom; extend power to 48 h; plot stored energy at actual interval boundaries |
| Fig05 | Matched comparison readable; legend partially overlaps peak bars | Reserve headroom |
| Fig06 | Explicit crosses for infeasible causal cases | None |
| Fig07 | Grouped bars and feasibility counts visible; different y scales | Expand abbreviations and explain scales in caption |
| Fig08 | Later-period results clear; legend overlaps tallest bars | Reserve headroom |

Polished build 47510718643 from commit 952257fc06ad657a577cc5090ab5beda249c6ca0 succeeded. Final immutable publication commit: 206606c5dd32f8a5a47078aee990ae93c19bcdaf. Artifact 15929360409. Re-inspected Fig04, Fig05 and Fig08 PNGs; legends clear of traces/bars, dispatch boundary coordinates corrected. Final manifest records 7 verified inputs and 32 graphics. No simulated data changed. Use this final immutable publication commit, not a mixture of figure versions. This review concerns PNG previews, not a separate vector PDF font-embedding or Word-layout preflight.

Additional original PNGs directly reviewed: exp09_unserved_mwh (crowded tick labels, empty zero-only axes), exp10b_reliability (inconsistent panel scales and zero-only axes), exp09_sac_seeds (variable panel limits and ambiguous seed-count legends; supplementary only), exp10f_seed_feasibility (blank zero bars and experiment IDs; replace with count table if necessary). The other archived supplementary figures are candidates, not visually approved.

## Suggested alt text (author review)
1. Flow diagram linking empirical GPU session inputs and synthetic arrivals, prices and states to a rolling LP, deadline guard, thermal replay, and physical battery projection.
2. Session mean GPU power for four hardware and workload groups, showing individual session points and median lines.
3. Aggregate feasible operating cost at 600 kW and aggregate unserved energy at 350 kW, with feasible scenario counts. Joint flexible control has lower cost but only two feasible cases at 350 kW.
4. First 48 hours of modeled B200 75% LLM operation, showing original and scheduled IT power, requested facility and grid power, and stored battery energy.
5. Four matched fixed and flexible workload comparisons at 600 kW; flexible control increases P95 ramping in every workload and reduces equivalent cycles.
6. Perfect-foresight LP and MILP objectives versus causal control, with infeasible causal cases marked. The benchmark has a different cooling policy.
7. Unserved energy and feasible case counts for six combined stress scenarios at two grid reference capacities.
8. Five-day later-period replay: feasible cost at 600 kW and unserved energy at 350 kW; the forecast protocol differs from the original experiment.

No generated photographic or illustrative AI imagery is used; plots are deterministic numerical graphics and an author-reviewable model schematic. Confirm journal AI disclosure and artwork policy. GPU and market data rights remain unresolved as documented in GEI_LITERATURE_NOVELTY.md.
