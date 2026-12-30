from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import pymupdf as fitz
from docx import Document as DocxDocument
from docx.enum.section import WD_SECTION
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_VERSION = "1.0"
SYNTHETIC_LICENSE = "First-party synthetic content; no third-party document text."


@dataclass(frozen=True)
class Fixture:
    document_id: str
    split: str
    category: str
    document_type: str
    file_type: str
    layout_family: str
    scenario: str = "clean"
    columns: int = 1


FIXTURES = [
    Fixture("project-01", "development", "college_project_report", "project_report", "pdf", "classic"),
    Fixture("project-02", "development", "college_project_report", "project_report", "pdf", "classic", "toc_number_mismatch"),
    Fixture("project-03", "development", "college_project_report", "project_report", "pdf", "classic", "toc_page_mismatch"),
    Fixture("project-04", "development", "college_project_report", "project_report", "pdf", "classic", "page_number_gap"),
    Fixture("project-05", "holdout", "college_project_report", "project_report", "pdf", "alternate"),
    Fixture("ieee-like-01", "development", "two_column_research_paper", "research_paper", "pdf", "classic", columns=2),
    Fixture("ieee-like-02", "development", "two_column_research_paper", "research_paper", "pdf", "classic", "missing_figure", 2),
    Fixture("ieee-like-03", "development", "two_column_research_paper", "research_paper", "pdf", "classic", "heading_gap", 2),
    Fixture("ieee-like-04", "holdout", "two_column_research_paper", "research_paper", "pdf", "alternate", columns=2),
    Fixture("research-01", "development", "other_research_paper", "research_paper", "pdf", "classic"),
    Fixture("research-02", "development", "other_research_paper", "research_paper", "pdf", "classic", "citation_missing"),
    Fixture("research-03", "development", "other_research_paper", "research_paper", "pdf", "classic", "author_date"),
    Fixture("research-04", "holdout", "other_research_paper", "research_paper", "pdf", "alternate"),
    Fixture("thesis-01", "development", "thesis_dissertation", "thesis", "docx", "classic", "stale_toc"),
    Fixture("thesis-02", "development", "thesis_dissertation", "thesis", "pdf", "classic"),
    Fixture("thesis-03", "holdout", "thesis_dissertation", "thesis", "docx", "alternate"),
    Fixture("docx-01", "development", "docx_academic", "report", "docx", "classic"),
    Fixture("docx-02", "development", "docx_academic", "report", "docx", "classic", "placeholder"),
    Fixture("docx-03", "development", "docx_academic", "report", "docx", "classic", "continued_table"),
    Fixture("docx-04", "holdout", "docx_academic", "report", "docx", "alternate"),
    Fixture("adversarial-01", "development", "synthetic_adversarial", "research_paper", "pdf", "classic", "unicode_heading"),
    Fixture("adversarial-02", "development", "synthetic_adversarial", "research_paper", "pdf", "classic", "decimal_prose"),
    Fixture("adversarial-03", "development", "synthetic_adversarial", "project_report", "docx", "classic", "no_contents"),
    Fixture("adversarial-04", "holdout", "synthetic_adversarial", "project_report", "pdf", "alternate", "multipage_contents"),
    Fixture("adversarial-05", "holdout", "synthetic_adversarial", "other", "pdf", "alternate", "image_only"),
    Fixture("adversarial-06", "holdout", "synthetic_adversarial", "other", "docx", "alternate", "corrupt_docx"),
]


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _json(path: Path, content: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(content, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _page_label(scenario: str, physical_index: int) -> str:
    if scenario == "page_number_gap":
        return ["i", "1", "3", "4", "5"][physical_index]
    if scenario == "valid_reset":
        return ["i", "5", "1", "2", "3"][physical_index]
    return ["i", "1", "2", "3", "4"][physical_index]


def _page_size(family: str) -> tuple[float, float]:
    return (612.0, 792.0) if family == "alternate" else (595.0, 842.0)


def _insert(page, text: str, x: float, y: float, size: float = 11, bold: bool = False) -> None:
    page.insert_text(
        (x, y),
        text,
        fontname="hebo" if bold else "helv",
        fontsize=size,
        color=(0.08, 0.08, 0.08),
    )


def _insert_footer(page, label: str, width: float, height: float, family: str) -> None:
    x = width / 2 - (len(label) * 2 if family == "classic" else len(label) * 2.5)
    _insert(page, label, x, height - 28, 9)


def _add_pdf_contents(page, entries: list[tuple[str, str]], width: float, family: str) -> None:
    margin = 64 if family == "classic" else 52
    _insert(page, "Contents", margin, 66, 16, bold=True)
    for index, (title, page_label) in enumerate(entries):
        _insert(page, f"{title} .......... {page_label}", margin, 104 + index * 22, 10.5)


def _add_pdf_body(
    page,
    heading: str,
    paragraphs: list[str],
    width: float,
    height: float,
    family: str,
    columns: int,
) -> None:
    margin = 58 if family == "classic" else 48
    _insert(page, heading, margin, 72, 14 if family == "classic" else 13, bold=True)
    if columns == 1:
        for index, text in enumerate(paragraphs):
            _insert(page, text, margin, 105 + index * 21, 10.5 if family == "classic" else 10)
        return
    split = width / 2
    per_column = max(4, (len(paragraphs) + 1) // 2)
    for index, text in enumerate(paragraphs):
        column = 0 if index < per_column else 1
        row = index if column == 0 else index - per_column
        x = margin if column == 0 else split + 10
        y = 112 + row * 22
        _insert(page, text[:58], x, y, 9.5)


def _pdf_fixture(spec: Fixture, path: Path) -> int:
    if spec.scenario == "image_only":
        pdf = fitz.open()
        page = pdf.new_page(width=612, height=792)
        page.draw_rect(fitz.Rect(80, 100, 500, 220), color=(0.2, 0.3, 0.4), fill=(0.9, 0.9, 0.9))
        pdf.save(path)
        page_count = pdf.page_count
        pdf.close()
        return page_count

    width, height = _page_size(spec.layout_family)
    pdf = fitz.open()
    if spec.scenario == "multipage_contents":
        headings = [
            ("1 Introduction", "1"),
            ("2 Background", "2"),
            ("3 Methods", "3"),
            ("4 Results", "4"),
            ("5 Discussion", "5"),
        ]
        toc_pages = [headings[:3], headings[3:] + [("References", "6")]]
        for index, entries in enumerate(toc_pages):
            page = pdf.new_page(width=width, height=height)
            _add_pdf_contents(page, entries, width, spec.layout_family)
            _insert_footer(page, "i" if index == 0 else "ii", width, height, spec.layout_family)
        for index, (heading, _) in enumerate(headings):
            page = pdf.new_page(width=width, height=height)
            paragraphs = [
                f"Synthetic section {index + 1} records a reproducible observation.",
                "Valid numbered lists and decimal values are ordinary body content.",
                "Prior work [1] supports the background and method.",
                "See Figure 1 for the study overview.",
            ]
            _add_pdf_body(page, heading, paragraphs, width, height, spec.layout_family, spec.columns)
            if index == 3:
                _insert(page, "Figure 1: Study overview", 70, 230, 10.5)
            _insert_footer(page, str(index + 1), width, height, spec.layout_family)
        references = pdf.new_page(width=width, height=height)
        _insert(references, "References", 64, 72, 14, bold=True)
        _insert(references, "[1] Synthetic source used only for this generated fixture.", 64, 110, 10.5)
        _insert_footer(references, "6", width, height, spec.layout_family)
        pdf.save(path)
        page_count = pdf.page_count
        pdf.close()
        return page_count

    if spec.scenario == "no_contents":
        for index, heading in enumerate(("Introduction", "Methods", "Results")):
            page = pdf.new_page(width=width, height=height)
            paragraphs = ["This synthetic document has no contents or bibliography section."]
            _add_pdf_body(page, heading, paragraphs, width, height, spec.layout_family, spec.columns)
            _insert_footer(page, str(index + 1), width, height, spec.layout_family)
        pdf.save(path)
        page_count = pdf.page_count
        pdf.close()
        return page_count

    headings = ["1 Introduction", "2 Methods", "3 Results"]
    if spec.scenario == "heading_gap":
        headings[2] = "4 Results"
    if spec.scenario == "toc_number_mismatch":
        headings.append("8 References")
    else:
        headings.append("References")

    labels = [_page_label(spec.scenario, index) for index in range(5)]
    toc_entries = [
        (headings[0], labels[1]),
        (headings[1], labels[2]),
        (headings[2], labels[3]),
        (headings[3], labels[4]),
    ]
    if spec.scenario == "toc_number_mismatch":
        toc_entries[-1] = ("References", labels[4])
    if spec.scenario == "toc_page_mismatch":
        toc_entries[1] = (headings[1], "9")
    page = pdf.new_page(width=width, height=height)
    _add_pdf_contents(page, toc_entries, width, spec.layout_family)
    _insert_footer(page, labels[0], width, height, spec.layout_family)

    body_text = [
        "This first paragraph describes the synthetic study and its scope.",
        "A numbered list item and decimal prose are not document headings.",
        "Prior work [1] supports the method and background.",
        "See Figure 1 for the study overview.",
    ]
    if spec.scenario == "missing_figure":
        body_text[-1] = "See Figure 9 for the study overview."
    if spec.scenario == "citation_missing":
        body_text[2] = "Prior work [1, 2] supports the method and background."
    if spec.scenario == "author_date":
        body_text[2] = "Prior work (Smith et al., 2024) supports the method and background."
    if spec.scenario == "decimal_prose":
        body_text[1] = "The observed values were 56.35 and 56.33, respectively."
    if spec.scenario == "valid_reset":
        body_text[0] = "This page begins a new, intentionally restarted section sequence."
    for index in range(3):
        page = pdf.new_page(width=width, height=height)
        heading = headings[index]
        paragraphs = body_text if index == 0 else [
            f"Synthetic section {index + 1} contains a distinct academic discussion.",
            "Ordinary prose and list labels remain separate from heading numbering.",
            "Prior work [1] supports this section.",
        ]
        if index == 0 and spec.scenario == "unicode_heading":
            heading = "1 Introduction"
        _add_pdf_body(page, heading, paragraphs, width, height, spec.layout_family, spec.columns)
        if index == 0 and spec.scenario == "unicode_heading":
            _insert(page, "1.1\u200bBackground", 68, 230, 12, bold=True)
        if index == 2:
            _insert(page, "Figure 1: Study overview", 68, 226, 10.5)
        if index == 1 and spec.scenario == "placeholder":
            _insert(page, "TODO: replace the sample analysis text.", 68, 226, 10.5)
        _insert_footer(page, labels[index + 1], width, height, spec.layout_family)

    references = pdf.new_page(width=width, height=height)
    _insert(references, headings[3], 64, 72, 14, bold=True)
    _insert(references, "[1] Synthetic source used only for this generated fixture.", 64, 110, 10.5)
    _insert_footer(references, labels[4], width, height, spec.layout_family)
    pdf.save(path)
    page_count = pdf.page_count
    pdf.close()
    return page_count


def _add_toc_field(document: DocxDocument) -> None:
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), ' TOC \\o "1-3" \\h \\z \\u ')
    run = OxmlElement("w:r")
    text = OxmlElement("w:t")
    text.text = "1 Introduction\t1"
    run.append(text)
    field.append(run)
    document._body._element.append(field)
    update = OxmlElement("w:updateFields")
    update.set(qn("w:val"), "false")
    document.settings.element.append(update)


def _docx_fixture(spec: Fixture, path: Path) -> int | None:
    if spec.scenario == "corrupt_docx":
        path.write_bytes(b"not a valid DOCX package")
        return None

    document = DocxDocument()
    section = document.sections[0]
    section.top_margin = Inches(0.8 if spec.layout_family == "alternate" else 1.0)
    section.left_margin = Inches(0.75 if spec.layout_family == "alternate" else 1.0)
    section.right_margin = Inches(0.75 if spec.layout_family == "alternate" else 1.0)
    section.header.paragraphs[0].text = "Generated academic document"
    section.footer.paragraphs[0].text = "Generated locally; no external source"

    if spec.scenario != "no_contents":
        document.add_heading("Contents", level=1)
        document.add_paragraph("1 Introduction .......... 1")
        document.add_paragraph("2 Methods .......... 2")
        document.add_paragraph("3 Results .......... 3")
        document.add_paragraph("References .......... 4")

    document.add_heading("1 Introduction", level=1)
    document.add_paragraph("This synthetic paragraph describes a study without external content.")
    if spec.scenario != "no_contents":
        document.add_paragraph("Prior work [1] supports this method.")
    if spec.scenario == "placeholder":
        document.add_paragraph("TODO: replace this sample title.")
    if spec.scenario == "continued_table":
        document.add_paragraph("Table 1: Experimental values")
        document.add_table(rows=2, cols=2).cell(0, 0).text = "Trial"
        document.paragraphs[-1].add_run(" ")
        document.add_paragraph("Table 1 (continued): Additional values")
        nested = document.tables[0].cell(0, 1).add_table(rows=1, cols=1)
        nested.cell(0, 0).text = "Nested synthetic cell"
        document.add_paragraph("1. This numbered list is not a heading.")
    document.add_heading("2 Methods", level=1)
    document.add_paragraph("The method is deterministic and the input remains unchanged.")
    if spec.scenario != "no_contents":
        document.add_heading("3 Results", level=1)
        document.add_paragraph("Figure 1: Study overview")
        document.add_paragraph("See Figure 1 and cite [1].")
        document.add_heading("References", level=1)
        document.add_paragraph("[1] Synthetic source used only for this generated fixture.")

    if spec.scenario == "stale_toc":
        _add_toc_field(document)
    if spec.layout_family == "alternate":
        document.add_section(WD_SECTION.NEW_PAGE)
        document.sections[-1].orientation = 1
        document.sections[-1].page_width = Inches(11)
        document.sections[-1].page_height = Inches(8.5)
        document.sections[-1].left_margin = Inches(0.7)
        document.sections[-1].right_margin = Inches(0.7)
        document.add_paragraph("Landscape appendix section.")

    document.save(path)
    return None


def _finding(
    spec: Fixture,
    check_id: str,
    rule_id: str,
    description: str,
    evidence: str,
    *,
    pdf_page: int | None = None,
    printed_page: str | None = None,
    severity: str = "error",
    confidence: str = "high",
    status: str = "confirmed",
    human_confirmation_required: bool = False,
) -> dict:
    return {
        "finding_id": f"{spec.document_id}-{check_id.casefold()}-{rule_id.rsplit('.', 1)[-1]}",
        "check_id": check_id,
        "rule_id": rule_id,
        "description": description,
        "expected_behavior": description,
        "severity": severity,
        "annotation_confidence": "high",
        "human_confirmation_required": human_confirmation_required,
        "location": {
            "pdf_page": pdf_page,
            "printed_page": printed_page,
            "block_id": None,
        },
        "evidence_quote": evidence,
        "observed_status": status,
        "machine_confidence": confidence,
    }


def _annotation(spec: Fixture) -> dict:
    expected: dict[str, list[dict]] = {f"C{index}": [] for index in range(1, 9)}
    statuses: dict[str, str] = {}
    scenario = spec.scenario
    pdf = spec.file_type == "pdf"
    if scenario in {"image_only", "corrupt_docx"}:
        return {
            "annotation_version": "1.0",
            "document_id": spec.document_id,
            "split": spec.split,
            "annotation_status": "synthetic_injected",
            "annotation_source": "fixture_generator_spec",
            "human_reviewed": False,
            "expected_outcome": "extraction_unavailable",
            "valid_structures": [],
            "checks": [],
        }

    if scenario == "no_contents":
        statuses.update({"C1": "not_applicable", "C2": "not_applicable"})
    else:
        statuses["C1"] = "passed"
        statuses["C2"] = "passed" if pdf else "unavailable"
    if scenario == "toc_number_mismatch":
        statuses["C1"] = "findings"
        expected["C1"].append(
            _finding(spec, "C1", "c1.toc_heading_number_mismatch",
                     "Contents numbering differs from the body heading.", "References", pdf_page=1)
        )
    if scenario == "toc_page_mismatch":
        statuses["C2"] = "findings"
        expected["C2"].append(
            _finding(spec, "C2", "c2.toc_page_mismatch",
                     "The listed contents page differs from the mapped heading page.", "Contents: 9", pdf_page=3, printed_page="2")
        )
    if not pdf:
        statuses["C2"] = "unavailable" if scenario != "no_contents" else "not_applicable"
        statuses["C3"] = "unavailable"
    elif scenario == "page_number_gap":
        statuses["C3"] = "findings"
        expected["C3"].append(
            _finding(spec, "C3", "c3.skipped_page_number",
                     "Printed page numbering skips a value.", "1 followed by 3", pdf_page=3, printed_page="3")
        )
    elif scenario == "valid_reset":
        statuses["C3"] = "partial"
        expected["C3"].append(
            _finding(spec, "C3", "c3.possible_page_number_reset",
                     "An intentional page-number reset should be surfaced as a potential warning.", "5 followed by 1",
                     pdf_page=3, printed_page="1", severity="warning", confidence="low",
                     status="potential", human_confirmation_required=True)
        )
    else:
        statuses["C3"] = "passed"

    if scenario == "no_contents":
        statuses.update({"C4": "not_applicable", "C5": "passed", "C7": "not_applicable"})
    else:
        statuses.update({"C4": "passed", "C5": "passed"})
        if scenario == "missing_figure":
            statuses["C4"] = "findings"
            expected["C4"].append(
                _finding(spec, "C4", "c4.reference_to_missing_figure",
                         "A body reference to a figure without a matching caption is reported.", "Figure 9",
                         pdf_page=2, printed_page="1")
            )
        if scenario == "heading_gap":
            statuses["C5"] = "findings"
            expected["C5"].append(
                _finding(spec, "C5", "c5.skipped_heading_number",
                         "The recognized heading sequence identifies a skipped number.", "4 Results", pdf_page=4, printed_page="3")
            )
        if scenario == "citation_missing":
            statuses["C7"] = "findings"
            expected["C7"].append(
                _finding(spec, "C7", "c7.citation_without_reference",
                         "A numeric citation without a bibliography entry is reported.", "[2]",
                         pdf_page=2, printed_page="1")
            )
        elif scenario == "author_date":
            statuses["C7"] = "partial"
        else:
            statuses["C7"] = "passed"

    if scenario == "stale_toc":
        statuses["C8"] = "findings"
        expected["C8"].append(
            _finding(spec, "C8", "c8.toc_refresh_not_enabled",
                     "A TOC field without automatic refresh is shown as a warning, not proof of stale content.",
                     "TOC field found", severity="warning", confidence="medium", status="potential",
                     human_confirmation_required=True)
        )
    else:
        statuses["C8"] = "not_applicable" if pdf else "passed"

    statuses["C6"] = "findings" if scenario == "placeholder" else "passed"
    if scenario == "placeholder":
        expected["C6"].append(
            _finding(spec, "C6", "c6.placeholder_text",
                     "An explicit TODO placeholder is detected.", "TODO")
        )
    valid = [
        "The front-matter Roman-to-Arabic transition is intentional.",
        "Numeric lists and decimal prose are not headings.",
        "Figure 1 has a matching caption and body reference.",
        "Citation [1] has a matching numbered bibliography entry.",
    ]
    if scenario == "continued_table":
        valid.append("A repeated table number marked continued is a valid continuation.")
    if scenario == "valid_reset":
        valid.append("Printed page numbering restarts at a section boundary intentionally.")
    if scenario == "unicode_heading":
        valid.append("A heading contains a zero-width Unicode separator.")
    return {
        "annotation_version": "1.0",
        "document_id": spec.document_id,
        "split": spec.split,
        "annotation_status": "synthetic_injected" if scenario not in {"clean", "continued_table", "unicode_heading", "decimal_prose", "multipage_contents"} else "synthetic_valid",
        "annotation_source": "fixture_generator_spec",
        "human_reviewed": False,
        "expected_outcome": "audit_available",
        "valid_structures": valid,
        "checks": [
            {
                "check_id": check_id,
                "applicability": "not_applicable" if statuses[check_id] == "not_applicable" else "applicable",
                "expected_status": statuses[check_id],
                "scoreable": statuses[check_id] in {"passed", "findings"},
                "findings": expected[check_id],
            }
            for check_id in (f"C{index}" for index in range(1, 9))
        ],
    }


def generate(root: Path = ROOT) -> dict:
    documents = []
    for spec in FIXTURES:
        directory = root / "documents" / spec.split
        directory.mkdir(parents=True, exist_ok=True)
        filename = f"{spec.document_id}.{spec.file_type}"
        path = directory / filename
        page_count = _pdf_fixture(spec, path) if spec.file_type == "pdf" else _docx_fixture(spec, path)
        relative = path.relative_to(root).as_posix()
        annotation =         _annotation(spec)
        annotation_path = root / "annotations" / spec.split / f"{spec.document_id}.json"
        _json(annotation_path, annotation)
        layout = {
            "family": spec.layout_family,
            "columns": spec.columns if spec.file_type == "pdf" else None,
            "synthetic_category": spec.category,
            "scenario": spec.scenario,
            "page_numbering": (
                "Roman front matter and Arabic body with intentional reset"
                if spec.scenario == "valid_reset"
                else "Roman front matter followed by Arabic body"
                if spec.file_type == "pdf"
                else "Native DOCX section/header/footer properties; rendered pages unavailable"
            ),
        }
        checks = annotation["checks"]
        documents.append(
            {
                "document_id": spec.document_id,
                "split": spec.split,
                "source_type": "synthetic",
                "source_url": None,
                "license_or_usage_conditions": SYNTHETIC_LICENSE,
                "acquisition_date": None,
                "file": relative,
                "file_format": spec.file_type,
                "sha256": _digest(path),
                "byte_size": path.stat().st_size,
                "document_type": spec.document_type,
                "physical_page_count": page_count,
                "layout_characteristics": layout,
                "applicable_checks": [
                    item["check_id"] for item in checks if item["applicability"] == "applicable"
                ],
                "unsupported_checks": [
                    item["check_id"] for item in checks if item["expected_status"] == "unavailable"
                ],
                "annotation_file": annotation_path.relative_to(root).as_posix(),
                "annotation_status": annotation["annotation_status"],
                "expected_outcome": annotation["expected_outcome"],
            }
        )
    manifest = {
        "manifest_version": MANIFEST_VERSION,
        "dataset_name": "WordSafe Phase 1.5 synthetic benchmark",
        "dataset_note": (
            "All fixtures are first-party generated synthetic documents. They are not real academic "
            "submissions, publisher templates, or human-reviewed examples."
        ),
        "target_document_count": len(FIXTURES),
        "splits": {
            "development": sum(item.split == "development" for item in FIXTURES),
            "holdout": sum(item.split == "holdout" for item in FIXTURES),
        },
        "documents": documents,
    }
    _json(root / "manifest.json", manifest)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate first-party synthetic WordSafe benchmark fixtures.")
    parser.add_argument("--output", type=Path, default=ROOT, help="Benchmark root directory.")
    args = parser.parse_args()
    manifest = generate(args.output.resolve())
    print(
        f"Generated {len(manifest['documents'])} synthetic fixtures: "
        f"{manifest['splits']['development']} development, {manifest['splits']['holdout']} holdout."
    )


if __name__ == "__main__":
    main()
