# Phase 1.5 dataset inventory

## Status

At the start of Phase 1.5, the repository had synthetic unit-test fixtures and one private local regression PDF. It had **no** manifest-driven academic benchmark, no labeled real-world holdout, and no measured precision/recall. The private PDF is not redistributed and is not part of either split.

The Phase 1.5 synthetic corpus is now generated from first-party synthetic PDF/DOCX fixtures. It contains 26 manifests/cases: 18 development and eight holdout. Exact file hashes and byte sizes are recorded in `benchmarks/manifest.json`. Generic two-column layouts are not official publisher templates.

The held-out split contains clean, adversarial, corrupted and unsupported extraction cases. It was rerun after correcting the synthetic contents fixture for `adversarial-04`; it is not an untouched holdout for future changes.

## Inventory fields

Each manifest record must include:

- Stable document identifier and split.
- Synthetic or external source type; source URL when applicable.
- License/permission statement and acquisition date for external files.
- SHA-256, byte size, file format, document type, and physical page count.
- Layout characteristics and known valid structures.
- Applicable and unsupported checks.
- Annotation file and annotation status (`synthetic_injected`, `provisional_machine`, `human_confirmed`, or `adjudicated`).

## Real-document acquisition

No externally sourced academic document is currently included. Do not infer permission from public accessibility. Before adding a real PDF/DOCX, verify that its terms allow local benchmarking and repository redistribution, record the exact license and source URL, and keep any restricted source outside Git.

If the target corpus cannot be obtained without user action, the completion report must list exact links, license evidence, and download instructions for the missing categories. The real-world generalization gate remains open until independent human annotations are available.

## Exploratory external intake — 2026-12-30

Twelve supplied documents were processed locally as exploratory inputs: eleven linked PDFs (558 PDF pages) and one DOCX attachment rendered by LibreOffice to nine pages. The 567 total extracted/rendered pages include the DOCX rendering. The linked PDFs were downloaded to a unique system temporary directory for the run; no source documents were added to this repository. SHA-256 before/after matched for all twelve originals. The unscored summaries are in `benchmarks/results/exploratory_real_batch_2026-12-30.json`.

The batch comprises six arXiv research-paper PDFs; a University of York project-report-writing guide (not a student report); a Stanford dissertation; IIT Kanpur thesis guidelines; an Overleaf thesis-template PDF; an Aalborg University master's thesis; and the ArsClassica DOCX user manual (not a blank thesis template). The application has no `thesis` document-type option, so thesis and guideline inputs were run using the closest available `report` option; this choice is recorded in the result JSON.

License/permission screening is incomplete. The arXiv pages for `2612.42703`, `2612.45368`, and `2612.41815` display CC BY 4.0; `2612.42208`, `2612.44189`, and `2612.43717` display arXiv's non-exclusive distribution license. The York PDF carries a University copyright notice; the Overleaf listing says “Other (as stated in the work)”; the Stanford and Aalborg theses, IIT Kanpur guide, and ArsClassica document have no verified permission for redistribution in this review. No raw external document is retained in the repository.

These documents have no independent annotations, reviewer agreement, or frozen split. They are not scoreable and are not a holdout. The York guide and IIT Kanpur guideline are reference material rather than target reports; the Overleaf and ArsClassica items are templates/manual content rather than completed student submissions. Obtain reuse permission where needed, define valid structures and expected findings independently of WordSafe, and have a second reviewer adjudicate a fresh holdout before reporting real-document precision or recall.
