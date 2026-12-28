from __future__ import annotations

import asyncio
import re
import socket
import ssl
from typing import Any, Dict, List

import httpx

from app.modules.base import ModuleOutput, ProviderCallRecord, Timer
from app.modules.email_intel import _resolve_with_fallback

DOMAIN_REGEX = re.compile(r"^(?:[a-zA-Z0-9](?:[a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?\.)+[A-Za-z]{2,63}$")


def _inspect_tls(domain: str) -> Dict[str, Any]:
    ctx = ssl.create_default_context()
    try:
        with socket.create_connection((domain, 443), timeout=5.0) as sock:
            with ctx.wrap_socket(sock, server_hostname=domain) as ssock:
                cert = ssock.getpeercert()
                cipher = ssock.cipher()
                return {
                    "tls_supported": True,
                    "protocol_version": ssock.version(),
                    "cipher_suite": cipher[0] if cipher else None,
                    "subject": dict(x[0] for x in cert.get("subject", [])) if cert else {},
                    "issuer": dict(x[0] for x in cert.get("issuer", [])) if cert else {},
                    "not_before": cert.get("notBefore") if cert else None,
                    "not_after": cert.get("notAfter") if cert else None,
                }
    except Exception as exc:
        return {"tls_supported": False, "error": str(exc)[:180]}


async def run_domain_intelligence(identifier: str) -> ModuleOutput:
    t = Timer()
    domain = identifier.strip().lower().removeprefix("https://").removeprefix("http://").split("/")[0].split(":")[0]
    is_valid = bool(DOMAIN_REGEX.match(domain))

    provider_calls: List[ProviderCallRecord] = []
    entities: List[Dict[str, Any]] = []
    warnings: List[str] = []
    unavailable_fields: List[str] = []

    if not is_valid:
        provider_calls.append(
            ProviderCallRecord(
                module_name="domain",
                provider_name="DNS & RDAP Engine",
                status="failed",
                confidence=0.0,
                latency_ms=t.elapsed_ms(),
                error_category="INVALID_INPUT",
                error_message="Invalid domain format.",
            )
        )
        return ModuleOutput(
            module_name="domain",
            status="failed",
            primary_record={"domain": domain, "is_valid": False, "provider_name": "DNS & RDAP Engine"},
            provider_calls=provider_calls,
            warnings=["Invalid domain name syntax."],
        )

    a_rec, aaaa_rec, mx_rec, ns_rec, txt_rec, tls_info = await asyncio.gather(
        asyncio.to_thread(_resolve_with_fallback, domain, "A"),
        asyncio.to_thread(_resolve_with_fallback, domain, "AAAA"),
        asyncio.to_thread(_resolve_with_fallback, domain, "MX"),
        asyncio.to_thread(_resolve_with_fallback, domain, "NS"),
        asyncio.to_thread(_resolve_with_fallback, domain, "TXT"),
        asyncio.to_thread(_inspect_tls, domain),
    )

    provider_calls.append(
        ProviderCallRecord(
            module_name="domain",
            provider_name="DNS & TLS Inspector",
            status="completed" if (a_rec or ns_rec or mx_rec) else "no_results",
            confidence=0.95 if (a_rec or ns_rec) else 0.5,
            latency_ms=t.elapsed_ms(),
            source_url=f"dns://{domain}",
            normalized_data={"a": a_rec, "aaaa": aaaa_rec, "mx": mx_rec, "ns": ns_rec, "tls_supported": tls_info.get("tls_supported")},
        )
    )

    rdap_info: Dict[str, Any] = {}
    rt = Timer()
    rdap_url = f"https://rdap.org/domain/{domain}"
    try:
        async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
            r = await client.get(rdap_url, headers={"User-Agent": "ISTARON-Intelligence/1.0"})
        if r.status_code == 200:
            raw_rdap = r.json()
            events = {ev.get("eventAction"): ev.get("eventDate") for ev in raw_rdap.get("events", []) if isinstance(ev, dict)}
            rdap_info = {
                "ldhName": raw_rdap.get("ldhName"),
                "status": raw_rdap.get("status", []),
                "registration_date": events.get("registration"),
                "expiration_date": events.get("expiration"),
                "last_changed": events.get("last changed"),
                "handle": raw_rdap.get("handle"),
            }
            provider_calls.append(
                ProviderCallRecord(
                    module_name="domain",
                    provider_name="RDAP.org Public Registry",
                    status="completed",
                    confidence=0.9,
                    latency_ms=rt.elapsed_ms(),
                    http_status=200,
                    source_url=rdap_url,
                    normalized_data=rdap_info,
                )
            )
        else:
            provider_calls.append(
                ProviderCallRecord(
                    module_name="domain",
                    provider_name="RDAP.org Public Registry",
                    status="no_results" if r.status_code == 404 else "unavailable",
                    confidence=0.0,
                    latency_ms=rt.elapsed_ms(),
                    http_status=r.status_code,
                    source_url=rdap_url,
                    error_category="RATE_LIMITED" if r.status_code == 429 else "UPSTREAM_ERROR",
                    error_message=f"HTTP {r.status_code}",
                )
            )
    except httpx.TimeoutException:
        provider_calls.append(
            ProviderCallRecord(
                module_name="domain",
                provider_name="RDAP.org Public Registry",
                status="unavailable",
                confidence=0.0,
                latency_ms=rt.elapsed_ms(),
                source_url=rdap_url,
                error_category="TIMEOUT",
                error_message="RDAP lookup timed out.",
            )
        )
    except Exception as exc:
        provider_calls.append(
            ProviderCallRecord(
                module_name="domain",
                provider_name="RDAP.org Public Registry",
                status="unavailable",
                confidence=0.0,
                latency_ms=rt.elapsed_ms(),
                source_url=rdap_url,
                error_category="NETWORK_ERROR",
                error_message=str(exc)[:180],
            )
        )

    ct_refs: List[Dict[str, Any]] = []
    ct_timer = Timer()
    ct_url = f"https://crt.sh/?q={domain}&output=json"
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            cr = await client.get(
                "https://crt.sh/",
                params={"q": domain, "output": "json"},
                headers={"User-Agent": "ISTARON-Intelligence/1.0"},
            )
        if cr.status_code == 200 and cr.text.strip().startswith("["):
            items = cr.json()[:8]
            ct_refs = [
                {
                    "id": item.get("id"),
                    "common_name": item.get("common_name"),
                    "issuer_name": item.get("issuer_name"),
                    "not_after": item.get("not_after"),
                }
                for item in items
                if isinstance(item, dict)
            ]
            provider_calls.append(
                ProviderCallRecord(
                    module_name="domain",
                    provider_name="crt.sh Certificate Transparency",
                    status="completed" if ct_refs else "no_results",
                    confidence=0.88 if ct_refs else 0.0,
                    latency_ms=ct_timer.elapsed_ms(),
                    http_status=200,
                    source_url=ct_url,
                    normalized_data={"certificate_count": len(ct_refs)},
                )
            )
        else:
            provider_calls.append(
                ProviderCallRecord(
                    module_name="domain",
                    provider_name="crt.sh Certificate Transparency",
                    status="unavailable",
                    confidence=0.0,
                    latency_ms=ct_timer.elapsed_ms(),
                    http_status=cr.status_code,
                    source_url=ct_url,
                    error_category="RATE_LIMITED" if cr.status_code == 429 else "UPSTREAM_ERROR",
                    error_message=f"HTTP {cr.status_code}",
                )
            )
    except Exception as exc:
        provider_calls.append(
            ProviderCallRecord(
                module_name="domain",
                provider_name="crt.sh Certificate Transparency",
                status="unavailable",
                confidence=0.0,
                latency_ms=ct_timer.elapsed_ms(),
                source_url=ct_url,
                error_category="NETWORK_ERROR",
                error_message=str(exc)[:180],
            )
        )

    has_spf = any(t_item.lower().startswith("v=spf1") for t_item in txt_rec)
    security_posture = "TLS_ENABLED" if tls_info.get("tls_supported") else "NO_TLS_ON_443"
    if has_spf:
        security_posture += " + SPF_PRESENT"

    entities.append(
        {
            "entity_type": "domain",
            "entity_value": domain,
            "classification": "VERIFIED" if (a_rec or ns_rec or rdap_info) else "UNVERIFIED",
            "matched_fields": ["dns_records", "tls_certificate" if tls_info.get("tls_supported") else "domain_syntax"],
            "sources": ["DNS & TLS Inspector"] + (["RDAP.org Public Registry"] if rdap_info else []),
            "sources_independent": bool(rdap_info),
            "rationale": "Live DNS resolution (with public resolver fallback) and public RDAP/TLS verification.",
            "uncertainties": "WHOIS privacy redaction may obscure registrant contact details.",
            "confidence_score": 0.94 if (a_rec or rdap_info) else 0.6,
        }
    )

    overall_status = "completed" if (a_rec or ns_rec or mx_rec or rdap_info or ct_refs) else "no_results"
    return ModuleOutput(
        module_name="domain",
        status=overall_status,
        primary_record={
            "domain": domain,
            "is_valid": True,
            "a_records": a_rec,
            "aaaa_records": aaaa_rec,
            "mx_records": mx_rec,
            "ns_records": ns_rec,
            "txt_records": txt_rec[:10],
            "rdap_info": rdap_info,
            "tls_info": tls_info,
            "ct_references": ct_refs,
            "security_posture": security_posture,
            "provider_name": "DNS + TLS + RDAP.org + crt.sh",
        },
        provider_calls=provider_calls,
        entities=entities,
        warnings=warnings,
        unavailable_fields=unavailable_fields,
    )
