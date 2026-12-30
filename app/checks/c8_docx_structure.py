from app.checks.common import issue
from app.models import AuditOptions, Document, Issue


def run(document: Document, options: AuditOptions) -> list[Issue]:
    structure = document.docx_structure
    if structure is None:
        return []

    issues = [
        issue(
            "C8",
            warning.message,
            warning.evidence,
            severity="warning",
            rule_id="c8.docx_structure_warning",
            confidence="high",
        )
        for warning in structure.warnings
    ]
    if structure.field_count("TOC") and structure.update_fields_on_open is not True:
        setting = (
            "disabled"
            if structure.update_fields_on_open is False
            else "not configured"
        )
        issues.append(
            issue(
                "C8",
                "A table-of-contents field may contain stale entries; Word is not configured to refresh fields automatically.",
                f"TOC field found; automatic field refresh is {setting}. Verify the displayed entries and page numbers in Word.",
                severity="warning",
                rule_id="c8.toc_refresh_not_enabled",
                confidence="medium",
            )
        )
    return issues
