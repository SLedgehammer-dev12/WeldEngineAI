"""EN 1011-2 termal paket entegrasyonu testleri.

- t8/5 referans değerleri (EN 1011-2 Ek C / Rykalin).
- get_complete_thermal_package -> en1011_2 bölümü (varsayılan kimya, MTC override, d2/d3).
- generate-passes ve /thermal-recommendations uçları en1011_2 döndürür.
"""

from fastapi.testclient import TestClient
from backend.main import app
from backend.engines.thermal_engine import calculate_t8_5, get_complete_thermal_package

client = TestClient(app)


def _base_pkg(**extra):
    kwargs = dict(
        standard="API 1104",
        base_metal="X52",
        wall_thickness_mm=10.0,
        ambient_temp_c=20.0,
        is_cellulosic=True,
        category="Category I",
        heat_input_kj_mm=1.0,
    )
    kwargs.update(extra)
    return get_complete_thermal_package(**kwargs)


def test_t8_5_reference_values():
    r = calculate_t8_5(1.0, 10.0, 20.0)
    assert r["t8_5_2d_seconds"] == 11.36
    assert r["t8_5_3d_seconds"] == 5.29
    assert r["mode"] == "2D"
    r3d = calculate_t8_5(1.0, 20.0, 20.0)
    assert r3d["mode"] == "3D"


def test_q_dependent_transition_thickness():
    # Geçiş kalınlığı ısı girdisine bağlıdır: d_t ≈ 14.67·sqrt(Q) (T0=20 °C, F2=F3=1)
    r_low = calculate_t8_5(0.5, 12.0, 20.0)
    assert r_low["mode"] == "3D"
    assert 10.0 <= r_low["transition_thickness_mm"] <= 10.8

    r_high = calculate_t8_5(2.0, 18.0, 20.0)
    assert r_high["mode"] == "2D"
    assert 20.0 <= r_high["transition_thickness_mm"] <= 21.0

    assert calculate_t8_5(1.0, 10.0, 20.0)["mode"] == "2D"


def test_en1011_uses_net_heat_input_and_combined_thickness():
    pkg = get_complete_thermal_package(
        standard="API 1104", base_metal="X52", wall_thickness_mm=10.0,
        ambient_temp_c=20.0, is_cellulosic=False, category="Category I",
        heat_input_kj_mm=1.0, process="SMAW", d2_mm=5.0, d3_mm=2.0,
    )
    en = pkg["en1011_2"]
    assert en["gross_heat_input_kj_mm"] == 1.0
    assert en["heat_input_kj_mm"] == 0.8  # Q_net = k·E (SMAW k=0.80)
    assert en["thermal_efficiency_k"] == 0.8
    assert en["combined_thickness_mm"] == 17.0
    ref = calculate_t8_5(0.8, 17.0, 20.0)
    assert en["t8_5"]["t8_5_seconds"] == ref["t8_5_seconds"]
    assert pkg["governing_preheat_c"] >= pkg["preheat"]["preheat_temp_c"]
    assert pkg["preheat_consistency"]["en1011_preheat_c"] is not None


def test_en1011_without_heat_input_returns_no_t8():
    pkg = get_complete_thermal_package(
        standard="API 1104", base_metal="X52", wall_thickness_mm=10.0,
        ambient_temp_c=20.0, is_cellulosic=False, category="Category I",
    )
    en = pkg["en1011_2"]
    assert en["t8_5"] is None
    assert en["recommended_preheat_c"] is None
    assert en["heat_input_required"] is True
    assert pkg["governing_preheat_c"] == pkg["preheat"]["preheat_temp_c"]
    assert "t8/5" not in pkg["summary_badge"]


def test_package_includes_en1011_with_default_chemistry():
    pkg = _base_pkg()
    en = pkg["en1011_2"]
    assert en["chemistry_source"] == "default"
    assert en["cet"] == 0.2897
    assert en["ce_iiw"] == 0.3923
    assert en["pcm"] == 0.2268
    assert en["combined_thickness_mm"] == 10.0
    assert en["t8_5"]["t8_5_seconds"] > 0
    assert en["recommended_preheat_c"] is not None
    assert "t8/5" in pkg["summary_badge"]


def test_package_mtc_chemistry_override_changes_cet():
    default = _base_pkg()
    mtc = _base_pkg(chemistry={"C": 0.20, "Mn": 1.55})
    assert mtc["en1011_2"]["chemistry_source"] == "mtc"
    assert mtc["en1011_2"]["cet"] > default["en1011_2"]["cet"]
    assert "MTC" in mtc["en1011_2"]["note"]


def test_package_combined_thickness_d2_d3():
    pkg = _base_pkg(d2_mm=5.0, d3_mm=2.0)
    assert pkg["en1011_2"]["combined_thickness_mm"] == 17.0


def test_stainless_package_skips_cet():
    pkg = get_complete_thermal_package(
        standard="ASME Section IX", base_metal="SA-312 TP316L", wall_thickness_mm=10.0
    )
    en = pkg["en1011_2"]
    assert en["is_stainless"] is True
    assert en["cet"] is None
    assert "EN 1011-2 CET uygulanmaz" in en["note"]


def test_generate_passes_returns_en1011_section():
    payload = {
        "standard": "API 1104",
        "product_form": "pipe",
        "application_method": "manual",
        "welding_process": "SMAW",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 10.0,
        "base_metal_1": "X52",
        "joint_type": "Single-V (Tek V)",
        "bevel_angle": 30.0,
        "root_gap_mm": 1.6,
        "root_face_mm": 1.6,
        "category": "Category I",
        "position": "5G",
        "progression": "vertical_down",
    }
    res = client.post("/api/pwps/generate-passes", json=payload)
    assert res.status_code == 200, res.text
    en = res.json()["thermal_recommendations"]["en1011_2"]
    assert en["cet"] is not None
    assert en["t8_5"]["t8_5_seconds"] > 0
    assert en["chemistry"]["Mn"] == 1.40


def test_thermal_recommendations_endpoint_accepts_chemistry():
    res = client.post("/api/pwps/thermal-recommendations", json={
        "standard": "API 1104",
        "base_metal": "X52",
        "wall_thickness_mm": 10.0,
        "heat_input_kj_mm": 1.0,
        "chemistry": {"C": 0.20, "Mn": 1.55},
    })
    assert res.status_code == 200, res.text
    en = res.json()["en1011_2"]
    assert en["chemistry_source"] == "mtc"
    assert en["cet"] > 0.30
