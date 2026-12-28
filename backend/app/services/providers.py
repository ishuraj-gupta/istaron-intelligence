from __future__ import annotations

from datetime import datetime, timezone
import ipaddress
import socket
from typing import Any, Dict, List
from urllib.parse import urlparse

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import decrypt_secret, encrypt_secret, mask_secret
from app.models import ProviderConfiguration

PROVIDER_CATALOG: List[Dict[str, Any]] = [
    {
        "provider_key": "libphonenumber",
        "provider_name": "Google libphonenumber (Local Parser)",
        "category": "phone",
        "endpoint_url": "local://phonenumbers",
        "requires_key": False,
        "rate_limit_info": "Unlimited (local deterministic library)",
        "documentation_url": "https://github.com/google/libphonenumber",
        "response_schema": {"e164": "string", "country_code": "string", "is_valid": "boolean", "number_type": "string"},
    },
    {
        "provider_key": "numverify",
        "provider_name": "Numverify Carrier & Line Lookup",
        "category": "phone",
        "endpoint_url": "https://apilayer.net/api/validate",
        "requires_key": True,
        "env_var": "NUMVERIFY_API_KEY",
        "rate_limit_info": "100-10,000 req/month depending on plan",
        "documentation_url": "https://numverify.com/documentation",
        "response_schema": {"valid": "boolean", "carrier": "string", "line_type": "string", "location": "string"},
    },
    {
        "provider_key": "gsma_tac_reference",
        "provider_name": "ISTARON Reference TAC & Luhn Engine",
        "category": "imei",
        "endpoint_url": "local://tac-registry",
        "requires_key": False,
        "rate_limit_info": "Unlimited (local Luhn + curated TAC table)",
        "documentation_url": "https://www.gsma.com/services/tac/",
        "response_schema": {"tac": "string", "manufacturer": "string", "model_name": "string"},
    },
    {
        "provider_key": "imei_blacklist_api",
        "provider_name": "Authorized IMEI Blacklist & GSMA Status API",
        "category": "imei",
        "endpoint_url": "https://api.imei.info/v1/check",
        "requires_key": True,
        "env_var": "IMEI_API_KEY",
        "rate_limit_info": "Per-credit authorized lookup",
        "documentation_url": "https://www.imei.info/api/",
        "response_schema": {"blacklist_status": "string", "lost_status": "string", "stolen_status": "string"},
    },
    {
        "provider_key": "dns_resolver",
        "provider_name": "DNS / SPF / DKIM / DMARC Resolver (dnspython)",
        "category": "email_domain",
        "endpoint_url": "dns://public-resolver",
        "requires_key": False,
        "rate_limit_info": "Standard DNS query limits",
        "documentation_url": "https://www.dnspython.org/",
        "response_schema": {"mx": "array", "spf": "string", "dmarc": "string", "a": "array", "aaaa": "array"},
    },
    {
        "provider_key": "hibp",
        "provider_name": "Have I Been Pwned (Authorized Breach Check)",
        "category": "email",
        "endpoint_url": "https://haveibeenpwned.com/api/v3/breachedaccount",
        "requires_key": True,
        "env_var": "HIBP_API_KEY",
        "rate_limit_info": "10 requests / minute (API key required)",
        "documentation_url": "https://haveibeenpwned.com/API/v3",
        "response_schema": {"breaches": "array", "count": "integer"},
    },
    {
        "provider_key": "rdap_org",
        "provider_name": "RDAP.org Public Registration Lookup",
        "category": "domain_ip",
        "endpoint_url": "https://rdap.org",
        "requires_key": False,
        "rate_limit_info": "Public RDAP fair-use",
        "documentation_url": "https://about.rdap.org/",
        "response_schema": {"ldhName": "string", "status": "array", "events": "array", "entities": "array"},
    },
    {
        "provider_key": "crt_sh",
        "provider_name": "crt.sh Certificate Transparency Logs",
        "category": "domain",
        "endpoint_url": "https://crt.sh",
        "requires_key": False,
        "rate_limit_info": "Public CT log fair-use",
        "documentation_url": "https://crt.sh/",
        "response_schema": {"issuer_name": "string", "common_name": "string", "not_after": "string"},
    },
    {
        "provider_key": "ip_api",
        "provider_name": "IP-API / IPInfo Public Network Intelligence",
        "category": "ip",
        "endpoint_url": "http://ip-api.com/json",
        "requires_key": False,
        "env_var": "IPINFO_TOKEN",
        "rate_limit_info": "45 req/minute (free tier) or token-based",
        "documentation_url": "https://ip-api.com/docs",
        "response_schema": {"as": "string", "isp": "string", "org": "string", "country": "string"},
    },
    {
        "provider_key": "abuseipdb",
        "provider_name": "AbuseIPDB Reputation Intelligence",
        "category": "ip",
        "endpoint_url": "https://api.abuseipdb.com/api/v2/check",
        "requires_key": True,
        "env_var": "ABUSEIPDB_API_KEY",
        "rate_limit_info": "1,000 checks/day (free tier)",
        "documentation_url": "https://docs.abuseipdb.com/",
        "response_schema": {"abuseConfidenceScore": "integer", "totalReports": "integer"},
    },
    {
        "provider_key": "public_social_osint",
        "provider_name": "Public Web & Social Profile Verifier",
        "category": "social",
        "endpoint_url": "https://api.github.com/users",
        "requires_key": False,
        "rate_limit_info": "60 req/hr unauthenticated (GitHub) + public HTTP HEAD/GET",
        "documentation_url": "https://docs.github.com/en/rest/users",
        "response_schema": {"platform": "string", "profile_url": "string", "existence_status": "string"},
    },
    {
        "provider_key": "vehicle_registry_api",
        "provider_name": "Authorized Vehicle Status & Registry API",
        "category": "vehicle",
        "endpoint_url": "https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVin",
        "requires_key": False,
        "env_var": "VEHICLE_API_KEY",
        "rate_limit_info": "Public NHTSA vPIC VIN decoder + optional regional API",
        "documentation_url": "https://vpic.nhtsa.dot.gov/api/",
        "response_schema": {"Make": "string", "Model": "string", "ModelYear": "string"},
    },
    {
        "provider_key": "razorpay_ifsc",
        "provider_name": "Razorpay Open IFSC & UPI PSP Registry",
        "category": "upi",
        "endpoint_url": "https://ifsc.razorpay.com",
        "requires_key": False,
        "rate_limit_info": "Public open IFSC directory",
        "documentation_url": "https://github.com/razorpay/ifsc",
        "response_schema": {"BANK": "string", "BRANCH": "string", "IFSC": "string", "CITY": "string"},
    },
]


def ensure_user_providers(db: Session, user_id: str) -> List[ProviderConfiguration]:
    existing = {
        p.provider_key: p
        for p in db.query(ProviderConfiguration).filter(ProviderConfiguration.user_id == user_id).all()
    }
    settings = get_settings()
    created = False
    for meta in PROVIDER_CATALOG:
        key = meta["provider_key"]
        if key not in existing:
            env_val = ""
            if meta.get("env_var"):
                env_val = getattr(settings, meta["env_var"], "") or ""
            # Never mark CONNECTED until a genuine test succeeds
            initial_status = "NOT CONFIGURED" if (meta["requires_key"] and not env_val) else "UNAVAILABLE"
            if meta["endpoint_url"].startswith(("local://", "dns://")):
                initial_status = "CONNECTED"
            cfg = ProviderConfiguration(
                user_id=user_id,
                provider_key=key,
                provider_name=meta["provider_name"],
                category=meta["category"],
                endpoint_url=meta["endpoint_url"],
                encrypted_api_key=encrypt_secret(env_val) if env_val else None,
                is_enabled=True,
                connection_status=initial_status,
                rate_limit_info=meta["rate_limit_info"],
                documentation_url=meta["documentation_url"],
                response_schema=meta["response_schema"],
            )
            db.add(cfg)
            existing[key] = cfg
            created = True
    if created:
        db.commit()
    return list(existing.values())


def get_provider_api_key(db: Session, user_id: str, provider_key: str) -> str:
    cfg = (
        db.query(ProviderConfiguration)
        .filter(
            ProviderConfiguration.user_id == user_id,
            ProviderConfiguration.provider_key == provider_key,
        )
        .first()
    )
    if cfg and not cfg.is_enabled:
        return ""
    if cfg and cfg.encrypted_api_key:
        val = decrypt_secret(cfg.encrypted_api_key)
        if val:
            return val
    settings = get_settings()
    for meta in PROVIDER_CATALOG:
        if meta["provider_key"] == provider_key and meta.get("env_var"):
            return getattr(settings, meta["env_var"], "") or ""
    return ""


def serialize_provider(cfg: ProviderConfiguration) -> Dict[str, Any]:
    raw_key = decrypt_secret(cfg.encrypted_api_key) if cfg.encrypted_api_key else ""
    return {
        "provider_key": cfg.provider_key,
        "provider_name": cfg.provider_name,
        "category": cfg.category,
        "endpoint_url": cfg.endpoint_url,
        "has_api_key": bool(raw_key),
        "masked_api_key": mask_secret(raw_key) if raw_key else "",
        "is_enabled": cfg.is_enabled,
        "connection_status": cfg.connection_status,
        "rate_limit_info": cfg.rate_limit_info,
        "documentation_url": cfg.documentation_url,
        "response_schema": cfg.response_schema,
        "last_success_at": cfg.last_success_at,
        "last_failure_at": cfg.last_failure_at,
        "last_error": cfg.last_error,
        "last_http_status": cfg.last_http_status,
        "last_error_category": cfg.last_error_category,
        "last_response_time_ms": cfg.last_response_time_ms,
        "last_verified_at": cfg.last_verified_at,
    }


def validate_provider_endpoint_url(url: str) -> None:
    """Block SSRF attempts targeting internal, loopback, link-local, or cloud metadata addresses."""
    raw = (url or "").strip()
    if raw.startswith(("local://", "dns://")):
        return
    parsed = urlparse(raw)
    if parsed.scheme not in ("https", "http"):
        raise ValueError("Endpoint URL must use https://, http://, local://, or dns:// scheme.")
    if parsed.scheme == "http" and parsed.hostname != "ip-api.com":
        raise ValueError("Plain http:// is only allowed for ip-api.com; use https:// for external providers.")
    host = parsed.hostname
    if not host:
        raise ValueError("Endpoint URL must include a valid hostname.")
    if host.lower() in ("localhost", "metadata.google.internal"):
        raise ValueError("Internal or loopback hostnames are not permitted.")

    # Check literal IP first
    def _assert_public_ip(ip_str: str) -> None:
        ip_obj = ipaddress.ip_address(ip_str)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved or ip_obj.is_multicast:
            raise ValueError(f"Blocked non-public IP address ({ip_str}) in provider endpoint.")

    try:
        _assert_public_ip(host)
        return
    except ValueError as exc:
        if "Blocked non-public" in str(exc):
            raise

    # Resolve hostname and verify all resolved IPs are public
    try:
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            _assert_public_ip(info[4][0])
    except ValueError:
        raise
    except socket.gaierror:
        # Unresolvable at config time is allowed only if not obviously local; live test will report UNAVAILABLE
        pass


async def test_provider_connection(db: Session, cfg: ProviderConfiguration) -> Dict[str, Any]:
    import time
    now = datetime.now(timezone.utc)
    t0 = time.perf_counter()

    def _record(status: str, err: str | None = None, http_status: int | None = None, err_cat: str | None = None, ok: bool = False) -> Dict[str, Any]:
        latency_ms = int((time.perf_counter() - t0) * 1000)
        cfg.connection_status = status
        cfg.last_http_status = http_status
        cfg.last_error_category = err_cat
        cfg.last_response_time_ms = latency_ms
        cfg.last_verified_at = now
        if ok:
            cfg.last_success_at = now
            cfg.last_error = None
        else:
            cfg.last_failure_at = now
            cfg.last_error = err[:250] if err else None
        db.commit()
        return {
            "provider_key": cfg.provider_key,
            "status": status,
            "http_status": http_status,
            "error_category": err_cat,
            "response_time_ms": latency_ms,
            "message": err or "Provider verified and operational.",
        }

    if cfg.endpoint_url.startswith(("local://", "dns://")):
        return _record("CONNECTED", err=None, http_status=None, err_cat=None, ok=True)

    try:
        validate_provider_endpoint_url(cfg.endpoint_url)
    except ValueError as exc:
        return _record("ERROR", err=str(exc), http_status=None, err_cat="INVALID_ENDPOINT", ok=False)

    meta = next((m for m in PROVIDER_CATALOG if m["provider_key"] == cfg.provider_key), None)
    raw_key = decrypt_secret(cfg.encrypted_api_key) if cfg.encrypted_api_key else ""
    if meta and meta.get("requires_key") and not raw_key:
        return _record("NOT CONFIGURED", err="API key required but not configured.", err_cat="NOT_CONFIGURED", ok=False)

    try:
        headers = {"User-Agent": "ISTARON-Intelligence/1.0"}
        params: Dict[str, str] = {}
        test_url = cfg.endpoint_url
        if cfg.provider_key == "razorpay_ifsc":
            test_url = f"{cfg.endpoint_url.rstrip('/')}/SBIN0000001"
        elif cfg.provider_key == "ip_api":
            test_url = f"https://ipwho.is/8.8.8.8"
        elif cfg.provider_key == "rdap_org":
            test_url = f"{cfg.endpoint_url.rstrip('/')}/domain/example.com"
        elif cfg.provider_key == "crt_sh":
            test_url = f"{cfg.endpoint_url.rstrip('/')}/?q=example.com&output=json"
        elif cfg.provider_key == "public_social_osint":
            test_url = "https://api.github.com/rate_limit"
        elif cfg.provider_key == "vehicle_registry_api":
            test_url = "https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVin/1HGCM82633A004352?format=json"
        elif cfg.provider_key == "numverify":
            params = {"access_key": raw_key, "number": "14155552671"}
        elif cfg.provider_key == "hibp":
            test_url = f"{cfg.endpoint_url.rstrip('/')}/test@example.com"
            headers["hibp-api-key"] = raw_key
        elif cfg.provider_key == "abuseipdb":
            params = {"ipAddress": "8.8.8.8"}
            headers["Key"] = raw_key
            headers["Accept"] = "application/json"
        elif cfg.provider_key == "imei_blacklist_api":
            params = {"imei": "353915101234567"}
            headers["Authorization"] = f"Bearer {raw_key}"

        async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
            resp = await client.get(test_url, headers=headers, params=params)

        elapsed_ms = int((time.perf_counter() - t0) * 1000)

        if resp.status_code in (401, 403):
            return _record("AUTHENTICATION FAILED", f"HTTP {resp.status_code} Unauthorized/Forbidden", resp.status_code, "AUTH_FAILED", False)
        if resp.status_code == 429:
            return _record("RATE LIMITED", "HTTP 429 Rate Limit Exceeded", 429, "RATE_LIMIT", False)
        if resp.status_code >= 500:
            return _record("ERROR", f"Upstream HTTP {resp.status_code}", resp.status_code, "UPSTREAM_5XX", False)

        if cfg.provider_key == "numverify":
            body = resp.json()
            if body.get("success") is False:
                err_info = str((body.get("error") or {}).get("info", "Invalid API key"))
                return _record("AUTHENTICATION FAILED", err_info, resp.status_code, "AUTH_FAILED", False)

        if resp.status_code in (200, 404):
            final_status = "DEGRADED" if elapsed_ms > 4000 else "CONNECTED"
            return _record(final_status, f"Slow response ({elapsed_ms} ms)" if final_status == "DEGRADED" else None, resp.status_code, "HIGH_LATENCY" if final_status == "DEGRADED" else None, True)

        return _record("ERROR", f"Unexpected HTTP {resp.status_code}", resp.status_code, "UNEXPECTED_STATUS", False)

    except httpx.TimeoutException:
        return _record("UNAVAILABLE", "Connection timed out after 8.0s", None, "TIMEOUT", False)
    except Exception as exc:
        return _record("UNAVAILABLE", str(exc)[:200], None, "NETWORK_ERROR", False)
