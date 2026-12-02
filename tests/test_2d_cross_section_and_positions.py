"""Regression tests for 2D cross-section fixes, fillet layer targets, and position guide UI."""

from pathlib import Path
from reportlab.graphics.shapes import Circle, Drawing, Polygon

from backend.engines.pdf.drawings import (
    _create_branch_groove_2d,
    _create_groove_2d,
    _create_sb_fillet_2d,
    _draw_fillet_triangle,
    create_2d_weld_joint_drawing,
)
from backend.engines.pdf_engine import generate_pwps_pdf
from backend.engines.pwps.geometry import _layer_target_mm
from backend.engines.pwps.schemas import GeneratePassesRequest


def _make_req(position: str) -> GeneratePassesRequest:
    return GeneratePassesRequest(
        standard="ASME Section IX",
        product_form="pipe",
        welding_process="SMAW",
        base_metal_1="A106 Gr.B",
        position=position,
        wall_thickness_mm=10.0,
    )


def test_layer_target_mm_applies_vertical_factor_to_fillet_positions():
    flat_target = _layer_target_mm(_make_req("1F"))
    for v_pos in ("3F", "4F", "5F", "6F"):
        assert _layer_target_mm(_make_req(v_pos)) < flat_target


def test_draw_fillet_triangle_painters_order_cap_then_fill_then_root():
    d = Drawing(100, 100)
    _draw_fillet_triangle(d, 20, 20, 30.0, dx=1, dy=1)
    polys = [item for item in d.contents if isinstance(item, Polygon)]
    assert len(polys) == 3
    # First drawn is outermost cap (#0ea5e9), last drawn is inner root corner (#065f46)
    assert polys[0].fillColor.hexval() == "0x0ea5e9"
    assert polys[1].fillColor.hexval() == "0x0369a1"
    assert polys[2].fillColor.hexval() == "0x065f46"
    # Outermost triangle must have larger x-span than innermost root
    xs0 = polys[0].points[0::2]
    xs2 = polys[2].points[0::2]
    assert (max(xs0) - min(xs0)) > (max(xs2) - min(xs2))


def test_create_2d_weld_joint_drawing_routes_standard_fillet():
    d_pos = create_2d_weld_joint_drawing({"position": "5F", "wall_thickness_mm": 9.5})
    d_jt = create_2d_weld_joint_drawing({"position": "1F", "joint_type": "Fillet (Köşe)", "wall_thickness_mm": 9.5})
    assert len([c for c in d_pos.contents if isinstance(c, Polygon)]) == 3
    assert len([c for c in d_jt.contents if isinstance(c, Polygon)]) == 3


def test_create_groove_2d_handles_12_split_passes_without_large_overlap():
    passes = []
    pnum = 1
    for li in range(1, 7):
        for _ in range(2):
            passes.append({
                "pass_number": pnum,
                "layer_index": li,
                "layer_thickness_mm": 2.0,
                "pass_type": "root" if li == 1 else ("cap" if li == 6 else "fill"),
            })
            pnum += 1
    d = _create_groove_2d({"wall_thickness_mm": 12.0, "passes": passes})
    circles = [c for c in d.contents if isinstance(c, Circle)]
    assert len(circles) == 12
    # Two beads per layer share cy -> distinct cx values
    assert len({round(c.cx, 1) for c in circles}) >= 2
    assert all(c.r <= 4.5 for c in circles)


def test_branch_groove_and_sb_fillet_polygons_outside_solid_or_bore():
    d_bg = _create_branch_groove_2d({"branch_thickness_mm": 9.5})
    polys_bg = [p for p in d_bg.contents if isinstance(p, Polygon)]
    assert len(polys_bg) == 2
    # Branch walls are x=[244..256] and x=[274..286]; bore is x=(256..274).
    # Weld polygons must stay outside bore (x <= 244 or x >= 286).
    for poly in polys_bg:
        xs = poly.points[0::2]
        assert all(x <= 244 or x >= 286 for x in xs)

    d_sb = _create_sb_fillet_2d({"fitting_thickness_mm": 9.5})
    polys_sb = [p for p in d_sb.contents if isinstance(p, Polygon)]
    # Sleeve plate spans y=[72..86]; fillet welds must sit on top surface y >= 86
    assert len(polys_sb) == 6
    for poly in polys_sb:
        ys = poly.points[1::2]
        assert all(y >= 86 for y in ys)


def test_index_html_and_position_guide_present():
    html = Path("static/index.html").read_text(encoding="utf-8")
    for token in (
        'name="pwps-weld-category"',
        'id="pwps-position-info-card"',
        'id="pqr-position-info-card"',
        'id="modal-position-guide"',
        '/static/js/modules/position_guide.js',
    ):
        assert token in html
    assert Path("static/js/modules/position_guide.js").exists()


def test_generate_pwps_pdf_groove_and_fillet():
    base = {
        "doc_number": "pWPS-2D-CHECK",
        "standard": "API 1104",
        "product_form": "pipe",
        "manufacturing_type": "Girth Weld",
        "application_method": "manual",
        "category": "Category I",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 8.18,
        "base_metal_1": "X52",
        "welding_process": "SMAW",
        "progression": "vertical_down",
        "bevel_angle": 30.0,
        "root_gap_mm": 1.6,
        "root_face_mm": 1.6,
        "passes": [
            {"pass_number": 1, "layer_index": 1, "layer_thickness_mm": 2.0, "pass_type": "root", "pass_name": "Kök", "filler_metal": "E6010", "diameter_mm": 3.2, "amperage": 95, "voltage": 24, "travel_speed_mm_min": 180, "heat_input_kj_mm": 0.61},
            {"pass_number": 2, "layer_index": 2, "layer_thickness_mm": 2.2, "pass_type": "cap", "pass_name": "Kapak", "filler_metal": "E7018", "diameter_mm": 3.2, "amperage": 120, "voltage": 23, "travel_speed_mm_min": 160, "heat_input_kj_mm": 0.83},
        ],
    }
    pdf_groove = generate_pwps_pdf({**base, "position": "5G", "joint_type": "Single-V (Tek V)"})
    pdf_fillet = generate_pwps_pdf({**base, "position": "5F", "joint_type": "Fillet (Köşe Kaynağı)"})
    assert pdf_groove.startswith(b"%PDF-") and len(pdf_groove) > 1000
    assert pdf_fillet.startswith(b"%PDF-") and len(pdf_fillet) > 1000
