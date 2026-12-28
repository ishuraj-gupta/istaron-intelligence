from __future__ import annotations

import re
from typing import Any, Dict, List

import httpx

from app.modules.base import ModuleOutput, ProviderCallRecord, Timer

VIN_REGEX = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")
IN_PLATE_REGEX = re.compile(r"^[A-Z]{2}[0-9]{1,2}[A-Z]{0,3}[0-9]{4}$")
# Must contain BOTH letters and digits so plain usernames/phone numbers never falsely pass as vehicle plates
GENERIC_PLATE_REGEX = re.compile(r"^(?=.*[A-Z])(?=.*[0-9])[A-Z0-9\-]{5,12}$")

TRANSLITERATION = {
    **{str(i): i for i in range(10)},
    "A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "F": 6, "G": 7, "H": 8,
    "J": 1, "K": 2, "L": 3, "M": 4, "N": 5, "P": 7, "R": 9,
    "S": 2, "T": 3, "U": 4, "V": 5, "W": 6, "X": 7, "Y": 8, "Z": 9,
}
WEIGHTS = [8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2]


def validate_vin_checksum(vin: str) -> bool:
    if not VIN_REGEX.match(vin):
        return False
    total = sum(TRANSLITERATION[ch] * WEIGHTS[idx] for idx, ch in enumerate(vin))
    rem = total % 11
    expected = "X" if rem == 10 else str(rem)
    return vin[8] == expected


async def run_vehicle_intelligence(identifier: str, vehicle_api_key: str = "") -> ModuleOutput:
    t = Timer()
    cleaned = re.sub(r"[\s\-]+", "", identifier.strip().upper())
    is_vin = len(cleaned) == 17 and VIN_REGEX.match(cleaned) is not None
    provider_calls: List[ProviderCallRecord] = []
    entities: List[Dict[str, Any]] = []
    warnings: List[str] = []
    unavailable_fields: List[str] = []

    if is_vin:
        checksum_ok = validate_vin_checksum(cleaned)
        vpic_url = f"https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/{cleaned}?format=json"
        record: Dict[str, Any] = {
            "registration_or_vin": cleaned,
            "input_type": "VIN",
            "format_valid": checksum_ok,
            "region_code": cleaned[:2],
            "manufacturer": None,
            "model": None,
            "vehicle_status": "UNAVAILABLE",
            "specifications": {"wmi": cleaned[:3], "vds": cleaned[3:9], "vis": cleaned[9:17]},
            "provider_name": "NHTSA vPIC Public VIN API",
        }
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                r = await client.get(vpic_url)
            if r.status_code == 200:
                res = (r.json().get("Results") or [{}])[0]
                make = res.get("Make") or None
                model = res.get("Model") or None
                record["manufacturer"] = make
                record["model"] = model
                record["specifications"].update(
                    {
                        "model_year": res.get("ModelYear") or None,
                        "vehicle_type": res.get("VehicleType") or None,
                        "body_class": res.get("BodyClass") or None,
                        "fuel_type": res.get("FuelTypePrimary") or None,
                        "plant_country": res.get("PlantCountry") or None,
                    }
                )
                provider_calls.append(
                    ProviderCallRecord(
                        module_name="vehicle",
                        provider_name="NHTSA vPIC Public VIN API",
                        status="completed" if make else "no_results",
                        confidence=0.92 if make else 0.0,
                        latency_ms=t.elapsed_ms(),
                        http_status=200,
                        source_url=vpic_url,
                        normalized_data={"make": make, "model": model, "year": res.get("ModelYear")},
                    )
                )
                if make:
                    entities.append(
                        {
                            "entity_type": "vehicle_model",
                            "entity_value": f"{make} {model or ''}".strip(),
                            "classification": "VERIFIED" if checksum_ok else "SOURCE-REPORTED",
                            "matched_fields": ["vin_wmi", "vpic_decode"],
                            "sources": ["NHTSA vPIC Public VIN API"],
                            "sources_independent": True,
                            "rationale": "Decoded from ISO 3779 VIN via NHTSA vPIC public API.",
                            "uncertainties": "Does not include registration owner, insurance, or theft status.",
                            "confidence_score": 0.9,
                        }
                    )
            else:
                provider_calls.append(
                    ProviderCallRecord(
                        module_name="vehicle",
                        provider_name="NHTSA vPIC Public VIN API",
                        status="unavailable",
                        confidence=0.0,
                        latency_ms=t.elapsed_ms(),
                        http_status=r.status_code,
                        source_url=vpic_url,
                        error_category="UPSTREAM_ERROR",
                        error_message=f"HTTP {r.status_code}",
                    )
                )
        except Exception as exc:
            provider_calls.append(
                ProviderCallRecord(
                    module_name="vehicle",
                    provider_name="NHTSA vPIC Public VIN API",
                    status="unavailable",
                    confidence=0.0,
                    latency_ms=t.elapsed_ms(),
                    source_url=vpic_url,
                    error_category="NETWORK_ERROR",
                    error_message=str(exc)[:180],
                )
            )
    else:
        is_in_plate = bool(IN_PLATE_REGEX.match(cleaned))
        is_generic = bool(GENERIC_PLATE_REGEX.match(cleaned))
        format_valid = is_in_plate or is_generic
        record = {
            "registration_or_vin": cleaned,
            "input_type": "REGISTRATION_PLATE",
            "format_valid": format_valid,
            "region_code": cleaned[:2] if is_in_plate else None,
            "manufacturer": None,
            "model": None,
            "vehicle_status": "UNAVAILABLE",
            "specifications": {"rto_state_prefix": cleaned[:2], "rto_district_code": cleaned[2:4]} if is_in_plate else {},
            "provider_name": "Registration Format Validator",
        }
        provider_calls.append(
            ProviderCallRecord(
                module_name="vehicle",
                provider_name="Registration Format Validator",
                status="completed" if format_valid else "failed",
                confidence=0.85 if is_in_plate else (0.55 if format_valid else 0.0),
                latency_ms=t.elapsed_ms(),
                source_url="local://vehicle-format",
                error_category=None if format_valid else "INVALID_INPUT",
                error_message=None if format_valid else "Input does not match a valid VIN or alphanumeric registration plate.",
                normalized_data={"format_valid": format_valid, "is_indian_rto_format": is_in_plate},
            )
        )
        if not vehicle_api_key:
            unavailable_fields.extend(["registered_vehicle_make_model", "vehicle_status", "fitness_and_rc_metadata"])
            warnings.append("Authorized regional vehicle registry (e.g. Vahan/Parivahan) API key not configured; owner/RC metadata is UNAVAILABLE.")

    return ModuleOutput(
        module_name="vehicle",
        status="completed" if record["format_valid"] else "failed",
        primary_record=record,
        provider_calls=provider_calls,
        entities=entities,
        warnings=warnings,
        unavailable_fields=unavailable_fields,
    )
