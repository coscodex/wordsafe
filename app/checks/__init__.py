from app.checks import (
    c1_index,
    c2_index_pages,
    c3_page_numbers,
    c4_figures_tables,
    c5_headings,
    c6_leftover_text,
    c7_citations,
    c8_docx_structure,
)
from app.checks.c7_citations import AUTHOR_DATE_CITATION
from app.checks.common import normalize
from app.models import AuditOptions, AuditReport, CheckResult, Document, Issue
from app.understanding import title_key, understand_document

CHECK_LABELS = {
    "C1": "Contents & headings",
    "C2": "Contents page numbers",
    "C3": "Printed page sequence",
    "C4": "Figures & tables",
    "C5": "Heading numbering",
    "C6": "Leftover text",
    "C7": "Citation references",
    "C8": "DOCX structure",
}
def _check_result(
    check_id: str,
    document: Document,
    issues: list[Issue],
) -> CheckResult:
    if check_id == "C1":
        has_contents = any(section.kind == "contents" for section in document.sections)
        if not has_contents:
            return CheckResult(check_id, CHECK_LABELS[check_id], "not_applicable", reason="No contents section was detected.")
        if not document.toc_entries or not document.headings:
            return CheckResult(
                check_id,
                CHECK_LABELS[check_id],
                "partial",
                issues,
                "Contents entries or document headings could not be parsed reliably.",
                len(document.toc_entries),
                max(1, len(document.toc_entries) - len(document.headings)),
            )
        return CheckResult(check_id, CHECK_LABELS[check_id], "findings" if issues else "passed", issues, evaluated_count=len(document.toc_entries) + len(document.headings))

    if check_id == "C2":
        if not any(section.kind == "contents" for section in document.sections):
            return CheckResult(check_id, CHECK_LABELS[check_id], "not_applicable", reason="No contents section was detected.")
        if not document.pages:
            return CheckResult(check_id, CHECK_LABELS[check_id], "unavailable", reason="Rendered page locations are unavailable.")
        if not document.toc_entries:
            return CheckResult(check_id, CHECK_LABELS[check_id], "partial", reason="No contents entries were parsed.")
        if not any(page.printed_page for page in document.pages):
            return CheckResult(check_id, CHECK_LABELS[check_id], "unavailable", reason="Printed page numbers could not be extracted.")
        headings = document.headings
        unresolved = 0
        for entry in document.toc_entries:
            key = normalize(title_key(entry.title))
            same_number = [
                heading for heading in headings
                if entry.number is not None and heading.number == entry.number
            ]
            matches = same_number or [
                heading for heading in headings
                if normalize(title_key(heading.text)) == key
            ]
            if not matches or not any(
                page.pdf_page == matches[0].pdf_page and page.printed_page
                for page in document.pages
            ):
                unresolved += 1
        status = "partial" if unresolved else ("findings" if issues else "passed")
        reason = "Some contents entries could not be mapped to a printed page." if unresolved else ""
        return CheckResult(check_id, CHECK_LABELS[check_id], status, issues, reason, len(document.toc_entries) - unresolved, unresolved)

    if check_id == "C3":
        if not document.pages:
            return CheckResult(check_id, CHECK_LABELS[check_id], "unavailable", reason="Rendered page locations are unavailable.")
        known_indexes = [index for index, page in enumerate(document.pages) if page.printed_page]
        if not known_indexes:
            return CheckResult(check_id, CHECK_LABELS[check_id], "unavailable", reason="No printed page numbers could be extracted.")
        if len(known_indexes) < 2:
            return CheckResult(
                check_id,
                CHECK_LABELS[check_id],
                "partial",
                issues,
                "Fewer than two printed page numbers were available to validate a sequence.",
                len(known_indexes),
                1,
            )
        first_known = known_indexes[0]
        missing_labels = sum(
            page.printed_page is None
            for page in document.pages[first_known:]
        )
        uncertain_labels = sum(
            page.printed_page is not None
            and page.printed_page_confidence != "high"
            for page in document.pages[first_known:]
        )
        uncertain_issues = sum(item.status == "potential" for item in issues)
        unresolved = missing_labels + uncertain_labels + uncertain_issues
        status = "partial" if unresolved else ("findings" if issues else "passed")
        reason = (
            "One or more pages have no confidently extracted printed page number."
            if missing_labels
            else "One or more extracted page labels or sequence deviations need manual review."
            if unresolved
            else ""
        )
        return CheckResult(
            check_id,
            CHECK_LABELS[check_id],
            status,
            issues,
            reason,
            len(known_indexes),
            unresolved,
        )

    if check_id == "C4":
        evaluated = len(document.captions) + len(document.list_entries)
        if not evaluated and not issues:
            return CheckResult(check_id, CHECK_LABELS[check_id], "not_applicable", reason="No figure or table captions, lists, or numbered references were detected.")
        return CheckResult(check_id, CHECK_LABELS[check_id], "findings" if issues else "passed", issues, evaluated_count=evaluated)

    if check_id == "C5":
        numbered = [heading for heading in document.headings if heading.number]
        if not numbered:
            status = "not_applicable" if document.headings else "unavailable"
            reason = "No numbered headings were detected." if document.headings else "Heading structure could not be extracted."
            return CheckResult(check_id, CHECK_LABELS[check_id], status, reason=reason)
        return CheckResult(check_id, CHECK_LABELS[check_id], "findings" if issues else "passed", issues, evaluated_count=len(numbered))

    if check_id == "C6":
        if not document.text.strip():
            return CheckResult(check_id, CHECK_LABELS[check_id], "unavailable", reason="No text was available for placeholder checks.")
        return CheckResult(check_id, CHECK_LABELS[check_id], "findings" if issues else "passed", issues, evaluated_count=len(document.blocks or document.paragraphs or document.pages))

    if check_id == "C7":
        has_bibliography = any(section.kind == "bibliography" for section in document.sections)
        evaluated = len(document.citations) + len(document.references)
        has_author_date = bool(AUTHOR_DATE_CITATION.search(document.text))
        if not evaluated and not has_bibliography:
            if has_author_date:
                return CheckResult(
                    check_id,
                    CHECK_LABELS[check_id],
                    "partial",
                    reason="Author-date citations were detected; this version validates numeric citation styles only.",
                    unresolved_count=1,
                )
            return CheckResult(check_id, CHECK_LABELS[check_id], "not_applicable", reason="No numeric citations or bibliography section was detected.")
        if has_bibliography and not document.references:
            return CheckResult(check_id, CHECK_LABELS[check_id], "partial", issues, "A bibliography section was detected, but its entries could not be parsed.", 0, 1)
        if has_author_date:
            return CheckResult(
                check_id,
                CHECK_LABELS[check_id],
                "partial",
                issues,
                "Numeric citations were checked, but author-date citations were not evaluated.",
                evaluated,
                1,
            )
        return CheckResult(check_id, CHECK_LABELS[check_id], "findings" if issues else "passed", issues, evaluated_count=evaluated)

    if check_id == "C8":
        if document.file_type != "docx":
            return CheckResult(check_id, CHECK_LABELS[check_id], "not_applicable", reason="DOCX package checks do not apply to PDF files.")
        if document.docx_structure is None:
            return CheckResult(check_id, CHECK_LABELS[check_id], "unavailable", reason="DOCX package structure could not be inspected.")
        return CheckResult(check_id, CHECK_LABELS[check_id], "findings" if issues else "passed", issues, evaluated_count=len(document.docx_structure.fields) + len(document.docx_structure.sections) + len(document.docx_structure.warnings))

    raise ValueError(f"Unknown WordSafe check: {check_id}")


def _scope_description(
    check_id: str,
    document: Document,
    options: AuditOptions,
    result: CheckResult,
) -> str:
    if check_id == "C1":
        depth = max(
            (len(entry.number.split(".")) for entry in document.toc_entries if entry.number),
            default=1,
        )
        headings = [
            heading for heading in document.headings
            if heading.text.strip()
            and title_key(heading.text) not in {"contents", "table of contents"}
            and heading.level <= depth
        ]
        return (
            f"Compared {len(document.toc_entries)} parsed contents entries with "
            f"{len(headings)} recognized headings up to contents depth {depth}; "
            "unparsed entries and unrecognized headings are outside this comparison."
        )
    if check_id == "C2":
        return (
            f"Compared {result.evaluated_count} resolvable contents entries against "
            f"printed labels on mapped heading pages out of {len(document.toc_entries)} parsed entries; "
            "entries without a matching heading or printed label are unresolved."
        )
    if check_id == "C3":
        high_confidence_labels = sum(
            page.printed_page is not None
            and page.printed_page_confidence == "high"
            for page in document.pages
        )
        lower_confidence_labels = sum(
            page.printed_page is not None
            and page.printed_page_confidence != "high"
            for page in document.pages
        )
        return (
            f"Checked sequence transitions among {result.evaluated_count} extracted printed-page labels "
            f"across {len(document.pages)} rendered pages ({high_confidence_labels} high-confidence, "
            f"{lower_confidence_labels} lower-confidence); only recognized Roman and Arabic labels "
            "participate, and uncertain labels or section resets may need manual review."
        )
    if check_id == "C4":
        return (
            f"Compared {len(document.captions)} extracted text captions with "
            f"{len(document.list_entries)} parsed figure/table-list entries and scanned extracted body "
            "text for numbered Figure/Table references; image-only labels are not evaluated."
        )
    if check_id == "C5":
        count = sum(bool(heading.number) for heading in document.headings)
        return (
            f"Checked numbering order for {count} recognized numbered headings; "
            "unrecognized headings and ordinary list items are excluded."
        )
    if check_id == "C6":
        count = len(document.blocks or document.paragraphs or document.pages)
        return (
            f"Scanned {count} extracted text blocks for built-in placeholder patterns and "
            f"{len(options.forbidden_terms)} user-supplied forbidden terms; scanned/image-only text is unavailable."
        )
    if check_id == "C7":
        return (
            f"Compared {len(document.citations)} parsed numeric citation blocks with "
            f"{len(document.references)} parsed numbered bibliography entries; author-date citations "
            "and source authenticity are not validated."
        )
    if check_id == "C8":
        structure = document.docx_structure
        if structure is None:
            return "Inspects OOXML fields, section records, and structural warnings when available."
        field_count = len(structure.fields)
        section_count = len(structure.sections)
        warning_count = len(structure.warnings)
        return (
            f"Inspected {field_count} field record{'s' if field_count != 1 else ''}, "
            f"{section_count} section record{'s' if section_count != 1 else ''}, "
            f"{warning_count} package warning{'s' if warning_count != 1 else ''}, "
            f"{structure.style_count} styles, and {structure.numbering_definition_count} numbering "
            "definitions; cached fields are not recalculated."
        )
    raise ValueError(f"Unknown WordSafe check: {check_id}")


def run_audit(document: Document, options: AuditOptions) -> AuditReport:
    if not document.understanding_complete:
        understand_document(document)
    check_functions = {
        "C1": c1_index.run,
        "C2": c2_index_pages.run,
        "C3": c3_page_numbers.run,
        "C4": c4_figures_tables.run,
        "C5": c5_headings.run,
        "C6": c6_leftover_text.run,
        "C7": c7_citations.run,
        "C8": c8_docx_structure.run,
    }
    results = []
    for check_id in CHECK_LABELS:
        result = _check_result(
            check_id,
            document,
            check_functions[check_id](document, options),
        )
        result.scope = _scope_description(check_id, document, options, result)
        results.append(result)
    return AuditReport(results)


def run_checks(document: Document, options: AuditOptions) -> list[Issue]:
    return run_audit(document, options).issues
