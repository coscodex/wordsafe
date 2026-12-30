from app.checks import run_checks
from app.models import AuditOptions, Document, Page, Paragraph
from app.docx_structure import inspect_docx_structure
from app.checks.c2_index_pages import run as check_index_pages
from app.checks.c3_page_numbers import run as check_page_numbers
from tests.make_fixtures import make_structural_docx


def test_detects_missing_index_heading_and_page_sequence_error():
    document = Document(
        "report.pdf",
        "pdf",
        pages=[
            Page(1, "Contents\n1 Introduction .......... 1\n1", "1"),
            Page(2, "1 Introduction\n3", "3"),
        ],
        paragraphs=[
            Paragraph(0, "Contents", "Heading 1"),
            Paragraph(1, "1 Introduction .......... 1"),
            Paragraph(2, "1 Introduction", "Heading 1"),
            Paragraph(3, "2 Methods", "Heading 1"),
        ],
    )
    issues = run_checks(document, AuditOptions())
    assert any(item.check_id == "C1" and "2 Methods" in item.message for item in issues)
    assert not any(item.check_id == "C1" and "Contents" in item.message for item in issues)
    assert any(item.check_id == "C3" and "skips" in item.message for item in issues)


def test_research_paper_checks_unmatched_citations_and_leftovers():
    document = Document(
        "paper.pdf",
        "pdf",
        pages=[Page(1, "Text [2]. TODO [Your Name]\nReferences\n[1] Uncited work")],
    )
    issues = run_checks(document, AuditOptions(document_type="research_paper"))
    assert any(item.check_id == "C6" for item in issues)
    assert any(item.check_id == "C7" and "no reference entry" in item.message for item in issues)
    assert any(item.check_id == "C7" and "never cited" in item.message for item in issues)


def test_citation_check_runs_for_any_document_with_numeric_references():
    document = Document("report.pdf", "pdf", pages=[Page(1, "Text [2]\nReferences\n[1] Reference")])
    issues = run_checks(document, AuditOptions())
    assert any(item.check_id == "C7" and "no reference entry" in item.message for item in issues)
    assert any(item.check_id == "C7" and "never cited" in item.message for item in issues)


def test_detects_missing_figure_reference_and_heading_number_gap():
    document = Document(
        "report.docx",
        "docx",
        paragraphs=[
            Paragraph(0, "2 Introduction", "Heading 1"),
            Paragraph(1, "3 Results", "Heading 1"),
            Paragraph(2, "See Figure 4."),
            Paragraph(3, "Figure 1: Measured result"),
        ],
    )
    issues = run_checks(document, AuditOptions())
    assert any(item.check_id == "C4" and "missing figure 4" in item.message.casefold() for item in issues)
    assert any(item.check_id == "C5" and "skips 1" in item.message for item in issues)


def test_index_page_check_compares_printed_page_labels():
    document = Document(
        "report.pdf",
        "pdf",
        pages=[
            Page(1, "Contents\n1 Introduction .......... 1\n1", "1"),
            Page(2, "1 Introduction\n2", "2"),
        ],
    )
    issues = check_index_pages(document, AuditOptions())
    assert len(issues) == 1
    assert issues[0].pdf_page == 2
    assert issues[0].printed_page == "2"


def test_page_number_check_reports_repeats_and_unlabeled_pages():
    document = Document(
        "report.pdf",
        "pdf",
        pages=[
            Page(1, "Text\n1", "1"),
            Page(2, "Text\n1", "1"),
            Page(3, "Text", None),
            Page(4, "Text\n3", "3"),
        ],
    )
    issues = check_page_numbers(document, AuditOptions())
    assert any("repeated" in item.message for item in issues)
    assert any("no detectable" in item.message for item in issues)


def test_docx_structure_check_warns_about_possible_stale_toc(tmp_path):
    path = make_structural_docx(tmp_path / "stale-toc.docx", update_fields=False)
    document = Document(
        "stale-toc.docx",
        "docx",
        paragraphs=[Paragraph(0, "1 Introduction", "Heading 1")],
        docx_structure=inspect_docx_structure(path),
    )

    issues = run_checks(document, AuditOptions())
    toc_issue = next(item for item in issues if item.check_id == "C8")
    assert toc_issue.severity == "warning"
    assert "may contain stale" in toc_issue.message


def test_docx_structure_check_does_not_warn_for_auto_refresh_toc(tmp_path):
    path = make_structural_docx(tmp_path / "refresh-toc.docx", update_fields=True)
    document = Document(
        "refresh-toc.docx",
        "docx",
        docx_structure=inspect_docx_structure(path),
    )
    issues = run_checks(document, AuditOptions())
    assert not any(item.check_id == "C8" and "stale" in item.message for item in issues)
