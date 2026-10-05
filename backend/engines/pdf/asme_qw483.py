"""
ASME QW-483 PQR PDF Generator
Generates PQR documents per ASME Section IX QW-483.
"""

from typing import Dict, Any, List
from io import BytesIO
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, HRFlowable
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.lib.colors import Color, black, white
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from xml.sax.saxutils import escape as _xml_escape
from ..pdf import PDFStyles, _p, _xml_escape, build_pwps_doc_template


def generate_asme_qw483_pqr_pdf(pqr_data: Dict[str, Any]) -> bytes:
    """Generate ASME Section IX QW-483 PQR PDF document."""
    pqr_data = {k: _xml_escape(str(v)) if isinstance(v, str) else v for k, v in pqr_data.items()}
    
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=15*mm, rightMargin=15*mm,
        topMargin=15*mm, bottomMargin=15*mm
    )
    styles = PDFStyles()
    story = []
    
    # Header
    story.append(_p("ASME SECTION IX — QW-483 PQR", PDFStyles().get('title')))
    story.append(_p(f"PQR No: {pqr_data.get('pqr_number', 'PQR-001')}", PDFStyles().get('subtitle')))
    story.append(Spacer(1, 10))
    
    # Company info
    company_data = [
        ["Şirket", pqr_data.get('company', ''), "Tarih", pqr_data.get('certified_date', '')],
        ["PQR No", pqr_data.get('pqr_number', ''), "Revizyon", pqr_data.get('revision', '0')],
    ]
    story.append(Table(company_data, colWidths=[80, 100, 80, 100], style=PDFStyles().table()))
    story.append(Spacer(1, 10))
    
    # Essential Variables
    sections = [
        ("QW-401", "Kaynak Prosedürü", [
            ["Kaynak Proses", pqr_data.get('welding_process', '')],
            ["SMAW Elektrot Sınıfı", pqr_data.get('filler_metal_class', '')],
            ["F-No / A-No", f"F-{pqr_data.get('f_number', '')} / A-{pqr_data.get('a_number', '')}"],
            ["Kutuplama", pqr_data.get('polarity', '')],
            ["Koruyucu Gaz", pqr_data.get('shielding_gas', '')],
            ["Gaz Debisi", f"{pqr_data.get('gas_flow_rate_l_min', '')} L/dk"],
        ]),
        ("QW-402", "Kaynak Ağzı", [
            ["Bağlantı Tipi", pqr_data.get('joint_type', '')],
            ["Pah Açısı", f"{pqr_data.get('bevel_angle', '')}°"],
            ["Kök Açığı", f"{pqr_data.get('root_gap', '')} mm"],
            ["Kök Yüzü", f"{pqr_data.get('root_face', '')} mm"],
            ["Altlık", 'Evet' if pqr_data.get('backing') else 'Hayır'],
            ["Kök Koruma Gazı", pqr_data.get('backing_gas', '')],
        ]),
        ("QW-403", "Temel Metal", [
            ["P-No / Group No", f"P-{pqr_data.get('p_number', '')} / Gr.{pqr_data.get('group_number', '')}"],
            ["Malzeme No", pqr_data.get('base_metal_1', '')],
            ["T Kalınlığı", f"{pqr_data.get('wall_thickness_mm', '')} mm"],
            ["Boru Çapı", f"{pqr_data.get('pipe_od_mm', '')} mm"],
            ["Pozisyon", pqr_data.get('position', '')],
            ["İlerleme", pqr_data.get('progression', '')],
        ]),
        ("QW-404", "Dolgu Metali", [
            ["Elektrot/Tel Sınıfı", pqr_data.get('filler_metal_class', '')],
            ["F-No", f"F-{pqr_data.get('f_number', '')}"],
            ["A-No", f"A-{pqr_data.get('a_number', '')}"],
            ["Marka", pqr_data.get('selected_brand', '')],
            ["Çap", f"{pqr_data.get('diameter_mm', '')} mm"],
        ]),
        ("QW-405", "Pozisyon", [
            ["Kaynak Pozisyonu", pqr_data.get('position', '')],
            ["İlerleme Yönü", pqr_data.get('progression', '')],
        ]),
        ("QW-406", "Ön Isıtma / Pasolar Arası", [
            ["Min Ön Isıtma", f"{pqr_data.get('preheat_c', '')} °C"],
            ["Max Pasolar Arası", f"{pqr_data.get('max_interpass_c', '')} °C"],
            ["Postheat", 'Evet' if pqr_data.get('postheat_applied') else 'Hayır'],
        ]),
        ("QW-407", "PWHT", [
            ["PWHT Uygulandı", 'Evet' if pqr_data.get('pwht_applied') else 'Hayır'],
            ["Sıcaklık", f"{pqr_data.get('pwht_temp_c', '')} °C"],
            ["Süre", f"{pqr_data.get('pwht_time_h', '')} saat"],
        ]),
        ("QW-408", "Gaz Koruma", [
            ["Koruyucu Gaz", pqr_data.get('shielding_gas', '')],
            ["Gaz Debisi", f"{pqr_data.get('gas_flow_rate_l_min', '')} L/dk"],
            ["Kök Koruma Gazı", pqr_data.get('backing_gas', '')],
        ]),
        ("QW-409", "Elektriksel / Isı Girdisi", [
            ["Akım Tipi", pqr_data.get('current_type', 'DC')],
            ["Kutuplama", pqr_data.get('polarity', '')],
            ["Amperaj", f"{pqr_data.get('amperage', '')} A"],
            ["Gerilim", f"{pqr_data.get('voltage', '')} V"],
            ["Hız", f"{pqr_data.get('travel_speed_mm_min', '')} mm/dk"],
            ["Isı Girdisi", f"{pqr_data.get('heat_input_kj_mm', '')} kJ/mm"],
        ]),
        ("QW-410", "Teknik", [
            ["Teknik", pqr_data.get('technique', '')],
            ["Temizleme", pqr_data.get('cleaning_method', '')],
            ["Tek/Çok Paso", 'Tek' if pqr_data.get('single_pass') else 'Çoklu'],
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
    
    story.append(_p("ASME SECTION IX — QW-483 PQR", PDFStyles().get('title')))
    story.append(_p(f"PQR No: {pqr_data.get('pqr_number', 'PQR-001')}", PDFStyles().get('subtitle')))
    story.append(Spacer(1, 10))
    
    # Company info
    company_data = [
        ["Şirket", pqr_data.get('company', ''), "Tarih", pqr_data.get('certified_date', '')],
        ["PQR No", pqr_data.get('pqr_number', ''), "Revizyon", pqr_data.get('revision', '0')],
    ]
    story.append(Table(company_data, colWidths=[80, 100, 80, 100], style=PDFStyles().table()))
    story.append(Spacer(1, 10))
    
    # Test Results
    story.append(_p("Mekanik Test Sonuçları", PDFStyles().get('h1')))
    test_data = [["Test", "Sonuç", "Durum", "Standard"]]
    
    # Tensile
    tensile = pqr_data.get('test_results_data', {}).get('tensile', [])
    if tensile:
        for t in tensile:
            test_data.append([
                f"Çekme {t.get('id', '')}",
                f"{t.get('result', '')} MPa ({t.get('location', '')})",
                t.get('status', ''),
                "QW-150"
            ])
    
    # Bend
    bend = pqr_data.get('test_results_data', {}).get('bend', '')
    if bend:
        test_data.append(["Eğme", bend, "PASS", "QW-160"])
    
    # Impact
    impact = pqr_data.get('test_results_data', {}).get('impact', [])
    if impact:
        for i in impact:
            test_data.append([
                f"Çarpık {i.get('id', '')}",
                f"{i.get('energy', '')} J @ {i.get('temp', '')}°C",
                i.get('status', ''),
                "QW-170"
            ])
    
    t = Table(test_data, colWidths=[100, 150, 80, 80])
    t.setStyle(PDFStyles().table())
    story.append(t)
    story.append(Spacer(1, 10))
    
    # Variables sections
    for section_code, section_title, variables in sections:
        story.append(_p(f"{section_code}: {section_title}", PDFStyles().get('h1')))
        
        variable_data = [["Değişken", "Değer"]]
        for var_name, var_value in variables:
            variable_data.append([_p(var_name, PDFStyles().get('cell_bold')), _p(var_value, PDFStyles().get('cell'))])
        
        t = Table(variable_data, colWidths=[150, 200])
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