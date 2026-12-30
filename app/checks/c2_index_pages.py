from app.checks.common import issue, normalize
from app.models import AuditOptions, Document, Issue
from app.understanding import title_key, understand_document


def _page_value(label: str) -> tuple[str, int] | None:
    if label.isdigit():
        return "arabic", int(label)
    values = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}
    lowered = label.casefold()
    if not lowered or any(char not in values for char in lowered):
        return None
    total = 0
    previous = 0
    for char in reversed(lowered):
        current = values[char]
        total += -current if current < previous else current
        previous = max(previous, current)
    return "roman", total


def run(document: Document, options: AuditOptions) -> list[Issue]:
    if not document.understanding_complete:
        understand_document(document)
    if not document.pages or not document.toc_entries:
        return []

    headings = document.headings
    issues = []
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
        if not matches:
            continue
        heading = matches[0]
        page = next(
            (item for item in document.pages if item.pdf_page == heading.pdf_page),
            None,
        )
        if page is None or not page.printed_page:
            continue
        listed_value = _page_value(entry.listed_page)
        actual_value = _page_value(page.printed_page)
        if listed_value is None or actual_value is None or listed_value[0] != actual_value[0]:
            continue
        if listed_value[1] == actual_value[1]:
            continue
        anchor = heading.block_id or (entry.block_ids[0] if entry.block_ids else None)
        issues.append(
            issue(
                "C2",
                f"Contents page for '{entry.title}' is {entry.listed_page}; the heading appears on page {page.printed_page}.",
                f"Contents: {entry.listed_page}; document: {page.printed_page}",
                page.pdf_page,
                page.printed_page,
                document=document,
                block_id=anchor,
                rule_id="c2.toc_page_mismatch",
                expected=page.printed_page,
                observed=entry.listed_page,
            )
        )
    return issues
