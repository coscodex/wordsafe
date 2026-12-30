from difflib import SequenceMatcher

from app.checks.common import issue, normalize
from app.models import AuditOptions, Document, Issue
from app.understanding import title_key


def _heading_key(text: str) -> str:
    return normalize(title_key(text))


def _heading_identity(heading) -> str:
    return heading.block_id or f"{heading.number}:{_heading_key(heading.text)}:{heading.pdf_page}"


def run(document: Document, options: AuditOptions) -> list[Issue]:
    if not document.toc_entries:
        return []

    headings = [
        heading for heading in document.headings
        if heading.text.strip() and _heading_key(heading.text) not in {"contents", "table of contents"}
    ]
    if not headings:
        return []

    issues = []
    max_toc_depth = max(
        (len(entry.number.split(".")) for entry in document.toc_entries if entry.number),
        default=1,
    )
    checked_headings = [
        heading for heading in headings
        if heading.level <= max_toc_depth
    ]
    matched_heading_ids: set[str] = set()
    seen_toc_keys: set[str] = set()

    for entry in document.toc_entries:
        key = _heading_key(entry.title)
        anchor = entry.block_ids[0] if entry.block_ids else None
        exact = [heading for heading in checked_headings if _heading_key(heading.text) == key]
        numbered = [
            heading for heading in checked_headings
            if entry.number is not None and heading.number == entry.number
        ]
        candidates = exact or numbered
        if not candidates:
            issues.append(
                issue(
                    "C1",
                    f"Table-of-contents entry '{entry.title}' has no matching heading.",
                    entry.title,
                    document=document,
                    block_id=anchor,
                    rule_id="c1.toc_entry_without_heading",
                    observed=entry.title,
                )
            )
            continue

        heading = candidates[0]
        matched_heading_ids.add(_heading_identity(heading))
        if key in seen_toc_keys:
            issues.append(
                issue(
                    "C1",
                    f"Table-of-contents entry '{entry.title}' is duplicated.",
                    entry.title,
                    document=document,
                    block_id=anchor,
                    rule_id="c1.duplicate_toc_entry",
                    observed=entry.title,
                )
            )
        seen_toc_keys.add(key)
        if entry.number != heading.number:
            issues.append(
                issue(
                    "C1",
                    f"Contents numbering for '{entry.title}' does not match the document heading.",
                    f"Contents: {entry.number or 'no number'}; heading: {heading.number or 'no number'}",
                    document=document,
                    block_id=anchor or heading.block_id,
                    rule_id="c1.toc_heading_number_mismatch",
                    expected=heading.number,
                    observed=entry.number,
                )
            )
        elif (
            entry.number is not None
            and heading.title
            and SequenceMatcher(None, key, _heading_key(heading.text)).ratio() < 0.8
        ):
            issues.append(
                issue(
                    "C1",
                    f"Contents title for heading {entry.number} differs from the document heading.",
                    f"Contents: {entry.title}; heading: {heading.text}",
                    document=document,
                    block_id=anchor or heading.block_id,
                    rule_id="c1.toc_heading_title_mismatch",
                    expected=heading.text,
                    observed=entry.title,
                )
            )

    for heading in checked_headings:
        if _heading_identity(heading) not in matched_heading_ids:
            issues.append(
                issue(
                    "C1",
                    f"Heading '{heading.text}' is missing from the table of contents.",
                    heading.text,
                    document=document,
                    block_id=heading.block_id,
                    rule_id="c1.heading_missing_from_toc",
                    expected=heading.text,
                )
            )
    return issues
