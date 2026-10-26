import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.engines.api1104_engine import (
    get_api1104_test_specimens,
    generate_api1104_specimen_locations
)

client = TestClient(app)

def test_hot_tap_all_5_fittings_specimen_counts():
    # Tablo B.3 (API 1104 22. Baskı, s.146) + Şekil B.3 konumları
    # 1. split_tee: boyuna 8 (2T+2NB+2RB+2FB) + köşe 12 (4NB+4RB+4M) = 20
    st = get_api1104_test_specimens(323.9, 9.5, is_annex_b=True, hot_tap_fitting="split_tee")
    assert st["total_destructive_count"] == 20
    assert st["specimens"]["tensile"] == 2
    assert st["specimens"]["nick_break"] == 6
    assert st["specimens"]["root_bend"] == 6
    assert st["specimens"]["face_bend"] == 2
    assert st["specimens"]["macro_hardness"] == 4
    assert "Table B.3" in st["table_reference"]

    # 2. full_encirclement_sleeve (ASME B31.8 Type B, 4 kaynak): boyuna 8 + halka fillet 12 + branch 12 + SB fillet 12 = 44
    fes = get_api1104_test_specimens(323.9, 9.5, is_annex_b=True, hot_tap_fitting="full_encirclement_sleeve")
    assert fes["total_destructive_count"] == 44
    assert fes["specimens"]["tensile"] == 2
    assert fes["specimens"]["nick_break"] == 14
    assert fes["specimens"]["root_bend"] == 14
    assert fes["specimens"]["macro_hardness"] == 12
    assert set(fes["seam_breakdown"].keys()) == {"longitudinal_seam", "fillet_ring", "branch", "sleeve_branch_fillet"}

    # 2b. thick wall split-tee: boyuna 8 (2T+2NB+4SB) + köşe 12 = 20
    st_t = get_api1104_test_specimens(323.9, 15.0, is_annex_b=True, hot_tap_fitting="split_tee")
    assert st_t["total_destructive_count"] == 20
    assert st_t["specimens"]["side_bend"] == 4
    assert st_t["specimens"]["face_bend"] == 0

    # 3. reinforcement_pad (3 kaynak: branch 12 + fillet 12 = 24, çekme YOK)
    pad = get_api1104_test_specimens(323.9, 9.5, is_annex_b=True, hot_tap_fitting="reinforcement_pad")
    assert pad["total_destructive_count"] == 24
    assert pad["specimens"]["tensile"] == 0
    assert pad["specimens"]["nick_break"] == 8
    assert pad["specimens"]["root_bend"] == 8
    assert pad["specimens"]["macro_hardness"] == 8
    assert set(pad["seam_breakdown"].keys()) == {"branch", "fillet"}

    # 4. saddle (3 kaynak: branch 12 + fillet 12 = 24, çekme YOK)
    sad = get_api1104_test_specimens(323.9, 9.5, is_annex_b=True, hot_tap_fitting="saddle")
    assert sad["total_destructive_count"] == 24
    assert sad["specimens"]["tensile"] == 0
    assert sad["specimens"]["nick_break"] == 8
    assert sad["specimens"]["root_bend"] == 8
    assert sad["specimens"]["macro_hardness"] == 8

    # 5. reinforcing_sleeve (branşmanlı takviye kovanı): boyuna 8 + branch groove 12 + fillet 12 = 32
    slv = get_api1104_test_specimens(323.9, 9.5, is_annex_b=True, hot_tap_fitting="reinforcing_sleeve")
    assert slv["total_destructive_count"] == 32
    assert slv["specimens"]["tensile"] == 2
    assert slv["specimens"]["nick_break"] == 10
    assert slv["specimens"]["root_bend"] == 10
    assert slv["specimens"]["face_bend"] == 2
    assert slv["specimens"]["macro_hardness"] == 8
    assert set(slv["seam_breakdown"]) == {"longitudinal_seam", "branch_groove", "branch_fillet"}
    assert any("Branşman Oluk" in n for n in slv["notes"])
    assert any("Branşman Köşe" in n for n in slv["notes"])

def test_hot_tap_all_5_fittings_specimen_locations():
    # Reinforcement pad: 12 branch_perimeter + 12 fillet_ring = 24, çekme yok
    pad_locs = generate_api1104_specimen_locations(od_mm=323.9, is_thick=False, tensile_count=0, nick_break_count=4, bend_count=4, is_category_2=False, is_annex_b=True, hot_tap_fitting="reinforcement_pad")
    assert len(pad_locs) == 24
    assert any(l["id"] == "PAD-NB1" for l in pad_locs)
    assert any(l["id"] == "PAD-F-NB1" for l in pad_locs)
    assert sum(1 for l in pad_locs if l.get("weld_seam") == "branch_perimeter") == 12
    assert sum(1 for l in pad_locs if l.get("weld_seam") == "fillet_ring") == 12
    assert not any("tensile" in (l.get("type") or "").lower() or "çekme" in (l.get("type") or "").lower() for l in pad_locs)

    # Saddle: 12 + 12 = 24
    sad_locs = generate_api1104_specimen_locations(od_mm=323.9, is_thick=False, tensile_count=0, nick_break_count=4, bend_count=4, is_category_2=False, is_annex_b=True, hot_tap_fitting="saddle")
    assert len(sad_locs) == 24
    assert any(l["id"] == "SAD-NB1" for l in sad_locs)
    assert any(l["id"] == "SAD-F-NB1" for l in sad_locs)

    # Reinforcing sleeve: boyuna 8 + branch groove 12 + branch fillet 12 = 32
    slv_locs = generate_api1104_specimen_locations(od_mm=323.9, is_thick=False, tensile_count=2, nick_break_count=10, bend_count=12, is_category_2=False, is_annex_b=True, hot_tap_fitting="reinforcing_sleeve")
    assert len(slv_locs) == 32
    assert sum(1 for l in slv_locs if l.get("weld_seam") == "longitudinal_seam") == 8
    assert sum(1 for l in slv_locs if l.get("weld_seam") == "branch_groove") == 12
    assert sum(1 for l in slv_locs if l.get("weld_seam") == "branch_fillet") == 12

    # Full encirclement sleeve Type B: 12 fillet_ring + 8 longitudinal_seam + 12 branch_groove + 12 sleeve_branch_fillet = 44
    fes_locs = generate_api1104_specimen_locations(od_mm=323.9, is_thick=False, tensile_count=2, nick_break_count=6, bend_count=8, is_category_2=False, is_annex_b=True, hot_tap_fitting="full_encirclement_sleeve")
    assert len(fes_locs) == 44
    assert sum(1 for l in fes_locs if l["id"].startswith("FES-CF-")) == 12
    assert sum(1 for l in fes_locs if l["id"].startswith("FES-LG-")) == 8
    assert sum(1 for l in fes_locs if l["id"].startswith("FES-BG-")) == 12
    assert sum(1 for l in fes_locs if l["id"].startswith("FES-SB-")) == 12

def test_pwps_taper_check_and_notices():
    # Test case 1: tf > 1.4 * th -> Taper warning triggered
    resp1 = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "product_form": "pipe",
        "manufacturing_type": "hot_tap",
        "hot_tap_fitting": "split_tee",
        "fitting_thickness_mm": 15.0,
        "wall_thickness_mm": 8.18,
        "pipe_od_mm": 219.1,
        "category": "Annex B",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_1": "X52",
        "consumable_strategy": "hot_tap_low_hydrogen"
    })
    assert resp1.status_code == 200
    data1 = resp1.json()
    notices1 = data1["notices"]
    assert any("ASME B31.8 Şekil I-1.1-4 Taper Uyarısı" in n for n in notices1)

    # Test case 2: tf <= 1.4 * th -> No taper warning
    resp2 = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "product_form": "pipe",
        "manufacturing_type": "hot_tap",
        "hot_tap_fitting": "split_tee",
        "fitting_thickness_mm": 9.5,
        "wall_thickness_mm": 8.18,
        "pipe_od_mm": 219.1,
        "category": "Annex B",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_1": "X52",
        "consumable_strategy": "hot_tap_low_hydrogen"
    })
    assert resp2.status_code == 200
    data2 = resp2.json()
    notices2 = data2["notices"]
    assert not any("Taper Uyarısı" in n for n in notices2)

    # Test case 3: Type A reinforcing sleeve notice
    resp3 = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "product_form": "pipe",
        "manufacturing_type": "hot_tap",
        "hot_tap_fitting": "reinforcing_sleeve",
        "fitting_thickness_mm": 9.5,
        "wall_thickness_mm": 8.18,
        "pipe_od_mm": 219.1,
        "category": "Annex B",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_1": "X52",
        "consumable_strategy": "hot_tap_low_hydrogen"
    })
    assert resp3.status_code == 200
    data3 = resp3.json()
    notices3 = data3["notices"]
    assert any("Branşman Köşe Kaynağı W1" in n for n in notices3)

def test_sleeve_taper_threshold_uses_t_req():
    # Fig I-1.1-4: eşik 1.4 × kovan hesap cidarı; th=8, tf=12:
    # t_req yok → 1.4×8=11.2 < 12 → taper VAR; t_req=10 → 1.4×10=14 > 12 → YOK
    def gen(treq):
        p = {
            "standard": "API 1104", "product_form": "pipe",
            "manufacturing_type": "hot_tap", "hot_tap_fitting": "split_tee",
            "hot_tap_view": "fillet", "fitting_thickness_mm": 12.0,
            "wall_thickness_mm": 8.0, "pipe_od_mm": 219.1,
            "category": "Annex B", "application_method": "manual",
            "welding_process": "SMAW", "base_metal_1": "X52",
            "consumable_strategy": "hot_tap_low_hydrogen",
        }
        if treq is not None:
            p["sleeve_required_thickness_mm"] = treq
        r = client.post("/api/pwps/generate-passes", json=p)
        assert r.status_code == 200
        return r.json()["notices"]
    assert any("I-1.1-4 Taper Uyarısı" in n for n in gen(None))
    assert not any("Taper Uyarısı" in n for n in gen(10.0))
    assert any("1.4 x 6.0" in n for n in gen(6.0))  # 1.4×6=8.4 < 12 → taper, eşik metinde

def test_pqr_specimen_plan_with_fittings():
    resp = client.post("/api/pqr/specimen-plan", json={
        "standard": "API 1104",
        "manufacturing_type": "hot_tap",
        "hot_tap_fitting": "saddle",
        "fitting_thickness_mm": 12.0,
        "application_method": "manual",
        "standard_route": "annex_b",
        "category": "Annex B",
        "pipe_od_mm": 323.9,
        "wall_thickness_mm": 9.5,
        "base_metal_1": "X52",
        "rt_ut_substitution": False,
        "product_form": "pipe"
    })
    assert resp.status_code == 200
    plan = resp.json()
    assert plan["total_destructive_count"] == 24
    assert len(plan["specimen_locations"]) == 24
    assert any(l["id"].startswith("SAD-") for l in plan["specimen_locations"])

def test_hot_tap_dynamic_weld_seam_passes():
    # 1. Split-Tee: Fillet View vs Longitudinal View
    # Fillet view + temper bead explicitly enabled (mühendislik seçeneği)
    resp_st_fillet = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "manufacturing_type": "hot_tap",
        "hot_tap_fitting": "split_tee",
        "hot_tap_view": "fillet",
        "fitting_thickness_mm": 12.7,
        "wall_thickness_mm": 7.11,
        "pipe_od_mm": 323.9,
        "category": "Annex B",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_1": "X52",
        "consumable_strategy": "api_annex_b_temper_bead",
        "enable_temper_bead": True
    })
    assert resp_st_fillet.status_code == 200
    st_fillet = resp_st_fillet.json()
    st_fillet_passes = st_fillet["passes"]
    assert len(st_fillet_passes) >= 3
    assert any(p["pass_type"] == "temper_bead" for p in st_fillet_passes)
    assert any("TEMPER BEAD" in p["pass_name"] for p in st_fillet_passes)
    assert any("Fillet Root" in p["pass_name"] or "Kök Köşe" in p["pass_name"] for p in st_fillet_passes)
    # HI_TB >= HI_root şartı
    root_hi = st_fillet_passes[0]["heat_input_kj_mm"]
    tb_hi = [p for p in st_fillet_passes if p["pass_type"] == "temper_bead"][-1]["heat_input_kj_mm"]
    assert tb_hi >= root_hi
    assert any("HI_TB" in n for n in st_fillet["notices"])

    # Temper kapatılınca standart Cap ile bitmeli
    resp_st_fillet_off = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "manufacturing_type": "hot_tap",
        "hot_tap_fitting": "split_tee",
        "hot_tap_view": "fillet",
        "fitting_thickness_mm": 12.7,
        "wall_thickness_mm": 7.11,
        "pipe_od_mm": 323.9,
        "category": "Annex B",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_1": "X52",
        "consumable_strategy": "hot_tap_low_hydrogen",
        "enable_temper_bead": False
    })
    assert resp_st_fillet_off.status_code == 200
    off_passes = resp_st_fillet_off.json()["passes"]
    assert not any(p["pass_type"] == "temper_bead" for p in off_passes)
    assert off_passes[-1]["pass_type"] == "cap"

    # Longitudinal view on split-tee: single-V on backing strip, wall thickness is tf
    resp_st_long = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "manufacturing_type": "hot_tap",
        "hot_tap_fitting": "split_tee",
        "hot_tap_view": "longitudinal",
        "fitting_thickness_mm": 12.7,
        "wall_thickness_mm": 7.11,
        "pipe_od_mm": 323.9,
        "category": "Annex B",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_1": "X52",
        "consumable_strategy": "hot_tap_low_hydrogen"
    })
    assert resp_st_long.status_code == 200
    st_long = resp_st_long.json()
    st_long_passes = st_long["passes"]
    assert any("Altlık Laması Üzeri" in p["pass_name"] for p in st_long_passes)
    assert not any(p["pass_type"] == "temper_bead" for p in st_long_passes)
    assert st_long["burn_through_risk"]["risk_level"] == "SAFE"
    assert "altlık laması" in st_long["burn_through_risk"]["warning"].lower()

    # 2. Welding Saddle: Fillet (Outer skirt directly on carrier pipe) vs Longitudinal (Inner branch collar)
    # Temper bead açık (Annex B temper stratejisi)
    resp_sad_fillet = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "manufacturing_type": "hot_tap",
        "hot_tap_fitting": "saddle",
        "hot_tap_view": "fillet",
        "fitting_thickness_mm": 10.0,
        "wall_thickness_mm": 5.0, # thin wall on carrier pipe -> evaluated for burn-through
        "pipe_od_mm": 219.1,
        "category": "Annex B",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_1": "X52",
        "consumable_strategy": "api_annex_b_temper_bead",
        "enable_temper_bead": True
    })
    assert resp_sad_fillet.status_code == 200
    sad_fillet = resp_sad_fillet.json()
    sad_fillet_passes = sad_fillet["passes"]
    assert any(p["pass_type"] == "temper_bead" for p in sad_fillet_passes)
    assert any("weep hole" in n.lower() or "tahliye deliği" in n.lower() for n in sad_fillet["notices"])
    # With 5.0 mm carrier pipe and ~0.8-1.0 kJ/mm net HI, burn-through evaluation is run on 5.0 mm
    assert sad_fillet["burn_through_risk"]["remaining_thickness_mm"] == 5.0

    # Saddle Longitudinal View (Inner branch collar fillet)
    resp_sad_inner = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "manufacturing_type": "hot_tap",
        "hot_tap_fitting": "saddle",
        "hot_tap_view": "longitudinal",
        "fitting_thickness_mm": 10.0,
        "wall_thickness_mm": 5.0,
        "pipe_od_mm": 219.1,
        "category": "Annex B",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_1": "X52",
        "consumable_strategy": "hot_tap_low_hydrogen"
    })
    assert resp_sad_inner.status_code == 200
    sad_inner = resp_sad_inner.json()
    sad_inner_passes = sad_inner["passes"]
    assert any("Branşman Kök" in p["pass_name"] for p in sad_inner_passes)
    assert any("Branşman Kapak" in p["pass_name"] for p in sad_inner_passes)
    assert sad_inner["burn_through_risk"]["risk_level"] == "SAFE"

    # 3. Reinforcing Sleeve (Type A): Prohibited fillet weld vs Longitudinal seam on backing
    resp_type_a_fillet = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "manufacturing_type": "hot_tap",
        "hot_tap_fitting": "reinforcing_sleeve",
        "hot_tap_view": "fillet",
        "fitting_thickness_mm": 9.5,
        "wall_thickness_mm": 8.18,
        "pipe_od_mm": 219.1,
        "category": "Annex B",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_1": "X52"
    })
    assert resp_type_a_fillet.status_code == 200
    type_a_fillet = resp_type_a_fillet.json()
    assert len(type_a_fillet["passes"]) >= 3
    assert any("Branşman Köşe" in n for n in type_a_fillet["notices"])
    assert type_a_fillet["burn_through_risk"]["risk_level"] == "SAFE"

    resp_type_a_long = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "manufacturing_type": "hot_tap",
        "hot_tap_fitting": "reinforcing_sleeve",
        "hot_tap_view": "longitudinal",
        "fitting_thickness_mm": 9.5,
        "wall_thickness_mm": 8.18,
        "pipe_od_mm": 219.1,
        "category": "Annex B",
        "application_method": "manual",
        "welding_process": "SMAW",
        "base_metal_1": "X52"
    })
    assert resp_type_a_long.status_code == 200
    type_a_long = resp_type_a_long.json()
    assert len(type_a_long["passes"]) >= 3
    assert any("Altlık Laması Üzeri" in p["pass_name"] for p in type_a_long["passes"])

