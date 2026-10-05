"""WPQ (Kaynakçı Performans Kalifikasyonu) testleri — ASME QW-300 / API 1104 Kısım 6."""

from fastapi.testclient import TestClient
from backend.main import app
from backend.engines.wpq_engine import evaluate_wpq, wpq_is_valid_for

client = TestClient(app)


def test_asme_6g_qualifies_all_positions():
    r = evaluate_wpq("ASME Section IX", "6G", 10.0, 219.1)
    assert "ALL" in r["qualified_positions"]
    assert r["qualified_thickness_max_mm"] == 20.0
    # QW-452.3: OD >= 73 mm -> tüm çaplar kalifiye (min. 73 mm)
    assert r["qualified_diameter_min_mm"] is None
    assert r["qualified_thickness_min_mm"] == 3.0


def test_qw452_diameter_thresholds():
    small = evaluate_wpq("ASME Section IX", "6G", 10.0, 20.0)
    assert small["qualified_diameter_min_mm"] == 20.0
    assert small["qualified_diameter_max_mm"] == 20.0

    mid = evaluate_wpq("ASME Section IX", "6G", 10.0, 50.0)
    assert mid["qualified_diameter_min_mm"] == 25.0
    assert mid["qualified_diameter_max_mm"] is None


def test_thickness_unlimited_for_thick_multi_layer():
    r = evaluate_wpq("ASME Section IX", "6G", 25.0, 219.1)
    assert r["qualified_thickness_max_mm"] is None
    r3 = evaluate_wpq("ASME Section IX", "6G", 15.0, 219.1, deposit_layers=3)
    assert r3["qualified_thickness_max_mm"] is None


def test_api_5g_qualifies_limited_positions():
    r = evaluate_wpq("API 1104", "5G", 8.18, 219.1)
    assert r["qualified_positions"] == ["1G", "2G", "5G"]
    assert "6G" not in r["qualified_positions"]


def test_large_od_qualifies_all_diameters():
    r = evaluate_wpq("ASME Section IX", "6G", 12.0, 610.0)
    assert r["qualified_diameter_min_mm"] is None
    assert r["qualified_diameter_max_mm"] is None


def test_wpq_is_valid_for_check():
    wpq = evaluate_wpq("ASME Section IX", "6G", 10.0, 219.1)
    wpq["welding_process"] = "SMAW"
    ok = wpq_is_valid_for(wpq, "2G", 9.0, 200.0, "SMAW")
    assert ok["is_valid"] is True
    bad = wpq_is_valid_for(wpq, "2G", 50.0, 200.0, "SMAW")
    assert bad["is_valid"] is False


def test_wpq_endpoints():
    ev = client.post("/api/wpq/evaluate", json={
        "standard": "API 1104", "position": "5G", "coupon_thickness_mm": 8.18, "coupon_od_mm": 219.1,
    })
    assert ev.status_code == 200
    assert ev.json()["qualified_positions"] == ["1G", "2G", "5G"]

    sv = client.post("/api/wpq/save", json={
        "standard": "API 1104", "welder_id": "W-TEST-01", "welder_name": "Test Welder",
        "position": "5G", "coupon_thickness_mm": 8.18, "coupon_od_mm": 219.1, "welding_process": "SMAW",
    })
    assert sv.status_code == 200 and sv.json()["success"] is True

    lst = client.get("/api/wpq/list")
    assert lst.status_code == 200
    assert any(w["welder_id"] == "W-TEST-01" for w in lst.json())
