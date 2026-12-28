from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

import httpx
import phonenumbers
from phonenumbers import carrier, geocoder, timezone as pn_timezone

from app.modules.base import ModuleOutput, ProviderCallRecord, Timer

NUMBER_TYPE_LABELS = {
    phonenumbers.PhoneNumberType.FIXED_LINE: "FIXED_LINE",
    phonenumbers.PhoneNumberType.MOBILE: "MOBILE",
    phonenumbers.PhoneNumberType.FIXED_LINE_OR_MOBILE: "FIXED_LINE_OR_MOBILE",
    phonenumbers.PhoneNumberType.TOLL_FREE: "TOLL_FREE",
    phonenumbers.PhoneNumberType.PREMIUM_RATE: "PREMIUM_RATE",
    phonenumbers.PhoneNumberType.SHARED_COST: "SHARED_COST",
    phonenumbers.PhoneNumberType.VOIP: "VOIP",
    phonenumbers.PhoneNumberType.PERSONAL_NUMBER: "PERSONAL_NUMBER",
    phonenumbers.PhoneNumberType.PAGER: "PAGER",
    phonenumbers.PhoneNumberType.UAN: "UAN",
    phonenumbers.PhoneNumberType.VOICEMAIL: "VOICEMAIL",
    phonenumbers.PhoneNumberType.UNKNOWN: "UNKNOWN",
}


def _smart_parse_phone(raw_input: str, region: Optional[str]) -> Tuple[phonenumbers.PhoneNumber, Optional[str]]:
    cleaned = re.sub(r"[\s\-().]+", "", raw_input.strip())
    if not cleaned:
        raise phonenumbers.NumberParseException(0, "Empty phone number")

    # If user explicitly supplied a country region or international '+' prefix, parse directly
    if cleaned.startswith("+"):
        return phonenumbers.parse(cleaned, None), None
    if region:
        return phonenumbers.parse(cleaned, region), None

    # Smart fallback for national numbers without '+' or country selection
    digits_only = re.sub(r"\D", "", cleaned)
    if len(digits_only) == 10 and digits_only[0] in "6789":
        try:
            p = phonenumbers.parse(digits_only, "IN")
            if phonenumbers.is_valid_number(p):
                return p, "No country code provided; assumed India (IN / +91) based on 10-digit numbering plan."
        except phonenumbers.NumberParseException:
            pass
    if len(digits_only) == 12 and digits_only.startswith("91"):
        try:
            p = phonenumbers.parse("+" + digits_only, None)
            if phonenumbers.is_valid_number(p):
                return p, "No '+' prefix provided; parsed with India (+91) calling code."
        except phonenumbers.NumberParseException:
            pass
    if len(digits_only) == 11 and digits_only.startswith("1"):
        try:
            p = phonenumbers.parse("+" + digits_only, None)
            if phonenumbers.is_valid_number(p):
                return p, "No '+' prefix provided; parsed with NANP (+1) calling code."
        except phonenumbers.NumberParseException:
            pass
    if len(digits_only) == 10:
        try:
            p = phonenumbers.parse(digits_only, "US")
            if phonenumbers.is_valid_number(p):
                return p, "No country code provided; assumed US/NANP (+1) based on 10-digit format."
        except phonenumbers.NumberParseException:
            pass

    return phonenumbers.parse("+" + digits_only if len(digits_only) >= 11 else cleaned, "IN")


async def run_phone_intelligence(
    identifier: str,
    country: Optional[str] = None,
    numverify_api_key: str = "",
) -> ModuleOutput:
    t = Timer()
    provider_calls: List[ProviderCallRecord] = []
    warnings: List[str] = []
    unavailable_fields: List[str] = []
    entities: List[Dict[str, Any]] = []

    raw_input = identifier.strip()
    region = (country or "").strip().upper() or None

    try:
        parsed, assumed_note = _smart_parse_phone(raw_input, region)
    except phonenumbers.NumberParseException as exc:
        provider_calls.append(
            ProviderCallRecord(
                module_name="phone",
                provider_name="Google libphonenumber",
                status="failed",
                confidence=0.0,
                latency_ms=t.elapsed_ms(),
                error_message=f"Number parse error: {exc}",
                error_category="INVALID_INPUT",
                source_url="local://phonenumbers",
            )
        )
        return ModuleOutput(
            module_name="phone",
            status="failed",
            primary_record={
                "input": raw_input,
                "is_valid": False,
                "is_possible": False,
                "error": str(exc),
                "provider_name": "Google libphonenumber",
            },
            provider_calls=provider_calls,
            warnings=[f"Invalid phone number syntax: {exc}. Include country code (e.g. +919876543210 or +14155552671)."],
        )

    is_valid = phonenumbers.is_valid_number(parsed)
    is_possible = phonenumbers.is_possible_number(parsed)
    e164 = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    intl = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.INTERNATIONAL)
    country_code_str = f"+{parsed.country_code}"
    region_code = phonenumbers.region_code_for_number(parsed) or region or "UNKNOWN"
    num_type = NUMBER_TYPE_LABELS.get(phonenumbers.number_type(parsed), "UNKNOWN")
    tzs = list(pn_timezone.time_zones_for_number(parsed))
    geo_desc = geocoder.description_for_number(parsed, "en") or None
    carrier_desc = carrier.name_for_number(parsed, "en") or None

    limitations = (
        "libphonenumber provides numbering-plan structure, validity, timezone, and original carrier prefix allocation. "
        "Ported numbers may currently reside on a different carrier. Caller-ID labels are NOT confirmed subscriber/SIM ownership."
    )
    if assumed_note:
        limitations = f"{assumed_note} {limitations}"
        warnings.append(assumed_note)

    record: Dict[str, Any] = {
        "e164_format": e164,
        "international_format": intl,
        "country_calling_code": country_code_str,
        "country_code": region_code,
        "country_name": geo_desc or region_code,
        "is_valid": is_valid,
        "is_possible": is_possible,
        "number_type": num_type,
        "timezones": tzs,
        "region_description": geo_desc,
        "carrier_name": carrier_desc,
        "network_type": (
            "MOBILE / FIXED_LINE"
            if num_type == "FIXED_LINE_OR_MOBILE"
            else (num_type if num_type in ("MOBILE", "VOIP", "FIXED_LINE") else None)
        ),
        "portability_status": "UNAVAILABLE (requires authorized HLR/MNP carrier lookup)",
        "caller_id_name": None,
        "caller_id_labels": [],
        "provider_name": "Google libphonenumber",
        "limitations": limitations,
        "raw_metadata": {
            "national_number": str(parsed.national_number),
            "extension": parsed.extension,
            "italian_leading_zero": parsed.italian_leading_zero,
            "assumed_region_note": assumed_note,
        },
    }

    provider_calls.append(
        ProviderCallRecord(
            module_name="phone",
            provider_name="Google libphonenumber",
            status="completed" if is_valid else "no_results",
            confidence=0.95 if is_valid else 0.3,
            latency_ms=t.elapsed_ms(),
            source_url="local://phonenumbers",
            limitations=limitations,
            normalized_data={
                "e164": e164,
                "is_valid": is_valid,
                "country_code": region_code,
                "number_type": num_type,
                "carrier_prefix": carrier_desc,
            },
        )
    )

    if is_valid:
        entities.append(
            {
                "entity_type": "phone_number",
                "entity_value": e164,
                "classification": "VERIFIED",
                "matched_fields": ["e164_format", "country_calling_code", "numbering_plan"],
                "sources": ["Google libphonenumber"],
                "sources_independent": True,
                "rationale": "Validated against international E.164 numbering plan rules.",
                "uncertainties": "Does not confirm active subscriber identity, address, or MNP portability.",
                "confidence_score": 0.95,
            }
        )
    if carrier_desc:
        entities.append(
            {
                "entity_type": "telecom_carrier",
                "entity_value": carrier_desc,
                "classification": "SOURCE-REPORTED",
                "matched_fields": ["prefix_allocation"],
                "sources": ["Google libphonenumber"],
                "sources_independent": True,
                "rationale": "Original carrier prefix allocation from numbering plan metadata.",
                "uncertainties": "Number portability (MNP) may change the current serving carrier.",
                "confidence_score": 0.72,
            }
        )

    # Optional authorized Numverify carrier lookup
    if numverify_api_key:
        nt = Timer()
        nv_url = "https://apilayer.net/api/validate"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    nv_url,
                    params={"access_key": numverify_api_key, "number": e164.lstrip("+")},
                )
            if resp.status_code in (401, 403):
                provider_calls.append(
                    ProviderCallRecord(
                        module_name="phone",
                        provider_name="Numverify Carrier API",
                        status="unavailable",
                        confidence=0.0,
                        latency_ms=nt.elapsed_ms(),
                        http_status=resp.status_code,
                        source_url=nv_url,
                        error_category="AUTHENTICATION_FAILED",
                        error_message="Numverify authentication failed (HTTP 401/403).",
                    )
                )
            elif resp.status_code == 429:
                provider_calls.append(
                    ProviderCallRecord(
                        module_name="phone",
                        provider_name="Numverify Carrier API",
                        status="unavailable",
                        confidence=0.0,
                        latency_ms=nt.elapsed_ms(),
                        http_status=429,
                        source_url=nv_url,
                        error_category="RATE_LIMITED",
                        error_message="Numverify rate limit exceeded (HTTP 429).",
                    )
                )
            elif resp.status_code >= 500:
                provider_calls.append(
                    ProviderCallRecord(
                        module_name="phone",
                        provider_name="Numverify Carrier API",
                        status="failed",
                        confidence=0.0,
                        latency_ms=nt.elapsed_ms(),
                        http_status=resp.status_code,
                        source_url=nv_url,
                        error_category="UPSTREAM_ERROR",
                        error_message=f"Numverify upstream error (HTTP {resp.status_code}).",
                    )
                )
            else:
                data = resp.json()
                if data.get("success") is False:
                    err_info = str((data.get("error") or {}).get("info", "API error"))
                    provider_calls.append(
                        ProviderCallRecord(
                            module_name="phone",
                            provider_name="Numverify Carrier API",
                            status="unavailable",
                            confidence=0.0,
                            latency_ms=nt.elapsed_ms(),
                            http_status=resp.status_code,
                            source_url=nv_url,
                            error_category="AUTHENTICATION_FAILED",
                            error_message=err_info,
                        )
                    )
                elif data.get("valid") is not None:
                    ext_carrier = data.get("carrier") or None
                    ext_line = data.get("line_type") or None
                    if ext_carrier:
                        record["carrier_name"] = ext_carrier
                    if ext_line:
                        record["network_type"] = ext_line.upper()
                    record["provider_name"] = "Google libphonenumber + Numverify"
                    record["raw_metadata"]["numverify"] = {
                        "location": data.get("location"),
                        "carrier": ext_carrier,
                        "line_type": ext_line,
                    }
                    provider_calls.append(
                        ProviderCallRecord(
                            module_name="phone",
                            provider_name="Numverify Carrier API",
                            status="completed" if data.get("valid") else "no_results",
                            confidence=0.85 if data.get("valid") else 0.0,
                            latency_ms=nt.elapsed_ms(),
                            http_status=resp.status_code,
                            source_url=nv_url,
                            normalized_data={"carrier": ext_carrier, "line_type": ext_line, "location": data.get("location")},
                        )
                    )
                else:
                    provider_calls.append(
                        ProviderCallRecord(
                            module_name="phone",
                            provider_name="Numverify Carrier API",
                            status="no_results",
                            confidence=0.0,
                            latency_ms=nt.elapsed_ms(),
                            http_status=resp.status_code,
                            source_url=nv_url,
                            error_message="Numverify returned no matching line record.",
                        )
                    )
        except httpx.TimeoutException:
            provider_calls.append(
                ProviderCallRecord(
                    module_name="phone",
                    provider_name="Numverify Carrier API",
                    status="unavailable",
                    confidence=0.0,
                    latency_ms=nt.elapsed_ms(),
                    source_url=nv_url,
                    error_category="TIMEOUT",
                    error_message="Numverify request timed out.",
                )
            )
        except Exception as exc:
            provider_calls.append(
                ProviderCallRecord(
                    module_name="phone",
                    provider_name="Numverify Carrier API",
                    status="failed",
                    confidence=0.0,
                    latency_ms=nt.elapsed_ms(),
                    source_url=nv_url,
                    error_category="NETWORK_ERROR",
                    error_message=str(exc)[:180],
                )
            )
    else:
        unavailable_fields.extend(["live_mnp_portability", "authorized_caller_id_name", "subscriber_telecom_record"])
        provider_calls.append(
            ProviderCallRecord(
                module_name="phone",
                provider_name="Numverify / Authorized Caller-ID Provider",
                status="unavailable",
                confidence=0.0,
                latency_ms=0,
                error_category="NOT_CONFIGURED",
                error_message="Provider API key not configured. Configure in Provider Integrations for live carrier/CNAM lookup.",
            )
        )
        warnings.append("Live MNP portability and Caller-ID provider unavailable (no authorized API key configured).")

    return ModuleOutput(
        module_name="phone",
        status="completed" if is_valid else "no_results",
        primary_record=record,
        provider_calls=provider_calls,
        entities=entities,
        warnings=warnings,
        unavailable_fields=unavailable_fields,
    )
