from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.models import CaseEvidence, CaseNote, Investigation, PoliceCase, User
from app.services.audit import log_audit
from app.services.pdf_generator import generate_police_case_pdf

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

router = APIRouter(prefix="/api/cases", tags=["Police Case Management"])


class PoliceCaseCreate(BaseModel):
    fir_reference: Optional[str] = Field(default=None, max_length=120)
    investigator_name: str = Field(min_length=2, max_length=150)
    investigator_badge_id: Optional[str] = Field(default=None, max_length=80)
    organization: Optional[str] = Field(default=None, max_length=200)
    purpose: str = Field(min_length=3, max_length=300)
    linked_investigation_ids: List[str] = Field(default_factory=list)


class PoliceCaseUpdate(BaseModel):
    fir_reference: Optional[str] = Field(default=None, max_length=120)
    status: Optional[str] = Field(default=None, max_length=40)
    purpose: Optional[str] = Field(default=None, max_length=300)


class CaseNoteCreate(BaseModel):
    source: str = Field(default="Investigator Note", max_length=150)
    content: str = Field(min_length=2, max_length=2000)


def _serialize_case(db: Session, c: PoliceCase) -> dict:
    notes = db.query(CaseNote).filter(CaseNote.case_id == c.id).order_by(CaseNote.created_at.asc()).all()
    ev = db.query(CaseEvidence).filter(CaseEvidence.case_id == c.id).order_by(CaseEvidence.created_at.asc()).all()
    return {
        "id": c.id,
        "case_reference": c.case_reference,
        "fir_reference": c.fir_reference,
        "investigator_name": c.investigator_name,
        "investigator_badge_id": c.investigator_badge_id,
        "organization": c.organization,
        "purpose": c.purpose,
        "status": c.status,
        "linked_investigation_ids": c.linked_investigation_ids or [],
        "created_at": c.created_at,
        "updated_at": c.updated_at,
        "notes": [
            {
                "id": n.id,
                "author_name": n.author_name,
                "source": n.source,
                "content": n.content,
                "created_at": n.created_at,
            }
            for n in notes
        ],
        "evidence": [
            {
                "id": e.id,
                "title": e.title,
                "file_name": e.file_name,
                "file_size_bytes": e.file_size_bytes,
                "sha256_hash": e.sha256_hash,
                "source_attribution": e.source_attribution,
                "evidence_type": e.evidence_type,
                "verified_at": e.verified_at,
                "created_at": e.created_at,
            }
            for e in ev
        ],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_case(
    payload: PoliceCaseCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.linked_investigation_ids:
        owned_count = (
            db.query(Investigation)
            .filter(
                Investigation.user_id == user.id,
                Investigation.id.in_(payload.linked_investigation_ids),
            )
            .count()
        )
        if owned_count != len(set(payload.linked_investigation_ids)):
            raise HTTPException(
                status_code=400,
                detail="One or more linked investigation IDs are invalid or not owned by your account.",
            )

    c = PoliceCase(
        user_id=user.id,
        case_reference=f"CASE-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}",
        fir_reference=payload.fir_reference,
        investigator_name=payload.investigator_name.strip(),
        investigator_badge_id=payload.investigator_badge_id,
        organization=payload.organization or user.organization,
        purpose=payload.purpose.strip(),
        linked_investigation_ids=payload.linked_investigation_ids,
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    log_audit(db, "POLICE_CASE_CREATE", "police_case", user_id=user.id, resource_id=c.id, request=request)
    return _serialize_case(db, c)


@router.get("")
def list_cases(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cases = db.query(PoliceCase).filter(PoliceCase.user_id == user.id).order_by(PoliceCase.created_at.desc()).all()
    return [_serialize_case(db, c) for c in cases]


@router.get("/{case_id}")
def get_case(case_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.query(PoliceCase).filter(PoliceCase.id == case_id, PoliceCase.user_id == user.id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Case not found.")
    return _serialize_case(db, c)


@router.patch("/{case_id}")
def update_case(
    case_id: str,
    payload: PoliceCaseUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = db.query(PoliceCase).filter(PoliceCase.id == case_id, PoliceCase.user_id == user.id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Case not found.")
    if payload.fir_reference is not None:
        c.fir_reference = payload.fir_reference
    if payload.status is not None:
        c.status = payload.status.strip().upper()
    if payload.purpose is not None:
        c.purpose = payload.purpose.strip()
    db.commit()
    db.refresh(c)
    return _serialize_case(db, c)


@router.post("/{case_id}/notes")
def add_note(
    case_id: str,
    payload: CaseNoteCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = db.query(PoliceCase).filter(PoliceCase.id == case_id, PoliceCase.user_id == user.id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Case not found.")
    note = CaseNote(
        case_id=c.id,
        author_name=user.full_name,
        source=payload.source.strip(),
        content=payload.content.strip(),
    )
    db.add(note)
    db.commit()
    log_audit(db, "POLICE_CASE_NOTE", "police_case", user_id=user.id, resource_id=c.id, request=request)
    return _serialize_case(db, c)


@router.post("/{case_id}/evidence")
async def add_evidence(
    case_id: str,
    request: Request,
    title: str = Form(...),
    source_attribution: str = Form(...),
    evidence_type: str = Form("DOCUMENT"),
    description: str = Form(""),
    file: Optional[UploadFile] = File(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = db.query(PoliceCase).filter(PoliceCase.id == case_id, PoliceCase.user_id == user.id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Case not found.")

    ev_dir = get_settings().report_dir_path / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    saved_path: Optional[str] = None

    if file is not None:
        raw = await file.read()
        if len(raw) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Uploaded file exceeds 10 MB limit.")
        sha256 = hashlib.sha256(raw).hexdigest()
        safe_name = f"{secrets.token_hex(4)}_{Path(file.filename or 'evidence.bin').name}"
        target = ev_dir / safe_name
        target.write_bytes(raw)
        saved_path = str(target)
        file_name = file.filename or safe_name
        size_bytes = len(raw)
    else:
        raw = f"{title}|{source_attribution}|{description}".encode("utf-8")
        sha256 = hashlib.sha256(raw).hexdigest()
        file_name = None
        size_bytes = len(raw)

    ev = CaseEvidence(
        case_id=c.id,
        title=title.strip(),
        file_name=file_name,
        file_path=saved_path,
        file_size_bytes=size_bytes,
        sha256_hash=sha256,
        source_attribution=source_attribution.strip(),
        evidence_type=evidence_type.strip().upper(),
        verified_at=datetime.now(timezone.utc),
    )
    db.add(ev)
    db.commit()
    log_audit(db, "POLICE_CASE_EVIDENCE_ADD", "police_case", user_id=user.id, resource_id=c.id, request=request, details={"sha256": sha256})
    return _serialize_case(db, c)


@router.get("/{case_id}/evidence/{evidence_id}/verify")
def verify_evidence_integrity(
    case_id: str,
    evidence_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = db.query(PoliceCase).filter(PoliceCase.id == case_id, PoliceCase.user_id == user.id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Case not found.")
    ev = db.query(CaseEvidence).filter(CaseEvidence.id == evidence_id, CaseEvidence.case_id == c.id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Evidence item not found.")

    if ev.file_path and Path(ev.file_path).is_file():
        current_hash = hashlib.sha256(Path(ev.file_path).read_bytes()).hexdigest()
        intact = current_hash == ev.sha256_hash
        if intact:
            ev.verified_at = datetime.now(timezone.utc)
            db.commit()
        return {
            "evidence_id": ev.id,
            "integrity_status": "INTACT" if intact else "TAMPERED_OR_MODIFIED",
            "expected_sha256": ev.sha256_hash,
            "current_sha256": current_hash,
            "verified_at": datetime.now(timezone.utc).isoformat(),
        }

    return {
        "evidence_id": ev.id,
        "integrity_status": "HASH_RECORDED_NO_BINARY_FILE",
        "expected_sha256": ev.sha256_hash,
        "current_sha256": ev.sha256_hash,
        "verified_at": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/{case_id}/pdf")
def export_case_pdf(case_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.query(PoliceCase).filter(PoliceCase.id == case_id, PoliceCase.user_id == user.id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Case not found.")
    notes = db.query(CaseNote).filter(CaseNote.case_id == c.id).order_by(CaseNote.created_at.asc()).all()
    ev = db.query(CaseEvidence).filter(CaseEvidence.case_id == c.id).order_by(CaseEvidence.created_at.asc()).all()
    pdf_bytes = generate_police_case_pdf(c, notes, ev)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="ISTARON_{c.case_reference}.pdf"'},
    )


@router.delete("/{case_id}")
def delete_case(case_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.query(PoliceCase).filter(PoliceCase.id == case_id, PoliceCase.user_id == user.id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Case not found.")
    for ev in db.query(CaseEvidence).filter(CaseEvidence.case_id == c.id).all():
        if ev.file_path:
            Path(ev.file_path).unlink(missing_ok=True)
    db.delete(c)
    db.commit()
    return {"message": "Case and attached evidence permanently deleted."}
