"""NDT kabul kriteri motoru testleri (API 1104 Kısım 9 / ASME VIII App.12)."""

import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.engines.ndt_engine import evaluate_ndt, evaluate_ndt_batch

client = TestClient(app)


def test_crack_and_fusion_always_fail():
    for dt in ["crack", "incomplete_fusion", "surface_break"]:
        r = evaluate_ndt(dt, length_mm=0.5, thickness_mm=8.18)
        assert r["status"] == "FAIL", dt


def test_burn_through_api_threshold():
    # API 1104 §9.3.7.2: tek delinme > 6.4 mm (1/4 in.) ise kusur
    assert evaluate_ndt("burn_through", length_mm=3.0, thickness_mm=8.18)["status"] == "PASS"
    assert evaluate_ndt("burn_through", length_mm=8.0, thickness_mm=8.18)["status"] == "FAIL"
    # ASME: delinme reddedilir
    assert evaluate_ndt("burn_through", length_mm=3.0, thickness_mm=8.18, standard="ASME Section IX")["status"] == "FAIL"


def test_porosity_and_slag_limits():
    assert evaluate_ndt("porosity", length_mm=2.0)["status"] == "PASS"
    assert evaluate_ndt("porosity", length_mm=5.0)["status"] == "FAIL"
    assert evaluate_ndt("slag", length_mm=10.0, depth_mm=0.5)["status"] == "PASS"
    assert evaluate_ndt("slag", length_mm=15.0, depth_mm=0.5)["status"] == "FAIL"


def test_incomplete_penetration_limited_by_thickness():
    assert evaluate_ndt("incomplete_penetration", length_mm=5.0, thickness_mm=8.18)["status"] == "PASS"
    assert evaluate_ndt("incomplete_penetration", length_mm=20.0, thickness_mm=8.18)["status"] == "FAIL"


def test_undercut_limit():
    assert evaluate_ndt("undercut", depth_mm=0.5, thickness_mm=8.18)["status"] == "PASS"
    assert evaluate_ndt("undercut", depth_mm=2.0, thickness_mm=8.18)["status"] == "FAIL"


@pytest.mark.parametrize(
    "depth_mm,length_mm,thickness_mm,weld_length_mm,expected",
    [
        # Tier 3: depth <= min(0.4, 0.06*t=0.4908) -> PASS regardless of length
        (0.35, 250.0, 8.18, 300.0, "PASS"),
        # Tier 2: 0.4 < depth <= 0.8 -> PASS if length <= min(50, weld_length/6)
        (0.7, 40.0, 8.18, 300.0, "PASS"),
        # Tier 2: length > 50 mm in 300 mm -> FAIL
        (0.7, 200.0, 8.18, 300.0, "FAIL"),
        # Tier 2: short weld (180 mm -> 180/6 = 30 mm limit), length 40 mm -> FAIL
        (0.7, 40.0, 8.18, 180.0, "FAIL"),
        # Tier 1: depth > min(0.8, 0.125*t) -> FAIL regardless of length
        (0.9, 5.0, 8.18, 300.0, "FAIL"),
        # Thin pipe: t=4.0 mm -> depth_max = 0.5 mm, depth_mid = 0.24 mm; 0.30 mm is Tier 2
        (0.30, 60.0, 4.0, 300.0, "FAIL"),
    ],
)
def test_undercut_table8_tiered_oracle(depth_mm, length_mm, thickness_mm, weld_length_mm, expected):
    r = evaluate_ndt(
        "undercut",
        length_mm=length_mm,
        depth_mm=depth_mm,
        thickness_mm=thickness_mm,
        method="VT",
        weld_length_mm=weld_length_mm,
    )
    assert r["status"] == expected


def test_batch_and_endpoint():
    batch = evaluate_ndt_batch([
        {"defect_type": "porosity", "length_mm": 2.0},
        {"defect_type": "crack", "length_mm": 1.0},
    ])
    assert batch["fail_count"] == 1
    assert batch["is_compliant"] is False

    r = client.post("/api/ndt/evaluate", json={
        "method": "RT", "standard": "API 1104", "thickness_mm": 8.18,
        "defects": [{"defect_type": "porosity", "length_mm": 2.0}],
    })
    assert r.status_code == 200
    assert r.json()["is_compliant"] is True

    r2 = client.post("/api/ndt/evaluate", json={"defect_type": "crack", "length_mm": 2.0})
    assert r2.status_code == 200
    assert r2.json()["status"] == "FAIL"
