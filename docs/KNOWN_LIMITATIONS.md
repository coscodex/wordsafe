# Known limitations after Phase 1

These limitations reflect the implementation and local verification recorded in [PHASE_1_VERIFICATION.md](./PHASE_1_VERIFICATION.md). WordSafe is read-only and does not change the uploaded source.

## Extraction and layout

- Scanned/image-only PDFs are unsupported; extraction requires a usable embedded text layer. OCR is not implemented.
- PDF reading order and heading/caption interpretation use geometry, font, numbering, and section heuristics. The tested two-column fixture covers a simple layout; complex columns, sidebars, floating text, unusual templates, and mixed text/image layouts may still be uncertain.
- Some PDFs replace punctuation or glyphs during text extraction. This can reduce title or caption matching accuracy even when the page looks correct.
- Printed page labels are inferred from header/footer geometry and carry confidence; uncertain labels are not equivalent to validated labels. An unnumbered initial cover is allowed. A backwards same-style sequence is a potential reset warning because intentional section resets cannot be distinguished from errors without a numbering profile.
- DOCX body paragraphs and nested tables are traversed in document order, but all possible OOXML wrappers, fields, tracked changes, text boxes, and inherited styles are not modeled.
- LibreOffice 26.8.4.1 is installed at `C:\Program Files\LibreOffice\program`, but this machine's default PowerShell `PATH` does not include that directory. DOCX page rendering was verified by adding the directory to a test-session `PATH`; application sessions launched without it report rendered-page checks as unavailable. Add the directory to the session before launching WordSafe or add it to the user `PATH` and reopen VS Code. Some DOCX structures still yield partial/unavailable printed-page checks when no printed number is present or fewer than two labels can be extracted.

## Rule coverage

- TOC checks compare parsed entries with recognized headings. The maximum depth present in the TOC bounds which document heading levels are required to appear there. Unusual TOC leaders, omitted page numbers, or nonstandard layout can yield partial coverage.
- A short line such as `Fig. 1.` directly under an unfinished line in the same column is treated as a wrapped body reference, not a caption (merged in PR #3). A genuine caption that consists only of a label and a full stop and follows an unfinished line in the same column would be missed.
- C4 can recognize textual captions and numbered references, but cannot reliably infer captions embedded in images or table graphics. A list entry that cannot be confidently tied to an extracted caption/body label is shown as a potential warning, not a confirmed error. A private local regression input exposed this uncertainty; its document-specific findings are intentionally not published here.
- Numeric citation ranges and numeric bibliography entries are supported. Author-date patterns are marked partial and are not cross-validated. Unusual numeric styles may also be reported as partial. Citation existence does not establish that a source is authentic, relevant, or correctly attributed.
- C8 inspects available DOCX package structure, fields, sections, styles, and numbering references. It does not recalculate Word fields, prove cached TOC freshness, or fully resolve bookmarks, cross-references, inherited section properties, or all style inheritance.
- Research-quality, plagiarism, AI-authorship, factual correctness, DOI authenticity, and external metadata checks are not implemented.
- The upload form’s document type is user-selected; automatic document classification is not implemented.
- The Phase 1.5 synthetic benchmark is reproducible but limited to 26 generated PDF/DOCX cases. It is not a real-world accuracy estimate. No licensed and human-annotated external corpus is included.
- The 2026-12-30 supplied-document run is exploratory and unannotated. It exposed remaining uncertainty in TOC matching and caption extraction on supplied theses. These machine findings are not independently adjudicated and must not be reported as confirmed document defects or used as accuracy metrics.
- PDF heading recognition now rejects several common mathematical/table-value patterns and repeated running heads, but bold mathematical expressions and unsupported heading styles can still be misclassified or missed. A layout can yield partial/unavailable heading coverage even when headings are visually present.
- Numeric citation validation remains unsupported for author-date styles. Such documents are marked partial and are no longer cross-validated as numeric-only references when no numeric in-text citations were detected. Citation-like text in code-styled DOCX paragraphs is excluded; PDF code blocks and other nonstandard citation contexts may still be uncertain.
- Lower-confidence extracted page labels produce potential warnings rather than confirmed page-sequence errors. Many real PDFs in the exploratory batch still have partial C3 coverage and require manual review.
- One supplied DOCX was a formatted manual rather than a thesis template. DOCX headings that use custom styles or direct formatting rather than recognized Heading styles may not be detected.
- The holdout was corrected once for a synthetic contents omission and is consumed rather than untouched. Future implementation changes require a fresh holdout.
- Image-only PDFs and malformed DOCX packages are exercised as extraction failures, not passed validation. Precision/recall denominators remain undefined where no scoreable expected finding exists.

## Validation, privacy, and future scope

- The local real-report validation set (outside the repository) uses AI-made labels that are not human verified. Comparisons against it are agreement figures, not accuracy. As of 2026-12-31 only one development report has a completed comparison; author-date citation issues in that report are missed because C7 does not evaluate author-date styles.
- Private local regression documents are excluded from the repository and are not representative accuracy benchmarks. There is no diverse, manually labeled holdout set, so precision, recall, and general false-positive rates are unknown.
- No private-document timing or finding details are published as benchmark evidence.
- The UI exposes issue identifiers, confidence, evidence, and per-check scope. Repeated issues sharing a rule are grouped while retaining each issue card and evidence location. It does not provide a document preview with click-to-highlight anchors or a downloadable audit report.
- Reference profiles, automatic correction, integrated editing, and format-preserving exports are outside Phase 1. Any future editing flow must preserve the original and operate on an explicitly separate copy.
- Processing remains local to the application; do not add external document-transmission services without explicit product/privacy review. The original upload is returned byte-for-byte unchanged by the download route.
- Sessions are temporary and in-memory; this prototype has no authentication, persistent profile store, multi-user isolation, or production deployment hardening. Do not expose it as a public service.
- The repository includes a benchmark annotation schema and protocol only. It contains no diverse labeled benchmark set and reports no general precision/recall measurements.
