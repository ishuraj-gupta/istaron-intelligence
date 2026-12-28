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
                error_category="INVALID_INPUT",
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
        "geolocation_disclaimer": "Approximate IP network geolocation only; does NOT identify a physical device location or person's exact address.",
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
            source_url="local://ipaddress",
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

    # Resilient public network / ASN / estimated geo lookup with HTTPS fallback chain
    async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
        geo_resolved = False

        if ipinfo_token:
            gt = Timer()
            url = f"https://ipinfo.io/{ip_obj}"
            try:
                resp = await client.get(url, params={"token": ipinfo_token})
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
                    geo_resolved = True
                    provider_calls.append(
                        ProviderCallRecord(
                            module_name="ip",
                            provider_name="IPInfo API",
                            status="completed",
                            confidence=0.88,
                            latency_ms=gt.elapsed_ms(),
                            http_status=200,
                            source_url=url,
                            normalized_data={"asn": record["asn"], "org": org, "country": record["estimated_country"]},
                        )
                    )
                else:
                    provider_calls.append(
                        ProviderCallRecord(
                            module_name="ip",
                            provider_name="IPInfo API",
                            status="unavailable",
                            confidence=0.0,
                            latency_ms=gt.elapsed_ms(),
                            http_status=resp.status_code,
                            source_url=url,
                            error_category="AUTHENTICATION_FAILED" if resp.status_code in (401, 403) else "RATE_LIMITED" if resp.status_code == 429 else "UPSTREAM_ERROR",
                            error_message=f"HTTP {resp.status_code}",
                        )
                    )
            except Exception as exc:
                provider_calls.append(
                    ProviderCallRecord(
                        module_name="ip",
                        provider_name="IPInfo API",
                        status="unavailable",
                        confidence=0.0,
                        latency_ms=gt.elapsed_ms(),
                        source_url=url,
                        error_category="NETWORK_ERROR",
                        error_message=str(exc)[:180],
                    )
                )

        if not geo_resolved:
            # 1) ipwho.is (HTTPS, no key required)
            gt = Timer()
            url = f"https://ipwho.is/{ip_obj}"
            try:
                resp = await client.get(url, headers={"User-Agent": "ISTARON-Intelligence/1.0"})
                if resp.status_code == 200:
                    d = resp.json()
                    if d.get("success"):
                        conn = d.get("connection") or {}
                        record["asn"] = f"AS{conn['asn']}" if conn.get("asn") else None
                        record["isp"] = conn.get("isp")
                        record["organization"] = conn.get("org")
                        record["estimated_country"] = d.get("country")
                        record["estimated_region"] = d.get("region")
                        record["estimated_city"] = d.get("city")
                        record["provider_name"] += " + ipwho.is"
                        geo_resolved = True
                        provider_calls.append(
                            ProviderCallRecord(
                                module_name="ip",
                                provider_name="ipwho.is Public IP API",
                                status="completed",
                                confidence=0.84,
                                latency_ms=gt.elapsed_ms(),
                                http_status=200,
                                source_url=url,
                                normalized_data={"asn": record["asn"], "isp": record["isp"], "country": record["estimated_country"]},
                            )
                        )
            except Exception:
                pass

        if not geo_resolved:
            # 2) Fallback: ip-api.com
            gt = Timer()
            url = f"http://ip-api.com/json/{ip_obj}"
            try:
                resp = await client.get(url, params={"fields": "status,message,country,regionName,city,isp,org,as,query"})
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
                        geo_resolved = True
                        provider_calls.append(
                            ProviderCallRecord(
                                module_name="ip",
                                provider_name="IP-API Public Network Intelligence",
                                status="completed",
                                confidence=0.82,
                                latency_ms=gt.elapsed_ms(),
                                http_status=200,
                                source_url=url,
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
                                http_status=200,
                                source_url=url,
                                error_message=d.get("message", "Lookup returned no results"),
                            )
                        )
                else:
                    provider_calls.append(
                        ProviderCallRecord(
                            module_name="ip",
                            provider_name="IP-API Public Network Intelligence",
                            status="unavailable",
                            confidence=0.0,
                            latency_ms=gt.elapsed_ms(),
                            http_status=resp.status_code,
                            source_url=url,
                            error_category="RATE_LIMITED" if resp.status_code == 429 else "UPSTREAM_ERROR",
                            error_message=f"HTTP {resp.status_code}",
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
                        source_url=url,
                        error_category="NETWORK_ERROR",
                        error_message=str(exc)[:180],
                    )
                )

        if not geo_resolved:
            # 3) Fallback: ARIN RDAP IP registry
            rt = Timer()
            url = f"https://rdap.arin.net/registry/ip/{ip_obj}"
            try:
                resp = await client.get(url, headers={"User-Agent": "ISTARON-Intelligence/1.0"})
                if resp.status_code == 200:
                    d = resp.json()
                    record["organization"] = d.get("name") or record["organization"]
                    record["estimated_country"] = d.get("country") or record["estimated_country"]
                    record["provider_name"] += " + ARIN RDAP"
                    provider_calls.append(
                        ProviderCallRecord(
                            module_name="ip",
                            provider_name="ARIN RDAP IP Registry",
                            status="completed",
                            confidence=0.85,
                            latency_ms=rt.elapsed_ms(),
                            http_status=200,
                            source_url=url,
                            normalized_data={"name": d.get("name"), "country": d.get("country")},
                        )
                    )
            except Exception:
                pass

        if abuseipdb_api_key:
            at = Timer()
            url = "https://api.abuseipdb.com/api/v2/check"
            try:
                ar = await client.get(
                    url,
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
                            http_status=200,
                            source_url=url,
                            normalized_data={"abuse_score": score, "total_reports": reports},
                        )
                    )
                else:
                    provider_calls.append(
                        ProviderCallRecord(
                            module_name="ip",
                            provider_name="AbuseIPDB",
                            status="unavailable",
                            confidence=0.0,
                            latency_ms=at.elapsed_ms(),
                            http_status=ar.status_code,
                            source_url=url,
                            error_category="AUTHENTICATION_FAILED" if ar.status_code in (401, 403) else "RATE_LIMITED" if ar.status_code == 429 else "UPSTREAM_ERROR",
                            error_message=f"HTTP {ar.status_code}",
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
                        source_url=url,
                        error_category="NETWORK_ERROR",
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
                    error_category="NOT_CONFIGURED",
                    error_message="AbuseIPDB API key not configured.",
                )
            )

    entities.append(
        {
            "entity_type": "ip_network",
            "entity_value": f"{ip_obj} ({record['asn'] or record['organization'] or 'ASN Unknown'})",
            "classification": "VERIFIED" if (record["asn"] or record["organization"]) else "SOURCE-REPORTED",
            "matched_fields": ["ip_address", "asn", "isp"] if record["asn"] else ["ip_address"],
            "sources": ["Python ipaddress + PTR"] + (["Public IP / RDAP Lookup"] if (record["asn"] or record["organization"]) else []),
            "sources_independent": bool(record["asn"] or record["organization"]),
            "rationale": "IP parsed and correlated with public ASN/network allocation.",
            "uncertainties": "Approximate geolocation reflects ISP/registry routing, NOT physical device location.",
            "confidence_score": 0.9 if (record["asn"] or record["organization"]) else 0.75,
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
