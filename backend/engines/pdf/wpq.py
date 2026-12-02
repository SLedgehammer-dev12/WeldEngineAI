"""
WPQ / WOPQ Performance Qualification Certificate PDF Generator
- ASME BPVC Section IX Form QW-484A (Welder) & Form QW-484B (Welding Operator)
- API 1104 Section 6 (Welder) & Section 12.6 (Operator)
- EN ISO 9606-1 (Welder) & EN ISO 14732 (Operator)
"""

import io
import json
from typing import Dict, Any
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, KeepTogether, HRFlowable
from backend.engines.pdf.base import (
    FONT_REGULAR,
    FONT_BOLD,
    _sanitize_tree,
    _table_style_header_panel,
    _table_style_bordered_box,
    _iso6947_label,
)
from backend.engines.wpq_engine import evaluate_wpq, evaluate_continuity


def generate_wpq_certificate_pdf(record: Dict[str, Any]) -> bytes:
    """Produces an official A4 WPQ (Welder) or WOPQ (Welding Operator) Qualification Certificate PDF."""
    rec = _sanitize_tree(dict(record or {}))
    role = "operator" if str(rec.get("qualification_role") or "welder").lower() == "operator" else "welder"
    std = str(rec.get("standard") or "ASME Section IX")
    pos = str(rec.get("position") or "6G")
    prog = str(rec.get("progression") or "vertical_down")
    proc = str(rec.get("welding_process") or ("SAW" if role == "operator" else "SMAW")).upper()
    coupon_t = float(rec.get("coupon_thickness_mm") or 10.0)
    coupon_od = float(rec["coupon_od_mm"]) if rec.get("coupon_od_mm") else None

    # Parse qualified_summary & positions safely
    summary = rec.get("qualified_summary")
    if isinstance(summary, str):
        try:
            summary = json.loads(summary)
        except (json.JSONDecodeError, TypeError):
            summary = {}
    if not isinstance(summary, dict) or not summary.get("form_reference"):
        summary = evaluate_wpq(
            standard=std,
            position=pos,
            coupon_thickness_mm=coupon_t,
            coupon_od_mm=coupon_od,
            welding_process=proc,
            progression=prog,
            product_form=str(rec.get("product_form") or "pipe"),
            qualification_role=role,
            backing_used=bool(rec.get("backing_used", True)),
            filler_f_number=rec.get("filler_f_number"),
            equipment_type=rec.get("equipment_type"),
            visual_control=str(rec.get("visual_control") or "direct"),
            auto_voltage_control=bool(rec.get("auto_voltage_control", False)),
            auto_joint_tracking=bool(rec.get("auto_joint_tracking", False)),
            test_date=rec.get("test_date"),
            last_continuity_date=rec.get("last_continuity_date"),
            expiry_date=rec.get("expiry_date"),
        )

    cont = rec.get("continuity") or summary.get("continuity") or evaluate_continuity(
        test_date=rec.get("test_date"),
        last_continuity_date=rec.get("last_continuity_date"),
        expiry_date=rec.get("expiry_date"),
    )

    q_positions = rec.get("qualified_positions") or summary.get("qualified_positions") or [pos]
    if isinstance(q_positions, str):
        try:
            q_positions = json.loads(q_positions)
        except (json.JSONDecodeError, TypeError):
            q_positions = [q_positions]
    q_pos_str = ", ".join(str(x) for x in q_positions)
    iso_lbl = _iso6947_label(pos, prog)
    form_ref = str(summary.get("form_reference") or ("ASME Form QW-484B" if role == "operator" else "ASME Form QW-484A"))

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=32, bottomMargin=32)
    styles = getSampleStyleSheet()
    story = []

    title_style = ParagraphStyle(
        "WpqTitle", parent=styles["Normal"], fontName=FONT_BOLD, fontSize=14, leading=18,
        textColor=colors.HexColor("#0f172a"), alignment=1,
    )
    sub_style = ParagraphStyle(
        "WpqSub", parent=styles["Normal"], fontName=FONT_REGULAR, fontSize=9, leading=13,
        textColor=colors.HexColor("#475569"), alignment=1,
    )
    h2_style = ParagraphStyle(
        "WpqH2", parent=styles["Normal"], fontName=FONT_BOLD, fontSize=10.5, leading=14,
        textColor=colors.HexColor("#0c4a6e"), spaceBefore=10, spaceAfter=4,
    )
    cell_style = ParagraphStyle(
        "WpqCell", parent=styles["Normal"], fontName=FONT_REGULAR, fontSize=8.5, leading=11.5,
        textColor=colors.HexColor("#1e293b"),
    )
    cell_bold = ParagraphStyle(
        "WpqCellBold", parent=styles["Normal"], fontName=FONT_BOLD, fontSize=8.5, leading=11.5,
        textColor=colors.HexColor("#0f172a"),
    )

    role_title = "KAYNAK OPERATÖRÜ PERFORMANS KALİFİKASYON SERTİFİKASI (WOPQ)" if role == "operator" else "KAYNAKÇI PERFORMANS KALİFİKASYON SERTİFİKASI (WPQ)"
    story.append(Paragraph(role_title, title_style))
    story.append(Paragraph(f"{std} — {form_ref}", sub_style))
    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=1.2, color=colors.HexColor("#0284c7")))
    story.append(Spacer(1, 8))

    # 1. Personnel & Identification
    story.append(Paragraph("1. PERSONEL VE SERTİFİKA BİLGİLERİ", h2_style))
    id_rows = [
        [Paragraph("<b>Sicil / Damga No:</b>", cell_bold), Paragraph(str(rec.get("welder_id") or "-"), cell_style),
         Paragraph("<b>Ad Soyad:</b>", cell_bold), Paragraph(str(rec.get("welder_name") or "-"), cell_style)],
        [Paragraph("<b>Rol / Kapsam:</b>", cell_bold), Paragraph("Kaynak Operatörü (WOPQ)" if role == "operator" else "Kaynakçı (WPQ)", cell_style),
         Paragraph("<b>Standart / Form:</b>", cell_bold), Paragraph(f"{std} ({form_ref})", cell_style)],
        [Paragraph("<b>Durum:</b>", cell_bold), Paragraph(str(rec.get("status") or "QUALIFIED"), cell_style),
         Paragraph("<b>Onaylayan:</b>", cell_bold), Paragraph(str(rec.get("certified_by") or "IWE Kaynak Mühendisi"), cell_style)],
    ]
    id_tbl = Table(id_rows, colWidths=[105, 155, 105, 155])
    id_tbl.setStyle(_table_style_bordered_box())
    story.append(KeepTogether(id_tbl))

    # 2. Test Coupon Actuals vs Qualified Scope
    story.append(Paragraph("2. TEST KUPONU VERİLERİ VE NİTELENDİRİLEN KAPSAM", h2_style))
    tmin = rec.get("qualified_thickness_min_mm", summary.get("qualified_thickness_min_mm"))
    tmax = rec.get("qualified_thickness_max_mm", summary.get("qualified_thickness_max_mm"))
    if tmin is None and tmax is None:
        t_range_str = "Sınırsız (WPS Sınırları Dahilinde)"
    else:
        t_range_str = f"{tmin if tmin is not None else '-'} mm — {f'{tmax} mm' if tmax is not None else 'Sınırsız (Max to be welded)'}"

    dmin = rec.get("qualified_diameter_min_mm", summary.get("qualified_diameter_min_mm"))
    dmax = rec.get("qualified_diameter_max_mm", summary.get("qualified_diameter_max_mm"))
    if dmin is None and dmax is None:
        d_range_str = str(summary.get("diameter_note") or "Tüm Çaplar / Sınırsız")
    else:
        d_range_str = f"{dmin if dmin is not None else '-'} mm — {f'{dmax} mm' if dmax is not None else 'Sınırsız'}"

    scope_rows = [
        [Paragraph("<b>Değişken</b>", cell_bold), Paragraph("<b>Test Kuponu (Actual)</b>", cell_bold), Paragraph("<b>Nitelendirilen Aralık (Qualified)</b>", cell_bold)],
        [Paragraph("Kaynak Prosesi", cell_bold), Paragraph(proc, cell_style), Paragraph(proc, cell_style)],
        [Paragraph("Kaynak Pozisyonu", cell_bold), Paragraph(f"{pos} (ISO 6947: {iso_lbl})", cell_style), Paragraph(q_pos_str, cell_style)],
        [Paragraph("İlerleme Yönü", cell_bold), Paragraph(prog, cell_style), Paragraph("Dikey pozisyonda test edilen yön esastır" if any(k in pos for k in ("3G", "5G", "6G", "3F", "5F", "6F")) else "Tüm yönler (Düz/Yatay)", cell_style)],
        [Paragraph("Kupon Kalınlığı (t)", cell_bold), Paragraph(f"{coupon_t:.2f} mm", cell_style), Paragraph(t_range_str, cell_style)],
        [Paragraph("Boru Dış Çapı (OD)", cell_bold), Paragraph(f"{coupon_od:.1f} mm" if coupon_od else "Plaka / Belirtilmedi", cell_style), Paragraph(d_range_str, cell_style)],
    ]
    scope_tbl = Table(scope_rows, colWidths=[125, 165, 230])
    scope_tbl.setStyle(_table_style_header_panel())
    story.append(KeepTogether(scope_tbl))

    # 3. Role-specific Essential Variables
    story.append(Paragraph("3. ROL BAZLI ZORUNLU DEĞİŞKENLER (ESSENTIAL VARIABLES)", h2_style))
    if role == "operator":
        op_ctrl = summary.get("operator_controls") or {}
        vis = str(rec.get("visual_control") or op_ctrl.get("visual_control") or "direct")
        vis_tr = "Doğrudan Görsel Kontrol (QW-361.2(a))" if vis == "direct" else "Uzaktan / Kamera Kontrollü (Remote Visual)"
        avc = bool(rec.get("auto_voltage_control", op_ctrl.get("auto_voltage_control", False)))
        track = bool(rec.get("auto_joint_tracking", op_ctrl.get("auto_joint_tracking", False)))
        eq = str(rec.get("equipment_type") or op_ctrl.get("equipment_type") or "Mekanize / Otomatik Kaynak Ünitesi")
        var_rows = [
            [Paragraph("<b>Ekipman / Makine Tipi:</b>", cell_bold), Paragraph(eq, cell_style)],
            [Paragraph("<b>Görsel Kontrol Tipi:</b>", cell_bold), Paragraph(vis_tr, cell_style)],
            [Paragraph("<b>Otomatik Voltaj Kontrolü (AVC):</b>", cell_bold), Paragraph("Var (QW-361.2(b) / Otomatik)" if avc else "Yok (Manuel Voltaj Ayarlı)", cell_style)],
            [Paragraph("<b>Otomatik Dikiş Takibi (Joint Tracking):</b>", cell_bold), Paragraph("Var (QW-361.2(c) / Seam Tracker)" if track else "Yok (Operatör Kılavuzlu)", cell_style)],
        ]
    else:
        backing_str = str(summary.get("qualified_backing") or ("Altlıklı" if rec.get("backing_used", 1) else "Altlıklı ve Altlıksız"))
        f_no = str(rec.get("filler_f_number") or "-")
        f_scope = ", ".join(summary.get("qualified_f_numbers") or []) or (f_no if f_no != "-" else "WPS ile uyumlu F-Grubu")
        var_rows = [
            [Paragraph("<b>Altlık Durumu (Backing / ss nb):</b>", cell_bold), Paragraph(backing_str, cell_style)],
            [Paragraph("<b>Test Dolgu Metal F-Numarası:</b>", cell_bold), Paragraph(f_no, cell_style)],
            [Paragraph("<b>Nitelendirilen F-No Kapsamı (QW-433):</b>", cell_bold), Paragraph(f_scope, cell_style)],
        ]
    var_tbl = Table(var_rows, colWidths=[190, 330])
    var_tbl.setStyle(_table_style_bordered_box())
    story.append(KeepTogether(var_tbl))

    # 4. 6-Month Continuity & Validity Block
    story.append(Paragraph("4. 6 AYLIK SÜREKLİLİK (CONTINUITY) VE GEÇERLİLİK TAKİBİ", h2_style))
    st_tr = {"ACTIVE": "AKTİF (Geçerli)", "EXPIRING_SOON": "SÜRESİ YAKLAŞIYOR (<=30 gün)", "EXPIRED": "SÜRESİ DOLMUŞ (Yenileme Gerekli)", "UNKNOWN": "TARİH BELİRTİLMEDİ"}.get(str(cont.get("status")), "BİLİNMİYOR")
    days_rem = cont.get("days_remaining")
    days_str = f"{days_rem} gün kaldı" if isinstance(days_rem, int) and days_rem >= 0 else (f"{abs(days_rem)} gün gecikmiş" if isinstance(days_rem, int) else "-")
    cont_rows = [
        [Paragraph("<b>Test Tarihi:</b>", cell_bold), Paragraph(str(rec.get("test_date") or "-"), cell_style),
         Paragraph("<b>Son Süreklilik Onayı:</b>", cell_bold), Paragraph(str(rec.get("last_continuity_date") or rec.get("test_date") or "-"), cell_style)],
        [Paragraph("<b>Sonraki Süreklilik Tarihi:</b>", cell_bold), Paragraph(str(cont.get("next_due_date") or rec.get("expiry_date") or "-"), cell_style),
         Paragraph("<b>Süreklilik Durumu:</b>", cell_bold), Paragraph(f"{st_tr} ({days_str})", cell_style)],
    ]
    cont_tbl = Table(cont_rows, colWidths=[125, 135, 130, 130])
    cont_tbl.setStyle(_table_style_bordered_box())
    story.append(KeepTogether(cont_tbl))

    story.append(Spacer(1, 10))
    story.append(Paragraph(f"<i>Dayanak: {summary.get('rule_basis', std)}</i>", cell_style))

    doc.build(story)
    return buffer.getvalue()
