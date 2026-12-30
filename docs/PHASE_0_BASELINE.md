# Phase 0 — baseline and reproduction

**Captured:** 2026-12-27, before application source changes.

## Workspace and recovery

At baseline, WordSafe was one project inside a shared parent Git working tree with no `HEAD` commit. At capture time:

- WordSafe application, test, and requirements files were staged as new files; `README.md`, `app/main.py`, both templates, and `tests/test_app.py` had additional unstaged edits.
- `app/static/app.css` and all `WordSafe-upgrade` material were untracked.
- There were unrelated staged/untracked files outside WordSafe. They were not edited or staged.
- A pre-change local recovery checkpoint is recorded in [IMPLEMENTATION_LOG.md](./IMPLEMENTATION_LOG.md). It preserves project file bytes, the current status, patch snapshots and Git index. No remote push or destructive Git operation occurred.

The project contains a FastAPI/Jinja application, eight independently implemented checks, PDF/DOCX extraction, OOXML structure inspection, temporary upload sessions, templates/CSS, and pytest fixtures. Runtime dependencies are listed in `requirements.txt`; test coverage is split across `tests/test_checks.py`, `tests/test_extract.py`, and `tests/test_app.py`.

## Baseline test commands

Commands were run from the WordSafe project directory:

| Command | Result |
|---|---|
| `.venv\Scripts\python.exe -m pytest -q tests/test_checks.py tests/test_extract.py` | **14 passed in 0.83s** |
| `.venv\Scripts\python.exe -m pytest -q` | **Collection error** in `tests/test_app.py`: installed Starlette TestClient says `httpx2` must be installed. App tests did not run. |
| After declaring/installing `httpx2>=2.0.0`, `.venv\Scripts\python.exe -m pytest -q` | **19 passed in 1.86s**, before application source changes. |

The full-suite blocker is caused by dependency resolution: FastAPI 0.168.5 installed Starlette 1.11.2; `httpx2` is not installed or declared in `requirements.txt`. LibreOffice/soffice is unavailable, so DOCX page rendering cannot be exercised in this environment.

## Private regression input

A user-provided private academic document was tested locally during the baseline investigation. Its identity, contents, derived findings, and file hash are intentionally omitted from this repository. The source file and its audit output were kept outside the project.

## Other defects verified from source

- C1/C2 parse TOC entries independently using a line-oriented regex; they can silently return no issues when a TOC exists but entries are not recognized. C1’s PDF fallback can treat generic numbered lines as headings and miss a TOC/body heading mismatch.
- C3 counts a gap over unknown pages and can also report the intervening pages as unnumbered, so one uncertainty can be represented as multiple errors. It has no explicit numbering-reset model.
- C4 mixes caption, list-of-figures/tables, and prose-reference recognition; its numeric sequence restarts at 1 globally, not by chapter. It does not model continued tables.
- C5 reports duplicate and out-of-order findings independently for a single duplicated sequence and does not maintain a section/heading tree.
- C6 finds only a small placeholder vocabulary, reports evidence without page/paragraph location, and returns only the first occurrence of a forbidden term.
- C7 range syntax is not expanded (`[1-4]` yields only endpoints via digit extraction); duplicate numbered entries overwrite each other; any early “References” line can become the bibliography boundary.
- `run_checks` returns a flat issue list. `main._render_results` assembles coverage from a hard-coded available-check list, marking zero-findings as “Clear” even if a check could not extract its target. `Issue` has only `error`/`warning`, no stable ID, evidence anchor, confidence or explicit expected/observed fields.
- DOCX body paragraphs are extracted first and all table cells appended afterwards, losing document reading order. `python-docx`’s public `document.paragraphs`/`document.tables` view also omits nested table structure and content inside some wrappers.
- The PDF extractor stores page text only (no spans, bounding boxes or role confidence), and does not close the opened PDF explicitly.
- DOCX structural inspection has ZIP size/count bounds and is read-only; inherited header/footer relationships and full numbering/style resolution are not yet modeled.
- DOCX TOC warning is appropriately heuristic, not proof of stale content.

## Baseline benchmark limits

The private regression document is excluded from the repository and is not benchmark ground truth. The synthetic benchmark is not representative of population-level behavior; report its scope and limitations and do not claim real-world accuracy from it.
