"""
Audit Report PDF Generator - Form QW/API audit compliance certificate and report.
"""

import io
import datetime
from typing import Dict, Any, List, Optional
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, KeepTogether, HRFlowable
)
from backend.engines.pdf.base import (
    FONT_REGULAR, FONT_BOLD, _sanitize_tree,
    _table_style_header_panel, _table_style_card_panel, _table_style_bordered_box
)


def generate_audit_report_pdf(audit_result: Dict[str, Any], wps_data: Dict[str, Any], pqr_data: Dict[str, Any]) -> bytes:
    """
    Produces a professional, high-contrast engineering audit report PDF.
    """
    audit_result = _sanitize_tree(audit_result)
    wps_data = _sanitize_tree(wps_data)
    pqr_data = _sanitize_tree(pqr_data)
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, 
        pagesize=A4,
        rightMargin=36, 
        leftMargin=36, 
        topMargin=36, 
        bottomMargin=36
    )
    story = []
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName=FONT_BOLD,
        fontSize=16,
        leading=20,
        textColor=colors.HexColor('#0f172a'),
        alignment=1
    )
    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName=FONT_REGULAR,
        fontSize=10,
        leading=14,
        textColor=colors.HexColor('#475569'),
        alignment=1
    )
    h2_style = ParagraphStyle(
        'Heading2',
        parent=styles['Normal'],
        fontName=FONT_BOLD,
        fontSize=12,
        leading=16,
        textColor=colors.HexColor('#1e293b'),
        spaceBefore=12,
        spaceAfter=6
    )
    cell_style = ParagraphStyle(
        'CellText',
        parent=styles['Normal'],
        fontName=FONT_REGULAR,
        fontSize=8,
        leading=11,
        textColor=colors.HexColor('#1e293b')
    )
    cell_bold = ParagraphStyle(
        'CellBold',
        parent=styles['Normal'],
        fontName=FONT_BOLD,
        fontSize=8,
        leading=11,
        textColor=colors.HexColor('#0f172a')
    )

    # Header
    story.append(Paragraph("BAĞIMSIZ WPS UYUMLULUK VE DENETİM RAPORU", title_style))
    story.append(Paragraph("WPS & PQR Compliance Audit Certificate — API 1104 / ASME Section IX", subtitle_style))
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#0284c7'), spaceAfter=12))

    # Overall Status Box
    is_pass = audit_result.get("is_compliant", False)
    status_bg = colors.HexColor('#dcfce7') if is_pass else colors.HexColor('#fee2e2')
    status_fg = colors.HexColor('#166534') if is_pass else colors.HexColor('#991b1b')
    status_text = "UYGUN - İMALATA ONAYLI (PASS)" if is_pass else "UYGUNSUZ - REDDEDİLDİ (FAIL)"
    report_date = str(wps_data.get("certified_date") or pqr_data.get("certified_date") or datetime.date.today().isoformat())

    status_table_data = [
        [
            Paragraph(f"<b>DENETİM SONUCU:</b> <font color='{status_fg}'><b>{status_text}</b></font>", cell_bold),
            Paragraph(f"<b>Tarih:</b> {report_date}", cell_style)
        ],
        [
            Paragraph(f"<b>Denetlenen WPS No:</b> {wps_data.get('doc_number', 'WPS-001')}", cell_style),
            Paragraph(f"<b>Referans PQR No:</b> {pqr_data.get('pqr_number', 'PQR-001')}", cell_style)
        ],
        [
            Paragraph(f"<b>Standart:</b> {pqr_data.get('standard', 'API 1104')} ({pqr_data.get('category', 'Category I')})", cell_style),
            Paragraph(f"<b>Uygulama Yöntemi:</b> {pqr_data.get('application_method', 'Manual').title()}", cell_style)
        ]
    ]
    status_table = Table(status_table_data, colWidths=[280, 240])
    status_table.setStyle(_table_style_card_panel(
        bg_color=status_bg,
        box_color=status_fg,
        grid_color="#cbd5e1",
        box_width=1.0,
        top_pad=6.0,
        bottom_pad=6.0,
        left_pad=8.0,
        right_pad=8.0,
    ))
    story.append(status_table)
    story.append(Spacer(1, 14))

    # Summary
    summary_msg = audit_result.get("summary_text", "")
    story.append(Paragraph(f"<b>Özet Mühendislik Değerlendirmesi:</b> {summary_msg}", cell_style))
    story.append(Spacer(1, 12))

    # Essential Variables Table
    story.append(Paragraph("Essential Variable ve Standart Parametre Kontrolleri", h2_style))
    
    audit_table_data = [
        [
            Paragraph("<b>Kontrol Edilen Parametre</b>", cell_bold),
            Paragraph("<b>Referans Standart Kuralı</b>", cell_bold),
            Paragraph("<b>Durum</b>", cell_bold),
            Paragraph("<b>Teknik Değerlendirme ve Bulgular</b>", cell_bold)
        ]
    ]

    for item in audit_result.get("audit_items", []):
        st = item.get("status", "PASS")
        st_color = "#16a34a" if st == "PASS" else ("#dc2626" if st == "FAIL" else "#d97706")
        st_badge = f"<font color='{st_color}'><b>{st}</b></font>"
        audit_table_data.append([
            Paragraph(item.get("parameter", ""), cell_bold),
            Paragraph(item.get("rule", ""), cell_style),
            Paragraph(st_badge, cell_style),
            Paragraph(item.get("details", ""), cell_style)
        ])

    audit_table = Table(audit_table_data, colWidths=[130, 95, 45, 250])
    audit_table.setStyle(_table_style_header_panel(
        header_bg="#f1f5f9",
        box_color="#94a3b8",
        grid_color="#e2e8f0",
        top_pad=4.0,
        bottom_pad=4.0,
        left_pad=4.0,
        right_pad=4.0,
        valign="TOP",
    ))
    story.append(audit_table)
    story.append(Spacer(1, 14))

    # Weld Pass / Layer Structure Summary
    wps_passes = wps_data.get("passes") or []
    if isinstance(wps_passes, list) and wps_passes:
        layer_map: Dict[int, int] = {}
        for _p in wps_passes:
            if not isinstance(_p, dict):
                continue
            try:
                _li = int(_p.get("layer_index") or 1)
            except (TypeError, ValueError):
                _li = 1
            try:
                _bc = int(_p.get("bead_count") or 1)
            except (TypeError, ValueError):
                _bc = 1
            layer_map[_li] = max(layer_map.get(_li, 1), max(1, _bc))
        _multi = {li: bc for li, bc in layer_map.items() if bc > 1}
        story.append(Paragraph("Kaynak Paso / Katman Yapısı", h2_style))
        layer_rows = [[
            Paragraph("<b>Katman</b>", cell_bold),
            Paragraph("<b>Yan Yana Pasolar (bead)</b>", cell_bold),
            Paragraph("<b>Durum</b>", cell_bold),
        ]]
        for _li in sorted(layer_map.keys()):
            _bc = layer_map[_li]
            layer_rows.append([
                Paragraph(f"L{_li}", cell_bold),
                Paragraph(str(_bc), cell_style),
                Paragraph("Çoklu-bead (Split-Pass)" if _bc > 1 else "Tek paso", cell_style),
            ])
        layer_table = Table(layer_rows, colWidths=[70, 120, 330])
        layer_table.setStyle(_table_style_header_panel(
            header_bg="#f1f5f9",
            box_color="#94a3b8",
            grid_color="#e2e8f0",
            top_pad=3.0,
            bottom_pad=3.0,
            left_pad=4.0,
            right_pad=4.0,
            valign="TOP",
        ))
        story.append(Paragraph(
            f"<font size=7 color='#64748b'>Toplam {len(wps_passes)} paso / {len(layer_map)} katman; "
            f"{len(_multi)} katmanda yan yana bead (Split-Pass). Tarama değeri; proje WPS/şartnamesine göre "
            f"teyit edilmelidir. Standart dayanak: ASME QW-410.9 / API 1104 Sec. 5.2.15.</font>",
            cell_style))
        story.append(Spacer(1, 4))
        story.append(layer_table)
        story.append(Spacer(1, 14))

    # Qualified Range Table
    story.append(Paragraph("Yasal İmalat Kapsama Alanı (Qualified Range)", h2_style))
    ranges = audit_result.get("qualified_ranges", {})
    range_table_data = [
        [Paragraph("<b>Değişken</b>", cell_bold), Paragraph("<b>PQR Tarafından Nitelendirilen Yasal Aralık</b>", cell_bold)]
    ]
    for k, v in ranges.items():
        title_k = k.replace("_", " ").title()
        range_table_data.append([
            Paragraph(title_k, cell_bold),
            Paragraph(str(v), cell_style)
        ])
    
    range_table = Table(range_table_data, colWidths=[180, 340])
    range_table.setStyle(_table_style_header_panel(
        header_bg="#f8fafc",
        box_color="#94a3b8",
        grid_color="#e2e8f0",
        top_pad=4.0,
        bottom_pad=4.0,
    ))
    story.append(range_table)
    story.append(Spacer(1, 20))

    # Signatures
    sig_data = [
        [
            Paragraph("<b>Denetçi (Auditor / QC Engineer):</b><br/><br/>İmza / Kaşe: ____________________", cell_style),
            Paragraph("<b>Kaynak Koordinatörü (IWE / EWE Onayı):</b><br/><br/>İmza / Tarih: ____________________", cell_style)
        ]
    ]
    sig_table = Table(sig_data, colWidths=[260, 260])
    sig_table.setStyle(_table_style_bordered_box(
        box_color="#cbd5e1",
        top_pad=10.0,
        bottom_pad=10.0,
        left_pad=10.0,
        right_pad=10.0,
    ))
    story.append(KeepTogether([sig_table]))

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()
