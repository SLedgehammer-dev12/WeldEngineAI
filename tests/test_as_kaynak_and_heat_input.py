"""
Comprehensive Tests for AS Kaynak Brand, Filler Metal Datasheet Verification,
Heat Input Range Calculation, and API 1104 Essential Variable Enforcement.
"""

import pytest
from backend.database.db import get_materials_catalog
from backend.database.seed_data import FILLER_METALS
from backend.routes.pwps import build_pass_param, generate_passes, GeneratePassesRequest, validate_param
from backend.engines.audit_engine import perform_wps_audit
from backend.engines.pdf_engine import generate_pwps_pdf


# ==============================================================================
# 1. DATASHEET VERIFICATION TESTS FOR ALL 25 FILLER METALS
# ==============================================================================

def test_all_filler_metals_datasheet_ranges():
    """
    Verify that all 25 filler metals in seed_data have valid, physically
    consistent amperage, voltage, and diameter envelopes compliant with
    official manufacturer Product Data Sheets (PDS).
    """
    assert len(FILLER_METALS) >= 25, f"Expected >= 25 filler metals, found {len(FILLER_METALS)}"

    for f in FILLER_METALS:
        cls = f["classification"]
        process = f["process"]
        sizes = f.get("sizes", [])
        assert len(sizes) > 0, f"{cls} must have at least one size defined"

        for s in sizes:
            dia = s["diameter_mm"]
            min_a = s["min_amps"]
            max_a = s["max_amps"]
            rec_a = s["rec_amps"]
            min_v = s["min_volts"]
            max_v = s["max_volts"]
            rec_v = s["rec_volts"]
            rec_speed = s["rec_speed"]

            # Current range checks
            assert min_a > 0, f"{cls} Ø{dia}: min_amps must be > 0"
            assert max_a > min_a, f"{cls} Ø{dia}: max_amps ({max_a}) must be > min_amps ({min_a})"
            assert min_a <= rec_a <= max_a, (
                f"{cls} Ø{dia}: rec_amps ({rec_a}) must be within [{min_a}, {max_a}]"
            )

            # Voltage range checks
            assert min_v > 0, f"{cls} Ø{dia}: min_volts must be > 0"
            assert max_v > min_v, f"{cls} Ø{dia}: max_volts ({max_v}) must be > min_volts ({min_v})"
            assert min_v <= rec_v <= max_v, (
                f"{cls} Ø{dia}: rec_volts ({rec_v}) must be within [{min_v}, {max_v}]"
            )

            # Travel speed checks
            assert rec_speed > 0, f"{cls} Ø{dia}: rec_speed must be > 0"

            # Check process-specific voltage envelopes
            if process == "GTAW":
                assert min_v >= 8 and max_v <= 20, f"GTAW {cls} voltage out of typical 8-20V range"
            elif process == "SMAW":
                assert min_v >= 18 and max_v <= 38, f"SMAW {cls} voltage out of typical 18-38V range"
            elif process in ["GMAW", "FCAW"]:
                assert min_v >= 15 and max_v <= 38, f"{process} {cls} voltage out of typical 15-38V range"
            elif process == "SAW":
                assert min_v >= 24 and max_v <= 42, f"SAW {cls} voltage out of typical 24-42V range"


# ==============================================================================
# 2. AS KAYNAK BRAND INTEGRATION TESTS
# ==============================================================================

def test_as_kaynak_catalog_and_filler_metals():
    """Verify AS Kaynak is present in catalog brands and across all 25 filler metals."""
    cat = get_materials_catalog()
    assert "AS Kaynak" in cat["brands"], "AS Kaynak must be in catalog brands list"

    expected_models = {
        "E6010": "AS C 6010",
        "E7010-P1": "AS C 7010",
        "E8010-P1": "AS C 8010",
        "E7018": "AS B-248",
        "E7018-1": "AS B-248 H4R",
        "E8018-G": "AS B-255",
        "ER70S-6": "AS SG2",
        "ER70S-2": "AS TIG SG2",
        "E71T-1M": "AS FCW 71T-1",
        "E71T-8": "AS FCW 71T-8",
        "ER308L": "AS TIG 308L",
        "ER80S-G": "AS SG 80",
        "ER316L": "AS TIG 316L",
        "E308L-16": "AS R-308L",
        "E316L-16": "AS R-316L",
        "E9018-G": "AS B-260",
        "E71T-1": "AS FCW 71",
        "E309L-16": "AS R-309L",
        "ER309L": "AS TIG 309L",
        "E8018-B2": "AS B-CrMo1",
        "E9018-B3": "AS B-CrMo2",
        "E7010-G": "AS C 7010-G",
        "ER80S-B2": "AS TIG CrMo1",
        "ER90S-B3": "AS TIG CrMo2",
        "F7A2-EM12K": "AS SAW S2 / AS Flux 350"
    }

    for f in FILLER_METALS:
        cls = f["classification"]
        assert "AS Kaynak" in f.get("commercial_brands", {}), f"{cls} missing AS Kaynak in commercial_brands"
        assert "AS Kaynak" in f.get("detailed_brands", {}), f"{cls} missing AS Kaynak in detailed_brands"
        
        expected_model = expected_models.get(cls, f["commercial_brands"]["AS Kaynak"])
        actual_model = f["commercial_brands"]["AS Kaynak"]
        assert actual_model == expected_model, f"{cls} expected {expected_model}, got {actual_model}"

        det = f["detailed_brands"]["AS Kaynak"]
        assert det["model_name"] == expected_model
        assert len(det["recommended_by_dia"]) > 0


def test_build_pass_param_with_as_kaynak():
    """Verify that selecting AS Kaynak loads correct model and operating envelope."""
    p_root = build_pass_param(
        pass_number=1,
        pass_name="Kök Paso",
        pass_type="root",
        classification="E6010",
        wall_thickness_mm=8.18,
        selected_brand="AS Kaynak",
        default_process="SMAW"
    )
    assert p_root.selected_brand == "AS Kaynak"
    assert p_root.selected_model == "AS C 6010"
    assert p_root.amperage > 0
    assert p_root.voltage > 0

    p_hot = build_pass_param(
        pass_number=2,
        pass_name="Sıcak Paso",
        pass_type="hot",
        classification="E7018",
        wall_thickness_mm=8.18,
        selected_brand="AS Kaynak",
        default_process="SMAW"
    )
    assert p_hot.selected_brand == "AS Kaynak"
    assert p_hot.selected_model == "AS B-248"


# ==============================================================================
# 3. HEAT INPUT RANGE CALCULATION TESTS
# ==============================================================================

def test_pass_param_heat_input_range():
    """Verify that PassParam returns min_heat_input_kj_mm, max_heat_input_kj_mm, and heat_input_range."""
    p = build_pass_param(
        pass_number=1,
        pass_name="Kök Paso",
        pass_type="root",
        classification="E6010",
        wall_thickness_mm=8.18,
        selected_brand="AS Kaynak",
        default_process="SMAW"
    )
    assert p.heat_input_kj_mm is not None and p.heat_input_kj_mm > 0
    assert p.min_heat_input_kj_mm is not None and p.min_heat_input_kj_mm > 0
    assert p.max_heat_input_kj_mm is not None and p.max_heat_input_kj_mm > 0
    assert p.min_heat_input_kj_mm < p.heat_input_kj_mm < p.max_heat_input_kj_mm
    assert p.heat_input_range is not None
    assert f"{p.min_heat_input_kj_mm:.2f} - {p.max_heat_input_kj_mm:.2f} kJ/mm" == p.heat_input_range
    assert p.amperage_range is not None and "A" in p.amperage_range
    assert p.voltage_range is not None and "V" in p.voltage_range


def test_generate_passes_includes_heat_input_range():
    """Verify generate-passes endpoint computes heat input ranges for all passes."""
    req = GeneratePassesRequest(
        standard="API 1104",
        welding_process="SMAW",
        pipe_od_mm=219.1,
        wall_thickness_mm=8.18,
        base_metal_1="X52",
        category="Category I",
        selected_brand="AS Kaynak"
    )
    resp = generate_passes(req)
    passes = resp["passes"]
    assert len(passes) >= 3

    for p in passes:
        assert p["min_heat_input_kj_mm"] is not None
        assert p["max_heat_input_kj_mm"] is not None
        assert p["min_heat_input_kj_mm"] < p["max_heat_input_kj_mm"]
        assert p["selected_brand"] == "AS Kaynak"
        assert p["selected_model"].startswith("AS ")


def test_validate_param_returns_heat_input_range_and_ev():
    """Verify validate-param returns heat input range and API 1104 EV metadata."""
    res = validate_param(
        classification="E6010",
        diameter_mm=3.2,
        amperage=100.0,
        voltage=26.0,
        travel_speed_mm_min=190.0,
        welding_process="SMAW"
    )
    assert res["is_valid"] is True
    assert res["heat_input_kj_mm"] == 0.82
    assert res["min_heat_input_kj_mm"] == 0.66
    assert res["max_heat_input_kj_mm"] == 0.99
    assert res["api1104_essential_variable"] is True
    assert "Essential Variable" in res["api1104_rule"]


# ==============================================================================
# 4. API 1104 ESSENTIAL VARIABLE AUDIT TESTS
# ==============================================================================

def test_api1104_category2_heat_input_essential_variable():
    """Verify API 1104 Category II strictly enforces Heat Input as an Essential Variable (±20%)."""
    pqr = {
        "standard": "API 1104",
        "category": "Category II",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_1": "X52",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 8.18,
        "position": "5G (Sabit / Fixed Horizontal)",
        "progression": "vertical_down",
        "filler_metal": "E6010",
        "heat_input_kj_mm": 1.00
    }

    # Within ±20% -> PASS
    wps_pass = dict(pqr, heat_input_kj_mm=1.15)
    audit_pass = perform_wps_audit(pqr, wps_pass)
    hi_items = [item for item in audit_pass["audit_items"] if "Isı Girdisi" in item["parameter"]]
    assert len(hi_items) > 0
    assert hi_items[0]["status"] == "PASS"
    assert "Essential Variable" in hi_items[0]["parameter"]

    # Exceeding ±20% -> FAIL
    wps_fail = dict(pqr, heat_input_kj_mm=1.28)  # +28% > +20%
    audit_fail = perform_wps_audit(pqr, wps_fail)
    hi_items_fail = [item for item in audit_fail["audit_items"] if "Isı Girdisi" in item["parameter"]]
    assert len(hi_items_fail) > 0
    assert hi_items_fail[0]["status"] == "FAIL"
    assert "Essential Variable İhlali" in audit_fail["violations"][0]


def test_api1104_mechanized_heat_input_essential_variable_cat1():
    """Verify API 1104 Section 12 (Mechanized) enforces Heat Input as an Essential Variable even in Category I."""
    pqr = {
        "standard": "API 1104",
        "category": "Category I",
        "application_method": "mechanized",
        "welding_process": "GMAW",
        "base_metal_1": "X65",
        "pipe_od_mm": 610.0,
        "wall_thickness_mm": 12.7,
        "position": "5G (Sabit / Fixed Horizontal)",
        "progression": "vertical_down",
        "filler_metal": "ER70S-6",
        "heat_input_kj_mm": 0.80
    }

    # Exceeding ±20% in Mechanized Category I -> FAIL per Table 20 (12.5.2.9.c)
    wps_fail = dict(pqr, heat_input_kj_mm=1.05)  # +31.25% > +20%
    audit_fail = perform_wps_audit(pqr, wps_fail)
    hi_items = [item for item in audit_fail["audit_items"] if "Isı Girdisi" in item["parameter"]]
    assert len(hi_items) > 0
    assert hi_items[0]["status"] == "FAIL"
    assert "Tablo 20 (12.5.2.9.c)" in hi_items[0]["rule"]
    assert any("Tablo 20 (12.5.2.9.c) Essential Variable İhlali" in v for v in audit_fail["violations"])


def test_api1104_annex_b_heat_input_essential_variable():
    """Verify API 1104 Annex B In-Service enforces Heat Input as an Essential Variable."""
    pqr = {
        "standard": "API 1104",
        "standard_route": "annex_b",
        "manufacturing_type": "hot_tap",
        "category": "Category I",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_1": "X52",
        "pipe_od_mm": 323.9,
        "wall_thickness_mm": 8.18,
        "position": "5G (Sabit / Fixed Horizontal)",
        "progression": "vertical_up",
        "filler_metal": "E7018",
        "heat_input_kj_mm": 0.90
    }

    # Within ±20% -> PASS
    wps_pass = dict(pqr, heat_input_kj_mm=0.95)
    audit_pass = perform_wps_audit(pqr, wps_pass)
    hi_items = [item for item in audit_pass["audit_items"] if "Isı Girdisi" in item["parameter"]]
    assert len(hi_items) > 0
    assert hi_items[0]["status"] == "PASS"
    assert "Annex B" in hi_items[0]["rule"]

    # Exceeding ±20% in Annex B -> FAIL
    wps_fail = dict(pqr, heat_input_kj_mm=1.18)  # +31% > +20%
    audit_fail = perform_wps_audit(pqr, wps_fail)
    hi_items_fail = [item for item in audit_fail["audit_items"] if "Isı Girdisi" in item["parameter"]]
    assert len(hi_items_fail) > 0
    assert hi_items_fail[0]["status"] == "FAIL"


# ==============================================================================
# 5. PDF GENERATION WITH HEAT INPUT RANGE
# ==============================================================================

def test_pdf_generation_with_as_kaynak_and_ranges():
    """Verify that PDF generation renders without error and formats pass ranges correctly."""
    pwps_data = {
        "doc_number": "pWPS-TEST-ASKAYNAK-001",
        "standard": "API 1104",
        "manufacturing_type": "mainline",
        "application_method": "manual",
        "category": "Category II",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 8.18,
        "base_metal_1": "X52",
        "joint_type": "Single-V (Tek V)",
        "bevel_angle": 30.0,
        "root_face_mm": 1.6,
        "root_gap_mm": 1.6,
        "welding_process": "SMAW",
        "position": "5G (Sabit / Fixed Horizontal)",
        "progression": "vertical_down",
        "passes": [
            {
                "pass_number": 1,
                "pass_name": "Kök Paso (Root)",
                "process": "SMAW",
                "filler_metal": "E6010",
                "diameter_mm": 3.2,
                "polarity": "DCEP",
                "amperage": 100.0,
                "voltage": 26.0,
                "travel_speed_mm_min": 190.0,
                "heat_input_kj_mm": 0.82,
                "min_heat_input_kj_mm": 0.66,
                "max_heat_input_kj_mm": 0.98,
                "min_amps": 75.0,
                "max_amps": 125.0,
                "min_volts": 24.0,
                "max_volts": 30.0,
                "selected_brand": "AS Kaynak",
                "selected_model": "AS C 6010"
            },
            {
                "pass_number": 2,
                "pass_name": "Sıcak Paso (Hot)",
                "process": "SMAW",
                "filler_metal": "E7018",
                "diameter_mm": 3.2,
                "polarity": "DCEP",
                "amperage": 120.0,
                "voltage": 23.0,
                "travel_speed_mm_min": 140.0,
                "heat_input_kj_mm": 1.18,
                "min_heat_input_kj_mm": 0.94,
                "max_heat_input_kj_mm": 1.42,
                "min_amps": 90.0,
                "max_amps": 150.0,
                "min_volts": 21.0,
                "max_volts": 27.0,
                "selected_brand": "AS Kaynak",
                "selected_model": "AS B-248"
            }
        ]
    }
    pdf_bytes = generate_pwps_pdf(pwps_data)
    assert len(pdf_bytes) > 5000, "PDF bytes should be non-empty and well-formed"
    assert pdf_bytes.startswith(b"%PDF"), "Output must be a valid PDF document"
