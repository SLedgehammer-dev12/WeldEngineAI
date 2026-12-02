"""Tests for 3D viewer geometry helpers, specimen angle de-collision, fit-check, and PDF clock map."""

from backend.engines.api1104_engine import get_api1104_test_specimens
from backend.engines.iso15614_engine import get_iso15614_test_specimens_and_range
from backend.engines.pdf.drawings import _seam_lbl, create_pqr_specimen_clock_drawing
from backend.engines.pqr.fit_check import compute_fit_check
from backend.engines.pqr.planning import compute_specimen_plan_logic
from backend.engines.pqr.schemas import SpecimenPlanRequest


def test_api1104_cat2_and_annex_a_no_colliding_angles():
    for cat, route in (("Category II", "section_5"), ("Annex A", "annex_a")):
        req = SpecimenPlanRequest(
            standard="API 1104",
            manufacturing_type="Girth Weld",
            application_method="manual",
            standard_route=route,
            category=cat,
            pipe_od_mm=323.9,
            wall_thickness_mm=12.7,
            base_metal_1="API 5L X65",
            product_form="pipe",
        )
        plan = compute_specimen_plan_logic(req)
        coords = plan["layout_coordinates"]
        angles = sorted(float(c["angle_deg"]) % 360.0 for c in coords)
        assert len(angles) == len(set(angles)), f"Duplicate angles found for {cat}: {angles}"
        gaps = [
            min((angles[(i + 1) % len(angles)] - angles[i]) % 360.0, 360.0)
            for i in range(len(angles))
        ]
        assert min(gaps) >= 8.0, f"Colliding angular gap in {cat}: {min(gaps)}"
        if cat == "Category II":
            assert plan["fit_check"]["status"] == "PASS", plan["fit_check"]


def test_api1104_small_od_full_section_tensile_coupon2_and_fit_check():
    plan = get_api1104_test_specimens(
        od_mm=25.4, wall_thickness_mm=3.2, smys_ksi=52.0, application_method="manual"
    )
    coords = plan["layout_coordinates"]
    full_sec = [c for c in coords if c.get("shape_type") == "full_section_tensile"]
    assert len(full_sec) >= 1
    assert all(c.get("coupon_index") == 2 for c in full_sec)
    assert all("extraction_note" in c for c in full_sec)

    fit = compute_fit_check(coords, pipe_od_mm=25.4, product_form="pipe")
    assert "2. kupondan" in fit["message"] or fit["required_mm"] > 0


def test_iso15614_pipe_cvn_angles_well_separated():
    plan = get_iso15614_test_specimens_and_range(
        coupon_thickness_t_mm=10.0,
        pipe_od_mm=219.1,
        product_form="pipe",
        level=2,
        impact_testing_required=True,
    )
    coords = plan["layout_coordinates"]
    cvn_angles = {c["id"]: c["angle_deg"] for c in coords if "CVN" in c["id"]}
    assert cvn_angles == {"ISO-P-CVN1": 180, "ISO-P-CVN2": 0}


def test_plate_fit_check_includes_discard_tabs():
    coords = [
        {"type": "Discard 1", "shape_type": "discard", "dimensions": {"width_mm": 25.0}},
        {"type": "Tensile 1", "shape_type": "tensile", "dimensions": {"width_mm": 35.0}},
        {"type": "Discard 2", "shape_type": "discard", "dimensions": {"width_mm": 25.0}},
    ]
    fit = compute_fit_check(coords, pipe_od_mm=0.0, product_form="plate")
    assert fit["status"] == "PASS"
    # (25 + 4) + (35 + 4) + (25 + 4) = 97.0 mm
    assert fit["required_mm"] == 97.0
    assert fit["recommended_min_length_mm"] == 97.0


def test_pdf_seam_lbl_and_dynamic_silhouettes():
    expected = {
        "full_section_tensile": "FT",
        "tensile": "T",
        "nick_break": "NB",
        "root_bend": "RB",
        "face_bend": "FB",
        "side_bend": "SB",
        "charpy_cvn": "CV",
        "macro_hardness": "MH",
        "ctod": "CT",
        "discard": "DC",
    }
    for st, code in expected.items():
        assert _seam_lbl({"shape_type": st, "type": st}) == code

    for std, shapes in (
        ("ASME Section IX", ["tensile", "side_bend"]),
        ("EN ISO 15614-1 (Level 2)", ["tensile", "charpy_cvn", "macro_hardness", "root_bend"]),
        ("API 1104", ["tensile", "ctod", "root_bend"]),
        ("API 1104", ["tensile", "nick_break", "root_bend"]),
    ):
        coords = [{"type": s, "shape_type": s, "angle_deg": i * 60, "color": "#10b981"} for i, s in enumerate(shapes)]
        d = create_pqr_specimen_clock_drawing({"standard": std, "pipe_od_mm": 219.1, "pqr_forecast": {"layout_coordinates": coords}})
        assert d is not None
        # ASME IX & ISO planında Nick-Break silüeti basılmamalı
        strings = " ".join(getattr(el, "text", "") for el in d.contents if hasattr(el, "text"))
        if std != "API 1104":
            assert "NICK-BREAK" not in strings
