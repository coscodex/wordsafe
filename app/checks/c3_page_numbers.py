from app.checks.common import issue
from app.extract import ROMAN
from app.models import AuditOptions, Document, Issue


def _value(label: str) -> tuple[str, int] | None:
    if label.isdigit():
        return "arabic", int(label)
    if not ROMAN.fullmatch(label):
        return None
    values = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}
    total = 0
    previous = 0
    for char in reversed(label.lower()):
        current = values[char]
        total += -current if current < previous else current
        previous = max(previous, current)
    return "roman", total


def run(document: Document, options: AuditOptions) -> list[Issue]:
    if not document.pages:
        return []
    known = [
        (index, _value(page.printed_page))
        for index, page in enumerate(document.pages)
        if page.printed_page and _value(page.printed_page)
    ]
    issues = []
    for (previous_index, previous), (current_index, current) in zip(known, known[1:]):
        if previous is None or current is None or previous[0] != current[0]:
            continue
        previous_page = document.pages[previous_index]
        current_page = document.pages[current_index]
        confidence_rank = {"high": 2, "medium": 1, "low": 0, "unknown": 0}
        transition_confidence = min(
            (previous_page.printed_page_confidence, current_page.printed_page_confidence),
            key=lambda value: confidence_rank.get(value, 0),
        )
        confirmed = transition_confidence == "high"
        issue_certainty = {
            "severity": "error" if confirmed else "warning",
            "confidence": transition_confidence,
            "status": "confirmed" if confirmed else "potential",
        }
        distance = current_index - previous_index
        delta = current[1] - previous[1]
        if distance == 1 and delta == 0:
            issues.append(
                issue(
                    "C3",
                    "Printed page number is repeated on consecutive pages.",
                    str(current_page.printed_page),
                    current_page.pdf_page,
                    current_page.printed_page,
                    document=document,
                    block_id=current_page.printed_page_block_id,
                    rule_id="c3.repeated_page_number",
                    expected=f"after {document.pages[previous_index].printed_page}",
                    observed=current_page.printed_page,
                    **issue_certainty,
                )
            )
        elif delta > distance:
            issues.append(
                issue(
                    "C3",
                    "Printed page numbering skips one or more numbers.",
                    f"{document.pages[previous_index].printed_page} followed by {current_page.printed_page}",
                    current_page.pdf_page,
                    current_page.printed_page,
                    document=document,
                    block_id=current_page.printed_page_block_id,
                    rule_id="c3.skipped_page_number",
                    observed=current_page.printed_page,
                    **issue_certainty,
                )
            )
        elif delta < 0:
            issues.append(
                issue(
                    "C3",
                    "Printed page numbering moves backwards; this may be an intentional section reset.",
                    f"{document.pages[previous_index].printed_page} followed by {current_page.printed_page}",
                    current_page.pdf_page,
                    current_page.printed_page,
                    document=document,
                    block_id=current_page.printed_page_block_id,
                    rule_id="c3.possible_page_number_reset",
                    severity="warning",
                    confidence="low",
                    status="potential",
                    observed=current_page.printed_page,
                )
            )
        elif distance > 1 and delta == distance:
            for missing_index in range(previous_index + 1, current_index):
                missing_page = document.pages[missing_index]
                if missing_page.printed_page is not None:
                    continue
                issues.append(
                    issue(
                        "C3",
                        "A page between numbered pages has no detectable printed page number.",
                        f"PDF page {missing_page.pdf_page}",
                        missing_page.pdf_page,
                        document=document,
                        block_id=missing_page.printed_page_block_id,
                        rule_id="c3.missing_intermediate_page_number",
                        expected="a printed page number",
                        observed=None,
                        **issue_certainty,
                    )
                )
    return issues
