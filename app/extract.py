import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from statistics import median

import pymupdf as fitz
from docx import Document as DocxDocument
from docx.opc.exceptions import PackageNotFoundError
from docx.oxml.ns import qn
from docx.table import Table as DocxTable
from docx.text.paragraph import Paragraph as DocxParagraph

from app.docx_structure import inspect_docx_structure
from app.models import Document, DocumentBlock, Page, Paragraph
from app.understanding import understand_document, visible_text

ROMAN = re.compile(
    r"^(?=[MDCLXVI]+$)M{0,4}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$",
    re.I,
)
PAGE_LABEL = re.compile(r"^(?:page\s+)?(\d{1,4}|[ivxlcdm]{1,8})$", re.I)
DOCX_BODY = "word/document.xml"


def _page_label(blocks: list[DocumentBlock], width: float, height: float):
    candidates = []
    for block in blocks:
        if block.bbox is None:
            continue
        text = visible_text(block.text).strip().strip("–—- ")
        match = PAGE_LABEL.fullmatch(text)
        if not match:
            continue
        label = match.group(1)
        # Reject words made of Roman-numeral letters ("civil", "did", "mix").
        if not label.isdigit() and not (
            ROMAN.fullmatch(label) and set(label.lower()) <= set("ivxl")
        ):
            continue
        x0, y0, x1, y1 = block.bbox
        top = y1 <= height * 0.14
        bottom = y0 >= height * 0.86
        if not (top or bottom):
            continue
        horizontal_offset = abs(((x0 + x1) / 2) - width / 2) / max(width, 1)
        edge_proximity = (1 - min((height - y1 if bottom else y0) / (height * 0.14), 1))
        score = (1.0 if bottom else 0.75) + edge_proximity * 0.2 - horizontal_offset * 0.4
        candidates.append((score, match.group(1), block, horizontal_offset))
    if not candidates:
        return None, "unknown", None
    candidates.sort(key=lambda item: item[0], reverse=True)
    score, label, block, horizontal_offset = candidates[0]
    confidence = "high" if score >= 1.08 else "medium" if score >= 0.75 else "low"
    if len(candidates) > 1 and abs(candidates[0][0] - candidates[1][0]) < 0.04:
        confidence = "low"
    if horizontal_offset > 0.4:
        confidence = "low"
    return label, confidence, block.block_id


def _sort_reading_lines(blocks: list[DocumentBlock], y_tolerance: float = 2.5) -> list[DocumentBlock]:
    if not blocks:
        return []
    ordered_by_y = sorted(blocks, key=lambda block: (block.bbox[1], block.bbox[0]))
    rows: list[list[DocumentBlock]] = []
    for block in ordered_by_y:
        if rows and abs(block.bbox[1] - rows[-1][0].bbox[1]) <= y_tolerance:
            rows[-1].append(block)
        else:
            rows.append([block])
    result: list[DocumentBlock] = []
    for row in rows:
        row.sort(key=lambda block: (block.bbox[0], block.bbox[1]))
        result.extend(row)
    return result


def _reading_order(blocks: list[DocumentBlock], width: float) -> list[DocumentBlock]:
    if len(blocks) < 8:
        return _sort_reading_lines(blocks)
    splits = [width * ratio for ratio in (0.42, 0.46, 0.5, 0.54, 0.58)]
    best_split = None
    best_support = 0
    for split in splits:
        left = [
            block for block in blocks
            if block.bbox and block.bbox[2] <= split + width * 0.03
            and block.bbox[2] - block.bbox[0] >= width * 0.16
        ]
        right = [
            block for block in blocks
            if block.bbox and block.bbox[0] >= split - width * 0.03
            and block.bbox[2] - block.bbox[0] >= width * 0.16
        ]
        if len(left) < 4 or len(right) < 4:
            continue
        left_y = (min(item.bbox[1] for item in left), max(item.bbox[3] for item in left))
        right_y = (min(item.bbox[1] for item in right), max(item.bbox[3] for item in right))
        overlap = max(0, min(left_y[1], right_y[1]) - max(left_y[0], right_y[0]))
        if overlap < 0.35 * max(left_y[1] - left_y[0], right_y[1] - right_y[0]):
            continue
        support = min(len(left), len(right))
        if support > best_support:
            best_support = support
            best_split = split
    if best_split is None:
        return _sort_reading_lines(blocks)

    bands: list[list[DocumentBlock]] = [[]]
    anchors: list[DocumentBlock] = []
    for block in _sort_reading_lines(blocks):
        x0, _, x1, _ = block.bbox
        if x0 < best_split - width * 0.08 and x1 > best_split + width * 0.08:
            anchors.append(block)
            bands.append([])
        else:
            bands[-1].append(block)
    ordered = []
    for band_index, band in enumerate(bands):
        left = _sort_reading_lines([
            block for block in band
            if block.bbox[0] < best_split
        ])
        right = _sort_reading_lines([
            block for block in band
            if block.bbox[0] >= best_split
        ])
        ordered.extend(left + right)
        if band_index < len(anchors):
            ordered.append(anchors[band_index])
    return ordered


def _extract_page(page, page_number: int, source_prefix: str = "pdf") -> Page:
    width, height = float(page.rect.width), float(page.rect.height)
    data = page.get_text("dict", sort=True)
    blocks: list[DocumentBlock] = []
    line_index = 0
    font_sizes = []
    for raw_block in data.get("blocks", []):
        for line in raw_block.get("lines", []):
            spans = line.get("spans", [])
            text = "".join(span.get("text", "") for span in spans).strip()
            if not text:
                continue
            line_index += 1
            sizes = [float(span["size"]) for span in spans if span.get("size")]
            font_sizes.extend(sizes)
            bold = any(
                ("bold" in span.get("font", "").casefold())
                or bool(int(span.get("flags", 0)) & 16)
                for span in spans
            )
            bbox_values = line.get("bbox", raw_block.get("bbox"))
            bbox = tuple(float(value) for value in bbox_values) if bbox_values else None
            blocks.append(
                DocumentBlock(
                    block_id=f"{source_prefix}:p{page_number:04d}:l{line_index:04d}",
                    text=text,
                    role="body",
                    page=page_number,
                    bbox=bbox,
                    page_width=width,
                    page_height=height,
                    font_size=median(sizes) if sizes else None,
                    bold=bold,
                    source_part=f"{source_prefix}:page:{page_number}",
                    source_index=line_index,
                )
            )
    ordered = _reading_order(blocks, width)
    text = "\n".join(block.text for block in ordered)
    label, confidence, label_block_id = _page_label(ordered, width, height)
    for block in ordered:
        block.printed_page = label
        if block.block_id == label_block_id:
            block.role = "page_label"
    return Page(
        pdf_page=page_number,
        text=text,
        printed_page=label,
        width=width,
        height=height,
        printed_page_confidence=confidence,
        printed_page_block_id=label_block_id,
        blocks=ordered,
    )


def _extract_pdf_pages(path: Path, source_prefix: str = "pdf") -> list[Page]:
    try:
        with fitz.open(path) as pdf:
            return [
                _extract_page(page, index, source_prefix)
                for index, page in enumerate(pdf, start=1)
            ]
    except (fitz.FileDataError, ValueError) as exc:
        raise ValueError(f"Could not read this PDF: {exc}") from exc


def extract_pdf(path: Path) -> Document:
    pages = _extract_pdf_pages(path)
    if not any(page.text.strip() for page in pages):
        raise ValueError("This PDF contains no extractable text. Scanned PDFs are not supported yet.")
    blocks = [block for page in pages for block in page.blocks]
    paragraphs = [
        Paragraph(
            index=index,
            text=block.text,
            style="PDF",
            block_id=block.block_id,
            page=block.page,
            source_part=block.source_part,
            source_index=block.source_index,
            role=block.role,
        )
        for index, block in enumerate(blocks)
    ]
    return understand_document(Document(path.name, "pdf", pages, paragraphs, blocks=blocks))


def _render_docx(path: Path) -> list[Page]:
    executable = shutil.which("libreoffice") or shutil.which("soffice")
    if not executable:
        raise RuntimeError("LibreOffice is not installed.")
    with tempfile.TemporaryDirectory(prefix="word-safe-render-") as output_dir:
        profile_dir = Path(output_dir) / "profile"
        profile_dir.mkdir()
        result = subprocess.run(
            [
                executable,
                f"-env:UserInstallation={profile_dir.as_uri()}",
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                output_dir,
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=90,
            check=False,
        )
        rendered = Path(output_dir) / f"{path.stem}.pdf"
        if result.returncode != 0 or not rendered.is_file():
            detail = (result.stderr or result.stdout).strip()
            raise RuntimeError(f"LibreOffice could not render this DOCX. {detail}".strip())
        return _extract_pdf_pages(rendered, source_prefix="rendered")


def _extract_docx_blocks(docx) -> tuple[list[DocumentBlock], list[Paragraph]]:
    blocks: list[DocumentBlock] = []
    paragraphs: list[Paragraph] = []
    seen_cells: set = set()

    def walk_container(xml_container, parent, path: str) -> None:
        for child_index, child in enumerate(xml_container):
            child_path = f"{path}/{child_index}"
            if child.tag == qn("w:p"):
                paragraph = DocxParagraph(child, parent)
                text = paragraph.text
                if not text.strip():
                    continue
                style = paragraph.style.name if paragraph.style else ""
                block_id = f"docx:{child_path}"
                block_index = len(blocks)
                block = DocumentBlock(
                    block_id=block_id,
                    text=text,
                    style=style,
                    source_part=DOCX_BODY,
                    source_index=block_index,
                )
                blocks.append(block)
                paragraphs.append(
                    Paragraph(
                        block_index,
                        text,
                        style,
                        block_id=block_id,
                        source_part=DOCX_BODY,
                        source_index=block_index,
                    )
                )
            elif child.tag == qn("w:tbl"):
                table = DocxTable(child, parent)
                for row_index, row in enumerate(table.rows):
                    for cell_index, cell in enumerate(row.cells):
                        # Keep the element itself: id() values are reused once
                        # temporary objects are freed, which dropped cells.
                        if cell._tc in seen_cells:
                            continue
                        seen_cells.add(cell._tc)
                        walk_container(
                            cell._tc,
                            cell,
                            f"{child_path}/r{row_index}/c{cell_index}",
                        )
            elif child.tag == qn("w:sdt"):
                content = child.find(qn("w:sdtContent"))
                if content is not None:
                    walk_container(content, parent, f"{child_path}/content")

    walk_container(docx._body._element, docx._body, "word/document.xml")
    return blocks, paragraphs


def extract_docx(path: Path) -> Document:
    structure = inspect_docx_structure(path)
    try:
        docx = DocxDocument(path)
    except (PackageNotFoundError, zipfile.BadZipFile) as exc:
        raise ValueError("This file is not a valid DOCX document.") from exc
    blocks, paragraphs = _extract_docx_blocks(docx)
    if not blocks:
        raise ValueError("This Word document contains no extractable text.")
    try:
        pages = _render_docx(path)
    except subprocess.TimeoutExpired:
        pages = []
        warning = "Page-based checks are unavailable because LibreOffice took too long to render."
    except (OSError, RuntimeError) as exc:
        if "not installed" not in str(exc):
            raise
        pages = []
        warning = "Page-based checks are unavailable because LibreOffice is not installed."
    else:
        warning = ""
    result = understand_document(
        Document(
            path.name,
            "docx",
            pages=pages,
            paragraphs=paragraphs,
            docx_structure=structure,
            blocks=blocks,
        )
    )
    if warning:
        result.warnings.append(warning)
    return result


def extract(path: Path) -> Document:
    suffix = path.suffix.casefold()
    if suffix == ".pdf":
        return extract_pdf(path)
    if suffix == ".docx":
        return extract_docx(path)
    raise ValueError("Only PDF and DOCX files are supported.")
