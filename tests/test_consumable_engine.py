"""
Tests for Advanced Consumable Selection Engine, Commercial Brand Models, and Annex B Rules
"""

import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.database.seed_data import PIPE_DIMENSIONS, FILLER_METALS, CONSUMABLE_STRATEGIES

client = TestClient(app)

def test_asme_b36_10m_10_and_12_inch_dimensions():
    """Verify 10" and 12" pipe schedule dimensions according to ASME B36.10M."""
    pipes_10 = {p["schedule"]: p["wt_mm"] for p in PIPE_DIMENSIONS if p["nps"] == '10"'}
    pipes_12 = {p["schedule"]: p["wt_mm"] for p in PIPE_DIMENSIONS if p["nps"] == '12"'}
    
    # 10" checks
    assert pipes_10["Sch 40 (STD)"] == 9.27
    assert pipes_10["XS"] == 12.70
    assert pipes_10["Sch 80"] == 15.09
    assert pipes_10["Sch 160"] == 28.58
    
    # 12" checks
    assert pipes_12["Sch 40 (STD)"] == 9.53
    assert pipes_12["XS"] == 12.70
    assert pipes_12["Sch 80"] == 17.48
    assert pipes_12["Sch 160"] == 33.32

def test_pipeline_cellulosic_selection():
    """Verify normal cross-country pipeline defaults to cellulosic passes."""
    payload = {
        "standard": "API 1104",
        "product_form": "pipe",
        "welding_process": "SMAW",
        "category": "Category I",
        "wall_thickness_mm": 8.18,
        "base_metal_1": "X52",
        "consumable_strategy": "pipeline_cellulosic",
        "selected_brand": "Lincoln Electric"
    }
    res = client.post("/api/pwps/generate-passes", json=payload)
    assert res.status_code == 200
    data = res.json()
    
    passes = data["passes"]
    assert len(passes) >= 3
    # Root pass must be E6010 Fleetweld 5P+
    assert passes[0]["filler_metal"] == "E6010"
    assert passes[0]["selected_brand"] == "Lincoln Electric"
    assert "Fleetweld" in passes[0]["selected_model"]
    assert passes[0]["is_low_hydrogen"] is False
    
    # Hot and Fill passes must be E7010-P1 Shield-Arc 85
    assert passes[1]["filler_metal"] == "E7010-P1"
    assert "Shield-Arc" in passes[1]["selected_model"]

def test_annex_b_hot_tap_switches_to_low_hydrogen():
    """Verify Annex B (Hot-Tap) automatically switches to low-hydrogen basic to prevent HICC."""
    payload = {
        "standard": "API 1104",
        "product_form": "pipe",
        "welding_process": "SMAW",
        "category": "Annex B",
        "wall_thickness_mm": 6.35,
        "base_metal_1": "X52",
        "consumable_strategy": "auto",
        "selected_brand": "Böhler Welding"
    }
    res = client.post("/api/pwps/generate-passes", json=payload)
    assert res.status_code == 200
    data = res.json()
    
    # Active strategy should be api_annex_b_standard_low_h2 (legacy alias: hot_tap_low_hydrogen)
    assert data["active_strategy"]["id"] == "api_annex_b_standard_low_h2"
    assert any("HICC" in notice for notice in data["notices"])
    
    # Passes must be low-hydrogen basic E7018-1
    passes = data["passes"]
    assert passes[0]["filler_metal"] == "E7018-1"
    assert passes[0]["is_low_hydrogen"] is True
    assert "FOX EV 50-W" in passes[0]["selected_model"]

def test_manufacturer_operating_parameters_and_heat_input():
    """Verify manufacturer parameters are used for V, A, S and heat input."""
    # Lincoln Electric
    payload_lincoln = {
        "standard": "API 1104",
        "product_form": "pipe",
        "welding_process": "SMAW",
        "category": "Category I",
        "wall_thickness_mm": 8.18,
        "base_metal_1": "X52",
        "consumable_strategy": "pipeline_cellulosic",
        "selected_brand": "Lincoln Electric"
    }
    res_l = client.post("/api/pwps/generate-passes", json=payload_lincoln)
    data_l = res_l.json()
    p0_l = data_l["passes"][0]
    
    # Böhler Welding
    payload_bohler = {
        "standard": "API 1104",
        "product_form": "pipe",
        "welding_process": "SMAW",
        "category": "Category I",
        "wall_thickness_mm": 8.18,
        "base_metal_1": "X52",
        "consumable_strategy": "pipeline_cellulosic",
        "selected_brand": "Böhler Welding"
    }
    res_b = client.post("/api/pwps/generate-passes", json=payload_bohler)
    data_b = res_b.json()
    p0_b = data_b["passes"][0]
    
    # Verify manufacturer parameters differ appropriately
    assert p0_l["selected_brand"] == "Lincoln Electric"
    assert p0_b["selected_brand"] == "Böhler Welding"
    assert p0_l["selected_model"] != p0_b["selected_model"]
    
    # Verify heat input equation: HI = (60 * V * A) / (1000 * S)
    expected_hi_l = round((60.0 * p0_l["voltage"] * p0_l["amperage"]) / (1000.0 * p0_l["travel_speed_mm_min"]), 2)
    assert abs(p0_l["heat_input_kj_mm"] - expected_hi_l) < 0.05
    
    # Verify mechanical properties exist
    assert p0_l["mechanical_properties"] is not None
    assert "yield_strength_mpa" in p0_l["mechanical_properties"]
    assert "impact_toughness" in p0_l["mechanical_properties"]

def test_5g_pass_by_pass_progression_recalculation():
    """
    Verify 5G pass-by-pass dynamic progression toggling and multi-criteria consumable resolution:
    - Downhill (Aşağı) -> Cellulosic fast-freeze E7010-P1, high travel speed (~220 mm/min), HI ~0.9 kJ/mm.
    - Uphill (Yukarı) -> Basic low-hydrogen E7018, weave travel speed (~110 mm/min), HI ~1.8 kJ/mm.
    - High SMYS (X70) -> E8010-P1 downhill vs E8018-G / E9018-G uphill.
    - Annex B Hot-Tap -> Enforces low hydrogen basic regardless of progression.
    """
    # 1. Standard X52 Fill Pass Downhill
    req_down = {
        "pass_number": 3,
        "pass_name": "Dolgu Paso 1 (Fill 1)",
        "pass_type": "fill",
        "base_metal": "X52",
        "welding_process": "SMAW",
        "progression": "vertical_down",
        "category": "Category I",
        "wall_thickness_mm": 8.18,
        "selected_brand": "Magmaweld"
    }
    res_down = client.post("/api/pwps/recalculate-pass", json=req_down)
    assert res_down.status_code == 200
    p_down = res_down.json()
    assert p_down["filler_metal"] == "E7010-P1"
    assert p_down["is_low_hydrogen"] is False
    assert p_down["travel_speed_mm_min"] >= 180.0
    assert p_down["heat_input_kj_mm"] <= 1.2

    # 2. Toggle to Uphill
    req_up = {
        "pass_number": 3,
        "pass_name": "Dolgu Paso 1 (Fill 1)",
        "pass_type": "fill",
        "base_metal": "X52",
        "welding_process": "SMAW",
        "progression": "vertical_up",
        "category": "Category I",
        "wall_thickness_mm": 8.18,
        "selected_brand": "Magmaweld"
    }
    res_up = client.post("/api/pwps/recalculate-pass", json=req_up)
    assert res_up.status_code == 200
    p_up = res_up.json()
    assert p_up["filler_metal"] == "E7018"
    assert p_up["is_low_hydrogen"] is True
    assert p_up["travel_speed_mm_min"] <= 130.0
    assert p_up["heat_input_kj_mm"] >= 1.4

    # 3. High-strength pipe X70 uphill
    req_x70 = {
        "pass_number": 3,
        "pass_name": "Dolgu Paso 1 (Fill 1)",
        "pass_type": "fill",
        "base_metal": "X70",
        "welding_process": "SMAW",
        "progression": "vertical_up",
        "category": "Category I",
        "wall_thickness_mm": 12.0,
        "selected_brand": "Lincoln Electric"
    }
    res_x70 = client.post("/api/pwps/recalculate-pass", json=req_x70)
    assert res_x70.status_code == 200
    p_x70 = res_x70.json()
    assert p_x70["filler_metal"] in ["E8018-G", "E9018-G"]

    # 4. Annex B Hot-Tap downhill still enforces low hydrogen
    req_annex_b = {
        "pass_number": 1,
        "pass_name": "Kök Paso (Root)",
        "pass_type": "root",
        "base_metal": "X52",
        "welding_process": "SMAW",
        "progression": "vertical_down",
        "category": "Annex B",
        "wall_thickness_mm": 6.35,
        "selected_brand": "Böhler Welding"
    }
    res_ab = client.post("/api/pwps/recalculate-pass", json=req_annex_b)
    assert res_ab.status_code == 200
    p_ab = res_ab.json()
    assert p_ab["filler_metal"] == "E7018-1"
    assert p_ab["is_low_hydrogen"] is True


def test_individual_pass_brand_and_electrode_selection():
    """
    Verify per-pass brand, electrode, and diameter selection:
    1. Preloaded intelligent recommendations (Root: E6010 Fleetweld 5P+, Hot/Fill: E7010-P1 Shield-Arc 70+).
    2. Overriding a single pass's brand to ESAB / Böhler / GeKa / Magmaweld updates model & manufacturer operating parameters.
    3. Overriding electrode classification (e.g. from cellulosic E7010 to basic E7018-1) switches envelope and low-hydrogen flags.
    4. Pass-by-pass overrides in generate-passes endpoint (pass_brands, pass_fillers, pass_diameters).
    """
    # 1. Generate passes with default Lincoln Electric
    gen_req = {
        "standard": "API 1104",
        "product_form": "pipe",
        "welding_process": "SMAW",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 8.18,
        "base_metal_1": "X52",
        "category": "Category I",
        "position": "5G",
        "progression": "vertical_down",
        "consumable_strategy": "pipeline_cellulosic",
        "selected_brand": "Lincoln Electric"
    }
    res = client.post("/api/pwps/generate-passes", json=gen_req)
    assert res.status_code == 200
    passes = res.json()["passes"]
    assert len(passes) >= 3

    # Check preloaded recommendations
    p0 = passes[0] # Root
    assert p0["filler_metal"] == "E6010"
    assert p0["selected_brand"] == "Lincoln Electric"
    assert p0["selected_model"] == "Fleetweld 5P+"
    assert p0["available_diameters"] == [2.4, 3.2, 4.0, 5.0, 6.0]
    assert p0["amperage"] == 105.0 # 3.2mm Fleetweld 5P+ (Lincoln datasheet 75-135 A, mid 105)
    assert p0["heat_input_kj_mm"] > 0

    p1 = passes[1] # Hot
    assert p1["filler_metal"] == "E7010-P1"
    assert p1["selected_brand"] == "Lincoln Electric"
    assert p1["selected_model"] == "Shield-Arc 85"

    # 2. Recalculate pass 2 with ESAB and E7018
    recalc_req = {
        "pass_number": 2,
        "pass_name": "Sıcak Paso (Hot Pass)",
        "pass_type": "hot",
        "base_metal": "X52",
        "welding_process": "SMAW",
        "progression": "vertical_down",
        "category": "Category I",
        "wall_thickness_mm": 8.18,
        "selected_brand": "ESAB",
        "custom_filler": "E7018",
        "diameter_mm": 3.2
    }
    res_recalc = client.post("/api/pwps/recalculate-pass", json=recalc_req)
    assert res_recalc.status_code == 200
    p2_updated = res_recalc.json()
    assert p2_updated["filler_metal"] == "E7018"
    assert p2_updated["selected_brand"] == "ESAB"
    assert p2_updated["selected_model"] == "OK 48.00"
    assert p2_updated["is_low_hydrogen"] is True
    assert p2_updated["available_diameters"] == [2.5, 3.2, 4.0, 5.0]

    # 3. Recalculate pass with Böhler Welding and diameter change to 4.0mm
    recalc_req_bohler = {
        "pass_number": 3,
        "pass_name": "Dolgu Paso 1 (Fill 1)",
        "pass_type": "fill",
        "base_metal": "X52",
        "welding_process": "SMAW",
        "progression": "vertical_down",
        "category": "Category I",
        "wall_thickness_mm": 8.18,
        "selected_brand": "Böhler Welding",
        "custom_filler": "E7010-P1",
        "diameter_mm": 4.0
    }
    res_b = client.post("/api/pwps/recalculate-pass", json=recalc_req_bohler)
    assert res_b.status_code == 200
    p3_b = res_b.json()
    assert p3_b["selected_brand"] == "Böhler Welding"
    assert p3_b["selected_model"] == "BÖHLER FOX CEL 75"
    assert p3_b["diameter_mm"] == 4.0
    assert p3_b["amperage"] == 140.0 # 4.0mm FOX CEL 75

    # 4. Generate passes with explicit pass_brands & pass_fillers dict
    gen_custom = {
        "standard": "API 1104",
        "product_form": "pipe",
        "welding_process": "SMAW",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 8.18,
        "base_metal_1": "X52",
        "pass_brands": {
            "Kök Paso (Root)": "Magmaweld",
            "Sıcak Paso (Hot Pass)": "Gedik / GeKa"
        },
        "pass_fillers": {
            "Sıcak Paso (Hot Pass)": "E7018-1"
        }
    }
    res_custom = client.post("/api/pwps/generate-passes", json=gen_custom)
    assert res_custom.status_code == 200
    custom_passes = res_custom.json()["passes"]
    assert custom_passes[0]["selected_brand"] == "Magmaweld"
    assert custom_passes[0]["selected_model"] == "Magmaweld C 6010"
    assert custom_passes[1]["selected_brand"] == "Gedik / GeKa"
    assert custom_passes[1]["filler_metal"] == "E7018-1"
    assert custom_passes[1]["selected_model"] == "GeKa Lotus B 7018-1"


def test_dynamic_pass_count_and_layer_thickness():
    """
    User Request #10:
    Paso sayısı azaltılıp artırılabilmeli, katman kalınlıkları (layer_thickness_mm)
    ve kaynak hızı / ısı girdisi parametreleri dinamik güncellenmeli.
    Toplam katman kalınlığı et kalınlığına eşit olmalı (sum(t_layer) == t).
    """
    wall_t = 12.0

    # 1. Generate with target_pass_count = 4
    res_4 = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "product_form": "pipe",
        "welding_process": "SMAW",
        "pipe_od_mm": 323.8,
        "wall_thickness_mm": wall_t,
        "base_metal_1": "X60",
        "target_pass_count": 4
    })
    assert res_4.status_code == 200
    data_4 = res_4.json()
    passes_4 = data_4["passes"]
    assert len(passes_4) == 4
    
    # Check sum of layer thicknesses equals wall thickness
    sum_t_4 = sum(p["layer_thickness_mm"] for p in passes_4)
    assert abs(sum_t_4 - wall_t) < 0.01

    # 2. Generate with target_pass_count = 7 (thinner layers, more passes)
    res_7 = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "product_form": "pipe",
        "welding_process": "SMAW",
        "pipe_od_mm": 323.8,
        "wall_thickness_mm": wall_t,
        "base_metal_1": "X60",
        "target_pass_count": 7
    })
    assert res_7.status_code == 200
    data_7 = res_7.json()
    passes_7 = data_7["passes"]
    assert len(passes_7) == 7

    sum_t_7 = sum(p["layer_thickness_mm"] for p in passes_7)
    assert abs(sum_t_7 - wall_t) < 0.01

    # Compare fill passes between 4-pass and 7-pass:
    # 7 passes should have smaller layer_thickness_mm on fill passes
    # and correspondingly faster travel speed and lower heat input
    fill_4 = [p for p in passes_4 if p["pass_type"] == "fill"][0]
    fill_7 = [p for p in passes_7 if p["pass_type"] == "fill"][0]

    assert fill_7["layer_thickness_mm"] < fill_4["layer_thickness_mm"]
    assert fill_7["travel_speed_mm_min"] > fill_4["travel_speed_mm_min"]
    assert fill_7["heat_input_kj_mm"] < fill_4["heat_input_kj_mm"]

    # 3. Test recalculate_pass with custom layer_thickness_mm
    recalc_thick = client.post("/api/pwps/recalculate-pass", json={
        "pass_number": 3,
        "pass_name": "Dolgu Paso 1 (Fill 1)",
        "pass_type": "fill",
        "base_metal": "X60",
        "welding_process": "SMAW",
        "progression": "vertical_down",
        "category": "Category I",
        "wall_thickness_mm": wall_t,
        "selected_brand": "Lincoln Electric",
        "layer_thickness_mm": 4.5
    })
    assert recalc_thick.status_code == 200
    p_thick = recalc_thick.json()

    recalc_thin = client.post("/api/pwps/recalculate-pass", json={
        "pass_number": 3,
        "pass_name": "Dolgu Paso 1 (Fill 1)",
        "pass_type": "fill",
        "base_metal": "X60",
        "welding_process": "SMAW",
        "progression": "vertical_down",
        "category": "Category I",
        "wall_thickness_mm": wall_t,
        "selected_brand": "Lincoln Electric",
        "layer_thickness_mm": 1.5
    })
    assert recalc_thin.status_code == 200
    p_thin = recalc_thin.json()

    assert p_thin["travel_speed_mm_min"] > p_thick["travel_speed_mm_min"]
    assert p_thin["heat_input_kj_mm"] < p_thick["heat_input_kj_mm"]



