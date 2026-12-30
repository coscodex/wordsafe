# 05 — Correction and editor (future phase)

Do not implement full editor until core auditing and reference validation pass gates. Design anchors/version contracts now.

## Correction policies
1. Mechanical: preview/apply approved font, spacing, margin, heading style or verified numbering changes on supported editable source.
2. Contextual: user approves grammar, terminology, citation insertion or rewrite; show before/after and evidence.
3. Manual: missing experiments, contradictory results, unverifiable sources, author details, signatures, equations with uncertain meaning. Never fabricate or silently resolve.

Patch contract: patch ID, document version, stable source anchor, expected original content/hash, replacement or style operation, linked finding, risk, approval, dependencies. Reject stale patches; group dependent changes atomically; rollback on failure. Preserve unrelated text, images, tables, equations, links, footnotes and metadata. Re-render and rerun affected checks; full audit before export. Record change log and unresolved issues.

## Editing strategy
DOCX-first for editable academic reports; evaluate native OOXML preservation vs browser rich-text model vs existing editor integration with a fidelity spike. PDF-first for review/annotation, not promise of arbitrary reflow. If only PDF is supplied, offer annotation or explicit best-effort conversion with loss warnings. LaTeX later with source/compile sandbox. Never market PDF conversion as lossless.

## User flow
Upload -> audit -> select finding -> jump to evidence -> preview patch -> accept/reject/edit -> save new version -> incremental validation -> full validation -> export DOCX/PDF and audit log. Manual editing supports headings, paragraphs, lists, tables, images, captions, page/section breaks, citation fields as fidelity allows. Undo/redo, autosave with session consent, keyboard shortcuts, stale finding indicators, conflict handling. Do not overwrite originals. Recompute TOC/page labels/cross-references after reflow using suitable renderer; verify actual output.

## Acceptance
Original hash unchanged; approved patch resolves intended finding; unrelated content preserved; stale patch rejected; undo restores previous version; export opens and renders; pagination and TOC rechecked; unsupported constructs disclosed. Test tables spanning pages, equations, headers/footers, images, multi-column sections and citations. Editor technology decision requires measured round-trip fidelity and licence review, not visual demo alone.
