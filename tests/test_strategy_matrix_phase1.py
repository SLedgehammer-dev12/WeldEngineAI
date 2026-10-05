"""
Faz 1: 25 senaryolu sarf malzeme matrisi, proses uyumluluğu ve temper bead toggle testleri.
"""

from fastapi.testclient import TestClient
from backend.main import app
from backend.database.seed_data import CONSUMABLE_STRATEGIES
from backend.database.db import get_strategies_filtered

client = TestClient(app)


def test_strategy_counts_and_scopes():
    api = [s for s in CONSUMABLE_STRATEGIES if s["standard_scope"] == "API 1104"]
    asme = [s for s in CONSUMABLE_STRATEGIES if s["standard_scope"] == "ASME Section IX"]
    assert len(api) == 19  # +api_duplex, api_cra_inconel, api_lhvd_pipeline (P1.1)
    assert len(asme) == 12
    assert len(CONSUMABLE_STRATEGIES) == 31
    for s in CONSUMABLE_STRATEGIES:
        for key in ["why_selected", "where_used", "welding_progression_rule",
                    "standard_code_refs", "has_temper_bead", "compatible_processes"]:
            assert key in s, f"{s['id']} missing {key}"
        assert s["root"] and s["hot"] and s["fill"] and s["cap"]


def test_process_compatibility_filter():
    # SMAW seçiliyken GMAW/FCAW telleri önerilmez
    smaw = get_strategies_filtered("API 1104", "SMAW")
    ids = [s["id"] for s in smaw]
    assert "api_mechanized_pipeline_gmaw_fcaw" not in ids
    assert "api_pipeline_cellulosic" in ids
    gmaw = get_strategies_filtered("API 1104", "GMAW")
    assert [s["id"] for s in gmaw] == ["api_mechanized_pipeline_gmaw_fcaw"]
    asme_gmaw = get_strategies_filtered("ASME Section IX", "GMAW")
    assert [s["id"] for s in asme_gmaw] == ["asme_gmaw_solid_spool"]
    assert [s["id"] for s in get_strategies_filtered("API 1104", "SAW")] == ["api_saw_shop_girth"]
    assert [s["id"] for s in get_strategies_filtered("ASME Section IX", "SAW")] == ["asme_saw_vessel_seam"]


def test_explicit_incompatible_strategy_falls_back():
    res = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "product_form": "pipe",
        "welding_process": "SMAW",
        "wall_thickness_mm": 8.18,
        "base_metal_1": "X52",
        "consumable_strategy": "asme_gmaw_solid_spool",
        "selected_brand": "Lincoln Electric"
    })
    assert res.status_code == 200
    data = res.json()
    assert data["active_strategy"]["id"] != "asme_gmaw_solid_spool"
    assert any("Uyumsuzlu" in n for n in data["notices"])


def test_tiein_gold_weld_produces_low_hydrogen_uphill():
    res = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "product_form": "pipe",
        "welding_process": "SMAW",
        "wall_thickness_mm": 8.18,
        "base_metal_1": "X52",
        "consumable_strategy": "api_tiein_gold_weld",
        "selected_brand": "Lincoln Electric"
    })
    assert res.status_code == 200
    data = res.json()
    assert data["active_strategy"]["id"] == "api_tiein_gold_weld"
    assert data["passes"][0]["filler_metal"] == "E7018-1"
    assert all(p["progression"] == "vertical_up" for p in data["passes"])
    assert any("%100 RT" in n for n in data["notices"])


def test_stainless_304_scenario():
    res = client.post("/api/pwps/generate-passes", json={
        "standard": "ASME Section IX",
        "product_form": "pipe",
        "welding_process": "GTAW",
        "wall_thickness_mm": 6.0,
        "base_metal_1": "SA-312 TP304",
        "consumable_strategy": "asme_stainless_304",
        "selected_brand": "Lincoln Electric"
    })
    assert res.status_code == 200
    data = res.json()
    assert data["passes"][0]["filler_metal"] == "ER308L"


def test_dissimilar_and_crmo_fillers_resolve():
    # Cr-Mo kok P-No eslesmesi: P11 -> ER80S-B2 (ER70S-2 P-No 1 karbon kok artik kullanilmaz)
    for sid, root in [("asme_dissimilar_carbon_to_ss", "ER309L"),
                      ("asme_cr_mo_high_temp_p11_p22", "ER80S-B2")]:
        res = client.post("/api/pwps/generate-passes", json={
            "standard": "ASME Section IX",
            "product_form": "pipe",
            "welding_process": "SMAW",
            "wall_thickness_mm": 8.0,
            "base_metal_1": "X52",
            "consumable_strategy": sid,
            "selected_brand": "Lincoln Electric"
        })
        assert res.status_code == 200
        assert res.json()["passes"][0]["filler_metal"] == root


def test_strategies_endpoint_filters():
    r1 = client.get("/api/materials/strategies", params={"standard": "API 1104", "process": "SMAW"})
    assert r1.status_code == 200
    assert len(r1.json()) == 17  # +api_duplex, api_cra_inconel, api_lhvd_pipeline (P1.1)
    r2 = client.get("/api/materials/strategies", params={"standard": "ASME Section IX"})
    assert r2.status_code == 200
    assert len(r2.json()) == 12
    r3 = client.get("/api/materials/strategies", params={"standard": "API 1104", "process": "SAW"})
    assert r3.status_code == 200
    assert [s["id"] for s in r3.json()] == ["api_saw_shop_girth"]


def test_saw_auto_and_explicit():
    res = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "product_form": "pipe",
        "welding_process": "SAW",
        "position": "1G",
        "wall_thickness_mm": 12.7,
        "base_metal_1": "X52",
        "consumable_strategy": "auto",
        "selected_brand": "Lincoln Electric"
    })
    assert res.status_code == 200
    data = res.json()
    assert data["active_strategy"]["id"] == "api_saw_shop_girth"
    assert data["passes"][0]["filler_metal"] == "F7A2-EM12K"
    assert data["passes"][0]["process"] == "SAW"

    res2 = client.post("/api/pwps/generate-passes", json={
        "standard": "ASME Section IX",
        "product_form": "pipe",
        "welding_process": "SAW",
        "position": "1G",
        "wall_thickness_mm": 16.0,
        "base_metal_1": "X52",
        "consumable_strategy": "asme_saw_vessel_seam",
        "selected_brand": "ESAB"
    })
    assert res2.status_code == 200
    assert res2.json()["passes"][0]["filler_metal"] == "F7A2-EM12K"


def test_ce_triggers_temper_suggestion():
    res = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "manufacturing_type": "hot_tap",
        "hot_tap_fitting": "split_tee",
        "hot_tap_view": "fillet",
        "wall_thickness_mm": 7.11,
        "fitting_thickness_mm": 9.5,
        "category": "Annex B",
        "welding_process": "SMAW",
        "base_metal_1": "X52",
        "consumable_strategy": "api_annex_b_standard_low_h2",
        "enable_temper_bead": False,
        "mtc_ce": 0.45,
        "mtc_pcm": 0.21
    })
    assert res.status_code == 200
    assert any("Temper Bead" in n and "önerilir" in n for n in res.json()["notices"])
