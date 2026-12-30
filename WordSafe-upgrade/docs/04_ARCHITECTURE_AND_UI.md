# 04 — Architecture and UI

Proposed logical boundaries, not assumed repository structure. Reuse current stack and adapt interfaces.

Ingestion -> parser/rendering -> unified document model -> document type/section classifier -> rule registry + reference profile -> deterministic/semantic/visual validators -> finding aggregation -> audit workspace -> later correction/editor -> rerender/revalidate/export.

## Contracts
Document model: document/version ID, original hash, pages (physical index, printed label, dimensions), blocks (stable ID, raw/normalized text, bbox, style, role, source offsets), heading tree, captions/objects, tables, citations, bibliography, equations, extraction warnings. Keep coordinate transforms for viewer zoom/rotation. DOCX source anchors should map to rendered page evidence; PDF coordinates alone are not editable anchors.

Finding: ID, rule ID/version, document version, category, status, severity, confidence or unknown, evidence spans (page, bbox, block ID, raw excerpt), expected, observed, reference rule source, explanation, proposed patch, fix policy, related findings. Deduplicate by rule/root cause/location; retain linked evidence. Do not use uncalibrated numerical confidence as probability.

Audit run: input hashes, profile/version, check outcomes, coverage, parser warnings, timing, findings, tool versions. A check can pass only if applicable and evaluated. Persist only per current session policy unless user opts in.

## UI evolution
Keep WordSafe's muted green design, overview, sidebar, category grouping, original download and limitation disclaimer. Add upload reference step and document-type override. Dashboard: confirmed/potential/recommendations/unassessed, coverage and profile. Findings: filter by severity/category/status, search, page and section, evidence highlight, expected/actual, source rule, proposed action, related issues. Clicking finding opens exact page in viewer. Keyboard navigation, accessible contrast, responsive layout, loading/error states and clear unsupported-file messages. Export audit JSON/Markdown or annotated PDF where supported. No fake buttons or demo metrics in production.

Future workspace: left outline, center paginated document viewer/editor, right findings and reference evidence; review mode vs edit mode; changes panel, undo/redo, export. Maintain original version and explicit save/export.

## Candidate tools (evaluate only if needed)
PDF: PyMuPDF/pdfplumber (review licence); DOCX: python-docx/OOXML; rendering: LibreOffice or existing renderer; academic structure: GROBID/Docling if resources permit; OCR: Tesseract; viewer: PDF.js; similarity: RapidFuzz; grammar: LanguageTool; metadata: Crossref/OpenAlex; math: standard Python/SymPy. Do not install all. Prefer current dependencies and local CPU. Optional LLM provider only with explicit consent and cost controls.

## Security and reliability
Validate file type/size, bound page count and processing time, reject dangerous archives/macros or isolate parsing, no shell execution from file content, no remote fetch from document URLs by default, sanitize rendered HTML, prevent path traversal, isolate sessions, clean temporary files, redact logs, never commit secrets or private PDFs. Treat prompt injection as untrusted document text. Provide cancellation and graceful partial results. No public tunnel needed.
