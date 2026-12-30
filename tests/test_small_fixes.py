import subprocess

import pytest
from docx import Document as DocxDocument

from app import extract as extract_module
from app.checks import run_audit
from app.models import AuditOptions, DocumentBlock


def _footer_label(text):
    block = DocumentBlock(block_id="footer", text=text, bbox=(280, 780, 320, 795))
    return extract_module._page_label([block], 600, 800)[0]


@pytest.mark.parametrize("word", ["civil", "did", "mix", "ill"])
def test_words_are_not_page_labels(word):
    assert _footer_label(word) is None


@pytest.mark.parametrize("label", ["1", "45", "i", "vi", "XII"])
def test_real_page_labels_are_kept(label):
    assert _footer_label(label) == label


def test_render_timeout_marks_page_checks_unavailable(tmp_path, monkeypatch):
    def slow(path):
        raise subprocess.TimeoutExpired("soffice", 90)

    monkeypatch.setattr(extract_module, "_render_docx", slow)
    docx = DocxDocument()
    docx.add_paragraph("Some text.")
    path = tmp_path / "slow.docx"
    docx.save(path)

    document = extract_module.extract_docx(path)
    checks = {c.check_id: c for c in run_audit(document, AuditOptions("report", [])).checks}

    assert document.pages == []
    assert any("too long" in warning for warning in document.warnings)
    assert checks["C3"].status == "unavailable"
