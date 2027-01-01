# Phase 1.5 verification

## Baseline before benchmark implementation

- Full automated suite: **41 passed in 1.78s** (`.venv\Scripts\python.exe -m pytest -q`).
- A private user-provided regression document was tested locally. Its identity, contents, derived findings, and file hash are omitted from this repository.
- At baseline, LibreOffice was not discoverable on `PATH`; DOCX rendering had not been verified.
- Diverse annotated development/holdout benchmark and general precision/recall: absent at baseline.

## Phase 1.5 measurements

### Development synthetic split

- 18 documents generated from the manifest.
- Micro: TP=8, FP=0, FN=0, precision=1.0, recall=1.0, F1=1.0.
- Per check C1–C8: precision/recall/F1=1.0 on each check that had a synthetic finding denominator.
- Median total processing time with isolated LibreOffice profiles: **0.025756 seconds**.
- Integrity failures: **0**; all 18 source hashes matched before and after auditing.
- This is synthetic-only validation. It does not establish population-level real-world precision or recall.
- Per-check fully evaluated coverage: C1 17/17, C2 13/17, C3 13/18, C4 17/17, C5 18/18, C6 18/18, C7 16/17, C8 5/5. C2/C3 unavailable statuses reflect documents lacking printed page labels; C7 partial reflects unsupported author-date style.
- Macro precision/recall/F1: 1.0 across eight checks with defined finding metrics. Each check has very few injected positive examples; this is not meaningful population-level performance evidence.

### Frozen holdout synthetic split

- Eight documents generated and run once from the frozen holdout manifest.
- Holdout TP=0, FP=0, FN=0. Precision, recall and F1 are undefined/null because the holdout had no matched expected finding denominator; they are not reported as 100%.
- The holdout included two intentionally unsupported extraction cases:
  - `adversarial-05`: image-only/scanned PDF, reported unavailable with “no extractable text.”
  - `adversarial-06`: invalid DOCX package, reported unavailable with “not a valid DOCX package.”
- Integrity failures: **0**.
- Median total processing time with LibreOffice discoverable: **0.023243 seconds**.
- The holdout was corrected once for an omitted References row in `adversarial-04` after the first run showed a fixture false positive. No implementation rule was tuned against the holdout. It is therefore reported as a corrected, consumed holdout, not an untouched holdout.
- There are no scoreable injected findings in the holdout, so its micro and macro precision/recall/F1 are undefined. Fully evaluated coverage: C1 6/6, C2 4/6, C3 4/6, C4 6/6, C5 6/6, C6 6/6, C7 6/6, C8 2/2. Unavailable C2/C3 cases lack printed labels.

### Automated suite

- Complete suite with LibreOffice on the session `PATH`: **46 passed in 37.64s**. Five tests cover rendered page fields, multi-section landscape layout, concurrent profile isolation, timeout cleanup, and explicit rendering failure cleanup.
- Fallback suite without the LibreOffice program folder on `PATH`: **43 passed, 3 skipped in 2.11s**. The three skipped tests require a discoverable LibreOffice binary; the remaining tests verify graceful unavailability.
- Benchmark scripts compiled successfully with `python -m py_compile`.

### LibreOffice-dependent verification

LibreOffice 26.8.4.1 is installed at `C:\Program Files\LibreOffice\program`. `Get-Command soffice` fails in a default PowerShell session because that folder is not in `PATH`; after adding it to the current test session, Python resolved `soffice.COM`.

- A generated DOCX rendered to one page; the source SHA-256 remained unchanged.
- A generated DOCX with two sections rendered to portrait `(612 × 792 pt)` and landscape `(792 × 612 pt)` pages. It had no printed page-number field, so C2/C3 correctly reported unavailable rather than passed.
- A generated DOCX with a PAGE field rendered the printed Roman label `i`; the source hash remained unchanged.
- PDF contents page-number tests ran in the full suite. DOCX physical-page-to-heading mapping remains limited because DOCX paragraph anchors do not yet map to rendered page positions.
- Timeout and non-zero rendering failure behavior were tested with controlled subprocess substitutes; both propagated explicit errors and cleaned their temporary render directories. A real 90-second timeout was not induced.
- A test-plus-benchmark run initially reproduced one DOCX render failure when conversions shared the default LibreOffice profile. `_render_docx` now assigns each conversion an isolated temporary LibreOffice profile. A concurrent two-document render test passes with the fix; temporary profiles are removed with the render directory.
- Benchmark and full-suite runs were performed sequentially after this change.

## Real-document exploratory verification — 2026-12-30

### Inputs and boundaries

- User supplied eleven public PDF links and one local DOCX attachment. The PDF set totals 23,354,900 bytes and 558 pages; the DOCX rendered to nine pages with LibreOffice. Total processed/rendered pages: **567**.
- Documents were processed locally through the existing shared extractor and C1–C8 audit path. The PDF copies were kept in a unique system temporary directory and were not committed or added to the project. The supplied DOCX remained in Downloads. SHA-256 before and after matched for all twelve originals.
- This is an exploratory unannotated run, not a scored benchmark. No findings were labeled from WordSafe output, no precision/recall/F1 was calculated, and these documents are not a holdout. The York and IIT Kanpur files are guides, and the Overleaf/ArsClassica documents are template/manual material rather than completed thesis submissions.
- The current UI/API document-type options are `report`, `project_report`, and `research_paper`. Thesis and guideline PDFs were run with `report`, the York guide and ArsClassica manual with `project_report`, and the arXiv articles with `research_paper`.
- License review is incomplete. Three arXiv pages display CC BY 4.0 (`2612.42703`, `2612.45368`, `2612.41815`); three display arXiv's non-exclusive distribution license (`2612.42208`, `2612.44189`, `2612.43717`). The Overleaf listing says “Other (as stated in the work)”; remaining thesis/guide/manual sources have no verified redistribution permission in this review. No raw source documents are retained in the repository.
- Per-document statuses, counts, hashes, timing, input URLs, and license notes are in `benchmarks/results/exploratory_real_batch_2026-12-30.json`. The file is explicitly marked `scored: false`.

### Reliability fixes prompted by the exploratory run

- PDF mathematical values/equations and plain numbered prose are less likely to become headings; nested PDF headings require typographic support when geometry is available.
- Repeated top/bottom text on at least three pages is excluded from structural interpretation as a running header. Chapter headings with separate title lines are recognized for contents matching; appendix section markers require a labeled heading rather than prose starting with “Appendix”.
- DOCX source-code-style paragraphs are excluded from numeric citation parsing. Author-date-only documents with no numeric in-text citations remain partial but no longer emit numeric-reference cross-check findings.
- Sequence anomalies involving non-high-confidence printed labels are potential warnings, not confirmed errors; C3 coverage remains partial when labels are uncertain.

These fixes are covered by positive/negative tests. The exploratory comparison showed fewer machine-generated findings in several examples, but finding-count reduction is not an accuracy result. Remaining observed output includes 68 C1 and 18 C4 findings on the Stanford dissertation, 12 C5 findings on arXiv `2612.41815`, partial/unavailable checks on multiple PDFs, and four C6 placeholder detections in the ArsClassica manual. These findings have not been independently adjudicated.

### Latest verification

- Focused parser/check tests: **34 passed in 0.49s**.
- Complete test suite with LibreOffice discoverable: **52 passed in 33.67s**.
- Post-fix synthetic development benchmark: **18 fixtures**, TP=8, FP=0, FN=0, micro/macro precision/recall/F1=1.0, **0 integrity failures**, median total processing time **0.018203 seconds**. This measures only the synthetic development set; it does not validate real-document accuracy. The already-consumed holdout was not rerun.
- All 12 source hashes matched before and after; no extraction errors occurred. Representative local extraction/audit timings were 1.212s/0.057s for the 198-page Stanford dissertation, 2.797s/0.049s for the 118-page Aalborg thesis, and 6.146s/0.001s for the nine-page rendered DOCX manual. These are single-run exploratory timings, not benchmark guarantees.
- The DOCX manual's C8 package check passed. Its C3 and C5 checks were unavailable; C6 found four literal “Lorem ipsum” examples; C7 remained partial for unsupported citation style. This is not a blank thesis template.
- Real-document accuracy is **not established**. The next gate is independent human annotation of a permission-cleared development subset, followed by a fresh independently annotated holdout reviewed by a second person. The synthetic holdout is consumed and cannot be reused.

The LibreOffice folder is not in the default user `PATH`. To run WordSafe with rendered DOCX checks in this PowerShell window:

```powershell
$env:PATH = 'C:\Program Files\LibreOffice\program;' + $env:PATH
Get-Command soffice
```

## Follow-up verification — 2026-12-31

### Code state

- `main` is at `773b41f` (PRs #1, #2 and #3 merged; PR #3 is the caption fix, `25d6805`). The test results below were run on `25d6805`, whose files are identical to `773b41f`. Changes since the 2026-12-30 run: DOCX table-cell and content-control extraction, contents ending at an unnumbered Introduction, heading-number separator, wrapped DOI lines, Roman-letter words rejected as page labels, LibreOffice timeout handling, and wrapped figure/table references not treated as captions. See [IMPLEMENTATION_LOG.md](./IMPLEMENTATION_LOG.md).

### Automated suite

- Without LibreOffice on `PATH`: **71 passed, 3 skipped in 2.81s** (74 collected). Skips: `tests/test_extract.py` lines 129, 145 and 174, "LibreOffice is required to verify DOCX rendering."
- With `C:\Program Files\LibreOffice\program` on the session `PATH` (`soffice.com` resolved): **74 passed in 55.68s**.
- The wrapped-caption tests were confirmed to fail without the fix: with `_is_wrapped_reference` stubbed to return `False` in memory, both negative cases produced a caption.
- The synthetic development benchmark was not rerun for this snapshot.

### Local real-report agreement (development report R01)

- Labels are AI-made and not human verified; figures below are agreement, not accuracy. R01 is a development report; holdout reports were not used.
- Ran the same report through `49279ac` (before the caption fix) and `25d6805` (after). Source SHA-256 unchanged in both runs.

| Check | Label | Before fix | After fix |
|---|---|---|---|
| C1, C2 | No contents section | not applicable — agree | not applicable — agree |
| C3 | No confirmed page-label error | passed — agree | passed — agree |
| C4 | Figure and table sequences complete | 2 extra duplicate-caption findings — disagree | passed; captions match the labelled sequence — agree |
| C5 | Heading numbering continuous | passed — agree | passed — agree |
| C6 | No leftover markers | passed — agree | passed — agree |
| C7 | 2 author-date citations without a bibliography entry | partial, no finding — missed | partial, no finding — missed |
| C8 | Not applicable to PDF | not applicable — agree | not applicable — agree |

- Labelled findings matched: 0 of 2 in both runs (both are author-date citations, outside C7 scope). Extra findings: 2 before, 0 after. This is one report and does not measure general behaviour.
- Remaining labelling: three reports partly done, six not started. A fresh, human-reviewed holdout is still required before any real-world accuracy claim.

## Verification gate

Do not mark Phase 1.5 complete or “ready” until the benchmark inventory, frozen holdout protocol, actual results, failures, regression suite, and limitations are recorded. If licensed real documents or human-reviewed ground truth remain unavailable, report the exact blocker and classify readiness accordingly.
