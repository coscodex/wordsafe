import re

from app.checks.common import issue
from app.models import AuditOptions, Document, Issue

PLACEHOLDERS = re.compile(
    r"\b(?:lorem\s+ipsum|TODO|TBD|PLACEHOLDER)\b"
    r"|\[(?:your\s+)?(?:name|title|roll\s+number|date)\]",
    re.I,
)


def _text_blocks(document: Document):
    if document.blocks:
        return [(block.text, block.page, block.block_id) for block in document.blocks]
    if document.paragraphs:
        return [(item.text, item.page, item.block_id) for item in document.paragraphs]
    return [(page.text, page.pdf_page, page.printed_page_block_id) for page in document.pages]


def run(document: Document, options: AuditOptions) -> list[Issue]:
    issues = []
    for text, page, block_id in _text_blocks(document):
        for match in PLACEHOLDERS.finditer(text):
            issues.append(
                issue(
                    "C6",
                    "Document contains placeholder text.",
                    match.group(0),
                    page,
                    document=document,
                    block_id=block_id,
                    rule_id="c6.placeholder_text",
                    observed=f"{match.group(0)}@{match.start()}",
                )
            )
        for term in options.forbidden_terms:
            selected = term.strip()
            if not selected:
                continue
            pattern = re.compile(
                rf"(?<!\w){re.escape(selected)}(?!\w)",
                re.I | re.UNICODE,
            )
            for match in pattern.finditer(text):
                issues.append(
                    issue(
                        "C6",
                        f"Forbidden term '{selected}' was found.",
                        match.group(0),
                        page,
                        document=document,
                        block_id=block_id,
                        rule_id="c6.forbidden_term",
                        observed=f"{match.group(0)}@{match.start()}",
                    )
                )
    return issues
