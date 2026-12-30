# 06 — Testing, metrics and roadmap

## Benchmark design
Use licensed or synthetic fixtures plus user-authorized local documents. Annotate rule, location, expected outcome, severity and applicability; ambiguous findings adjudicated separately. Split by document/template family to avoid leakage. Include clean controls and seeded single/multiple errors. Measure per rule and document type; do not infer precision from aggregate flags.

| Metric | Definition |
|---|---|
| Precision | TP/(TP+FP) |
| Recall | TP/(TP+FN) |
| F1 | harmonic mean of precision/recall |
| False positive rate | FP/(FP+TN), only with defined negative opportunities |
| Location accuracy | correctly located matched findings / matched findings |
| Rule extraction accuracy | correctly extracted rules / evaluated rules, plus recall against annotated requirements |
| Coverage | evaluated applicable opportunities / all applicable opportunities |
| Correction success | intended violations resolved / applied fixes |
| Regression rate | corrected documents with new violations / corrected documents |
| Preservation | unchanged protected elements / protected elements |
| Latency/cost | p50/p95 time, peak memory, external calls and actual cost per document |

Undefined denominators are N/A. Separate detection confidence, severity and compliance. Compliance = weighted passed / weighted evaluated mandatory checks; report coverage and unassessed separately; no submission-ready claim if mandatory checks remain unassessed. Research quality rubric separate, not a scientific certification. Proposed initial release gates: all known deterministic regression fixtures pass; zero original-file mutation; zero new critical violations on correction fixtures; aim >=95% precision and >=90% recall on annotated deterministic holdout, report sample sizes and actual values. Targets not measured. Semantic checks require separate human evaluation.

## Regression fixtures
- Roman-to-Arabic numbering transitions, unnumbered title pages, and TOC/list values that must not become page labels.
- Nested headings with unusual Unicode separators, decimal prose that is not a heading, repeated TOC/body headings, and genuine duplicate or missing sibling cases.
- Table-list and body-caption numbering differences, missing table references, and split/continued tables where no continuation rule is specified.
- Citation groups/ranges, author-date, orphan/missing references, bibliography boundaries, and ambiguous author mentions. Establish expected outcomes from synthetic or permission-cleared independently labeled cases.
- Intentional blank signature vs TODO; scan/extraction failure unassessed; wrong document type override; multi-column reading order; conflicting reference rules; malformed uploads; stale patch; correction reflow.

## Phases and gates
| Phase | Work | Exit gate |
|---|---|---|
| 0 | Inventory repo, baseline tests, inspect parser behavior on authorized inputs, document root causes | Actual baseline and file-level plan recorded |
| 1 | Fix C1–C7 parsing and validation, classification, finding schema, deduplication | Known regression cases pass without suppressing true errors; positive/negative fixtures pass |
| 2 | Reference engine, profile approval/versioning, comparison UI | Explicit/inferred/conflict tests pass; no-reference mode preserved |
| 3 | Extended structural/visual checks, viewer evidence navigation | Rendered evidence and profile-aware formatting tests pass |
| 4 | Semantic/numeric/language/citation/research checks, optional AI | Evidence-backed results, uncertainty and privacy controls tested |
| 5 | Safe DOCX correction, versioning, preview and revalidation | Preservation and regression gates pass |
| 6 | Integrated editor, incremental checks, export fidelity | Round-trip and undo/redo tests pass |
| 7 | Production hardening, benchmarks, accessibility, resource limits | Measured results, documented limitations, reproducible release |

Phase 1 is the immediate implementation scope. Do not build everything in one agent run. Each phase records actual commands, files, test outcomes, limitations and approval before next phase. No fixed calendar estimate until repository inspection.
