import re
from collections import defaultdict

from app.checks.common import issue, normalize
from app.models import AuditOptions, Document, Issue
from app.understanding import heading_number, title_key

REFERENCE = re.compile(
    r"\b(figures?|figs?\.?|tables?)\s+"
    r"(\d+(?:\.\d+)*(?:\s*[-–—]\s*\d+(?:\.\d+)*(?:\s*(?:,|and)\s*\d+(?:\.\d+)*)*)?)",
    re.I,
)


def _expand_caption_range(value: str) -> list[str]:
    labels = []
    for item in re.split(r"\s*(?:,|and)\s*", value, flags=re.I):
        match = re.fullmatch(r"(\d+(?:\.\d+)*)\s*[-–—]\s*(\d+(?:\.\d+)*)", item)
        if not match:
            labels.append(item.strip())
            continue
        start, end = match.groups()
        start_prefix, _, start_suffix = start.rpartition(".")
        end_prefix, _, end_suffix = end.rpartition(".")
        if start_prefix != end_prefix or not start_suffix or not end_suffix:
            if start_prefix or end_prefix:
                labels.extend((start, end))
                continue
        prefix = f"{start_prefix}." if start_prefix else ""
        first, last = int(start_suffix or start), int(end_suffix or end)
        if last < first or last - first > 200:
            labels.extend((start, end))
        else:
            labels.extend(f"{prefix}{number}" for number in range(first, last + 1))
    return labels


def _tail_number(number: str) -> tuple[str, int]:
    prefix, separator, suffix = number.rpartition(".")
    return (prefix, int(suffix)) if separator else ("", int(number))


def run(document: Document, options: AuditOptions) -> list[Issue]:
    issues = []
    captions_by_kind: dict[str, list] = defaultdict(list)
    caption_numbers: dict[str, set[str]] = defaultdict(set)

    for caption in document.captions:
        captions_by_kind[caption.kind].append(caption)
        caption_numbers[caption.kind].add(caption.number)

    for kind, captions in captions_by_kind.items():
        seen: set[str] = set()
        last_number_by_prefix: dict[str, int] = {}
        for caption in captions:
            number = caption.number
            prefix, current = _tail_number(number)
            if number in seen:
                previous = next(
                    (item for item in reversed(captions[:captions.index(caption)]) if item.number == number),
                    None,
                )
                if not (caption.continued and previous is not None):
                    issues.append(
                        issue(
                            "C4",
                            f"Duplicate {kind} caption number {number}.",
                            f"{kind.title()} {number}",
                            caption.page,
                            document=document,
                            block_id=caption.block_id,
                            rule_id=f"c4.duplicate_{kind}_caption",
                            observed=number,
                        )
                    )
            elif prefix in last_number_by_prefix and current > last_number_by_prefix[prefix] + 1:
                expected_number = last_number_by_prefix[prefix] + 1
                expected = f"{prefix}.{expected_number}" if prefix else str(expected_number)
                issues.append(
                    issue(
                        "C4",
                        f"Skipped {kind} caption number {expected}.",
                        f"{kind.title()} {number}",
                        caption.page,
                        document=document,
                        block_id=caption.block_id,
                        rule_id=f"c4.skipped_{kind}_caption",
                        expected=expected,
                        observed=number,
                    )
                )
            seen.add(number)
            last_number_by_prefix[prefix] = max(current, last_number_by_prefix.get(prefix, 0))

    for entry in document.list_entries:
        if entry.number not in caption_numbers[entry.kind]:
            anchor = entry.block_ids[0] if entry.block_ids else None
            expected_title = normalize(title_key(entry.title))
            body_match = next(
                (
                    block for block in document.blocks
                    if block.section_id.startswith(("body:", "appendix:"))
                    and block.role in {"body", "heading"}
                    and heading_number(block.text) is not None
                    and normalize(title_key(block.text)) == expected_title
                ),
                None,
            )
            body_number = heading_number(body_match.text) if body_match else None
            if body_number == entry.number:
                continue
            observed = body_number or "no matching caption found"
            finding_message = (
                f"List-of-{entry.kind}s number {entry.number} differs from the body label {body_number} for '{entry.title}'."
                if body_number
                else f"List-of-{entry.kind}s entry {entry.number} has no matching caption."
            )
            issues.append(
                issue(
                    "C4",
                    finding_message,
                    f"{entry.kind.title()} {entry.number}: {entry.title}",
                    document=document,
                    block_id=body_match.block_id if body_match else anchor,
                    rule_id=f"c4.list_entry_without_{entry.kind}_caption",
                    severity="warning",
                    expected=entry.number,
                    observed=observed,
                    status="potential",
                    confidence="medium",
                )
            )

    for block in document.blocks:
        if not block.section_id.startswith(("body:", "appendix:")):
            continue
        for match in REFERENCE.finditer(block.text):
            kind = "figure" if match.group(1).casefold().startswith(("fig",)) else "table"
            for number in _expand_caption_range(match.group(2)):
                if number not in caption_numbers[kind]:
                    issues.append(
                        issue(
                            "C4",
                            f"Reference to missing {kind} {number}.",
                            match.group(0),
                            block.page,
                            document=document,
                            block_id=block.block_id,
                            rule_id=f"c4.reference_to_missing_{kind}",
                            expected=number,
                            observed=match.group(0),
                        )
                    )
    return issues
