from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import ReportFile, User
from app.services.audit import log_audit
from app.services.pdf_generator import generate_seven_page_pdf

router = APIRouter(prefix="/api/reports", tags=["Reports"])


@router.get("")
def list_reports(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    reports = db.query(ReportFile).filter(ReportFile.user_id == user.id).order_by(ReportFile.generated_at.desc()).all()
    return [
        {
            "id": r.id,
            "investigation_id": r.investigation_id,
            "report_code": r.report_code,
            "file_name": r.file_name,
            "file_size_bytes": r.file_size_bytes,
            "sha256_checksum": r.sha256_checksum,
            "verification_id": r.verification_id,
            "page_count": r.page_count,
            "generated_at": r.generated_at,
        }
        for r in reports
    ]


@router.get("/{report_id}/download")
def download_report(
    report_id: str,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rf = db.query(ReportFile).filter(ReportFile.id == report_id, ReportFile.user_id == user.id).first()
    if not rf:
        raise HTTPException(status_code=404, detail="Report not found or access denied.")
    path = Path(rf.file_path)
    if not path.exists():
        # Auto-regenerate PDF from persisted database records (e.g. after ephemeral container restart)
        rf = generate_seven_page_pdf(db, rf.investigation_id)
        path = Path(rf.file_path)
        if not path.exists():
            raise HTTPException(status_code=404, detail="Report file missing from storage.")

    log_audit(db, "REPORT_DOWNLOAD", "report", user_id=user.id, resource_id=rf.id, request=request)
    return FileResponse(
        path=str(path),
        media_type="application/pdf",
        filename=rf.file_name,
        headers={"Content-Disposition": f'attachment; filename="{rf.file_name}"'},
    )
