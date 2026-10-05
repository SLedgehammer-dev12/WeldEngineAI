"""
P1.1 Genişletilmiş Sarf Malzeme Kütüphanesi (CRA/Duplex/LHVD)
ve P1.3 EN 1011-2 (CET, Pcm, CE_IIW, t8/5, birleşik kalınlık) testleri.
"""

from fastapi.testclient import TestClient
from backend.main import app
from backend.database.seed_data import FILLER_METALS, get_filler_safety_meta
from backend.engines.consumable_engine import validate_filler_database
from backend.engines.thermal_engine import (
    calculate_ce_iiw, calculate_pcm, calculate_cet, calculate_combined_thickness,
    calculate_t8_5, get_en1011_2_preheat,
)

client = TestClient(app)

NEW_CLASSES = ["ERNiCrMo-3", "ENiCrMo-3", "ER2209", "E2209-16", "ER2594", "E2594-16",
               "E9010-G", "E7048", "E8048"]


def test_new_consumables_present_and_consistent():
    classes = {f["classification"] for f in FILLER_METALS}
    for c in NEW_CLASSES:
        assert c in classes, f"{c} missing"
    for f in FILLER_METALS:
        if f["classification"] in NEW_CLASSES:
            assert "AS Kaynak" in f.get("commercial_brands", {})
            assert "AS Kaynak" in f.get("detailed_brands", {})
    assert validate_filler_database() == []


def test_duplex_and_cra_routing():
    cases = [("2205 Duplex", "GTAW", "ER2209"), ("2507 Super Duplex", "SMAW", "E2594-16"),
             ("Inconel 625", "GTAW", "ERNiCrMo-3"), ("Inconel 625", "SMAW", "ENiCrMo-3")]
    for bm, proc, expected in cases:
        r = client.post("/api/pwps/generate-passes", json={
            "standard": "API 1104", "product_form": "pipe", "welding_process": proc,
            "category": "Category I", "wall_thickness_mm": 10.0, "base_metal_1": bm,
            "selected_brand": "AS Kaynak", "position": "5G", "progression": "vertical_down",
        })
        assert r.status_code == 200, (bm, proc, r.text[:150])
        assert r.json()["passes"][0]["filler_metal"] == expected, (bm, proc)


def test_x80_downhill_uses_e9010g_overmatch():
    r = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104", "product_form": "pipe", "welding_process": "SMAW",
        "category": "Category I", "wall_thickness_mm": 12.0, "base_metal_1": "X80",
        "selected_brand": "AS Kaynak", "position": "5G", "progression": "vertical_down",
    })
    assert r.status_code == 200
    fillers = [p["filler_metal"] for p in r.json()["passes"]]
    assert "E9010-G" in fillers
    # kök hâlâ selülozik
    assert r.json()["passes"][0]["filler_metal"] in ("E7010-P1", "E6010")


def test_en1011_formulas_numeric():
    assert calculate_ce_iiw(0.12, 1.35, 0.02, 0.01, 0.003, 0.03, 0.02) == 0.3549
    assert calculate_pcm(0.12, 0.3, 1.35, 0.02, 0.02, 0.03, 0.01, 0.003, 0.0) == 0.201
    assert calculate_cet(0.12, 1.35, 0.01, 0.02, 0.02, 0.03) == 0.2587
    assert calculate_combined_thickness(10.0, 5.0, 2.0) == 17.0


def test_t8_5_2d_3d():
    r = calculate_t8_5(1.0, 10.0, 20.0)
    assert r["t8_5_2d_seconds"] == 11.36
    assert r["t8_5_3d_seconds"] == 5.29
    assert r["mode"] == "2D"
    assert calculate_t8_5(1.0, 20.0, 20.0)["mode"] == "3D"


def test_en1011_preheat_endpoint():
    # Isı girdisi verilmezse EN 1011-2 C.8 hesabı yapılmaz (uydurma değer üretilmez).
    r = client.post("/api/materials/en1011-preheat", json={
        "chemistry": {"C": 0.12, "Mn": 1.35, "Si": 0.3, "Cr": 0.02, "Mo": 0.01, "Ni": 0.03, "Cu": 0.02, "V": 0.003},
        "thickness_mm": 12.0, "hydrogen_class": "H10", "ambient_c": 20.0,
    })
    assert r.status_code == 200
    body = r.json()
    assert body["cet"] == 0.2587
    assert body["recommended_preheat_c"] is None
    assert body["heat_input_required"] is True

    # Net ısı girdisi verilince EN 1011-2 Ek C.8 (Method B) uygulanır.
    r_hi = client.post("/api/materials/en1011-preheat", json={
        "chemistry": {"C": 0.12, "Mn": 1.35, "Si": 0.3, "Cr": 0.02, "Mo": 0.01, "Ni": 0.03, "Cu": 0.02, "V": 0.003},
        "thickness_mm": 12.0, "hydrogen_class": "H10", "ambient_c": 20.0,
        "heat_input_kj_mm": 1.0,
    })
    assert r_hi.status_code == 200
    body_hi = r_hi.json()
    assert body_hi["heat_input_required"] is False
    assert body_hi["is_valid"] is True
    # Tp = 697·CET + 160·tanh(12/35) + 62·10^0.35 + (53·CET−32)·Q − 328 ≈ 26 °C
    assert body_hi["recommended_preheat_c"] == 26.0
    assert body_hi["components"]["no_preheat_required"] is False

    r2 = client.get("/api/materials/t8-5", params={"heat_input_kj_mm": 1.0, "thickness_mm": 10.0, "preheat_c": 20.0})
    assert r2.status_code == 200
    assert r2.json()["t8_5_2d_seconds"] == 11.36


def test_split_pass_thick_wall():
    r = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104", "product_form": "pipe", "welding_process": "SMAW",
        "category": "Category I", "wall_thickness_mm": 20.0, "bevel_angle": 30.0,
        "base_metal_1": "X65", "selected_brand": "AS Kaynak", "position": "5G",
    })
    assert r.status_code == 200
    data = r.json()
    assert any((p.get("bead_count") or 1) > 1 for p in data["passes"])
    assert any("Split-Pass" in n for n in data["notices"])

    # ince cidarda split-pass olmamalı
    r2 = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104", "product_form": "pipe", "welding_process": "SMAW",
        "category": "Category I", "wall_thickness_mm": 12.0, "bevel_angle": 30.0,
        "base_metal_1": "X65", "selected_brand": "AS Kaynak", "position": "5G",
    })
    assert not any((p.get("bead_count") or 1) > 1 for p in r2.json()["passes"])
