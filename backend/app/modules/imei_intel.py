from __future__ import annotations

from typing import Any, Dict, List

import httpx

from app.modules.base import ModuleOutput, ProviderCallRecord, Timer

# Curated open TAC reference entries (strictly model-level public allocations)
TAC_REFERENCE_DB: Dict[str, Dict[str, Any]] = {
    "35391510": {
        "manufacturer": "Apple Inc.",
        "brand": "Apple",
        "model_name": "iPhone 13 Pro",
        "device_family": "iPhone 13 Series",
        "device_type": "Smartphone",
        "allocation_info": "BABT / GSMA Type Allocation",
        "specs": {
            "processor": "Apple A15 Bionic (5nm)",
            "ram_options": "6 GB LPDDR4X",
            "storage_options": "128 GB / 256 GB / 512 GB / 1 TB",
            "display": "6.1-inch Super Retina XDR OLED, 120Hz",
            "camera": "Triple 12 MP (Wide, Ultra Wide, Telephoto)",
            "battery": "3095 mAh Li-Ion",
            "charging": "MagSafe 15W / USB-PD 20W+",
            "os_compatibility": "iOS 15 - iOS 18",
            "network_bands": "5G NR, LTE, UMTS, GSM",
            "sim_type": "Nano-SIM + eSIM",
            "esim_support": True,
        },
    },
    "35693803": {
        "manufacturer": "Apple Inc.",
        "brand": "Apple",
        "model_name": "iPhone 14",
        "device_family": "iPhone 14 Series",
        "device_type": "Smartphone",
        "allocation_info": "GSMA Type Allocation",
        "specs": {
            "processor": "Apple A15 Bionic",
            "ram_options": "6 GB",
            "storage_options": "128 GB / 256 GB / 512 GB",
            "display": "6.1-inch Super Retina XDR OLED",
            "camera": "Dual 12 MP",
            "battery": "3279 mAh",
            "charging": "MagSafe / Qi / Lightning PD",
            "os_compatibility": "iOS 16 - iOS 18",
            "network_bands": "5G NR, LTE, GSM",
            "sim_type": "Nano-SIM / Dual eSIM (region dependent)",
            "esim_support": True,
        },
    },
    "35483711": {
        "manufacturer": "Apple Inc.",
        "brand": "Apple",
        "model_name": "iPhone 15",
        "device_family": "iPhone 15 Series",
        "device_type": "Smartphone",
        "allocation_info": "GSMA Type Allocation",
        "specs": {
            "processor": "Apple A16 Bionic",
            "ram_options": "6 GB",
            "storage_options": "128 GB / 256 GB / 512 GB",
            "display": "6.1-inch Super Retina XDR OLED",
            "camera": "48 MP + 12 MP",
            "battery": "3349 mAh",
            "charging": "USB-C PD / MagSafe 15W",
            "os_compatibility": "iOS 17 - iOS 18",
            "network_bands": "5G NR, LTE, GSM",
            "sim_type": "Nano-SIM + eSIM",
            "esim_support": True,
        },
    },
    "35203310": {
        "manufacturer": "Samsung Electronics",
        "brand": "Samsung",
        "model_name": "Galaxy S23 Ultra",
        "device_family": "Galaxy S23",
        "device_type": "Smartphone",
        "allocation_info": "GSMA Type Allocation",
        "specs": {
            "processor": "Qualcomm Snapdragon 8 Gen 2 for Galaxy",
            "ram_options": "8 GB / 12 GB",
            "storage_options": "256 GB / 512 GB / 1 TB",
            "display": "6.8-inch Dynamic AMOLED 2X, 120Hz",
            "camera": "200 MP + 10 MP + 10 MP + 12 MP",
            "battery": "5000 mAh",
            "charging": "45W Wired / 15W Wireless",
            "os_compatibility": "Android 13+",
            "network_bands": "5G SA/NSA, LTE, HSPA, GSM",
            "sim_type": "Nano-SIM + eSIM",
            "esim_support": True,
        },
    },
    "35022675": {
        "manufacturer": "Samsung Electronics",
        "brand": "Samsung",
        "model_name": "Galaxy S24 Ultra",
        "device_family": "Galaxy S24",
        "device_type": "Smartphone",
        "allocation_info": "GSMA Type Allocation",
        "specs": {
            "processor": "Qualcomm Snapdragon 8 Gen 3",
            "ram_options": "12 GB",
            "storage_options": "256 GB / 512 GB / 1 TB",
            "display": "6.8-inch Dynamic LTPO AMOLED 2X, 120Hz",
            "camera": "200 MP + 50 MP + 12 MP + 10 MP",
            "battery": "5000 mAh",
            "charging": "45W Wired / 15W Wireless",
            "os_compatibility": "Android 14+",
            "network_bands": "5G SA/NSA, LTE, GSM",
            "sim_type": "Dual Nano-SIM / eSIM",
            "esim_support": True,
        },
    },
    "86428905": {
        "manufacturer": "Xiaomi Communications",
        "brand": "Xiaomi / Redmi",
        "model_name": "Redmi Note 11",
        "device_family": "Redmi Note Series",
        "device_type": "Smartphone",
        "allocation_info": "TAF / GSMA Type Allocation",
        "specs": {
            "processor": "Qualcomm Snapdragon 680",
            "ram_options": "4 GB / 6 GB",
            "storage_options": "64 GB / 128 GB",
            "display": "6.43-inch AMOLED, 90Hz",
            "camera": "50 MP + 8 MP + 2 MP + 2 MP",
            "battery": "5000 mAh",
            "charging": "33W Pro Fast Charging",
            "os_compatibility": "Android 11 / MIUI 13+",
            "network_bands": "4G LTE, 3G WCDMA, 2G GSM",
            "sim_type": "Dual Nano-SIM",
            "esim_support": False,
        },
    },
    "86905406": {
        "manufacturer": "OnePlus Technology",
        "brand": "OnePlus",
        "model_name": "OnePlus 11 5G",
        "device_family": "OnePlus Flagship",
        "device_type": "Smartphone",
        "allocation_info": "TAF / GSMA Type Allocation",
        "specs": {
            "processor": "Qualcomm Snapdragon 8 Gen 2",
            "ram_options": "8 GB / 16 GB",
            "storage_options": "128 GB / 256 GB",
            "display": "6.7-inch LTPO3 Fluid AMOLED, 120Hz",
            "camera": "50 MP + 48 MP + 32 MP",
            "battery": "5000 mAh",
            "charging": "100W SUPERVOOC",
            "os_compatibility": "Android 13+",
            "network_bands": "5G SA/NSA, LTE, GSM",
            "sim_type": "Dual Nano-SIM + eSIM",
            "esim_support": True,
        },
    },
    "86741806": {
        "manufacturer": "vivo Mobile Communication",
        "brand": "vivo",
        "model_name": "vivo X90 Series (Reference)",
        "device_family": "X Series",
        "device_type": "Smartphone",
        "allocation_info": "TAF / GSMA Type Allocation",
        "specs": {
            "processor": "MediaTek Dimensity 9200",
            "ram_options": "8 GB / 12 GB",
            "storage_options": "128 GB / 256 GB",
            "display": "6.78-inch AMOLED, 120Hz",
            "camera": "50 MP + 12 MP + 12 MP",
            "battery": "4810 mAh",
            "charging": "120W FlashCharge",
            "os_compatibility": "Android 13+",
            "network_bands": "5G SA/NSA, LTE, GSM",
            "sim_type": "Dual Nano-SIM",
            "esim_support": False,
        },
    },
    "86123406": {
        "manufacturer": "OPPO Electronics",
        "brand": "OPPO",
        "model_name": "Reno Series (Reference)",
        "device_family": "Reno Series",
        "device_type": "Smartphone",
        "allocation_info": "TAF / GSMA Type Allocation",
        "specs": {
            "processor": "Snapdragon / Dimensity Series",
            "ram_options": "8 GB / 12 GB",
            "storage_options": "128 GB / 256 GB",
            "display": "AMOLED",
            "camera": "Multi-lens rear camera",
            "battery": "4500-5000 mAh",
            "charging": "SUPERVOOC Fast Charging",
            "os_compatibility": "Android 13+",
            "network_bands": "5G / LTE / GSM",
            "sim_type": "Dual Nano-SIM",
            "esim_support": False,
        },
    },
    "35418209": {
        "manufacturer": "Google LLC",
        "brand": "Google",
        "model_name": "Pixel 8 Pro",
        "device_family": "Pixel 8 Series",
        "device_type": "Smartphone",
        "allocation_info": "GSMA Type Allocation",
        "specs": {
            "processor": "Google Tensor G3",
            "ram_options": "12 GB LPDDR5X",
            "storage_options": "128 GB / 256 GB / 512 GB / 1 TB",
            "display": "6.7-inch LTPO OLED, 120Hz",
            "camera": "50 MP + 48 MP + 48 MP",
            "battery": "5050 mAh",
            "charging": "30W Wired / 23W Wireless",
            "os_compatibility": "Android 14+",
            "network_bands": "5G Sub-6/mmWave, LTE, GSM",
            "sim_type": "Nano-SIM + eSIM",
            "esim_support": True,
        },
    },
    "35562811": {
        "manufacturer": "Motorola Mobility",
        "brand": "Motorola",
        "model_name": "Edge Series (Reference)",
        "device_family": "Motorola Edge",
        "device_type": "Smartphone",
        "allocation_info": "GSMA Type Allocation",
        "specs": {
            "processor": "Snapdragon 7/8 Series",
            "ram_options": "8 GB / 12 GB",
            "storage_options": "128 GB / 256 GB",
            "display": "pOLED 120/144Hz",
            "camera": "50 MP OIS",
            "battery": "4500-5000 mAh",
            "charging": "TurboPower 68W+",
            "os_compatibility": "Android 13+",
            "network_bands": "5G NR, LTE, GSM",
            "sim_type": "Nano-SIM + eSIM",
            "esim_support": True,
        },
    },
}

REPORTING_BODY_PREFIXES: Dict[str, str] = {
    "01": "PTCRB (North America)",
    "35": "BABT / TUV (UK/Europe)",
    "86": "TAF (China)",
    "91": "MSAI (India)",
    "49": "CETECOM (Germany)",
    "45": "Telefication / UL",
}


def luhn_validate(digits: str) -> bool:
    if not digits.isdigit():
        return False
    total = 0
    reverse_digits = digits[::-1]
    for idx, ch in enumerate(reverse_digits):
        n = int(ch)
        if idx % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


async def run_imei_intelligence(
    identifier: str,
    imei_api_key: str = "",
) -> ModuleOutput:
    t = Timer()
    cleaned = "".join(ch for ch in identifier.strip() if ch.isdigit())
    format_valid = len(cleaned) == 15 and cleaned.isdigit()
    luhn_valid = luhn_validate(cleaned) if format_valid else False
    tac = cleaned[:8] if len(cleaned) >= 8 else None
    serial = cleaned[8:14] if len(cleaned) >= 14 else None
    check_digit = cleaned[14] if len(cleaned) == 15 else None

    provider_calls: List[ProviderCallRecord] = []
    entities: List[Dict[str, Any]] = []
    warnings: List[str] = [
        "Important limitation: An IMEI never reveals live GPS device location or subscriber identity. "
        "For lost/stolen device blocking in India, use the official CEIR / Sanchar Saathi workflow (/ceir)."
    ]
    unavailable_fields: List[str] = []

    tac_entry = TAC_REFERENCE_DB.get(tac or "")
    reporting_body = REPORTING_BODY_PREFIXES.get((tac or "")[:2], "GSMA Reporting Body")

    record: Dict[str, Any] = {
        "imei": cleaned or identifier.strip(),
        "format_valid": format_valid,
        "luhn_valid": luhn_valid,
        "tac": tac,
        "serial_number": serial,
        "check_digit": check_digit,
        "reporting_body": reporting_body if tac else None,
        "tac_info": {
            "tac": tac,
            "manufacturer": tac_entry["manufacturer"] if tac_entry else None,
            "brand": tac_entry["brand"] if tac_entry else None,
            "model_name": tac_entry["model_name"] if tac_entry else None,
            "device_family": tac_entry["device_family"] if tac_entry else None,
            "device_type": tac_entry["device_type"] if tac_entry else None,
            "allocation_info": tac_entry["allocation_info"] if tac_entry else f"Allocated via {reporting_body}",
            "source": "ISTARON Reference TAC Registry" if tac_entry else "TAC Prefix Structure Only",
        },
        "device_specifications": tac_entry["specs"] if tac_entry else None,
        "model_disclaimer": "Model-level specifications only; actual storage/RAM/SIM configuration of an individual handset may differ.",
        "location_disclaimer": "IMEI lookup never reveals live device GPS location or subscriber identity.",
        "blacklist_status": "UNAVAILABLE",
        "lost_status": "UNAVAILABLE",
        "stolen_status": "UNAVAILABLE",
        "blocking_status": "UNAVAILABLE",
        "status_provider": None,
        "official_indian_portal": "https://www.ceir.gov.in/",
    }

    provider_calls.append(
        ProviderCallRecord(
            module_name="imei",
            provider_name="ISTARON Luhn & TAC Engine",
            status="completed" if (format_valid and luhn_valid) else "failed",
            confidence=0.98 if (format_valid and luhn_valid) else 0.0,
            latency_ms=t.elapsed_ms(),
            source_url="local://tac-registry",
            error_category=None if (format_valid and luhn_valid) else "INVALID_INPUT",
            error_message=None if (format_valid and luhn_valid) else "IMEI must be 15 numeric digits passing the Luhn check digit.",
            normalized_data={
                "format_valid": format_valid,
                "luhn_valid": luhn_valid,
                "tac": tac,
                "tac_matched": bool(tac_entry),
            },
        )
    )

    if not format_valid or not luhn_valid:
        warnings.append("IMEI failed 15-digit format or Luhn check-digit validation.")

    if format_valid and luhn_valid:
        entities.append(
            {
                "entity_type": "imei_device",
                "entity_value": cleaned,
                "classification": "VERIFIED",
                "matched_fields": ["15_digit_format", "luhn_checksum"],
                "sources": ["ISTARON Luhn & TAC Engine"],
                "sources_independent": True,
                "rationale": "IMEI passed 15-digit structural and Luhn check-digit verification.",
                "uncertainties": "Luhn validity confirms syntactic validity only, not authenticity, unblocked status, or lawful ownership.",
                "confidence_score": 0.98,
            }
        )
        if tac_entry:
            entities.append(
                {
                    "entity_type": "device_model",
                    "entity_value": f"{tac_entry['brand']} {tac_entry['model_name']}",
                    "classification": "SOURCE-REPORTED",
                    "matched_fields": ["tac_8_digit"],
                    "sources": ["ISTARON Reference TAC Registry"],
                    "sources_independent": True,
                    "rationale": f"TAC {tac} matched reference GSMA allocation.",
                    "uncertainties": "Model-level match; individual variant storage/RAM cannot be inferred from TAC alone.",
                    "confidence_score": 0.88,
                }
            )

    if imei_api_key and format_valid and luhn_valid:
        bt = Timer()
        api_url = "https://api.imei.info/v1/check"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    api_url,
                    params={"imei": cleaned},
                    headers={"Authorization": f"Bearer {imei_api_key}"},
                )
            if resp.status_code == 200:
                bdata = resp.json()
                record["blacklist_status"] = str(bdata.get("blacklist_status", "UNKNOWN")).upper()
                record["lost_status"] = str(bdata.get("lost_status", "UNKNOWN")).upper()
                record["stolen_status"] = str(bdata.get("stolen_status", "UNKNOWN")).upper()
                record["blocking_status"] = str(bdata.get("blocking_status", "UNKNOWN")).upper()
                record["status_provider"] = "Authorized IMEI Blacklist API"
                provider_calls.append(
                    ProviderCallRecord(
                        module_name="imei",
                        provider_name="Authorized IMEI Blacklist API",
                        status="completed",
                        confidence=0.9,
                        latency_ms=bt.elapsed_ms(),
                        http_status=200,
                        source_url=api_url,
                        normalized_data={"blacklist_status": record["blacklist_status"]},
                    )
                )
            elif resp.status_code in (401, 403):
                provider_calls.append(
                    ProviderCallRecord(
                        module_name="imei",
                        provider_name="Authorized IMEI Blacklist API",
                        status="unavailable",
                        confidence=0.0,
                        latency_ms=bt.elapsed_ms(),
                        http_status=resp.status_code,
                        source_url=api_url,
                        error_category="AUTHENTICATION_FAILED",
                        error_message="IMEI API authentication failed (HTTP 401/403).",
                    )
                )
            elif resp.status_code == 429:
                provider_calls.append(
                    ProviderCallRecord(
                        module_name="imei",
                        provider_name="Authorized IMEI Blacklist API",
                        status="unavailable",
                        confidence=0.0,
                        latency_ms=bt.elapsed_ms(),
                        http_status=429,
                        source_url=api_url,
                        error_category="RATE_LIMITED",
                        error_message="IMEI API rate limit exceeded (HTTP 429).",
                    )
                )
            else:
                provider_calls.append(
                    ProviderCallRecord(
                        module_name="imei",
                        provider_name="Authorized IMEI Blacklist API",
                        status="failed",
                        confidence=0.0,
                        latency_ms=bt.elapsed_ms(),
                        http_status=resp.status_code,
                        source_url=api_url,
                        error_category="UPSTREAM_ERROR",
                        error_message=f"HTTP {resp.status_code}",
                    )
                )
        except httpx.TimeoutException:
            provider_calls.append(
                ProviderCallRecord(
                    module_name="imei",
                    provider_name="Authorized IMEI Blacklist API",
                    status="unavailable",
                    confidence=0.0,
                    latency_ms=bt.elapsed_ms(),
                    source_url=api_url,
                    error_category="TIMEOUT",
                    error_message="Authorized IMEI blacklist API timed out.",
                )
            )
        except Exception as exc:
            provider_calls.append(
                ProviderCallRecord(
                    module_name="imei",
                    provider_name="Authorized IMEI Blacklist API",
                    status="failed",
                    confidence=0.0,
                    latency_ms=bt.elapsed_ms(),
                    source_url=api_url,
                    error_category="NETWORK_ERROR",
                    error_message=str(exc)[:180],
                )
            )
    else:
        unavailable_fields.extend(["blacklist_status", "lost_status", "stolen_status", "blocking_status"])
        if not tac_entry:
            unavailable_fields.append("detailed_device_specifications")
        provider_calls.append(
            ProviderCallRecord(
                module_name="imei",
                provider_name="Authorized IMEI Blacklist API",
                status="unavailable",
                confidence=0.0,
                latency_ms=0,
                error_category="NOT_CONFIGURED",
                error_message="No authorized IMEI blacklist provider key configured. Blacklist status is reported as UNAVAILABLE (never fabricated).",
            )
        )
        warnings.append("Device blacklist/lost/stolen status is UNAVAILABLE without an authorized GSMA/carrier blacklist provider key.")

    return ModuleOutput(
        module_name="imei",
        status="completed" if (format_valid and luhn_valid) else "failed",
        primary_record=record,
        provider_calls=provider_calls,
        entities=entities,
        warnings=warnings,
        unavailable_fields=unavailable_fields,
    )
