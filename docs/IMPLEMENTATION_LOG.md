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

## 2026-12-30 — parser and extraction fixes (PRs #1 and #2)

- `b55b705` (PR #1, `parser-fixes`): DOCX table cells are tracked by element rather than `id()`, which had dropped cells in large tables; text inside DOCX content controls (`w:sdt`) is extracted in order; an unnumbered "Introduction" heading now ends the contents section; a heading number needs a separator (`3D Printing` is not heading 3); a wrapped DOI line is not a numbered reference. Tests: `tests/test_parser_regressions.py` (6).
- `dda535f` (PR #2, `small-fixes`): footer/header words made of Roman-numeral letters (`civil`, `did`, `mix`, `ill`) are no longer page labels; a LibreOffice render timeout now marks page checks unavailable with a warning instead of failing the audit. Tests: `tests/test_small_fixes.py` (10).

## 2026-12-31 — wrapped figure/table references (PR #3, `caption-fix`)

- `25d6805`: a line made only of a figure/table label and a full stop (for example `Fig. 1.`) that sits directly under an unfinished line in the same column is treated as the end of a wrapped body sentence, not a caption (`_is_wrapped_reference` in `app/understanding.py`). Real captions, labels after a finished sentence, and labels that are not directly below the previous line are kept.
- Tests: `tests/test_wrapped_captions.py` (6). Checked that the two negative cases fail without the fix: with `_is_wrapped_reference` replaced in memory by a stub returning `False`, both `Fig. 1.` and `Table 8.` were parsed as captions.
- Merged into `main` as PR #3 (`773b41f`).

## 2026-12-31 — local real-report agreement check (development report R01)

- A local validation set lives outside the repository (`%LOCALAPPDATA%\WordSafe\real-report-validation`). Ten reports are tracked: seven development and three holdout. Labels are **AI-made and not human verified**, so results against them are reported as agreement, not accuracy. Labelling status: one report done, three partly done, six not started. Holdout reports were not used for tuning.
- R01 (a development report) was audited with the code before the caption fix (`49279ac`, `main` before PR #3) and after it (`25d6805`). Source SHA-256 was unchanged in both runs.
  - Before: two extra C4 "duplicate caption number" findings, both caused by wrapped body-text references being read as captions.
  - After: no C4 findings; the extracted captions matched the labelled figure and table sequence exactly.
  - Both runs: the two labelled C7 issues were missed because they involve author-date citations, which C7 does not evaluate (it reports partial). All other labelled checks agreed in both runs.
  - Agreement on labelled findings: 0 of 2 matched in both runs; extra findings went from 2 to 0. One report is not a measure of general performance.
- Raw outputs and the comparison are stored only in the local validation folder; document names, quotes and hashes are not committed.

## 2026-12-31 — verification snapshot

- `.venv\Scripts\python.exe -m pytest -q` without LibreOffice on `PATH`: **71 passed, 3 skipped in 2.81s** (74 collected). The three skips are the LibreOffice rendering tests in `tests/test_extract.py`.
- Same suite with `C:\Program Files\LibreOffice\program` added to the session `PATH`: **74 passed in 55.68s**.
- The synthetic development benchmark was not rerun after PRs #1/#2 or the caption fix; the last recorded run is the 2026-12-30 entry above.

## Publication and privacy

- The repository has a GitHub remote (`coscodex/wordsafe`). `main` (`773b41f`) includes PRs #1, #2 and #3. `feature/phase-2-reference-engine` exists locally with no Phase 2 work on it.
- The WordSafe repository is scoped separately from the shared parent workspace. Existing parent workspace changes and its Git index are not part of this repository.
- Private local handover material, private academic source files, virtual environments, caches, and runtime data are excluded. No raw academic documents are committed.
- Do not transmit confidential documents externally. Preserve uploaded originals and keep real-document evaluation claims within the measured scope.
