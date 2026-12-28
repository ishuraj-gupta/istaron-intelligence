from __future__ import annotations

import os
from pathlib import Path

# Use an isolated test database so dev/prod databases are never touched
os.environ["DATABASE_URL"] = "sqlite:///./istaron_test.db"

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.core.database import Base, SessionLocal, engine
from app.main import app
from app.models import CorrelationResult, Investigation, ProviderResult, User
from app.modules.imei_intel import luhn_validate, run_imei_intelligence
from app.modules.phone_intel import run_phone_intelligence
from app.modules.upi_intel import run_upi_intelligence
from app.modules.vehicle_intel import validate_vin_checksum
from app.services.orchestrator import _detect_duplicates_and_conflicts
from app.services.pdf_generator import generate_seven_page_pdf

client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    engine.dispose()
    Path("istaron_test.db").unlink(missing_ok=True)


def test_security_headers_and_request_id():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert resp.headers.get("Cache-Control") == "no-store"
    assert "Content-Security-Policy" in resp.headers
    assert "X-Request-ID" in resp.headers


def test_luhn_and_vin_validation():
    assert luhn_validate("353915101234567") is True
    assert luhn_validate("353915101234561") is False
    assert luhn_validate("12345") is False
    assert validate_vin_checksum("1HGCM82633A004352") is True
    assert validate_vin_checksum("1HGCM82633A004359") is False


@pytest.mark.asyncio
async def test_phone_imei_upi_modules_zero_fabrication():
    phone_out = await run_phone_intelligence("+14155552671", "US")
    assert phone_out.status == "completed"
    assert phone_out.primary_record["e164_format"] == "+14155552671"
    assert phone_out.primary_record["is_valid"] is True
    assert phone_out.primary_record["caller_id_name"] is None

    # Invalid phone number handled gracefully
    bad_phone = await run_phone_intelligence("not-a-phone", "US")
    assert bad_phone.status == "failed"
    assert bad_phone.primary_record["is_valid"] is False

    imei_out = await run_imei_intelligence("353915101234567")
    assert imei_out.status == "completed"
    assert imei_out.primary_record["luhn_valid"] is True
    assert imei_out.primary_record["tac"] == "35391510"
    assert imei_out.primary_record["tac_info"]["model_name"] == "iPhone 13 Pro"
    assert imei_out.primary_record["blacklist_status"] == "UNAVAILABLE"

    upi_out = await run_upi_intelligence("testmerchant@okicici")
    assert upi_out.status == "completed"
    assert upi_out.primary_record["syntax_valid"] is True
    assert upi_out.primary_record["psp_provider"] == "Google Pay"


def test_duplicate_and_conflict_detection():
    p1 = ProviderResult(id="1", investigation_id="inv", module_name="phone", provider_name="A", status="completed", normalized_data={"carrier": "Verizon"})
    p2 = ProviderResult(id="2", investigation_id="inv", module_name="phone", provider_name="B", status="completed", normalized_data={"carrier": "Verizon"})
    p3 = ProviderResult(id="3", investigation_id="inv", module_name="phone", provider_name="C", status="completed", normalized_data={"carrier": "AT&T"})
    stats = _detect_duplicates_and_conflicts([p1, p2, p3])
    assert stats["duplicates"] == 1
    assert stats["conflicts"] == 1
    assert p2.is_duplicate is True
    assert p3.has_conflict is True


def test_auth_csrf_query_token_and_isolation():
    reg_a = client.post(
        "/api/auth/register",
        json={
            "email": "analyst_a@example.com",
            "password": "StrongPassword!123",
            "full_name": "Analyst Alpha",
            "organization": "Alpha Unit",
            "consent_accepted": True,
        },
    )
    assert reg_a.status_code == 201
    token_a = reg_a.json()["access_token"]
    csrf_a = reg_a.json()["csrf_token"]
    verif_token = reg_a.json()["verification_token_preview"]

    assert client.post("/api/auth/verify-email", json={"token": verif_token}).status_code == 200

    # Query-string token must be rejected on regular endpoints (tested with a cookieless client)
    anon_client = TestClient(app)
    assert anon_client.get(f"/api/auth/me?token={token_a}").status_code == 401

    # Cookie-only POST without X-CSRF-Token must fail with 403
    cookie_client = TestClient(app)
    cookie_client.cookies.set("istaron_session", token_a)
    csrf_fail = cookie_client.post(
        "/api/investigations",
        json={"category": "imei", "identifier": "353915101234567", "authorization_confirmed": True},
    )
    assert csrf_fail.status_code == 403

    # With X-CSRF-Token it succeeds
    csrf_ok = cookie_client.post(
        "/api/investigations",
        headers={"X-CSRF-Token": csrf_a},
        json={"category": "imei", "identifier": "353915101234567", "authorization_confirmed": True},
    )
    assert csrf_ok.status_code == 201
    inv_id = csrf_ok.json()["id"]

    # Register User B and verify strict isolation
    reg_b = client.post(
        "/api/auth/register",
        json={
            "email": "analyst_b@example.com",
            "password": "StrongPassword!456",
            "full_name": "Analyst Beta",
            "consent_accepted": True,
        },
    )
    assert reg_b.status_code == 201
    headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}
    headers_a = {"Authorization": f"Bearer {token_a}"}

    assert client.get(f"/api/investigations/{inv_id}", headers=headers_b).status_code == 404

    # Provider config masking & local test
    up = client.put(
        "/api/providers",
        headers=headers_a,
        json={"provider_key": "numverify", "api_key": "super_secret_key_987654", "is_enabled": True},
    )
    assert up.status_code == 200
    assert up.json()["has_api_key"] is True
    assert up.json()["connection_status"] == "UNAVAILABLE"
    assert "super_secret_key" not in up.json()["masked_api_key"]

    local_test = client.post("/api/providers/libphonenumber/test", headers=headers_a)
    assert local_test.status_code == 200
    assert local_test.json()["status"] == "CONNECTED"


def test_pdf_five_scenarios_with_xml_escaping_and_long_urls():
    db = SessionLocal()
    try:
        user = db.query(User).first()
        assert user is not None

        scenarios = [
            ("complete", "VERIFIED", 0.95, [], []),
            ("partial", "SOURCE-REPORTED", 0.65, ["Caller-ID unavailable"], []),
            ("no_results", "UNAVAILABLE", 0.0, ["No records returned"], []),
            (
                "conflicting_xml",
                "CONFLICTING",
                0.50,
                ["Conflicting <script> & 'quotes' detected"],
                ["https://example.com/" + "a" * 90 + "/profile?x=1&y=2"],
            ),
            ("provider_failure", "UNAVAILABLE", 0.0, ["Upstream HTTP 500 & timeout"], []),
        ]

        for idx, (tag, conf_lbl, conf_score, warns, urls) in enumerate(scenarios):
            inv = Investigation(
                report_code=f"IST-TEST-{idx}",
                user_id=user.id,
                category="phone",
                identifier=f"+1415555000{idx}",
                purpose="PDF Edge Case Audit",
                authorization_confirmed=True,
                status="completed",
                current_stage=10,
                stage_label="Completed",
                modules_executed=["phone"],
                module_statuses={"phone": "completed" if idx < 4 else "failed"},
                confidence_score=conf_score,
                confidence_label=conf_lbl,
                summary={"warnings": warns, "sources_queried": 1, "records_returned": 1 if idx < 2 else 0},
            )
            db.add(inv)
            db.flush()

            if idx == 3:
                db.add(
                    CorrelationResult(
                        investigation_id=inv.id,
                        entity_type="url_ref",
                        entity_value=urls[0],
                        classification="CONFLICTING",
                        matched_fields=["handle"],
                        sources=["Provider <A> & Provider <B>"],
                        sources_independent=True,
                        rationale="Tested XML <escaping> & long unbroken URL wrapping.",
                        confidence_score=0.5,
                    )
                )
            if idx == 4:
                db.add(
                    ProviderResult(
                        investigation_id=inv.id,
                        module_name="phone",
                        provider_name="Failing Provider <Test>",
                        status="failed",
                        confidence=0.0,
                        error_message="HTTP 500 & XML <tag> error",
                        normalized_data={},
                    )
                )
            db.commit()

            rf = generate_seven_page_pdf(db, inv.id)
            assert rf.page_count == 7
            reader = PdfReader(rf.file_path)
            assert len(reader.pages) == 7
            # Verify A4 portrait dimensions (~595 x 842 pts)
            box = reader.pages[0].mediabox
            assert 590 <= float(box.width) <= 600
            assert 838 <= float(box.height) <= 846
    finally:
        db.close()
