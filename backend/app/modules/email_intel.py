from __future__ import annotations

import asyncio
import hashlib
import re
from typing import Any, Dict, List

import dns.resolver
import httpx

from app.modules.base import ModuleOutput, ProviderCallRecord, Timer

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
COMMON_DKIM_SELECTORS = ["default", "google", "selector1", "selector2", "k1", "mail", "s1"]


def _resolve_dns_txt(qname: str) -> List[str]:
    resolver = dns.resolver.Resolver()
    resolver.lifetime = 4.0
    try:
        answers = resolver.resolve(qname, "TXT")
        return [b"".join(r.strings).decode("utf-8", errors="ignore") for r in answers]
    except Exception:
        return []


def _resolve_dns_mx(domain: str) -> List[str]:
    resolver = dns.resolver.Resolver()
    resolver.lifetime = 4.0
    try:
        answers = resolver.resolve(domain, "MX")
        return [f"{r.preference} {str(r.exchange).rstrip('.')}" for r in sorted(answers, key=lambda x: x.preference)]
    except Exception:
        return []


async def run_email_intelligence(identifier: str, hibp_api_key: str = "") -> ModuleOutput:
    t = Timer()
    email = identifier.strip()
    format_valid = bool(EMAIL_REGEX.match(email))
    domain = email.split("@", 1)[1].lower() if ("@" in email and format_valid) else None

    provider_calls: List[ProviderCallRecord] = []
    entities: List[Dict[str, Any]] = []
    warnings: List[str] = []
    unavailable_fields: List[str] = []

    if not format_valid or not domain:
        provider_calls.append(
            ProviderCallRecord(
                module_name="email",
                provider_name="Email Syntax & DNS Engine",
                status="failed",
                confidence=0.0,
                latency_ms=t.elapsed_ms(),
                error_message="Invalid email format.",
            )
        )
        return ModuleOutput(
            module_name="email",
            status="failed",
            primary_record={
                "email_address": email,
                "format_valid": False,
                "domain": None,
                "mx_records": [],
                "spf_record": None,
                "dkim_status": "UNAVAILABLE",
                "dmarc_record": None,
                "breach_check_status": "UNAVAILABLE",
                "risk_classification": "INVALID",
                "provider_name": "Email Syntax & DNS Engine",
            },
            provider_calls=provider_calls,
            warnings=["Invalid email syntax."],
        )

    mx_records, txt_records, dmarc_records = await asyncio.gather(
        asyncio.to_thread(_resolve_dns_mx, domain),
        asyncio.to_thread(_resolve_dns_txt, domain),
        asyncio.to_thread(_resolve_dns_txt, f"_dmarc.{domain}"),
    )

    spf_record = next((txt for txt in txt_records if txt.lower().startswith("v=spf1")), None)
    dmarc_record = next((txt for txt in dmarc_records if txt.lower().startswith("v=dmarc1")), None)

    dkim_found: List[str] = []
    for sel in COMMON_DKIM_SELECTORS[:4]:
        res = await asyncio.to_thread(_resolve_dns_txt, f"{sel}._domainkey.{domain}")
        if any("v=dkim1" in r.lower() or "k=rsa" in r.lower() for r in res):
            dkim_found.append(sel)

    dkim_status = f"FOUND ({', '.join(dkim_found)})" if dkim_found else "NOT_DETECTED_ON_COMMON_SELECTORS"

    score = 0
    if mx_records:
        score += 1
    if spf_record:
        score += 1
    if dmarc_record:
        score += 1
    if dkim_found:
        score += 1

    if score >= 3:
        security_assessment = "STRONG_EMAIL_AUTHENTICATION"
        risk_classification = "LOW"
    elif score >= 1:
        security_assessment = "PARTIAL_EMAIL_AUTHENTICATION"
        risk_classification = "MEDIUM"
    else:
        security_assessment = "WEAK_OR_NO_MX_CONFIGURATION"
        risk_classification = "HIGH"

    provider_calls.append(
        ProviderCallRecord(
            module_name="email",
            provider_name="DNS / SPF / DKIM / DMARC Resolver",
            status="completed",
            confidence=0.92 if mx_records else 0.65,
            latency_ms=t.elapsed_ms(),
            normalized_data={
                "domain": domain,
                "mx_count": len(mx_records),
                "has_spf": bool(spf_record),
                "has_dmarc": bool(dmarc_record),
                "dkim_selectors": dkim_found,
            },
        )
    )

    entities.append(
        {
            "entity_type": "email_domain",
            "entity_value": domain,
            "classification": "VERIFIED" if mx_records else "UNVERIFIED",
            "matched_fields": ["domain", "mx_records"] if mx_records else ["domain"],
            "sources": ["DNS / SPF / DKIM / DMARC Resolver"],
            "sources_independent": True,
            "rationale": "Domain extracted from email and queried via live DNS MX/TXT records.",
            "uncertainties": "Mailbox existence is not probed via SMTP VRFY/RCPT to respect anti-abuse policies.",
            "confidence_score": 0.92 if mx_records else 0.55,
        }
    )

    breach_status = "UNAVAILABLE"
    breach_count = None
    if hibp_api_key:
        ht = Timer()
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"https://haveibeenpwned.com/api/v3/breachedaccount/{email}",
                    headers={"hibp-api-key": hibp_api_key, "user-agent": "ISTARON-Intelligence"},
                    params={"truncateResponse": "true"},
                )
            if resp.status_code == 200:
                breaches = resp.json()
                breach_count = len(breaches)
                breach_status = "BREACHES_FOUND"
            elif resp.status_code == 404:
                breach_count = 0
                breach_status = "NO_KNOWN_BREACHES"
            else:
                breach_status = f"HTTP_{resp.status_code}"
            provider_calls.append(
                ProviderCallRecord(
                    module_name="email",
                    provider_name="Have I Been Pwned API",
                    status="completed" if resp.status_code in (200, 404) else "failed",
                    confidence=0.9 if resp.status_code in (200, 404) else 0.0,
                    latency_ms=ht.elapsed_ms(),
                    normalized_data={"breach_status": breach_status, "breach_count": breach_count},
                )
            )
        except Exception as exc:
            provider_calls.append(
                ProviderCallRecord(
                    module_name="email",
                    provider_name="Have I Been Pwned API",
                    status="failed",
                    confidence=0.0,
                    latency_ms=ht.elapsed_ms(),
                    error_message=str(exc),
                )
            )
    else:
        unavailable_fields.append("breach_notification_history")
        provider_calls.append(
            ProviderCallRecord(
                module_name="email",
                provider_name="Have I Been Pwned API",
                status="unavailable",
                confidence=0.0,
                latency_ms=0,
                error_message="HIBP API key not configured.",
            )
        )
        warnings.append("Authorized breach-notification check unavailable (HIBP API key not configured).")

    record = {
        "email_address": email,
        "format_valid": format_valid,
        "domain": domain,
        "mx_records": mx_records,
        "spf_record": spf_record,
        "dkim_status": dkim_status,
        "dmarc_record": dmarc_record,
        "breach_check_status": breach_status,
        "breach_count": breach_count,
        "security_assessment": security_assessment,
        "risk_classification": risk_classification,
        "provider_name": "DNS Resolver" + (" + HIBP" if hibp_api_key else ""),
        "raw_metadata": {
            "email_sha256": hashlib.sha256(email.lower().encode("utf-8")).hexdigest(),
        },
    }

    return ModuleOutput(
        module_name="email",
        status="completed",
        primary_record=record,
        provider_calls=provider_calls,
        entities=entities,
        warnings=warnings,
        unavailable_fields=unavailable_fields,
    )
