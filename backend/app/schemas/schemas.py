from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator

ALLOWED_MODULES = {"phone", "imei", "email", "domain", "ip", "social", "vehicle", "upi"}


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=150)
    organization: Optional[str] = Field(default=None, max_length=200)
    consent_accepted: bool = True


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class EmailVerifyRequest(BaseModel):
    token: str


class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    organization: Optional[str] = Field(default=None, max_length=200)
    retention_days: Optional[int] = Field(default=None, ge=1, le=365)


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    organization: Optional[str]
    role: str
    is_verified: bool
    retention_days: int
    consent_accepted_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class AuthResponse(BaseModel):
    access_token: str
    csrf_token: str
    token_type: str = "bearer"
    user: UserResponse
    verification_token_preview: Optional[str] = None


class InvestigationCreateRequest(BaseModel):
    category: str = Field(
        pattern="^(phone|imei|email|username|ip|domain|vehicle|upi|multi)$"
    )
    identifier: str = Field(min_length=2, max_length=512)
    country: Optional[str] = Field(default=None, max_length=10)
    purpose: str = Field(default="Authorized OSINT Investigation", min_length=3, max_length=255)
    authorization_confirmed: bool = True
    modules: Optional[List[str]] = None
    ifsc_code: Optional[str] = Field(default=None, max_length=20)
    secondary_identifiers: Optional[Dict[str, str]] = None

    @field_validator("modules")
    @classmethod
    def validate_modules(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return v
        invalid = [m for m in v if m not in ALLOWED_MODULES]
        if invalid:
            raise ValueError(f"Unsupported module(s): {', '.join(invalid)}")
        return v


class ProviderConfigUpsert(BaseModel):
    provider_key: str = Field(min_length=2, max_length=64)
    endpoint_url: Optional[str] = Field(default=None, max_length=512)
    api_key: Optional[str] = Field(default=None, max_length=512)
    is_enabled: bool = True


class ProviderConfigResponse(BaseModel):
    provider_key: str
    provider_name: str
    category: str
    endpoint_url: str
    has_api_key: bool
    masked_api_key: str
    is_enabled: bool
    connection_status: str
    rate_limit_info: Optional[str]
    documentation_url: Optional[str]
    response_schema: Dict[str, Any]
    last_success_at: Optional[datetime]
    last_failure_at: Optional[datetime]
    last_error: Optional[str]
