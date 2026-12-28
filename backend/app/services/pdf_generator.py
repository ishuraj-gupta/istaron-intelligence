from __future__ import annotations

import hashlib
import html
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, List, Tuple

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    CorrelationResult,
    DomainRecord,
    EmailRecord,
    IMEIRecord,
    Investigation,
    IPRecord,
    PhoneRecord,
    ProviderResult,
    ReportFile,
    SocialRecord,
    TACRecord,
    UPIRecord,
    VehicleRecord,
)

NAVY_DARK = colors.HexColor("#071426")
NAVY_MID = colors.HexColor("#0D1D33")
CARD_BG = colors.HexColor("#11243B")
CYAN = colors.HexColor("#00E5FF")
BLUE = colors.HexColor("#3278FF")
TEXT_LIGHT = colors.HexColor("#EAF2FF")
TEXT_MUTED = colors.HexColor("#A8B7CA")
BORDER_SUBTLE = colors.HexColor("#1E3A5F")
SUCCESS = colors.HexColor("#20C997")
WARNING = colors.HexColor("#FFB020")
DANGER = colors.HexColor("#FF5252")

PAGE_W, PAGE_H = A4


def _draw_page_chrome(canvas, doc, report_code: str, generated_str: str) -> None:
    canvas.saveState()
    # Dark navy full-bleed background
    canvas.setFillColor(NAVY_DARK)
    canvas.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)

    # Top header bar
    canvas.setFillColor(NAVY_MID)
    canvas.rect(0, PAGE_H - 18 * mm, PAGE_W, 18 * mm, fill=1, stroke=0)
    canvas.setStrokeColor(CYAN)
    canvas.setLineWidth(0.8)
    canvas.line(15 * mm, PAGE_H - 18 * mm, PAGE_W - 15 * mm, PAGE_H - 18 * mm)

    canvas.setFillColor(CYAN)
    canvas.setFont("Helvetica-Bold", 9)
    canvas.drawString(15 * mm, PAGE_H - 11.5 * mm, "ISTARON INTELLIGENCE")
    canvas.setFillColor(TEXT_MUTED)
    canvas.setFont("Helvetica", 7.5)
    canvas.drawRightString(PAGE_W - 15 * mm, PAGE_H - 11.5 * mm, f"DOSSIER ID: {report_code}  |  CONFIDENTIAL OSINT REPORT")

    # Bottom footer bar
    canvas.setFillColor(NAVY_MID)
    canvas.rect(0, 0, PAGE_W, 14 * mm, fill=1, stroke=0)
    canvas.setStrokeColor(BORDER_SUBTLE)
    canvas.setLineWidth(0.5)
    canvas.line(15 * mm, 14 * mm, PAGE_W - 15 * mm, 14 * mm)

    canvas.setFillColor(TEXT_MUTED)
    canvas.setFont("Helvetica", 7.5)
    canvas.drawString(15 * mm, 5.5 * mm, f"Generated: {generated_str}  |  Authorized Non-Government OSINT Platform")
    canvas.setFillColor(CYAN)
    canvas.setFont("Helvetica-Bold", 8)
    canvas.drawRightString(PAGE_W - 15 * mm, 5.5 * mm, f"Page {doc.page} of 7")
    canvas.restoreState()


def _styles():
    base = getSampleStyleSheet()
    return {
        "h1": ParagraphStyle("h1", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=20, leading=24, textColor=TEXT_LIGHT, spaceAfter=6),
        "h2": ParagraphStyle("h2", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=13, leading=17, textColor=CYAN, spaceBefore=6, spaceAfter=6),
        "h3": ParagraphStyle("h3", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=10, leading=14, textColor=TEXT_LIGHT, spaceBefore=4, spaceAfter=4),
        "sub": ParagraphStyle("sub", parent=base["Normal"], fontName="Helvetica", fontSize=9.5, leading=13, textColor=TEXT_MUTED, spaceAfter=6),
        "body": ParagraphStyle("body", parent=base["Normal"], fontName="Helvetica", fontSize=8.5, leading=12, textColor=TEXT_LIGHT, spaceAfter=4),
        "cell": ParagraphStyle("cell", parent=base["Normal"], fontName="Helvetica", fontSize=8, leading=10.5, textColor=TEXT_LIGHT),
        "cell_hdr": ParagraphStyle("cell_hdr", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=8, leading=10.5, textColor=CYAN),
        "warn": ParagraphStyle("warn", parent=base["Normal"], fontName="Helvetica", fontSize=8, leading=11, textColor=WARNING),
    }


def _safe_text(val: Any, max_len: int = 800) -> str:
    if val in (None, "", []):
        return "UNAVAILABLE"
    raw = str(val)
    if len(raw) > max_len:
        raw = raw[: max_len - 3] + "..."
    # Break ultra-long unbroken tokens (e.g., URLs, hashes) so ReportLab tables never overflow
    parts: List[str] = []
    for token in raw.split(" "):
        if len(token) > 38:
            chunks = [token[i : i + 36] for i in range(0, len(token), 36)]
            parts.append(" ".join(chunks))
        else:
            parts.append(token)
    return html.escape(" ".join(parts), quote=True)


def _kv_table(rows: List[Tuple[str, Any]], styles: dict, col_widths=(55 * mm, 125 * mm)) -> Table:
    data = [[Paragraph(f"<b>{html.escape(str(k))}</b>", styles["cell_hdr"]), Paragraph(_safe_text(v), styles["cell"])] for k, v in rows]
    tbl = Table(data, colWidths=list(col_widths), repeatRows=0)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), CARD_BG),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER_SUBTLE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return tbl


def _grid_table(headers: List[str], rows: List[List[Any]], styles: dict, col_widths: List[float]) -> Table:
    data = [[Paragraph(html.escape(str(h)), styles["cell_hdr"]) for h in headers]]
    for row in rows:
        data.append([Paragraph(_safe_text(c, max_len=240), styles["cell"]) for c in row])
    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY_MID),
                ("BACKGROUND", (0, 1), (-1, -1), CARD_BG),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER_SUBTLE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return tbl


def generate_seven_page_pdf(db: Session, investigation_id: str) -> ReportFile:
    settings = get_settings()
    inv = db.query(Investigation).filter(Investigation.id == investigation_id).first()
    if not inv:
        raise ValueError("Investigation not found")

    phone_recs = db.query(PhoneRecord).filter(PhoneRecord.investigation_id == inv.id).all()
    imei_recs = db.query(IMEIRecord).filter(IMEIRecord.investigation_id == inv.id).all()
    email_recs = db.query(EmailRecord).filter(EmailRecord.investigation_id == inv.id).all()
    domain_recs = db.query(DomainRecord).filter(DomainRecord.investigation_id == inv.id).all()
    ip_recs = db.query(IPRecord).filter(IPRecord.investigation_id == inv.id).all()
    social_recs = db.query(SocialRecord).filter(SocialRecord.investigation_id == inv.id).all()
    vehicle_recs = db.query(VehicleRecord).filter(VehicleRecord.investigation_id == inv.id).all()
    upi_recs = db.query(UPIRecord).filter(UPIRecord.investigation_id == inv.id).all()
    provider_results = db.query(ProviderResult).filter(ProviderResult.investigation_id == inv.id).all()
    correlations = db.query(CorrelationResult).filter(CorrelationResult.investigation_id == inv.id).all()

    now = datetime.now(timezone.utc)
    generated_str = now.strftime("%Y-%m-%d %H:%M:%S UTC")
    verification_id = f"IST-VER-{secrets.token_hex(6).upper()}"
    file_name = f"ISTARON_Report_{inv.report_code}.pdf"
    out_path = settings.report_dir_path / file_name

    st = _styles()
    summary = inv.summary or {}
    story: List[Any] = []

    # ================= PAGE 1: INVESTIGATION COVER =================
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("PAGE 1 — INVESTIGATION COVER", st["h2"]))
    story.append(Paragraph("ISTARON INTELLIGENCE", st["h1"]))
    story.append(Paragraph(settings.APP_DIVISION, st["h2"]))
    story.append(Paragraph("One Search. Multiple Intelligence Sources. One Consolidated Report.", st["sub"]))
    story.append(Spacer(1, 4 * mm))
    story.append(
        _kv_table(
            [
                ("Report Title", "Multi-Source Digital Intelligence Dossier"),
                ("Unique Report ID", inv.report_code),
                ("Investigation ID", inv.id),
                ("Generation Date", generated_str),
                ("Search Category", inv.category.upper()),
                ("Target Identifier", inv.normalized_identifier or inv.identifier),
                ("Authorized Purpose", inv.purpose),
                ("Verification Status", f"{inv.confidence_label} (Score: {inv.confidence_score:.2f})"),
            ],
            st,
        )
    )
    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph("EXECUTIVE SUMMARY & SOURCE COVERAGE", st["h2"]))
    story.append(
        _kv_table(
            [
                ("Modules Executed", ", ".join(inv.modules_executed or []) or "None"),
                ("Sources Queried", summary.get("sources_queried", len(provider_results))),
                ("Records Returned", summary.get("records_returned", 0)),
                ("Verified Findings", summary.get("verified_findings", 0)),
                ("Unverified / Source-Reported", summary.get("unverified_findings", 0)),
                ("Duplicate Records", summary.get("duplicate_records", 0)),
                ("Conflicting Records", summary.get("conflicting_records", 0)),
                ("Unavailable Fields", ", ".join(summary.get("unavailable_fields", [])) or "None"),
            ],
            st,
        )
    )
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("KEY FINDINGS OVERVIEW", st["h3"]))
    if correlations:
        for c in correlations[:4]:
            story.append(Paragraph(f"• [{_safe_text(c.classification)}] {_safe_text(c.entity_type)}: {_safe_text(c.entity_value)} — {_safe_text(c.rationale)}", st["body"]))
    else:
        story.append(Paragraph("• No corroborated entities were returned by the active authorized providers.", st["body"]))
    story.append(PageBreak())

    # ================= PAGE 2: PRIMARY INTELLIGENCE =================
    story.append(Paragraph("PAGE 2 — PRIMARY INTELLIGENCE", st["h2"]))
    story.append(Paragraph("Core identifier metadata, carrier/device intelligence, and primary provider attribution.", st["sub"]))

    if phone_recs:
        p = phone_recs[0]
        story.append(Paragraph("Phone Number Intelligence", st["h3"]))
        story.append(
            _kv_table(
                [
                    ("E.164 / International", f"{p.e164_format} / {p.international_format}"),
                    ("Country & Calling Code", f"{p.country_name} ({p.country_code}) {p.country_calling_code}"),
                    ("Validity / Type", f"Valid={p.is_valid}, Possible={p.is_possible}, Type={p.number_type}"),
                    ("Time Zones", ", ".join(p.timezones or []) or "UNAVAILABLE"),
                    ("Carrier (Prefix/API)", p.carrier_name or "UNAVAILABLE"),
                    ("Portability Status", p.portability_status or "UNAVAILABLE"),
                    ("Caller-ID Name", p.caller_id_name or "UNAVAILABLE (Not confirmed SIM ownership)"),
                    ("Provider Attribution", p.provider_name),
                    ("Limitations", p.limitations),
                ],
                st,
            )
        )
        story.append(Spacer(1, 4 * mm))

    if imei_recs:
        im = imei_recs[0]
        tac_rec = db.query(TACRecord).filter(TACRecord.id == im.tac_record_id).first() if im.tac_record_id else None
        story.append(Paragraph("IMEI & TAC Device Intelligence", st["h3"]))
        story.append(
            _kv_table(
                [
                    ("IMEI / Format / Luhn", f"{im.imei} | Format={im.format_valid} | Luhn={im.luhn_valid}"),
                    ("TAC / Serial / Check", f"TAC={im.tac} | Serial={im.serial_number} | Check={im.check_digit}"),
                    ("Manufacturer / Model", f"{tac_rec.brand} {tac_rec.model_name}" if tac_rec else "UNAVAILABLE"),
                    ("Blacklist Status", im.blacklist_status),
                    ("Lost / Stolen / Blocking", f"Lost={im.lost_status} | Stolen={im.stolen_status} | Blocked={im.blocking_status}"),
                    ("Status Provider", im.status_provider or "UNAVAILABLE (No external blacklist provider configured)"),
                ],
                st,
            )
        )
        story.append(Spacer(1, 4 * mm))

    if email_recs:
        em = email_recs[0]
        story.append(Paragraph("Email Intelligence", st["h3"]))
        story.append(
            _kv_table(
                [
                    ("Email / Format Valid", f"{em.email_address} (Valid={em.format_valid})"),
                    ("Domain / MX Records", f"{em.domain} | MX={', '.join(em.mx_records[:3]) or 'None'}"),
                    ("SPF / DKIM / DMARC", f"SPF={'Present' if em.spf_record else 'Missing'} | DKIM={em.dkim_status} | DMARC={'Present' if em.dmarc_record else 'Missing'}"),
                    ("Breach Check", f"{em.breach_check_status} (Count={em.breach_count if em.breach_count is not None else 'N/A'})"),
                    ("Risk Classification", f"{em.risk_classification} ({em.security_assessment})"),
                    ("Provider Attribution", em.provider_name),
                ],
                st,
            )
        )

    if not (phone_recs or imei_recs or email_recs):
        story.append(
            _kv_table(
                [
                    ("Primary Target", inv.normalized_identifier or inv.identifier),
                    ("Category", inv.category.upper()),
                    ("Note", "Primary technical records for this category are detailed on Page 4 (Deep Research)."),
                ],
                st,
            )
        )
    story.append(PageBreak())

    # ================= PAGE 3: PROVIDER RESULTS =================
    story.append(Paragraph("PAGE 3 — PROVIDER RESULTS", st["h2"]))
    story.append(Paragraph("Provider execution logs, record provenance, duplicate detection, and conflict analysis.", st["sub"]))

    if provider_results:
        pr_rows = [
            [
                pr.module_name.upper(),
                pr.provider_name[:34],
                pr.status.upper(),
                f"{pr.confidence:.2f}",
                "YES" if pr.is_duplicate else "NO",
                "YES" if pr.has_conflict else "NO",
                pr.id[:12],
            ]
            for pr in provider_results[:18]
        ]
        story.append(
            _grid_table(
                ["Module", "Provider", "Status", "Conf.", "Dup", "Conflict", "Record ID"],
                pr_rows,
                st,
                [20 * mm, 54 * mm, 24 * mm, 14 * mm, 14 * mm, 18 * mm, 36 * mm],
            )
        )
    else:
        story.append(Paragraph("No provider records logged.", st["body"]))
    story.append(PageBreak())

    # ================= PAGE 4: LINKED RECORDS =================
    story.append(Paragraph("PAGE 4 — LINKED RECORDS", st["h2"]))
    story.append(Paragraph("Technical infrastructure, public social OSINT, network, vehicle, and financial metadata.", st["sub"]))

    if domain_recs:
        d = domain_recs[0]
        story.append(Paragraph("Domain & Infrastructure Intelligence", st["h3"]))
        story.append(
            _kv_table(
                [
                    ("Domain", d.domain),
                    ("A / AAAA Records", f"A={', '.join(d.a_records[:4]) or 'None'} | AAAA={', '.join(d.aaaa_records[:2]) or 'None'}"),
                    ("NS / MX Records", f"NS={', '.join(d.ns_records[:3]) or 'None'} | MX={', '.join(d.mx_records[:2]) or 'None'}"),
                    ("RDAP Registration", f"Registered={d.rdap_info.get('registration_date', 'UNAVAILABLE')} | Expires={d.rdap_info.get('expiration_date', 'UNAVAILABLE')}"),
                    ("TLS Configuration", f"Supported={d.tls_info.get('tls_supported')} | Proto={d.tls_info.get('protocol_version', 'N/A')}"),
                    ("CT Log Certificates", f"{len(d.ct_references or [])} recent entries via crt.sh"),
                ],
                st,
            )
        )
        story.append(Spacer(1, 3 * mm))

    if ip_recs:
        ip = ip_recs[0]
        story.append(Paragraph("IP Network Intelligence", st["h3"]))
        story.append(
            _kv_table(
                [
                    ("IP / Version / Public", f"{ip.ip_address} (IPv{ip.ip_version}, Public={ip.is_public})"),
                    ("ASN / ISP / Org", f"{ip.asn or 'N/A'} | {ip.isp or 'N/A'} | {ip.organization or 'N/A'}"),
                    ("Est. Network Location", f"{ip.estimated_city or 'N/A'}, {ip.estimated_region or 'N/A'}, {ip.estimated_country or 'N/A'}"),
                    ("Reverse DNS / Reputation", f"PTR={ip.reverse_dns or 'None'} | Rep={ip.reputation_status}"),
                    ("Disclaimer", ip.geolocation_disclaimer),
                ],
                st,
            )
        )
        story.append(Spacer(1, 3 * mm))

    if social_recs:
        story.append(Paragraph("Public Social Media OSINT", st["h3"]))
        s_rows = [
            [s.platform, s.username, s.existence_status, s.profile_url[:48]]
            for s in social_recs[:10]
        ]
        story.append(_grid_table(["Platform", "Handle", "Status", "Public URL"], s_rows, st, [26 * mm, 30 * mm, 44 * mm, 80 * mm]))
        story.append(Spacer(1, 3 * mm))

    if vehicle_recs:
        v = vehicle_recs[0]
        story.append(Paragraph("Vehicle Intelligence", st["h3"]))
        story.append(
            _kv_table(
                [
                    ("Registration / VIN", f"{v.registration_or_vin} ({v.input_type}, Valid={v.format_valid})"),
                    ("Make / Model", f"{v.manufacturer or 'UNAVAILABLE'} {v.model or ''}".strip()),
                    ("Vehicle Status", v.vehicle_status),
                ],
                st,
            )
        )
        story.append(Spacer(1, 3 * mm))

    if upi_recs:
        u = upi_recs[0]
        story.append(Paragraph("UPI & Financial Metadata", st["h3"]))
        story.append(
            _kv_table(
                [
                    ("UPI VPA / Syntax", f"{u.upi_id} (Valid={u.syntax_valid})"),
                    ("PSP / Bank", f"{u.psp_provider or 'UNAVAILABLE'} / {u.bank_name or 'UNAVAILABLE'}"),
                    ("IFSC Metadata", f"{u.ifsc_code or 'Not Provided'} ({u.ifsc_metadata.get('BRANCH', 'N/A')})"),
                    ("Merchant Verification", u.merchant_verification),
                ],
                st,
            )
        )

    if not (domain_recs or ip_recs or social_recs or vehicle_recs or upi_recs):
        story.append(Paragraph("No secondary technical modules were required for this investigation scope.", st["body"]))
    story.append(PageBreak())

    # ================= PAGE 5: CORRELATION ANALYSIS =================
    story.append(Paragraph("PAGE 5 — CORRELATION ANALYSIS", st["h2"]))
    story.append(Paragraph("Correlated entities, independent source verification, and classification confidence.", st["sub"]))

    if correlations:
        c_rows = [
            [
                c.entity_type,
                c.entity_value[:32],
                c.classification,
                "YES" if c.sources_independent else "NO",
                f"{c.confidence_score:.2f}",
                c.rationale[:55],
            ]
            for c in correlations[:14]
        ]
        story.append(
            _grid_table(
                ["Entity Type", "Value", "Classification", "Indep.", "Conf.", "Rationale"],
                c_rows,
                st,
                [26 * mm, 38 * mm, 26 * mm, 14 * mm, 14 * mm, 62 * mm],
            )
        )
    else:
        story.append(Paragraph("No entity correlations established.", st["body"]))

    warnings = summary.get("warnings", [])
    if warnings:
        story.append(Spacer(1, 4 * mm))
        story.append(Paragraph("DATA-QUALITY WARNINGS & LIMITATIONS", st["h3"]))
        for w in warnings[:8]:
            story.append(Paragraph(f"! {_safe_text(w)}", st["warn"]))
    story.append(PageBreak())

    # ================= PAGE 6: EVIDENCE AND LIMITATIONS =================
    story.append(Paragraph("PAGE 6 — EVIDENCE AND LIMITATIONS", st["h2"]))
    story.append(
        _kv_table(
            [
                ("Verification & Data Integrity", f"Report Code: {inv.report_code} | Generated: {generated_str} | Classification: {inv.confidence_label}"),
                ("Unavailable / Unconfigured Fields", ", ".join(summary.get("unavailable_fields", [])) or "None"),
                ("Duplicate / Conflicting Records", f"Duplicates: {summary.get('duplicate_records', 0)} | Conflicts: {summary.get('conflicting_records', 0)}"),
                ("IMEI / Phone / IP Limitations", "IMEI never reveals live GPS location or subscriber identity. Caller-ID labels are not confirmed SIM ownership. Approximate IP geolocation does not identify a physical street address."),
                ("Official Indian CEIR Notice", "For lost/stolen device blocking in India, file via official portals https://www.ceir.gov.in/ and https://www.sancharsaathi.gov.in/."),
            ],
            st,
        )
    )
    if warnings:
        story.append(Spacer(1, 3 * mm))
        story.append(Paragraph("DATA-QUALITY WARNINGS", st["h3"]))
        for w in warnings[:8]:
            story.append(Paragraph(f"! {_safe_text(w)}", st["warn"]))
    story.append(PageBreak())

    # ================= PAGE 7: LEGAL DISCLAIMER AND SOURCE REFERENCES =================
    story.append(Paragraph("PAGE 7 — LEGAL DISCLAIMER AND SOURCE REFERENCES", st["h2"]))
    story.append(
        _kv_table(
            [
                ("Platform & Verification ID", f"{settings.APP_NAME} | Verification ID: {verification_id}"),
                ("Non-Government Declaration", "ISTARON INTELLIGENCE is a private, non-government OSINT software platform and has no affiliation with law enforcement, telecom regulators, or government agencies."),
                ("Authorized-Use Statement", "This report was generated exclusively for an authorized investigation declared by the authenticated user. Missing fields are never fabricated."),
                ("Privacy & Retention Policy", "ISTARON does not access private subscriber databases, bank balances, private messages, passwords, or real-time GPS coordinates. Subject to user retention limits."),
                ("User Responsibility", "The investigator bears sole legal responsibility for compliance with applicable privacy, telecom, and data-protection laws (GDPR, DPDP, etc.)."),
                ("Primary Source References", ", ".join(sorted({pr.provider_name for pr in provider_results})) or "None"),
            ],
            st,
        )
    )

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=22 * mm,
        bottomMargin=18 * mm,
        title=f"ISTARON Intelligence Dossier {inv.report_code}",
        author="ISTARON INTELLIGENCE",
    )
    doc.build(
        story,
        onFirstPage=lambda c, d: _draw_page_chrome(c, d, inv.report_code, generated_str),
        onLaterPages=lambda c, d: _draw_page_chrome(c, d, inv.report_code, generated_str),
    )

    pdf_bytes = Path(out_path).read_bytes()
    sha256 = hashlib.sha256(pdf_bytes).hexdigest()

    # Count actual pages via pypdf
    page_count = 7
    try:
        from pypdf import PdfReader
        page_count = len(PdfReader(str(out_path)).pages)
    except Exception:
        pass

    rf = ReportFile(
        investigation_id=inv.id,
        user_id=inv.user_id,
        report_code=inv.report_code,
        file_name=file_name,
        file_path=str(out_path),
        file_size_bytes=len(pdf_bytes),
        sha256_checksum=sha256,
        verification_id=verification_id,
        page_count=page_count,
    )
    db.add(rf)
    db.commit()
    db.refresh(rf)
    return rf


def generate_ceir_case_pdf(case) -> bytes:
    import io
    buf = io.BytesIO()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    st = _styles()
    story: List[Any] = [
        Paragraph("ISTARON INTELLIGENCE — CEIR CASE SUPPORT SUMMARY", st["h2"]),
        Paragraph(f"Case Number: {_safe_text(case.case_number)} | Status: {_safe_text(case.status)}", st["sub"]),
        _kv_table(
            [
                ("Case Number", case.case_number),
                ("FIR / Police Complaint Ref", case.fir_reference or "UNAVAILABLE"),
                ("Police Station", case.police_station or "UNAVAILABLE"),
                ("IMEI 1", case.imei_1),
                ("IMEI 2", case.imei_2 or "N/A"),
                ("Device Brand / Model", f"{case.device_brand or ''} {case.device_model or ''}".strip() or "UNAVAILABLE"),
                ("Official CEIR Request ID", case.ceir_request_id or "PENDING"),
                ("Incident Date", case.incident_date or "UNAVAILABLE"),
                ("Official CEIR Portal", "https://www.ceir.gov.in/ | https://www.sancharsaathi.gov.in/"),
            ],
            st,
        ),
        Spacer(1, 4 * mm),
        Paragraph("TRACEABILITY UPDATES (OFFICIAL CHANNELS ONLY)", st["h3"]),
    ]
    updates = case.traceability_updates or []
    if updates:
        story.append(
            _grid_table(
                ["Timestamp", "Source", "Channel", "Note"],
                [[u.get("timestamp", ""), u.get("source", ""), u.get("channel", ""), u.get("note", "")] for u in updates],
                st,
                [38 * mm, 36 * mm, 36 * mm, 70 * mm],
            )
        )
    else:
        story.append(Paragraph("No traceability updates recorded yet.", st["body"]))

    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("EVIDENCE ATTACHMENTS & SHA-256 INTEGRITY", st["h3"]))
    items = case.evidence_items or []
    if items:
        story.append(
            _grid_table(
                ["Title", "Filename", "Source", "SHA-256"],
                [[it.get("title", ""), it.get("filename", ""), it.get("source", ""), it.get("sha256", "")] for it in items],
                st,
                [35 * mm, 35 * mm, 35 * mm, 75 * mm],
            )
        )
    else:
        story.append(Paragraph("No evidence items attached.", st["body"]))

    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("DISCLAIMER: ISTARON is a private non-government case-documentation platform. It does not access, scrape, or automate the official DoT CEIR portal.", st["warn"]))

    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=22 * mm, bottomMargin=18 * mm)
    doc.build(
        story,
        onFirstPage=lambda c, d: _draw_page_chrome(c, d, case.case_number, now),
        onLaterPages=lambda c, d: _draw_page_chrome(c, d, case.case_number, now),
    )
    return buf.getvalue()


def generate_police_case_pdf(case, notes: list, evidence: list) -> bytes:
    import io
    buf = io.BytesIO()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    st = _styles()
    story: List[Any] = [
        Paragraph("ISTARON INTELLIGENCE — INVESTIGATION CASE SUMMARY", st["h2"]),
        Paragraph(f"Case Ref: {_safe_text(case.case_reference)} | Status: {_safe_text(case.status)}", st["sub"]),
        _kv_table(
            [
                ("Case Reference", case.case_reference),
                ("FIR / Complaint Reference", case.fir_reference or "UNAVAILABLE"),
                ("Authorized Investigator", f"{case.investigator_name} ({case.investigator_badge_id or 'ID Not Specified'})"),
                ("Organization / Unit", case.organization or "UNAVAILABLE"),
                ("Investigation Purpose", case.purpose),
                ("Linked Investigations", ", ".join(case.linked_investigation_ids or []) or "None"),
            ],
            st,
        ),
        Spacer(1, 4 * mm),
        Paragraph("INVESTIGATION TIMELINE & CASE NOTES", st["h3"]),
    ]
    if notes:
        story.append(
            _grid_table(
                ["Timestamp", "Author", "Source", "Content"],
                [[n.created_at.strftime("%Y-%m-%d %H:%M UTC"), n.author_name, n.source, n.content] for n in notes],
                st,
                [36 * mm, 32 * mm, 32 * mm, 80 * mm],
            )
        )
    else:
        story.append(Paragraph("No case notes recorded.", st["body"]))

    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("EVIDENCE LOG (SHA-256 INTEGRITY CHECKSUMS)", st["h3"]))
    if evidence:
        story.append(
            _grid_table(
                ["Title", "Type", "Source", "SHA-256 Hash"],
                [[e.title, e.evidence_type, e.source_attribution, e.sha256_hash] for e in evidence],
                st,
                [36 * mm, 24 * mm, 38 * mm, 82 * mm],
            )
        )
    else:
        story.append(Paragraph("No evidence items logged.", st["body"]))

    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("COMPLIANCE NOTICE: ISTARON is a private non-government software tool for organizing authorized digital evidence. No government or police affiliation is claimed.", st["warn"]))

    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=22 * mm, bottomMargin=18 * mm)
    doc.build(
        story,
        onFirstPage=lambda c, d: _draw_page_chrome(c, d, case.case_reference, now),
        onLaterPages=lambda c, d: _draw_page_chrome(c, d, case.case_reference, now),
    )
    return buf.getvalue()
