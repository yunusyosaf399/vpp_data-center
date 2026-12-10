# GEI v0.8 editorial formatting — 10 December 2026

**Internal author-review candidate; NOT submission-cleared.**

## Baseline and scope
Corrected v0.7 run 48546740804 succeeded; immutable archive d36b3150467d6d935cfcd71da8d338b0be55fd8c. The actual preflight verified sequential supplementary tables S1–S8, all 16 citations, all ten image hashes and nine native math objects. Both publisher template inventories succeeded. Direct inspection of main pages 3 and 4 confirmed all nine equations rendered. Full page inspection remained pending.

## v0.8 implementation
- 2e4186ecad67b84aaa0ee5961e9302aac0c740b8: scripts/gei_v08_format.py.
- 74cd5d0eb07757a592b326ad2042b5143f847aff: workflow integration, pinned v0.7 archive checkout.
- Workflow 48550349245 was observed in progress. Do not claim a successful v0.8 build or visual inspection before checking actual outputs.
- Selected compatible styles from the KeAi template: Times New Roman 10.5 pt, justified body, 20 pt main title (observed direct formatting), 51.05 pt side margins, 56.7 pt top and 76.55 pt bottom.
- Deliberate review deviations: A4 single column (legacy template mixed columns and custom page height), heading sizes 12/11 pt, 9.5 pt caption/reference text, 1.15 line spacing. Center standalone equations without changing original OMML or numbers. Inline notation and independent right alignment of equation labels unchanged.
- Verify retrieved template digest against inspected baseline. Compare regenerated and formatted main/supplement against pinned archived documents: ordered w:t and m:t text, table contents, OMML trees, embedded image bytes and hyperlink targets, plus structural counts and frozen provenance. Reject differences. Manifest preserves v0.7 source edition and identifies v0.8 formatting edition. Supporting author documents not restyled.
- Expected output: GEI_V08_FORMATTING_COMPARISON.json, updated manifest and two revised DOCX files; existing QA rerenders pages and verifies captions, equation visibility and image integrity. No publisher template bytes distributed.

## Remaining gates
Check actual CI outcome, comparison report, final rendering and every page at readable resolution. The selected style implementation is not exact publisher template conformity. Confirm any remaining deviations with editor. Full bibliography metadata, scientific human verification, dataset rights, generative AI eligibility and author approval remain outstanding. No simulations rerun, no scientific source edits, no journal communication or submission.
