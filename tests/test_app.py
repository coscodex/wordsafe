import shutil

from fastapi.testclient import TestClient

from app.main import app
from tests.make_fixtures import make_docx, make_pdf, make_structural_docx


def test_upload_flow_returns_audit_results(tmp_path):
    pdf_path = make_pdf(tmp_path / "report.pdf")
    client = TestClient(app)
    response = client.post(
        "/audit",
        data={"document_type": "report"},
        files={"file": ("report.pdf", pdf_path.read_bytes(), "application/pdf")},
    )
    assert response.status_code == 200
    assert "Audit results" in response.text
    assert "report.pdf" in response.text
    assert "Passed in scope" in response.text
    assert "built-in placeholder patterns" in response.text


def test_results_group_repeated_findings_and_keep_individual_evidence(tmp_path):
    from docx import Document as DocxDocument

    document = DocxDocument()
    document.add_heading("1 Introduction", level=1)
    document.add_paragraph("See Figure 9 and Figure 10.")
    path = tmp_path / "repeated-findings.docx"
    document.save(path)
    original = path.read_bytes()

    client = TestClient(app)
    response = client.post(
        "/audit",
        data={"document_type": "report"},
        files={"file": ("repeated-findings.docx", original, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )

    assert response.status_code == 200
    assert "References to missing figures" in response.text
    assert "2 evidence locations" in response.text
    assert response.text.count("Reference to missing figure") == 2
    assert "docx:word/document.xml" in response.text
    assert path.read_bytes() == original


def test_docx_audit_is_read_only_and_downloads_original_bytes(tmp_path):
    path = make_docx(tmp_path / "resume.docx")
    original = path.read_bytes()
    client = TestClient(app)
    response = client.post(
        "/audit",
        data={"document_type": "report"},
        files={"file": ("report.docx", original, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    session_id = response.text.split("/download/", 1)[1].split('"', 1)[0]
    assert "Read-only by design" in response.text
    assert "Edit a copy" not in response.text

    download = client.get(f"/download/{session_id}")
    assert download.status_code == 200
    assert download.content == original
    assert path.read_bytes() == original

    edit_response = client.get(f"/edit/{session_id}")
    assert edit_response.status_code == 404


def test_pdf_audit_downloads_original_pdf_without_conversion(tmp_path):
    path = make_pdf(tmp_path / "report.pdf")
    original = path.read_bytes()
    client = TestClient(app)
    response = client.post(
        "/audit",
        data={"document_type": "report"},
        files={"file": ("report.pdf", original, "application/pdf")},
    )
    session_id = response.text.split("/download/", 1)[1].split('"', 1)[0]
    download = client.get(f"/download/{session_id}")
    assert download.status_code == 200
    assert download.content == original


def test_docx_results_render_structural_inventory_and_c8_warning(tmp_path):
    path = make_structural_docx(tmp_path / "structured.docx", update_fields=False)
    original = path.read_bytes()
    client = TestClient(app)
    response = client.post(
        "/audit",
        data={"document_type": "report"},
        files={
            "file": (
                "structured.docx",
                original,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    assert response.status_code == 200
    assert "Structure snapshot" in response.text
    assert "TOC fields" in response.text
    assert "C8" in response.text
    assert "Check coverage" in response.text
    if shutil.which("soffice") or shutil.which("libreoffice"):
        assert "Partial" in response.text
        assert "Fewer than two printed page numbers" in response.text
    else:
        assert "Unavailable" in response.text


def test_workspace_ui_serves_stylesheet_and_drag_drop_upload():
    client = TestClient(app)
    home = client.get("/")
    stylesheet = client.get("/static/app.css")

    assert home.status_code == 200
    assert "drop-zone" in home.text
    assert "Your document stays yours" in home.text
    assert stylesheet.status_code == 200
    assert "prefers-reduced-motion" in stylesheet.text
