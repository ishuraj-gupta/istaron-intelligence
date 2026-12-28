from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

import httpx

from app.modules.base import ModuleOutput, ProviderCallRecord, Timer

UPI_REGEX = re.compile(r"^[a-zA-Z0-9._\-]{2,256}@[a-zA-Z0-9]{2,64}$")
IFSC_REGEX = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")

PSP_HANDLE_MAP: Dict[str, Dict[str, str]] = {
    "okicici": {"psp": "Google Pay", "bank": "ICICI Bank"},
    "okhdfcbank": {"psp": "Google Pay", "bank": "HDFC Bank"},
    "oksbi": {"psp": "Google Pay", "bank": "State Bank of India"},
    "okaxis": {"psp": "Google Pay", "bank": "Axis Bank"},
    "ybl": {"psp": "PhonePe", "bank": "YES Bank"},
    "ibl": {"psp": "PhonePe", "bank": "ICICI Bank"},
    "axl": {"psp": "PhonePe", "bank": "Axis Bank"},
    "paytm": {"psp": "Paytm Payments", "bank": "Paytm Partner Bank"},
    "ptyes": {"psp": "Paytm", "bank": "YES Bank"},
    "pthdfc": {"psp": "Paytm", "bank": "HDFC Bank"},
    "apl": {"psp": "Amazon Pay", "bank": "Axis Bank"},
    "upi": {"psp": "BHIM / NPCI", "bank": "NPCI Common Handle"},
    "icici": {"psp": "iMobile Pay", "bank": "ICICI Bank"},
    "sbi": {"psp": "YONO SBI", "bank": "State Bank of India"},
}


async def run_upi_intelligence(identifier: str, ifsc_code: Optional[str] = None) -> ModuleOutput:
    t = Timer()
    upi = identifier.strip().lower()
    syntax_valid = bool(UPI_REGEX.match(upi))
    handle = upi.split("@", 1)[1] if ("@" in upi and syntax_valid) else None
    psp_info = PSP_HANDLE_MAP.get(handle or "", {})

    provider_calls: List[ProviderCallRecord] = []
    entities: List[Dict[str, Any]] = []
    warnings: List[str] = []
    unavailable_fields: List[str] = ["bank_account_number", "account_balance", "transaction_history"]

    ifsc_meta: Dict[str, Any] = {}
    cleaned_ifsc = (ifsc_code or "").strip().upper()
    if cleaned_ifsc and IFSC_REGEX.match(cleaned_ifsc):
        it = Timer()
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                r = await client.get(f"https://ifsc.razorpay.com/{cleaned_ifsc}")
            if r.status_code == 200:
                ifsc_meta = r.json()
                provider_calls.append(
                    ProviderCallRecord(
                        module_name="upi",
                        provider_name="Razorpay Open IFSC API",
                        status="completed",
                        confidence=0.96,
                        latency_ms=it.elapsed_ms(),
                        normalized_data={"bank": ifsc_meta.get("BANK"), "branch": ifsc_meta.get("BRANCH"), "city": ifsc_meta.get("CITY")},
                    )
                )
        except Exception as exc:
            provider_calls.append(
                ProviderCallRecord(
                    module_name="upi",
                    provider_name="Razorpay Open IFSC API",
                    status="unavailable",
                    confidence=0.0,
                    latency_ms=it.elapsed_ms(),
                    error_message=str(exc)[:180],
                )
            )

    provider_calls.append(
        ProviderCallRecord(
            module_name="upi",
            provider_name="UPI Syntax & PSP Handle Registry",
            status="completed" if syntax_valid else "failed",
            confidence=0.9 if (syntax_valid and psp_info) else (0.7 if syntax_valid else 0.0),
            latency_ms=t.elapsed_ms(),
            normalized_data={"syntax_valid": syntax_valid, "handle": handle, "psp": psp_info.get("psp")},
        )
    )

    if syntax_valid and psp_info:
        entities.append(
            {
                "entity_type": "financial_psp",
                "entity_value": f"{psp_info['psp']} ({psp_info['bank']})",
                "classification": "VERIFIED",
                "matched_fields": ["upi_psp_handle"],
                "sources": ["UPI Syntax & PSP Handle Registry"],
                "sources_independent": True,
                "rationale": f"Handle '@{handle}' maps to {psp_info['psp']} via {psp_info['bank']}.",
                "uncertainties": "Does not confirm VPA registration status or account holder identity.",
                "confidence_score": 0.88,
            }
        )

    if not syntax_valid:
        warnings.append("Invalid UPI VPA syntax (expected format: identifier@handle).")

    return ModuleOutput(
        module_name="upi",
        status="completed" if syntax_valid else "failed",
        primary_record={
            "upi_id": upi,
            "syntax_valid": syntax_valid,
            "handle": handle,
            "psp_provider": psp_info.get("psp"),
            "bank_name": ifsc_meta.get("BANK") or psp_info.get("bank"),
            "ifsc_code": cleaned_ifsc or None,
            "ifsc_metadata": ifsc_meta,
            "merchant_verification": "UNAVAILABLE (requires NPCI/PSP merchant verification API)",
            "provider_name": "UPI PSP Registry" + (" + Razorpay IFSC" if ifsc_meta else ""),
            "privacy_notice": "ISTARON never accesses bank accounts, balances, OTPs, or transaction histories.",
        },
        provider_calls=provider_calls,
        entities=entities,
        warnings=warnings,
        unavailable_fields=unavailable_fields,
    )
