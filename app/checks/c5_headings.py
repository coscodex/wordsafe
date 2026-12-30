from app.checks.common import issue
from app.models import AuditOptions, Document, Issue
from app.checks.common import normalize
from app.understanding import title_key


def run(document: Document, options: AuditOptions) -> list[Issue]:
    trackers: dict[tuple[int, ...], int] = {}
    seen: set[tuple[int, ...]] = set()
    issues = []
    for heading in document.headings:
        if not heading.number:
            continue
        title = normalize(title_key(heading.text))
        if title in {"references", "bibliography", "works cited", "appendix"}:
            continue
        parts = tuple(int(part) for part in heading.number.split("."))
        parent, number = parts[:-1], parts[-1]
        if parts in seen:
            issues.append(
                issue(
                    "C5",
                    f"Duplicate heading number {heading.number}.",
                    heading.text,
                    heading.pdf_page,
                    heading.printed_page,
                    document=document,
                    block_id=heading.block_id,
                    rule_id="c5.duplicate_heading_number",
                    observed=heading.number,
                )
            )
            continue
        previous = trackers.get(parent, 0)
        if number > previous + 1:
            expected = ".".join(map(str, parent + (previous + 1,)))
            issues.append(
                issue(
                    "C5",
                    f"Heading numbering skips {expected}.",
                    heading.text,
                    heading.pdf_page,
                    heading.printed_page,
                    document=document,
                    block_id=heading.block_id,
                    rule_id="c5.skipped_heading_number",
                    expected=expected,
                    observed=heading.number,
                )
            )
        elif number < previous:
            issues.append(
                issue(
                    "C5",
                    f"Heading number {heading.number} is out of order.",
                    heading.text,
                    heading.pdf_page,
                    heading.printed_page,
                    document=document,
                    block_id=heading.block_id,
                    rule_id="c5.heading_number_out_of_order",
                    expected=f"after {previous}",
                    observed=heading.number,
                )
            )
        trackers[parent] = max(number, previous)
        seen.add(parts)
    return issues
