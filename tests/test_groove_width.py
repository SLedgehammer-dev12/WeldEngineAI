"""_groove_width_at_height ağız genişliği fonksiyonu kapsam testleri."""

import math

from backend.routes.pwps import _groove_width_at_height


def test_square_is_gap_only():
    assert _groove_width_at_height(10, "Square (Kare)", 30, 2.0) == 2.0


def test_single_v_two_sided():
    w = _groove_width_at_height(10, "Single-V (Tek V)", 30, 1.6)
    assert abs(w - (2 * 10 * math.tan(math.radians(30)) + 1.6)) < 1e-6


def test_single_bevel_one_sided():
    w = _groove_width_at_height(10, "Single-Bevel (Tek Yarık)", 30, 1.6)
    assert abs(w - (1 * 10 * math.tan(math.radians(30)) + 1.6)) < 1e-6


def test_single_bevel_narrower_than_single_v():
    a = _groove_width_at_height(10, "Single-Bevel", 30, 1.6)
    b = _groove_width_at_height(10, "Single-V", 30, 1.6)
    assert a < b


def test_u_groove_almost_parallel_capped():
    assert _groove_width_at_height(10, "Single-U (Tek U)", 30, 1.6) == 1.6 + 3.0


def test_j_groove_capped():
    assert _groove_width_at_height(5, "Single-J (Tek J)", 30, 1.6) == 1.6 + 3.0


def test_compound_v_two_sided_like_v():
    a = _groove_width_at_height(8, "Compound-V (Bileşik V)", 30, 1.6)
    b = _groove_width_at_height(8, "Single-V", 30, 1.6)
    assert a == b


def test_double_bevel_two_sided():
    w = _groove_width_at_height(10, "Double-Bevel (Çift Yarık)", 30, 1.6)
    assert abs(w - (2 * 10 * math.tan(math.radians(30)) + 1.6)) < 1e-6


def test_zero_and_negative_height_return_gap():
    for jt in ("Single-V", "Single-Bevel", "Square", "Single-U"):
        assert _groove_width_at_height(0, jt, 30, 2.0) == 2.0
        assert _groove_width_at_height(-5, jt, 30, 2.0) == 2.0


def test_bevel_angle_floor_keeps_positive_slope():
    assert _groove_width_at_height(10, "Single-V", 0.0, 0.0) > 0
