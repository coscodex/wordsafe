import hashlib
from typing import Literal

from app.models import Document, Issue
from app.understanding import normalize as normalize_text


def normalize(text: str) -> str:
    return normalize_text(text)


def issue(check_id: str, message: str, evidence: str, page: int | None = None,
          printed_page: str | None = None, severity: Literal["error", "warning"] = "error", *,
          document: Document | None = None, block_id: str | None = None,
          rule_id: str | None = None,
          confidence: Literal["high", "medium", "low", "unknown"] = "high",
          status: Literal["confirmed", "potential", "recommendation"] = "confirmed",
          expected: str | None = None,
          observed: str | None = None) -> Issue:
    page_object = None
    if document is not None and block_id is not None:
        block = next((item for item in document.blocks if item.block_id == block_id), None)
        if block is not None:
            page = block.page if page is None else page
            page_object = next(
                (item for item in document.pages if item.pdf_page == block.page), None
            )
            printed_page = printed_page or (
                page_object.printed_page if page_object is not None else block.printed_page
            )
    selected_rule = rule_id or f"{check_id.lower()}.finding"
    identity = "\0".join(
        (
            check_id,
            selected_rule,
            block_id or "",
            normalize(evidence),
            normalize(expected or ""),
            normalize(observed or ""),
        )
    )
    issue_id = f"{check_id.lower()}-{hashlib.sha256(identity.encode('utf-8')).hexdigest()[:12]}"
    return Issue(
        check_id=check_id,
        severity=severity,
        pdf_page=page,
        printed_page=printed_page,
        message=message,
        evidence=evidence,
        issue_id=issue_id,
        status=status,
        confidence=confidence,
        expected=expected,
        observed=observed,
        block_id=block_id,
        rule_id=selected_rule,
    )


def document_text(document: Document) -> str:
    return document.text if document.text.strip() else "\n".join(p.text for p in document.pages)
