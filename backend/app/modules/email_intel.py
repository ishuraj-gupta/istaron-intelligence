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
FALLBACK_NAMESERVERS = ["1.1.1.1", "8.8.8.8", "9.9.9.9"]


def _resolve_with_fallback(qname: str, rtype: str) -> List[str]:
    # Try system resolver first, then fallback public resolvers for container reliability
    for nameservers in (None, FALLBACK_NAMESERVERS):
        try:
            resolver = dns.resolver.Resolver(configure=(nameservers is None))
            if nameservers:
                resolver.nameservers = nameservers
            resolver.timeout = 2.5
            resolver.lifetime = 4.0
            answers = resolver.resolve(qname, rtype)
            if rtype == "TXT":
                return [b"".join(r.strings).decode("utf-8", errors="ignore") for r in answers]
            if rtype == "MX":
                return [f"{r.preference} {str(r.exchange).rstrip('.')}" for r in sorted(answers, key=lambda x: x.preference)]
            return [str(r).rstrip(".") for r in answers]
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
            return []
        except Exception:
            continue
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
                error_category="INVALID_INPUT",
                error_message="Invalid email format.",
                source_url="dns://public-resolver",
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
        asyncio.to_thread(_resolve_with_fallback, domain, "MX"),
        asyncio.to_thread(_resolve_with_fallback, domain, "TXT"),
        asyncio.to_thread(_resolve_with_fallback, f"_dmarc.{domain}", "TXT"),
    )

    spf_record = next((txt for txt in txt_records if txt.lower().startswith("v=spf1")), None)
    dmarc_record = next((txt for txt in dmarc_records if txt.lower().startswith("v=dmarc1")), None)

    dkim_results = await asyncio.gather(
        *[asyncio.to_thread(_resolve_with_fallback, f"{sel}._domainkey.{domain}", "TXT") for sel in COMMON_DKIM_SELECTORS[:5]]
    )
    dkim_found = [
        sel for sel, res in zip(COMMON_DKIM_SELECTORS[:5], dkim_results)
        if any("v=dkim1" in r.lower() or "k=rsa" in r.lower() for r in res)
    ]

    dkim_status = f"FOUND ({', '.join(dkim_found)})" if dkim_found else "NOT_DETECTED_ON_COMMON_SELECTORS"

    score = sum([bool(mx_records), bool(spf_record), bool(dmarc_record), bool(dkim_found)])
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
            status="completed" if (mx_records or txt_records) else "no_results",
            confidence=0.92 if mx_records else 0.5,
            latency_ms=t.elapsed_ms(),
            source_url=f"dns://{domain}",
            limitations="Mailbox existence is not probed via SMTP VRFY/RCPT to respect anti-abuse policies.",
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
            "rationale": "Domain extracted from email and queried via live DNS MX/TXT records (with public resolver fallback).",
            "uncertainties": "Does not confirm mailbox existence or ownership. No passwords or private messages are accessed.",
            "confidence_score": 0.92 if mx_records else 0.55,
        }
    )

    breach_status = "UNAVAILABLE"
    breach_count = None
    if hibp_api_key:
        ht = Timer()
        hibp_url = f"https://haveibeenpwned.com/api/v3/breachedaccount/{email}"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    hibp_url,
                    headers={"hibp-api-key": hibp_api_key, "user-agent": "ISTARON-Intelligence"},
                    params={"truncateResponse": "true"},
                )
            if resp.status_code == 200:
                breaches = resp.json()
                breach_count = len(breaches)
                breach_status = "BREACHES_FOUND"
                p_status, err_cat = "completed", None
            elif resp.status_code == 404:
                breach_count = 0
                breach_status = "NO_KNOWN_BREACHES"
                p_status, err_cat = "no_results", None
            elif resp.status_code in (401, 403):
                breach_status = "AUTHENTICATION_FAILED"
                p_status, err_cat = "unavailable", "AUTHENTICATION_FAILED"
            elif resp.status_code == 429:
                breach_status = "RATE_LIMITED"
                p_status, err_cat = "unavailable", "RATE_LIMITED"
            else:
                breach_status = f"HTTP_{resp.status_code}"
                p_status, err_cat = "failed", "UPSTREAM_ERROR"
            provider_calls.append(
                ProviderCallRecord(
                    module_name="email",
                    provider_name="Have I Been Pwned API",
                    status=p_status,
                    confidence=0.9 if resp.status_code in (200, 404) else 0.0,
                    latency_ms=ht.elapsed_ms(),
                    http_status=resp.status_code,
                    source_url=hibp_url,
                    error_category=err_cat,
                    normalized_data={"breach_status": breach_status, "breach_count": breach_count},
                )
            )
        except httpx.TimeoutException:
            provider_calls.append(
                ProviderCallRecord(
                    module_name="email",
                    provider_name="Have I Been Pwned API",
                    status="unavailable",
                    confidence=0.0,
                    latency_ms=ht.elapsed_ms(),
                    source_url=hibp_url,
                    error_category="TIMEOUT",
                    error_message="HIBP request timed out.",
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
                    source_url=hibp_url,
                    error_category="NETWORK_ERROR",
                    error_message=str(exc)[:180],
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
                error_category="NOT_CONFIGURED",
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
