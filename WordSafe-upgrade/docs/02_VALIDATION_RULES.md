# 02 — Validation rule catalogue

Each rule has stable ID, applicable document types, scope, source, test fixtures, severity policy, evidence requirement and fix policy. Mandatory compliance requires an applicable authoritative rule; general advice is not a violation. Results: pass, confirmed violation, potential issue, recommendation, not applicable, unable to assess.

| Group | Checks | Method / exceptions |
|---|---|---|
| C1 | TOC existence, heading correspondence, missing/extra entries, spelling/case/numbering | Match normalized text but compare originals; TOC depth configurable; exclude lists and references unless relevant |
| C2 | TOC and list page accuracy | Physical index vs printed label vs PDF metadata; unknown label means unassessed |
| C3 | Printed sequence, duplicate/gap/reset, placement | Section-aware Roman/Arabic; cover and intentional blank pages; footer geometry and confidence |
| C4 | Figure/table existence, caption, number, list, references, placement, readability, continuation, attribution | Separate object/caption/reference; chapter numbering; multi-panel figures; split tables; avoid interpreting list header as prose |
| C5 | Heading hierarchy, duplicates, skips, order, punctuation | Normalize Unicode whitespace including zero-width separator; retain raw offsets; exclude decimals, equations, TOC and running headers; compare siblings only |
| C6 | TODO, lorem ipsum, template instructions, unresolved fields/comments | Signature/date fields may be intentionally blank; stage-specific rules |
| C7 | Citation mapping, orphan references, order, duplicates, metadata, author mentions, source relevance | IEEE numeric vs author-date; ranges/groups; bibliography exclusion; verify external metadata only with permission; no fabricated citations |
| S08–S15 | Mandatory sections/order, appendix, abbreviations, equations, empty/duplicate sections, cross-references | Document type and profile aware |
| F01–F20 | Page size, margins, fonts, size, line/paragraph spacing, alignment, indentation, headings, headers/footers, captions, columns, breaks, widows/orphans, image resolution/clipping, table overflow, blank pages, whitespace, equations, links | DOCX styles and rendered layout; PDF geometry estimates not exact source settings; allow tolerances |
| L01–L15 | Grammar, spelling, punctuation, academic tone, clarity, redundancy, coherence, tense, voice, language variant, undefined jargon, unsupported claims, placeholders | Preserve technical terms, citations and equations; optional AI suggestions |
| M01–M15 | Terminology, numeric values, features, stack, dates, entities, objectives, requirements, conclusions, abstract, tense, definitions, units, text/image and diagram consistency | Retrieve both passages; distinguish contradiction from legitimate context change |
| R01–R20 | Problem, objectives, research gap, contribution, method, dataset, setup, metrics, results, baselines, reproducibility, statistics, limitations, future work, conclusions, ethics, data/code availability, equations, evidence strength | Rubric by discipline and document stage; not proof of scientific validity; manual expert review |
| N01–N06 | Totals, percentages, weighted averages, unit conversions, rounding, table/graph agreement | Deterministic math with units and tolerances; missing operands unassessed |

## Parsing requirements
Preserve raw text and normalized text mapping, physical page, printed label, bounding box, font/style, block type, section ID and extraction confidence. Segment cover, front matter, TOC, lists, body, bibliography, appendices. Handle multi-column reading order, ligatures, zero-width characters, scanned pages and broken extraction. OCR only when necessary; expose quality limitations. Never treat missing extracted text as proof of missing content.

## Citation integrity
Separate syntactic validity, bibliographic identity and actual claim support. Crossref/OpenAlex are candidate metadata sources; absence is not proof of fabrication. Claim support requires accessible source text and evidence. Retraction checks require authoritative records. Plagiarism detection is not promised without appropriate corpus and permissions; do not claim AI authorship from writing style.
