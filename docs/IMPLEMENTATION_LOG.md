# WordSafe implementation log

## Phase 0 — baseline and repository scope

- Inspected the existing FastAPI/Jinja application, extraction modules, C1–C8 checks, UI, tests, requirements, and upgrade documentation. Preserved the existing application rather than rebuilding it.
- Added the missing `httpx2>=2.0.0` test dependency required by the installed Starlette TestClient. After installing from the updated requirements, the complete baseline suite passed: **19 tests**.
- A user-provided private academic document was inspected locally during development. Its identity, content, hash, and document-specific audit results are intentionally omitted here and are not included in the repository.

## Phase 1 — shared understanding and validation

- Added shared parsing for PDF/DOCX content, source anchors, headings, contents entries, captions, citations, references, and section structure.
- Updated C1–C8 to use shared entities, stable issue IDs, confidence and evidence, and explicit passed/findings/partial/unavailable/not-applicable coverage.
- Added extraction, parser, check, and upload regressions, including Unicode, layout, numbering, citation, nested-table, and source-integrity cases.
- Updated the read-only results UI to show scope-specific passed descriptions, grouped repeated findings, and evidence anchors.
- Final Phase 1 regression suite: **41 passed in 1.78s**. The results and limits are documented in [PHASE_1_VERIFICATION.md](./PHASE_1_VERIFICATION.md).

## Phase 1.5 — synthetic benchmark

- Added a first-party 26-fixture synthetic corpus: 18 development fixtures and eight holdout fixtures, with annotations, generation scripts, evaluation scripts, and a holdout freeze record.
- Development benchmark: **18 fixtures**, TP=8, FP=0, FN=0, micro precision/recall/F1=1.0, zero integrity failures. This measures synthetic cases only.
- The holdout was run once and is consumed. It had no scoreable expected-finding denominator, so precision, recall, and F1 are undefined; it is not reported as a perfect score.
- The full suite passed **41 tests** after benchmark implementation. Methodology and initial results are in [BENCHMARK_METHODOLOGY.md](./BENCHMARK_METHODOLOGY.md) and [PHASE_1_5_VERIFICATION.md](./PHASE_1_5_VERIFICATION.md).

## LibreOffice verification

- Verified LibreOffice 26.8.4.1 rendering with generated DOCX files, including Roman page fields, multi-section portrait/landscape output, original-file integrity, timeout handling, and concurrent rendering.
- Isolated each rendering operation with its own temporary LibreOffice profile after a concurrent conversion exposed shared-profile contention.
- With LibreOffice discoverable, the suite passed **46 tests**; without it, the fallback suite passed **43 tests with 3 rendering tests skipped**. Unsupported page checks remain unavailable rather than passing.

## 2026-12-30 — real-document exploratory follow-up

- Audited twelve user-supplied candidate documents locally through the shared extraction and C1–C8 path. The run covered 567 pages, produced no extraction errors, and all source hashes matched before and after auditing.
- The documents were exploratory inputs, not a labeled benchmark. No precision/recall/F1 claim was calculated. Raw documents were kept outside the repository and are not included.
- Added synthetic positive/negative regressions for parser issues observed during the exploratory run: equation/prose heading false positives, repeated running headers, separate chapter-title lines, appendix prose, code-styled citation text, author-date references, and uncertain page labels.
- Focused parser/check tests passed: **34 passed in 0.49s**. The complete suite with LibreOffice discoverable passed: **52 passed in 33.67s**.
- Re-ran the synthetic development benchmark after these fixes: **18 fixtures**, TP=8, FP=0, FN=0, micro/macro precision/recall/F1=1.0, zero integrity failures, median processing time 0.018203 seconds. The consumed holdout was not rerun.
- The real-document output remains unscored and unadjudicated. Independent annotations and a fresh second-reviewed holdout are required before making real-world accuracy claims. Phase 2 remains unimplemented.

## Publication and privacy

- The WordSafe repository is scoped separately from the shared parent workspace. Existing parent workspace changes and its Git index are not part of this repository.
- Private local handover material, private academic source files, virtual environments, caches, and runtime data are excluded. No raw academic documents are committed.
- Do not transmit confidential documents externally. Preserve uploaded originals and keep real-document evaluation claims within the measured scope.
