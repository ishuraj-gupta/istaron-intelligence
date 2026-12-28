from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import encrypt_secret, get_current_user
from app.models import ProviderConfiguration, User
from app.schemas import ProviderConfigUpsert
from app.services.audit import log_audit
from app.services.providers import (
    ensure_user_providers,
    serialize_provider,
    test_provider_connection,
)

router = APIRouter(prefix="/api/providers", tags=["Provider Integrations"])


@router.get("")
def list_providers(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    configs = ensure_user_providers(db, user.id)
    return [serialize_provider(c) for c in configs]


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
        cfg.endpoint_url = payload.endpoint_url.strip()
    if payload.api_key is not None:
        cleaned_key = payload.api_key.strip()
        cfg.encrypted_api_key = encrypt_secret(cleaned_key) if cleaned_key else None
        # Only mark CONNECTED after an explicit successful test
        cfg.connection_status = "UNAVAILABLE" if cleaned_key else "NOT CONFIGURED"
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
