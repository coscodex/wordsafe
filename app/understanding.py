import re
import unicodedata
from collections import defaultdict

from app.models import (
    Caption,
    Citation,
    Document,
    DocumentBlock,
    ListEntry,
    Paragraph,
    ReferenceEntry,
    SectionSegment,
    TocEntry,
)

NUMBERED = re.compile(r"^\s*(\d+(?:\.\d+)*)(?:\.(?!\d)\s*|\s+|$|(?<=\.\d)(?=[^\W\d_])|(?<=\.\d\d)(?=[^\W\d_]))(.*?)\s*$")
CAPTION = re.compile(
    r"^\s*(figure|fig\.?|table)\s*(\d+(?:\.\d+)*)(?:\.)?\s*[:.\-–—]?\s*(.*?)\s*$",
    re.I,
)
LIST_LABEL = re.compile(
    r"^\s*(?:(?:fig(?:ure)?|table)\.?\s*)?(\d+(?:\.\d+)+|\d+)(?:\.)?\s*(.*?)\s*$",
    re.I,
)
PAGE_LABEL = re.compile(r"^(?:page\s+)?(\d{1,4}|[ivxlcdm]{1,8})$", re.I)
NUMERIC_CITATION = re.compile(r"\[((?:\d+)(?:\s*[,;–—-]\s*\d+)*)\]")
REFERENCE_ENTRY = re.compile(
    r"^\s*(?:\[(\d+)\]|((?!(?:18|19|20)\d{2}\b)\d+)[.)](?=\s|$))\s*(.*?)\s*$"
)
CHAPTER_HEADING = re.compile(r"^\s*chapter\s+(\d+)(?:[.:]\s*|\s+)?(.*?)\s*$", re.I)
APPENDIX_HEADING = re.compile(
    r"^\s*appendix\s+(?:[A-Z]|\d+)(?:\.\s+|:\s+|\s+|$)",
    re.I,
)
TOC_ROW = re.compile(
    r"^\s*(.*?)\s*(?:\.{2,}|\t+|\s{2,})\s*(?:page\s*)?(\d{1,4}|[ivxlcdm]{1,8})\s*$",
    re.I,
)
SECTION_TITLES = {
    "contents": "contents",
    "table of contents": "contents",
    "list of figures": "figure_list",
    "figures": "figure_list",
    "list of tables": "table_list",
    "tables": "table_list",
    "list of abbreviations": "abbreviation_list",
    "list of symbols": "abbreviation_list",
    "list of symbols and abbreviations": "abbreviation_list",
    "symbols and abbreviations": "abbreviation_list",
    "abbreviations": "abbreviation_list",
    "foreword": "front_matter",
    "preface": "front_matter",
    "acknowledgements": "front_matter",
    "acknowledgments": "front_matter",
    "abstract": "front_matter",
    "references": "bibliography",
    "bibliography": "bibliography",
    "works cited": "bibliography",
    "appendix": "appendix",
    "appendices": "appendix",
}
STYLED_SECTION_TITLES = {
    "figures",
    "tables",
    "symbols and abbreviations",
    "abbreviations",
    "foreword",
    "preface",
    "acknowledgements",
    "acknowledgments",
    "abstract",
    "appendix",
    "appendices",
}
STANDALONE_HEADING_NUMBER = re.compile(r"^\s*(\d+(?:\.\d+)*)\.?\s*$")


def visible_text(text: str) -> str:
    return "".join(
        char for char in unicodedata.normalize("NFKC", text)
        if unicodedata.category(char) != "Cf"
    )


def normalize(text: str) -> str:
    visible = visible_text(text).casefold()
    return " ".join(re.sub(r"[^\w]+", " ", visible, flags=re.UNICODE).split())


def title_key(text: str) -> str:
    visible = visible_text(text).strip()
    match = NUMBERED.match(visible)
    if match:
        return normalize(match.group(2))
    return normalize(visible)


def heading_number(text: str) -> str | None:
    match = NUMBERED.match(visible_text(text))
    return match.group(1) if match and match.group(2).strip() else None


def _heading_level_from_style(style: str) -> int | None:
    match = re.match(r"heading\s*(\d+)", style.strip(), re.I)
    return int(match.group(1)) if match else None


def _pdf_heading(block, median_font_size: float) -> bool:
    if not block.page or not block.text.strip() or len(block.text) > 150:
        return False
    text = visible_text(block.text).strip()
    match = NUMBERED.match(text)
    if not match or not match.group(2).strip():
        return False
    number_parts = [int(part) for part in match.group(1).split(".")]
    if any(part == 0 or part > 99 for part in number_parts):
        return False
    title = match.group(2).strip()
    first_letter = next((char for char in title if char.isalpha()), "")
    if first_letter and not first_letter.isupper():
        return False
    if re.search(r"[.!?;]\s*$", text):
        return False
    if len(text.split()) > 22:
        return False
    if block.bbox is None and block.font_size is None and not block.style:
        return True
    large = bool(
        block.font_size is not None
        and median_font_size > 0
        and block.font_size >= median_font_size * 1.12
    )
    depth = len(match.group(1).split("."))
    math_signals = re.findall(r"[=±×÷≤≥∑∫∂√^_{}]|(?<=\s)\+(?=\s)", title)
    if len(math_signals) >= 2:
        return False
    if depth > 1 and block.bbox is not None and not (block.bold or large):
        return False
    if depth > 1:
        return len(text.split()) <= 18
    return block.bold or large


def _structurally_styled(block, median_font_size: float) -> bool:
    return (
        _heading_level_from_style(block.style) is not None
        or (
            block.bold
            and (
                block.font_size is None
                or median_font_size <= 0
                or block.font_size >= median_font_size * 0.96
            )
        )
        or bool(
            block.font_size is not None
            and median_font_size > 0
            and block.font_size >= median_font_size * 1.12
        )
    )


def _is_heading(block, median_font_size: float) -> bool:
    if block.role == "running_header":
        return False
    if _heading_level_from_style(block.style) is not None:
        return True
    if CHAPTER_HEADING.match(visible_text(block.text).strip()):
        return _structurally_styled(block, median_font_size)
    if APPENDIX_HEADING.match(visible_text(block.text).strip()):
        return _structurally_styled(block, median_font_size)
    return _pdf_heading(block, median_font_size)


def _mark_repeated_running_headers(document: Document) -> None:
    occurrences: dict[tuple[str, str], set[int]] = defaultdict(set)
    candidates = []
    for block in document.blocks:
        if block.page is None or block.bbox is None or not block.page_height:
            continue
        if block.role == "page_label":
            continue
        key_text = normalize(block.text)
        if len(key_text) < 4 or len(key_text) > 120:
            continue
        _, y0, _, y1 = block.bbox
        edge = (
            "top" if y1 <= block.page_height * 0.14
            else "bottom" if y0 >= block.page_height * 0.86
            else None
        )
        if edge is None:
            continue
        key = (edge, key_text)
        occurrences[key].add(block.page)
        candidates.append((block, key))
    repeated = {
        key for key, pages in occurrences.items()
        if len(pages) >= 3
    }
    for block, key in candidates:
        if key in repeated:
            block.role = "running_header"


def _section_marker(block, current_kind: str, median_font_size: float) -> tuple[str, str] | None:
    if block.role == "running_header":
        return None
    text = visible_text(block.text).strip()
    key = normalize(text)
    number = heading_number(text)
    title = title_key(text)
    if CHAPTER_HEADING.match(text) and _structurally_styled(block, median_font_size):
        return "body", text
    if APPENDIX_HEADING.match(text) and _structurally_styled(block, median_font_size):
        return "appendix", text
    if key in SECTION_TITLES:
        kind = SECTION_TITLES[key]
        if kind in {"bibliography", "appendix"} and current_kind in {
            "contents", "figure_list", "table_list", "abbreviation_list"
        }:
            return None
        if kind == "front_matter" and current_kind in {"body", "bibliography", "appendix"}:
            return None
        if key in STYLED_SECTION_TITLES and not (
            _structurally_styled(block, median_font_size)
            or (block.bbox is None and block.font_size is None)
        ):
            return None
        return kind, text
    if title in {"references", "bibliography", "works cited"}:
        if current_kind not in {
            "front_matter", "contents", "figure_list", "table_list", "abbreviation_list"
        } and _is_heading(block, median_font_size):
            return "bibliography", text
    if number and len(number.split(".")) == 1 and title in {
        "introduction", "background", "problem formulation"
    }:
        return "body", text
    # Unnumbered body start: needs a heading style or clearly larger type,
    # so that bold contents rows do not end the contents section.
    if title in {"introduction", "background", "problem formulation"} and (
        _heading_level_from_style(block.style) is not None
        or bool(
            block.font_size is not None
            and median_font_size > 0
            and block.font_size >= median_font_size * 1.12
        )
    ) and _parse_tabbed_entry(block.text) is None:
        return "body", text
    return None


def _is_wrapped_reference(block, blocks) -> bool:
    """True for a wrapped in-text reference such as "... shown in / Fig. 1."
    or a mid-paragraph line "... shown in / Table 3. Next sentence ...".

    Such a line sits directly under an unfinished body line in the same column
    with tight paragraph line spacing.
    """
    text = visible_text(block.text).strip()
    match = CAPTION.match(text)
    if not match or block.bbox is None:
        return False
    x0, y0, x1, y1 = block.bbox
    line_height = max(y1 - y0, 1.0)
    prev_block = None
    next_block = None
    for other in blocks:
        if other is block or other.page != block.page or other.bbox is None:
            continue
        left, top, right, bottom = other.bbox
        if min(x1, right) <= max(x0, left):
            continue
        if abs(y0 - bottom) <= line_height * 0.6:
            prev_block = other
        elif abs(top - y1) <= line_height * 0.6:
            next_block = other
    if prev_block is None:
        return False
    if visible_text(prev_block.text).strip().endswith((".", "!", "?", ":")):
        return False
    if not match.group(3) and text.endswith("."):
        return True
    if not match.group(3) or next_block is None:
        return False
    after_num = text[match.end(2):].lstrip()
    if not after_num.startswith((".", ",", ";")):
        return False
    if block.bold or prev_block.bold or next_block.bold:
        return False
    if (
        block.font_size is not None
        and prev_block.font_size is not None
        and abs(block.font_size - prev_block.font_size) > 0.5
    ):
        return False
    if (
        block.font_size is not None
        and next_block.font_size is not None
        and abs(block.font_size - next_block.font_size) > 0.5
    ):
        return False
    return True


def _same_visual_line(left: DocumentBlock, right: DocumentBlock) -> bool:
    if left.page is None or left.page != right.page or left.bbox is None or right.bbox is None:
        return False
    _, y0_a, _, y1_a = left.bbox
    _, y0_b, _, y1_b = right.bbox
    overlap = min(y1_a, y1_b) - max(y0_a, y0_b)
    min_height = min(max(y1_a - y0_a, 1.0), max(y1_b - y0_b, 1.0))
    return overlap >= min_height * 0.4


def _merge_split_pdf_headings(document: Document, median_font_size: float) -> None:
    if not document.blocks:
        return
    blocks = document.blocks
    merged: list[DocumentBlock] = []
    skip: set[int] = set()
    for index, block in enumerate(blocks):
        if index in skip:
            continue
        if (
            index + 1 < len(blocks)
            and block.role != "running_header"
            and block.bbox is not None
            and _structurally_styled(block, median_font_size)
        ):
            num_match = STANDALONE_HEADING_NUMBER.fullmatch(visible_text(block.text).strip())
            nxt = blocks[index + 1]
            if (
                num_match
                and nxt.role != "running_header"
                and _same_visual_line(block, nxt)
                and _structurally_styled(nxt, median_font_size)
                and nxt.bbox is not None
                and block.bbox[2] - 2.0 <= nxt.bbox[0] <= block.bbox[2] + 80.0
            ):
                has_third_on_line = any(
                    _same_visual_line(block, blocks[other])
                    for other in range(index + 2, min(index + 5, len(blocks)))
                )
                combined_text = f"{visible_text(block.text).strip()} {visible_text(nxt.text).strip()}"
                if not has_third_on_line and _parse_tabbed_entry(combined_text) is None:
                    candidate = DocumentBlock(
                        block_id=block.block_id,
                        text=combined_text,
                        role=block.role,
                        style=block.style,
                        page=block.page,
                        printed_page=block.printed_page,
                        bbox=(
                            min(block.bbox[0], nxt.bbox[0]),
                            min(block.bbox[1], nxt.bbox[1]),
                            max(block.bbox[2], nxt.bbox[2]),
                            max(block.bbox[3], nxt.bbox[3]),
                        ),
                        page_width=block.page_width,
                        page_height=block.page_height,
                        font_size=max(
                            val for val in (block.font_size, nxt.font_size) if val is not None
                        ) if (block.font_size is not None or nxt.font_size is not None) else None,
                        bold=block.bold or nxt.bold,
                        source_part=block.source_part,
                        source_index=block.source_index,
                        section_id=block.section_id,
                    )
                    if _pdf_heading(candidate, median_font_size):
                        merged.append(candidate)
                        skip.add(index + 1)
                        continue
        merged.append(block)
    if skip:
        document.blocks = merged


def _segment_document(document: Document) -> None:
    if not document.blocks:
        document.sections = []
        return
    _mark_repeated_running_headers(document)
    font_sizes = [
        block.font_size for block in document.blocks
        if block.page is not None and block.font_size is not None
    ]
    median_font = sorted(font_sizes)[len(font_sizes) // 2] if font_sizes else 0.0
    _merge_split_pdf_headings(document, median_font)
    markers: list[tuple[int, str, str]] = [(0, "front_matter", "Front matter")]
    current_kind = "front_matter"
    for index, block in enumerate(document.blocks):
        if block.role == "running_header":
            continue
        marker = _section_marker(block, current_kind, median_font)
        if marker is None:
            continue
        kind, title = marker
        if index == 0 and kind == "front_matter":
            continue
        markers.append((index, kind, title))
        current_kind = kind
    sections = []
    for marker_index, (start, kind, title) in enumerate(markers):
        end = (
            markers[marker_index + 1][0] - 1
            if marker_index + 1 < len(markers)
            else len(document.blocks) - 1
        )
        section_id = f"{kind}:{start}"
        sections.append(SectionSegment(section_id, kind, title, start, end))
        for block_index in range(start, end + 1):
            block = document.blocks[block_index]
            if block.role == "running_header":
                continue
            block.section_id = section_id
            if block_index == start and kind in {"contents", "figure_list", "table_list", "abbreviation_list"}:
                block.role = "section_title"
            elif kind == "contents":
                block.role = "toc_entry"
            elif kind in {"figure_list", "table_list"}:
                block.role = "list_entry"
            elif kind == "bibliography":
                block.role = "heading" if block_index == start else "bibliography"
            elif kind in {"body", "appendix"}:
                if _is_heading(block, median_font):
                    block.role = "heading"
                elif CAPTION.match(visible_text(block.text)) and not _is_wrapped_reference(
                    block, document.blocks
                ):
                    block.role = "caption"
                else:
                    block.role = "body"
            elif block.role == "body":
                block.role = "front_matter"
    document.sections = sections
    if document.paragraphs:
        paragraph_by_id = {paragraph.block_id: paragraph for paragraph in document.paragraphs}
        for block in document.blocks:
            paragraph = paragraph_by_id.get(block.block_id)
            if paragraph:
                paragraph.role = block.role
                paragraph.section_id = block.section_id
                if block.role == "heading":
                    number = heading_number(block.text)
                    paragraph.heading_level = len(number.split(".")) if number else (
                        _heading_level_from_style(paragraph.style) or 1
                    )


def _rows_from_pdf(document: Document, section: SectionSegment) -> list[list]:
    groups: dict[int, list] = defaultdict(list)
    for block in document.blocks[section.start_block:section.end_block + 1]:
        if block.page is not None and block.bbox is not None:
            groups[block.page].append(block)
    rows = []
    for blocks in groups.values():
        blocks.sort(key=lambda item: (item.bbox[1], item.bbox[0]))
        page_rows: list[list] = []
        for block in blocks:
            y = block.bbox[1]
            if page_rows and abs(page_rows[-1][0][0] - y) <= 2.5:
                page_rows[-1].append((y, block))
            else:
                page_rows.append([(y, block)])
        for row in page_rows:
            rows.append([block for _, block in sorted(row, key=lambda item: item[1].bbox[0])])
    return rows


def _page_token(text: str) -> str | None:
    match = PAGE_LABEL.fullmatch(visible_text(text).strip())
    return match.group(1) if match else None


def _parse_tabbed_entry(text: str) -> tuple[str, str] | None:
    visible = visible_text(text).strip()
    if "\t" in visible:
        pieces = [piece.strip(" .") for piece in visible.split("\t") if piece.strip()]
        if len(pieces) >= 2:
            page = _page_token(pieces[-1])
            if page:
                return " ".join(pieces[:-1]).strip(), page
    match = TOC_ROW.match(visible)
    if match:
        return match.group(1).strip(" ."), match.group(2)
    return None


def _extract_entries(document: Document, kind: str) -> list[tuple[str, str, list[str]]]:
    target_sections = {
        "contents": {"contents"},
        "figure": {"figure_list"},
        "table": {"table_list"},
    }[kind]
    found: list[tuple[str, str, list[str]]] = []
    for section in document.sections:
        if section.kind not in target_sections:
            continue
        if any(
            block.page is not None and block.bbox is not None
            for block in document.blocks[section.start_block:section.end_block + 1]
        ):
            for row in _rows_from_pdf(document, section):
                page_blocks = [
                    block for block in row
                    if block.bbox and block.page_width
                    and block.bbox[0] >= block.page_width * 0.68
                    and _page_token(block.text)
                ]
                if page_blocks:
                    page_block = page_blocks[-1]
                    content_blocks = [
                        block for block in row
                        if block.block_id != page_block.block_id
                        and block.bbox and block.bbox[0] < page_block.bbox[0]
                        and block.text.strip()
                    ]
                    if not content_blocks:
                        continue
                    title = " ".join(block.text.strip() for block in content_blocks)
                    if normalize(title) in {"chapter contents", "page no", "fig no", "table no"}:
                        continue
                    found.append((title, _page_token(page_block.text) or "", [b.block_id for b in content_blocks + [page_block]]))
                    continue
                joined = " ".join(block.text.strip() for block in row if block.text.strip())
                parsed = _parse_tabbed_entry(joined)
                if parsed:
                    title, page_label = parsed
                    if title and page_label:
                        found.append((title, page_label, [b.block_id for b in row]))
            for block in document.blocks[section.start_block:section.end_block + 1]:
                if block.page is None or block.bbox is None:
                    parsed = _parse_tabbed_entry(block.text)
                    if parsed and parsed[0] and parsed[1]:
                        found.append((parsed[0], parsed[1], [block.block_id]))
        else:
            for block in document.blocks[section.start_block:section.end_block + 1]:
                parsed = _parse_tabbed_entry(block.text)
                if parsed:
                    found.append((parsed[0], parsed[1], [block.block_id]))
    return found


def _make_toc_entries(document: Document) -> None:
    document.toc_entries = []
    for title, page_label, block_ids in _extract_entries(document, "contents"):
        number = heading_number(title)
        document.toc_entries.append(TocEntry(title, page_label, block_ids, number))


def _make_list_entries(document: Document) -> None:
    document.list_entries = []
    for kind in ("figure", "table"):
        for title, page_label, block_ids in _extract_entries(document, kind):
            visible = visible_text(title).strip()
            match = LIST_LABEL.match(visible)
            if not match:
                continue
            number = match.group(1)
            caption_title = match.group(2).strip(" .:–—-")
            document.list_entries.append(
                ListEntry(kind, number, caption_title, page_label, block_ids)
            )


def _expand_numeric_group(group: str) -> list[int]:
    values: list[int] = []
    for part in re.split(r"\s*[,;]\s*", group):
        range_match = re.fullmatch(r"(\d+)\s*[–—-]\s*(\d+)", part)
        if range_match:
            start, end = map(int, range_match.groups())
            if end >= start and end - start <= 200:
                values.extend(range(start, end + 1))
            else:
                values.extend((start, end))
        elif part.strip().isdigit():
            values.append(int(part.strip()))
    return values


def _make_captions_citations_and_references(document: Document) -> None:
    document.captions = []
    document.citations = []
    document.references = []
    bibliography_blocks = [
        block for block in document.blocks
        if block.section_id.startswith("bibliography:") and block.role != "heading"
    ]
    pending_reference: tuple[int, str, list[str], int | None] | None = None

    def save_reference() -> None:
        nonlocal pending_reference
        if pending_reference is None:
            return
        number, text, block_ids, page = pending_reference
        if text.strip():
            document.references.append(
                ReferenceEntry(number, " ".join(text.split()), block_ids[0], page, block_ids)
            )
        pending_reference = None

    for block in bibliography_blocks:
        if block.role in {"page_label", "running_header"}:
            continue
        visible = visible_text(block.text).strip()
        match = REFERENCE_ENTRY.match(visible)
        if match:
            save_reference()
            number = int(match.group(1) or match.group(2))
            remainder = match.group(3).strip()
            pending_reference = (number, remainder, [block.block_id], block.page)
        elif pending_reference is not None:
            number, text, block_ids, page = pending_reference
            pending_reference = (
                number, f"{text} {visible}".strip(), block_ids + [block.block_id], page
            )
    save_reference()

    for block in document.blocks:
        visible = visible_text(block.text).strip()
        if re.search(r"\b(?:source\s+code|code|verbatim|preformatted)\b", block.style, re.I):
            continue
        if block.role == "caption":
            match = CAPTION.match(visible)
            if match:
                document.captions.append(
                    Caption(
                        "figure" if match.group(1).casefold().startswith("fig") else "table",
                        match.group(2),
                        match.group(3).strip(),
                        block.block_id,
                        block.page,
                        bool(re.search(r"\b(?:continued|cont\.?)\b", visible, re.I)),
                    )
                )
        if (
            block.section_id
            and block.section_id.split(":", 1)[0] in {"front_matter", "body", "appendix"}
            and block.role not in {"heading", "running_header"}
        ):
            for match in NUMERIC_CITATION.finditer(visible):
                document.citations.append(
                    Citation(
                        _expand_numeric_group(match.group(1)),
                        block.block_id,
                        block.page,
                        match.group(0),
                    )
                )


def understand_document(document: Document) -> Document:
    if not document.blocks:
        if document.paragraphs:
            document.blocks = [
                DocumentBlock(
                    block_id=paragraph.block_id or f"paragraph:{paragraph.index:06d}",
                    text=paragraph.text,
                    style=paragraph.style,
                    page=paragraph.page,
                    source_part=paragraph.source_part,
                    source_index=paragraph.source_index or paragraph.index,
                    role=paragraph.role,
                )
                for paragraph in document.paragraphs
                if paragraph.text.strip()
            ]
        elif document.pages:
            document.blocks = [
                DocumentBlock(
                    block_id=f"page:{page.pdf_page:04d}:line:{line_index:04d}",
                    text=line.strip(),
                    page=page.pdf_page,
                    printed_page=page.printed_page,
                    source_part=f"page:{page.pdf_page}",
                    source_index=line_index,
                )
                for page in document.pages
                for line_index, line in enumerate(page.text.splitlines(), start=1)
                if line.strip()
            ]
        if document.blocks and not document.paragraphs:
            document.paragraphs = [
                Paragraph(
                    index=index,
                    text=block.text,
                    style=block.style,
                    block_id=block.block_id,
                    page=block.page,
                    source_part=block.source_part,
                    source_index=block.source_index,
                )
                for index, block in enumerate(document.blocks)
            ]
    _segment_document(document)
    _make_toc_entries(document)
    _make_list_entries(document)
    _make_captions_citations_and_references(document)
    document.understanding_complete = bool(document.blocks)
    return document
