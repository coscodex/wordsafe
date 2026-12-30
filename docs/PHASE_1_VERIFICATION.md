# Phase 1 — verification

Status: **Phase 1 implementation and local verification complete**. Phase 2, reference profiles, automatic corrections, and document editing were not started.

## Scope

Phase 1 introduced shared PDF/DOCX understanding, source evidence anchors, checks C1–C8, explicit coverage statuses, grouped findings, a read-only upload workflow, and byte-preserving original downloads.

A private user-provided regression document was used locally during development. Its identity, contents, derived findings, and file hash are omitted from this repository; neither the source nor its document-specific audit output is included.

## Regression tests

The final complete Phase 1 suite run was:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Result: **41 passed in 1.78s**. Coverage includes upload and original-byte checks, PDF/DOCX extraction, OOXML structure, C1–C8 behavior, evidence anchors, partial/unavailable statuses, grouped findings, and stable issue IDs.

The suite uses generated fixtures and verifies implementation behavior; it does not establish population-level precision or recall.

## Local application smoke test

A live Uvicorn smoke test verified the home page and stylesheet, DOCX upload, grouped findings and evidence anchors, unavailable page-based checks when LibreOffice was not discoverable, and a byte-identical original download. The test DOCX was generated locally and removed after the test.

## Limitations

- DOCX page rendering depends on LibreOffice. Without a discoverable `soffice`, rendered-page checks remain unavailable; text and package checks continue.
- DOCX paragraph anchors do not map to rendered physical-page positions.
- Citation, layout, and heading extraction remain heuristic and may produce partial or uncertain results.
- No independently annotated real-document holdout was available for Phase 1 verification.

## Decisions and compatibility

- Shared parsing is implemented in `app/understanding.py` rather than duplicating extraction heuristics in each check.
- `run_checks(document, options) -> list[Issue]` remains as a compatibility helper; the UI uses `run_audit(...) -> AuditReport` for explicit statuses and coverage.
- The existing FastAPI/Jinja workflow and visual identity were preserved.
- Uncertain findings remain warnings instead of being promoted to confirmed errors.
- `httpx2>=2.0.0` is declared because the installed Starlette TestClient requires it to collect and run API tests.

## Manual test

From the project directory:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000`, upload a text-based PDF or DOCX, inspect the per-check status, scope and evidence, and download the original to verify it remains unchanged.
