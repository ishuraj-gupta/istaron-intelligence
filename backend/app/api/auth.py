from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    generate_csrf_token,
    get_current_user,
    hash_password,
    needs_rehash,
    verify_password,
)
from pathlib import Path

from app.models import CaseEvidence, PoliceCase, ReportFile, User
from app.schemas import (
    AuthResponse,
    EmailVerifyRequest,
    LoginRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    RegisterRequest,
    UserProfileUpdate,
    UserResponse,
)
from app.services.audit import log_audit
from app.services.providers import ensure_user_providers

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    if not payload.consent_accepted:
        raise HTTPException(status_code=400, detail="Authorized-use consent must be accepted.")
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    verif_token = secrets.token_urlsafe(24)
    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        organization=payload.organization.strip() if payload.organization else None,
        password_hash=hash_password(payload.password),
        verification_token=verif_token,
        consent_accepted_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    ensure_user_providers(db, user.id)

    token = create_access_token(user.id, user.email)
    csrf = generate_csrf_token(token)
    response.set_cookie(
        key="istaron_session",
        value=token,
        httponly=True,
        secure=get_settings().HTTPS_ONLY,
        samesite="lax",
        max_age=7200,
    )
    log_audit(db, "USER_REGISTER", "user", user_id=user.id, resource_id=user.id, request=request)
    settings = get_settings()
    is_prod = settings.APP_ENV.lower() == "production"
    return AuthResponse(
        access_token=token,
        csrf_token=csrf,
        user=UserResponse.model_validate(user),
        verification_token_preview=None if is_prod else verif_token,
    )


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        log_audit(db, "LOGIN_FAILED", "user", request=request, details={"email": email})
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled.")

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)
        db.commit()

    ensure_user_providers(db, user.id)
    token = create_access_token(user.id, user.email)
    csrf = generate_csrf_token(token)
    response.set_cookie(
        key="istaron_session",
        value=token,
        httponly=True,
        secure=get_settings().HTTPS_ONLY,
        samesite="lax",
        max_age=7200,
    )
    log_audit(db, "USER_LOGIN", "user", user_id=user.id, resource_id=user.id, request=request)
    return AuthResponse(access_token=token, csrf_token=csrf, user=UserResponse.model_validate(user))


@router.post("/logout")
def logout(request: Request, response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    response.delete_cookie("istaron_session")
    log_audit(db, "USER_LOGOUT", "user", user_id=user.id, resource_id=user.id, request=request)
    return {"message": "Signed out securely."}


@router.post("/verify-email")
def verify_email(payload: EmailVerifyRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.verification_token == payload.token).first()
    if not user:
        raise HTTPException(status_code=400, detail="Invalid verification token.")
    user.is_verified = True
    user.verification_token = None
    db.commit()
    return {"message": "Email verified successfully."}


@router.post("/password-reset/request")
def request_password_reset(payload: PasswordResetRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if not user:
        return {"message": "If an account exists, a reset token has been generated."}
    token = secrets.token_urlsafe(24)
    user.reset_token = token
    user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=30)
    db.commit()
    if get_settings().APP_ENV.lower() == "production":
        return {"message": "If an account exists, a reset link or token has been issued."}
    return {
        "message": "Password reset token generated.",
        "reset_token_preview": token,
    }


@router.post("/password-reset/confirm")
def confirm_password_reset(payload: PasswordResetConfirm, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.reset_token == payload.token).first()
    if not user or not user.reset_token_expires_at:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token.")
    exp = user.reset_token_expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Reset token has expired.")
    user.password_hash = hash_password(payload.new_password)
    user.reset_token = None
    user.reset_token_expires_at = None
    db.commit()
    return {"message": "Password updated successfully."}


@router.get("/me", response_model=UserResponse)
def get_me(user: User = Depends(get_current_user)):
    return UserResponse.model_validate(user)


@router.patch("/me", response_model=UserResponse)
def update_me(
    payload: UserProfileUpdate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.organization is not None:
        user.organization = payload.organization.strip()
    if payload.retention_days is not None:
        user.retention_days = payload.retention_days
    db.commit()
    db.refresh(user)
    log_audit(db, "USER_PROFILE_UPDATE", "user", user_id=user.id, resource_id=user.id, request=request)
    return UserResponse.model_validate(user)


@router.delete("/me")
def delete_account(
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Clean up on-disk PDF reports and uploaded case evidence files before deleting user
    for rf in db.query(ReportFile).filter(ReportFile.user_id == user.id).all():
        Path(rf.file_path).unlink(missing_ok=True)
    case_ids = [c.id for c in db.query(PoliceCase).filter(PoliceCase.user_id == user.id).all()]
    if case_ids:
        for ev in db.query(CaseEvidence).filter(CaseEvidence.case_id.in_(case_ids)).all():
            if ev.file_path:
                Path(ev.file_path).unlink(missing_ok=True)

    log_audit(db, "USER_ACCOUNT_DELETE", "user", user_id=user.id, resource_id=user.id, request=request)
    db.delete(user)
    db.commit()
    response.delete_cookie("istaron_session")
    return {"message": "Account and associated investigations permanently deleted."}
