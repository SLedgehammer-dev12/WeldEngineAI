"""
WPS PDF Generators - API 1104 WPS and ASME Section IX Form QW-482.
"""

import io
import math
import json
import datetime
from typing import Dict, Any, List, Optional
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, KeepTogether, HRFlowable
)
from backend.database.seed_data import ASME_MATERIALS, API5L_MATERIALS
from backend.engines.api1104_engine import (
    get_api1104_qualified_thickness_range,
    get_api1104_qualified_diameter_range
)
from backend.engines.asme_engine import get_asme_test_specimens_and_range
from backend.engines.audit.base import get_ano_from_catalog, get_fno_from_catalog
from backend.engines.iso15614_engine import (
    evaluate_iso15608_group,
    get_iso15614_thickness_range,
    get_iso15614_diameter_range
)
from backend.engines.pdf.base import (
    FONT_REGULAR, FONT_BOLD, _sanitize_tree, _doc_title,
    _table_style_header_panel, _table_style_card_panel, _table_style_bordered_box,
    _layer_bead_annotation, _layer_settings_note
)
from backend.engines.pdf.drawings import (
    create_2d_weld_joint_drawing,
    create_pqr_specimen_layout_drawing
)

def generate_api1104_pwps_pdf(pwps_data: Dict[str, Any]) -> bytes:
    """
    Produces official API Standard 1104 (22nd Edition) Welding Procedure Specification (WPS / pWPS).
    Strictly follows Section 5.2 (Items 5.2.1 through 5.2.17) & Section 12 requirements.
    """
    pwps_data = _sanitize_tree(pwps_data)
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, 
        pagesize=A4, 
        rightMargin=30, 

        leftMargin=30, 
        topMargin=26, 
        bottomMargin=26
    )
    story = []
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle('ApiTitle', fontName=FONT_BOLD, fontSize=13, leading=16, alignment=1, textColor=colors.HexColor('#0f172a'))
    subtitle_style = ParagraphStyle('ApiSub', fontName=FONT_REGULAR, fontSize=8.5, leading=11, alignment=1, textColor=colors.HexColor('#475569'))
    sec_hdr_style = ParagraphStyle('ApiSecHdr', fontName=FONT_BOLD, fontSize=8.5, leading=11, textColor=colors.HexColor('#0284c7'))
    cell_style = ParagraphStyle('ApiCell', fontName=FONT_REGULAR, fontSize=7.5, leading=9.5, textColor=colors.HexColor('#1e293b'))
    cell_bold = ParagraphStyle('ApiCellB', fontName=FONT_BOLD, fontSize=7.5, leading=9.5, textColor=colors.HexColor('#0f172a'))
    cell_header = ParagraphStyle('ApiCellH', fontName=FONT_BOLD, fontSize=7.5, leading=9.5, textColor=colors.HexColor('#0f172a'), alignment=1)

    # Document Header
    story.append(Paragraph(_doc_title("KAYNAK PROSEDÜR ŞARTNAMESİ (WPS / pWPS)", "WELDING PROCEDURE SPECIFICATION (WPS / pWPS)", pwps_data.get("lang", "bilingual")), title_style))
    story.append(Paragraph("Standard: <b>API Standard 1104 (22nd Edition, July 2021)</b> — Pipeline Transportation Systems", subtitle_style))
    story.append(Spacer(1, 4))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#0284c7'), spaceAfter=6))

    # Top Metadata Table
    doc_no = pwps_data.get("doc_number", "pWPS-API-001")
    cat = pwps_data.get("category", "Category I")
    app_method = str(pwps_data.get("application_method", "manual")).title()
    std_section = "Section 12 (Mechanized)" if pwps_data.get("application_method") in ["mechanized", "automatic"] else ("Annex B (In-Service)" if cat == "Annex B" else "Section 5 (Manual / Semi)")
    company_name = pwps_data.get("company_name", "Welding Engineering Dept.")
    doc_date = str(pwps_data.get("certified_date") or datetime.date.today().isoformat())

    meta_table_data = [
        [
            Paragraph(f"<b>Kuruluş / Şirket:</b> {company_name}", cell_style),
            Paragraph(f"<b>WPS / pWPS No:</b> <b>{doc_no}</b>", cell_bold),
            Paragraph(f"<b>Tarih:</b> {doc_date}", cell_style),
            Paragraph(f"<b>Revizyon:</b> {pwps_data.get('revision', '00')}", cell_style)
        ],
        [
            Paragraph(f"<b>Uygulama Kapsamı:</b> {std_section}", cell_style),
            Paragraph(f"<b>Yöntem (Method):</b> {app_method}", cell_style),
            Paragraph(f"<b>Kategori / Tokluk:</b> {cat}", cell_style),
            Paragraph(f"<b>İmalat Tipi:</b> {pwps_data.get('manufacturing_type', 'Boru Hattı Çevresel Kaynak')}", cell_style)
        ]
    ]
    meta_table = Table(meta_table_data, colWidths=[140, 140, 125, 130])
    meta_table.setStyle(_table_style_card_panel(
        box_color="#0284c7",
        bg_color="#f8fafc",
        grid_color="#cbd5e1",
        box_width=0.75,
        top_pad=3.0,
        bottom_pad=3.0,
        left_pad=4.0,
        right_pad=4.0,
    ))
    story.append(meta_table)
    story.append(Spacer(1, 6))

    # SECTION 1 & 2: Process, Base Metal & Dimensions (API 1104 §5.2.1, §5.2.2, §5.2.3)
    p_form = pwps_data.get("product_form", "pipe").upper()
    mat1 = pwps_data.get("base_metal_1", "API 5L X52")
    od = pwps_data.get("pipe_od_mm", 219.1)
    nps = pwps_data.get("pipe_nps", "8\"")
    t = pwps_data.get("wall_thickness_mm", 8.18)
    
    # Qualified ranges per API 1104
    std_route = "annex_b" if cat == "Annex B" else ("annex_a" if cat == "Annex A" else "section_5")
    app_m = pwps_data.get("application_method", "manual")
    t_calc = get_api1104_qualified_thickness_range(
        tested_t_mm=t,
        category=cat,
        application_method=app_m,
        standard_route=std_route
    )
    t_qualified = t_calc.get("display_range", f"{t} mm")

    d_calc = get_api1104_qualified_diameter_range(
        tested_d_mm=od,
        application_method=app_m,
        standard_route=std_route
    )
    d_qualified = d_calc.get("display_range", "Tüm Çaplar (All Diameters)")

    body_table_1 = [
        [Paragraph("<b>1. PROSES VE TEMEL MALZEME (API 1104 §5.2.1 & §5.2.2)</b>", sec_hdr_style), Paragraph("<b>2. BOYUT VE YASAL KAPSAM (API 1104 §5.2.3)</b>", sec_hdr_style)],
        [
            Paragraph(f"• <b>Kaynak Prosesi:</b> {pwps_data.get('welding_process', 'SMAW')}<br/>"
                      f"• <b>Uygulama Yöntemi:</b> {app_method}<br/>"
                      f"• <b>Temel Malzeme (Boru/Plaka):</b> {mat1}<br/>"
                      f"• <b>Standart SMYS / Dayanım:</b> API 5L Standart SMYS<br/>"
                      f"• <b>Ürün Formu:</b> {p_form}", cell_style),
            Paragraph(f"• <b>Anma Boyutu (NPS):</b> {nps} (Dış Çap: {od} mm)<br/>"
                      f"• <b>Nominal Et Kalınlığı (t):</b> {t} mm ({round(t/25.4, 3)}\")<br/>"
                      f"• <b>Nitelendirilen Çap Kapsamı:</b> {d_qualified}<br/>"
                      f"• <b>Nitelendirilen Kalınlık Kapsamı:</b> {t_qualified}<br/>"
                      f"• <b>Kategori / Tokluk Şartı:</b> {cat}", cell_style)
        ]
    ]
    t1 = Table(body_table_1, colWidths=[267, 268])
    t1.setStyle(_table_style_header_panel(
        box_color="#94a3b8",
        header_bg="#f1f5f9",
        grid_color="#e2e8f0",
        top_pad=3.0,
        bottom_pad=3.0,
        left_pad=4.0,
        right_pad=4.0,
    ))
    story.append(t1)
    story.append(Spacer(1, 5))

    # SECTION 3 & 4: Joint Design, Clamp, Cleaning, Positions (API 1104 §5.2.4, §5.2.8, §5.2.9, §5.2.10, §5.2.11, §5.2.12)
    pos = pwps_data.get("position", "5G")
    prog = pwps_data.get("progression", "vertical_down")
    prog_tr = "Aşağı Doğru (Vertical-Down / Downhill)" if "down" in str(prog).lower() else "Yukarı Doğru (Vertical-Up / Uphill)"
    
    cleaning = pwps_data.get('cleaning_method', 'Mekanik disk taşlama (kök) ve tel fırçalama')
    technique = pwps_data.get('technique', 'Düz çekme (kök) / Salınımlı (dolgu-kapak)')
    clamp = pwps_data.get('lineup_clamp', 'Dahili/Harici; kök paso min %50 bitmeden sökülemez')
    t_between = pwps_data.get('time_between_passes', 'Kök ve sıcak paso arası maksimum 5 dakika')
    gas_str = pwps_data.get('shielding_gas', 'N/A (SMAW Örtülü Elektrot)')
    gas_fl = pwps_data.get('gas_flow_rate_l_min', 0.0)
    pwht_str = pwps_data.get('pwht', 'Yok (As-Welded / None)')

    body_table_2 = [
        [Paragraph("<b>3. KAYNAK AĞZI VE TEKNİK (API 1104 §5.2.4 & §5.2.12)</b>", sec_hdr_style), Paragraph("<b>4. POZİSYON, KELEPÇE VE SÜRELER (API 1104 §5.2.8 - §5.2.11)</b>", sec_hdr_style)],
        [
            Paragraph(f"• <b>Kaynak Ağzı Tipi:</b> {pwps_data.get('joint_type', 'Single-V (Tek V)')}<br/>"
                      f"• <b>Ağız Açısı:</b> {pwps_data.get('bevel_angle', 30)}° (Toplam Kanal: {float(pwps_data.get('bevel_angle', 30))*2}°)<br/>"
                      f"• <b>Kök Boşluğu (Gap):</b> {pwps_data.get('root_gap_mm', 1.6)} mm | <b>Kök Yüzü:</b> {pwps_data.get('root_face_mm', 1.6)} mm<br/>"
                      f"• <b>Temizleme ve Taşlama (§5.2.12):</b> {cleaning}<br/>"
                      f"• <b>Paso Tekniği (§5.2.15):</b> {technique}<br/>"
                      f"• <b>Koruyucu Gaz (§5.2.13):</b> {gas_str} ({gas_fl} L/dk)", cell_style),
            Paragraph(f"• <b>Kaynak Pozisyonu (§5.2.8):</b> {pos} ({'Sabit Eksen' if pos in ['5G', '6G'] else 'Döndürülen Boru'})<br/>"
                      f"• <b>İlerleme Yönü (§5.2.9):</b> {prog_tr}<br/>"
                      f"• <b>Hizalama Kelepçesi (§5.2.11):</b> {clamp}<br/>"
                      f"• <b>Pasolar Arası Azami Süre (§5.2.10):</b> {t_between}<br/>"
                      f"• <b>Ön Isıtma (§5.2.16):</b> Min {pwps_data.get('preheat_temp_min_c', 20.0)}°C | <b>Maks Interpass:</b> {pwps_data.get('interpass_temp_max_c', 250.0)}°C<br/>"
                      f"• <b>Isıl İşlem (PWHT §5.2.17):</b> {pwht_str}", cell_style)
        ]
    ]
    t2 = Table(body_table_2, colWidths=[267, 268])
    t2.setStyle(_table_style_header_panel(
        box_color="#94a3b8",
        header_bg="#f1f5f9",
        grid_color="#e2e8f0",
        top_pad=3.0,
        bottom_pad=3.0,
        left_pad=4.0,
        right_pad=4.0,
    ))
    story.append(t2)
    story.append(Spacer(1, 4))
    story.append(create_2d_weld_joint_drawing(pwps_data))
    story.append(Spacer(1, 4))

    # SECTION 5: Passes Table with Electrical Parameters (API 1104 §5.2.5, §5.2.6, §5.2.15)
    story.append(Paragraph("<b>5. ELEKTRİKSEL KARAKTERİSTİKLER VE PASO DİZİLİMİ (API 1104 §5.2.5, §5.2.6, §5.2.15)</b>", sec_hdr_style))
    passes = pwps_data.get("passes", [])
    pass_rows = [
        [
            Paragraph("<b>Paso No & Adı</b>", cell_header),
            Paragraph("<b>Yöntem</b>", cell_header),
            Paragraph("<b>AWS / Marka Model</b>", cell_header),
            Paragraph("<b>Çap (mm)</b>", cell_header),
            Paragraph("<b>Kutup</b>", cell_header),
            Paragraph("<b>Akım (A)<br/><font size=6>Aralık (Nom)</font></b>", cell_header),
            Paragraph("<b>Gerilim (V)<br/><font size=6>Aralık (Nom)</font></b>", cell_header),
            Paragraph("<b>Hız (mm/dk)</b>", cell_header),
            Paragraph("<b>Isı Girdisi (kJ/mm)*<br/><font size=6>Aralık (API 1104 EV)</font></b>", cell_header)
        ]
    ]
    for p in passes:
        model_name = p.get("selected_model") or ""
        brand_name = p.get("selected_brand") or ""
        model_str = f"<br/><font size=6 color='#64748b'>{brand_name}: {model_name}</font>" if model_name else ""
        
        min_a = p.get("min_amps")
        max_a = p.get("max_amps")
        nom_a = p.get("amperage", "")
        if min_a is not None and max_a is not None:
            amp_str = f"<b>{int(min_a)}-{int(max_a)} A</b><br/><font size=6 color='#64748b'>Nom: {nom_a} A</font>"
        else:
            amp_str = f"{nom_a} A"

        min_v = p.get("min_volts")
        max_v = p.get("max_volts")
        nom_v = p.get("voltage", "")
        if min_v is not None and max_v is not None:
            volt_str = f"<b>{int(min_v) if float(min_v).is_integer() else min_v}-{int(max_v) if float(max_v).is_integer() else max_v} V</b><br/><font size=6 color='#64748b'>Nom: {nom_v} V</font>"
        else:
            volt_str = f"{nom_v} V"

        nom_hi = float(p.get("heat_input_kj_mm") or 1.0)
        min_hi = float(p.get("min_heat_input_kj_mm") or round(nom_hi * 0.8, 2))
        max_hi = float(p.get("max_heat_input_kj_mm") or round(nom_hi * 1.2, 2))
        hi_str = f"<b>{min_hi:.2f} - {max_hi:.2f}</b><br/><font size=6 color='#64748b'>Nom: {nom_hi:.2f} (±%20)</font>"

        pass_rows.append([
            Paragraph(str(p.get("pass_name", "")) + _layer_bead_annotation(p), cell_style),
            Paragraph(str(p.get("process", "")), cell_style),
            Paragraph(f"<b>{p.get('filler_metal', '')}</b>{model_str}", cell_style),
            Paragraph(f"{p.get('diameter_mm', '')}", cell_style),
            Paragraph(str(p.get("polarity", "DCEP")), cell_style),
            Paragraph(amp_str, cell_style),
            Paragraph(volt_str, cell_style),
            Paragraph(f"{p.get('travel_speed_mm_min', '')}", cell_style),
            Paragraph(hi_str, cell_bold)
        ])
    t_passes = Table(pass_rows, colWidths=[85, 35, 95, 40, 40, 65, 65, 50, 80])
    t_passes.setStyle(_table_style_header_panel(
        header_bg="#f1f5f9",
        box_color="#94a3b8",
        grid_color="#e2e8f0",
        top_pad=2.5,
        bottom_pad=2.5,
        left_pad=3.0,
        right_pad=3.0,
        extra_cmds=[("ALIGN", (3, 1), (-1, -1), "CENTER")],
    ))
    story.append(t_passes)
    
    # Split-Pass / Layer-Bead Notice
    split_pass_count = 0
    for p in passes:
        try:
            if int(p.get("bead_count") or 1) > 1:
                split_pass_count += 1
        except (TypeError, ValueError):
            continue
    if split_pass_count:
        story.append(Paragraph(
            "<font size=6 color='#64748b'><b>Not (Split-Pass / Katman):</b> Paso adı altında 'L#' katman numarasını, "
            "'yan yana paso' ise katmanın tek geçişte birden fazla bead ile doldurulduğunu gösterir. "
            f"Toplam {split_pass_count} paso çoklu-bead olarak planlanmıştır. "
            "(Tarama değeri; proje WPS/şartnamesine göre teyit edilmelidir.)</font>",
            cell_style
        ))
        story.append(Spacer(1, 3))

    _ls_note = _layer_settings_note(pwps_data)
    if _ls_note:
        story.append(Paragraph(_ls_note, cell_style))
        story.append(Spacer(1, 3))

    # Commercial Equivalents Note
    commercial_notes: List[str] = []
    for p in passes:
        brands = p.get("commercial_brands", {})
        fm = p.get("filler_metal", "")
        if brands and fm and not any(fm in cn for cn in commercial_notes):
            b_str = ", ".join([f"{k}: {v}" for k, v in brands.items()])
            commercial_notes.append(f"<b>{fm}:</b> {b_str}")
    if commercial_notes:
        note_p = Paragraph(f"<font color='#475569'><b>Bilgilendirme Amaçlı Ticari Eşdeğer Sarf Modelleri:</b> {' | '.join(commercial_notes)}</font>", cell_style)
        story.append(note_p)

    fn_p = Paragraph(
        "<font size=6 color='#64748b'><b>* API 1104 22. Baskı Madde 5.3.2.6 & Tablo 1 (5.4.2.8.c) / Tablo 20 (12.5.2.9.c):</b> Her paso için Akım, Gerilim ve Isı Girdisi aralığı verilmiştir. "
        "Isı Girdisi (Ark Enerjisi: E = 60×V×A / (1000×S)) Kategori II, Mekanize ve Annex B imalatlarında ±%20 toleransla denetlenen zorunlu bir <b>Essential Variable</b>'dır. "
        "Metalurjik soğuma (t8/5) ve canlı hat delinme risk analizlerinde proses termal verimi (k) ile düzeltilmiş Net Isı Girdisi (Net HI = k × E) uygulanır.</font>",
        cell_style
    )
    story.append(Spacer(1, 2))
    story.append(fn_p)
    story.append(Spacer(1, 4))

    # SECTION 6: PQR Specimen Guide Forecast (API 1104 Table 3 / Table 22)
    pqr_forecast = pwps_data.get("pqr_forecast", {})
    if pqr_forecast:
        specs = pqr_forecast.get("specimens", {})
        fn_refs = pqr_forecast.get("footnote_refs", {}) or {}
        fn_legend = pqr_forecast.get("footnote_legend", {}) or {}

        def _marks(key):
            fids = fn_refs.get(key, []) or []
            if key == "charpy_cvn" and not fids:
                fids = fn_refs.get("charpy_impact", []) or []
            if key == "charpy_impact" and not fids:
                fids = fn_refs.get("charpy_cvn", []) or []
            return "".join(f"<super>[{fn_legend.get(f, {}).get('mark', '*')}]</super>" for f in fids if f in fn_legend)

        spec_summary = f"<b>Toplam {pqr_forecast.get('total_destructive_count', 0)} Adet Tahribatlı Numune:</b> "
        parts = []
        if specs.get("tensile", 0) > 0: parts.append(f"{specs['tensile']}x Çekme (Tensile){_marks('tensile')}")
        if specs.get("nick_break", 0) > 0: parts.append(f"{specs['nick_break']}x Kırılma (Nick-Break){_marks('nick_break')}")
        if specs.get("root_bend", 0) > 0: parts.append(f"{specs['root_bend']}x Kök Eğme (Root Bend){_marks('root_bend')}")
        if specs.get("face_bend", 0) > 0: parts.append(f"{specs['face_bend']}x Yüz Eğme (Face Bend){_marks('face_bend')}")
        if specs.get("side_bend", 0) > 0: parts.append(f"{specs['side_bend']}x Yan Eğme (Side Bend){_marks('side_bend')}")
        if specs.get("charpy_cvn", 0) > 0: parts.append(f"{specs['charpy_cvn']}x Çentik Darbe (Charpy CVN){_marks('charpy_cvn')}")
        spec_summary += ", ".join(parts)

        notes_txt = " | ".join(pqr_forecast.get("notes", []))
        used_fids = []
        for _k in ("tensile", "nick_break", "root_bend", "face_bend", "side_bend", "charpy_cvn", "charpy_impact", "ctod", "macro_hardness"):
            for _f in (fn_refs.get(_k, []) or []):
                if _f in fn_legend and _f not in used_fids:
                    used_fids.append(_f)
        legend_txt = "<br/>".join(f"[{fn_legend[_f].get('mark', '*')}] {fn_legend[_f].get('table', '')}: {fn_legend[_f].get('text', '')}" for _f in used_fids)

        pqr_box = [
            [Paragraph("<b>6. BU pWPS İÇİN GEREKEN PQR TEST VE NUMUNE PLANI (API 1104 Tablo 3 / Tablo 22)</b>", sec_hdr_style)],
            [Paragraph(f"{spec_summary}<br/><font color='#64748b'>{notes_txt}</font>" + (f"<br/><br/><font color='#92400e'>{legend_txt}</font>" if legend_txt else ""), cell_style)]
        ]
        t_pqr = Table(pqr_box, colWidths=[535])
        t_pqr.setStyle(_table_style_card_panel(
            box_color="#94a3b8",
            bg_color="#f8fafc",
            grid_color=None,
            top_pad=3.0,
            bottom_pad=3.0,
            left_pad=5.0,
            right_pad=5.0,
        ))
        story.append(t_pqr)
        story.append(Spacer(1, 4))
        story.append(create_pqr_specimen_layout_drawing(pwps_data))
        story.append(Spacer(1, 4))


    # SECTION 7: Official Sign-Off Block
    sig_data = [
        [
            Paragraph("<b>Hazırlayan (Prepared by):</b><br/>Kaynak Koordinatörü / Mühendisi (IWE)<br/><br/>İmza / Kaşe: ____________________", cell_style),
            Paragraph("<b>Kontrol Eden (Checked by):</b><br/>Tahribatsız Muayene / Kalite Güvence (QA/QC)<br/><br/>İmza / Tarih: ____________________", cell_style),
            Paragraph("<b>Onaylayan (Approved by):</b><br/>İşveren / Denetim Temsilcisi (Client Inspector)<br/><br/>İmza / Tarih: ____________________", cell_style)
        ]
    ]
    sig_table = Table(sig_data, colWidths=[178, 178, 179])
    sig_table.setStyle(_table_style_bordered_box(
        box_color="#cbd5e1",
        top_pad=6.0,
        bottom_pad=6.0,
        left_pad=6.0,
        right_pad=6.0,
    ))
    story.append(KeepTogether([sig_table]))

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


def generate_asme_qw482_pdf(pwps_data: Dict[str, Any]) -> bytes:
    """
    Produces official ASME BPVC Section IX Form QW-482.
    Strictly follows Form QW-482 structure and essential variables:
    QW-402 Joints, QW-403 Base Metals, QW-404 Filler Metals, QW-405 Positions,
    QW-406 Preheat, QW-407 PWHT, QW-408 Gas, QW-409 Electrical, QW-410 Technique.
    """
    pwps_data = _sanitize_tree(pwps_data)
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, 
        pagesize=A4, 
        rightMargin=30, 
        leftMargin=30, 
        topMargin=26, 
        bottomMargin=26
    )
    story = []
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle('AsmeTitle', fontName=FONT_BOLD, fontSize=12, leading=15, alignment=1, textColor=colors.HexColor('#0f172a'))
    subtitle_style = ParagraphStyle('AsmeSub', fontName=FONT_REGULAR, fontSize=8, leading=10, alignment=1, textColor=colors.HexColor('#475569'))
    sec_hdr_style = ParagraphStyle('AsmeSecHdr', fontName=FONT_BOLD, fontSize=8, leading=10, textColor=colors.HexColor('#4338ca'))
    cell_style = ParagraphStyle('AsmeCell', fontName=FONT_REGULAR, fontSize=7, leading=9, textColor=colors.HexColor('#1e293b'))
    cell_bold = ParagraphStyle('AsmeCellB', fontName=FONT_BOLD, fontSize=7, leading=9, textColor=colors.HexColor('#0f172a'))
    cell_header = ParagraphStyle('AsmeCellH', fontName=FONT_BOLD, fontSize=7, leading=9, textColor=colors.HexColor('#0f172a'), alignment=1)

    # Header Title
    story.append(Paragraph(_doc_title("KAYNAK PROSEDÜR ŞARTNAMESİ — FORM QW-482 (WPS)", "FORM QW-482 SUGGESTED FORMAT FOR WELDING PROCEDURE SPECIFICATIONS (WPS)", pwps_data.get("lang", "bilingual")), title_style))
    story.append(Paragraph("<b>ASME BOILER AND PRESSURE VESSEL CODE, SECTION IX (2023 EDITION)</b><br/>(See QW-200.1, Section IX, ASME Boiler and Pressure Vessel Code)", subtitle_style))
    story.append(Spacer(1, 4))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#4338ca'), spaceAfter=5))

    doc_no = pwps_data.get("doc_number", "WPS-ASME-001")
    pqr_no = pwps_data.get("supporting_pqr", "PQR-QUAL-001")
    app_method = str(pwps_data.get("application_method", "manual")).title()
    proc = pwps_data.get("welding_process", "SMAW")
    
    company = pwps_data.get("company_name", "Plant Construction & Pressure Vessels Inc.")
    doc_date = str(pwps_data.get("certified_date") or datetime.date.today().isoformat())
    
    # Header Top Table
    header_data = [
        [
            Paragraph(f"<b>Company Name:</b> {company}", cell_style),
            Paragraph(f"<b>WPS No.:</b> <b>{doc_no}</b>", cell_bold),
            Paragraph(f"<b>Date:</b> {doc_date}", cell_style),
            Paragraph(f"<b>Revision No.:</b> {pwps_data.get('revision', '0')}", cell_style)
        ],
        [
            Paragraph(f"<b>Welding Process(es):</b> {proc}", cell_bold),
            Paragraph(f"<b>Type(s):</b> {app_method} ({'Manual' if app_method=='Manual' else 'Semi-Automatic / Machine'})", cell_style),
            Paragraph(f"<b>Supporting PQR No.(s):</b> {pqr_no}", cell_style),
            Paragraph("<b>Code Edition:</b> 2023", cell_style)
        ]
    ]
    t_header = Table(header_data, colWidths=[175, 140, 140, 80])
    t_header.setStyle(_table_style_card_panel(
        box_color="#4338ca",
        bg_color="#f8fafc",
        grid_color="#cbd5e1",
        box_width=0.75,
        top_pad=2.5,
        bottom_pad=2.5,
        left_pad=4.0,
        right_pad=4.0,
    ))
    story.append(t_header)
    story.append(Spacer(1, 4))

    # QW-402 JOINTS & QW-403 BASE METALS
    t_val = float(pwps_data.get("wall_thickness_mm", 8.18))
    od_val = float(pwps_data.get("pipe_od_mm", 219.1)) if pwps_data.get("pipe_od_mm") else 219.1
    mat = str(pwps_data.get("base_metal_1", "SA-516 Gr. 70"))
    
    # QW-451.1 range dynamically computed via asme_engine
    asme_calc = get_asme_test_specimens_and_range(
        coupon_thickness_t_mm=t_val,
        welding_process=proc,
        impact_testing_required=pwps_data.get("impact_required", False)
    )
    t_groove_range = asme_calc["qualified_thickness_range"]["display"]
    dia_groove_range = "All Diameters (Groove Weld Procedure - QW-451)"

    p_no = "1"
    grp_no = "1"
    for m in ASME_MATERIALS:
        spec_str = str(m.get("spec") or "").upper()
        if spec_str == mat.upper() or mat.upper() in spec_str:
            p_no = str(m.get("p_no", 1))
            grp_no = str(m.get("group_no", 1))
            break

    backing_str = pwps_data.get("backing") or ("None (Open Root / As-Welded)" if not pwps_data.get("backing_used") else "Yes (Backing Strip)")
    backing_mat = pwps_data.get("backing_material", "N/A" if "None" in str(backing_str) else "Base Metal Compatible")

    row_joints_base = [
        [Paragraph("<b>JOINTS (QW-402)</b>", sec_hdr_style), Paragraph("<b>BASE METALS (QW-403)</b>", sec_hdr_style)],
        [
            Paragraph(f"• <b>Joint Design:</b> {pwps_data.get('joint_type', 'Single-V Groove')}<br/>"
                      f"• <b>Backing:</b> {backing_str}<br/>"
                      f"• <b>Backing Material:</b> {backing_mat}<br/>"
                      f"• <b>Root Opening (Gap):</b> {pwps_data.get('root_gap_mm', 1.6)} mm<br/>"
                      f"• <b>Root Face (Land):</b> {pwps_data.get('root_face_mm', 1.6)} mm<br/>"
                      f"• <b>Groove Angle:</b> {float(pwps_data.get('bevel_angle', 30))*2}° ({pwps_data.get('bevel_angle', 30)}° bevel)", cell_style),
            Paragraph(f"• <b>P-Number:</b> P-No. {p_no} Group No. {grp_no} to P-No. {p_no} Group No. {grp_no}<br/>"
                      f"• <b>Specification Type & Grade:</b> {mat}<br/>"
                      f"• <b>Thickness Range Qualified (QW-451.1):</b><br/>"
                      f"&nbsp;&nbsp;- Groove: <b>{t_groove_range}</b><br/>"
                      f"&nbsp;&nbsp;- Fillet: All Thicknesses<br/>"
                      f"• <b>Pipe Diameter Range Qualified:</b> {dia_groove_range}<br/>"
                      f"• <b>Max. Pass Thickness (QW-403.9):</b> ≤ 13 mm (1/2 in)", cell_style)
        ]
    ]
    t_jb = Table(row_joints_base, colWidths=[267, 268])
    t_jb.setStyle(_table_style_header_panel(
        box_color="#94a3b8",
        header_bg="#f1f5f9",
        grid_color="#cbd5e1",
        top_pad=2.5,
        bottom_pad=2.5,
        left_pad=4.0,
        right_pad=4.0,
    ))
    story.append(t_jb)
    story.append(Spacer(1, 4))
    story.append(create_2d_weld_joint_drawing(pwps_data))
    story.append(Spacer(1, 4))

    # QW-404 FILLER METALS & QW-405 POSITIONS
    passes = pwps_data.get("passes", [])
    primary_filler = passes[0].get("filler_metal", "E7018") if passes else "E7018"
    fno_val = get_fno_from_catalog(primary_filler) or 4
    ano_val = get_ano_from_catalog(primary_filler) or 1
    f_no = f"F-No. {fno_val}"
    a_no = f"A-No. {ano_val}"
    sfa_spec = "SFA-5.1" if "E70" in primary_filler or "E60" in primary_filler else "SFA-5.18 / SFA-5.20"
    pos = pwps_data.get("position", "1G / 5G / All")
    prog = "Uphill (Yukarı)" if "up" in str(pwps_data.get("progression", "")).lower() else "Downhill (Aşağı)"

    filler_sizes_str = ', '.join(sorted(list(set([str(p.get("diameter_mm", "")) + " mm" for p in passes]))))
    max_wm = asme_calc.get("qualified_thickness_range", {}).get("max_weld_metal_mm")
    weld_metal_range_str = f"Max. {max_wm} mm" if max_wm else f"Max. 2t = {round(t_val*2, 2)} mm"

    row_filler_pos = [
        [Paragraph("<b>FILLER METALS (QW-404)</b>", sec_hdr_style), Paragraph("<b>POSITIONS (QW-405) & PREHEAT (QW-406)</b>", sec_hdr_style)],
        [
            Paragraph(f"• <b>SFA Specification:</b> {sfa_spec}<br/>"
                      f"• <b>AWS Classification:</b> {primary_filler}<br/>"
                      f"• <b>F-Number:</b> {f_no}<br/>"
                      f"• <b>A-Number:</b> {a_no}<br/>"
                      f"• <b>Size of Filler Metal:</b> {filler_sizes_str}<br/>"
                      f"• <b>Weld Metal Thickness Range:</b> {weld_metal_range_str}<br/>"
                      f"• <b>Consumable Insert:</b> None", cell_style),
            Paragraph(f"• <b>Position(s) of Groove:</b> {pos}<br/>"
                      f"• <b>Welding Progression:</b> {prog}<br/>"
                      f"• <b>Position(s) of Fillet:</b> All Positions<br/>"
                      f"• <b>Preheat Temp. Min. (QW-406.1):</b> {pwps_data.get('preheat_temp_min_c', 20.0)}°C<br/>"
                      f"• <b>Interpass Temp. Max. (QW-406.3):</b> {pwps_data.get('interpass_temp_max_c', 250.0)}°C<br/>"
                      f"• <b>Preheat Maintenance:</b> Continuous until weld completion", cell_style)
        ]
    ]
    t_fp = Table(row_filler_pos, colWidths=[267, 268])
    t_fp.setStyle(_table_style_header_panel(
        box_color="#94a3b8",
        header_bg="#f1f5f9",
        grid_color="#cbd5e1",
        top_pad=2.5,
        bottom_pad=2.5,
        left_pad=4.0,
        right_pad=4.0,
    ))
    story.append(t_fp)
    story.append(Spacer(1, 4))

    # QW-407 PWHT, QW-408 GAS, QW-409 ELECTRICAL, QW-410 TECHNIQUE
    gas_info = pwps_data.get("shielding_gas") or ("%82 Ar + %18 CO2 (16 L/min)" if proc == "GMAW" else ("100% Argon (12 L/min)" if proc == "GTAW" else "None (Covered Electrode SMAW)"))
    tech_str = pwps_data.get("technique") or "String (Root) / Weave (Fill & Cap)"
    clean_str = pwps_data.get("cleaning_method") or "Grinding, chipping and wire brushing"
    row_gas_tech = [
        [Paragraph("<b>POSTWELD HEAT TREATMENT (QW-407) & GAS (QW-408)</b>", sec_hdr_style), Paragraph("<b>TECHNIQUE (QW-410) & ELECTRICAL (QW-409)</b>", sec_hdr_style)],
        [
            Paragraph(f"• <b>PWHT Temperature Range:</b> {pwps_data.get('pwht', 'None (As-Welded)')}<br/>"
                       f"• <b>PWHT Time Range:</b> None<br/>"
                       f"• <b>Shielding Gas(es):</b> {gas_info}<br/>"
                       f"• <b>Flow Rate:</b> {pwps_data.get('gas_flow_rate_l_min', 0.0)} L/min<br/>"
                       f"• <b>Backing / Trailing Gas:</b> {pwps_data.get('backing_gas', 'None')}", cell_style),
            Paragraph(f"• <b>String or Weave Bead (QW-410.1):</b> {tech_str}<br/>"
                       f"• <b>Initial & Interpass Cleaning:</b> {clean_str}<br/>"
                       f"• <b>Method of Back Gouging:</b> {pwps_data.get('backgouging_method', 'None')}<br/>"
                       f"• <b>Multiple or Single Pass per side:</b> Multiple Pass<br/>"
                       f"• <b>Contact Tube to Work Distance:</b> 12 - 16 mm (for GMAW/FCAW)", cell_style)
        ]
    ]
    t_gt = Table(row_gas_tech, colWidths=[267, 268])
    t_gt.setStyle(_table_style_header_panel(
        box_color="#94a3b8",
        header_bg="#f1f5f9",
        grid_color="#cbd5e1",
        top_pad=2.5,
        bottom_pad=2.5,
        left_pad=4.0,
        right_pad=4.0,
    ))
    story.append(t_gt)
    story.append(Spacer(1, 4))

    # WELDING PASSES / PARAMETERS TABLE
    story.append(Paragraph("<b>WELDING PROCEDURE / PARAMETERS TABLE (QW-409 & QW-410)</b>", sec_hdr_style))
    pass_rows = [
        [
            Paragraph("<b>Weld Layer(s)</b>", cell_header),
            Paragraph("<b>Process</b>", cell_header),
            Paragraph("<b>Filler Metal Class</b>", cell_header),
            Paragraph("<b>Dia (mm)</b>", cell_header),
            Paragraph("<b>Current & Polarity</b>", cell_header),
            Paragraph("<b>Amp Range (A)</b>", cell_header),
            Paragraph("<b>Volt Range (V)</b>", cell_header),
            Paragraph("<b>Travel Speed (mm/min)</b>", cell_header),
            Paragraph("<b>Max Heat Input (kJ/mm)</b>", cell_header)
        ]
    ]
    for p in passes:
        if p.get("min_amps") and p.get("max_amps"):
            amp_str = f"{int(p['min_amps'])} - {int(p['max_amps'])}"
        else:
            amp_str = str(p.get("amperage", 120))

        if p.get("min_volts") and p.get("max_volts"):
            volt_str = f"{int(p['min_volts'])} - {int(p['max_volts'])}"
        else:
            volt_str = str(p.get("voltage", 24))

        ts_val = p.get("travel_speed_mm_min", 160)
        ts_str = f"{int(ts_val)} nom."
        hi_val = p.get("heat_input_kj_mm", 1.0)
        hi_str = f"{hi_val} max"
        model_name = p.get("selected_model") or ""
        brand_name = p.get("selected_brand") or ""
        model_str = f"<br/><font size=6 color='#64748b'>{brand_name}: {model_name}</font>" if model_name else ""
        
        pass_rows.append([
            Paragraph(str(p.get("pass_name", "")) + _layer_bead_annotation(p), cell_style),
            Paragraph(str(p.get("process", proc)), cell_style),
            Paragraph(f"<b>{p.get('filler_metal', 'E7018')}</b>{model_str}", cell_bold),
            Paragraph(str(p.get("diameter_mm", "3.2")), cell_style),
            Paragraph(f"{p.get('polarity', 'DCEP')}", cell_style),
            Paragraph(amp_str, cell_style),
            Paragraph(volt_str, cell_style),
            Paragraph(ts_str, cell_style),
            Paragraph(hi_str, cell_style)
        ])
    t_passes = Table(pass_rows, colWidths=[90, 40, 95, 45, 55, 50, 50, 60, 50])
    t_passes.setStyle(_table_style_header_panel(
        header_bg="#ede9fe",
        box_color="#4338ca",
        grid_color="#cbd5e1",
        top_pad=2.0,
        bottom_pad=2.0,
        left_pad=3.0,
        right_pad=3.0,
        extra_cmds=[("ALIGN", (3, 1), (-1, -1), "CENTER")],
    ))
    story.append(t_passes)
    
    # Split-Pass / Layer-Bead Notice
    split_pass_count = 0
    for p in passes:
        try:
            if int(p.get("bead_count") or 1) > 1:
                split_pass_count += 1
        except (TypeError, ValueError):
            continue
    if split_pass_count:
        story.append(Paragraph(
            "<font size=6 color='#64748b'><b>Note (Split-Pass / Layer):</b> 'L#' in the pass name is the layer number; "
            "'yan yana paso' indicates the layer is filled with multiple side-by-side beads. "
            f"{split_pass_count} pass(es) are planned as multi-bead. "
            "(Screening value; confirm against project WPS/spec.)</font>",
            cell_style
        ))
        story.append(Spacer(1, 3))

    _ls_note = _layer_settings_note(pwps_data, en=True)
    if _ls_note:
        story.append(Paragraph(_ls_note, cell_style))
        story.append(Spacer(1, 3))

    # Commercial Equivalents Note
    commercial_notes: List[str] = []
    for p in passes:
        brands = p.get("commercial_brands", {})
        fm = p.get("filler_metal", "")
        if brands and fm and not any(fm in cn for cn in commercial_notes):
            b_str = ", ".join([f"{k}: {v}" for k, v in brands.items()])
            commercial_notes.append(f"<b>{fm}:</b> {b_str}")
    if commercial_notes:
        note_p = Paragraph(f"<font color='#475569'><b>Commercial Equivalents / Trade Names (For Guidance Only):</b> {' | '.join(commercial_notes)}</font>", cell_style)
        story.append(note_p)

    asme_fn = Paragraph(
        "<font size=6 color='#64748b'><b>* ASME Section IX QW-409.1 Note:</b> Heat input recorded on this document represents Gross Arc Energy (E = 60×V×A / (1000×S)). "
        "When notch toughness testing is required, net heat input (k × E) corrected by arc efficiency factor is utilized for HAZ microstructure and cooling rate evaluation.</font>",
        cell_style
    )
    story.append(Spacer(1, 2))
    story.append(asme_fn)
    story.append(Spacer(1, 4))
    story.append(create_pqr_specimen_layout_drawing(pwps_data))
    story.append(Spacer(1, 4))

    # ASME Section IX Official Certification Block
    cert_text = (
        "<b>CERTIFICATION:</b> We certify that the statements in this record are correct and that the test welds "
        "were prepared, welded, and tested in accordance with the requirements of Section IX of the ASME "
        "BOILER AND PRESSURE VESSEL CODE."
    )
    sig_data = [
        [Paragraph(cert_text, cell_style)],
        [
            Paragraph(f"<b>Organization:</b> {company}<br/>"
                      f"<b>By (Welding Engineer / IWE):</b> {pwps_data.get('certified_by', 'IWE Kaynak Mühendisi')}<br/>"
                      "<b>Title:</b> Welding Coordinator / IWE / Level III", cell_style)
        ]
    ]
    sig_table = Table(sig_data, colWidths=[535])
    sig_table.setStyle(_table_style_header_panel(
        header_bg="#f8fafc",
        box_color="#4338ca",
        grid_color=None,
        top_pad=4.0,
        bottom_pad=4.0,
        left_pad=6.0,
        right_pad=6.0,
    ))
    story.append(KeepTogether([sig_table]))

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()




def _iso4063_label(proc: str) -> str:
    p = (proc or "").strip().upper()
    if "111" in p or "SMAW" in p or "MMA" in p:
        return "111 (Manuel Metal Ark - MMA)"
    if "141" in p or "GTAW" in p or "TIG" in p:
        return "141 (Gaz Altı Tungsten Ark - TIG)"
    if "135" in p or ("GMAW" in p and "MAG" in p) or "MAG" in p:
        return "135 (Gaz Altı Metal Ark - MAG Masif)"
    if "131" in p or ("GMAW" in p and "MIG" in p) or "MIG" in p:
        return "131 (Gaz Altı Metal Ark - MIG)"
    if "136" in p or "FCAW" in p:
        return "136 (Gaz Korumalı Özlü Tel Ark - FCAW)"
    if "121" in p or "SAW" in p:
        return "121 (Tozaltı Ark - SAW)"
    if "138" in p:
        return "138 (Metal Özlü Tel Ark - MAG)"
    if p:
        return f"{p} (EN ISO 4063)"
    return "111 (MMA)"


def _iso6947_label(pos: str, prog: str = "") -> str:
    p = (pos or "").strip().upper()
    pr = (prog or "").strip().lower()
    if "1G" in p or "PA" in p:
        return "PA (Yatay / Oluk)"
    if "2G" in p or "PC" in p:
        return "PC (Yatay-Düşey)"
    if "3G" in p or "PF" in p or "PG" in p:
        if "down" in pr or "PG" in p:
            return "PG (Dikey Aşağı)"
        return "PF (Dikey Yukarı)"
    if "4G" in p or "PE" in p:
        return "PE (Tavan)"
    if "5G" in p or "PH" in p or "PJ" in p:
        if "down" in pr or "PJ" in p:
            return "PJ (Sabit Boru Aşağı)"
        return "PH / PF (Sabit Boru Yukarı)"
    if "6G" in p or "H-L045" in p or "J-L045" in p:
        if "down" in pr or "J-L045" in p:
            return "J-L045 (Eğimli Boru 45° Aşağı)"
        return "H-L045 (Eğimli Boru 45° Yukarı)"
    return f"{pos or 'PA'} (EN ISO 6947)"


def _calc_heat_input_iso(voltage: float, current: float, speed_mm_min: float, proc: str) -> Optional[float]:
    """EN 1011-1 termal verim katsayısı k ile ısı girdisi hesabı (kJ/mm)."""
    if voltage <= 0 or current <= 0 or speed_mm_min <= 0:
        return None
    p = (proc or "").upper()
    if "141" in p or "TIG" in p or "GTAW" in p:
        k = 0.6
    elif "121" in p or "SAW" in p:
        k = 1.0
    else:
        k = 0.8  # MMA, MAG, FCAW
    speed_mm_s = speed_mm_min / 60.0
    q = k * (voltage * current) / (speed_mm_s * 1000.0)
    return round(q, 2)


def generate_iso15609_wps_pdf(pwps_data: Dict[str, Any]) -> bytes:
    """
    Produces authentic EN ISO 15609-1:2019 Welding Procedure Specification (WPS / pWPS).
    Strictly conforms to EN ISO 15609-1 requirements for arc welding processes:
    - Joint preparation and geometry (welding symbols, backing, gap, face, bevel)
    - Parent metal classification according to ISO/TR 15608 groupings
    - Qualified thickness and outside diameter ranges (EN ISO 15614-1)
    - Welding consumables (EN ISO 14341, EN ISO 2560, etc.)
    - Shielding and backing gases according to EN ISO 14175
    - Welding positions according to EN ISO 6947
    - Preheating and interpass temperatures according to EN 1011-2
    - Run sequence table with EN 1011-1 heat input (Q in kJ/mm)
    - 2D parametric weld joint vector technical drawing
    - EN ISO 14731 / IWE welding coordination authorization block
    """
    pwps_data = _sanitize_tree(pwps_data)
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=30,
        leftMargin=30,
        topMargin=26,
        bottomMargin=26
    )
    story = []
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle('ISO15609Title', fontName=FONT_BOLD, fontSize=12, leading=15, alignment=1, textColor=colors.HexColor('#0f766e'))
    subtitle_style = ParagraphStyle('ISO15609Sub', fontName=FONT_REGULAR, fontSize=7.5, leading=9.5, alignment=1, textColor=colors.HexColor('#475569'))
    sec_hdr_style = ParagraphStyle('ISO15609SecHdr', fontName=FONT_BOLD, fontSize=7.5, leading=9.5, textColor=colors.HexColor('#0f766e'), backColor=colors.HexColor('#ccfbf1'))
    cell_style = ParagraphStyle('ISO15609Cell', fontName=FONT_REGULAR, fontSize=6.5, leading=8.5, textColor=colors.HexColor('#0f172a'))
    cell_bold = ParagraphStyle('ISO15609CellB', fontName=FONT_BOLD, fontSize=6.5, leading=8.5, textColor=colors.HexColor('#0f172a'))
    cell_header = ParagraphStyle('ISO15609CellH', fontName=FONT_BOLD, fontSize=6.5, leading=8.5, textColor=colors.HexColor('#0f766e'), alignment=1)

    # Document Header
    story.append(Paragraph(_doc_title("KAYNAK PROSEDÜRÜ ŞARTNAMESİ (WPS / pWPS)", "WELDING PROCEDURE SPECIFICATION (WPS / pWPS)", pwps_data.get("lang", "bilingual")), title_style))
    story.append(Paragraph("Standard: <b>EN ISO 15609-1:2019</b> (Ark Kaynağı Şartnamesi) — Destekleyen WPQR: EN ISO 15614-1", subtitle_style))
    story.append(Spacer(1, 3))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#0d9488'), spaceAfter=5))

    # Top Metadata Table
    doc_no = str(pwps_data.get("doc_number") or pwps_data.get("wps_number") or "WPS-ISO-001")
    rev_no = str(pwps_data.get("revision", "00"))
    doc_date = str(pwps_data.get("certified_date") or datetime.date.today().isoformat())
    wpqr_ref = str(pwps_data.get("wpqr_number") or pwps_data.get("pqr_number") or "WPQR-ISO-001")
    company_name = str(pwps_data.get("company_name", "Avrupa Çelik & İmalat San. A.Ş."))
    proc = str(pwps_data.get("welding_process", "111"))
    app_method = str(pwps_data.get("application_method", "manual")).title()
    joint_type = str(pwps_data.get("joint_type", "Alın Kaynağı (BW) / Butt Weld"))

    meta_table_data = [
        [
            Paragraph(f"<b>İmalatçı / Kuruluş:</b> {company_name}", cell_style),
            Paragraph(f"<b>WPS No:</b> <b>{doc_no}</b>", cell_bold),
            Paragraph(f"<b>Tarih:</b> {doc_date}", cell_style),
            Paragraph(f"<b>Revizyon:</b> {rev_no}", cell_style)
        ],
        [
            Paragraph(f"<b>Dayanak WPQR No:</b> <b>{wpqr_ref}</b>", cell_style),
            Paragraph(f"<b>Kaynak Yöntemi (ISO 4063):</b> {_iso4063_label(proc)}", cell_bold),
            Paragraph(f"<b>Yöntem Metodu:</b> {app_method}", cell_style),
            Paragraph(f"<b>Birleştirme Tipi:</b> {joint_type}", cell_style)
        ]
    ]
    meta_table = Table(meta_table_data, colWidths=[140, 145, 125, 125])
    meta_table.setStyle(_table_style_card_panel(
        box_color="#0d9488",
        bg_color="#f0fdfa",
        grid_color="#99f6e4",
        box_width=0.75,
        top_pad=2.5,
        bottom_pad=2.5,
        left_pad=4.0,
        right_pad=4.0,
    ))
    story.append(meta_table)
    story.append(Spacer(1, 4))

    # SECTION 1: Birleştirme Tasarımı & Ana Malzeme
    t_val = float(pwps_data.get("wall_thickness_mm", 10.0))
    od_val = float(pwps_data.get("pipe_od_mm", 219.1))
    prod_form = str(pwps_data.get("product_form", "pipe") or "pipe").lower()
    is_pipe = prod_form != "plate" and od_val > 0
    level = int(pwps_data.get("level", 2) or 2)

    mat1 = str(pwps_data.get("base_metal_1", "S355J2"))
    mat2 = str(pwps_data.get("base_metal_2", mat1))
    g1_eval = evaluate_iso15608_group(mat1)
    g2_eval = evaluate_iso15608_group(mat2)
    g1 = str(pwps_data.get("iso15608_group_1") or g1_eval["iso15608_group"])
    g2 = str(pwps_data.get("iso15608_group_2") or g2_eval["iso15608_group"])

    passes = pwps_data.get("passes", [])
    multi_pass = len(passes) > 1 if isinstance(passes, list) and len(passes) > 0 else True

    t_range = get_iso15614_thickness_range(t_val, level=level, is_multi_pass=multi_pass)
    d_range = get_iso15614_diameter_range(od_val if is_pipe else 0.0, level=level, product_form=prod_form)

    gap_val = pwps_data.get("root_gap_mm", 1.6)
    face_val = pwps_data.get("root_face_mm", 1.6)
    bevel_val = pwps_data.get("bevel_angle", 30.0)
    backing_val = pwps_data.get("backing", "Yok / As-welded tek taraflı")

    sec1_data = [
        [
            Paragraph("<b>1. BİRLEŞTİRME TASARIMI (JOINT DESIGN — ISO 9692-1)</b>", sec_hdr_style),
            Paragraph("<b>2. ANA MALZEME BİLGİLERİ (PARENT MATERIAL — ISO/TR 15608)</b>", sec_hdr_style)
        ],
        [
            Paragraph(f"• <b>Ağız Şekli:</b> {joint_type} (ISO 9692-1)<br/>"
                      f"• <b>Pah Açısı (α):</b> {bevel_val}° (Toplam: {round(float(bevel_val)*2, 1)}°)<br/>"
                      f"• <b>Kök Boşluğu (b):</b> {gap_val} mm (± 1.0 mm)<br/>"
                      f"• <b>Kök Yüksekliği (c):</b> {face_val} mm (± 1.0 mm)<br/>"
                      f"• <b>Kaynak Altlığı (Backing):</b> {backing_val}<br/>"
                      f"• <b>Kök Taşlama (Back Gouging):</b> Uygulanmaz / Gerekli Değil", cell_style),
            Paragraph(f"• <b>Ana Malzeme 1:</b> {mat1} (ISO/TR 15608 Grup {g1})<br/>"
                      f"• <b>Ana Malzeme 2:</b> {mat2} (ISO/TR 15608 Grup {g2})<br/>"
                      f"• <b>Nominal Et Kalınlığı:</b> t = {t_val} mm<br/>"
                      f"• <b>Nitelendirilen Kalınlık Aralığı:</b> <b>{t_range['display']}</b><br/>"
                      f"• <b>Nominal Dış Çap:</b> {'D = ' + str(od_val) + ' mm' if is_pipe else 'Plaka (Plate)'}<br/>"
                      f"• <b>Nitelendirilen Dış Çap Aralığı:</b> <b>{d_range['display']}</b>", cell_style)
        ]
    ]
    t_sec1 = Table(sec1_data, colWidths=[267, 268])
    t_sec1.setStyle(_table_style_header_panel(
        header_bg="#f0fdfa",
        box_color="#0d9488",
        grid_color="#cbd5e1",
        box_width=0.5,
        top_pad=2.5,
        bottom_pad=2.5,
        left_pad=4.0,
        right_pad=4.0,
    ))
    story.append(t_sec1)
    story.append(Spacer(1, 4))

    # SECTION 2: Kaynak Tüketim Malzemeleri & Isıl Parametreler
    filler_cls = str(pwps_data.get("filler_metal_class") or pwps_data.get("filler_metal") or "EN ISO 14341-A G 42 4 M21 3Si1")
    filler_dia = str(pwps_data.get("filler_diameter_mm") or pwps_data.get("wire_diameter_mm") or "1.2")
    gas_type = str(pwps_data.get("shielding_gas") or "EN ISO 14175: M21 (Ar + %18 CO2)")
    gas_flow = str(pwps_data.get("gas_flow_rate_l_min") or "14 - 18 l/dak")
    pos_tested = str(pwps_data.get("position", "PA"))
    prog_tested = str(pwps_data.get("progression", "vertical_up"))
    preheat_t = str(pwps_data.get("preheat_temp_c", "Min. 100 °C (EN 1011-2)"))
    interpass_t = str(pwps_data.get("interpass_temp_c", "Maks. 250 °C"))
    pwht_notes = str(pwps_data.get("pwht_notes") or ("Uygulandı" if pwps_data.get("pwht_applied") else "Gerekli Değildir / As-welded"))

    sec2_data = [
        [
            Paragraph("<b>3. DOLGU MALZEMESİ VE KORUYUCU GAZ (CONSUMABLES & GAS)</b>", sec_hdr_style),
            Paragraph("<b>4. KAYNAK POZİSYONU VE ISIL PARAMETRELER (THERMAL)</b>", sec_hdr_style)
        ],
        [
            Paragraph(f"• <b>Dolgu Metal Standardı:</b> {filler_cls}<br/>"
                      f"• <b>Dolgu Tel Çapı:</b> {filler_dia} mm<br/>"
                      f"• <b>Koruyucu Gaz (EN ISO 14175):</b> {gas_type}<br/>"
                      f"• <b>Gaz Akış Debisi:</b> {gas_flow}<br/>"
                      f"• <b>Kök Koruma Gazı:</b> EN ISO 14175 I1 (Saf Argon) / Gerekmez<br/>"
                      f"• <b>Fırınlama / Kurutma:</b> Bazik için 350°C 2 saat / Masif tel muaf", cell_style),
            Paragraph(f"• <b>Kaynak Pozisyonu (ISO 6947):</b> {_iso6947_label(pos_tested, prog_tested)}<br/>"
                      f"• <b>İlerleme Yönü:</b> {prog_tested.replace('_', ' ').title()}<br/>"
                      f"• <b>Ön Tav Sıcaklığı (T0):</b> <b>{preheat_t}</b><br/>"
                      f"• <b>Pasolar Arası Sıcaklık (Tinter):</b> <b>{interpass_t}</b><br/>"
                      f"• <b>Isıl İşlem (PWHT):</b> {pwht_notes}<br/>"
                      f"• <b>Salıntı Genişliği:</b> Maks. 3 × Tel Çapı (Düz veya hafif salıntılı)", cell_style)
        ]
    ]
    t_sec2 = Table(sec2_data, colWidths=[267, 268])
    t_sec2.setStyle(_table_style_header_panel(
        header_bg="#f0fdfa",
        box_color="#0d9488",
        grid_color="#cbd5e1",
        box_width=0.5,
        top_pad=2.5,
        bottom_pad=2.5,
        left_pad=4.0,
        right_pad=4.0,
    ))
    story.append(t_sec2)
    story.append(Spacer(1, 4))

    # SECTION 3: Paso Dizilimi ve Kaynak Parametreleri Tablosu
    pass_hdr = [
        Paragraph("<b>Paso / Katman</b>", cell_header),
        Paragraph("<b>Süreç (4063)</b>", cell_header),
        Paragraph("<b>Dolgu (mm)</b>", cell_header),
        Paragraph("<b>Akım (A)</b>", cell_header),
        Paragraph("<b>Gerilim (V)</b>", cell_header),
        Paragraph("<b>Polarite</b>", cell_header),
        Paragraph("<b>İlerleme (cm/dak)</b>", cell_header),
        Paragraph("<b>Isı Girdisi (kJ/mm)</b>", cell_header)
    ]
    pass_rows = [pass_hdr]

    if isinstance(passes, list) and len(passes) > 0:
        for idx, p in enumerate(passes, 1):
            p_name = str(p.get("pass_name") or f"Paso {idx}")
            p_proc = _iso4063_label(str(p.get("process", proc))).split()[0]
            p_dia = str(p.get("diameter_mm", filler_dia))
            p_amp = str(p.get("amperage", "—"))
            p_volt = str(p.get("voltage", "—"))
            p_pol = str(p.get("polarity", "DC+"))
            p_spd = str(p.get("travel_speed_mm_min") or p.get("travel_speed_cm_min") or "—")

            # Heat Input handling:
            hi_val = p.get("heat_input_kj_mm")
            if hi_val is None or hi_val == "":
                try:
                    v_flt = float(p.get("voltage", 0))
                    a_flt = float(p.get("amperage", 0))
                    spd_flt = float(p.get("travel_speed_mm_min", 0))
                    calc_hi = _calc_heat_input_iso(v_flt, a_flt, spd_flt, p_proc)
                    hi_disp = f"{calc_hi}" if calc_hi else "—"
                except (TypeError, ValueError):
                    hi_disp = "—"
            else:
                hi_disp = str(hi_val)

            pass_rows.append([
                Paragraph(p_name, cell_style),
                Paragraph(p_proc, cell_style),
                Paragraph(p_dia, cell_style),
                Paragraph(p_amp, cell_style),
                Paragraph(p_volt, cell_style),
                Paragraph(p_pol, cell_style),
                Paragraph(p_spd, cell_style),
                Paragraph(f"<b>{hi_disp}</b>", cell_style)
            ])
    else:
        # Standart tek/çift paso şablonu
        pass_rows.append([
            Paragraph("Kök Paso (Root)", cell_style), Paragraph(_iso4063_label(proc).split()[0], cell_style),
            Paragraph(filler_dia, cell_style), Paragraph("90 - 110", cell_style), Paragraph("22 - 25", cell_style),
            Paragraph("DC+", cell_style), Paragraph("18 - 24", cell_style), Paragraph("<b>0.6 - 0.9</b>", cell_style)
        ])
        pass_rows.append([
            Paragraph("Dolgu & Kapak (Fill/Cap)", cell_style), Paragraph(_iso4063_label(proc).split()[0], cell_style),
            Paragraph(filler_dia, cell_style), Paragraph("120 - 150", cell_style), Paragraph("24 - 28", cell_style),
            Paragraph("DC+", cell_style), Paragraph("14 - 20", cell_style), Paragraph("<b>1.0 - 1.5</b>", cell_style)
        ])

    story.append(Paragraph("<b>5. KAYNAK PASO DİZİLİMİ VE PARAMETRELERİ (RUN SEQUENCE & WELDING PARAMETERS)</b>", sec_hdr_style))
    t_pass = Table(pass_rows, colWidths=[65, 80, 60, 65, 60, 65, 70, 70])
    t_pass.setStyle(_table_style_header_panel(
        header_bg="#f0fdfa",
        box_color="#0d9488",
        grid_color="#cbd5e1",
        box_width=0.5,
        top_pad=2.0,
        bottom_pad=2.0,
        extra_cmds=[("ALIGN", (0, 0), (-1, -1), "CENTER")],
    ))
    story.append(t_pass)
    story.append(Spacer(1, 2))

    # Heat input footnote
    hi_note = Paragraph(
        "<font size='5.5' color='#475569'>* Isı Girdisi Formülü: <b>Q = k × (U × I) / (v × 1000) [kJ/mm]</b> "
        "(EN 1011-1 Termal verim: MMA/MAG k=0.8, TIG k=0.6, SAW k=1.0). İlerleme hızı v [mm/s] cinsindendir.</font>",
        cell_style
    )
    story.append(hi_note)
    story.append(Spacer(1, 4))

    # SECTION 5: 2D Parametrik Teknik Çizim
    story.append(Paragraph("<b>6. 2D PARAMETRİK KAYNAK AĞZI VE PASO DİZİLİM ÇİZİMİ (EN ISO 9692-1)</b>", sec_hdr_style))
    story.append(Spacer(1, 2))
    story.append(create_2d_weld_joint_drawing(pwps_data))
    story.append(Spacer(1, 4))

    # SECTION 6: Resmi Onay ve Yetkilendirme Bloğu (EN ISO 14731 / IWE)
    cert_text = (
        "<b>ONAY VE YETKİLENDİRME (APPROVAL CLAUSE):</b> İşbu Kaynak Prosedürü Şartnamesi (WPS), "
        "<b>EN ISO 15609-1:2019</b> standardı ve dayanak <b>EN ISO 15614-1</b> WPQR test kayıtlarına tam uygun "
        "olarak hazırlanmıştır. İmalat sırasında yukarıda tanımlanan esas değişkenler (essential variables) sınırlarına "
        "titizlikle uyulması zorunludur."
    )
    auth_data = [
        [Paragraph(cert_text, cell_style)],
        [
            Paragraph(f"<b>İmalatçı Kuruluş:</b> {company_name}<br/>"
                      f"<b>Hazırlayan (Kaynak Mühendisi):</b> {pwps_data.get('author', 'Kaynak Mühendisi')}<br/>"
                      f"<b>Onaylayan (EN ISO 14731 / IWE):</b> {pwps_data.get('certified_by', 'IWE/EWE Kaynak Koordinatörü')}<br/>"
                      f"<b>Tarih:</b> {doc_date}", cell_style)
        ]
    ]
    t_auth = Table(auth_data, colWidths=[535])
    t_auth.setStyle(_table_style_header_panel(
        header_bg="#ecfdf5",
        box_color="#047857",
        grid_color=None,
        box_width=0.75,
        top_pad=3.0,
        bottom_pad=3.0,
        left_pad=6.0,
        right_pad=6.0,
    ))
    story.append(KeepTogether([t_auth]))

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


def generate_pwps_pdf(pwps_data: Dict[str, Any]) -> bytes:
    """
    Dispatcher: Generates authentic API 1104 22nd Ed. WPS, ASME Sec IX Form QW-482,
    or EN ISO 15609-1:2019 WPS based on standard.
    """
    std = str(pwps_data.get("standard", "API 1104"))
    if "ISO" in std or "15609" in std or "15614" in std:
        return generate_iso15609_wps_pdf(pwps_data)
    elif "ASME" in std:
        return generate_asme_qw482_pdf(pwps_data)
    else:
        return generate_api1104_pwps_pdf(pwps_data)

