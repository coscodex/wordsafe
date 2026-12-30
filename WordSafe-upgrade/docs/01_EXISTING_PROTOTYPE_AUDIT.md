# 01 — Existing prototype audit

## Privacy note

The initial prototype review used a private academic document supplied by the user. Its identity, content, and document-specific findings are intentionally omitted from this repository. The source document and raw audit output remain outside the project.

## Verified product characteristics

- Local, read-only upload and audit workflow.
- Original document download is preserved.
- Results include grouped findings, evidence, check coverage, and limitations.
- The application supports PDF and DOCX input, with extraction and validation limits documented separately.
- Document type is selected by the user; automatic classification is not implemented.

## General review priorities

- Keep page labels separate from table-of-contents and figure/table-list values.
- Distinguish headings from numbered prose, equations, code, and running headers.
- Treat uncertain caption/list matches as potential findings rather than confirmed defects.
- Mark unsupported citation styles and unavailable extraction as partial or unavailable, not passed.
- Preserve each finding's source evidence when grouping repeated instances.
- Require human review before changing research content or applying a correction.

These are general engineering priorities, not claims about any particular academic document.

## Future UI considerations

Retain the existing visual design. Potential future improvements include document preview, clickable evidence, richer filters, profile selection, and downloadable audit reports. Preserve original downloads and temporary-session privacy.
