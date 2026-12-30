# Benchmark methodology

## Independent ground truth

For synthetic cases, the fixture generator records each deliberately injected defect before invoking WordSafe. Clean cases record valid constructs that should not trigger findings. The annotation is not generated from the audit result. Synthetic annotations are provisional with respect to real-world behavior, even when the injected defect is known exactly.

For real documents, an annotator must inspect the referenced content and evidence independently of WordSafe. Record the source URL, license or usage conditions, acquisition date, split, and human-review state. Do not place private or non-redistributable documents in the repository. A second reviewer should independently label the final holdout and adjudicate disagreements.

## Finding matching

Each ground-truth finding has a unique annotation ID, check ID, rule ID, expected severity, and evidence location. Match an actual finding only when its check and rule IDs agree and its location agrees:

1. Use an exact source block anchor when the annotation defines one.
2. Otherwise use the expected PDF page and, when specified, printed page label.
3. Use an exact normalized evidence quote only as a fallback for synthetic fixtures whose generated text is unique.

Each actual finding can match at most one annotation; each annotation can match at most one actual finding. Extra duplicate findings are false positives. A finding with the wrong rule or location does not count as a true positive; record it as a false positive plus the unmatched expected finding as a false negative. Potential warnings are reported separately from confirmed errors and are not silently promoted to confirmed findings.

## Metrics

For each check and split, report:

- `TP`: matched expected findings.
- `FP`: unmatched actual findings, including duplicates.
- `FN`: unmatched expected findings.
- Precision: `TP / (TP + FP)`.
- Recall: `TP / (TP + FN)`.
- F1: harmonic mean of precision and recall.
- Applicable documents and check executions.
- Fully covered, partial, unavailable, failed, and not-applicable counts.
- Coverage: fully evaluated applicable documents divided by applicable documents.

If a precision or recall denominator is zero, report the metric as undefined (`null`), not 100%. Micro averages sum counts before division. Macro averages average only defined per-check values and must list excluded checks. Never count an unsupported or unavailable check as a successful validation.

Report confirmed errors and potential warnings separately. Include confidence distribution and evidence-location accuracy; do not collapse them into a single score.

## Performance and integrity

Record extraction time, validation time, and total time separately with a monotonic clock. Record `tracemalloc` peak as Python-managed allocation only; it is not total process RSS and may omit native PyMuPDF memory. If process memory cannot be measured reliably on the active platform without adding a dependency, report it as unavailable.

Compute SHA-256 before and after every audit. A mismatch is a failed integrity test. Record file size and page count. Keep measurement conditions, interpreter, platform, dependency versions, fixture revision, and command with the result.

## Splits and leakage

Assign related documents, template families, and derived copies to one split. Use development results to change the implementation. Freeze holdout labels before final evaluation and run the holdout only after code changes stop. If holdout evidence is used to tune behavior, mark it consumed and do not describe it as untouched.

## Human-review checklist

- Is the behavior actually required by the document type and source?
- Is the finding supported by visible or structural evidence?
- Is the evidence location correct?
- Could the pattern be a valid list, reset, continuation, blank form field, or template convention?
- Is this defect confirmed, potential, unsupported, or not applicable?
- Does the severity reflect the consequence rather than parser certainty?
- Are valid counterexamples recorded?
- Was the annotation made without using WordSafe's finding as its source?
