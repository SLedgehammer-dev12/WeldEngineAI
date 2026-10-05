import pytest
from backend.routes.pwps import resolve_electrode_for_pass, validate_param
from backend.database.seed_data import FILLER_METALS
from backend.engines.pdf_engine import generate_api1104_pqr_pdf, generate_asme_qw483_pqr_pdf
import json

def test_downhill_electrode_resolves_cellulosic_never_e7018():
    """Verify downhill progression never assigns uphill basic E7018 for Grade B or standard pipe."""
    # Grade B downhill
    root_gr_b = resolve_electrode_for_pass("Grade B", "root", "vertical_down", "SMAW", "Category I", 8.18)
    fill_gr_b = resolve_electrode_for_pass("Grade B", "fill", "vertical_down", "SMAW", "Category I", 8.18)
    assert root_gr_b == "E6010"
    assert fill_gr_b == "E7010-P1", f"Expected cellulosic E7010-P1 for downhill fill, got {fill_gr_b}"
    assert fill_gr_b != "E7018"

    # X52 downhill
    fill_x52 = resolve_electrode_for_pass("X52", "fill", "vertical_down", "SMAW", "Category I", 8.18)
    assert fill_x52 == "E7010-P1"
    assert fill_x52 != "E7018"

    # Uphill should still correctly assign low-hydrogen basic E7018
    fill_up = resolve_electrode_for_pass("Grade B", "fill", "vertical_up", "SMAW", "Category I", 8.18)
    assert fill_up == "E7018"

def test_qw_403_9_single_pass_layer_thickness_limit():
    """ASME QW-403.9: > 13 mm tek paso bir İHLAL DEĞİLDİR; nitelenen maks. temel
    metal 1.1T ile sınırlanır ve bloklamayan uyarı üretilir (QW-451.1 Not 3)."""
    # Normal thickness <= 13 mm
    res_valid = validate_param(
        classification="E7018",
        diameter_mm=3.2,
        amperage=120.0,
        voltage=24.0,
        travel_speed_mm_min=150.0,
        welding_process="SMAW",
        layer_thickness_mm=6.0,
        standard="ASME Section IX"
    )
    assert res_valid["is_valid"] is True
    assert len(res_valid["errors"]) == 0

    # Layer thickness > 13.0 mm (e.g. 14.5 mm) -> kısıt, ihlal değil
    res_constraint = validate_param(
        classification="E7018",
        diameter_mm=3.2,
        amperage=120.0,
        voltage=24.0,
        travel_speed_mm_min=150.0,
        welding_process="SMAW",
        layer_thickness_mm=14.5,
        standard="ASME Section IX",
        coupon_thickness_mm=20.0
    )
    assert res_constraint["is_valid"] is True
    assert res_constraint["errors"] == []
    assert any("QW-403.9" in w for w in res_constraint["warnings"])
    assert res_constraint["qw403_9"]["single_pass_over_13mm"] is True
    assert res_constraint["qw403_9"]["qualified_max_base_metal_mm"] == 22.0  # 1.1 x 20

    # API 1104'te QW-403.9 uygulanmaz
    res_api = validate_param(
        classification="E7018",
        diameter_mm=3.2,
        amperage=120.0,
        voltage=24.0,
        travel_speed_mm_min=150.0,
        welding_process="SMAW",
        layer_thickness_mm=14.5,
        standard="API 1104"
    )
    assert res_api["is_valid"] is True
    assert res_api["warnings"] == []
    assert res_api["qw403_9"] is None

def test_filler_metals_catalog_has_all_required_alloys():
    """Verify all 8 newly added / confirmed consumables exist with valid classifications."""
    classes = {f["classification"] for f in FILLER_METALS}
    required = [
        "ER80S-G", "E9018-G", "ER308L", "ER316L",
        "E308L-16", "E316L-16", "E71T-8", "E71T-1M"
    ]
    for req in required:
        assert req in classes, f"Consumable {req} must exist in FILLER_METALS catalog"

def test_api1104_pqr_pdf_generation_mechanized_and_annex_b():
    """Verify API 1104 PQR PDF generates without errors for mechanized and Annex B routes."""
    # Mechanized
    pqr_mech = {
        "pqr_number": "PQR-API-MECH-01",
        "standard": "API 1104",
        "application_method": "mechanized",
        "category": "Section 12 (Mechanized)",
        "pipe_od_mm": 323.9,
        "wall_thickness_mm": 12.7,
        "base_metal_1": "X70",
        "welding_process": "GMAW",
        "position": "5G",
        "progression": "vertical_down",
        "filler_metal_data": json.dumps({"class": "ER70S-6", "group": 4}),
        "test_results_data": json.dumps({"tensile": "PASS", "bends": "PASS"}),
        "certified_by": "IWE Engineer",
        "certified_date": "2026-09-15"
    }
    pdf_bytes = generate_api1104_pqr_pdf(pqr_mech)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 2000

    # Annex B Hot-Tap
    pqr_annex_b = {
        "pqr_number": "PQR-API-HOT-01",
        "standard": "API 1104",
        "application_method": "manual",
        "category": "Annex B",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 8.18,
        "base_metal_1": "X52",
        "welding_process": "SMAW",
        "position": "5G",
        "progression": "vertical_up",
        "filler_metal_data": json.dumps({"classification": "E7018-1", "api_group": 3}),
        "test_results_data": json.dumps({"nick_break": "PASS", "bends": "PASS", "hardness": "PASS"}),
        "certified_by": "IWE Engineer",
        "certified_date": "2026-09-15"
    }
    pdf_bytes_b = generate_api1104_pqr_pdf(pqr_annex_b)
    assert pdf_bytes_b.startswith(b"%PDF")
    assert len(pdf_bytes_b) > 2000
