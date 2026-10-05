"""
API 1104 pWPS PDF Generator
Generates pWPS documents per API 1104 22nd Edition.
"""

from typing import Dict, Any, List
from io import BytesIO
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether, PageBreak, HRFlowable
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT, TA_JUSTIFY
from reportlab.lib.colors import Color, black, white
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from xml.sax.saxutils import escape as _xml_escape
from ..pdf import PDFStyles, _p, _xml_escape, build_pwps_doc_template


def generate_api1104_pwps_pdf(pwps_data: Dict[str, Any]) -> bytes:
    """Generate API 1104 pWPS PDF document."""
    pwps_data = {k: _xml_escape(str(v)) if isinstance(v, str) else v for k, v in pwps_data.items()}
    
    buffer = BytesIO()
    doc = build_pwps_doc_template(buffer)
    styles = PDFStyles()
    story = []
    
    # Header
    story.append(_p("API 1104 (22nd Ed.) — pWPS BELGESİ", styles.get('title')))
    story.append(_p(f"Prosedür No: {pwps_data.get('doc_number', 'pWPS-001')}", styles.get('subtitle')))
    story.append(Spacer(1, 10))
    
    # Scope
    scope_data = [
        [_p("<b>Standart:</b>", styles.get('cell_bold')), _p("API 1104 (22nd Edition)", styles.get('cell'))],
        [_p("<b>Kapsam:</b>", styles.get('cell_bold')), _p(pwps_data.get('manufacturing_type', 'Girth Weld').replace('_', ' ').title(), styles.get('cell'))],
        [_p("<b>Uygulama Yöntemi:</b>", styles.get('cell_bold')), _p(pwps_data.get('application_method', 'manual').title(), styles.get('cell'))],
        [_p("<b>Kategori:</b>", styles.get('cell_bold')), _p(pwps_data.get('category', 'Category I'), styles.get('cell'))],
        [_p("<b>Boru Çapı (OD):</b>", styles.get('cell_bold')), _p(f"{pwps_data.get('pipe_od_mm', 0)} mm", styles.get('cell'))],
        [_p("<b>Et Kalınlığı:</b>", styles.get('cell_bold')), _p(f"{pwps_data.get('wall_thickness_mm', 0)} mm", styles.get('cell'))],
    ]
    story.append(Table(scope_data, colWidths=[140, 180], style=PDFStyles().table()))
    story.append(Spacer(1, 10))
    
    # Base Metal
    story.append(_p("1. ANA MALZEME", styles.get('h1')))
    bm_data = [
        [_p("<b>Ana Malzeme 1:</b>", styles.get('cell_bold')), _p(str(pwps_data.get('base_metal_1', '')), styles.get('cell'))],
        [_p("<b>Ana Malzeme 2:</b>", styles.get('cell_bold')), _p(str(pwps_data.get('base_metal_2', '')), styles.get('cell'))],
        [_p("<b>SMYS (ksi):</b>", styles.get('cell_bold')), _p(str(pwps_data.get('base_metal_smys_ksi', '')), styles.get('cell'))],
    ]
    story.append(Table(bm_data, colWidths=[140, 180], style=PDFStyles().table()))
    story.append(Spacer(1, 10))
    
    # Welding Process
    story.append(_p("2. KAYNAK PROSESİ", styles.get('h1')))
    proc_data = [
        [_p("<b>Kaynak Proses:</b>", styles.get('cell_bold')), _p(str(pwps_data.get('welding_process', '')), styles.get('cell'))],
        [_p("<b>Pozisyon:</b>", styles.get('cell_bold')), _p(str(pwps_data.get('position', '')), styles.get('cell'))],
        [_p("<b>İlerleme Yönü:</b>", styles.get('cell_bold')), _p(str(pwps_data.get('progression', '')), styles.get('cell'))],
    ]
    story.append(Table(proc_data, colWidths=[140, 180], style=PDFStyles().table()))
    story.append(Spacer(1, 10))
    
    # Consumables
    story.append(_p("3. SARF MALZEME", styles.get('h1')))
    cons_data = [
        [_p("<b>Sınıflandırma:</b>", styles.get('cell_bold')), _p(str(pwps_data.get('filler_metal_class', '')), styles.get('cell'))],
        [_p("<b>Grup / F-No:</b>", styles.get('cell_bold')), _p(f"Grup {pwps_data.get('filler_group', '')}", styles.get('cell'))],
        [_p("<b>Marka:</b>", styles.get('cell_bold')), _p(str(pwps_data.get('selected_brand', '')), styles.get('cell'))],
        [_p("<b>Koruyucu Gaz:</b>", styles.get('cell_bold')), _p(str(pwps_data.get('shielding_gas', '')), styles.get('cell'))],
        [_p("<b>Gaz Debisi:</b>", styles.get('cell_bold')), _p(str(pwps_data.get('gas_flow_rate_l_min', '')), styles.get('cell'))],
        [_p("<b>Kutuplama:</b>", styles.get('cell_bold')), _p(str(pwps_data.get('polarity', '')), styles.get('cell'))],
    ]
    story.append(Table(cons_data, colWidths=[140, 180], style=PDFStyles().table()))
    story.append(Spacer(1, 10))
    
    # Joint Design
    story.append(_p("4. BAĞLANTI TASARIMI (JOINT DESIGN)", styles.get('h1')))
    joint_data = [
        [_p("<b>Kaynak Ağzı Tipi:</b>", styles.get('cell_bold')), _p(str(pwps_data.get('joint_type', '')), styles.get('cell'))],
        [_p("<b>Pah Açısı:</b>", styles.get('cell_bold')), _p(f"{pwps_data.get('bevel_angle', '')}°", styles.get('cell'))],
        [_p("<b>Kök Açığı (Root Gap):</b>", styles.get('cell_bold')), _p(f"{pwps_data.get('root_gap', '')} mm", styles.get('cell'))],
        [_p("<b>Kök Yüzü (Root Face):</b>", styles.get('cell_bold')), _p(f"{pwps_data.get('root_face', '')} mm", styles.get('cell'))],
        [_p("<b>Altlık (Backing):</b>", styles.get('cell_bold')), _p('Evet' if pwps_data.get('backing') else 'Hayır', styles.get('cell'))],
        [_p("<b>Kök Koruma Gazı:</b>", styles.get('cell_bold')), _p(str(pwps_data.get('backing_gas', '')), styles.get('cell'))],
    ]
    story.append(Table(joint_data, colWidths=[140, 180], style=PDFStyles().table()))
    story.append(Spacer(1, 10))
    
    # Thermal Parameters
    story.append(_p("5. ISIL PARAMETRELER", styles.get('h1')))
    thermal_data = [
        [_p("<b>Ön Isıtma Min:</b>", styles.get('cell_bold')), _p(f"{pwps_data.get('preheat_c', '')} °C", styles.get('cell'))],
        [_p("<b>Max. Pasolar Arası Sıcaklık:</b>", styles.get('cell_bold')), _p(f"{pwps_data.get('max_interpass_c', '')} °C", styles.get('cell'))],
        [_p("<b>Postheat:</b>", styles.get('cell_bold')), _p('Evet' if pwps_data.get('postheat_applied') else 'Hayır', styles.get('cell'))],
        [_p("<b>PWHT:</b>", styles.get('cell_bold')), _p('Evet' if pwps_data.get('pwht_applied') else 'Hayır', styles.get('cell'))],
        [_p("<b>Isı Girdisi:</b>", styles.get('cell_bold')), _p(f"{pwps_data.get('heat_input_kj_mm', '')} kJ/mm", styles.get('cell'))],
        [_p("<b>İlerleme Hızı:</b>", styles.get('cell_bold')), _p(f"{pwps_data.get('travel_speed_mm_min', '')} mm/dk", styles.get('cell'))],
    ]
    story.append(Table(thermal_data, colWidths=[140, 180], style=PDFStyles().table()))
    story.append(Spacer(1, 10))
    
    # Pass Sequence
    story.append(_p("6. PASO DİZİLİMİ (WELDING SEQUENCE)", styles.get('h1')))
    passes = pwps_data.get('passes', [])
    if passes:
        pass_data = [[
            _p("<b>#</b>", styles.get('cell_header')),
            _p("<b>Adı</b>", styles.get('cell_header')),
            _p("<b>Tip</b>", styles.get('cell_header')),
            _p("<b>Kalınlık (mm)</b>", styles.get('cell_header')),
            _p("<b>Proses</b>", styles.get('cell_header')),
            _p("<b>Progresyon</b>", styles.get('cell_header')),
            _p("<b>Marka</b>", styles.get('cell_header')),
            _p("<b>Çap (mm)</b>", styles.get('cell_header')),
            _p("<b>Dolgu Metal</b>", styles.get('cell_header')),
            _p("<b>Arc Energy (kJ/mm)</b>", styles.get('cell_header')),
            _p("<b>Net HI (kJ/mm)</b>", styles.get('cell_header')),
            _p("<b>Hız (mm/dk)</b>", styles.get('cell_header')),
            _p("<b>Akım (A)</b>", styles.get('cell_header')),
            _p("<b>Gerilim (V)</b>", styles.get('cell_header')),
        ]]
        
        for i, p in enumerate(passes):
            pass_data.append([
                _p(str(i+1), styles.get('cell')),
                _p(str(p.get('pass_name', '')), styles.get('cell')),
                _p(str(p.get('pass_type', '')), styles.get('cell')),
                _p(str(p.get('layer_thickness_mm', '')), styles.get('cell')),
                _p(str(p.get('welding_process', '')), styles.get('cell')),
                _p(str(p.get('progression', '')), styles.get('cell')),
                _p(str(p.get('brand', '')), styles.get('cell')),
                _p(str(p.get('diameter_mm', '')), styles.get('cell')),
                _p(str(p.get('filler_classification', '')), styles.get('cell')),
                _p(str(p.get('arc_energy_kj_mm', '')), styles.get('cell')),
                _p(str(p.get('net_heat_input_kj_mm', '')), styles.get('cell')),
                _p(str(p.get('travel_speed_mm_min', '')), styles.get('cell')),
                _p(str(p.get('amperage', '')), styles.get('cell')),
                _p(str(p.get('voltage', '')), styles.get('cell')),
            ])
        
        t = Table(pass_data, colWidths=[20, 50, 40, 40, 40, 45, 50, 35, 55, 50, 50, 40, 40, 40])
        t.setStyle(PDFStyles().table(compact=True))
        story.append(t)
    
    # Build
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=15*mm, rightMargin=15*mm,
        topMargin=15*mm, bottomMargin=15*mm
    )
    doc.build(story)
    return buffer.getvalue()