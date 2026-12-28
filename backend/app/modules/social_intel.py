from __future__ import annotations

import asyncio
import re
from typing import Any, Dict, List

import httpx

from app.modules.base import ModuleOutput, ProviderCallRecord, Timer

USERNAME_REGEX = re.compile(r"^[A-Za-z0-9._\-]{2,64}$")

PUBLIC_PLATFORMS = [
    ("GitHub", "https://github.com/{u}", "https://api.github.com/users/{u}"),
    ("Reddit", "https://www.reddit.com/user/{u}", "https://www.reddit.com/user/{u}/about.json"),
    ("YouTube", "https://www.youtube.com/@{u}", "https://www.youtube.com/@{u}"),
    ("Telegram", "https://t.me/{u}", "https://t.me/{u}"),
    ("Instagram", "https://www.instagram.com/{u}/", "https://www.instagram.com/{u}/"),
    ("X", "https://x.com/{u}", "https://x.com/{u}"),
    ("LinkedIn", "https://www.linkedin.com/in/{u}/", "https://www.linkedin.com/in/{u}/"),
    ("Facebook", "https://www.facebook.com/{u}", "https://www.facebook.com/{u}"),
]


async def _check_platform(
    client: httpx.AsyncClient,
    platform: str,
    profile_tpl: str,
    check_tpl: str,
    username: str,
) -> Dict[str, Any]:
    profile_url = profile_tpl.format(u=username)
    check_url = check_tpl.format(u=username)
    t = Timer()
    try:
        headers = {"User-Agent": "ISTARON-OSINT-Verifier/1.0"}
        resp = await client.get(check_url, headers=headers)

        if platform == "GitHub":
            if resp.status_code == 200:
                d = resp.json()
                links = [d.get("blog")] if d.get("blog") else []
                return {
                    "platform": platform,
                    "username": username,
                    "profile_url": d.get("html_url", profile_url),
                    "existence_status": "PUBLIC_PROFILE_FOUND",
                    "display_name": d.get("name") or d.get("login"),
                    "bio_summary": d.get("bio"),
                    "external_links": links,
                    "public_metadata": {
                        "public_repos": d.get("public_repos"),
                        "followers": d.get("followers"),
                        "location": d.get("location"),
                    },
                    "provider_name": "GitHub Public REST API",
                    "latency_ms": t.elapsed_ms(),
                }
            elif resp.status_code == 404:
                return {
                    "platform": platform,
                    "username": username,
                    "profile_url": profile_url,
                    "existence_status": "NOT_FOUND",
                    "display_name": None,
                    "bio_summary": None,
                    "external_links": [],
                    "public_metadata": {},
                    "provider_name": "GitHub Public REST API",
                    "latency_ms": t.elapsed_ms(),
                }

        if platform == "Reddit":
            if resp.status_code == 200:
                d = resp.json().get("data", {})
                if d.get("name"):
                    return {
                        "platform": platform,
                        "username": username,
                        "profile_url": profile_url,
                        "existence_status": "PUBLIC_PROFILE_FOUND",
                        "display_name": d.get("name"),
                        "bio_summary": (d.get("subreddit") or {}).get("public_description"),
                        "external_links": [],
                        "public_metadata": {"total_karma": d.get("total_karma")},
                        "provider_name": "Reddit Public JSON",
                        "latency_ms": t.elapsed_ms(),
                    }
            elif resp.status_code == 404:
                return {
                    "platform": platform,
                    "username": username,
                    "profile_url": profile_url,
                    "existence_status": "NOT_FOUND",
                    "display_name": None,
                    "bio_summary": None,
                    "external_links": [],
                    "public_metadata": {},
                    "provider_name": "Reddit Public JSON",
                    "latency_ms": t.elapsed_ms(),
                }

        # Public URL reachability check without bypassing login walls
        if resp.status_code == 200:
            # Many platforms return 200 with login wall; mark clearly as UNVERIFIED_PUBLIC_PAGE unless confirmed
            status_label = "PUBLIC_URL_REACHABLE"
            if platform in ("Instagram", "LinkedIn", "Facebook", "X"):
                status_label = "REQUIRES_PLATFORM_AUTH_TO_VERIFY"
            return {
                "platform": platform,
                "username": username,
                "profile_url": profile_url,
                "existence_status": status_label,
                "display_name": None,
                "bio_summary": None,
                "external_links": [],
                "public_metadata": {"http_status": resp.status_code},
                "provider_name": "Public HTTP URL Check",
                "latency_ms": t.elapsed_ms(),
            }
        elif resp.status_code == 404:
            return {
                "platform": platform,
                "username": username,
                "profile_url": profile_url,
                "existence_status": "NOT_FOUND",
                "display_name": None,
                "bio_summary": None,
                "external_links": [],
                "public_metadata": {"http_status": 404},
                "provider_name": "Public HTTP URL Check",
                "latency_ms": t.elapsed_ms(),
            }
        else:
            return {
                "platform": platform,
                "username": username,
                "profile_url": profile_url,
                "existence_status": "UNAVAILABLE",
                "display_name": None,
                "bio_summary": None,
                "external_links": [],
                "public_metadata": {"http_status": resp.status_code},
                "provider_name": "Public HTTP URL Check",
                "latency_ms": t.elapsed_ms(),
            }
    except Exception as exc:
        return {
            "platform": platform,
            "username": username,
            "profile_url": profile_url,
            "existence_status": "UNAVAILABLE",
            "display_name": None,
            "bio_summary": None,
            "external_links": [],
            "public_metadata": {"error": str(exc)[:120]},
            "provider_name": "Public HTTP URL Check",
            "latency_ms": t.elapsed_ms(),
        }


async def run_social_intelligence(identifier: str) -> ModuleOutput:
    raw = identifier.strip().lstrip("@")
    if not USERNAME_REGEX.match(raw):
        return ModuleOutput(
            module_name="social",
            status="failed",
            primary_record={"username": raw, "profiles": []},
            provider_calls=[
                ProviderCallRecord(
                    module_name="social",
                    provider_name="Public Social OSINT",
                    status="failed",
                    confidence=0.0,
                    latency_ms=0,
                    error_message="Invalid username format (allowed: alphanumeric, ., _, -).",
                )
            ],
            warnings=["Invalid username syntax."],
        )

    async with httpx.AsyncClient(timeout=7.0, follow_redirects=True) as client:
        profiles = await asyncio.gather(
            *[_check_platform(client, p, purl, curl, raw) for p, purl, curl in PUBLIC_PLATFORMS]
        )

    found = [p for p in profiles if p["existence_status"] == "PUBLIC_PROFILE_FOUND"]
    provider_calls = [
        ProviderCallRecord(
            module_name="social",
            provider_name=f"{p['platform']} ({p['provider_name']})",
            status="completed" if p["existence_status"] in ("PUBLIC_PROFILE_FOUND", "PUBLIC_URL_REACHABLE") else (
                "no_results" if p["existence_status"] == "NOT_FOUND" else "unavailable"
            ),
            confidence=0.9 if p["existence_status"] == "PUBLIC_PROFILE_FOUND" else 0.3,
            latency_ms=p["latency_ms"],
            normalized_data={"profile_url": p["profile_url"], "status": p["existence_status"]},
        )
        for p in profiles
    ]

    entities = [
        {
            "entity_type": "social_profile",
            "entity_value": f"{p['platform']}: {p['profile_url']}",
            "classification": "SOURCE-REPORTED",
            "matched_fields": ["username"],
            "sources": [p["provider_name"]],
            "sources_independent": True,
            "rationale": f"Publicly accessible profile found for handle '{raw}' on {p['platform']}.",
            "uncertainties": "Matching username across platforms does not prove same-person ownership without corroborating evidence.",
            "confidence_score": 0.78,
        }
        for p in found
    ]

    return ModuleOutput(
        module_name="social",
        status="completed",
        primary_record={
            "username": raw,
            "platforms_checked": len(profiles),
            "public_profiles_found": len(found),
            "profiles": profiles,
            "attribution_disclaimer": "Username matches across public platforms are not proof of identity or phone ownership.",
        },
        provider_calls=provider_calls,
        entities=entities,
        warnings=[] if found else ["No unauthenticated public profiles confirmed; some platforms require login to verify."],
    )
