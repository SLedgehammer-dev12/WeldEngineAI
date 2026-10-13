import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.engines.asme_engine import get_asme_test_specimens_and_range
from backend.engines.api1104_engine import get_api1104_test_specimens

client = TestClient(app)

def test_evaluate_charpy_full_size_pass():
    response = client.post("/api/pqr/evaluate-test", json={
        "test_type": "charpy",
        "measured_val": 35.0,
        "specimen_thickness_mm": 15.0
    })
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "PASS"
    assert data["threshold"] == 27.0
    assert "Tokluk şartı sağlandı" in data["evaluation_note"]

def test_evaluate_charpy_full_size_fail():
    response = client.post("/api/pqr/evaluate-test", json={
        "test_type": "charpy",
        "measured_val": 22.0,
        "specimen_thickness_mm": 14.0
    })
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "FAIL"
    assert data["threshold"] == 27.0
    assert "altındadır! RED" in data["evaluation_note"]

def test_evaluate_charpy_subsize_scaled():
    # 7 mm thickness -> 1/2 subsize -> 67% factor -> 27.0 * 0.67 = 18.1 J threshold
    # A measured value of 20.0 J would fail full-size (27 J) but passes 1/2 sub-size (18.1 J)
    response = client.post("/api/pqr/evaluate-test", json={
        "test_type": "charpy",
        "measured_val": 20.0,
        "specimen_thickness_mm": 7.0
    })
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "PASS"
    assert data["threshold"] == 18.1
    assert "ASTM A370 Tablo 9" in data["evaluation_note"]
    assert "1/2 Alt Boy" in data["evaluation_note"]

def test_asme_charpy_specimen_count_and_notes():
    res = get_asme_test_specimens_and_range(
        coupon_thickness_t_mm=10.0,
        impact_testing_required=True
    )
    assert res["specimens"].get("charpy_impact") == 6
    assert res["impact_details"] is not None
    assert res["impact_details"]["total_specimens"] == 6
    assert res["impact_details"]["weld_metal_specimens"] == 3
    assert res["impact_details"]["haz_specimens"] == 3
    # Check that normative rule note mentions QW-170 / QW-463.1(f)
    notes_str = " ".join(res["notes"])
    assert "QW-170" in notes_str
    assert "QW-463.1(f)" in notes_str
    assert "QW-403.6" in notes_str

def test_api1104_category2_charpy_specimen_count_and_quadrants():
    res = get_api1104_test_specimens(
        od_mm=323.9,
        wall_thickness_mm=10.0,
        is_category_2=True
    )
    assert res["specimens"].get("charpy_cvn") == 18
    assert res["category_2_cvn_details"] is not None
    assert res["category_2_cvn_details"]["total_specimens"] == 18
    assert res["category_2_cvn_details"]["total_sets"] == 6
    notes_str = " ".join(res["notes"])
    assert "Category II" in notes_str
    assert "12:00" in notes_str
    assert "03:00" in notes_str
    assert "06:00" in notes_str
    assert "18 adet" in notes_str
