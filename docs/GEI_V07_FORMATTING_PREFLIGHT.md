# GEI v0.7 formatting preflight — 10 December 2026

**Internal author-review stage; not a new scientific manuscript or a submission-cleared package.** The v0.6 source and frozen data remain unchanged.

## Implementation and evidence
- Script commit 472b0e214429b7658f35c7e5165f20c4ca5c9f43; workflow commit 2c328eaa95e97e92e6d613e54a102eeed93f9e2c.
- Workflow https://github.com/yunusyosaf399/vpp_data-center/actions/runs/48493350048 was observed in progress. Do not mark checks passed until its outputs have been examined.
- New script checks seven Word document hashes, main and supplement counts/labels, native equations, embedded figure bytes, 16 reference numbers and known anonymity identifiers; prepares ten numbered PNGs from original evidence at native resolution. It converts the two legacy templates temporarily and inventories their layout and styles, without distributing publisher example documents. Renders both Word files to PDF and per-page PNGs and records page text/bounds and image hashes. Automated extraction is not human visual signoff.
- Outputs expected: formatting_qa/preflight.json, formatting_qa/template_style_inventory.json, numbered_artwork/, two review PDFs and per-page PNGs. The existing immutable v0.6 archive remains at c098906.
- The script does not automatically impose legacy sample styles: the current publisher explicitly requires single-column editable text. Inspect actual style inventory, resolve any conflicting layout instructions and apply verified compatible styles in a separate candidate, then compare scientific content and re-render.

## Targeted bibliographic check
Publisher search records matched titles and DOIs for refs 6 (10.1016/j.gloei.2026.06.003), 7 (10.1016/j.gloei.2026.08.002), 9 (10.1016/j.apenergy.2026.128836), 15 (10.1016/j.adapen.2026.100322). Publisher full pages were inaccessible in this session; final issue/volume and full-text details were not newly verified. No bibliographic changes made.
- https://www.sciencedirect.com/science/article/pii/S2096511726000794
- https://www.sciencedirect.com/science/article/pii/S2096511726001143
- https://www.sciencedirect.com/science/article/pii/S0306261926014923
- https://www.sciencedirect.com/science/article/pii/S2666792426000612

## Remaining gates
1. Inspect workflow outcome; diagnose failures if present.
2. Review template style inventory and render every page; implement justified formatting changes only, verify identical scientific content and embedded artwork, review all revised pages.
3. Verify external reference metadata and complete human scientific review. Anonymity scan is limited to known identifiers and author metadata, not a guarantee of anonymity.
4. Editorial AI eligibility, dataset licensing, and supervisor/author clearance are unresolved (see GEI_V06_SUBMISSION_GATE_2026-12-10.md). No permissions requested or obtained, no submission performed.

Local runner cannot resolve GitHub DNS, so this pass uses GitHub Actions for conversion and rendering. No claim of actual template conformity or completed page-level visual review is made.
