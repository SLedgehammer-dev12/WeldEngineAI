"""API 1104:2021 Addendum 1 (Eylül 2026) uyumluluk testleri."""

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.database.seed_data import FILLER_METALS, get_filler_safety_meta
from backend.engines.api1104_engine import (
    calculate_repair_ndt_min_length_mm,
    get_api1104_test_specimens,
)
from backend.engines.consumable_engine import compute_heat_input_envelope


@pytest.mark.parametrize("classification", ["E70C-3M", "E70C-6M", "E80C-Ni1", "E80C-Ni2"])
def test_addendum1_table21_metal_cored_wires_catalog_and_envelope(classification):
    match = [f for f in FILLER_METALS if f.get("classification") == classification]
    assert len(match) == 1
    filler = match[0]
    assert filler["process"] == "GMAW"
    assert filler["api_group"] == 5
    sz = filler["sizes"][0]
    env = compute_heat_input_envelope(
        process=filler["process"],
        min_volts=sz["min_volts"],
        max_volts=sz["max_volts"],
        rec_volts=sz["rec_volts"],
        min_amps=sz["min_amps"],
        max_amps=sz["max_amps"],
        rec_amps=sz["rec_amps"],
        min_speed=sz["rec_speed"] * 0.85,
        max_speed=sz["rec_speed"] * 1.15,
        rec_speed=sz["rec_speed"],
    )
    assert env["min_heat_input_kj_mm"] <= env["nominal_heat_input_kj_mm"] <= env["max_heat_input_kj_mm"]


def test_e80c_ni2_safety_meta_reflects_nickel():
    meta = get_filler_safety_meta("E80C-Ni2")
    assert meta["nickel_pct"] is not None and meta["nickel_pct"] > 2.0


@pytest.mark.parametrize(
    "repair_len,expected_ndt_len,clamped",
    [
        (80.0, 180.0, False),
        (50.0, 150.0, False),
        (30.0, 150.0, True),  # §10.2.6.2 min 50 mm + 2*50 mm = 150 mm
    ],
)
def test_section_10_6_repair_ndt_min_length_oracle(repair_len, expected_ndt_len, clamped):
    res = calculate_repair_ndt_min_length_mm(repair_len)
    assert res["min_ndt_length_mm"] == expected_ndt_len
    assert res["clamped_to_min_repair"] is clamped


def test_section_10_3_6_4_3_macrosection_rule_referenced():
    plan = get_api1104_test_specimens(
        od_mm=219.1,
        wall_thickness_mm=10.0,
        application_method="manual",
        is_repair=True,
    )
    joined = "\n".join(plan["notes"])
    assert "9.6.2.1" in joined
    assert "10.6" in joined


def test_health_and_catalog_expose_addendum1_and_iso15614():
    c = TestClient(app)
    r = c.get("/health")
    assert r.status_code == 200
    stds = r.json()["standards"]
    assert any("Addendum 1" in s for s in stds)
    assert any("15614" in s for s in stds)

    cat = c.get("/api/materials/catalog").json()
    assert "EN ISO 15614-1" in cat["standards"]
