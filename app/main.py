import zipfile
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.requests import Request

from app.checks import CHECK_LABELS, run_audit
from app.extract import extract
from app.models import AuditOptions
from app.sessions import AuditSession, sessions

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
GROUP_LABELS = {
    "c4.list_entry_without_table_caption": "Potential table-list and body-label mismatches",
    "c4.list_entry_without_figure_caption": "Potential figure-list and caption mismatches",
    "c4.reference_to_missing_figure": "References to missing figures",
    "c4.reference_to_missing_table": "References to missing tables",
    "c7.citation_without_reference": "Numeric citations without bibliography entries",
    "c7.reference_without_citation": "Numbered bibliography entries not cited in the body",
    "c7.duplicate_reference_number": "Duplicate numbered bibliography entries",
}
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
@asynccontextmanager
async def lifespan(application: FastAPI):
    try:
        yield
    finally:
        sessions.close()


app = FastAPI(title="Academic Report Auditor", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")


def _session(session_id: str) -> AuditSession:
    try:
        return sessions.get(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def _render_results(request: Request, session: AuditSession, path: Path):
    try:
        document = extract(path)
    except (ValueError, RuntimeError, OSError, zipfile.BadZipFile) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    options = AuditOptions(session.document_type, session.forbidden_terms)
    audit = run_audit(document, options)
    issues = audit.issues
    available_checks = audit.checks
    groups_by_check = {}
    for group in audit.finding_groups:
        groups_by_check.setdefault(group.check_id, []).append(
            {
                "group_id": group.group_id,
                "label": (
                    GROUP_LABELS.get(group.rule_id, f"Repeated {CHECK_LABELS[group.check_id]} rule")
                    if len(group.issues) > 1
                    else group.issues[0].message
                ),
                "issues": group.issues,
            }
        )
    structure = document.docx_structure
    structure_summary = None
    if structure is not None:
        structure_summary = {
            "toc_fields": structure.field_count("TOC"),
            "page_fields": structure.field_count("PAGE"),
            "total_page_fields": structure.field_count("NUMPAGES"),
            "reference_fields": sum(
                structure.field_count(kind) for kind in ("REF", "PAGEREF", "NOTEREF")
            ),
            "sequence_fields": structure.field_count("SEQ"),
            "style_count": structure.style_count,
            "numbering_definition_count": structure.numbering_definition_count,
            "update_fields_on_open": structure.update_fields_on_open,
            "sections": structure.sections,
        }
    check_summary = [
        {
            "id": check.check_id,
            "label": CHECK_LABELS[check.check_id],
            "issues": check.issues,
            "issue_count": len(check.issues),
            "groups": groups_by_check.get(check.check_id, []),
            "group_count": sum(
                len(group["issues"]) > 1
                for group in groups_by_check.get(check.check_id, [])
            ),
            "status": check.status,
            "reason": check.reason,
            "evaluated_count": check.evaluated_count,
            "unresolved_count": check.unresolved_count,
            "scope": check.scope,
        }
        for check in available_checks
    ]
    return templates.TemplateResponse(
        request,
        "results.html",
        {
            "filename": session.filename,
            "document_type": session.document_type.replace("_", " ").title(),
            "issues": issues,
            "check_summary": check_summary,
            "error_count": sum(item.severity == "error" for item in issues),
            "warning_count": sum(item.severity == "warning" for item in issues),
            "check_count": sum(check.status != "not_applicable" for check in available_checks),
            "review_incomplete": any(
                check.status in {"partial", "unavailable", "failed"}
                for check in available_checks
            ),
            "warnings": document.warnings,
            "page_count": len(document.pages) or None,
            "session_id": session.session_id,
            "structure": structure_summary,
        },
    )


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse(request, "index.html", {})


@app.post("/audit", response_class=HTMLResponse)
async def audit(
    request: Request,
    file: UploadFile = File(...),
    document_type: str = Form("report"),
    forbidden_terms: str = Form(""),
):
    filename = Path(file.filename or "").name
    suffix = Path(filename).suffix.casefold()
    if suffix not in {".pdf", ".docx"}:
        raise HTTPException(status_code=400, detail="Upload a PDF or DOCX file.")
    if document_type not in {"report", "project_report", "research_paper"}:
        raise HTTPException(status_code=400, detail="Choose a supported document type.")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Files must be 20 MB or smaller.")
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    terms = [term.strip() for term in forbidden_terms.split(",") if term.strip()]
    session = sessions.create(content, filename, suffix[1:], document_type, terms)
    try:
        return _render_results(request, session, session.source_path)
    except HTTPException:
        sessions.discard(session.session_id)
        raise


@app.get("/results/{session_id}", response_class=HTMLResponse)
async def results(request: Request, session_id: str):
    session = _session(session_id)
    return _render_results(request, session, session.source_path)


@app.get("/download/{session_id}")
async def download(session_id: str):
    session = _session(session_id)
    media_type = (
        "application/pdf" if session.file_type == "pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    return FileResponse(session.source_path, filename=session.filename, media_type=media_type)
