from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import Request
from sqlalchemy.orm import Session

from app.core.security import get_client_ip
from app.models import AuditLog


def log_audit(
    db: Session,
    action: str,
    resource_type: str,
    user_id: Optional[str] = None,
    resource_id: Optional[str] = None,
    request: Optional[Request] = None,
    details: Optional[Dict[str, Any]] = None,
) -> AuditLog:
    ip_addr = get_client_ip(request) if request else None
    ua = request.headers.get("user-agent", "")[:255] if request else None
    entry = AuditLog(
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_address=ip_addr,
        user_agent=ua,
        details=details or {},
    )
    db.add(entry)
    db.commit()
    return entry
