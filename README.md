# WordSafe

WordSafe is a local, read-only academic document auditor. Upload a text-based PDF or DOCX report to review structural findings, evidence locations, and the checks that could or could not be evaluated. The original upload is retained unchanged for download.

## Implemented in Phase 1

- PDF and DOCX text extraction with source anchors; PDF blocks retain page geometry.
- Shared document understanding for contents entries, headings, figure/table captions, numeric citations, and numbered references.
- Checks C1–C8 for contents, page numbering, figures/tables, heading numbering, leftover text, numeric references, and DOCX package structure.
- Explicit passed, findings, partial, unavailable, and not-applicable statuses. A passed check now describes its evaluated scope.
- Repeated findings grouped by rule while keeping each finding, evidence location, and issue ID.
- Temporary local sessions, a read-only upload workflow, and byte-for-byte download of the uploaded original.

Latest automated suite (2026-12-31): **71 passed, 3 skipped** without LibreOffice on `PATH` (the three skips need LibreOffice); **74 passed** with LibreOffice discoverable. A local real-report set with AI-made, not human-verified labels is being built; results against it are reported as agreement, not accuracy, and no real-world accuracy claim is made. See [Phase 1.5 verification](docs/PHASE_1_5_VERIFICATION.md).

## Checks

| ID | Check | Current scope |
|---|---|---|
| C1 | Contents and headings | Parsed contents entries compared with recognized headings within the contents depth |
| C2 | Contents page numbers | Resolvable entries compared with printed labels on mapped heading pages |
| C3 | Printed page sequence | Extracted Arabic/Roman page labels and sequence transitions |
| C4 | Figures and tables | Text captions, parsed figure/table lists, and numbered references |
| C5 | Heading numbering | Recognized numbered headings, excluding ordinary numbered lists |
| C6 | Leftover text | Built-in placeholder patterns and user-supplied terms in extracted text |
| C7 | Citation references | Numeric in-text citation blocks compared with numbered bibliography entries |
| C8 | DOCX structure | Fields, section records, and package warnings; not applicable to PDF |

These checks do not guarantee that a document is correct or ready for submission. See [known limitations](docs/KNOWN_LIMITATIONS.md) for exclusions and uncertain heuristics.

## Requirements and privacy

- Python 3.11 or newer.
- LibreOffice is optional. It is required for DOCX-to-PDF rendering and page-based DOCX checks; without it those checks remain unavailable rather than passing.
- Dependencies are open-source Python packages listed in `requirements.txt`. `httpx2` (BSD-3-Clause) is required by the installed Starlette `TestClient` used in the test suite.
- Uploads are processed by the local application and held in a temporary session directory. No external document-processing service is used. The app is not designed for public multi-user deployment.
- PDF and DOCX uploads are limited to 20 MB each. Scanned/image-only PDFs are not supported.

## Install and run

Windows PowerShell:

```powershell
cd WordSafe
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
# Optional: make LibreOffice discoverable for this PowerShell session.
$env:PATH = 'C:\Program Files\LibreOffice\program;' + $env:PATH
python -m uvicorn app.main:app --reload
```

macOS/Linux:

```bash
cd WordSafe
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000`. To run the full automated suite from the project directory:

```powershell
python -m pytest -q
```

To enable DOCX rendering, install [LibreOffice](https://www.libreoffice.org/download/download-libreoffice/) and make sure its `program` folder is on `PATH` before starting WordSafe. The standard Windows install folder is `C:\Program Files\LibreOffice\program`; add it to the current PowerShell session with the command above, or add it to your user `PATH` and reopen VS Code. Verify with `Get-Command soffice`. If it is not on `PATH`, WordSafe reports rendered-page checks as unavailable.

## Project status and roadmap

- **Phase 1 — complete locally:** shared extraction/understanding, C1–C8 checks, evidence, coverage states, and regression tests.
- **Phase 1.5 — in progress:** LibreOffice behavior is verified, supplied real documents were screened in an unscored exploratory run, and parser fixes from that run are merged (PRs #1 and #2). A wrapped figure/table reference fix is merged (PR #3). Local real-report labelling is under way (1 of 10 reports done, 3 partly done); labels are AI-made and still need human review, and a fresh human-reviewed holdout is still missing.
- **Phase 2 — paused:** optional reference documents and a reviewable, versioned compliance profile are not implemented.
- **Later phases:** broader research-quality checks, user-approved corrections, and an integrated editor. Not implemented.

The current workflow remains useful without reference documents. See [the engineering addendum](WordSafe-upgrade/docs/WordSafe_V1_ENGINEERING_ADDENDUM.md) for constraints and [the upgrade documentation](WordSafe-upgrade/README.md) for the historical proposal set; those documents describe planned work, not current capabilities.

## Documentation

- [Phase 0 baseline](docs/PHASE_0_BASELINE.md)
- [Phase 1 verification](docs/PHASE_1_VERIFICATION.md)
- [Known limitations](docs/KNOWN_LIMITATIONS.md)
- [Implementation log](docs/IMPLEMENTATION_LOG.md)
- [Benchmark annotation format](benchmarks/README.md)
- [Phase 1.5 benchmark plan](docs/PHASE_1_5_BENCHMARK_PLAN.md)
- [Phase 1.5 verification](docs/PHASE_1_5_VERIFICATION.md)
