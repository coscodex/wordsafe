import pymupdf as fitz

from app.checks import run_audit, run_checks
from app.checks.c3_page_numbers import run as check_page_numbers
from app.checks.c4_figures_tables import run as check_figures_tables
from app.checks.c5_headings import run as check_headings
from app.models import AuditOptions, Document, DocumentBlock, Page
from app.understanding import normalize, understand_document, visible_text


def _block(
    block_id: str,
    text: str,
    *,
    page: int = 1,
    font_size: float | None = None,
    bold: bool = False,
    style: str = "PDF",
) -> DocumentBlock:
    return DocumentBlock(
        block_id=block_id,
        text=text,
        page=page,
        style=style,
        font_size=font_size,
        bold=bold,
        source_part=f"pdf:page:{page}",
        source_index=page,
    )


def _heading_document(*body: str) -> Document:
    blocks = [
        _block("intro", "1 Introduction", font_size=14, bold=True),
        *[_block(f"body:{index}", text, font_size=11) for index, text in enumerate(body)],
    ]
    document = Document("report.pdf", "pdf", pages=[Page(1, "\n".join(block.text for block in blocks), "1")], blocks=blocks)
    return understand_document(document)


def test_unicode_matching_preserves_source_text_and_recognizes_nested_headings():
    original = "1.1\u200bMethods"
    document = _heading_document(original, "1. User Layer", "The measured value was 56.35, not 56.33.")

    assert visible_text(original) == "1.1Methods"
    assert normalize("  Caf\u00e9\u00a0report ") == normalize("Cafe\u0301 report")
    assert original in document.text
    assert [heading.number for heading in document.headings] == ["1", "1.1"]
    assert check_headings(document, AuditOptions()) == []


def test_heading_sequence_reports_gap_but_ignores_ordinary_numbered_list_items():
    correct = _heading_document("1.1 Methods", "1. User Layer", "2. Application Layer")
    faulty = _heading_document("1.1 Methods", "1.3 Results", "1. User Layer", "2. Application Layer")

    assert check_headings(correct, AuditOptions()) == []
    issues = check_headings(faulty, AuditOptions())
    assert len(issues) == 1
    assert issues[0].expected == "1.2"
    assert issues[0].block_id == "body:1"


def test_pdf_heading_detection_ignores_equations_and_unstyled_numbered_prose():
    equation = _block("equation", "1 A_1 + B_2 \u2265 C", font_size=11, bold=True)
    decimal_prose = _block(
        "decimal-prose",
        "0.909. When bootstrap resampling is used, the observations change.",
        font_size=11,
    )
    nested_prose = _block(
        "nested-prose",
        "6.5 K may indicate increased homogeneity.",
        font_size=11,
    )
    nested_prose.bbox = (72, 120, 500, 132)
    nested_prose.page_width = 612
    nested_prose.page_height = 792
    document = understand_document(
        Document(
            "paper.pdf",
            "pdf",
            blocks=[
                _block("intro", "1 Introduction", font_size=14, bold=True),
                equation,
                decimal_prose,
                nested_prose,
            ],
        )
    )

    assert [heading.text for heading in document.headings] == ["1 Introduction"]


def test_chapter_heading_matches_contents_and_repeated_running_headers_are_ignored():
    blocks = [
        _block("contents", "Contents", page=1, font_size=14, bold=True),
        _block("toc-intro", "1 Introduction .......... 1", page=1),
        _block("figures", "List of Figures", page=1, font_size=14, bold=True),
    ]
    for page in (2, 3, 4):
        header = _block(
            f"running:{page}",
            "CHAPTER 1. INTRODUCTION",
            page=page,
            font_size=11,
        )
        header.bbox = (330, 72, 510, 84)
        header.page_width = 612
        header.page_height = 792
        blocks.append(header)
    blocks.extend(
        [
            _block("chapter", "Chapter 1", page=2, font_size=14, bold=True),
            _block("chapter-title", "Introduction", page=2, font_size=14, bold=True),
            _block(
                "appendix-prose",
                "Appendix will be treated as a fixed parameter in this discussion.",
                page=2,
            ),
        ]
    )
    document = understand_document(
        Document("thesis.pdf", "pdf", pages=[Page(i, "") for i in range(1, 5)], blocks=blocks)
    )
    report = run_audit(document, AuditOptions())
    headings = document.headings

    assert [(heading.number, heading.title) for heading in headings] == [("1", "Introduction")]
    assert any(section.kind == "body" for section in document.sections)
    assert not any(section.kind == "appendix" for section in document.sections)
    assert not [issue for issue in report.issues if issue.check_id == "C1"]
    assert all(
        block.role == "running_header"
        for block in document.blocks
        if block.block_id.startswith("running:")
    )


def test_toc_numbering_mismatch_and_page_mapping_use_actual_heading_locations():
    blocks = [
        _block("toc-title", "Contents", page=1, font_size=14, bold=True),
        _block("toc-intro", "1 Introduction .......... 01", page=1),
        _block("toc-refs", "References .......... 35", page=2),
        _block("intro", "1 Introduction", page=3, font_size=14, bold=True),
        _block("refs", "8.\u200bReferences", page=4, font_size=14, bold=True),
        _block("ref1", "[1] Reference text", page=4),
    ]
    pages = [
        Page(1, "Contents", "i"),
        Page(2, "References", "ii"),
        Page(3, "1 Introduction", "1"),
        Page(4, "8. References", "35"),
    ]
    document = understand_document(Document("report.pdf", "pdf", pages=pages, blocks=blocks))
    report = run_audit(document, AuditOptions())

    numbering_issue = next(issue for issue in report.issues if issue.check_id == "C1")
    assert numbering_issue.rule_id == "c1.toc_heading_number_mismatch"
    assert numbering_issue.expected == "8"
    assert numbering_issue.observed is None
    assert not any(issue.check_id == "C2" for issue in report.issues)
    assert len(document.toc_entries) == 2


def test_toc_matches_spelling_variant_when_heading_numbers_agree():
    document = understand_document(
        Document(
            "report.pdf",
            "pdf",
            blocks=[
                _block("contents", "Contents", font_size=14, bold=True),
                _block("toc-intro", "1 Introduction .......... 1"),
                _block("toc-model", "4 Analysis Modeling .......... 5"),
                _block("intro", "1 Introduction", font_size=14, bold=True),
                _block("model", "4. Analysis Modelling", font_size=14, bold=True),
            ],
        )
    )

    issues = run_audit(document, AuditOptions()).issues
    assert not any(issue.check_id == "C1" for issue in issues)


def test_contents_page_mismatch_is_reported_for_a_resolved_heading():
    blocks = [
        _block("toc-title", "Contents", page=1, font_size=14, bold=True),
        _block("toc-intro", "1 Introduction .......... 1", page=1),
        _block("intro", "1 Introduction", page=2, font_size=14, bold=True),
    ]
    document = understand_document(
        Document(
            "report.pdf",
            "pdf",
            pages=[Page(1, "Contents", "i"), Page(2, "1 Introduction", "2")],
            blocks=blocks,
        )
    )

    issues = run_audit(document, AuditOptions()).issues
    page_issue = next(issue for issue in issues if issue.check_id == "C2")
    assert page_issue.expected == "2"
    assert page_issue.observed == "1"
    assert page_issue.pdf_page == 2
    assert page_issue.issue_id
    repeated = next(
        issue for issue in run_audit(document, AuditOptions()).issues
        if issue.check_id == "C2"
    )
    assert repeated.issue_id == page_issue.issue_id


def test_unparseable_contents_are_partial_not_clear():
    document = understand_document(
        Document(
            "report.pdf",
            "pdf",
            blocks=[
                _block("contents", "Contents", font_size=14, bold=True),
                _block("contents-body", "Entries are displayed in an unsupported layout."),
                _block("intro", "1 Introduction", page=2, font_size=14, bold=True),
            ],
        )
    )

    checks = {check.check_id: check for check in run_audit(document, AuditOptions()).checks}
    assert checks["C1"].status == "partial"
    assert checks["C2"].status == "unavailable"


def test_roman_arabic_transition_and_unnumbered_cover_are_not_false_positives():
    document = Document(
        "report.pdf",
        "pdf",
        pages=[
            Page(1, "Cover"),
            Page(2, "Front matter", "i"),
            Page(3, "Contents", "ii"),
            Page(4, "Chapter 1", "1"),
            Page(5, "Chapter 2", "2"),
        ],
    )

    assert check_page_numbers(document, AuditOptions()) == []


def test_page_sequence_detects_a_gap_and_missing_intermediate_label():
    gap = Document("report.pdf", "pdf", pages=[Page(1, "Text", "1"), Page(2, "Text", "3")])
    confident_gap = Document(
        "report.pdf",
        "pdf",
        pages=[
            Page(1, "Text", "1", printed_page_confidence="high"),
            Page(2, "Text", "3", printed_page_confidence="high"),
        ],
    )
    missing = Document(
        "report.pdf",
        "pdf",
        pages=[Page(1, "Text", "1"), Page(2, "Text"), Page(3, "Text", "3")],
    )

    assert any("skips" in issue.message for issue in check_page_numbers(gap, AuditOptions()))
    confident_issues = check_page_numbers(confident_gap, AuditOptions())
    assert len(confident_issues) == 1
    assert confident_issues[0].status == "confirmed"
    assert confident_issues[0].severity == "error"
    missing_issues = check_page_numbers(missing, AuditOptions())
    assert len(missing_issues) == 1
    assert missing_issues[0].rule_id == "c3.missing_intermediate_page_number"


def test_backward_page_number_change_is_an_uncertain_reset_not_a_pass():
    document = Document(
        "report.pdf",
        "pdf",
        pages=[Page(1, "Chapter end", "5"), Page(2, "New section", "1")],
    )

    issues = check_page_numbers(document, AuditOptions())
    assert len(issues) == 1
    assert issues[0].status == "potential"
    assert issues[0].confidence == "low"
    assert issues[0].severity == "warning"


def test_low_confidence_page_labels_do_not_create_confirmed_sequence_errors():
    document = Document(
        "paper.pdf",
        "pdf",
        pages=[
            Page(1, "Text", "1", printed_page_confidence="high"),
            Page(2, "Text", "3", printed_page_confidence="low"),
        ],
    )

    issues = check_page_numbers(document, AuditOptions())
    report = run_audit(document, AuditOptions())
    page_check = next(check for check in report.checks if check.check_id == "C3")

    assert len(issues) == 1
    assert issues[0].status == "potential"
    assert issues[0].severity == "warning"
    assert page_check.status == "partial"


def test_chapter_caption_sequences_continued_tables_and_ranges():
    document = _heading_document(
        "Figure 2.1: First figure",
        "Figure 2.2: Second figure",
        "Table 2.1: Results",
        "Table 2.1 (continued): More results",
        "Figures 2.1–2.2 and Table 2.1 are shown below.",
    )
    assert check_figures_tables(document, AuditOptions()) == []


def test_missing_caption_reference_in_range_is_reported():
    document = _heading_document(
        "Figure 2.1: First figure",
        "Figure 2.2: Second figure",
        "See Figures 2.1–2.3 for the complete result.",
    )

    issues = check_figures_tables(document, AuditOptions())
    assert len(issues) == 1
    assert issues[0].expected == "2.3"
    assert issues[0].rule_id == "c4.reference_to_missing_figure"


def test_figure_list_entry_matches_caption_and_reports_mismatch():
    def document_with_list(number: str) -> Document:
        return understand_document(
            Document(
                "report.pdf",
                "pdf",
                blocks=[
                    _block("list-title", "List of Figures", font_size=14, bold=True),
                    _block("list-entry", f"Figure {number} Result .......... 2"),
                    _block("intro", "1 Introduction", page=2, font_size=14, bold=True),
                    _block("caption", "Figure 1.1: Result", page=2),
                ],
            )
        )

    assert check_figures_tables(document_with_list("1.1"), AuditOptions()) == []
    mismatch = check_figures_tables(document_with_list("1.2"), AuditOptions())
    assert len(mismatch) == 1
    assert mismatch[0].rule_id == "c4.list_entry_without_figure_caption"
    assert mismatch[0].status == "potential"
    assert mismatch[0].severity == "warning"


def test_table_list_to_body_label_comparison_uses_numbered_title_blocks():
    def document_with_body_label(number: str) -> Document:
        return understand_document(
            Document(
                "report.pdf",
                "pdf",
                blocks=[
                    _block("list-title", "List of Tables", font_size=14, bold=True),
                    _block("list-entry", "Table 4.1.1: Sessions .......... 2"),
                    _block("intro", "1 Introduction", page=2, font_size=14, bold=True),
                    _block("body-heading", f"{number}. Sessions", page=2),
                ],
            )
        )

    assert check_figures_tables(document_with_body_label("4.1.1"), AuditOptions()) == []
    mismatch = check_figures_tables(document_with_body_label("1"), AuditOptions())
    assert len(mismatch) == 1
    assert mismatch[0].expected == "4.1.1"
    assert mismatch[0].observed == "1"


def test_numeric_citation_ranges_merge_multiline_references_and_ignore_body_lists():
    blocks = [
        _block("intro", "1 Introduction", font_size=14, bold=True),
        _block("list1", "1. Setup steps"),
        _block("list2", "2. Collect data"),
        _block("citation", "Prior work [1, 2–3] supports this method."),
        _block("refs-heading", "8. References", page=2, font_size=14, bold=True),
        _block("ref1", "[1]", page=2),
        _block("ref1-text", "First reference, continued across a second line.", page=2),
        _block("ref2", "[2] Second reference", page=2),
        _block("ref3", "[3] Third reference", page=2),
    ]
    document = understand_document(Document("paper.pdf", "pdf", blocks=blocks))

    assert [citation.numbers for citation in document.citations] == [[1, 2, 3]]
    assert len(document.references) == 3
    assert "continued across" in document.references[0].text
    assert not [issue for issue in run_checks(document, AuditOptions("research_paper")) if issue.check_id == "C7"]


def test_citations_in_source_code_style_are_not_treated_as_references():
    document = understand_document(
        Document(
            "manual.docx",
            "docx",
            blocks=[
                _block("intro", "1 Introduction", font_size=14, bold=True),
                _block("code", r"\textls[160]{Title} and \command[1]", style="Source Code"),
                _block("body-citation", "Prior work [2] supports this method."),
                _block("references", "References", page=2, font_size=14, bold=True),
                _block("reference", "[2] Valid reference entry", page=2),
            ],
        )
    )

    assert [citation.numbers for citation in document.citations] == [[2]]
    assert not [issue for issue in run_checks(document, AuditOptions()) if issue.check_id == "C7"]


def test_author_date_year_on_its_own_line_is_not_a_numeric_reference():
    document = understand_document(
        Document(
            "paper.pdf",
            "pdf",
            blocks=[
                _block("intro", "1 Introduction", font_size=14, bold=True),
                _block("citation", "Prior work (Smith, 2007) supports this approach."),
                _block("references", "References", page=2, font_size=14, bold=True),
                _block("author", "A. Smith. A study of documents.", page=2),
                _block("year", "2007.", page=2),
            ],
        )
    )
    report = run_audit(document, AuditOptions("research_paper"))
    citation_check = next(check for check in report.checks if check.check_id == "C7")

    assert document.references == []
    assert citation_check.status == "partial"
    assert citation_check.issues == []


def test_genuinely_missing_reference_and_no_applicable_toc_or_bibliography():
    cited_without_entry = _heading_document("The method is supported by [4].")
    missing = run_audit(cited_without_entry, AuditOptions("research_paper"))
    assert any(issue.check_id == "C7" and issue.expected == "Reference [4]" for issue in missing.issues)

    plain_report = _heading_document("A body paragraph without a contents page or citations.")
    report = run_audit(plain_report, AuditOptions("project_report"))
    statuses = {check.check_id: check.status for check in report.checks}
    assert statuses["C1"] == "not_applicable"
    assert statuses["C2"] == "not_applicable"
    assert statuses["C7"] == "not_applicable"
    assert statuses["C3"] == "partial"
    c6 = next(check for check in report.checks if check.check_id == "C6")
    assert c6.status == "passed"
    assert "placeholder patterns" in c6.scope


def test_repeated_rule_findings_group_without_losing_evidence_locations():
    document = _heading_document("See Figure 9.", "See Figure 10.")
    report = run_audit(document, AuditOptions())

    figure_findings = [
        issue for issue in report.issues
        if issue.check_id == "C4" and issue.rule_id == "c4.reference_to_missing_figure"
    ]
    group = next(
        group for group in report.finding_groups
        if group.check_id == "C4" and group.rule_id == "c4.reference_to_missing_figure"
    )

    assert len(figure_findings) == 2
    assert len({issue.issue_id for issue in figure_findings}) == 2
    assert {issue.block_id for issue in group.issues} == {"body:0", "body:1"}
    assert {issue.expected for issue in group.issues} == {"9", "10"}
    assert group.group_id == next(
        item.group_id for item in run_audit(document, AuditOptions()).finding_groups
        if item.rule_id == "c4.reference_to_missing_figure"
    )


def test_same_block_missing_citations_receive_distinct_stable_issue_ids():
    document = _heading_document("This cites [4, 5].")
    report = run_audit(document, AuditOptions(document_type="research_paper"))
    findings = [
        issue for issue in report.issues
        if issue.rule_id == "c7.citation_without_reference"
    ]

    assert {issue.expected for issue in findings} == {"Reference [4]", "Reference [5]"}
    assert len({issue.issue_id for issue in findings}) == 2
    assert all(issue.block_id == "body:0" for issue in findings)


def test_author_date_citations_are_reported_as_unsupported_coverage():
    document = _heading_document("Prior work (Smith et al., 2024) describes this approach.")
    report = run_audit(document, AuditOptions("research_paper"))
    citation_check = next(check for check in report.checks if check.check_id == "C7")

    assert citation_check.status == "partial"
    assert "author-date" in citation_check.reason.casefold()


def test_author_date_bibliography_numbers_do_not_create_numeric_citation_findings():
    document = _heading_document(
        "Prior work (Smith, 2007) describes this approach.",
        "References",
        "469",
        "A. Smith. A study of document structure.",
    )
    report = run_audit(document, AuditOptions("research_paper"))
    citation_check = next(check for check in report.checks if check.check_id == "C7")

    assert citation_check.status == "partial"
    assert citation_check.issues == []


def test_pdf_page_labels_use_footer_geometry_and_ignore_unrelated_body_numbers(tmp_path):
    path = tmp_path / "layout.pdf"
    pdf = fitz.open()
    cover = pdf.new_page()
    cover.insert_text((72, 72), "Unnumbered cover")
    roman = pdf.new_page()
    roman.insert_text((72, 72), "Contents\n34")
    roman.insert_text((72, 780), "i")
    arabic = pdf.new_page()
    arabic.insert_text((72, 72), "1 Introduction")
    arabic.insert_text((72, 780), "1")
    pdf.save(path)
    pdf.close()

    from app.extract import extract_pdf

    document = extract_pdf(path)
    assert [page.printed_page for page in document.pages] == [None, "i", "1"]
    assert document.pages[1].printed_page_confidence in {"high", "medium"}
    assert check_page_numbers(document, AuditOptions()) == []


def test_pdf_two_column_reading_order_keeps_columns_separate(tmp_path):
    path = tmp_path / "columns.pdf"
    pdf = fitz.open()
    page = pdf.new_page()
    left = [f"Left col {index}: research evidence and method." for index in range(4)]
    right = [f"Right col {index}: research evidence and method." for index in range(4)]
    for index, text in enumerate(left):
        page.insert_text((72, 100 + index * 28), text)
    for index, text in enumerate(right):
        page.insert_text((320, 100 + index * 28), text)
    pdf.save(path)
    pdf.close()

    from app.extract import extract_pdf

    document = extract_pdf(path)
    extracted = [block.text for block in document.blocks]
    assert extracted[:4] == left
    assert extracted[4:] == right
