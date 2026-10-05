"""
ASME QW-482 pWPS PDF Generator
Generates pWPS documents per ASME Section IX QW-482.
"""

from typing import Dict, Any, List
from io import BytesIO
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.colors import Color, black, white
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from xml.sax.saxutils import escape as _xml_escape
from ..pdf import PDFStyles, _p, _xml_escape


def generate_asme_qw482_pdf(pwps_data: Dict[str, Any]) -> bytes:
    """Generate ASME Section IX QW-482 pWPS PDF document."""
    pwps_data = {k: _xml_escape(str(v)) if isinstance(v, str) else v for k, v in pwps_data.items()}
    
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=15*mm, rightMargin=15*mm,
        topMargin=15*mm, bottomMargin=15*mm
    )
    styles = PDFStyles()
    story = []
    
    # Header
    story.append(_p("ASME SECTION IX — QW-482 pWPS", PDFStyles().get('title')))
    story.append(_p(f"Prosedür No: {pwps_data.get('doc_number', 'pWPS-001')}", PDFStyles().get('subtitle')))
    story.append(Spacer(1, 10))
    
    # QW-482 Variables
    sections = [
        ("QW-401", "Kaynak Prosedürü Değişkenleri", [
            ["Kaynak Proses", pwps_data.get('welding_process', '')],
            ["SMAW Elektrot Sınıfı", pwps_data.get('filler_metal_class', '')],
            ["F-No / A-No", f"F-{pwps_data.get('f_number', '')} / A-{pwps_data.get('a_number', '')}"],
            ["Kutuplama", pwps_data.get('polarity', '')],
            ["Koruyucu Gaz", pwps_data.get('shielding_gas', '')],
            ["Gaz Debisi (L/dk)", pwps_data.get('gas_flow_rate_l_min', '')],
        ]),
        ("QW-402", "Kaynak Ağzı ve Bağlantı Tipi", [
            ["Bağlantı Tipi", pwps_data.get('joint_type', '')],
            ["Pah Açısı", f"{pwps_data.get('bevel_angle', '')}°"],
            ["Kök Açığı", f"{pwps_data.get('root_gap', '')} mm"],
            ["Kök Yüzü", f"{pwps_data.get('root_face', '')} mm"],
            ["Altlık", 'Evet' if pwps_data.get('backing') else 'Hayır'],
            ["Kök Koruma Gazı", pwps_data.get('backing_gas', '')],
        ]),
        ("QW-403", "Temel Metal", [
            ["P-No / Group No", f"P-{pwps_data.get('p_number', '')} / Gr.{pwps_data.get('group_number', '')}"],
            ["T Kalınlığı", f"{pwps_data.get('wall_thickness_mm', '')} mm"],
            ["Boru Çapı", f"{pwps_data.get('pipe_od_mm', '')} mm"],
            ["Pozisyon", pwps_data.get('position', '')],
            ["İlerleme", pwps_data.get('progression', '')],
        ]),
        ("QW-404", "Dolgu Metali", [
            ["Elektrot/Tel Sınıfı", pwps_data.get('filler_metal_class', '')],
            ["F-No", f"F-{pwps_data.get('f_number', '')}"],
            ["A-No", f"A-{pwps_data.get('a_number', '')}"],
            ["Marka", pwps_data.get('selected_brand', '')],
            ["Çap", f"{pwps_data.get('diameter_mm', '')} mm"],
        ]),
        ("QW-405", "Pozisyon", [
            ["Kaynak Pozisyonu", pwps_data.get('position', '')],
            ["İlerleme Yönü", pwps_data.get('progression', '')],
        ]),
        ("QW-406", "Ön Isıtma / Pasolar Arası Sıcaklık", [
            ["Min Ön Isıtma", f"{pwps_data.get('preheat_c', '')} °C"],
            ["Max Pasolar Arası", f"{pwps_data.get('max_interpass_c', '')} °C"],
            ["Postheat", 'Evet' if pwps_data.get('postheat_applied') else 'Hayır'],
        ]),
        ("QW-407", "PWHT", [
            ["PWHT Uygulandı", 'Evet' if pwps_data.get('pwht_applied') else 'Hayır'],
            ["Sıcaklık", f"{pwps_data.get('pwht_temp_c', '')} °C"],
            ["Süre", f"{pwps_data.get('pwht_time_h', '')} saat"],
        ]),
        ("QW-408", "Gaz Koruma", [
            ["Koruyucu Gaz", pwps_data.get('shielding_gas', '')],
            ["Gaz Debisi", f"{pwps_data.get('gas_flow_rate_l_min', '')} L/dk"],
            ["Kök Koruma Gazı", pwps_data.get('backing_gas', '')],
        ]),
        ("QW-409", "Elektriksel Karakteristikler", [
            ["Akım Tipi", pwps_data.get('current_type', 'DC')],
            ["Kutuplama", pwps_data.get('polarity', '')],
            ["Amperaj Aralığı", f"{pwps_data.get('amperage_min', '')}-{pwps_data.get('amperage_max', '')} A"],
            ["Gerilim Aralığı", f"{pwps_data.get('voltage_min', '')}-{pwps_data.get('voltage_max', '')} V"],
            ["Isı Girdisi", f"{pwps_data.get('heat_input_kj_mm', '')} kJ/mm"],
        ]),
        ("QW-410", "Teknik", [
            ["Teknik (Stringer/Weave)", pwps_data.get('technique', '')],
            ["Tek/Çok Paso", 'Tek' if pwps_data.get('single_pass') else 'Çoklu'],
            ["Temizleme Yöntemi", pwps_data.get('cleaning_method', '')],
        ]),
    ]
    
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=15*mm, rightMargin=15*mm,
        topMargin=15*mm, bottomMargin=15*mm
    )
    
    styles = PDFStyles()
    story = []
    
    story.append(_p("ASME SECTION IX — QW-482 pWPS", styles.get('title')))
    story.append(_p(f"Prosedür No: {pwps_data.get('doc_number', 'pWPS-001')}", PDFStyles().get('subtitle')))
    story.append(Spacer(1, 10))
    
    # Scope
    scope_data = [
        ["Prosedür No", pwps_data.get('doc_number', 'pWPS-001')],
        ["Revizyon", pwps_data.get('revision', '0')],
        ["Tarih", pwps_data.get('date', '')],
        ["Şirket", pwps_data.get('company', '')],
    ]
    story.append(Table(scope_data, colWidths=[100, 180], style=PDFStyles().table()))
    story.append(Spacer(1, 10))
    
    # Variables sections
    for section_code, section_title, variables in sections:
        story.append(_p(f"{section_code}: {section_title}", PDFStyles().get('h1')))
        
        var_data = [["Değişken", "Değer"]]
        for var_name, var_value in variables:
            var_data.append([_p(var_name, PDFStyles().get('cell_bold')), _p(var_value, PDFStyles().get('cell'))])
        
        t = Table(var_data, colWidths=[150, 200])
        t.setStyle(PDFStyles().table())
        story.append(t)
        story.append(Spacer(1, 8))
    
    # Signature block
    story.append(Spacer(1, 20))
    sig_data = [
        ["Hazırlayan:", "", "Tarih:", ""],
        ["Kontrol Eden:", "", "Tarih:", ""],
        ["Onaylayan:", "", "Tarih:", ""],
    ]
    story.append(Table(sig_data, colWidths=[80, 100, 80, 100], style=PDFStyles().table()))
    
    doc.build(story)
    return buffer.getvalue()