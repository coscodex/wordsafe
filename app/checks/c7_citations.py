import re
from collections import defaultdict

from app.checks.common import issue
from app.models import AuditOptions, Document, Issue

AUTHOR_DATE_CITATION = re.compile(
    r"\([^()\n]{0,80}\b(?:19|20)\d{2}[a-z]?\b[^()\n]*\)"
    r"|\b[A-Z][A-Za-z'’\-]+(?:\s+et al\.)?\s+\((?:19|20)\d{2}[a-z]?\)",
    re.I,
)


def run(document: Document, options: AuditOptions) -> list[Issue]:
    if not document.citations and AUTHOR_DATE_CITATION.search(document.text):
        return []

    issues = []
    citations_by_number: dict[int, list] = defaultdict(list)
    for citation in document.citations:
        for number in citation.numbers:
            citations_by_number[number].append(citation)

    references_by_number: dict[int, list] = defaultdict(list)
    for reference in document.references:
        references_by_number[reference.number].append(reference)

    for number, entries in references_by_number.items():
        for duplicate in entries[1:]:
            issues.append(
                issue(
                    "C7",
                    f"Reference number [{number}] is defined more than once.",
                    duplicate.text,
                    duplicate.page,
                    document=document,
                    block_id=duplicate.block_id,
                    rule_id="c7.duplicate_reference_number",
                    observed=f"[{number}]",
                )
            )

    for number, citations in citations_by_number.items():
        if number in references_by_number:
            continue
        citation = citations[0]
        issues.append(
            issue(
                "C7",
                f"Citation [{number}] has no reference entry.",
                citation.text or f"[{number}]",
                citation.page,
                document=document,
                block_id=citation.block_id,
                rule_id="c7.citation_without_reference",
                expected=f"Reference [{number}]",
                observed=citation.text or f"[{number}]",
            )
        )

    for number, references in references_by_number.items():
        if number in citations_by_number:
            continue
        reference = references[0]
        issues.append(
            issue(
                "C7",
                f"Reference [{number}] is never cited in the document body.",
                reference.text,
                reference.page,
                document=document,
                block_id=reference.block_id,
                rule_id="c7.reference_without_citation",
                expected=f"A citation to [{number}]",
                observed=reference.text,
            )
        )
    return issues
