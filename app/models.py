from dataclasses import dataclass, field
from hashlib import sha256
import re
from typing import Literal


@dataclass
class DocumentBlock:
    block_id: str
    text: str
    role: str = "body"
    style: str = ""
    page: int | None = None
    printed_page: str | None = None
    bbox: tuple[float, float, float, float] | None = None
    page_width: float | None = None
    page_height: float | None = None
    font_size: float | None = None
    bold: bool = False
    source_part: str | None = None
    source_index: int | None = None
    section_id: str = ""


@dataclass
class Page:
    pdf_page: int
    text: str
    printed_page: str | None = None
    width: float | None = None
    height: float | None = None
    printed_page_confidence: Literal["high", "medium", "low", "unknown"] = "unknown"
    printed_page_block_id: str | None = None
    blocks: list[DocumentBlock] = field(default_factory=list)


@dataclass
class Paragraph:
    index: int
    text: str
    style: str = ""
    block_id: str | None = None
    page: int | None = None
    source_part: str | None = None
    source_index: int | None = None
    role: str = "body"
    section_id: str = ""
    heading_level: int | None = None


@dataclass
class Heading:
    text: str
    level: int
    printed_page: str | None = None
    number: str | None = None
    title: str = ""
    block_id: str | None = None
    pdf_page: int | None = None
    section_id: str = ""


@dataclass
class SectionSegment:
    section_id: str
    kind: str
    title: str
    start_block: int
    end_block: int


@dataclass
class TocEntry:
    title: str
    listed_page: str
    block_ids: list[str] = field(default_factory=list)
    number: str | None = None


@dataclass
class ListEntry:
    kind: Literal["figure", "table"]
    number: str
    title: str
    page_label: str
    block_ids: list[str] = field(default_factory=list)


@dataclass
class Caption:
    kind: Literal["figure", "table"]
    number: str
    title: str
    block_id: str
    page: int | None = None
    continued: bool = False


@dataclass
class Citation:
    numbers: list[int]
    block_id: str
    page: int | None = None
    text: str = ""


@dataclass
class ReferenceEntry:
    number: int
    text: str
    block_id: str
    page: int | None = None
    block_ids: list[str] = field(default_factory=list)


@dataclass
class DocxField:
    kind: str
    instruction: str
    result: str
    part: str
    paragraph_index: int


@dataclass
class DocxSection:
    index: int
    page_number_format: str | None
    page_number_start: int | None
    header_parts: list[str] = field(default_factory=list)
    footer_parts: list[str] = field(default_factory=list)


@dataclass
class DocxStructureWarning:
    message: str
    evidence: str


@dataclass
class DocxStructure:
    fields: list[DocxField] = field(default_factory=list)
    sections: list[DocxSection] = field(default_factory=list)
    style_count: int = 0
    numbering_definition_count: int = 0
    update_fields_on_open: bool | None = None
    warnings: list[DocxStructureWarning] = field(default_factory=list)

    def field_count(self, kind: str) -> int:
        return sum(field.kind == kind for field in self.fields)


@dataclass
class Document:
    filename: str
    file_type: Literal["pdf", "docx"]
    pages: list[Page] = field(default_factory=list)
    paragraphs: list[Paragraph] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    docx_structure: DocxStructure | None = None
    blocks: list[DocumentBlock] = field(default_factory=list)
    sections: list[SectionSegment] = field(default_factory=list)
    toc_entries: list[TocEntry] = field(default_factory=list)
    list_entries: list[ListEntry] = field(default_factory=list)
    captions: list[Caption] = field(default_factory=list)
    citations: list[Citation] = field(default_factory=list)
    references: list[ReferenceEntry] = field(default_factory=list)
    understanding_complete: bool = False

    @property
    def text(self) -> str:
        if self.blocks:
            return "\n".join(block.text for block in self.blocks)
        if self.paragraphs:
            return "\n".join(paragraph.text for paragraph in self.paragraphs)
        return "\n".join(page.text for page in self.pages)

    @property
    def headings(self) -> list[Heading]:
        result = []
        if self.blocks:
            for index, block in enumerate(self.blocks):
                if block.role != "heading":
                    continue
                chapter = re.match(
                    r"^\s*chapter\s+(\d+)(?:[.:]\s*|\s+)?(.*?)\s*$",
                    block.text,
                    re.I,
                )
                if chapter:
                    number, title = chapter.groups()
                    title = title.strip()
                    if not title and index + 1 < len(self.blocks):
                        candidate = self.blocks[index + 1]
                        same_section = candidate.section_id == block.section_id
                        same_page = block.page is None or candidate.page == block.page
                        heading_style = candidate.style.casefold().startswith("heading")
                        comparable_typography = (
                            candidate.bold
                            or heading_style
                            or (
                                block.font_size is not None
                                and candidate.font_size is not None
                                and candidate.font_size >= block.font_size * 0.85
                            )
                        )
                        if (
                            same_section
                            and same_page
                            and comparable_typography
                            and len(candidate.text) <= 150
                            and _heading_number_and_title(candidate.text)[0] is None
                        ):
                            title = candidate.text.strip()
                    display_text = f"{number} {title}".strip()
                    result.append(
                        Heading(
                            display_text or block.text,
                            1,
                            block.printed_page,
                            number,
                            title,
                            block.block_id,
                            block.page,
                            block.section_id,
                        )
                    )
                    continue
                number, title = _heading_number_and_title(block.text)
                result.append(
                    Heading(
                        block.text,
                        len(number.split(".")) if number else 1,
                        block.printed_page,
                        number,
                        title,
                        block.block_id,
                        block.page,
                        block.section_id,
                    )
                )
            return result
        for paragraph in self.paragraphs:
            style = paragraph.style.casefold()
            if style.startswith("heading"):
                try:
                    level = int(style.replace("heading", "").strip())
                except ValueError:
                    level = 1
                number, title = _heading_number_and_title(paragraph.text)
                result.append(
                    Heading(
                        paragraph.text,
                        level,
                        number=number,
                        title=title,
                        block_id=paragraph.block_id,
                        pdf_page=paragraph.page,
                        section_id=paragraph.section_id,
                    )
                )
        return result


def _heading_number_and_title(text: str) -> tuple[str | None, str]:
    import re
    import unicodedata

    visible = "".join(
        char for char in unicodedata.normalize("NFKC", text)
        if unicodedata.category(char) != "Cf"
    )
    match = re.match(r"^\s*(\d+(?:\.\d+)*)(?:\.)?\s*(.*?)\s*$", visible)
    if not match:
        return None, visible.strip()
    return match.group(1), match.group(2).strip()


@dataclass
class Issue:
    check_id: str
    severity: Literal["error", "warning"]
    pdf_page: int | None
    printed_page: str | None
    message: str
    evidence: str
    issue_id: str = ""
    status: Literal["confirmed", "potential", "recommendation"] = "confirmed"
    confidence: Literal["high", "medium", "low", "unknown"] = "unknown"
    expected: str | None = None
    observed: str | None = None
    block_id: str | None = None
    rule_id: str = ""


@dataclass
class FindingGroup:
    group_id: str
    check_id: str
    rule_id: str
    issues: list[Issue] = field(default_factory=list)


@dataclass
class CheckResult:
    check_id: str
    label: str
    status: Literal[
        "passed", "findings", "partial", "not_applicable", "unavailable", "failed"
    ]
    issues: list[Issue] = field(default_factory=list)
    reason: str = ""
    evaluated_count: int = 0
    unresolved_count: int = 0
    scope: str = ""


@dataclass
class AuditReport:
    checks: list[CheckResult] = field(default_factory=list)

    @property
    def issues(self) -> list[Issue]:
        return [issue for check in self.checks for issue in check.issues]

    @property
    def finding_groups(self) -> list[FindingGroup]:
        grouped: dict[tuple[str, str], list[Issue]] = {}
        for issue in self.issues:
            key = (issue.check_id, issue.rule_id or issue.issue_id)
            grouped.setdefault(key, []).append(issue)
        return [
            FindingGroup(
                group_id=f"{check_id.casefold()}-{sha256(rule_id.encode('utf-8')).hexdigest()[:12]}",
                check_id=check_id,
                rule_id=rule_id,
                issues=items,
            )
            for (check_id, rule_id), items in grouped.items()
        ]


@dataclass
class AuditOptions:
    document_type: Literal["report", "project_report", "research_paper"] = "report"
    forbidden_terms: list[str] = field(default_factory=list)
