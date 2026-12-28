from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import encrypt_secret, get_current_user
from app.models import ProviderConfiguration, User
from app.schemas import ProviderConfigUpsert
from app.services.audit import log_audit
from app.services.providers import (
    PROVIDER_CATALOG,
    ensure_user_providers,
    serialize_provider,
    test_provider_connection,
    validate_provider_endpoint_url,
)

router = APIRouter(prefix="/api/providers", tags=["Provider Integrations"])


@router.get("")
def list_providers(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    configs = ensure_user_providers(db, user.id)
    return [serialize_provider(c) for c in configs]


@router.get("/health")
def get_provider_health(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    configs = ensure_user_providers(db, user.id)
    items = [serialize_provider(c) for c in configs]
    summary = {
        "total": len(items),
        "connected": sum(1 for i in items if i["connection_status"] == "CONNECTED"),
        "degraded": sum(1 for i in items if i["connection_status"] == "DEGRADED"),
        "not_configured": sum(1 for i in items if i["connection_status"] == "NOT CONFIGURED"),
        "auth_failed": sum(1 for i in items if i["connection_status"] == "AUTHENTICATION FAILED"),
        "rate_limited": sum(1 for i in items if i["connection_status"] == "RATE LIMITED"),
        "unavailable": sum(1 for i in items if i["connection_status"] in ("UNAVAILABLE", "ERROR")),
    }
    return {"summary": summary, "providers": items}


@router.post("/health/check-all")
async def check_all_providers_health(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    configs = ensure_user_providers(db, user.id)
    results = []
    for cfg in configs:
        res = await test_provider_connection(db, cfg)
        results.append(res)
    log_audit(db, "PROVIDER_HEALTH_CHECK_ALL", "provider", user_id=user.id, request=request)
    items = [serialize_provider(c) for c in configs]
    return {"results": results, "providers": items}


@router.put("")
def update_provider(
    payload: ProviderConfigUpsert,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_user_providers(db, user.id)
    cfg = (
        db.query(ProviderConfiguration)
        .filter(
            ProviderConfiguration.user_id == user.id,
            ProviderConfiguration.provider_key == payload.provider_key,
        )
        .first()
    )
    if not cfg:
        raise HTTPException(status_code=404, detail="Provider configuration not found.")

    if payload.endpoint_url is not None and payload.endpoint_url.strip():
        candidate = payload.endpoint_url.strip()
        try:
            validate_provider_endpoint_url(candidate)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        cfg.endpoint_url = candidate
    if payload.api_key is not None:
        cleaned_key = payload.api_key.strip()
        cfg.encrypted_api_key = encrypt_secret(cleaned_key) if cleaned_key else None
        # Only mark CONNECTED after an explicit successful test
        cfg.connection_status = "UNAVAILABLE" if cleaned_key else "NOT CONFIGURED"
        cfg.last_error_category = None if cleaned_key else "NOT_CONFIGURED"
    cfg.is_enabled = payload.is_enabled
    db.commit()
    db.refresh(cfg)

    log_audit(
        db,
        "PROVIDER_CONFIG_UPDATE",
        "provider",
        user_id=user.id,
        resource_id=cfg.provider_key,
        request=request,
        details={"is_enabled": cfg.is_enabled},
    )
    return serialize_provider(cfg)


@router.post("/{provider_key}/test")
async def test_provider(
    provider_key: str,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_user_providers(db, user.id)
    cfg = (
        db.query(ProviderConfiguration)
        .filter(
            ProviderConfiguration.user_id == user.id,
            ProviderConfiguration.provider_key == provider_key,
        )
        .first()
    )
    if not cfg:
        raise HTTPException(status_code=404, detail="Provider not found.")
    result = await test_provider_connection(db, cfg)
    log_audit(db, "PROVIDER_TEST", "provider", user_id=user.id, resource_id=provider_key, request=request, details=result)
    return result
