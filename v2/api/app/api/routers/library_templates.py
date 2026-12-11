"""Law Library Motions & Document Templates Shelf API (Fillable PDF upload + Adobe Acrobat launcher)."""
from __future__ import annotations

import re
import sys
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import load_owned_case_or_404
from app.db.database import get_db
from app.services.auth_service import get_current_user_id
from app.services.motion_drawer_pdfs import (
    TEXAS_DRAWER_MOTIONS,
    generate_blank_motion_pdf,
    get_motion_spec,
)
from app.services.pdf_templates_service import (
    build_working_pdf_copy,
    delete_uploaded_template,
    get_template_file_path,
    get_template_record,
    launch_pdf_in_acrobat,
    list_library_templates,
    save_uploaded_template,
)


router = APIRouter(prefix="/library-templates", tags=["library_templates"])


class OpenAcrobatRequest(BaseModel):
    case_id: str | None = None
    prefill_from_case: bool = True


def _extract_case_caption_fields(db: Session, owner_user_id: str, case_id: str | None) -> tuple[dict[str, str] | None, str]:
    if not case_id:
        return None, "blank"
    case = load_owned_case_or_404(db, case_id, owner_user_id)
    court_name = (case.court_name or "").strip()
    county_match = re.search(r"([A-Za-z .'-]+?)\s+County\b", court_name, re.I)
    county_name = f"{county_match.group(1).strip()} County, Texas" if county_match else ""
    signer_name = (
        case.plaintiff_name if (case.party_role or "").lower() == "plaintiff" else case.defendant_name
    ) or ""
    fields = {
        "cause_number": case.case_number or "",
        "plaintiff_name": case.plaintiff_name or "",
        "defendant_name": case.defendant_name or "",
        "court_name": court_name,
        "county_name": county_name,
        "signer_name": signer_name,
        "declarant_name": signer_name,
        "jurat_name": signer_name,
    }
    return fields, case.case_number or case.id


@router.get("")
def get_library_templates(
    _user_id: str = Depends(get_current_user_id),
):
    return list_library_templates()


@router.get("/motions")
def get_motion_drawer_catalog(
    _user_id: str = Depends(get_current_user_id),
):
    return {"motions": TEXAS_DRAWER_MOTIONS}


@router.post("/motion/{motion_id}/open-blank-acrobat")
def open_blank_motion_in_acrobat(
    motion_id: str,
    request: Request,
    _user_id: str = Depends(get_current_user_id),
):
    spec = get_motion_spec(motion_id)
    if not spec:
        raise HTTPException(status_code=404, detail=f"Motion '{motion_id}' not found.")

    blank_path = generate_blank_motion_pdf(motion_id)
    client_host = (request.client.host if request.client else "") or ""
    is_local = client_host in {"127.0.0.1", "::1", "localhost", "testclient"}
    download_url = f"/api/library-templates/motion/{motion_id}/download-blank"

    if not is_local or "pytest" in sys.modules:
        return {
            "opened": False,
            "launcher": "download_only",
            "launcher_label": "Download Blank PDF for Adobe Acrobat",
            "file_path": str(blank_path.resolve()),
            "download_url": download_url,
            "motion_id": motion_id,
            "filename": spec["filename"],
            "prefilled": False,
        }

    result = launch_pdf_in_acrobat(blank_path)
    result["download_url"] = download_url
    result["motion_id"] = motion_id
    result["filename"] = spec["filename"]
    result["prefilled"] = False
    return result


@router.get("/motion/{motion_id}/download-blank")
def download_blank_motion_pdf(
    motion_id: str,
    inline: bool = False,
    _user_id: str = Depends(get_current_user_id),
):
    spec = get_motion_spec(motion_id)
    if not spec:
        raise HTTPException(status_code=404, detail=f"Motion '{motion_id}' not found.")

    blank_path = generate_blank_motion_pdf(motion_id)
    disp = "inline" if inline else "attachment"
    return FileResponse(
        path=str(blank_path),
        media_type="application/pdf",
        headers={"Content-Disposition": f'{disp}; filename="{spec["filename"]}"'},
    )


@router.post("/upload")
async def upload_library_template(
    file: UploadFile = File(...),
    title: str = Form(""),
    category: str = Form("uploaded"),
    rule_citation: str = Form(""),
    description: str = Form(""),
    _user_id: str = Depends(get_current_user_id),
):
    raw = await file.read()
    try:
        rec = save_uploaded_template(
            filename=file.filename or "template.pdf",
            raw=raw,
            title=title,
            category=category,
            rule_citation=rule_citation,
            description=description,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"template": rec}


@router.delete("/{template_id}")
def remove_library_template(
    template_id: str,
    _user_id: str = Depends(get_current_user_id),
):
    try:
        removed = delete_uploaded_template(template_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not removed:
        raise HTTPException(status_code=404, detail="Template not found.")
    return {"deleted": True, "id": template_id}


@router.get("/{template_id}/download")
def download_library_template(
    template_id: str,
    case_id: str | None = None,
    prefill: bool = False,
    inline: bool = False,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
):
    rec = get_template_record(template_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Template not found.")

    if prefill and case_id:
        fields, tag = _extract_case_caption_fields(db, user_id, case_id)
        pdf_path = build_working_pdf_copy(rec, fields, tag)
        dl_name = pdf_path.name
    else:
        pdf_path = get_template_file_path(rec)
        dl_name = rec["filename"]

    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="Template PDF file not found on disk.")

    disp = "inline" if inline else "attachment"
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        headers={"Content-Disposition": f'{disp}; filename="{dl_name}"'},
    )


@router.post("/{template_id}/open-acrobat")
def open_library_template_in_acrobat(
    template_id: str,
    payload: OpenAcrobatRequest,
    request: Request,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
):
    rec = get_template_record(template_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Template not found.")

    fields, tag = (
        _extract_case_caption_fields(db, user_id, payload.case_id)
        if payload.prefill_from_case and payload.case_id
        else (None, "blank")
    )
    working_path = build_working_pdf_copy(rec, fields, tag)

    client_host = (request.client.host if request.client else "") or ""
    is_local = client_host in {"127.0.0.1", "::1", "localhost", "testclient"}
    download_url = f"/api/library-templates/{template_id}/download"
    if payload.prefill_from_case and payload.case_id:
        download_url += f"?case_id={payload.case_id}&prefill=true"

    if not is_local or "pytest" in sys.modules:
        return {
            "opened": False,
            "launcher": "download_only",
            "launcher_label": "Download PDF to open in Adobe Acrobat",
            "file_path": str(working_path.resolve()),
            "download_url": download_url,
            "prefilled": bool(fields),
        }

    result = launch_pdf_in_acrobat(working_path)
    result["download_url"] = download_url
    result["prefilled"] = bool(fields)
    return result
