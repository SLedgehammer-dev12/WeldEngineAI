"""ASME Section IX QW-290 temper bead değerlendirme testleri.

Not: QW-290 sayısal katman/yerleşim geometrisi vermez; ısı girdisi oranı,
minimum temper paso sayısı ve interpass kontrolü değerlendirilir. Fill paso
oranı uyarı düzeyindedir (advisory).
"""

from backend.engines.thermal_engine import evaluate_temper_bead_qw290


def test_qw290_fill_ratio_warning_is_emitted():
    r = evaluate_temper_bead_qw290(
        base_metal="SA-516 Gr. 70", wall_thickness_mm=20.0, welding_process="SMAW",
        temper_bead_passes=1, temper_bead_applied=True,
        temper_bead_heat_input_kj_mm=2.0, root_pass_heat_input_kj_mm=2.0,
        fill_pass_heat_input_kj_mm=1.0,
    )
    assert r["is_compliant"] is True  # advisory
    assert any(w.get("parameter") == "Temper Bead vs Fill Pass Heat Input Ratio" for w in r["warnings"])


def test_qw290_min_passes_for_thick_wall():
    r = evaluate_temper_bead_qw290(
        base_metal="SA-516 Gr. 70", wall_thickness_mm=60.0,
        temper_bead_passes=1, temper_bead_applied=True,
    )
    assert r["min_temper_passes_required"] == 2
    assert r["is_compliant"] is False


def test_qw290_root_ratio_violation():
    r = evaluate_temper_bead_qw290(
        base_metal="SA-516 Gr. 70", wall_thickness_mm=20.0,
        temper_bead_passes=1, temper_bead_applied=True,
        temper_bead_heat_input_kj_mm=1.0, root_pass_heat_input_kj_mm=2.0,
    )
    assert r["is_compliant"] is False


def test_qw290_not_applied_skips_checks():
    r = evaluate_temper_bead_qw290(base_metal="X52", wall_thickness_mm=8.0)
    assert r["is_compliant"] is True
    assert r["min_temper_passes_required"] == 0


def test_qw290_ratio_tolerance_by_pno():
    # P-No 1: ±%20 → 1.15 uygun
    ok = evaluate_temper_bead_qw290(
        base_metal="SA-516 Gr. 70", wall_thickness_mm=20.0,
        temper_bead_passes=1, temper_bead_applied=True,
        temper_bead_heat_input_kj_mm=1.15, root_pass_heat_input_kj_mm=1.0,
    )
    assert ok["is_compliant"] is True
    # P-No 5A: ±%10 → 1.15 ihlal
    bad = evaluate_temper_bead_qw290(
        base_metal="SA-335 P22", wall_thickness_mm=20.0,
        temper_bead_passes=1, temper_bead_applied=True,
        temper_bead_heat_input_kj_mm=1.15, root_pass_heat_input_kj_mm=1.0,
    )
    assert bad["is_compliant"] is False
