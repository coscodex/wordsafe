import hashlib
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.make_fixtures import make_docx, make_pdf, make_structural_docx
from app.extract import _render_docx, extract_docx, extract_pdf
from app.docx_structure import inspect_docx_structure


def test_pdf_extraction_keeps_pdf_and_printed_page_separate(tmp_path):
    path = make_pdf(tmp_path / "fixture.pdf")
    document = extract_pdf(path)
    assert len(document.pages) == 2
    assert document.pages[0].pdf_page == 1
    assert document.pages[0].printed_page == "1"
    assert document.pages[1].pdf_page == 2


def test_rejects_pdf_without_extractable_text(tmp_path):
    import pymupdf as fitz
    path = tmp_path / "blank.pdf"
    pdf = fitz.open()
    pdf.new_page()
    pdf.save(path)
    pdf.close()
    try:
        extract_pdf(path)
    except ValueError as exc:
        assert "no extractable text" in str(exc)
    else:
        raise AssertionError("Expected blank PDF to be rejected")


def test_rejects_malformed_pdf_and_docx(tmp_path):
    invalid_pdf = tmp_path / "invalid.pdf"
    invalid_pdf.write_bytes(b"not a pdf")
    try:
        extract_pdf(invalid_pdf)
    except ValueError as exc:
        assert "Could not read" in str(exc)
    else:
        raise AssertionError("Expected malformed PDF to be rejected")

    invalid_docx = tmp_path / "invalid.docx"
    invalid_docx.write_bytes(b"not a docx")
    try:
        extract_docx(invalid_docx)
    except ValueError as exc:
        assert "not a valid DOCX" in str(exc)
    else:
        raise AssertionError("Expected malformed DOCX to be rejected")


def test_inspects_docx_fields_sections_and_header_relationships(tmp_path):
    path = make_structural_docx(tmp_path / "structured.docx")
    structure = inspect_docx_structure(path)

    assert structure.field_count("TOC") == 2
    assert structure.field_count("PAGE") == 1
    assert structure.field_count("SEQ") == 1
    complex_toc = next(
        field for field in structure.fields
        if field.kind == "TOC"
        and field.part == "word/document.xml"
        and field.result == "1 Introduction"
    )
    assert complex_toc.instruction.startswith("TOC")
    assert complex_toc.result == "1 Introduction"
    assert structure.update_fields_on_open is False
    assert len(structure.sections) == 1
    assert structure.sections[0].page_number_format == "lowerRoman"
    assert structure.sections[0].page_number_start == 1
    assert len(structure.sections[0].header_parts) == 1
    assert structure.style_count > 0
    assert structure.numbering_definition_count > 0


def test_docx_extraction_preserves_interleaved_and_nested_table_order(tmp_path):
    from docx import Document as DocxDocument

    source = DocxDocument()
    source.add_paragraph("Before outer table")
    cell = source.add_table(rows=1, cols=1).cell(0, 0)
    cell.text = "Outer cell before nested table"
    cell.add_table(rows=1, cols=1).cell(0, 0).text = "Nested table content"
    cell.add_paragraph("Outer cell after nested table")
    source.add_paragraph("After outer table")
    path = tmp_path / "ordered.docx"
    source.save(path)

    document = extract_docx(path)
    texts = [block.text for block in document.blocks]
    positions = [
        next(index for index, text in enumerate(texts) if expected in text)
        for expected in (
            "Before outer table",
            "Outer cell before nested table",
            "Nested table content",
            "Outer cell after nested table",
            "After outer table",
        )
    ]
    assert positions == sorted(positions)


def test_reports_unclosed_docx_field_without_rewriting_source(tmp_path):
    path = make_structural_docx(tmp_path / "malformed-field.docx", malformed_field=True)
    original = path.read_bytes()
    structure = inspect_docx_structure(path)

    assert any("not closed" in warning.message for warning in structure.warnings)
    assert path.read_bytes() == original


def test_reports_missing_style_and_numbering_definitions(tmp_path):
    path = make_structural_docx(
        tmp_path / "broken-references.docx",
        broken_references=True,
    )
    structure = inspect_docx_structure(path)

    assert any("styles part" in warning.message for warning in structure.warnings)
    assert any("numbering references" in warning.message for warning in structure.warnings)


@pytest.mark.skipif(
    not (shutil.which("soffice") or shutil.which("libreoffice")),
    reason="LibreOffice is required to verify DOCX rendering.",
)
def test_docx_render_extracts_page_field_and_preserves_original(tmp_path):
    path = make_structural_docx(tmp_path / "rendered.docx")
    original_hash = hashlib.sha256(path.read_bytes()).hexdigest()

    document = extract_docx(path)

    assert len(document.pages) == 1
    assert document.pages[0].printed_page == "i"
    assert document.pages[0].printed_page_confidence in {"high", "medium", "low"}
    assert hashlib.sha256(path.read_bytes()).hexdigest() == original_hash


@pytest.mark.skipif(
    not (shutil.which("soffice") or shutil.which("libreoffice")),
    reason="LibreOffice is required to verify DOCX rendering.",
)
def test_docx_render_preserves_multisection_landscape_page_dimensions(tmp_path):
    from docx import Document as DocxDocument
    from docx.enum.section import WD_ORIENT, WD_SECTION
    from docx.shared import Inches

    document = DocxDocument()
    document.add_paragraph("Portrait section.")
    landscape = document.add_section(WD_SECTION.NEW_PAGE)
    landscape.orientation = WD_ORIENT.LANDSCAPE
    landscape.page_width = Inches(11)
    landscape.page_height = Inches(8.5)
    document.add_paragraph("Landscape appendix.")
    path = tmp_path / "landscape.docx"
    document.save(path)
    original_hash = hashlib.sha256(path.read_bytes()).hexdigest()

    extracted = extract_docx(path)

    assert len(extracted.docx_structure.sections) == 2
    assert len(extracted.pages) == 2
    assert extracted.pages[0].height > extracted.pages[0].width
    assert extracted.pages[1].width > extracted.pages[1].height
    assert hashlib.sha256(path.read_bytes()).hexdigest() == original_hash


@pytest.mark.skipif(
    not (shutil.which("soffice") or shutil.which("libreoffice")),
    reason="LibreOffice is required to verify DOCX rendering.",
)
def test_concurrent_docx_renders_use_isolated_libreoffice_profiles(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    paths = [
        make_docx(tmp_path / f"concurrent-{index}.docx")
        for index in range(2)
    ]
    hashes = {
        path: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in paths
    }

    with ThreadPoolExecutor(max_workers=2) as executor:
        documents = list(executor.map(extract_docx, paths))

    assert all(document.pages for document in documents)
    assert all(
        hashlib.sha256(path.read_bytes()).hexdigest() == hashes[path]
        for path in paths
    )


def test_docx_render_timeout_cleans_temporary_output(monkeypatch, tmp_path):
    path = make_structural_docx(tmp_path / "timeout.docx")
    captured_output = []
    monkeypatch.setattr("app.extract.shutil.which", lambda name: "soffice")

    def timeout(command, **kwargs):
        output_dir = Path(command[command.index("--outdir") + 1])
        captured_output.append(output_dir)
        assert output_dir.is_dir()
        profile_arg = next(arg for arg in command if arg.startswith("-env:UserInstallation="))
        assert profile_arg.startswith("-env:UserInstallation=file:///")
        raise subprocess.TimeoutExpired(command, timeout=1)

    monkeypatch.setattr("app.extract.subprocess.run", timeout)
    with pytest.raises(subprocess.TimeoutExpired):
        _render_docx(path)

    assert len(captured_output) == 1
    assert not captured_output[0].exists()


def test_docx_render_failure_is_explicit_and_cleans_temporary_output(monkeypatch, tmp_path):
    path = make_structural_docx(tmp_path / "failure.docx")
    captured_output = []
    monkeypatch.setattr("app.extract.shutil.which", lambda name: "soffice")

    def fail(command, **kwargs):
        output_dir = Path(command[command.index("--outdir") + 1])
        captured_output.append(output_dir)
        return subprocess.CompletedProcess(command, 1, "", "conversion failed")

    monkeypatch.setattr("app.extract.subprocess.run", fail)
    with pytest.raises(RuntimeError, match="could not render.*conversion failed"):
        _render_docx(path)

    assert len(captured_output) == 1
    assert not captured_output[0].exists()


def test_pdf_reading_order_keeps_left_label_before_right_text_with_subpoint_y_jitter(tmp_path):
    import pymupdf as fitz
    from app.checks import run_audit
    from app.models import AuditOptions

    path = tmp_path / "jitter_refs.pdf"
    pdf = fitz.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "1. Introduction", fontsize=12)
    page.insert_text((72, 100), "Prior work [1, 2] describes this method.", fontsize=10)
    page.insert_text((72, 140), "References", fontsize=12)
    # Place reference text 0.2 pt higher than its left-hand number label on the same visual line
    page.insert_text((95, 165.0), "A. Author. First synthetic study. 2024.", fontsize=9)
    page.insert_text((72, 165.2), "1.", fontsize=9)
    page.insert_text((95, 180.0), "B. Author. Second synthetic study. 2024.", fontsize=9)
    page.insert_text((72, 180.2), "2.", fontsize=9)
    pdf.save(path)
    pdf.close()

    document = extract_pdf(path)
    assert [ref.number for ref in document.references] == [1, 2]
    assert "First synthetic study" in document.references[0].text
    assert "Second synthetic study" in document.references[1].text
    report = run_audit(document, AuditOptions("research_paper"))
    assert not [item for item in report.issues if item.check_id == "C7"]

