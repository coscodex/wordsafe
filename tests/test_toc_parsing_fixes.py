from app.checks import run_audit
from app.models import AuditOptions, Document, DocumentBlock, Page
from app.understanding import understand_document


def _pdf_block(
    block_id: str,
    text: str,
    *,
    page: int,
    bbox: tuple[float, float, float, float],
    font_size: float = 12.0,
    bold: bool = False,
) -> DocumentBlock:
    return DocumentBlock(
        block_id=block_id,
        text=text,
        page=page,
        bbox=bbox,
        page_width=595.0,
        page_height=842.0,
        font_size=font_size,
        bold=bold,
        style="PDF",
        source_part=f"pdf:page:{page}",
        source_index=page,
    )


def test_split_line_toc_and_headings_and_front_matter_lists():
    blocks = [
        # Page 1: Contents with split number+title rows and front/back matter entries
        _pdf_block("p1:1", "CONTENTS", page=1, bbox=(72, 72, 160, 90), font_size=15.5, bold=True),
        _pdf_block("p1:2", "CONTENTS ................................................ 1", page=1, bbox=(92, 110, 525, 122), font_size=10.8, bold=True),
        _pdf_block("p1:3", "FIGURES .................................................. 2", page=1, bbox=(92, 130, 525, 142), font_size=10.8, bold=True),
        _pdf_block("p1:4", "TABLES ................................................... 3", page=1, bbox=(92, 150, 525, 162), font_size=10.8, bold=True),
        _pdf_block("p1:5", "SYMBOLS AND ABBREVIATIONS ................................ 4", page=1, bbox=(92, 170, 525, 182), font_size=10.8, bold=True),
        _pdf_block("p1:6", "FOREWORD ................................................. 5", page=1, bbox=(92, 190, 525, 202), font_size=10.8, bold=True),
        _pdf_block("p1:7", "1", page=1, bbox=(92, 210, 100, 222), font_size=10.8, bold=True),
        _pdf_block("p1:8", "INTRODUCTION ............................................ 6", page=1, bbox=(120, 210, 525, 222), font_size=10.8, bold=True),
        _pdf_block("p1:9", "1.1", page=1, bbox=(103, 226, 119, 238), font_size=10.2, bold=False),
        _pdf_block("p1:10", "Background .............................................. 6", page=1, bbox=(137, 226, 525, 238), font_size=10.2, bold=False),
        _pdf_block("p1:11", "2", page=1, bbox=(92, 244, 100, 256), font_size=10.8, bold=True),
        _pdf_block("p1:12", "Methods ................................................. 7", page=1, bbox=(120, 244, 525, 256), font_size=10.8, bold=True),
        _pdf_block("p1:13", "2.1", page=1, bbox=(103, 260, 119, 272), font_size=10.2, bold=False),
        _pdf_block("p1:14", "Overview ................................................ 7", page=1, bbox=(137, 260, 525, 272), font_size=10.2, bold=False),
        _pdf_block("p1:15", "2.2", page=1, bbox=(103, 276, 119, 288), font_size=10.2, bold=False),
        _pdf_block("p1:16", "Overview ................................................ 7", page=1, bbox=(137, 276, 525, 288), font_size=10.2, bold=False),
        _pdf_block("p1:17", "APPENDIX ................................................. 8", page=1, bbox=(92, 294, 525, 306), font_size=10.8, bold=True),
        # Page 2: Figures list (must NOT be swallowed into TOC)
        _pdf_block("p2:1", "FIGURES", page=2, bbox=(92, 72, 170, 90), font_size=15.5, bold=True),
        _pdf_block("p2:2", "Figure 1: Sample system diagram .......................... 6", page=2, bbox=(72, 110, 525, 122), font_size=12.0, bold=True),
        # Page 3: Tables list (must NOT be swallowed into TOC)
        _pdf_block("p3:1", "TABLES", page=3, bbox=(92, 72, 165, 90), font_size=15.5, bold=True),
        _pdf_block("p3:2", "Table 1: Sample parameters ............................... 7", page=3, bbox=(72, 110, 525, 122), font_size=12.0, bold=True),
        # Page 4: Symbols and Abbreviations
        _pdf_block("p4:1", "SYMBOLS AND ABBREVIATIONS", page=4, bbox=(92, 72, 340, 90), font_size=15.5, bold=True),
        _pdf_block("p4:2", "CAD", page=4, bbox=(92, 120, 125, 132), font_size=12.0),
        _pdf_block("p4:3", "Computer-Aided Design", page=4, bbox=(180, 120, 320, 132), font_size=12.0),
        # Page 5: Foreword
        _pdf_block("p5:1", "FOREWORD", page=5, bbox=(92, 72, 190, 90), font_size=15.5, bold=True),
        _pdf_block("p5:2", "Thank you to everyone who supported this project.", page=5, bbox=(92, 120, 420, 132), font_size=12.0),
        # Page 6: Body with split-line level-2 heading
        _pdf_block("p6:1", "1 INTRODUCTION", page=6, bbox=(92, 72, 240, 90), font_size=15.4, bold=True),
        _pdf_block("p6:2", "1.1", page=6, bbox=(92, 111, 118, 128), font_size=15.3, bold=True),
        _pdf_block("p6:3", "Background", page=6, bbox=(129, 113, 212, 127), font_size=13.0, bold=True),
        _pdf_block("p6:4", "Body text explaining the synthetic system in detail.", page=6, bbox=(72, 150, 500, 162), font_size=12.0),
        _pdf_block("p6:5", "Figure 1: Sample system diagram", page=6, bbox=(72, 300, 280, 311), font_size=11.0, bold=True),
        # Page 7: Body with two distinct subsections sharing the same title
        _pdf_block("p7:1", "2 Methods", page=7, bbox=(92, 72, 190, 90), font_size=15.4, bold=True),
        _pdf_block("p7:2", "2.1", page=7, bbox=(92, 111, 118, 128), font_size=15.3, bold=True),
        _pdf_block("p7:3", "Overview", page=7, bbox=(129, 113, 200, 127), font_size=13.0, bold=True),
        _pdf_block("p7:4", "First overview paragraph describing the setup.", page=7, bbox=(72, 145, 480, 157), font_size=12.0),
        _pdf_block("p7:5", "2.2", page=7, bbox=(92, 190, 118, 207), font_size=15.3, bold=True),
        _pdf_block("p7:6", "Overview", page=7, bbox=(129, 192, 200, 206), font_size=13.0, bold=True),
        _pdf_block("p7:7", "Second overview paragraph describing evaluation.", page=7, bbox=(72, 225, 480, 237), font_size=12.0),
        _pdf_block("p7:8", "Table 1: Sample parameters", page=7, bbox=(72, 280, 250, 291), font_size=11.0, bold=True),
        # Page 8: Appendix with smaller-than-body caption
        _pdf_block("p8:1", "APPENDIX", page=8, bbox=(92, 72, 180, 90), font_size=15.5, bold=True),
        _pdf_block("p8:2", "Appendix 1: Sample diagram", page=8, bbox=(72, 600, 240, 612), font_size=11.0, bold=True),
    ]
    pages = [Page(i, "", str(i)) for i in range(1, 9)]
    document = understand_document(Document("synthetic.pdf", "pdf", pages=pages, blocks=blocks))

    assert len(document.toc_entries) == 11
    assert [e.number for e in document.toc_entries if e.number] == ["1", "1.1", "2", "2.1", "2.2"]
    assert len(document.list_entries) == 2
    assert [h.number for h in document.headings if h.number] == ["1", "1.1", "2", "2.1", "2.2"]

    report = run_audit(document, AuditOptions())
    c1_issues = [item for item in report.issues if item.check_id == "C1"]
    assert c1_issues == []


def test_real_c1_errors_still_detected_after_split_line_fix():
    blocks = [
        _pdf_block("p1:1", "CONTENTS", page=1, bbox=(72, 72, 160, 90), font_size=15.5, bold=True),
        _pdf_block("p1:2", "1", page=1, bbox=(92, 120, 100, 132), font_size=10.8, bold=True),
        _pdf_block("p1:3", "Introduction ............................................ 2", page=1, bbox=(120, 120, 525, 132), font_size=10.8, bold=True),
        _pdf_block("p1:4", "1.1", page=1, bbox=(103, 140, 119, 152), font_size=10.2, bold=False),
        _pdf_block("p1:5", "Ghost section ........................................... 2", page=1, bbox=(137, 140, 525, 152), font_size=10.2, bold=False),
        _pdf_block("p2:1", "1 Introduction", page=2, bbox=(92, 72, 240, 90), font_size=15.4, bold=True),
        _pdf_block("p2:2", "1.2", page=2, bbox=(92, 111, 118, 128), font_size=15.3, bold=True),
        _pdf_block("p2:3", "Unlisted section", page=2, bbox=(129, 113, 250, 127), font_size=13.0, bold=True),
        _pdf_block("p2:4", "Body text paragraph for median font size.", page=2, bbox=(72, 160, 480, 172), font_size=12.0),
        _pdf_block("p2:5", "Second body text paragraph for median font size.", page=2, bbox=(72, 180, 480, 192), font_size=12.0),
    ]
    pages = [Page(1, "", "1"), Page(2, "", "2")]
    document = understand_document(Document("synthetic_err.pdf", "pdf", pages=pages, blocks=blocks))
    report = run_audit(document, AuditOptions())
    c1_rules = {item.rule_id for item in report.issues if item.check_id == "C1"}
    assert "c1.toc_entry_without_heading" in c1_rules
    assert "c1.heading_missing_from_toc" in c1_rules


def test_same_line_table_row_does_not_become_a_heading():
    blocks = [
        _pdf_block("p1:1", "1 Introduction", page=1, bbox=(72, 72, 220, 90), font_size=15.0, bold=True),
        _pdf_block("p1:2", "Body text paragraph one establishing median font size.", page=1, bbox=(72, 110, 500, 122), font_size=12.0),
        _pdf_block("p1:3", "Body text paragraph two establishing median font size.", page=1, bbox=(72, 130, 500, 142), font_size=12.0),
        # 3-column bold table row on one visual line: must NOT merge into a heading
        _pdf_block("p1:4", "1", page=1, bbox=(72, 170, 90, 184), font_size=12.0, bold=True),
        _pdf_block("p1:5", "Parameter", page=1, bbox=(120, 170, 220, 184), font_size=12.0, bold=True),
        _pdf_block("p1:6", "Value", page=1, bbox=(300, 170, 360, 184), font_size=12.0, bold=True),
        # 2-column table row where right cell ends with a period: must NOT merge into a heading
        _pdf_block("p1:7", "2", page=1, bbox=(72, 195, 90, 209), font_size=12.0, bold=True),
        _pdf_block("p1:8", "Measured result.", page=1, bbox=(120, 195, 250, 209), font_size=12.0, bold=True),
    ]
    document = understand_document(Document("table_row.pdf", "pdf", pages=[Page(1, "", "1")], blocks=blocks))
    assert [h.text for h in document.headings] == ["1 Introduction"]


def test_slightly_smaller_bold_heading_behavior_under_096_rule():
    blocks = [
        _pdf_block("p1:1", "1 Introduction", page=1, bbox=(72, 72, 220, 90), font_size=15.0, bold=True),
        _pdf_block("p1:2", "Body text paragraph one establishing 12pt median font.", page=1, bbox=(72, 110, 500, 122), font_size=12.0),
        _pdf_block("p1:3", "Body text paragraph two establishing 12pt median font.", page=1, bbox=(72, 130, 500, 142), font_size=12.0),
        _pdf_block("p1:4", "Body text paragraph three establishing 12pt median font.", page=1, bbox=(72, 150, 500, 162), font_size=12.0),
        # Single-block bold numbered heading slightly smaller than body (11.4pt = 0.95x): kept by _pdf_heading
        _pdf_block("p1:5", "1.1 Methods", page=1, bbox=(72, 180, 180, 193), font_size=11.4, bold=True),
        # Split-line bold heading slightly smaller than body (11.4pt = 0.95x): dropped by 0.96 rule in _structurally_styled
        _pdf_block("p1:6", "1.2", page=1, bbox=(72, 210, 98, 223), font_size=11.4, bold=True),
        _pdf_block("p1:7", "Results", page=1, bbox=(110, 210, 190, 223), font_size=11.4, bold=True),
        # Bold appendix heading slightly smaller than body (11.4pt = 0.95x): dropped by 0.96 rule in _structurally_styled
        _pdf_block("p1:8", "Appendix A: Proofs", page=1, bbox=(72, 250, 220, 263), font_size=11.4, bold=True),
    ]
    document = understand_document(Document("smaller_heading.pdf", "pdf", pages=[Page(1, "", "1")], blocks=blocks))
    heading_texts = [h.text for h in document.headings]
    assert "1.1 Methods" in heading_texts
    assert "1.2 Results" not in heading_texts
    assert "Appendix A: Proofs" not in heading_texts

