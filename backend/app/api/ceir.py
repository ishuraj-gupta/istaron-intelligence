from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import CEIRCase, User
from app.modules.imei_intel import luhn_validate
from app.services.audit import log_audit
from app.services.pdf_generator import generate_ceir_case_pdf

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

router = APIRouter(prefix="/api/ceir", tags=["Official Indian CEIR Workflow"])


class CEIRCaseCreate(BaseModel):
    fir_reference: Optional[str] = Field(default=None, max_length=120)
    police_station: Optional[str] = Field(default=None, max_length=200)
    imei_1: str = Field(min_length=15, max_length=15)
    imei_2: Optional[str] = Field(default=None, max_length=15)
    device_brand: Optional[str] = Field(default=None, max_length=100)
    device_model: Optional[str] = Field(default=None, max_length=150)
    ceir_request_id: Optional[str] = Field(default=None, max_length=120)
    incident_date: Optional[str] = Field(default=None, max_length=40)


class CEIRTraceabilityUpdate(BaseModel):
    source: str = Field(min_length=2, max_length=150)
    channel: str = Field(default="Official CEIR / Police Channel", max_length=120)
    status: Optional[str] = Field(default=None, max_length=40)
    note: str = Field(min_length=2, max_length=1000)


def _serialize_ceir(c: CEIRCase) -> dict:
    return {
        "id": c.id,
        "case_number": c.case_number,
        "fir_reference": c.fir_reference,
        "police_station": c.police_station,
        "imei_1": c.imei_1,
        "imei_1_luhn_valid": luhn_validate(c.imei_1),
        "imei_2": c.imei_2,
        "imei_2_luhn_valid": luhn_validate(c.imei_2) if c.imei_2 else None,
        "device_brand": c.device_brand,
        "device_model": c.device_model,
        "ceir_request_id": c.ceir_request_id,
        "status": c.status,
        "incident_date": c.incident_date,
        "official_portal_url": c.official_portal_url,
        "traceability_updates": c.traceability_updates or [],
        "evidence_items": c.evidence_items or [],
        "created_at": c.created_at,
        "updated_at": c.updated_at,
    }


@router.get("/guidance")
def get_ceir_guidance():
    return {
        "official_portals": [
            {
                "name": "CEIR — Central Equipment Identity Register (DoT, Govt. of India)",
                "url": "https://www.ceir.gov.in/",
                "purpose": "Official portal to block/unblock lost or stolen mobile devices across Indian telecom networks.",
            },
            {
                "name": "Sanchar Saathi — Department of Telecommunications Citizen Portal",
                "url": "https://www.sancharsaathi.gov.in/",
                "purpose": "Check IMEI genuineness (KYM), report lost/stolen phones, and check mobile connections in your name.",
            },
        ],
        "reporting_steps": [
            "1. File a police complaint / FIR (or e-lost report) at your local police station and retain the digital copy.",
            "2. Obtain a duplicate SIM card for the lost mobile number from your telecom operator (OTP is required on CEIR).",
            "3. Prepare the 15-digit IMEI(s) from the original purchase invoice/box and government ID proof.",
            "4. Submit the blocking request directly on https://www.ceir.gov.in/ (or via Sanchar Saathi) and save the official CEIR Request ID.",
            "5. Record the FIR reference, CEIR Request ID, and any official traceability updates here for case evidence continuity.",
        ],
        "api_integration_status": {
            "public_api_available": False,
            "scraping_allowed": False,
            "status": "OFFICIAL AUTHORIZATION REQUIRED",
            "onboarding_requirements": (
                "DoT / CEIR does not offer a public unauthenticated API. Authorized Law Enforcement Agency (LEA) access "
                "requires official onboarding through the respective State Police Nodal Officer / Cyber Crime Wing and "
                "the Department of Telecommunications (DoT). ISTARON never scrapes CEIR, bypasses OTP/CAPTCHA, or automates "
                "unauthorized police-account access."
            ),
        },
    }


@router.post("/cases", status_code=status.HTTP_201_CREATED)
def create_ceir_case(
    payload: CEIRCaseCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    imei1 = payload.imei_1.strip()
    if not imei1.isdigit() or len(imei1) != 15:
        raise HTTPException(status_code=400, detail="IMEI 1 must be exactly 15 numeric digits.")
    if payload.imei_2 and (not payload.imei_2.isdigit() or len(payload.imei_2) != 15):
        raise HTTPException(status_code=400, detail="IMEI 2 must be exactly 15 numeric digits.")

    case = CEIRCase(
        user_id=user.id,
        case_number=f"CEIR-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}",
        fir_reference=payload.fir_reference,
        police_station=payload.police_station,
        imei_1=imei1,
        imei_2=payload.imei_2,
        device_brand=payload.device_brand,
        device_model=payload.device_model,
        ceir_request_id=payload.ceir_request_id,
        status="SUBMITTED" if payload.ceir_request_id else "DRAFT",
        incident_date=payload.incident_date,
        traceability_updates=[],
        evidence_items=[],
    )
    db.add(case)
    db.commit()
    db.refresh(case)
    log_audit(db, "CEIR_CASE_CREATE", "ceir_case", user_id=user.id, resource_id=case.id, request=request)
    return _serialize_ceir(case)


@router.get("/cases")
def list_ceir_cases(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cases = db.query(CEIRCase).filter(CEIRCase.user_id == user.id).order_by(CEIRCase.created_at.desc()).all()
    return [_serialize_ceir(c) for c in cases]


@router.get("/cases/{case_id}")
def get_ceir_case(case_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    case = db.query(CEIRCase).filter(CEIRCase.id == case_id, CEIRCase.user_id == user.id).first()
    if not case:
        raise HTTPException(status_code=404, detail="CEIR case not found.")
    return _serialize_ceir(case)


@router.post("/cases/{case_id}/updates")
def add_ceir_update(
    case_id: str,
    payload: CEIRTraceabilityUpdate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    case = db.query(CEIRCase).filter(CEIRCase.id == case_id, CEIRCase.user_id == user.id).first()
    if not case:
        raise HTTPException(status_code=404, detail="CEIR case not found.")

    updates = list(case.traceability_updates or [])
    updates.append(
        {
            "id": secrets.token_hex(4),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": payload.source.strip(),
            "channel": payload.channel.strip(),
            "status": payload.status or case.status,
            "note": payload.note.strip(),
        }
    )
    case.traceability_updates = updates
    if payload.status:
        case.status = payload.status.strip().upper()
    db.commit()
    db.refresh(case)
    log_audit(db, "CEIR_TRACEABILITY_UPDATE", "ceir_case", user_id=user.id, resource_id=case.id, request=request)
    return _serialize_ceir(case)


@router.post("/cases/{case_id}/evidence")
async def add_ceir_evidence(
    case_id: str,
    request: Request,
    title: str = Form(...),
    source: str = Form("Official Filing / Invoice"),
    note: str = Form(""),
    file: Optional[UploadFile] = File(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    case = db.query(CEIRCase).filter(CEIRCase.id == case_id, CEIRCase.user_id == user.id).first()
    if not case:
        raise HTTPException(status_code=404, detail="CEIR case not found.")

    if file is not None:
        raw = await file.read()
        if len(raw) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Uploaded file exceeds 10 MB limit.")
        digest = hashlib.sha256(raw).hexdigest()
        filename = file.filename or "evidence_attachment"
        size_bytes = len(raw)
    else:
        digest = hashlib.sha256(f"{title}:{source}:{note}".encode("utf-8")).hexdigest()
        filename = f"{title}.txt"
        size_bytes = len(note.encode("utf-8"))

    items = list(case.evidence_items or [])
    items.append(
        {
            "id": secrets.token_hex(4),
            "title": title.strip(),
            "filename": filename,
            "size_bytes": size_bytes,
            "sha256": digest,
            "source": source.strip(),
            "note": note.strip(),
            "uploaded_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    case.evidence_items = items
    db.commit()
    db.refresh(case)
    log_audit(db, "CEIR_EVIDENCE_ATTACH", "ceir_case", user_id=user.id, resource_id=case.id, request=request)
    return _serialize_ceir(case)


@router.get("/cases/{case_id}/pdf")
def download_ceir_pdf(case_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    case = db.query(CEIRCase).filter(CEIRCase.id == case_id, CEIRCase.user_id == user.id).first()
    if not case:
        raise HTTPException(status_code=404, detail="CEIR case not found.")
    pdf_bytes = generate_ceir_case_pdf(case)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="ISTARON_{case.case_number}.pdf"'},
    )


@router.delete("/cases/{case_id}")
def delete_ceir_case(case_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    case = db.query(CEIRCase).filter(CEIRCase.id == case_id, CEIRCase.user_id == user.id).first()
    if not case:
        raise HTTPException(status_code=404, detail="CEIR case not found.")
    db.delete(case)
    db.commit()
    return {"message": "CEIR case record deleted."}
