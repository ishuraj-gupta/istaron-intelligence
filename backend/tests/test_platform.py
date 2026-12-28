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
from app.modules.vehicle_intel import run_vehicle_intelligence, validate_vin_checksum
from app.services.orchestrator import _detect_duplicates_and_conflicts, classify_identifier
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

    # National 10-digit Indian phone number without +91 parses cleanly
    in_phone = await run_phone_intelligence("8340358177")
    assert in_phone.status == "completed"
    assert in_phone.primary_record["e164_format"] == "+918340358177"
    assert in_phone.primary_record["country_code"] == "IN"
    assert in_phone.primary_record["network_type"] == "MOBILE / FIXED_LINE"
    assert len(in_phone.primary_record["portability_status"]) <= 255

    # Verify UPI merchant_verification fits PostgreSQL column length
    upi_len_out = await run_upi_intelligence("merchant@okicici")
    assert len(upi_len_out.primary_record["merchant_verification"]) <= 255

    # Strict vehicle plate validation rejects plain usernames and pure digits
    bad_veh1 = await run_vehicle_intelligence("ishuraj")
    assert bad_veh1.status == "failed"
    bad_veh2 = await run_vehicle_intelligence("9876543210")
    assert bad_veh2.status == "failed"
    good_veh = await run_vehicle_intelligence("MH12AB1234")
    assert good_veh.status == "completed"
    assert good_veh.primary_record["format_valid"] is True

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


def test_smart_identifier_classification():
    assert classify_identifier("alice@example.com") == ["email", "domain"]
    assert classify_identifier("user@okicici") == ["upi"]
    assert classify_identifier("8.8.8.8") == ["ip"]
    assert classify_identifier("SBIN0000001") == ["upi"]
    assert classify_identifier("353915101234567") == ["imei"]
    assert classify_identifier("9876543210") == ["phone"]
    assert classify_identifier("+919876543210") == ["phone"]
    assert classify_identifier("example.com") == ["domain"]
    assert classify_identifier("MH12AB1234") == ["vehicle"]
    assert classify_identifier("1HGCM82633A004352") == ["vehicle"]
    assert classify_identifier("torvalds") == ["social"]


def test_api_health_monitor_ceir_and_police_case_workflows():
    # Login as User A and User B
    la = client.post("/api/auth/login", json={"email": "analyst_a@example.com", "password": "StrongPassword!123"})
    lb = client.post("/api/auth/login", json={"email": "analyst_b@example.com", "password": "StrongPassword!456"})
    ha = {"Authorization": f"Bearer {la.json()['access_token']}"}
    hb = {"Authorization": f"Bearer {lb.json()['access_token']}"}

    # Health monitor summary & telemetry fields
    health = client.get("/api/providers/health", headers=ha)
    assert health.status_code == 200
    assert "summary" in health.json()
    t_res = client.post("/api/providers/libphonenumber/test", headers=ha)
    assert t_res.status_code == 200
    assert t_res.json()["status"] == "CONNECTED"
    assert "response_time_ms" in t_res.json()

    # Official CEIR guidance & case workflow
    guid = client.get("/api/ceir/guidance")
    assert guid.status_code == 200
    assert guid.json()["api_integration_status"]["public_api_available"] is False

    ceir_c = client.post(
        "/api/ceir/cases",
        headers=ha,
        json={"imei_1": "353915101234567", "fir_reference": "FIR-2026-001", "device_brand": "Apple", "device_model": "iPhone 13 Pro"},
    )
    assert ceir_c.status_code == 201
    ceir_id = ceir_c.json()["id"]
    assert ceir_c.json()["imei_1_luhn_valid"] is True

    upd = client.post(
        f"/api/ceir/cases/{ceir_id}/updates",
        headers=ha,
        json={"source": "Cyber Cell Desk", "status": "BLOCK_REQUESTED", "note": "Submitted via official CEIR portal."},
    )
    assert upd.status_code == 200
    assert len(upd.json()["traceability_updates"]) == 1

    ceir_ev = client.post(
        f"/api/ceir/cases/{ceir_id}/evidence",
        headers=ha,
        data={"title": "Invoice Copy", "source": "Owner", "note": "Synthetic invoice"},
        files={"file": ("invoice.txt", b"invoice-content-123", "text/plain")},
    )
    assert ceir_ev.status_code == 200
    assert len(ceir_ev.json()["evidence_items"][0]["sha256"]) == 64

    ceir_pdf = client.get(f"/api/ceir/cases/{ceir_id}/pdf", headers=ha)
    assert ceir_pdf.status_code == 200
    assert ceir_pdf.content[:4] == b"%PDF"
    assert client.get(f"/api/ceir/cases/{ceir_id}", headers=hb).status_code == 404

    # Police Case Management workflow
    pc = client.post(
        "/api/cases",
        headers=ha,
        json={"investigator_name": "Officer Alpha", "fir_reference": "FIR-999", "purpose": "Authorized Evidence Organization"},
    )
    assert pc.status_code == 201
    case_id = pc.json()["id"]

    note = client.post(f"/api/cases/{case_id}/notes", headers=ha, json={"source": "Field Log", "content": "Evidence logged."})
    assert note.status_code == 200
    assert len(note.json()["notes"]) == 1

    ev = client.post(
        f"/api/cases/{case_id}/evidence",
        headers=ha,
        data={"title": "CDR Reference", "source_attribution": "Authorized Notice", "evidence_type": "DOCUMENT"},
        files={"file": ("evidence.txt", b"sha256-check-data", "text/plain")},
    )
    assert ev.status_code == 200
    ev_id = ev.json()["evidence"][0]["id"]

    ver = client.get(f"/api/cases/{case_id}/evidence/{ev_id}/verify", headers=ha)
    assert ver.status_code == 200
    assert ver.json()["integrity_status"] == "INTACT"

    case_pdf = client.get(f"/api/cases/{case_id}/pdf", headers=ha)
    assert case_pdf.status_code == 200
    assert case_pdf.content[:4] == b"%PDF"
    assert client.get(f"/api/cases/{case_id}", headers=hb).status_code == 404
    assert client.delete(f"/api/cases/{case_id}", headers=ha).status_code == 200


def test_security_hardening_ssrf_production_tokens_uploads_and_pdf_regen():
    la = client.post("/api/auth/login", json={"email": "analyst_a@example.com", "password": "StrongPassword!123"})
    lb = client.post("/api/auth/login", json={"email": "analyst_b@example.com", "password": "StrongPassword!456"})
    ha = {"Authorization": f"Bearer {la.json()['access_token']}"}
    hb = {"Authorization": f"Bearer {lb.json()['access_token']}"}

    # 1. Production mode must NEVER leak verification_token_preview or reset_token_preview
    from app.core.config import get_settings
    settings = get_settings()
    orig_env = settings.APP_ENV
    try:
        settings.APP_ENV = "production"
        reg_p = client.post(
            "/api/auth/register",
            json={"email": "prod_check@example.com", "password": "StrongPassword!999", "full_name": "Prod User", "consent_accepted": True},
        )
        assert reg_p.status_code == 201
        assert reg_p.json()["verification_token_preview"] is None

        rst_p = client.post("/api/auth/password-reset/request", json={"email": "prod_check@example.com"})
        assert rst_p.status_code == 200
        assert "reset_token_preview" not in rst_p.json()
    finally:
        settings.APP_ENV = orig_env

    # 2. SSRF protection blocks metadata, loopback, and plain HTTP external endpoints
    for bad_url in (
        "http://169.254.169.254/latest/meta-data/",
        "https://127.0.0.1:8000/internal",
        "https://localhost/admin",
        "http://example.com/api",
        "file:///etc/passwd",
    ):
        ssrf_res = client.put(
            "/api/providers",
            headers=ha,
            json={"provider_key": "numverify", "endpoint_url": bad_url, "is_enabled": True},
        )
        assert ssrf_res.status_code == 400, f"Expected 400 for {bad_url}, got {ssrf_res.status_code}"

    # 3. SPA path traversal must never serve files outside frontend/dist
    trav = client.get("/..%2Fbackend%2Fapp%2Fcore%2Fconfig.py")
    assert trav.status_code in (404, 200)
    assert "SECRET_KEY" not in trav.text

    # 4. Invalid module name rejected with 422
    bad_mod = client.post(
        "/api/investigations",
        headers=ha,
        json={"category": "multi", "identifier": "test", "modules": ["nonexistent_mod"], "authorization_confirmed": True},
    )
    assert bad_mod.status_code == 422

    # 5. Multi-source investigation pre-classifies single identifier immediately
    multi_inv = client.post(
        "/api/investigations",
        headers=ha,
        json={"category": "multi", "identifier": "8.8.8.8", "authorization_confirmed": True},
    )
    assert multi_inv.status_code == 201
    assert multi_inv.json()["modules_executed"] == ["ip"]

    # 6. Cross-user linked_investigation_ids rejected with 400
    inv_a_id = multi_inv.json()["id"]
    bad_link = client.post(
        "/api/cases",
        headers=hb,
        json={
            "investigator_name": "Officer Beta",
            "purpose": "Test ownership",
            "linked_investigation_ids": [inv_a_id],
        },
    )
    assert bad_link.status_code == 400

    # 7. Upload > 10 MB rejected with 413 in both Police Cases & CEIR
    oversized = b"x" * (10 * 1024 * 1024 + 1)
    case_ok = client.post("/api/cases", headers=ha, json={"investigator_name": "Officer A", "purpose": "Size test"})
    assert case_ok.status_code == 201
    cid = case_ok.json()["id"]
    ev_413 = client.post(
        f"/api/cases/{cid}/evidence",
        headers=ha,
        data={"title": "Too Big", "source_attribution": "Test"},
        files={"file": ("big.bin", oversized, "application/octet-stream")},
    )
    assert ev_413.status_code == 413

    ceir_ok = client.post("/api/ceir/cases", headers=ha, json={"imei_1": "353915101234567"})
    assert ceir_ok.status_code == 201
    ceir_id = ceir_ok.json()["id"]
    ceir_413 = client.post(
        f"/api/ceir/cases/{ceir_id}/evidence",
        headers=ha,
        data={"title": "Too Big", "source": "Test"},
        files={"file": ("big.bin", oversized, "application/octet-stream")},
    )
    assert ceir_413.status_code == 413

    # 8. Missing on-disk PDF file is automatically regenerated on download
    inv_det = client.get(f"/api/investigations/{inv_a_id}", headers=ha).json()
    if inv_det.get("reports"):
        rep = inv_det["reports"][0]
        from app.models import ReportFile
        db = SessionLocal()
        try:
            rf = db.query(ReportFile).filter(ReportFile.id == rep["id"]).first()
            if rf:
                Path(rf.file_path).unlink(missing_ok=True)
        finally:
            db.close()
        dl_regen = client.get(f"/api/reports/{rep['id']}/download", headers=ha)
        assert dl_regen.status_code == 200
        assert dl_regen.content[:4] == b"%PDF"
