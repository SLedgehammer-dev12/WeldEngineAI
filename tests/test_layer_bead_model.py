"""Kaynak katmanı / çoklu paso (split-pass) modeli testleri.

Kurallar:
- Her paso bir katmandır (layer_index).
- Bir katmanın ağız genişliği W tek paso sınırını (5×elektrot çapı, ≤16 mm)
  aşarsa yan yana N paso: N = clamp(1..4, ceil(W / w_max)).
- Kök/sıcak/temper pasolar tek bead kalır.
- Yalnızca alın (V/bevel) ağızlarında; köşe (hot-tap) ve tamir hariç.

Standart dayanak: ASME QW-410.9, QW-409; API 1104 Tablo 1.
"""

from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def _gen(**kw):
    body = {
        "standard": "API 1104",
        "product_form": "pipe",
        "welding_process": "SMAW",
        "category": "Category I",
        "base_metal_1": "X65",
        "selected_brand": "AS Kaynak",
        "position": "5G",
        "bevel_angle": 30.0,
    }
    body.update(kw)
    r = client.post("/api/pwps/generate-passes", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_layer_index_assigned_and_thin_wall_single_bead():
    d = _gen(wall_thickness_mm=8.0)
    passes = d["passes"]
    assert [p.get("layer_index") for p in passes] == list(range(1, len(passes) + 1))
    assert all((p.get("bead_count") or 1) == 1 for p in passes)


def test_thick_wall_split_pass_positions_are_symmetric():
    d = _gen(wall_thickness_mm=20.0)
    multi = [p for p in d["passes"] if (p.get("bead_count") or 1) > 1]
    assert multi, "20 mm V-groove should trigger split-pass"
    for p in multi:
        n = p["bead_count"]
        pos = p["bead_positions_mm"]
        assert n >= 2 and len(pos) == n
        assert abs(sum(pos)) < 0.05           # simetrik (merkeze göre)
        assert p["bead_span_mm"] > 12.0        # tetik eşiği (3×4mm) aşılmış
    assert any("Split-Pass" in n for n in d["notices"])


def test_bead_width_is_configurable():
    # Varsayılan factor=3 (muhafazakâr) daha çok paso üretir; factor=5 daha az.
    strict = _gen(wall_thickness_mm=20.0)                       # default factor 3
    loose = _gen(wall_thickness_mm=20.0, bead_dia_factor=5.0)   # daha geniş weave izni
    strict_total = sum((p.get("bead_count") or 1) for p in strict["passes"])
    loose_total = sum((p.get("bead_count") or 1) for p in loose["passes"])
    assert strict_total > loose_total

    # Mutlak üst sınır override (cap < factor×dia): daha çok paso.
    capped = _gen(wall_thickness_mm=20.0, max_bead_width_mm=8.0)  # min(8, 3×4)=8
    capped_total = sum((p.get("bead_count") or 1) for p in capped["passes"])
    assert capped_total > strict_total


def test_wide_groove_scales_to_three_beads_and_caps_at_four():
    d = _gen(wall_thickness_mm=30.0)
    counts = [(p.get("bead_count") or 1) for p in d["passes"]]
    assert max(counts) >= 3
    assert max(counts) <= 4                    # proje üst sınırı


def test_root_hot_temper_are_single_bead():
    d = _gen(wall_thickness_mm=30.0)
    for p in d["passes"]:
        if p.get("pass_type") in ("root", "hot", "temper_bead"):
            assert (p.get("bead_count") or 1) == 1


def test_square_joint_has_no_split_pass():
    d = _gen(wall_thickness_mm=20.0, joint_type="Square (Küt Ağız)")
    assert all((p.get("bead_count") or 1) == 1 for p in d["passes"])


def test_hot_tap_has_no_split_pass():
    d = _gen(wall_thickness_mm=20.0, manufacturing_type="hot_tap", category="Annex B",
             hot_tap_fitting="split_tee", hot_tap_view="branch", fitting_thickness_mm=12.0)
    assert all((p.get("bead_count") or 1) == 1 for p in d["passes"])


def test_split_bead_boundary_is_deterministic_positions():
    """bead_positions_mm merkezleri eşit aralıklı ve span ile tutarlı olmalı."""
    d = _gen(wall_thickness_mm=30.0)
    multi = [p for p in d["passes"] if (p.get("bead_count") or 1) > 1]
    assert multi
    p = max(multi, key=lambda x: x["bead_count"])
    pos = p["bead_positions_mm"]
    span = p["bead_span_mm"]
    step = span / p["bead_count"]
    gaps = [round(pos[i + 1] - pos[i], 2) for i in range(len(pos) - 1)]
    assert all(abs(g - step) < 0.05 for g in gaps)
    assert abs(pos[0] - (-span / 2 + step / 2)) < 0.05


def test_expand_beads_one_row_per_bead():
    d = _gen(wall_thickness_mm=20.0, expand_beads=True)
    passes = d["passes"]
    assert all(p.get("expanded") is True for p in passes)
    assert [p["pass_number"] for p in passes] == list(range(1, len(passes) + 1))
    by_layer = {}
    for p in passes:
        by_layer.setdefault(p["layer_index"], []).append(p)
    multi = [v for v in by_layer.values() if len(v) > 1]
    assert multi, "expected at least one multi-bead layer"
    for beads in multi:
        assert len({b["bead_index"] for b in beads}) == len(beads)
        assert all(b["bead_count"] == len(beads) for b in beads)
        assert any("B1/" in b["pass_name"] for b in beads)
    assert d["total_passes"] == len(passes)


def test_expand_beads_off_by_default():
    d = _gen(wall_thickness_mm=20.0)
    assert all(p.get("expanded") in (None, False) for p in d["passes"])
    assert any((p.get("bead_count") or 1) > 1 for p in d["passes"])


def test_layer_thickness_target_is_configurable():
    fine = _gen(wall_thickness_mm=20.0, target_layer_thickness_mm=2.0)
    coarse = _gen(wall_thickness_mm=20.0, target_layer_thickness_mm=4.0)
    assert len(fine["passes"]) > len(coarse["passes"])


def test_fill_layer_respects_max_thickness():
    d = _gen(wall_thickness_mm=30.0, max_layer_thickness_mm=2.0)
    for p in d["passes"]:
        if p.get("pass_type") == "fill":
            assert p["layer_thickness_mm"] <= 2.05


def _total_beads(d):
    return sum((p.get("bead_count") or 1) for p in d["passes"])


def test_single_bevel_is_narrower_than_v():
    v = _gen(wall_thickness_mm=40.0, joint_type="Single-V (Tek V)")
    b = _gen(wall_thickness_mm=40.0, joint_type="Single-Bevel")
    assert _total_beads(b) < _total_beads(v)


def test_u_groove_stays_single_bead():
    d = _gen(wall_thickness_mm=40.0, joint_type="Single-U (U-Ağız)")
    assert all((p.get("bead_count") or 1) == 1 for p in d["passes"])


def test_larger_bevel_angle_increases_beads():
    narrow = _gen(wall_thickness_mm=40.0, joint_type="Single-V (Tek V)", bevel_angle=20.0)
    wide = _gen(wall_thickness_mm=40.0, joint_type="Single-V (Tek V)", bevel_angle=37.5)
    assert _total_beads(wide) >= _total_beads(narrow)


def test_hot_tap_fillet_multi_bead_for_wide_leg():
    d = _gen(manufacturing_type="hot_tap", category="Annex B", hot_tap_fitting="split_tee",
             hot_tap_view="fillet", wall_thickness_mm=20.0, fitting_thickness_mm=30.0)
    assert any((p.get("bead_count") or 1) > 1 for p in d["passes"])
    assert any("Köşe/Fillet" in n or "Hot-Tap fillet" in n for n in d["notices"])
    assert all((p.get("bead_count") or 1) == 1 for p in d["passes"] if p.get("pass_type") == "root")


def test_hot_tap_narrow_fillet_single_bead():
    d = _gen(manufacturing_type="hot_tap", category="Annex B", hot_tap_fitting="split_tee",
             hot_tap_view="fillet", wall_thickness_mm=10.0, fitting_thickness_mm=12.0)
    assert all((p.get("bead_count") or 1) == 1 for p in d["passes"])


def test_hot_tap_branch_stays_single_bead():
    d = _gen(manufacturing_type="hot_tap", category="Annex B", hot_tap_fitting="split_tee",
             hot_tap_view="branch", wall_thickness_mm=20.0, fitting_thickness_mm=30.0)
    assert all((p.get("bead_count") or 1) == 1 for p in d["passes"])


def test_hot_tap_branch_multi_bead_for_wide_branch():
    d = _gen(manufacturing_type="hot_tap", category="Annex B", hot_tap_fitting="split_tee",
             hot_tap_view="branch", wall_thickness_mm=20.0, fitting_thickness_mm=30.0,
             branch_thickness_mm=40.0)
    assert any((p.get("bead_count") or 1) > 1 for p in d["passes"])


def test_hot_tap_sb_fillet_multi_bead():
    d = _gen(manufacturing_type="hot_tap", category="Annex B",
             hot_tap_fitting="full_encirclement_sleeve", hot_tap_view="sb_fillet",
             wall_thickness_mm=20.0, fitting_thickness_mm=30.0)
    assert any((p.get("bead_count") or 1) > 1 for p in d["passes"])


def test_hot_tap_longitudinal_multi_bead():
    d = _gen(manufacturing_type="hot_tap", category="Annex B", hot_tap_fitting="split_tee",
             hot_tap_view="longitudinal", wall_thickness_mm=20.0, fitting_thickness_mm=30.0)
    assert any((p.get("bead_count") or 1) > 1 for p in d["passes"])
