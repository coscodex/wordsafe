# WordSafe — prototype upgrade plan

This is a planning overlay for the existing WordSafe repository, not a replacement application or a claim about its implementation. Merge these documents into the existing repository; do not overwrite its README or AGENTS.md without reviewing them. Initial planning was based on prototype screenshots and a private local regression document; document identity and content-derived observations are intentionally omitted from this repository. No institutional guidelines were supplied. All proposed thresholds are engineering targets, not measured performance.

## Product goal
Audit academic documents against general consistency rules and optional institution/venue-specific requirements; explain findings with exact evidence; later allow safe corrections and direct editing in a unified workspace. Preserve original files. No additional paid services required for the baseline.

## Reading order
1. docs/01_EXISTING_PROTOTYPE_AUDIT.md
2. docs/02_VALIDATION_RULES.md
3. docs/03_REFERENCE_ENGINE.md
4. docs/04_ARCHITECTURE_AND_UI.md
5. docs/05_CORRECTION_AND_EDITOR.md
6. docs/06_TESTING_AND_ROADMAP.md
7. AGENTS.md (merge with existing agent instructions)

## Scope gates
First repair the current seven checks and establish regression tests. Next introduce reference profiles, broader checks and evidence navigation. Only after reliable auditing, implement correction and editing. PDF audit is not equivalent to editable PDF reconstruction. Preserve the existing green visual identity and working routes. The local agent must inspect the actual stack before selecting dependencies.
