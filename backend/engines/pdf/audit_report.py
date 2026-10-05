"""
Audit Report PDF Generator
Generates professional WPS compliance audit certificates.
"""

from typing import Dict, Any, List
from io import BytesIO
from ..pdf import (
    PDFStyles, _p, _sanitize_tree, build_audit_doc_template
)


def generate_audit_report_pdf(
    audit_result: Dict[str, Any],
    wps_data: Dict[str, Any],
    pqr_data: Dict[str, Any]
) -> bytes:
    """
    Produces a professional, high-contrast engineering audit report PDF.
    """
    audit_result = _sanitize_tree(audit_result)
    wps_data = _sanitize_tree(wps_data)
    pqr_data = _sanitize_tree(pqr_data)
    
    buffer = BytesIO()
    doc = build_audit_doc_template(buffer)
    styles = PDFStyles()
    story = []
    
    # ================================================================
    # HEADER
    # ================================================================
    story.append(_p("BAĞIMSIZ WPS UYUMLULUK VE DENETİM RAPORU", styles.get('title')))
    story.append(_p("WPS & PQR Compliance Audit Certificate — API 1104 / ASME Section IX", styles.get('subtitle')))
    
    # Status badge
    status_text = "ONAYLANDI (PASS)" if audit_result.get('is_compliant') else "REDDEDİLDİ (FAIL)"
    status_fg = '#22c55e' if audit_result.get('is_compliant') else '#ef4444'
    story.append(Table([
        [_p(f"<b>DENETİM SONUCU:</b> <font color='{status_fg}'><b>{status_text}</b></font>", styles.get('cell_bold')),
         _p(f"<b>Tarih:</b> {audit_result.get('report_date', 'N/A')}", styles.get('cell'))],
    ], colWidths=[200, 120], style=styles.table()))
    story.append(Spacer(1, 6))
    
    # Reference info
    ref_data = [
        [_p("<b>Denetlenen WPS No:</b>", styles.get('cell_bold')), _p(wps_data.get('doc_number', 'WPS-001'), styles.get('cell'))],
        [_p("<b>Referans PQR No:</b>", styles.get('cell_bold')), _p(pqr_data.get('pqr_number', 'PQR-001'), styles.get('cell'))],
        [_p("<b>Standart:</b>", styles.get('cell_bold')), _p(f"{pqr_data.get('standard', 'API 1104')} ({pqr_data.get('category', 'Category I')})", styles.get('cell'))],
        [_p("<b>Uygulama Yöntemi:</b>", styles.get('cell_bold')), _p(pqr_data.get('application_method', 'Manual').title(), styles.get('cell'))],
    ]
    story.append(Table(ref_data, colWidths=[140, 180], style=PDFStyles().table()))
    story.append(Spacer(1, 10))
    
    # Summary
    summary_msg = audit_result.get('summary_text', '')
    story.append(_p(f"<b>Özet Mühendislik Değerlendirmesi:</b> {summary_msg}", styles.get('cell')))
    story.append(Spacer(1, 12))
    
    # ================================================================
    # ESSENTIAL VARIABLES TABLE
    # ================================================================
    story.append(_p("Essential Variable ve Standart Parametre Kontrolleri", styles.get('h1')))
    
    audit_items = audit_result.get('audit_items', [])
    table_data = [[
        _p("<b>Kontrol Edilen Parametre</b>", styles.get('cell_header')),
        _p("<b>Referans Standart Kuralı</b>", styles.get('cell_header')),
        _p("<b>Durum</b>", styles.get('cell_header')),
        _p("<b>Teknik Değerlendirme ve Bulgular</b>", styles.get('cell_header')),
    ]]
    
    for item in audit_items:
        status = item.get('status', 'SKIPPED')
        badge_color = '#22c55e' if status == 'PASS' else '#ef4444' if status == 'FAIL' else '#f59e0b' if status == 'WARNING' else '#64748b'
        st_badge = f"<font color='{badge_color}'><b>{status}</b></font>"
        
        table_data.append([
            _p(item.get('parameter', ''), styles.get('cell_bold')),
            _p(item.get('rule', ''), styles.get('cell')),
            _p(st_badge, styles.get('cell')),
            _p(item.get('details', ''), styles.get('cell')),
        ])
    
    table = Table(table_data, colWidths=[120, 100, 50, 200])
    table.setStyle(PDFStyles().table())
    story.append(table)
    story.append(Spacer(1, 12))
    
    # ================================================================
    # QUALIFIED RANGE TABLE
    # ================================================================
    story.append(_p("Yasal İmalat Kapsama Alanı (Qualified Range)", styles.get('h1')))
    
    qualified_ranges = audit_result.get('qualified_ranges', {})
    range_data = [[
        _p("<b>Değişken</b>", styles.get('cell_header')),
        _p("<b>PQR Tarafından Nitelendirilen Yasal Aralık</b>", styles.get('cell_header')),
    ]]
    
    for key, value in qualified_ranges.items():
        range_data.append([
            _p(key, styles.get('cell_bold')),
            _p(value, styles.get('cell')),
        ])
    
    if len(range_data) > 1:
        range_table = Table(range_data, colWidths=[150, 320])
        range_table.setStyle(PDFStyles().table())
        story.append(range_table)
    
    story.append(Spacer(1, 12))
    
    # ================================================================
    # REMEDIATIONS
    # ================================================================
    remediations = audit_result.get('remediations', [])
    if remediations:
        story.append(_p("Düzeltme Önerileri ve Otomatik Düzeltme Seçenekleri", styles.get('h1')))
        
        for rem in remediations:
            story.append(Spacer(1, 4))
            story.append(_p(f"<b>{rem.get('parameter', '')}</b> ({rem.get('status', '')})", styles.get('h2')))
            story.append(_p(f"Kural: {rem.get('rule', '')}", styles.get('small')))
            story.append(_p(f"Sorun: {rem.get('issue', '')}", styles.get('small')))
            story.append(_p(f"Öneri: {rem.get('remediation', '')}", styles.get('small')))
            
            if rem.get('can_auto_fix'):
                fix_items = [f"{k}={v}" for k, v in rem.get('auto_fix_data', {}).items()]
                story.append(_p(f"Otomatik Düzeltme: {', '.join(fix_items)}", styles.get('small')))
    
    # ================================================================
    # SIGNATURES
    # ================================================================
    story.append(Spacer(1, 20))
    story.append(HRFlowable(width="100%", thickness=1, color='#334155'))
    story.append(Spacer(1, 12))
    
    sig_data = [
        [_p("<b>Denetleyen Mühendis</b>", styles.get('cell_bold')), _p("", styles.get('cell'))],
        [_p("İmza / Tarih:", styles.get('small')), _p("", styles.get('small'))],
        [_p("<b>Onaylayan Yetkili</b>", styles.get('cell_bold')), _p("", styles.get('cell'))],
        [_p("İmza / Tarih:", styles.get('small')), _p("", styles.get('small'))],
    ]
    story.append(Table(sig_data, colWidths=[150, 200], style=PDFStyles().table()))
    
    # Build
    doc.build(story)
    return buffer.getvalue()