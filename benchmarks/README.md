# WordSafe benchmark annotations

This directory contains first-party synthetic fixtures, annotations, and synthetic-only result files, plus an annotation schema. It does not yet contain an independently labeled real-document benchmark. The Phase 1.5 real-document batch recorded in the verification report is exploratory and unscored. Do not interpret its issue counts, private regression inputs, or unit-test counts as accuracy metrics.

The supplied real-document intake and per-file exploratory results are recorded in [exploratory_real_batch_2026-12-30.json](results/exploratory_real_batch_2026-12-30.json); source documents themselves are not included.

## Building a benchmark set

1. Use synthetic documents or documents whose licenses permit the intended use. Keep private or non-redistributable academic documents outside the repository.
2. Assign each fixture a stable, non-identifying `case_id`. Record a SHA-256 digest and license/permission basis; do not place confidential document text in annotation files.
3. For every check, annotate applicability and the expected outcome. For each expected finding, record the rule ID, severity, and evidence location. Record explicit no-finding cases too, so false positives can be measured.
4. Have a second reviewer independently label a holdout set and resolve disagreements before running WordSafe. Keep development and holdout documents separate.
5. Record the application revision and test protocol with each result set. Report per-check precision, recall, evidence-location accuracy, coverage, runtime, memory, and crashes; include denominators and unavailable/not-applicable cases.

The machine-readable format is [annotations.schema.json](annotations.schema.json). Scored result files require reviewed annotations. Unannotated exploratory runs must be labeled unscored and must not contain precision/recall claims.

## Phase 1.5 synthetic commands

From the WordSafe project:

```powershell
python benchmarks/scripts/generate_fixtures.py
python benchmarks/scripts/run_benchmark.py --split development
python benchmarks/scripts/run_benchmark.py --split holdout --freeze-holdout
python benchmarks/scripts/evaluate_results.py benchmarks/results/development_results.json
python benchmarks/scripts/evaluate_results.py benchmarks/results/holdout_results.json
```

The generated files, manifest, annotations and result JSON are synthetic and reproducible. They do not establish real-world accuracy or replace licensed real-document testing.

On Windows, if LibreOffice is installed in its standard location but `Get-Command soffice` fails, add its program directory to the current shell before running the benchmark:

```powershell
$env:PATH = 'C:\Program Files\LibreOffice\program;' + $env:PATH
```

Run the test suite and benchmark sequentially. Each rendering uses a separate temporary LibreOffice user profile, but LibreOffice itself remains a resource-intensive external process.
