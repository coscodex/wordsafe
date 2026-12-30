import pytest
from docx import Document as DocxDocument
from docx.oxml import OxmlElement

from app.extract import _extract_docx_blocks
from app.models import Document, Paragraph
from app.understanding import REFERENCE_ENTRY, heading_number, understand_document


@pytest.mark.parametrize("rows", [50, 200])
def test_every_table_cell_is_extracted(rows):
    docx = DocxDocument()
    table = docx.add_table(rows=rows, cols=3)
    for r, row in enumerate(table.rows):
        for c, cell in enumerate(row.cells):
            cell.text = f"c{r}-{c}"
    assert len(_extract_docx_blocks(docx)[0]) == rows * 3


def test_content_control_text_is_extracted_in_order():
    docx = DocxDocument()
    docx.add_paragraph("Before")
    inside = docx.add_paragraph("Inside")._p
    docx.add_paragraph("After")
    control, content = OxmlElement("w:sdt"), OxmlElement("w:sdtContent")
    inside.addprevious(control)
    control.append(content)
    content.append(inside)
    assert [b.text for b in _extract_docx_blocks(docx)[0]] == ["Before", "Inside", "After"]


def test_unnumbered_introduction_ends_contents():
    lines = [("Contents", ""), ("Introduction\t1", ""), ("Introduction", "Heading 1"),
             ("See [1].", ""), ("References", "Heading 1"), ("[1] A. Paper.", "")]
    document = understand_document(Document(
        "x.docx", "docx", [], [Paragraph(i, t, s) for i, (t, s) in enumerate(lines)]))
    assert [s.kind for s in document.sections] == [
        "front_matter", "contents", "body", "bibliography"]
    assert len(document.references) == 1


def test_heading_number_needs_a_separator():
    assert heading_number("3D Printing") is None
    assert heading_number("3 Design") == "3"
    assert heading_number("6.1.1\u200bUser Interface") == "6.1.1"


def test_wrapped_doi_is_not_a_reference_entry():
    assert not REFERENCE_ENTRY.match("10.1109/5.771073")
    assert REFERENCE_ENTRY.match("10. A. Author, Title.")
