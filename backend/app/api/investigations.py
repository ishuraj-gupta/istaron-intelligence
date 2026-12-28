from __future__ import annotations

import asyncio
import json
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, get_db
from app.core.security import get_current_user
from app.models import (
    AuditLog,
    CorrelationResult,
    DomainRecord,
    EmailRecord,
    IMEIRecord,
    Investigation,
    IPRecord,
    PhoneRecord,
    ProviderResult,
    ReportFile,
    SocialRecord,
    TACRecord,
    UPIRecord,
    User,
    VehicleRecord,
)
from app.schemas import InvestigationCreateRequest
from app.services.audit import log_audit
from app.services.orchestrator import CATEGORY_MODULES, STAGES, classify_identifier, execute_investigation
from app.services.pdf_generator import generate_seven_page_pdf

router = APIRouter(prefix="/api/investigations", tags=["Investigations"])


TERMINAL_STATUSES = ("completed", "failed", "no_results", "unavailable")


def _generate_report_code() -> str:
    return f"IST-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"


def _serialize_investigation_summary(inv: Investigation) -> Dict[str, Any]:
    return {
        "id": inv.id,
        "report_code": inv.report_code,
        "category": inv.category,
        "identifier": inv.identifier,
        "normalized_identifier": inv.normalized_identifier,
        "country": inv.country,
        "purpose": inv.purpose,
        "status": inv.status,
        "current_stage": inv.current_stage,
        "stage_label": inv.stage_label,
        "modules_executed": inv.modules_executed,
        "module_statuses": inv.module_statuses,
        "confidence_score": inv.confidence_score,
        "confidence_label": inv.confidence_label,
        "summary": inv.summary,
        "created_at": inv.created_at,
        "completed_at": inv.completed_at,
        "expires_at": inv.expires_at,
    }


@router.get("/dashboard/stats")
def dashboard_stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    invs = db.query(Investigation).filter(Investigation.user_id == user.id).order_by(Investigation.created_at.desc()).all()
    reports_count = db.query(ReportFile).filter(ReportFile.user_id == user.id).count()
    audits = db.query(AuditLog).filter(AuditLog.user_id == user.id).order_by(AuditLog.created_at.desc()).limit(10).all()

    by_category: Dict[str, int] = {}
    completed = 0
    for inv in invs:
        by_category[inv.category] = by_category.get(inv.category, 0) + 1
        if inv.status == "completed":
            completed += 1

    return {
        "total_investigations": len(invs),
        "completed_investigations": completed,
        "total_reports": reports_count,
        "by_category": by_category,
        "recent_investigations": [_serialize_investigation_summary(i) for i in invs[:6]],
        "recent_audit_logs": [
            {"id": a.id, "action": a.action, "resource_type": a.resource_type, "created_at": a.created_at}
            for a in audits
        ],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_investigation(
    payload: InvestigationCreateRequest,
    background_tasks: BackgroundTasks,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not payload.authorization_confirmed:
        raise HTTPException(status_code=400, detail="Authorization confirmation is required before launching an investigation.")

    if payload.modules:
        modules = payload.modules
    elif payload.category == "multi":
        if payload.secondary_identifiers and any(v and v.strip() for v in payload.secondary_identifiers.values()):
            modules = [k for k, v in payload.secondary_identifiers.items() if v and v.strip()]
        else:
            modules = classify_identifier(payload.identifier)
    else:
        modules = CATEGORY_MODULES.get(payload.category, [payload.category])
    now = datetime.now(timezone.utc)
    inv = Investigation(
        report_code=_generate_report_code(),
        user_id=user.id,
        category=payload.category,
        identifier=payload.identifier.strip(),
        country=payload.country.strip().upper() if payload.country else None,
        purpose=payload.purpose.strip(),
        authorization_confirmed=True,
        status="pending",
        current_stage=0,
        stage_label="Queued",
        modules_executed=modules,
        module_statuses={m: "pending" for m in modules},
        expires_at=now + timedelta(days=user.retention_days),
    )
    db.add(inv)
    db.commit()
    db.refresh(inv)

    log_audit(
        db,
        "INVESTIGATION_CREATE",
        "investigation",
        user_id=user.id,
        resource_id=inv.id,
        request=request,
        details={"category": inv.category, "modules": modules},
    )

    background_tasks.add_task(
        execute_investigation,
        inv.id,
        payload.secondary_identifiers,
        payload.ifsc_code,
    )
    return _serialize_investigation_summary(inv)


@router.get("")
def list_investigations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    invs = db.query(Investigation).filter(Investigation.user_id == user.id).order_by(Investigation.created_at.desc()).all()
    return [_serialize_investigation_summary(i) for i in invs]


@router.get("/{investigation_id}")
def get_investigation_detail(
    investigation_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inv = (
        db.query(Investigation)
        .filter(Investigation.id == investigation_id, Investigation.user_id == user.id)
        .first()
    )
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found.")

    phone_recs = db.query(PhoneRecord).filter(PhoneRecord.investigation_id == inv.id).all()
    imei_recs = db.query(IMEIRecord).filter(IMEIRecord.investigation_id == inv.id).all()
    email_recs = db.query(EmailRecord).filter(EmailRecord.investigation_id == inv.id).all()
    domain_recs = db.query(DomainRecord).filter(DomainRecord.investigation_id == inv.id).all()
    ip_recs = db.query(IPRecord).filter(IPRecord.investigation_id == inv.id).all()
    social_recs = db.query(SocialRecord).filter(SocialRecord.investigation_id == inv.id).all()
    vehicle_recs = db.query(VehicleRecord).filter(VehicleRecord.investigation_id == inv.id).all()
    upi_recs = db.query(UPIRecord).filter(UPIRecord.investigation_id == inv.id).all()
    provider_results = db.query(ProviderResult).filter(ProviderResult.investigation_id == inv.id).all()
    correlations = db.query(CorrelationResult).filter(CorrelationResult.investigation_id == inv.id).all()
    reports = db.query(ReportFile).filter(ReportFile.investigation_id == inv.id).order_by(ReportFile.generated_at.desc()).all()

    tac_ids = [im.tac_record_id for im in imei_recs if im.tac_record_id]
    tac_map = (
        {t.id: t for t in db.query(TACRecord).filter(TACRecord.id.in_(tac_ids)).all()}
        if tac_ids
        else {}
    )
    imei_payload = []
    for im in imei_recs:
        tac = tac_map.get(im.tac_record_id) if im.tac_record_id else None
        imei_payload.append(
            {
                "id": im.id,
                "imei": im.imei,
                "luhn_valid": im.luhn_valid,
                "format_valid": im.format_valid,
                "tac": im.tac,
                "serial_number": im.serial_number,
                "check_digit": im.check_digit,
                "blacklist_status": im.blacklist_status,
                "lost_status": im.lost_status,
                "stolen_status": im.stolen_status,
                "blocking_status": im.blocking_status,
                "status_provider": im.status_provider,
                "tac_info": {
                    "manufacturer": tac.manufacturer,
                    "brand": tac.brand,
                    "model_name": tac.model_name,
                    "device_family": tac.device_family,
                    "device_type": tac.device_type,
                } if tac else im.raw_metadata.get("tac_info"),
                "device_specifications": im.raw_metadata.get("specs"),
            }
        )

    return {
        **_serialize_investigation_summary(inv),
        "stages": [{"stage": num, "label": lbl} for num, lbl in STAGES],
        "records": {
            "phone": [
                {
                    "id": p.id,
                    "e164_format": p.e164_format,
                    "international_format": p.international_format,
                    "country_calling_code": p.country_calling_code,
                    "country_code": p.country_code,
                    "country_name": p.country_name,
                    "is_valid": p.is_valid,
                    "is_possible": p.is_possible,
                    "number_type": p.number_type,
                    "timezones": p.timezones,
                    "region_description": p.region_description,
                    "carrier_name": p.carrier_name,
                    "network_type": p.network_type,
                    "portability_status": p.portability_status,
                    "caller_id_name": p.caller_id_name,
                    "provider_name": p.provider_name,
                    "limitations": p.limitations,
                    "retrieved_at": p.retrieved_at,
                }
                for p in phone_recs
            ],
            "imei": imei_payload,
            "email": [
                {
                    "id": e.id,
                    "email_address": e.email_address,
                    "format_valid": e.format_valid,
                    "domain": e.domain,
                    "mx_records": e.mx_records,
                    "spf_record": e.spf_record,
                    "dkim_status": e.dkim_status,
                    "dmarc_record": e.dmarc_record,
                    "breach_check_status": e.breach_check_status,
                    "breach_count": e.breach_count,
                    "security_assessment": e.security_assessment,
                    "risk_classification": e.risk_classification,
                    "provider_name": e.provider_name,
                    "retrieved_at": e.retrieved_at,
                }
                for e in email_recs
            ],
            "domain": [
                {
                    "id": d.id,
                    "domain": d.domain,
                    "is_valid": d.is_valid,
                    "a_records": d.a_records,
                    "aaaa_records": d.aaaa_records,
                    "mx_records": d.mx_records,
                    "ns_records": d.ns_records,
                    "txt_records": d.txt_records,
                    "rdap_info": d.rdap_info,
                    "tls_info": d.tls_info,
                    "ct_references": d.ct_references,
                    "security_posture": d.security_posture,
                    "provider_name": d.provider_name,
                    "retrieved_at": d.retrieved_at,
                }
                for d in domain_recs
            ],
            "ip": [
                {
                    "id": ip.id,
                    "ip_address": ip.ip_address,
                    "ip_version": ip.ip_version,
                    "is_public": ip.is_public,
                    "asn": ip.asn,
                    "isp": ip.isp,
                    "organization": ip.organization,
                    "estimated_country": ip.estimated_country,
                    "estimated_region": ip.estimated_region,
                    "estimated_city": ip.estimated_city,
                    "reverse_dns": ip.reverse_dns,
                    "reputation_status": ip.reputation_status,
                    "geolocation_disclaimer": ip.geolocation_disclaimer,
                    "provider_name": ip.provider_name,
                    "retrieved_at": ip.retrieved_at,
                }
                for ip in ip_recs
            ],
            "social": [
                {
                    "id": s.id,
                    "platform": s.platform,
                    "username": s.username,
                    "profile_url": s.profile_url,
                    "existence_status": s.existence_status,
                    "display_name": s.display_name,
                    "bio_summary": s.bio_summary,
                    "external_links": s.external_links,
                    "public_metadata": s.public_metadata,
                    "provider_name": s.provider_name,
                    "retrieved_at": s.retrieved_at,
                }
                for s in social_recs
            ],
            "vehicle": [
                {
                    "id": v.id,
                    "registration_or_vin": v.registration_or_vin,
                    "input_type": v.input_type,
                    "format_valid": v.format_valid,
                    "region_code": v.region_code,
                    "manufacturer": v.manufacturer,
                    "model": v.model,
                    "vehicle_status": v.vehicle_status,
                    "specifications": v.specifications,
                    "provider_name": v.provider_name,
                    "retrieved_at": v.retrieved_at,
                }
                for v in vehicle_recs
            ],
            "upi": [
                {
                    "id": u.id,
                    "upi_id": u.upi_id,
                    "syntax_valid": u.syntax_valid,
                    "handle": u.handle,
                    "psp_provider": u.psp_provider,
                    "bank_name": u.bank_name,
                    "ifsc_code": u.ifsc_code,
                    "ifsc_metadata": u.ifsc_metadata,
                    "merchant_verification": u.merchant_verification,
                    "provider_name": u.provider_name,
                    "retrieved_at": u.retrieved_at,
                }
                for u in upi_recs
            ],
        },
        "provider_results": [
            {
                "id": pr.id,
                "module_name": pr.module_name,
                "provider_name": pr.provider_name,
                "status": pr.status,
                "is_duplicate": pr.is_duplicate,
                "has_conflict": pr.has_conflict,
                "confidence": pr.confidence,
                "latency_ms": pr.latency_ms,
                "error_message": pr.error_message,
                "normalized_data": pr.normalized_data,
                "retrieved_at": pr.retrieved_at,
            }
            for pr in provider_results
        ],
        "correlations": [
            {
                "id": c.id,
                "entity_type": c.entity_type,
                "entity_value": c.entity_value,
                "classification": c.classification,
                "matched_fields": c.matched_fields,
                "sources": c.sources,
                "sources_independent": c.sources_independent,
                "rationale": c.rationale,
                "uncertainties": c.uncertainties,
                "confidence_score": c.confidence_score,
            }
            for c in correlations
        ],
        "reports": [
            {
                "id": r.id,
                "report_code": r.report_code,
                "file_name": r.file_name,
                "file_size_bytes": r.file_size_bytes,
                "sha256_checksum": r.sha256_checksum,
                "verification_id": r.verification_id,
                "page_count": r.page_count,
                "generated_at": r.generated_at,
            }
            for r in reports
        ],
    }


@router.get("/{investigation_id}/stream")
async def stream_investigation_progress(
    investigation_id: str,
    user: User = Depends(get_current_user),
):
    async def event_generator():
        for _ in range(120):
            db = SessionLocal()
            try:
                inv = (
                    db.query(Investigation)
                    .filter(Investigation.id == investigation_id, Investigation.user_id == user.id)
                    .first()
                )
                if not inv:
                    yield f"data: {json.dumps({'error': 'Investigation not found'})}\n\n"
                    return
                payload = {
                    "id": inv.id,
                    "status": inv.status,
                    "current_stage": inv.current_stage,
                    "stage_label": inv.stage_label,
                    "module_statuses": inv.module_statuses,
                    "confidence_score": inv.confidence_score,
                    "confidence_label": inv.confidence_label,
                }
                yield f"data: {json.dumps(payload)}\n\n"
                if inv.status in TERMINAL_STATUSES:
                    return
            finally:
                db.close()
            await asyncio.sleep(0.5)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/{investigation_id}/report")
def regenerate_report(
    investigation_id: str,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inv = (
        db.query(Investigation)
        .filter(Investigation.id == investigation_id, Investigation.user_id == user.id)
        .first()
    )
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found.")
    rf = generate_seven_page_pdf(db, inv.id)
    log_audit(db, "REPORT_GENERATE", "report", user_id=user.id, resource_id=rf.id, request=request)
    return {
        "id": rf.id,
        "report_code": rf.report_code,
        "file_name": rf.file_name,
        "page_count": rf.page_count,
        "sha256_checksum": rf.sha256_checksum,
        "verification_id": rf.verification_id,
    }


@router.delete("/{investigation_id}")
def delete_investigation(
    investigation_id: str,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inv = (
        db.query(Investigation)
        .filter(Investigation.id == investigation_id, Investigation.user_id == user.id)
        .first()
    )
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found.")

    reports = db.query(ReportFile).filter(ReportFile.investigation_id == inv.id).all()
    for r in reports:
        p = Path(r.file_path)
        if p.exists():
            p.unlink(missing_ok=True)

    log_audit(db, "INVESTIGATION_DELETE", "investigation", user_id=user.id, resource_id=inv.id, request=request)
    db.delete(inv)
    db.commit()
    return {"message": "Investigation and associated PDF reports securely deleted."}
