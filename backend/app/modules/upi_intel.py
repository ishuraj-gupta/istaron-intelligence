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
    "ptaxis": {"psp": "Paytm", "bank": "Axis Bank"},
    "ptsbi": {"psp": "Paytm", "bank": "State Bank of India"},
    "apl": {"psp": "Amazon Pay", "bank": "Axis Bank"},
    "rapl": {"psp": "Amazon Pay", "bank": "RBL Bank"},
    "upi": {"psp": "BHIM / NPCI", "bank": "NPCI Common Handle"},
    "icici": {"psp": "iMobile Pay", "bank": "ICICI Bank"},
    "sbi": {"psp": "YONO SBI", "bank": "State Bank of India"},
    "hdfcbank": {"psp": "HDFC PayZapp", "bank": "HDFC Bank"},
    "kotak": {"psp": "Kotak811 / Mobile", "bank": "Kotak Mahindra Bank"},
    "indus": {"psp": "IndusMobile", "bank": "IndusInd Bank"},
    "federal": {"psp": "FedMobile", "bank": "Federal Bank"},
    "barodampay": {"psp": "bob World", "bank": "Bank of Baroda"},
    "cnrb": {"psp": "Canara ai1", "bank": "Canara Bank"},
    "pnb": {"psp": "PNB One", "bank": "Punjab National Bank"},
    "boi": {"psp": "BOI Mobile", "bank": "Bank of India"},
    "uboi": {"psp": "Vyom", "bank": "Union Bank of India"},
    "fam": {"psp": "FamPay", "bank": "IDFC FIRST Bank"},
    "freecharge": {"psp": "Freecharge", "bank": "Axis Bank"},
    "jio": {"psp": "JioPay", "bank": "Jio Payments Bank"},
    "airtel": {"psp": "Airtel Thanks", "bank": "Airtel Payments Bank"},
    "sliceaxis": {"psp": "slice", "bank": "Axis Bank"},
    "naviaxis": {"psp": "Navi UPI", "bank": "Axis Bank"},
    "waicici": {"psp": "WhatsApp Pay", "bank": "ICICI Bank"},
    "wahdfcbank": {"psp": "WhatsApp Pay", "bank": "HDFC Bank"},
    "wasbi": {"psp": "WhatsApp Pay", "bank": "State Bank of India"},
    "waaxis": {"psp": "WhatsApp Pay", "bank": "Axis Bank"},
}


async def run_upi_intelligence(identifier: str, ifsc_code: Optional[str] = None) -> ModuleOutput:
    t = Timer()
    raw = identifier.strip()
    is_standalone_ifsc = bool(IFSC_REGEX.match(raw.upper())) and "@" not in raw
    upi = raw.lower()
    syntax_valid = bool(UPI_REGEX.match(upi))
    handle = upi.split("@", 1)[1] if ("@" in upi and syntax_valid) else None
    psp_info = PSP_HANDLE_MAP.get(handle or "", {})

    provider_calls: List[ProviderCallRecord] = []
    entities: List[Dict[str, Any]] = []
    warnings: List[str] = []
    unavailable_fields: List[str] = ["bank_account_number", "account_balance", "transaction_history", "account_credentials"]

    ifsc_meta: Dict[str, Any] = {}
    cleaned_ifsc = raw.upper() if is_standalone_ifsc else (ifsc_code or "").strip().upper()
    if cleaned_ifsc and IFSC_REGEX.match(cleaned_ifsc):
        it = Timer()
        ifsc_url = f"https://ifsc.razorpay.com/{cleaned_ifsc}"
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                r = await client.get(ifsc_url)
            if r.status_code == 200:
                ifsc_meta = r.json()
                provider_calls.append(
                    ProviderCallRecord(
                        module_name="upi",
                        provider_name="Razorpay Open IFSC API",
                        status="completed",
                        confidence=0.96,
                        latency_ms=it.elapsed_ms(),
                        http_status=200,
                        source_url=ifsc_url,
                        normalized_data={"bank": ifsc_meta.get("BANK"), "branch": ifsc_meta.get("BRANCH"), "city": ifsc_meta.get("CITY")},
                    )
                )
            elif r.status_code == 404:
                provider_calls.append(
                    ProviderCallRecord(
                        module_name="upi",
                        provider_name="Razorpay Open IFSC API",
                        status="no_results",
                        confidence=0.0,
                        latency_ms=it.elapsed_ms(),
                        http_status=404,
                        source_url=ifsc_url,
                        error_message="IFSC code not found in Razorpay directory.",
                    )
                )
            else:
                provider_calls.append(
                    ProviderCallRecord(
                        module_name="upi",
                        provider_name="Razorpay Open IFSC API",
                        status="unavailable",
                        confidence=0.0,
                        latency_ms=it.elapsed_ms(),
                        http_status=r.status_code,
                        source_url=ifsc_url,
                        error_category="UPSTREAM_ERROR",
                        error_message=f"HTTP {r.status_code}",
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
                    source_url=ifsc_url,
                    error_category="NETWORK_ERROR",
                    error_message=str(exc)[:180],
                )
            )

    if is_standalone_ifsc:
        if ifsc_meta:
            entities.append(
                {
                    "entity_type": "bank_branch",
                    "entity_value": f"{ifsc_meta.get('BANK')} — {ifsc_meta.get('BRANCH')} ({cleaned_ifsc})",
                    "classification": "VERIFIED",
                    "matched_fields": ["ifsc_code"],
                    "sources": ["Razorpay Open IFSC API"],
                    "sources_independent": True,
                    "rationale": f"Verified IFSC {cleaned_ifsc} in public Razorpay/RBI IFSC directory.",
                    "uncertainties": "Branch metadata does not identify any customer account.",
                    "confidence_score": 0.96,
                }
            )
        status_out = "completed" if ifsc_meta else "no_results"
    else:
        provider_calls.append(
            ProviderCallRecord(
                module_name="upi",
                provider_name="UPI Syntax & PSP Handle Registry",
                status="completed" if syntax_valid else "failed",
                confidence=0.9 if (syntax_valid and psp_info) else (0.7 if syntax_valid else 0.0),
                latency_ms=t.elapsed_ms(),
                source_url="local://upi-psp-registry",
                error_category=None if syntax_valid else "INVALID_INPUT",
                error_message=None if syntax_valid else "Expected UPI VPA (name@handle) or 11-char IFSC code.",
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
            warnings.append("Invalid UPI VPA syntax (expected format: identifier@handle or 11-character IFSC).")
        status_out = "completed" if syntax_valid else "failed"

    return ModuleOutput(
        module_name="upi",
        status=status_out,
        primary_record={
            "upi_id": cleaned_ifsc if is_standalone_ifsc else upi,
            "syntax_valid": bool(ifsc_meta) if is_standalone_ifsc else syntax_valid,
            "handle": handle,
            "psp_provider": psp_info.get("psp"),
            "bank_name": ifsc_meta.get("BANK") or psp_info.get("bank"),
            "ifsc_code": cleaned_ifsc or None,
            "ifsc_metadata": ifsc_meta,
            "merchant_verification": "UNAVAILABLE (requires authorized NPCI/PSP merchant verification API)",
            "provider_name": "UPI PSP Registry" + (" + Razorpay IFSC" if ifsc_meta else ""),
            "privacy_notice": "ISTARON never accesses bank accounts, balances, OTPs, or private transaction histories.",
        },
        provider_calls=provider_calls,
        entities=entities,
        warnings=warnings,
        unavailable_fields=unavailable_fields,
    )
