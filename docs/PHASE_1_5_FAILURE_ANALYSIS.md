# Phase 1.5 failure analysis

## Baseline follow-up defects corrected before benchmarking

These issues were found while finalizing Phase 1 and are included in the Phase 1.5 baseline; they are not benchmark-measured improvements:

1. **Ambiguous passed status:** the results panel said “Clear” without explaining what a check actually evaluated. It now says “Passed in scope” and shows a check-specific scope description.
2. **Repeated findings were not grouped:** repeated rule instances appeared as unrelated cards. Results now group repeated findings by stable check/rule while preserving every issue card, identifier, and evidence anchor.
3. **Issue-ID collision:** separate missing numeric references within the same citation block could have identical IDs because the expected reference was absent from the identity digest. The expected value is now included; regression tests cover `[4, 5]` in one block.
4. **Source anchor hidden in UI:** stable block anchors existed in the model but were not visible. Results now display the source block ID.

These corrections have positive and negative regressions and are included in the 41-test Phase 1.5 starting baseline.

## Generalized parser corrections verified in development

1. **PDF contents rows:** added a fallback that parses tabbed/dotted contents rows in PDF text blocks. This generalized the same row shape used for synthetic multi-column and single-column contents.
2. **C5 front-matter/reference exclusions:** C5 ignores the conventional unnumbered or chapter-numbered “References”, “Bibliography”, “Works Cited”, and Appendix titles in numbering-gap validation, avoiding false headings.
3. **Synthetic fixture correction:** a missing References entry was corrected in the multipage contents ground truth. This prevented a false C1 finding after the fixture had been rerun.

Development result after these corrections: 18 fixtures, TP=8, FP=0, FN=0, micro precision/recall/F1=1.0, 0 integrity failures. This is a synthetic score, not a real-world accuracy result.

## Exploratory real-document defects and follow-up

The 2026-12-30 supplied-document run is not annotated and therefore does not produce true-positive/false-positive labels. The following corrections were grounded in visible/extracted input examples and synthetic positive/negative regression cases; the remaining output must still be independently reviewed.

1. **Mathematical values mistaken for PDF headings.** The initial run on arXiv `2612.41815` produced 37 C5 findings, including decimal prose and equation fragments. `_pdf_heading` now rejects implausible heading-number components and math-heavy labels, and requires typographic support for nested headings when page geometry is available. The final exploratory run has 12 C5 findings for this paper; they are not all adjudicated. Regression coverage: `test_pdf_heading_detection_ignores_equations_and_unstyled_numbered_prose`.
2. **Running headers counted as repeated headings.** Stanford thesis chapter/subsection headers appeared at the same page edge across many pages and generated duplicate C5 findings. Repeated edge text on at least three pages is now excluded from structural segmentation while retained in source text. The thesis C5 check now passes, but only eight headings are recognized and C1 still emits 68 findings; this is unresolved extraction coverage, not proof of correctness. Regression coverage: `test_chapter_heading_matches_contents_and_repeated_running_headers_are_ignored`.
3. **Chapter front matter did not transition into body.** “Chapter 1” followed by a separate “Introduction” line was not recognized as a body heading. Chapter-style headings are now recognized and the separate title is combined for matching against the contents entry. The same thesis still has 63 unmatched TOC entries, so the broader TOC parser remains incomplete.
4. **Ordinary prose beginning with “Appendix” changed section segmentation.** Appendix markers now require a labeled appendix heading with heading typography; a regression verifies that “Appendix will…” in a body paragraph does not start an appendix section.
5. **Bibliography years and source-code brackets produced numeric citation findings.** Author-date years on their own line could be parsed as reference numbers, and `[1]`/`[160]` in a DOCX `Source Code` style were read as citations. Code-styled blocks are excluded; author-date-only documents with no numeric in-text citations remain partial without numeric cross-reference findings. The ArsClassica DOCX C7 findings changed from three to zero; C7 remains partial. Regression cases cover code and author-date input.
6. **Low-confidence page labels produced confirmed sequence errors.** C3 now classifies transitions involving a non-high-confidence label as potential warnings and reports partial coverage. A high-confidence skipped-page case remains a confirmed error. Regression coverage verifies both confidence paths.

The final exploratory run processed 12 documents (11 linked PDFs and one DOCX; 567 rendered/extracted pages) without changing any source hash. Results are recorded as unscored metadata in `benchmarks/results/exploratory_real_batch_2026-12-30.json`. The Stanford document still has 68 C1 and 18 C4 findings; arXiv `2612.41815` still has 12 C5 findings; and several documents have partial/unavailable statuses. These have not been manually adjudicated.

After the final code changes, focused parser/check regressions passed **34 tests in 0.49s** and the full suite with LibreOffice on the session PATH passed **52 tests in 33.67s**. No precision, recall, F1, or benchmark accuracy is reported for the external documents. A fresh, independently labeled holdout and a second reviewer are still required; the old synthetic holdout remains consumed.
