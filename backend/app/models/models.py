from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    organization: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    role: Mapped[str] = mapped_column(String(50), default="investigator", nullable=False)
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verification_token: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    reset_token: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    reset_token_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    consent_accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    retention_days: Mapped[int] = mapped_column(Integer, default=90, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    investigations: Mapped[List["Investigation"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    provider_configs: Mapped[List["ProviderConfiguration"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    audit_logs: Mapped[List["AuditLog"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    ceir_cases: Mapped[List["CEIRCase"]] = relationship(
        cascade="all, delete-orphan"
    )
    police_cases: Mapped[List["PoliceCase"]] = relationship(
        cascade="all, delete-orphan"
    )


class Investigation(Base):
    __tablename__ = "investigations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    report_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    identifier: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    normalized_identifier: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    purpose: Mapped[str] = mapped_column(String(255), default="Authorized OSINT Investigation", nullable=False)
    authorization_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    current_stage: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    stage_label: Mapped[str] = mapped_column(String(100), default="Queued", nullable=False)
    modules_executed: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    module_statuses: Mapped[Dict[str, str]] = mapped_column(JSON, default=dict, nullable=False)
    summary: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    confidence_label: Mapped[str] = mapped_column(String(32), default="UNAVAILABLE", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship(back_populates="investigations")
    phone_records: Mapped[List["PhoneRecord"]] = relationship(back_populates="investigation", cascade="all, delete-orphan")
    imei_records: Mapped[List["IMEIRecord"]] = relationship(back_populates="investigation", cascade="all, delete-orphan")
    email_records: Mapped[List["EmailRecord"]] = relationship(back_populates="investigation", cascade="all, delete-orphan")
    domain_records: Mapped[List["DomainRecord"]] = relationship(back_populates="investigation", cascade="all, delete-orphan")
    ip_records: Mapped[List["IPRecord"]] = relationship(back_populates="investigation", cascade="all, delete-orphan")
    social_records: Mapped[List["SocialRecord"]] = relationship(back_populates="investigation", cascade="all, delete-orphan")
    vehicle_records: Mapped[List["VehicleRecord"]] = relationship(back_populates="investigation", cascade="all, delete-orphan")
    upi_records: Mapped[List["UPIRecord"]] = relationship(back_populates="investigation", cascade="all, delete-orphan")
    provider_results: Mapped[List["ProviderResult"]] = relationship(back_populates="investigation", cascade="all, delete-orphan")
    correlation_results: Mapped[List["CorrelationResult"]] = relationship(back_populates="investigation", cascade="all, delete-orphan")
    report_files: Mapped[List["ReportFile"]] = relationship(back_populates="investigation", cascade="all, delete-orphan")


class PhoneRecord(Base):
    __tablename__ = "phone_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False, index=True)
    e164_format: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    international_format: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    country_calling_code: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    country_code: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    country_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    is_valid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_possible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    number_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    timezones: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    region_description: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    carrier_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    network_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    portability_status: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    caller_id_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    caller_id_labels: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    provider_name: Mapped[str] = mapped_column(String(100), nullable=False)
    limitations: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    raw_metadata: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    investigation: Mapped["Investigation"] = relationship(back_populates="phone_records")


class TACRecord(Base):
    __tablename__ = "tac_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    tac: Mapped[str] = mapped_column(String(8), unique=True, nullable=False, index=True)
    manufacturer: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    brand: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    model_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    device_family: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    device_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    allocation_info: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    source: Mapped[str] = mapped_column(String(100), default="GSMA/Reference TAC", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DeviceSpecification(Base):
    __tablename__ = "device_specifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    tac: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    processor: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    ram_options: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    storage_options: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    display: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    camera: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    battery: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    charging: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    os_compatibility: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    network_bands: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sim_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    esim_support: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    model_disclaimer: Mapped[str] = mapped_column(
        String(300),
        default="Model-level specifications only; actual individual device configuration may vary.",
        nullable=False,
    )


class IMEIRecord(Base):
    __tablename__ = "imei_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False, index=True)
    imei: Mapped[str] = mapped_column(String(15), nullable=False, index=True)
    luhn_valid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    format_valid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    tac: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    serial_number: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    check_digit: Mapped[Optional[str]] = mapped_column(String(1), nullable=True)
    tac_record_id: Mapped[Optional[str]] = mapped_column(ForeignKey("tac_records.id", ondelete="SET NULL"), nullable=True)
    device_spec_id: Mapped[Optional[str]] = mapped_column(ForeignKey("device_specifications.id", ondelete="SET NULL"), nullable=True)
    blacklist_status: Mapped[str] = mapped_column(String(32), default="UNAVAILABLE", nullable=False)
    lost_status: Mapped[str] = mapped_column(String(32), default="UNAVAILABLE", nullable=False)
    stolen_status: Mapped[str] = mapped_column(String(32), default="UNAVAILABLE", nullable=False)
    blocking_status: Mapped[str] = mapped_column(String(32), default="UNAVAILABLE", nullable=False)
    status_provider: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    raw_metadata: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    investigation: Mapped["Investigation"] = relationship(back_populates="imei_records")


class EmailRecord(Base):
    __tablename__ = "email_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False, index=True)
    email_address: Mapped[str] = mapped_column(String(255), nullable=False)
    format_valid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    domain: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    mx_records: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    spf_record: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    dkim_status: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    dmarc_record: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    breach_check_status: Mapped[str] = mapped_column(String(50), default="UNAVAILABLE", nullable=False)
    breach_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    security_assessment: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    risk_classification: Mapped[str] = mapped_column(String(32), default="UNKNOWN", nullable=False)
    provider_name: Mapped[str] = mapped_column(String(100), nullable=False)
    raw_metadata: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    investigation: Mapped["Investigation"] = relationship(back_populates="email_records")


class DomainRecord(Base):
    __tablename__ = "domain_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False, index=True)
    domain: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    is_valid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    a_records: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    aaaa_records: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    mx_records: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    ns_records: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    txt_records: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    rdap_info: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    tls_info: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    ct_references: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    security_posture: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    provider_name: Mapped[str] = mapped_column(String(100), nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    investigation: Mapped["Investigation"] = relationship(back_populates="domain_records")


class IPRecord(Base):
    __tablename__ = "ip_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False, index=True)
    ip_address: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    ip_version: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_public: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    asn: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    isp: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    organization: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    estimated_country: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    estimated_region: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    estimated_city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    reverse_dns: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    reputation_status: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    geolocation_disclaimer: Mapped[str] = mapped_column(
        String(300),
        default="Estimated IP network geolocation only; does not identify physical device or person address.",
        nullable=False,
    )
    provider_name: Mapped[str] = mapped_column(String(100), nullable=False)
    raw_metadata: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    investigation: Mapped["Investigation"] = relationship(back_populates="ip_records")


class SocialRecord(Base):
    __tablename__ = "social_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False, index=True)
    platform: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    username: Mapped[str] = mapped_column(String(150), nullable=False)
    profile_url: Mapped[str] = mapped_column(String(512), nullable=False)
    existence_status: Mapped[str] = mapped_column(String(32), default="UNVERIFIED", nullable=False)
    display_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    bio_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    external_links: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    public_metadata: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    provider_name: Mapped[str] = mapped_column(String(100), nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    investigation: Mapped["Investigation"] = relationship(back_populates="social_records")


class VehicleRecord(Base):
    __tablename__ = "vehicle_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False, index=True)
    registration_or_vin: Mapped[str] = mapped_column(String(64), nullable=False)
    input_type: Mapped[str] = mapped_column(String(32), nullable=False)
    format_valid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    region_code: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    manufacturer: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    model: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    vehicle_status: Mapped[str] = mapped_column(String(32), default="UNAVAILABLE", nullable=False)
    specifications: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    provider_name: Mapped[str] = mapped_column(String(100), nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    investigation: Mapped["Investigation"] = relationship(back_populates="vehicle_records")


class UPIRecord(Base):
    __tablename__ = "upi_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False, index=True)
    upi_id: Mapped[str] = mapped_column(String(255), nullable=False)
    syntax_valid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    handle: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    psp_provider: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    bank_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    ifsc_code: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    ifsc_metadata: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    merchant_verification: Mapped[str] = mapped_column(String(255), default="UNAVAILABLE", nullable=False)
    provider_name: Mapped[str] = mapped_column(String(100), nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    investigation: Mapped["Investigation"] = relationship(back_populates="upi_records")


class ProviderResult(Base):
    __tablename__ = "provider_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False, index=True)
    module_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    provider_name: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    duplicate_of_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    has_conflict: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    latency_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    normalized_data: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    investigation: Mapped["Investigation"] = relationship(back_populates="provider_results")


class CorrelationResult(Base):
    __tablename__ = "correlation_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_value: Mapped[str] = mapped_column(String(255), nullable=False)
    classification: Mapped[str] = mapped_column(String(32), nullable=False)
    matched_fields: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    sources: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    sources_independent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    uncertainties: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    investigation: Mapped["Investigation"] = relationship(back_populates="correlation_results")


class ReportFile(Base):
    __tablename__ = "report_files"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    report_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    verification_id: Mapped[str] = mapped_column(String(64), nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    investigation: Mapped["Investigation"] = relationship(back_populates="report_files")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    details: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    user: Mapped[Optional["User"]] = relationship(back_populates="audit_logs")


class ProviderConfiguration(Base):
    __tablename__ = "provider_configurations"
    __table_args__ = (
        Index("ix_provider_user_key", "user_id", "provider_key", unique=True),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    provider_key: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    endpoint_url: Mapped[str] = mapped_column(String(512), nullable=False)
    encrypted_api_key: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    connection_status: Mapped[str] = mapped_column(String(32), default="unconfigured", nullable=False)
    rate_limit_info: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    documentation_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    response_schema: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    last_success_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_failure_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_http_status: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    last_error_category: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    last_response_time_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    last_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="provider_configs")


class CEIRCase(Base):
    __tablename__ = "ceir_cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    case_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    fir_reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    police_station: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    imei_1: Mapped[str] = mapped_column(String(15), nullable=False, index=True)
    imei_2: Mapped[Optional[str]] = mapped_column(String(15), nullable=True)
    device_brand: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    device_model: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    ceir_request_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="DRAFT", nullable=False)
    incident_date: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    official_portal_url: Mapped[str] = mapped_column(String(255), default="https://www.ceir.gov.in/", nullable=False)
    traceability_updates: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    evidence_items: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class PoliceCase(Base):
    __tablename__ = "police_cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    case_reference: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    fir_reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    investigator_name: Mapped[str] = mapped_column(String(150), nullable=False)
    investigator_badge_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    organization: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    purpose: Mapped[str] = mapped_column(String(300), nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="OPEN", nullable=False)
    linked_investigation_ids: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    notes: Mapped[List["CaseNote"]] = relationship(back_populates="case", cascade="all, delete-orphan")
    evidence: Mapped[List["CaseEvidence"]] = relationship(back_populates="case", cascade="all, delete-orphan")


class CaseNote(Base):
    __tablename__ = "case_notes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    case_id: Mapped[str] = mapped_column(ForeignKey("police_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    author_name: Mapped[str] = mapped_column(String(150), nullable=False)
    source: Mapped[str] = mapped_column(String(150), default="Investigator Note", nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    case: Mapped["PoliceCase"] = relationship(back_populates="notes")


class CaseEvidence(Base):
    __tablename__ = "case_evidence"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    case_id: Mapped[str] = mapped_column(ForeignKey("police_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    file_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    file_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    source_attribution: Mapped[str] = mapped_column(String(255), nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(64), default="DOCUMENT", nullable=False)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    case: Mapped["PoliceCase"] = relationship(back_populates="evidence")
