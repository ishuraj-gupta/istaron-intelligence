from __future__ import annotations

import asyncio
import hashlib
import ipaddress
import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models import (
    CorrelationResult,
    DeviceSpecification,
    DomainRecord,
    EmailRecord,
    IMEIRecord,
    Investigation,
    IPRecord,
    PhoneRecord,
    ProviderResult,
    SocialRecord,
    TACRecord,
    UPIRecord,
    VehicleRecord,
)
from app.modules.base import ModuleOutput
from app.modules.domain_intel import DOMAIN_REGEX, run_domain_intelligence
from app.modules.email_intel import EMAIL_REGEX, run_email_intelligence
from app.modules.imei_intel import luhn_validate, run_imei_intelligence
from app.modules.ip_intel import run_ip_intelligence
from app.modules.phone_intel import run_phone_intelligence
from app.modules.social_intel import run_social_intelligence
from app.modules.upi_intel import IFSC_REGEX, UPI_REGEX, run_upi_intelligence
from app.modules.vehicle_intel import GENERIC_PLATE_REGEX, IN_PLATE_REGEX, VIN_REGEX, run_vehicle_intelligence
from app.services.pdf_generator import generate_seven_page_pdf
from app.services.providers import get_provider_api_key

STAGES = [
    (1, "Input validation"),
    (2, "Module initialization"),
    (3, "Provider discovery"),
    (4, "Authorized data retrieval"),
    (5, "Record normalization"),
    (6, "Duplicate analysis"),
    (7, "Relationship analysis"),
    (8, "Confidence assessment"),
    (9, "Intelligence summary"),
    (10, "Report generation"),
]

CATEGORY_MODULES: Dict[str, List[str]] = {
    "phone": ["phone"],
    "imei": ["imei"],
    "email": ["email", "domain"],
    "username": ["social"],
    "ip": ["ip"],
    "domain": ["domain"],
    "vehicle": ["vehicle"],
    "upi": ["upi"],
    "multi": ["phone", "imei", "email", "domain", "ip", "social", "vehicle", "upi"],
}


def classify_identifier(identifier: str) -> List[str]:
    """Intelligently route a single identifier only to matching OSINT module(s) instead of blind fan-out."""
    raw = identifier.strip()
    if not raw:
        return ["domain"]

    # 1. Email (before UPI because both contain '@')
    if EMAIL_REGEX.match(raw):
        return ["email", "domain"]

    # 2. UPI ID (has '@' without dot in handle)
    if UPI_REGEX.match(raw.lower()):
        return ["upi"]

    # 3. IP address
    try:
        ipaddress.ip_address(raw)
        return ["ip"]
    except ValueError:
        pass

    # 4. Standalone IFSC code
    if IFSC_REGEX.match(raw.upper()):
        return ["upi"]

    # 5. 15-digit IMEI
    digits_only = re.sub(r"\D", "", raw)
    if len(digits_only) == 15 and re.fullmatch(r"[\d\s\-]+", raw) and luhn_validate(digits_only):
        return ["imei"]
    if len(digits_only) == 15 and raw.isdigit():
        return ["imei"]

    # 6. Phone number (starts with '+' or 10-12 pure digits)
    if raw.startswith("+") and 7 <= len(digits_only) <= 15:
        return ["phone"]
    if re.fullmatch(r"[\d\s\-().]+", raw) and 10 <= len(digits_only) <= 12:
        return ["phone"]

    # 7. Domain
    cleaned_domain = raw.lower().removeprefix("https://").removeprefix("http://").split("/")[0].split(":")[0]
    if DOMAIN_REGEX.match(cleaned_domain):
        return ["domain"]

    # 8. VIN or Indian/alphanumeric registration plate
    cleaned_veh = re.sub(r"[\s\-]+", "", raw.upper())
    if len(cleaned_veh) == 17 and VIN_REGEX.match(cleaned_veh):
        return ["vehicle"]
    if IN_PLATE_REGEX.match(cleaned_veh) or (GENERIC_PLATE_REGEX.match(cleaned_veh) and any(c.isdigit() for c in cleaned_veh)):
        return ["vehicle"]

    # 9. Fallback: public social username handle
    return ["social"]


def _update_stage(db: Session, inv: Investigation, stage_num: int, status: str = "running") -> None:
    label = dict(STAGES).get(stage_num, "Processing")
    inv.current_stage = stage_num
    inv.stage_label = label
    inv.status = status
    db.commit()


def _detect_duplicates_and_conflicts(provider_results: List[ProviderResult]) -> Dict[str, int]:
    seen_hashes: Dict[str, str] = {}
    duplicates = 0
    conflicts = 0
    module_values: Dict[str, List[Dict[str, Any]]] = {}

    for pr in provider_results:
        payload_str = json.dumps(pr.normalized_data or {}, sort_keys=True)
        digest = hashlib.sha256(f"{pr.module_name}:{payload_str}".encode("utf-8")).hexdigest()
        if payload_str != "{}" and digest in seen_hashes:
            pr.is_duplicate = True
            pr.duplicate_of_id = seen_hashes[digest]
            duplicates += 1
        elif payload_str != "{}":
            seen_hashes[digest] = pr.id
        module_values.setdefault(pr.module_name, []).append(pr.normalized_data or {})

    for mod, items in module_values.items():
        if len(items) < 2:
            continue
        for key in ("carrier", "blacklist_status", "country_code"):
            vals = {str(it.get(key)).strip().lower() for it in items if it.get(key)}
            if len(vals) > 1:
                conflicts += 1
                for pr in provider_results:
                    if pr.module_name == mod:
                        pr.has_conflict = True
    return {"duplicates": duplicates, "conflicts": conflicts}


async def execute_investigation(
    investigation_id: str,
    secondary_identifiers: Optional[Dict[str, str]] = None,
    ifsc_code: Optional[str] = None,
) -> None:
    db = SessionLocal()
    try:
        inv = db.query(Investigation).filter(Investigation.id == investigation_id).first()
        if not inv:
            return

        # Stage 1: Input validation & smart module routing
        _update_stage(db, inv, 1, "running")
        if inv.category == "multi":
            if secondary_identifiers and any(v and v.strip() for v in secondary_identifiers.values()):
                modules = [k for k, v in secondary_identifiers.items() if v and v.strip()]
            else:
                modules = classify_identifier(inv.identifier)
        else:
            modules = inv.modules_executed or CATEGORY_MODULES.get(inv.category, [inv.category])

        inv.modules_executed = modules
        inv.module_statuses = {m: "pending" for m in modules}
        db.commit()

        # Stage 2: Module initialization
        _update_stage(db, inv, 2, "running")
        statuses = dict(inv.module_statuses)
        for m in modules:
            statuses[m] = "running"
        inv.module_statuses = statuses
        db.commit()

        # Stage 3: Provider discovery
        _update_stage(db, inv, 3, "running")
        numverify_key = get_provider_api_key(db, inv.user_id, "numverify")
        imei_key = get_provider_api_key(db, inv.user_id, "imei_blacklist_api")
        hibp_key = get_provider_api_key(db, inv.user_id, "hibp")
        ipinfo_token = get_provider_api_key(db, inv.user_id, "ip_api")
        abuse_key = get_provider_api_key(db, inv.user_id, "abuseipdb")
        vehicle_key = get_provider_api_key(db, inv.user_id, "vehicle_registry_api")

        # Stage 4: Authorized data retrieval (concurrent)
        _update_stage(db, inv, 4, "running")

        def _target_for(mod: str) -> str:
            if secondary_identifiers and secondary_identifiers.get(mod):
                return secondary_identifiers[mod].strip()
            if mod == "domain" and "@" in inv.identifier:
                return inv.identifier.split("@", 1)[1].strip()
            return inv.identifier.strip()

        tasks = []
        for mod in modules:
            target = _target_for(mod)
            if mod == "phone":
                tasks.append(run_phone_intelligence(target, inv.country, numverify_key))
            elif mod == "imei":
                tasks.append(run_imei_intelligence(target, imei_key))
            elif mod == "email":
                tasks.append(run_email_intelligence(target, hibp_key))
            elif mod == "domain":
                tasks.append(run_domain_intelligence(target))
            elif mod == "ip":
                tasks.append(run_ip_intelligence(target, ipinfo_token, abuse_key))
            elif mod == "social":
                tasks.append(run_social_intelligence(target))
            elif mod == "vehicle":
                tasks.append(run_vehicle_intelligence(target, vehicle_key))
            elif mod == "upi":
                tasks.append(run_upi_intelligence(target, ifsc_code))

        outputs: List[ModuleOutput] = await asyncio.gather(*tasks)

        # Stage 5: Record normalization & persistence
        _update_stage(db, inv, 5, "running")
        persisted_provider_results: List[ProviderResult] = []
        all_entities: List[Dict[str, Any]] = []
        all_warnings: List[str] = []
        all_unavailable: List[str] = []
        statuses = dict(inv.module_statuses)

        for out in outputs:
            statuses[out.module_name] = out.status
            all_entities.extend(out.entities)
            all_warnings.extend(out.warnings)
            all_unavailable.extend(out.unavailable_fields)

            for pc in out.provider_calls:
                pr = ProviderResult(
                    investigation_id=inv.id,
                    module_name=pc.module_name,
                    provider_name=pc.provider_name,
                    status=pc.status,
                    confidence=pc.confidence,
                    latency_ms=pc.latency_ms,
                    error_message=pc.error_message,
                    normalized_data={
                        **(pc.normalized_data or {}),
                        **({"_source_url": pc.source_url} if pc.source_url else {}),
                        **({"_http_status": pc.http_status} if pc.http_status is not None else {}),
                        **({"_error_category": pc.error_category} if pc.error_category else {}),
                    },
                )
                db.add(pr)
                persisted_provider_results.append(pr)

            rec = out.primary_record
            if out.module_name == "phone":
                if rec.get("e164_format"):
                    inv.normalized_identifier = rec["e164_format"]
                db.add(
                    PhoneRecord(
                        investigation_id=inv.id,
                        e164_format=rec.get("e164_format"),
                        international_format=rec.get("international_format"),
                        country_calling_code=rec.get("country_calling_code"),
                        country_code=rec.get("country_code"),
                        country_name=rec.get("country_name"),
                        is_valid=bool(rec.get("is_valid")),
                        is_possible=bool(rec.get("is_possible")),
                        number_type=rec.get("number_type"),
                        timezones=rec.get("timezones", []),
                        region_description=rec.get("region_description"),
                        carrier_name=rec.get("carrier_name"),
                        network_type=rec.get("network_type"),
                        portability_status=(rec.get("portability_status") or "")[:250] or None,
                        caller_id_name=(rec.get("caller_id_name") or "")[:145] or None,
                        caller_id_labels=rec.get("caller_id_labels", []),
                        provider_name=rec.get("provider_name", "libphonenumber"),
                        limitations=rec.get("limitations"),
                        raw_metadata=rec.get("raw_metadata", {}),
                    )
                )
            elif out.module_name == "imei":
                tac_val = rec.get("tac")
                tac_rec_id = None
                spec_id = None
                tac_info = rec.get("tac_info") or {}
                if tac_val and tac_info.get("model_name"):
                    existing_tac = db.query(TACRecord).filter(TACRecord.tac == tac_val).first()
                    if not existing_tac:
                        existing_tac = TACRecord(
                            tac=tac_val,
                            manufacturer=tac_info.get("manufacturer"),
                            brand=tac_info.get("brand"),
                            model_name=tac_info.get("model_name"),
                            device_family=tac_info.get("device_family"),
                            device_type=tac_info.get("device_type"),
                            allocation_info=tac_info.get("allocation_info"),
                            source=tac_info.get("source", "Reference TAC"),
                        )
                        db.add(existing_tac)
                        db.flush()
                    tac_rec_id = existing_tac.id
                    specs = rec.get("device_specifications") or {}
                    if specs:
                        existing_spec = db.query(DeviceSpecification).filter(DeviceSpecification.tac == tac_val).first()
                        if not existing_spec:
                            existing_spec = DeviceSpecification(
                                tac=tac_val,
                                processor=specs.get("processor"),
                                ram_options=specs.get("ram_options"),
                                storage_options=specs.get("storage_options"),
                                display=specs.get("display"),
                                camera=specs.get("camera"),
                                battery=specs.get("battery"),
                                charging=specs.get("charging"),
                                os_compatibility=specs.get("os_compatibility"),
                                network_bands=specs.get("network_bands"),
                                sim_type=specs.get("sim_type"),
                                esim_support=specs.get("esim_support"),
                            )
                            db.add(existing_spec)
                            db.flush()
                        spec_id = existing_spec.id
                db.add(
                    IMEIRecord(
                        investigation_id=inv.id,
                        imei=str(rec.get("imei", inv.identifier))[:15],
                        luhn_valid=bool(rec.get("luhn_valid")),
                        format_valid=bool(rec.get("format_valid")),
                        tac=tac_val,
                        serial_number=rec.get("serial_number"),
                        check_digit=rec.get("check_digit"),
                        tac_record_id=tac_rec_id,
                        device_spec_id=spec_id,
                        blacklist_status=rec.get("blacklist_status", "UNAVAILABLE"),
                        lost_status=rec.get("lost_status", "UNAVAILABLE"),
                        stolen_status=rec.get("stolen_status", "UNAVAILABLE"),
                        blocking_status=rec.get("blocking_status", "UNAVAILABLE"),
                        status_provider=rec.get("status_provider"),
                        raw_metadata={"tac_info": tac_info, "specs": rec.get("device_specifications")},
                    )
                )
            elif out.module_name == "email":
                db.add(
                    EmailRecord(
                        investigation_id=inv.id,
                        email_address=rec.get("email_address", inv.identifier),
                        format_valid=bool(rec.get("format_valid")),
                        domain=rec.get("domain"),
                        mx_records=rec.get("mx_records", []),
                        spf_record=rec.get("spf_record"),
                        dkim_status=rec.get("dkim_status"),
                        dmarc_record=rec.get("dmarc_record"),
                        breach_check_status=rec.get("breach_check_status", "UNAVAILABLE"),
                        breach_count=rec.get("breach_count"),
                        security_assessment=rec.get("security_assessment"),
                        risk_classification=rec.get("risk_classification", "UNKNOWN"),
                        provider_name=rec.get("provider_name", "DNS Resolver"),
                        raw_metadata=rec.get("raw_metadata", {}),
                    )
                )
            elif out.module_name == "domain":
                db.add(
                    DomainRecord(
                        investigation_id=inv.id,
                        domain=rec.get("domain", inv.identifier),
                        is_valid=bool(rec.get("is_valid")),
                        a_records=rec.get("a_records", []),
                        aaaa_records=rec.get("aaaa_records", []),
                        mx_records=rec.get("mx_records", []),
                        ns_records=rec.get("ns_records", []),
                        txt_records=rec.get("txt_records", []),
                        rdap_info=rec.get("rdap_info", {}),
                        tls_info=rec.get("tls_info", {}),
                        ct_references=rec.get("ct_references", []),
                        security_posture=rec.get("security_posture"),
                        provider_name=rec.get("provider_name", "DNS + RDAP"),
                    )
                )
            elif out.module_name == "ip":
                db.add(
                    IPRecord(
                        investigation_id=inv.id,
                        ip_address=rec.get("ip_address", inv.identifier),
                        ip_version=rec.get("ip_version"),
                        is_public=bool(rec.get("is_public")),
                        asn=rec.get("asn"),
                        isp=rec.get("isp"),
                        organization=rec.get("organization"),
                        estimated_country=rec.get("estimated_country"),
                        estimated_region=rec.get("estimated_region"),
                        estimated_city=rec.get("estimated_city"),
                        reverse_dns=rec.get("reverse_dns"),
                        reputation_status=rec.get("reputation_status"),
                        provider_name=rec.get("provider_name", "IP Engine"),
                        raw_metadata=rec.get("raw_metadata", {}),
                    )
                )
            elif out.module_name == "social":
                for p in rec.get("profiles", []):
                    db.add(
                        SocialRecord(
                            investigation_id=inv.id,
                            platform=p["platform"],
                            username=p["username"],
                            profile_url=p["profile_url"],
                            existence_status=p["existence_status"],
                            display_name=p.get("display_name"),
                            bio_summary=p.get("bio_summary"),
                            external_links=p.get("external_links", []),
                            public_metadata=p.get("public_metadata", {}),
                            provider_name=p.get("provider_name", "Public HTTP"),
                        )
                    )
            elif out.module_name == "vehicle":
                db.add(
                    VehicleRecord(
                        investigation_id=inv.id,
                        registration_or_vin=rec.get("registration_or_vin", inv.identifier),
                        input_type=rec.get("input_type", "UNKNOWN"),
                        format_valid=bool(rec.get("format_valid")),
                        region_code=rec.get("region_code"),
                        manufacturer=rec.get("manufacturer"),
                        model=rec.get("model"),
                        vehicle_status=rec.get("vehicle_status", "UNAVAILABLE"),
                        specifications=rec.get("specifications", {}),
                        provider_name=rec.get("provider_name", "Vehicle Engine"),
                    )
                )
            elif out.module_name == "upi":
                db.add(
                    UPIRecord(
                        investigation_id=inv.id,
                        upi_id=rec.get("upi_id", inv.identifier),
                        syntax_valid=bool(rec.get("syntax_valid")),
                        handle=rec.get("handle"),
                        psp_provider=rec.get("psp_provider"),
                        bank_name=rec.get("bank_name"),
                        ifsc_code=rec.get("ifsc_code"),
                        ifsc_metadata=rec.get("ifsc_metadata", {}),
                        merchant_verification=(rec.get("merchant_verification") or "UNAVAILABLE")[:250],
                        provider_name=rec.get("provider_name", "UPI Registry"),
                    )
                )

        inv.module_statuses = statuses
        db.flush()

        # Stage 6: Duplicate analysis
        _update_stage(db, inv, 6, "running")
        dup_stats = _detect_duplicates_and_conflicts(persisted_provider_results)
        db.flush()

        # Stage 7: Relationship analysis (Entity Correlation)
        _update_stage(db, inv, 7, "running")
        seen_entities: set[tuple[str, str]] = set()
        for ent in all_entities:
            key = (ent["entity_type"], ent["entity_value"])
            if key in seen_entities:
                continue
            seen_entities.add(key)
            db.add(
                CorrelationResult(
                    investigation_id=inv.id,
                    entity_type=ent["entity_type"],
                    entity_value=ent["entity_value"],
                    classification=ent["classification"],
                    matched_fields=ent.get("matched_fields", []),
                    sources=ent.get("sources", []),
                    sources_independent=bool(ent.get("sources_independent", False)),
                    rationale=ent["rationale"],
                    uncertainties=ent.get("uncertainties"),
                    confidence_score=float(ent.get("confidence_score", 0.5)),
                )
            )
        db.flush()

        # Stage 8: Confidence assessment (Phase 10 canonical labels)
        _update_stage(db, inv, 8, "running")
        completed_calls = [pr for pr in persisted_provider_results if pr.status == "completed"]
        no_result_calls = [pr for pr in persisted_provider_results if pr.status == "no_results"]
        avg_conf = (
            round(sum(pr.confidence for pr in completed_calls) / len(completed_calls), 2)
            if completed_calls
            else 0.0
        )
        if dup_stats["conflicts"] > 0:
            conf_label = "CONFLICTING"
        elif avg_conf >= 0.85:
            conf_label = "VERIFIED"
        elif avg_conf >= 0.6:
            conf_label = "SOURCE-REPORTED"
        elif avg_conf > 0.0:
            conf_label = "UNVERIFIED"
        elif no_result_calls:
            conf_label = "NO RESULTS"
        else:
            conf_label = "UNAVAILABLE"

        inv.confidence_score = avg_conf
        inv.confidence_label = conf_label

        # Stage 9: Intelligence summary
        _update_stage(db, inv, 9, "running")
        verified_count = sum(1 for e in all_entities if e["classification"] == "VERIFIED")
        unverified_count = sum(1 for e in all_entities if e["classification"] in ("UNVERIFIED", "PROBABLE", "SOURCE-REPORTED"))
        inv.summary = {
            "sources_queried": len(persisted_provider_results),
            "records_returned": len(completed_calls),
            "duplicate_records": dup_stats["duplicates"],
            "conflicting_records": dup_stats["conflicts"],
            "verified_findings": verified_count,
            "unverified_findings": unverified_count,
            "unavailable_fields": sorted(set(all_unavailable)),
            "warnings": sorted(set(all_warnings)),
            "confidence_score": avg_conf,
            "confidence_label": conf_label,
        }
        db.commit()

        # Stage 10: Report generation
        _update_stage(db, inv, 10, "running")
        generate_seven_page_pdf(db, inv.id)

        inv.status = "completed" if completed_calls else ("no_results" if no_result_calls else "unavailable")
        inv.stage_label = "Completed" if completed_calls else ("No Results" if no_result_calls else "Unavailable")
        inv.completed_at = datetime.now(timezone.utc)
        db.commit()
    except Exception as exc:
        db.rollback()
        try:
            inv = db.query(Investigation).filter(Investigation.id == investigation_id).first()
            if inv:
                inv.status = "failed"
                inv.stage_label = f"Failed: {str(exc)[:80]}"
                db.commit()
        except Exception:
            db.rollback()
    finally:
        db.close()
