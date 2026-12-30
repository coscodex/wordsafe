# 03 — Reference document engine

## Workflow
Upload target PDF/DOCX and optional reference files: official guidelines, DOCX template, venue instructions, professor rubric, approved sample. User selects document type, submission stage and applicable authority. Parse references, extract candidate rules, show source passages and inferred rules for approval, compile a versioned profile, run applicable checks, display comparison and correction options. No reference is required for general consistency mode.

## Rule representation (illustrative)
```json
{"id":"body.font.size","profile_version":"1","scope":"body.paragraph","operator":"equals","expected":12,"unit":"pt","tolerance":0.2,"authority":"official_guideline","strength":"mandatory","source":{"file_id":"ref-1","page":4,"quote":"Body text must be 12 pt"},"inferred":false,"approved":true,"fix_policy":"preview_then_apply"}
```
Use schema validation, allowlisted operators and explicit applicability; never execute arbitrary instructions from uploaded files. Inferred style from samples is a recommendation until confirmed. Explicit rules may be mandatory, recommended or conditional. Conflicting authorities require user resolution; venue-specific instructions can override generic defaults when applicable. Keep rule provenance, effective date, version, source hash and user overrides.

## Comparisons
Expected vs observed, unit/tolerance, exact target location, reference page/quote, status and fix eligibility. Examples: font, margins, column count, abstract word limit, heading styles, cover fields, section order, caption position, citation style, page numbering, mandatory disclosures. Do not compare scientific content against sample text or copy sample author names. Do not force sample page counts.

## Profiles
General report, thesis/dissertation, research proposal, journal/conference paper, assignment/lab report. Later add versioned IEEE venue-specific, ACM, APA, Springer and university profiles from verified official documents; no invented universal IEEE rules. User can save/export profile JSON and reuse it. RAG is optional for ambiguous guidelines; deterministic checks consume compiled rules. Cache by reference hash and version; invalidate on changes. External AI off by default for confidential files.

## Acceptance
Two conflicting guidelines surface conflict; a sample-only font is inferred; no-reference mode works; wrong profile can be changed and rerun; missing reference text yields unassessed; source evidence opens exact page; profile version is recorded in audit. Test explicit vs inferred and mandatory vs optional rules separately.
