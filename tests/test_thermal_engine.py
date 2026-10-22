import pytest
from backend.engines.thermal_engine import (
    calculate_recommended_preheat,
    evaluate_recommended_interpass,
    evaluate_root_to_hot_pass_time,
    evaluate_pwht_requirement,
    get_complete_thermal_package
)

def test_ambient_temperature_under_16_mandatory():
    # API 1104 §5.4.2.9: Tamb < 16°C -> preheat mandatory
    res = calculate_recommended_preheat(
        base_metal="X52",
        wall_thickness_mm=8.0,
        ambient_temp_c=12.0,
        is_cellulosic=False
    )
    assert res["is_mandatory"] is True
    assert res["preheat_temp_c"] >= 30.0
    assert any("5.4.2.9" in rule for rule in res["rules_applied"])

def test_freezing_cold_weather_preheat_penalty():
    # Cold weather <= 0°C
    res = calculate_recommended_preheat(
        base_metal="X65",
        wall_thickness_mm=14.27,
        ambient_temp_c=-5.0,
        is_cellulosic=True
    )
    assert res["preheat_temp_c"] >= 80.0
    assert res["is_mandatory"] is True
    assert any("Donma" in rule or "0°C" in rule for rule in res["rules_applied"])

def test_thick_wall_cellulosic_root():
    # X70, t = 20.0 mm, cellulosic E6010, 20°C
    res = calculate_recommended_preheat(
        base_metal="X70",
        wall_thickness_mm=20.0,
        ambient_temp_c=20.0,
        is_cellulosic=True
    )
    assert res["preheat_temp_c"] >= 80.0
    assert res["ce_iiw"] >= 0.42

def test_p5b_p5c_mandatory_preheat_not_carbon_screening():
    # P-No 5B/5C (SA-335 P5/P9) karbon çeliği taramasına düşmemeli, zorunlu ön ısıtma dönmeli
    res = calculate_recommended_preheat(base_metal="SA-335 P5", wall_thickness_mm=10.0)
    assert res["is_mandatory"] is True
    assert res["preheat_temp_c"] >= 200.0

    res9 = calculate_recommended_preheat(base_metal="SA-335 P9", wall_thickness_mm=10.0)
    assert res9["is_mandatory"] is True
    assert res9["preheat_temp_c"] >= 200.0
    assert "traceability_note" in res9


def test_pwht_mixed_case_asme_and_pno8():
    # Standart adı küçük harf gelse de ASME dalı çalışmalı
    r = evaluate_pwht_requirement("asme section ix", "SA-106 Gr. B", 40.0)
    assert r["is_required"] is True

    # P-No 8: API gerekçesi değil, UHA-51 gerekçesi dönmeli
    ss = evaluate_pwht_requirement("ASME Section IX", "SA-312 TP316L", 10.0)
    assert ss["is_required"] is False
    assert "UHA-51" in ss["pwht_str"]
    assert "API 1104" not in ss["rationale"]

    # None standart çökmemeli
    nr = evaluate_pwht_requirement(None, "SA-106 Gr. B", 10.0)
    assert nr["is_required"] is False


def test_stainless_steel_no_preheat():
    # Austenitic stainless (P-No 8) -> 20°C taban, no mandatory preheat
    res = calculate_recommended_preheat(
        base_metal="SA-312 TP304",
        wall_thickness_mm=10.0,
        ambient_temp_c=20.0,
        is_cellulosic=False
    )
    assert res["preheat_temp_c"] == 20.0
    assert res["is_mandatory"] is False

def test_interpass_category_2_and_high_grade():
    # Category II / X70 -> 220°C max
    res_cat2 = evaluate_recommended_interpass("X70", category="Category II")
    assert res_cat2["interpass_temp_max_c"] == 220.0

    # Grade B standard -> 250°C
    res_std = evaluate_recommended_interpass("Grade B", category="Category I")
    assert res_std["interpass_temp_max_c"] == 250.0

    # Stainless -> 150°C
    res_ss = evaluate_recommended_interpass("SA-312 TP316", category="Category I")
    assert res_ss["interpass_temp_max_c"] == 150.0

def test_root_to_hot_pass_time():
    # High risk (cellulosic + thick wall + cold weather)
    t_risk = evaluate_root_to_hot_pass_time(
        wall_thickness_mm=14.27,
        ambient_temp_c=5.0,
        base_metal="X65",
        is_cellulosic=True
    )
    assert t_risk["minutes"] == 5
    assert "3-5" in t_risk["time_str"]

    # Mild conditions
    t_mild = evaluate_root_to_hot_pass_time(
        wall_thickness_mm=7.0,
        ambient_temp_c=22.0,
        base_metal="X52",
        is_cellulosic=True
    )
    assert t_mild["minutes"] == 10

def test_pwht_asme_ucs56_thickness_threshold():
    # ASME P-No 1 steel with t = 40.0 mm (> 38.1 mm) -> PWHT Mandatory
    pwht_thick = evaluate_pwht_requirement(
        standard="ASME Section IX",
        base_metal="SA-106 Gr. B",
        wall_thickness_mm=40.0
    )
    assert pwht_thick["is_required"] is True
    assert "Zorunlu" in pwht_thick["pwht_str"]

    # ASME P-No 1 steel with t = 10.0 mm -> As-Welded
    pwht_thin = evaluate_pwht_requirement(
        standard="ASME Section IX",
        base_metal="SA-106 Gr. B",
        wall_thickness_mm=10.0
    )
    assert pwht_thin["is_required"] is False
    assert "Yok" in pwht_thin["pwht_str"]

def test_complete_thermal_package():
    pkg = get_complete_thermal_package(
        standard="API 1104",
        base_metal="X65",
        wall_thickness_mm=12.7,
        ambient_temp_c=10.0,
        is_cellulosic=True,
        category="Category II"
    )
    assert "preheat" in pkg
    assert "interpass" in pkg
    assert "time_between_passes" in pkg
    assert "pwht" in pkg
    assert pkg["interpass"]["interpass_temp_max_c"] == 220.0
    assert pkg["preheat"]["preheat_temp_c"] >= 80.0


def test_preheat_upper_cap_is_not_discarded():
    """CR-THERMO-3.6: üst sınır uygulandıktan sonra tekrar base_tp'den hesaplanmamalı."""
    r = calculate_recommended_preheat(
        base_metal="X52",
        wall_thickness_mm=10.0,
        dissimilar_metal="SA-335 P9",
        dissimilar_wall_thickness_mm=30.0,
    )
    assert r["preheat_exceeded"] is True
    assert r["dissimilar_metal_preheat_c"] == 220.0
    assert r["preheat_temp_c"] == r["preheat_max_c"] == 200.0


def test_dissimilar_metal_preheat_actually_applied():
    """Farklı malzeme için daha yüksek ön ısıtma nihai değere yansımalı ve doğrudan hesapla aynı olmalı."""
    r = calculate_recommended_preheat(
        base_metal="X52", wall_thickness_mm=10.0,
        dissimilar_metal="X70", dissimilar_wall_thickness_mm=12.0,
    )
    direct = calculate_recommended_preheat("X70", 12.0)
    assert r["dissimilar_metal_preheat_c"] == direct["preheat_temp_c"]
    assert r["preheat_temp_c"] >= r["dissimilar_metal_preheat_c"]


def test_dissimilar_applied_on_crmo_early_return():
    """P-No 4 erken dönüşü de farklı malzeme (P9) ön ısıtmasını uygulamalı."""
    r = calculate_recommended_preheat(
        base_metal="SA-335 P11", wall_thickness_mm=10.0,
        dissimilar_metal="SA-335 P9", dissimilar_wall_thickness_mm=30.0,
    )
    assert r["dissimilar_metal_preheat_c"] == 220.0
    assert r["preheat_temp_c"] >= 220.0
    assert r["preheat_exceeded"] is True
