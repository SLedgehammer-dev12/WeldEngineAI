import pytest
from backend.engines.api1104_engine import get_api1104_test_specimens

def test_small_diameter_under_2_375():
    # OD = 2" (60.3 mm nominal), Grade B (SMYS <= X42), t = 4 mm
    res = get_api1104_test_specimens(od_mm=50.0, wall_thickness_mm=4.0, smys_ksi=35.5)
    specs = res["specimens"]
    assert specs["tensile"] == 0
    assert specs["nick_break"] == 2
    assert specs["root_bend"] == 2
    assert specs["face_bend"] == 0
    assert specs["side_bend"] == 0
    assert res["total_destructive_count"] == 4

def test_small_diameter_higher_strength():
    # OD < 2.375" but X52 (SMYS > X42) -> requires min 1 tensile
    res = get_api1104_test_specimens(od_mm=50.0, wall_thickness_mm=4.0, smys_ksi=52.2)
    assert res["specimens"]["tensile"] == 1
    assert res["specimens"]["nick_break"] == 2
    assert res["specimens"]["root_bend"] == 2
    assert res["total_destructive_count"] == 5

def test_intermediate_diameter_2_375_to_4_500():
    # 3" pipe (OD = 88.9 mm), Grade B, t = 5.5 mm
    # Should be 4 specimens (0 tensile, 2 NB, 2 root bend) - NOT 8!
    res = get_api1104_test_specimens(od_mm=88.9, wall_thickness_mm=5.5, smys_ksi=35.5)
    specs = res["specimens"]
    assert specs["tensile"] == 0
    assert specs["nick_break"] == 2
    assert specs["root_bend"] == 2
    assert specs["face_bend"] == 0
    assert res["total_destructive_count"] == 4

def test_medium_diameter_4_500_to_12_750():
    # 8" pipe (OD = 219.1 mm), X52, t = 8.2 mm
    # Should be 8 specimens (2 tensile, 2 NB, 2 root bend, 2 face bend)
    res = get_api1104_test_specimens(od_mm=219.1, wall_thickness_mm=8.2, smys_ksi=52.2)
    specs = res["specimens"]
    assert specs["tensile"] == 2
    assert specs["nick_break"] == 2
    assert specs["root_bend"] == 2
    assert specs["face_bend"] == 2
    assert specs["side_bend"] == 0
    assert res["total_destructive_count"] == 8

def test_large_diameter_over_12_750():
    # 24" pipe (OD = 610 mm), X65, t = 12.0 mm
    # Should be 16 specimens (4 tensile, 4 NB, 4 root bend, 4 face bend)
    res = get_api1104_test_specimens(od_mm=610.0, wall_thickness_mm=12.0, smys_ksi=65.3)
    specs = res["specimens"]
    assert specs["tensile"] == 4
    assert specs["nick_break"] == 4
    assert specs["root_bend"] == 4
    assert specs["face_bend"] == 4
    assert res["total_destructive_count"] == 16

def test_thick_wall_side_bend_conversion():
    # 12" pipe (OD = 323.9 mm), t = 18.0 mm (> 12.7 mm)
    # Root & face bends must convert to side bends (4 side bends)
    res = get_api1104_test_specimens(od_mm=323.9, wall_thickness_mm=18.0, smys_ksi=52.0)
    specs = res["specimens"]
    assert specs["root_bend"] == 0
    assert specs["face_bend"] == 0
    assert specs["side_bend"] == 4
    assert specs["tensile"] == 2
    assert specs["nick_break"] == 2
    assert res["total_destructive_count"] == 8

def test_rt_ut_nick_break_substitution():
    # If RT or UT per Section 9 is used, nick break can be omitted
    res = get_api1104_test_specimens(od_mm=219.1, wall_thickness_mm=8.0, rt_ut_substitution=True)
    assert res["specimens"]["nick_break"] == 0

def test_mechanized_table_22():
    # Mechanized welding uses Table 22 (no nick break)
    res = get_api1104_test_specimens(od_mm=219.1, wall_thickness_mm=8.0, application_method="mechanized")
    specs = res["specimens"]
    assert specs["nick_break"] == 0
    assert specs["tensile"] == 2
    assert specs["root_bend"] == 2
    assert specs["face_bend"] == 2
    assert res["total_destructive_count"] == 6

def test_api1104_category_2_cvn_specimens():
    # 24" pipe, X65, t = 14.0 mm, Category II -> 16 Table 3 specimens + 18 CVN specimens = 34 total
    res = get_api1104_test_specimens(od_mm=610.0, wall_thickness_mm=14.0, smys_ksi=65.3, is_category_2=True)
    specs = res["specimens"]
    assert specs["charpy_cvn"] == 18
    assert res["total_destructive_count"] == 16 + 18
    
    # Check Category II details
    cat2 = res["category_2_cvn_details"]
    assert cat2 is not None
    assert cat2["total_specimens"] == 18
    assert cat2["total_sets"] == 6
    assert len(cat2["quadrants"]) == 3
    assert cat2["energy_factor_pct"] == 100
    assert "Full-size" in cat2["subsize_name"]
    
    # Check that layout coordinates contain 12:00, 3:00, and 6:00 WM and HAZ sets
    cvn_locs = [loc for loc in res["layout_coordinates"] if "cvn" in loc["id"].lower()]
    assert len(cvn_locs) == 6
    clocks = [loc["clock"] for loc in cvn_locs]
    assert "12:00" in clocks
    assert "03:00" in clocks
    assert "06:00" in clocks

def test_api1104_category_2_cvn_subsize():
    # 8" pipe, X52, t = 7.1 mm -> should select 1/2 Sub-size (10x5 mm)
    res = get_api1104_test_specimens(od_mm=219.1, wall_thickness_mm=7.1, smys_ksi=52.2, is_category_2=True)
    cat2 = res["category_2_cvn_details"]
    assert cat2["energy_factor_pct"] == 67
    assert "1/2 Alt Boy" in cat2["subsize_name"]

def test_x42_small_diameter_no_tensile():
    """Table 3 Footnote a: Materials with SMYS greater than X42 require tensile. X42 (42.1 ksi) is not > X42, so 0 tensile."""
    res = get_api1104_test_specimens(od_mm=50.0, wall_thickness_mm=4.0, smys_ksi=42.1)
    specs = res["specimens"]
    assert specs["tensile"] == 0
    assert specs["nick_break"] == 2
    assert specs["root_bend"] == 2
    assert res["total_destructive_count"] == 4

def test_api1104_annex_a_ctod_cvn():
    """Annex A Clause A.3.2: 6 CTOD (3 WM + 3 HAZ) + 6 CVN (3 WM + 3 HAZ) added to Section 5 base."""
    res = get_api1104_test_specimens(od_mm=219.1, wall_thickness_mm=8.2, smys_ksi=52.2, standard_route="annex_a")
    specs = res["specimens"]
    # Section 5 base: 2 tensile + 2 nick-break + 2 root bend + 2 face bend = 8
    assert specs["tensile"] == 2
    assert specs["nick_break"] == 2
    assert specs["root_bend"] == 2
    assert specs["face_bend"] == 2
    # Annex A additions
    assert specs["ctod"] == 6
    assert specs["charpy_cvn"] == 6
    assert res["total_destructive_count"] == 8 + 6 + 6  # 20 specimens
    
    # Check layout coordinates contain 6 CTOD (3 WM + 3 HAZ) and 2 CVN sets
    ctod_locs = [loc for loc in res["layout_coordinates"] if "ctod" in loc["id"].lower()]
    assert len(ctod_locs) == 6
    wm_ctods = [loc for loc in ctod_locs if "wm" in loc["type"].lower()]
    haz_ctods = [loc for loc in ctod_locs if "haz" in loc["type"].lower()]
    assert len(wm_ctods) == 3
    assert len(haz_ctods) == 3
    cvn_locs = [loc for loc in res["layout_coordinates"] if "cvn" in loc["id"].lower()]
    assert len(cvn_locs) == 2
    # Verify explanatory note present
    assert any("CTOD numuneleri 3 ana kadrana" in n for n in res["notes"])


def test_clock_position_formatting():
    """Verify that _format_clock_pos avoids 'HH:60' minute overflows and handles boundaries."""
    from backend.engines.api1104_engine import _format_clock_pos, generate_api1104_specimen_locations
    assert _format_clock_pos(0.0) == "12:00"
    assert _format_clock_pos(30.0) == "01:00"
    assert _format_clock_pos(90.0) == "03:00"
    assert _format_clock_pos(180.0) == "06:00"
    assert _format_clock_pos(270.0) == "09:00"
    assert _format_clock_pos(29.9) == "01:00"   # Not "12:60"
    assert _format_clock_pos(89.9) == "03:00"   # Not "02:60"
    assert _format_clock_pos(359.9) == "12:00"  # Not "11:60"

    locs = generate_api1104_specimen_locations(
        od_mm=219.1, is_thick=False, tensile_count=2, nick_break_count=2, bend_count=4, is_category_2=False
    )
    for loc in locs:
        clock = loc["clock"]
        h_str, m_str = clock.split(":")
        h, m = int(h_str), int(m_str)
        assert 1 <= h <= 12, f"Hour {h} out of bounds in {clock}"
        assert 0 <= m < 60, f"Minute {m} out of bounds in {clock}"


def test_footnote_a_smys_threshold():
    """Verify Table 3 footnote a cites 42.1 ksi SMYS."""
    res = get_api1104_test_specimens(od_mm=50.0, wall_thickness_mm=4.0, smys_ksi=52.2)
    assert any("42.1 ksi" in fn["text"] for fn in res["footnote_legend"].values())


def test_table3_medium_od_manual_thin_quantities():
    """API 1104 Table 3: OD 219.1 mm, t=8.18 (thin), manuel → 2T+2NB+2RB+2FB = 8."""
    from backend.engines.api1104_engine import get_api1104_test_specimens
    r = get_api1104_test_specimens(219.1, 8.18, smys_ksi=52.0, application_method="manual")
    sp = r["specimens"]
    assert sp["tensile"] == 2
    assert sp["nick_break"] == 2
    assert sp["root_bend"] == 2
    assert sp["face_bend"] == 2
    assert sp["side_bend"] == 0
    assert r["total_destructive_count"] == 8
