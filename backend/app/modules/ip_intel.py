from __future__ import annotations

import asyncio
import ipaddress
import socket
from typing import Any, Dict, List

import httpx

from app.modules.base import ModuleOutput, ProviderCallRecord, Timer


def _reverse_dns(ip_str: str) -> str | None:
    try:
        host, _, _ = socket.gethostbyaddr(ip_str)
        return host
    except Exception:
        return None


async def run_ip_intelligence(
    identifier: str,
    ipinfo_token: str = "",
    abuseipdb_api_key: str = "",
) -> ModuleOutput:
    t = Timer()
    raw = identifier.strip()
    provider_calls: List[ProviderCallRecord] = []
    entities: List[Dict[str, Any]] = []
    warnings: List[str] = []
    unavailable_fields: List[str] = []

    try:
        ip_obj = ipaddress.ip_address(raw)
    except ValueError as exc:
        provider_calls.append(
            ProviderCallRecord(
                module_name="ip",
                provider_name="IPAddress Parser",
                status="failed",
                confidence=0.0,
                latency_ms=t.elapsed_ms(),
                error_message=f"Invalid IP: {exc}",
            )
        )
        return ModuleOutput(
            module_name="ip",
            status="failed",
            primary_record={"ip_address": raw, "is_public": False, "provider_name": "IPAddress Parser"},
            provider_calls=provider_calls,
            warnings=["Invalid IPv4/IPv6 address."],
        )

    is_public = ip_obj.is_global
    rdns = await asyncio.to_thread(_reverse_dns, str(ip_obj)) if is_public else None

    record: Dict[str, Any] = {
        "ip_address": str(ip_obj),
        "ip_version": ip_obj.version,
        "is_public": is_public,
        "asn": None,
        "isp": None,
        "organization": None,
        "estimated_country": None,
        "estimated_region": None,
        "estimated_city": None,
        "reverse_dns": rdns,
        "reputation_status": "UNAVAILABLE" if is_public else "NON_PUBLIC_RANGE",
        "geolocation_disclaimer": "Estimated IP network geolocation only; does not identify a physical device location or person's exact address.",
        "provider_name": "Python ipaddress + Reverse DNS",
        "raw_metadata": {
            "is_private": ip_obj.is_private,
            "is_loopback": ip_obj.is_loopback,
            "is_multicast": ip_obj.is_multicast,
            "is_reserved": ip_obj.is_reserved,
        },
    }

    provider_calls.append(
        ProviderCallRecord(
            module_name="ip",
            provider_name="Python ipaddress + PTR",
            status="completed",
            confidence=0.98,
            latency_ms=t.elapsed_ms(),
            normalized_data={"ip": str(ip_obj), "version": ip_obj.version, "is_public": is_public, "reverse_dns": rdns},
        )
    )

    if not is_public:
        warnings.append("IP address is in a private, loopback, or reserved range; external routing intelligence is not applicable.")
        return ModuleOutput(
            module_name="ip",
            status="completed",
            primary_record=record,
            provider_calls=provider_calls,
            entities=entities,
            warnings=warnings,
        )

    # Public network / ASN / estimated geo lookup
    gt = Timer()
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            if ipinfo_token:
                resp = await client.get(f"https://ipinfo.io/{ip_obj}", params={"token": ipinfo_token})
                if resp.status_code == 200:
                    d = resp.json()
                    org = d.get("org", "")
                    record["asn"] = org.split(" ")[0] if org.startswith("AS") else None
                    record["organization"] = org
                    record["isp"] = org
                    record["estimated_country"] = d.get("country")
                    record["estimated_region"] = d.get("region")
                    record["estimated_city"] = d.get("city")
                    record["provider_name"] += " + IPInfo"
                    provider_calls.append(
                        ProviderCallRecord(
                            module_name="ip",
                            provider_name="IPInfo API",
                            status="completed",
                            confidence=0.88,
                            latency_ms=gt.elapsed_ms(),
                            normalized_data={"asn": record["asn"], "org": org, "country": record["estimated_country"]},
                        )
                    )
            else:
                resp = await client.get(
                    f"http://ip-api.com/json/{ip_obj}",
                    params={"fields": "status,message,country,regionName,city,isp,org,as,query"},
                )
                if resp.status_code == 200:
                    d = resp.json()
                    if d.get("status") == "success":
                        as_field = d.get("as", "")
                        record["asn"] = as_field.split(" ")[0] if as_field else None
                        record["isp"] = d.get("isp")
                        record["organization"] = d.get("org")
                        record["estimated_country"] = d.get("country")
                        record["estimated_region"] = d.get("regionName")
                        record["estimated_city"] = d.get("city")
                        record["provider_name"] += " + IP-API"
                        provider_calls.append(
                            ProviderCallRecord(
                                module_name="ip",
                                provider_name="IP-API Public Network Intelligence",
                                status="completed",
                                confidence=0.82,
                                latency_ms=gt.elapsed_ms(),
                                normalized_data={"asn": record["asn"], "isp": record["isp"], "country": record["estimated_country"]},
                            )
                        )
                    else:
                        provider_calls.append(
                            ProviderCallRecord(
                                module_name="ip",
                                provider_name="IP-API Public Network Intelligence",
                                status="no_results",
                                confidence=0.0,
                                latency_ms=gt.elapsed_ms(),
                                error_message=d.get("message", "Lookup failed"),
                            )
                        )
    except Exception as exc:
        provider_calls.append(
            ProviderCallRecord(
                module_name="ip",
                provider_name="IP-API Public Network Intelligence",
                status="unavailable",
                confidence=0.0,
                latency_ms=gt.elapsed_ms(),
                error_message=str(exc)[:180],
            )
        )

    if abuseipdb_api_key:
        at = Timer()
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                ar = await client.get(
                    "https://api.abuseipdb.com/api/v2/check",
                    params={"ipAddress": str(ip_obj), "maxAgeInDays": "90"},
                    headers={"Key": abuseipdb_api_key, "Accept": "application/json"},
                )
            if ar.status_code == 200:
                ad = ar.json().get("data", {})
                score = ad.get("abuseConfidenceScore", 0)
                reports = ad.get("totalReports", 0)
                record["reputation_status"] = f"ABUSE_SCORE_{score}% ({reports} reports)"
                provider_calls.append(
                    ProviderCallRecord(
                        module_name="ip",
                        provider_name="AbuseIPDB",
                        status="completed",
                        confidence=0.9,
                        latency_ms=at.elapsed_ms(),
                        normalized_data={"abuse_score": score, "total_reports": reports},
                    )
                )
        except Exception as exc:
            provider_calls.append(
                ProviderCallRecord(
                    module_name="ip",
                    provider_name="AbuseIPDB",
                    status="failed",
                    confidence=0.0,
                    latency_ms=at.elapsed_ms(),
                    error_message=str(exc)[:180],
                )
            )
    else:
        unavailable_fields.append("abuseipdb_reputation")
        provider_calls.append(
            ProviderCallRecord(
                module_name="ip",
                provider_name="AbuseIPDB",
                status="unavailable",
                confidence=0.0,
                latency_ms=0,
                error_message="AbuseIPDB API key not configured.",
            )
        )

    entities.append(
        {
            "entity_type": "ip_network",
            "entity_value": f"{ip_obj} ({record['asn'] or 'ASN Unknown'})",
            "classification": "VERIFIED" if record["asn"] else "SOURCE-REPORTED",
            "matched_fields": ["ip_address", "asn", "isp"] if record["asn"] else ["ip_address"],
            "sources": ["Python ipaddress + PTR"] + (["IP-API / IPInfo"] if record["asn"] else []),
            "sources_independent": bool(record["asn"]),
            "rationale": "IP parsed and correlated with public ASN/network allocation.",
            "uncertainties": "Estimated geolocation reflects ISP/registry routing, not physical device location.",
            "confidence_score": 0.9 if record["asn"] else 0.75,
        }
    )

    return ModuleOutput(
        module_name="ip",
        status="completed",
        primary_record=record,
        provider_calls=provider_calls,
        entities=entities,
        warnings=warnings,
        unavailable_fields=unavailable_fields,
    )
