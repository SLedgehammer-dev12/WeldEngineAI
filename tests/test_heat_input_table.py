"""
API 1104 Isı Girdisi (Heat Input) Tablosu & Consumable Denetim Testleri
- Database'deki tüm tel/elektrotların amperaj/voltaj/çap tutarlılığı
- Heat Input'ın essential variable olarak işlenmesi (±%20)
- AS Kaynak üreticisinin tüm filler'larda mevcut olması
"""

from fastapi.testclient import TestClient
from backend.main import app
from backend.database.seed_data import FILLER_METALS
from backend.engines.consumable_engine import (
    build_api1104_heat_input_table,
    validate_filler_database,
    compute_heat_input_envelope,
    API1104_HEAT_INPUT_ESSENTIAL_PCT,
)

client = TestClient(app)


def test_filler_database_has_no_amperage_voltage_diameter_issues():
    """Tüm elektrot/tellerin amperaj, voltaj ve çap bilgileri tutarlı olmalı."""
    issues = validate_filler_database()
    assert issues == [], f"Consumable veri tutarsızlıkları: {issues}"


def test_heat_input_table_structure_and_ranges():
    """Tablo satırlarında amperaj/voltaj/çap ve ısı girdisi aralığı doğru olmalı."""
    table = build_api1104_heat_input_table()
    assert table["row_count"] > 0
    assert table["essential_variable"]["is_essential"] is True
    assert table["essential_variable"]["tolerance_pct"] == API1104_HEAT_INPUT_ESSENTIAL_PCT == 20.0

    for r in table["rows"]:
        assert r["amperage_min"] <= r["amperage_rec"] <= r["amperage_max"], r
        assert r["voltage_min"] <= r["voltage_rec"] <= r["voltage_max"], r
        assert r["min_heat_input_kj_mm"] <= r["nominal_heat_input_kj_mm"] <= r["max_heat_input_kj_mm"], r
        assert r["essential_variable"] is True
        assert r["diameter_mm"] > 0


def test_heat_input_envelope_math():
    """En düşük enerji = min V·min A·max hız; en yüksek = max V·max A·min hız."""
    env = compute_heat_input_envelope(
        "SMAW",
        min_volts=20, max_volts=30, rec_volts=25,
        min_amps=80, max_amps=140, rec_amps=110,
        min_speed=140, max_speed=180, rec_speed=160,
    )
    assert env["min_heat_input_kj_mm"] == round(60 * 20 * 80 / (1000 * 180), 2)
    assert env["max_heat_input_kj_mm"] == round(60 * 30 * 140 / (1000 * 140), 2)
    assert env["nominal_heat_input_kj_mm"] == round(60 * 25 * 110 / (1000 * 160), 2)
    assert env["min_heat_input_kj_mm"] <= env["nominal_heat_input_kj_mm"] <= env["max_heat_input_kj_mm"]


def test_as_kaynak_manufacturer_present_everywhere():
    """AS Kaynak üreticisi hem marka listesinde hem tüm filler'larda olmalı."""
    catalog = client.get("/api/materials/catalog").json()
    assert "AS Kaynak" in catalog["brands"]
    for f in FILLER_METALS:
        assert "AS Kaynak" in (f.get("commercial_brands") or {}), f["classification"]
        assert "AS Kaynak" in (f.get("detailed_brands") or {}), f["classification"]


def test_materials_endpoints():
    """Isı girdisi tablosu ve consumable denetim uçları çalışmalı."""
    t = client.get("/api/materials/heat-input-table")
    assert t.status_code == 200
    assert t.json()["row_count"] > 0

    a = client.get("/api/materials/consumables-audit")
    assert a.status_code == 200
    assert a.json()["is_consistent"] is True


def test_generate_passes_marks_heat_input_as_essential_variable():
    """Paso üretiminde ısı girdisi essential variable olarak işaretlenmeli ve aralık tutarlı olmalı."""
    r = client.post("/api/pwps/generate-passes", json={
        "standard": "API 1104",
        "product_form": "pipe",
        "welding_process": "SMAW",
        "category": "Category I",
        "wall_thickness_mm": 8.18,
        "base_metal_1": "X52",
        "consumable_strategy": "pipeline_cellulosic",
        "selected_brand": "AS Kaynak",
        "position": "5G",
        "progression": "vertical_down",
    })
    assert r.status_code == 200
    passes = r.json()["passes"]
    assert passes
    for p in passes:
        assert p["heat_input_essential_variable"] is True
        assert p["heat_input_essential_pct"] == 20.0
        assert p["min_heat_input_kj_mm"] <= p["heat_input_kj_mm"] <= p["max_heat_input_kj_mm"]
