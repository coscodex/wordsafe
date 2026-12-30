# Phase 1.5 — generalization and reliability plan

## Purpose and scope

Phase 1.5 evaluates the existing read-only C1–C8 auditor across an independently annotated synthetic development/holdout corpus before reference-driven Phase 2. It does not add reference profiles, automatic corrections, OCR, research-quality scoring, or an editor.

The Phase 1.5 baseline is recorded in [PHASE_1_5_VERIFICATION.md](./PHASE_1_5_VERIFICATION.md). Private regression documents remain local and are not dataset fixtures or holdout items.

## Baseline recorded before benchmark changes

- Full suite: **41 passed in 1.78s**.
- A private regression input was used locally; its identity, contents, derived findings, and hash are intentionally excluded from repository documentation.
- LibreOffice/soffice is unavailable; rendered DOCX behavior remains unverified.
- No diverse, independently labeled benchmark data or general precision/recall result existed at Phase 1.5 start.
- A verified local recovery checkpoint was created before benchmark implementation. No GitHub remote or push is authorized in this phase.

## Dataset strategy

Target approximately 26 documents with synthetic academic content, first-party PDF/DOCX generation, and known injected defects. The planned mix mirrors project reports, two-column research papers, other research papers, theses, DOCX documents, and adversarial cases. Synthetic layouts are not institutional templates or real IEEE/publication samples.

Use an 18-document development split and an eight-document holdout split. Keep fixture families and derived variants within one split. Ground truth comes from generator specifications and independently recorded valid structures, never from WordSafe's output. Mark generated annotations `synthetic_injected` and not human-reviewed. Keep all private or redistribution-restricted real documents outside the repository.

If a diverse licensed real-world corpus is not available, report the shortfall and provide exact, license-checked acquisition links and instructions. Synthetic results alone cannot establish real-world generalization.

## Work sequence

1. Freeze the baseline, checkpoint, test result, private-input handling note, and LibreOffice status.
2. Add a fixture manifest, independent annotation format, synthetic document generator, and split assignments.
3. Build a deterministic benchmark runner and evaluator. Measure extraction, validation, and total time; report Python allocation peak separately from process memory.
4. Evaluate development fixtures, inspect false positives/false negatives and coverage, then fix generalized defects with positive and negative tests.
5. Re-run the complete test suite and development benchmark after each material correction.
6. Freeze holdout annotations before one final holdout evaluation. Any later tuning consumes the holdout and must be disclosed.
7. Record per-check and aggregate metrics, integrity hashes, limitations, and manual follow-up. Do not report empty denominators as 100%.

Detailed matching and metric definitions are in [BENCHMARK_METHODOLOGY.md](./BENCHMARK_METHODOLOGY.md). Dataset inventory and failure reports live in [PHASE_1_5_DATASET.md](./PHASE_1_5_DATASET.md) and [PHASE_1_5_FAILURE_ANALYSIS.md](./PHASE_1_5_FAILURE_ANALYSIS.md).

## Acceptance and stop conditions

- Every fixture has source/permission metadata, SHA-256, format, page count, layout description, check applicability, split, and annotation status.
- Every annotated defect has a stable ID, rule, expected behavior, severity, confidence, evidence, and location; clean cases explicitly record valid structures and empty expected findings.
- Runner failures, partial checks, unsupported styles, and unavailable rendering never count as passed coverage.
- The original input hash is unchanged after each audit.
- Results are reproducible from the manifest and scripts without network access.
- The report distinguishes synthetic-only measurements from verified real-world performance. If no licensed and independently annotated real holdout is available, the readiness assessment must say so and must not certify generalization.

## Dependencies and deviations

Prefer the installed PyMuPDF, python-docx, FastAPI, and Python standard library. Do not add paid services or send documents externally. Any new dependency requires a concrete need, license/security review, and recorded measurement. Phase 1.5 adds evaluation tooling only; it does not replace the shared extractor or checker architecture.
