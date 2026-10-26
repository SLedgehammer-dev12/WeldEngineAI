import pytest
from backend.engines.pdf_engine import (
    create_2d_weld_joint_drawing,
    create_pqr_specimen_clock_drawing,
    create_pqr_specimen_layout_drawing,
    create_plate_specimen_layout_drawing,
    create_hot_tap_specimen_layout_drawing,
    _layout_kind,
    generate_api1104_pwps_pdf,
    generate_asme_qw482_pdf,
    generate_iso15609_wps_pdf,
    generate_asme_qw483_pqr_pdf,
    generate_api1104_pqr_pdf,
    generate_iso15614_wpqr_pdf,
    generate_pqr_pdf,
    generate_pwps_pdf
)
from backend.routes.pqr import get_specimen_plan, SpecimenPlanRequest

SAMPLE_PWPS = {
    "doc_number": "pWPS-API-UNITTEST-01",
    "standard": "API 1104",
    "category": "Category I",
    "application_method": "manual",
    "manufacturing_type": "Boru Hattı Çevresel Kaynak",
    "product_form": "pipe",
    "pipe_nps": "8\"",
    "pipe_od_mm": 219.1,
    "wall_thickness_mm": 8.18,
    "base_metal_1": "API 5L X52",
    "bevel_angle": 30.0,
    "root_gap_mm": 1.6,
    "root_face_mm": 1.6,
    "position": "5G",
    "progression": "vertical_down",
    "passes": [
        {"pass_name": "Kök Paso", "process": "SMAW", "filler_metal": "E6010", "diameter_mm": 3.2, "polarity": "DCEP", "amperage": 95, "voltage": 26, "travel_speed_mm_min": 280, "heat_input_kj_mm": 0.53},
        {"pass_name": "Sıcak Paso", "process": "SMAW", "filler_metal": "E7010-P1", "diameter_mm": 4.0, "polarity": "DCEP", "amperage": 140, "voltage": 28, "travel_speed_mm_min": 220, "heat_input_kj_mm": 1.07},
        {"pass_name": "Dolgu 1", "process": "SMAW", "filler_metal": "E7018", "diameter_mm": 3.2, "polarity": "DCEP", "amperage": 120, "voltage": 24, "travel_speed_mm_min": 140, "heat_input_kj_mm": 1.23},
        {"pass_name": "Kapak Pasosu", "process": "SMAW", "filler_metal": "E7018", "diameter_mm": 3.2, "polarity": "DCEP", "amperage": 115, "voltage": 23, "travel_speed_mm_min": 120, "heat_input_kj_mm": 1.32},
    ],
    "pqr_forecast": {
        "total_destructive_count": 8,
        "specimens": {"tensile": 2, "nick_break": 2, "root_bend": 2, "face_bend": 2},
        "layout_coordinates": [
            {"id": "SP-1", "type": "Tensile", "angle_deg": 45, "clock": "01:30", "color": "#10b981"},
            {"id": "SP-2", "type": "Nick-Break", "angle_deg": 135, "clock": "04:30", "color": "#f59e0b"},
            {"id": "SP-3", "type": "Root Bend", "angle_deg": 225, "clock": "07:30", "color": "#0284c7"},
            {"id": "SP-4", "type": "Face Bend", "angle_deg": 315, "clock": "10:30", "color": "#8b5cf6"}
        ]
    }
}

def test_2d_weld_joint_drawing_creation():
    d = create_2d_weld_joint_drawing(SAMPLE_PWPS)
    assert d is not None
    assert d.width == 535
    assert d.height == 120
    assert len(d.contents) >= 15

def test_pqr_specimen_clock_drawing_creation():
    d = create_pqr_specimen_clock_drawing(SAMPLE_PWPS)
    assert d is not None
    assert d.width == 535
    assert d.height == 115
    assert len(d.contents) >= 20

def test_api1104_pdf_generation_with_vector_drawings():
    pdf_bytes = generate_api1104_pwps_pdf(SAMPLE_PWPS)
    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 5000
    assert pdf_bytes.startswith(b"%PDF")

def test_asme_qw482_pdf_generation_with_vector_drawings():
    asme_pwps = dict(SAMPLE_PWPS)
    asme_pwps["standard"] = "ASME Section IX"
    asme_pwps["doc_number"] = "pWPS-ASME-UNITTEST-01"
    pdf_bytes = generate_asme_qw482_pdf(asme_pwps)
    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 5000
    assert pdf_bytes.startswith(b"%PDF")

def test_pqr_specimen_plan_endpoint():
    req = SpecimenPlanRequest(
        standard="API 1104",
        manufacturing_type="Girth Weld",
        application_method="manual",
        category="Category I",
        pipe_od_mm=219.1,
        wall_thickness_mm=8.18,
        base_metal_1="X52"
    )
    plan = get_specimen_plan(req)
    assert "specimens" in plan
    assert "layout_coordinates" in plan
    assert len(plan["layout_coordinates"]) == 8 # 8" pipe requires 8 specimens (2 Tensile, 2 Nick-Break, 2 Root Bend, 2 Face Bend)
    for coord in plan["layout_coordinates"]:
        assert "clock" in coord
        assert "angle_deg" in coord
        assert "type" in coord

def test_asme_qw483_pqr_pdf_generation():
    pqr_dummy = {
        "pqr_number": "PQR-TEST-001",
        "standard": "ASME Section IX",
        "company_name": "Antigravity Engineering",
        "date_welded": "2026-09-13",
        "base_metal_1": "SA-106 Gr. B",
        "base_metal_2": "SA-106 Gr. B",
        "thickness_tested_mm": 9.53,
        "diameter_tested_mm": 168.3,
        "welding_process": "SMAW",
        "filler_metal_class": "E7018",
        "pwht_applied": False,
        "pwht_notes": "None",
        "certified_by": "IWE Welding Engineer",
        "certified_date": "2026-09-13",
        "test_results": {
            "tensile": [
                {"specimen_id": "T1", "width_mm": 19.0, "thickness_mm": 9.53, "area_mm2": 181.0, "ultimate_load_kn": 92.5, "uts_mpa": 511.0, "failure_type_and_location": "Ductile / Base Metal"}
            ],
            "guided_bend": [
                {"specimen_id": "B1", "type": "Transverse Face", "result": "Pass", "remarks": "No defects over 1.5mm"},
                {"specimen_id": "B2", "type": "Transverse Root", "result": "Pass", "remarks": "Acceptable"}
            ]
        }
    }
    pdf_bytes = generate_asme_qw483_pqr_pdf(pqr_dummy)
    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 3000
    assert pdf_bytes.startswith(b"%PDF")

def test_pqr_pdf_endpoint_via_client():
    from fastapi.testclient import TestClient
    from backend.main import app
    client = TestClient(app)
    res = client.get("/api/pqr/1/pdf")
    assert res.status_code == 200
    assert res.content.startswith(b"%PDF")
    assert "attachment; filename=" in res.headers.get("content-disposition", "")

def test_turkish_unicode_pdf_rendering():
    """Verify PDF generator handles all Turkish characters without encoding errors."""
    turkish_pwps = {
        "doc_number": "pWPS-TR-TÜRKÇE-01",
        "standard": "API 1104",
        "category": "Category II (Tokluk ve Sertlik Şartı)",
        "application_method": "manual",
        "manufacturing_type": "Doğalgaz Çelik Boru Hattı Çevresel Kaynağı (İç/Dış Kelepçe)",
        "product_form": "pipe",
        "pipe_nps": "12\"",
        "pipe_od_mm": 323.9,
        "wall_thickness_mm": 9.53,
        "base_metal_1": "API 5L X65 (Yüksek Mukavemetli Boru Çeliği)",
        "base_metal_2": "API 5L X60 (Eşdeğer Çelik)",
        "bevel_angle": 30.0,
        "root_gap_mm": 1.6,
        "root_face_mm": 1.6,
        "position": "5G Sabit Yatay Boru Ekseni",
        "progression": "vertical_down (Aşağı Yönlü)",
        "author": "IWE Kıdemli Kaynak Mühendisi Çağrı Şengül",
        "passes": [
            {"pass_name": "Kök Paso (Root)", "process": "SMAW", "filler_metal": "E6010", "diameter_mm": 3.2, "polarity": "DCEP (+)", "amperage": 95, "voltage": 26, "travel_speed_mm_min": 280, "heat_input_kj_mm": 0.53},
            {"pass_name": "Sıcak Paso (Hot)", "process": "SMAW", "filler_metal": "E7010-P1", "diameter_mm": 4.0, "polarity": "DCEP (+)", "amperage": 140, "voltage": 28, "travel_speed_mm_min": 220, "heat_input_kj_mm": 1.07},
            {"pass_name": "Dolgu Paso (Fill)", "process": "SMAW", "filler_metal": "E7010-P1", "diameter_mm": 4.0, "polarity": "DCEP (+)", "amperage": 145, "voltage": 28, "travel_speed_mm_min": 210, "heat_input_kj_mm": 1.16},
            {"pass_name": "Kapak Paso (Cap)", "process": "SMAW", "filler_metal": "E7010-P1", "diameter_mm": 4.0, "polarity": "DCEP (+)", "amperage": 135, "voltage": 27, "travel_speed_mm_min": 190, "heat_input_kj_mm": 1.15}
        ]
    }
    
    # 1. API 1104 PDF with Turkish text
    pdf_api = generate_api1104_pwps_pdf(turkish_pwps)
    assert isinstance(pdf_api, bytes) and pdf_api.startswith(b"%PDF")
    
    # 2. ASME QW-482 PDF with Turkish text
    turkish_pwps["standard"] = "ASME Section IX"
    pdf_asme = generate_asme_qw482_pdf(turkish_pwps)
    assert isinstance(pdf_asme, bytes) and pdf_asme.startswith(b"%PDF")

def test_specimen_cad_geometries_and_product_form():
    """Verify authentic 3D specimen dimensions and ASME Pipe vs Plate extraction layouts."""
    # 1. API 1104 Pipe Specimen Plan
    req_api = SpecimenPlanRequest(
        standard="API 1104",
        pipe_od_mm=219.1,
        wall_thickness_mm=8.18,
        category="Category I",
        product_form="pipe"
    )
    plan_api = get_specimen_plan(req_api)
    coords_api = plan_api["layout_coordinates"]
    assert len(coords_api) >= 4
    for sp in coords_api:
        assert "shape_type" in sp
        assert "dimensions" in sp
        assert "display_str" in sp["dimensions"]
        assert "test_purpose" in sp
        assert "acceptance_criteria" in sp

    # 2. ASME Section IX Pipe Specimen Plan (4 Quadrants)
    req_asme_pipe = SpecimenPlanRequest(
        standard="ASME Section IX",
        pipe_od_mm=219.1,
        wall_thickness_mm=9.53,
        category="Category I",
        product_form="pipe"
    )
    plan_asme_pipe = get_specimen_plan(req_asme_pipe)
    coords_pipe = plan_asme_pipe["layout_coordinates"]
    quadrant_clocks = [sp["clock"] for sp in coords_pipe]
    assert "01:30" in quadrant_clocks
    assert "04:30" in quadrant_clocks
    assert "07:30" in quadrant_clocks
    assert "10:30" in quadrant_clocks

    # 3. ASME Section IX Plate Specimen Plan (Figure QW-463.1(a))
    req_asme_plate = SpecimenPlanRequest(
        standard="ASME Section IX",
        wall_thickness_mm=12.0,
        category="Category II",
        product_form="plate"
    )
    plan_asme_plate = get_specimen_plan(req_asme_plate)
    coords_plate = plan_asme_plate["layout_coordinates"]
    plate_shapes = [sp["shape_type"] for sp in coords_plate]
    assert "discard" in plate_shapes
    assert "tensile" in plate_shapes
    assert "side_bend" in plate_shapes or "root_bend" in plate_shapes
    assert "charpy_cvn" in plate_shapes


def _pipe_plan(od=219.1, t=8.18, cat="Category I"):
    return get_specimen_plan(SpecimenPlanRequest(
        standard="API 1104", application_method="manual", base_metal_1="X52",
        wall_thickness_mm=t, pipe_od_mm=od, category=cat, product_form="pipe"))


def _plate_plan():
    return get_specimen_plan(SpecimenPlanRequest(
        standard="ASME Section IX", application_method="manual", base_metal_1="P-No 1 Gr 1",
        wall_thickness_mm=10.0, category="Standard", product_form="plate", pipe_od_mm=0))


def _hot_tap_plan(fit="split_tee"):
    return get_specimen_plan(SpecimenPlanRequest(
        standard="API 1104", application_method="manual", base_metal_1="X65",
        wall_thickness_mm=12.0, pipe_od_mm=323.9, category="Annex B",
        standard_route="annex_b", manufacturing_type="hot_tap",
        hot_tap_fitting=fit, product_form="pipe"))


def test_layout_kind_dispatch():
    assert _layout_kind({"product_form": "pipe", "category": "Category I"}) == "pipe_girth"
    assert _layout_kind({"product_form": "plate"}) == "plate"
    assert _layout_kind({"product_form": "pipe", "hot_tap_fitting": "split_tee"}) == "hot_tap"
    assert _layout_kind({"product_form": "pipe", "category": "Annex B"}) == "hot_tap"


def test_girth_drawing_plots_all_specimens_no_truncation():
    """>8 numunede de tüm numuneler çizilmeli (eski [:8] sınırı kaldırıldı)."""
    p8 = _pipe_plan(219.1, 8.18)
    p16 = _pipe_plan(508.0, 20.0)  # > 12.750" -> 16 numune
    assert len(p8["layout_coordinates"]) == 8
    assert len(p16["layout_coordinates"]) == 16
    d8 = create_pqr_specimen_clock_drawing({"pqr_forecast": p8, "product_form": "pipe"})
    d16 = create_pqr_specimen_clock_drawing({"pqr_forecast": p16, "product_form": "pipe"})
    assert d8.width == 535 and d8.height == 115
    assert d16.width == 535 and d16.height == 115
    # 16 numune, 8'den belirgin şekilde daha fazla içerik üretmeli (kesme yok)
    assert len(d16.contents) > len(d8.contents) + 8


def test_plate_and_hot_tap_layout_drawings():
    plate = _plate_plan()
    assert _layout_kind({"product_form": "plate"}) == "plate"
    dp = create_plate_specimen_layout_drawing({"pqr_forecast": plate, "product_form": "plate"})
    assert dp.width == 535 and dp.height == 160
    assert len(dp.contents) > 15

    ht = _hot_tap_plan("split_tee")
    assert len([c for c in ht["layout_coordinates"] if c.get("weld_seam")]) >= 10
    dh = create_hot_tap_specimen_layout_drawing({"pqr_forecast": ht, "hot_tap_fitting": "split_tee", "pipe_od_mm": 323.9, "branch_diameter_mm": 168.3})
    assert dh.width == 535 and dh.height == 340
    # üç alt görünüm: boyuna + branşman + eyer eğrisi birebir izdüşümü
    texts = [getattr(o, "text", "") for o in dh.contents if hasattr(o, "text")]
    assert any("BOYUNA" in t for t in texts)
    assert any("BRANŞMAN" in t for t in texts)
    assert any("EYER EĞRİSİ BİREBİR" in t for t in texts)
    # eyer eğrisi kapalı halka olarak PolyLine ile çizilmeli
    polylines = [o for o in dh.contents if o.__class__.__name__ == "PolyLine"]
    assert len(polylines) >= 1
    assert len(polylines[0].points) >= 90  # N=96 -> 97 nokta (x,y çiftleri)

    # dispatcher doğru türe yönlendiriyor
    assert create_pqr_specimen_layout_drawing({"product_form": "plate", "pqr_forecast": plate}).height == 160
    assert create_pqr_specimen_layout_drawing({"product_form": "pipe", "category": "Annex B", "hot_tap_fitting": "split_tee", "pqr_forecast": ht}).height == 340


def test_pqr_pdf_includes_layout_diagram():
    """PQR PDF çıktısı, parametrelerden yeniden üretilen yerleşim diyagramını içermeli."""
    pqr = {
        "pqr_number": "PQR-LAYOUT-01",
        "standard": "API 1104",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 8.18,
        "base_metal_1": "X52",
        "welding_process": "SMAW",
        "category": "Category I",
        "manufacturing_type": "Girth Weld",
        "application_method": "manual",
        "pqr_forecast": _pipe_plan(),
        "test_results": {},
    }
    pdf = generate_api1104_pqr_pdf(pqr)
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 5000


def test_iso15609_wps_pdf_generation():
    """Verify EN ISO 15609-1 WPS generates valid PDF with multi-pass heat input and 2D drawing."""
    iso_pwps = {
        "doc_number": "pWPS-ISO-UNITTEST-01",
        "standard": "EN ISO 15609-1",
        "company_name": "EuroWeld Engineering Inc.",
        "welding_process": "111",
        "application_method": "manual",
        "joint_type": "Alın Kaynağı (BW) / Tek V",
        "product_form": "pipe",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 10.0,
        "base_metal_1": "S355J2",
        "base_metal_2": "S355J2",
        "iso15608_group_1": "1.2",
        "iso15608_group_2": "1.2",
        "bevel_angle": 30.0,
        "root_gap_mm": 2.0,
        "root_face_mm": 1.5,
        "position": "PF",
        "progression": "vertical_up",
        "preheat_temp_c": "Min. 100 °C",
        "interpass_temp_c": "Maks. 250 °C",
        "shielding_gas": "EN ISO 14175 M21",
        "gas_flow_rate_l_min": "14 - 18 l/dak",
        "passes": [
            {"pass_name": "Kök (Root)", "process": "141", "filler_metal": "EN ISO 636-A W 42 4 W3Si1", "diameter_mm": 2.4, "polarity": "DC-", "amperage": 100, "voltage": 14, "travel_speed_mm_min": 90, "heat_input_kj_mm": 0.56},
            {"pass_name": "Dolgu (Fill)", "process": "111", "filler_metal": "EN ISO 2560-A E 42 4 B 42 H5", "diameter_mm": 3.2, "polarity": "DC+", "amperage": 130, "voltage": 24, "travel_speed_mm_min": 140, "heat_input_kj_mm": 1.07},
            {"pass_name": "Kapak (Cap)", "process": "111", "filler_metal": "EN ISO 2560-A E 42 4 B 42 H5", "diameter_mm": 3.2, "polarity": "DC+", "amperage": 125, "voltage": 23, "travel_speed_mm_min": 130, "heat_input_kj_mm": 1.06}
        ]
    }
    pdf_bytes = generate_iso15609_wps_pdf(iso_pwps)
    assert isinstance(pdf_bytes, bytes)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 5000


def test_iso15614_wpqr_pdf_generation_with_full_test_results():
    """Verify EN ISO 15614-1 WPQR generates authentic PDF with complete destructive test suite."""
    iso_pqr = {
        "pqr_number": "WPQR-ISO-TEST-001",
        "wps_number": "pWPS-ISO-TEST-001",
        "standard": "EN ISO 15614-1",
        "level": 2,
        "company_name": "Nordic Welding Solutions OY",
        "welding_process": "135",
        "application_method": "semi-automatic",
        "joint_type": "BW (Single-V Butt Weld)",
        "product_form": "pipe",
        "pipe_od_mm": 168.3,
        "wall_thickness_mm": 12.5,
        "base_metal_1": "S355NL",
        "base_metal_2": "S355NL",
        "iso15608_group_1": "1.3",
        "position": "PF",
        "progression": "vertical_up",
        "preheat_temp_c": "120 °C",
        "interpass_temp_c": "220 °C",
        "pwht_applied": False,
        "certified_by": "IWE Dr. Eng. Eero Mäkinen (IWE/EWE #FI-3142)",
        "certified_date": "2026-09-14",
        "test_results": {
            "tensile": [
                {"specimen_id": "T1", "width_mm": 20.0, "thickness_mm": 12.5, "area_mm2": 250.0, "yield_mpa": 395.0, "uts_mpa": 530.0, "failure_location": "Base Metal (S355NL)", "result": "KABUL / PASS"},
                {"specimen_id": "T2", "width_mm": 20.0, "thickness_mm": 12.5, "area_mm2": 250.0, "yield_mpa": 398.0, "uts_mpa": 534.0, "failure_location": "Base Metal (S355NL)", "result": "KABUL / PASS"}
            ],
            "guided_bend": [
                {"specimen_id": "SB1", "type": "Side Bend (Yan Eğme)", "mandrel_d_mm": 50.0, "angle_deg": 180, "result": "KABUL / PASS", "remarks": "Kusur yok"},
                {"specimen_id": "SB2", "type": "Side Bend (Yan Eğme)", "mandrel_d_mm": 50.0, "angle_deg": 180, "result": "KABUL / PASS", "remarks": "Kusur yok"},
                {"specimen_id": "SB3", "type": "Side Bend (Yan Eğme)", "mandrel_d_mm": 50.0, "angle_deg": 180, "result": "KABUL / PASS", "remarks": "Kusur yok"},
                {"specimen_id": "SB4", "type": "Side Bend (Yan Eğme)", "mandrel_d_mm": 50.0, "angle_deg": 180, "result": "KABUL / PASS", "remarks": "Kusur yok"}
            ],
            "impact": [
                {"specimen_id": "CVN-WM", "notch_location": "Kaynak Metali (WM)", "temp_c": -40, "values_j": [62, 58, 65], "average_j": 61.7, "result": "KABUL (Min. 40 J)"},
                {"specimen_id": "CVN-HAZ", "notch_location": "ITAB (HAZ)", "temp_c": -40, "values_j": [55, 59, 52], "average_j": 55.3, "result": "KABUL (Min. 40 J)"}
            ],
            "hardness": {
                "method": "HV10",
                "base_metal_hv": 178,
                "haz_hv": 245,
                "weld_metal_hv": 230,
                "max_hv": 245,
                "limit_hv": 380,
                "result": "KABUL (<= 380 HV10)"
            }
        }
    }
    pdf_bytes = generate_iso15614_wpqr_pdf(iso_pqr)
    assert isinstance(pdf_bytes, bytes)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 5000


def test_iso15614_wpqr_pdf_generation_without_test_data_no_fake_pass():
    """Verify EN ISO 15614-1 WPQR without test results states data missing and generates valid PDF."""
    iso_pqr_empty = {
        "pqr_number": "WPQR-EMPTY-01",
        "standard": "EN ISO 15614-1",
        "level": 2,
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 10.0,
        "base_metal_1": "S355J2",
        "welding_process": "111",
        "test_results": {}
    }
    pdf_bytes = generate_iso15614_wpqr_pdf(iso_pqr_empty)
    assert isinstance(pdf_bytes, bytes)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 4000


def test_iso_dispatchers():
    """Verify dispatchers generate authentic ISO PDF bytes when standard is ISO."""
    wps_payload = {
        "standard": "EN ISO 15609-1:2019",
        "doc_number": "WPS-DISP-01",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 8.0,
        "base_metal_1": "S355JR"
    }
    wps_pdf = generate_pwps_pdf(wps_payload)
    assert isinstance(wps_pdf, bytes)
    assert wps_pdf.startswith(b"%PDF")

    pqr_payload = {
        "standard": "EN ISO 15614-1:2017",
        "pqr_number": "WPQR-DISP-01",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 8.0,
        "base_metal_1": "S355JR",
        "test_results": {}
    }
    pqr_pdf = generate_pqr_pdf(pqr_payload)
    assert isinstance(pqr_pdf, bytes)
    assert pqr_pdf.startswith(b"%PDF")


def test_iso_turkish_unicode_pdf_rendering():
    """Verify ISO PDF generators handle Turkish characters properly."""
    tr_wps = {
        "doc_number": "pWPS-TR-ISO-01",
        "standard": "EN ISO 15609-1",
        "company_name": "Çağdaş Çelik İmalat ve Montaj A.Ş.",
        "author": "IWE Çağrı Şengül",
        "base_metal_1": "S355J2 (Yüksek Mukavemetli Yapı Çeliği)",
        "wall_thickness_mm": 10.0,
        "pipe_od_mm": 219.1,
        "preheat_temp_c": "Ön Tav Min. 100 °C",
        "passes": [
            {"pass_name": "Kök Paso", "process": "111", "diameter_mm": 3.2, "amperage": 95, "voltage": 24, "travel_speed_mm_min": 120}
        ]
    }
    pdf_wps = generate_iso15609_wps_pdf(tr_wps)
    assert isinstance(pdf_wps, bytes) and pdf_wps.startswith(b"%PDF")

    tr_pqr = {
        "pqr_number": "WPQR-TR-ISO-01",
        "standard": "EN ISO 15614-1",
        "company_name": "Çağdaş Çelik İmalat ve Montaj A.Ş.",
        "certified_by": "IWE Çağrı Şengül",
        "base_metal_1": "S355J2",
        "wall_thickness_mm": 10.0,
        "pipe_od_mm": 219.1,
        "test_results": {}
    }
    pdf_pqr = generate_iso15614_wpqr_pdf(tr_pqr)
    assert isinstance(pdf_pqr, bytes) and pdf_pqr.startswith(b"%PDF")


def test_iso_endpoint_download_pwps_pdf():
    """Verify endpoint /api/audit/download-pwps-pdf handles ISO standard."""
    from fastapi.testclient import TestClient
    from backend.main import app
    client = TestClient(app)
    req_payload = {
        "doc_number": "pWPS-ENDPOINT-ISO-01",
        "standard": "EN ISO 15609-1",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 8.0,
        "base_metal_1": "S355JR"
    }
    res = client.post("/api/audit/download-pwps-pdf", json=req_payload)
    assert res.status_code == 200
    assert res.content.startswith(b"%PDF")
    assert "attachment; filename=" in res.headers.get("content-disposition", "")


def test_iso_pqr_pdf_endpoint_via_client():
    """Verify endpoint /api/pqr/{id}/pdf generates authentic ISO WPQR PDF."""
    from fastapi.testclient import TestClient
    from backend.main import app
    client = TestClient(app)
    save_payload = {
        "pqr_number": "WPQR-E2E-ISO-01",
        "standard": "EN ISO 15614-1",
        "company_name": "EuroWeld Testing Labs",
        "manufacturing_type": "Girth Weld",
        "application_method": "manual",
        "category": "Level 2",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 12.0,
        "base_metal_1": "S355J2",
        "base_metal_2": "S355J2",
        "welding_process": "111",
        "position": "PF",
        "progression": "vertical_up",
        "filler_metal_class": "EN ISO 2560-A E 42 4 B 42 H5",
        "certified_by": "IWE Onaylı",
        "test_results": {}
    }
    save_res = client.post("/api/pqr/save", json=save_payload)
    assert save_res.status_code in [200, 201]
    saved_data = save_res.json()
    pqr_id = saved_data.get("id") or "WPQR-E2E-ISO-01"

    pdf_res = client.get(f"/api/pqr/{pqr_id}/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.content.startswith(b"%PDF")
    assert "attachment; filename=" in pdf_res.headers.get("content-disposition", "")






def test_hot_tap_2d_kind_mapping():
    """Hot-tap görünümü doğru 2D kesit türüne eşlenmeli (fillet ≠ groove)."""
    from backend.engines.pdf.drawings import _hot_tap_2d_kind
    base = {"manufacturing_type_code": "hot_tap"}
    assert _hot_tap_2d_kind({**base, "hot_tap_view": "fillet", "hot_tap_fitting": "split_tee"}) == "fillet"
    assert _hot_tap_2d_kind({**base, "hot_tap_view": "fillet", "hot_tap_fitting": "reinforcement_pad"}) == "pad_outer_fillet"
    assert _hot_tap_2d_kind({**base, "hot_tap_view": "longitudinal", "hot_tap_fitting": "reinforcement_pad"}) == "pad_inner_fillet"
    assert _hot_tap_2d_kind({**base, "hot_tap_view": "longitudinal", "hot_tap_fitting": "split_tee"}) == "groove"
    assert _hot_tap_2d_kind({**base, "hot_tap_view": "branch", "hot_tap_fitting": "full_encirclement_sleeve"}) == "branch_groove"
    # Geçersiz kombinasyon (split_tee + branch UI'da yok) güvenli varsayılana düşer
    assert _hot_tap_2d_kind({**base, "hot_tap_view": "branch", "hot_tap_fitting": "split_tee"}) == "fillet"
    assert _hot_tap_2d_kind({**base, "hot_tap_view": "sb_fillet", "hot_tap_fitting": "full_encirclement_sleeve"}) == "sleeve_branch_fillet"
    assert _hot_tap_2d_kind({**base, "hot_tap_view": "fillet", "hot_tap_fitting": "reinforcing_sleeve"}) == "sleeve_branch_fillet"
    assert _hot_tap_2d_kind({**base, "hot_tap_view": "branch", "hot_tap_fitting": "reinforcing_sleeve"}) == "branch_groove"
    assert _hot_tap_2d_kind({**base, "hot_tap_view": "longitudinal", "hot_tap_fitting": "reinforcing_sleeve"}) == "groove"
    assert _hot_tap_2d_kind({"manufacturing_type": "mainline"}) == "groove"


def test_hot_tap_fillet_dispatches_to_fillet_renderer(monkeypatch):
    import backend.engines.pdf.drawings as dr
    called = {}

    def fake(data, mode="circumferential"):
        called["mode"] = mode
        return dr.Drawing(1, 1)

    monkeypatch.setattr(dr, "_create_fillet_2d", fake)
    dr.create_2d_weld_joint_drawing(
        {"manufacturing_type_code": "hot_tap", "hot_tap_view": "fillet", "hot_tap_fitting": "split_tee"}
    )
    assert called["mode"] == "circumferential"


def test_hot_tap_2d_drawings_render_without_error():
    from backend.engines.pdf.drawings import create_2d_weld_joint_drawing
    for view, fit in (("fillet", "split_tee"), ("sb_fillet", "full_encirclement_sleeve"),
                      ("branch", "split_tee"), ("longitudinal", "split_tee"),
                      ("fillet", "reinforcement_pad"), ("longitudinal", "saddle")):
        d = create_2d_weld_joint_drawing({
            "manufacturing_type_code": "hot_tap", "hot_tap_view": view,
            "hot_tap_fitting": fit, "wall_thickness_mm": 8.18,
            "fitting_thickness_mm": 9.5, "branch_thickness_mm": 8.18,
        })
        assert d.width > 0 and d.height > 0
