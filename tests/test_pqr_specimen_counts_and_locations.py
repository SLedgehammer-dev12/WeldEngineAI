"""Oracle tests for PQR specimen counts and locations across API 1104, ASME IX, and EN ISO 15614-1."""

from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)


def test_api1104_fillet_5_8_specimen_counts_and_locations():
    resp = client.post("/api/pqr/specimen-plan", json={
        "standard": "API 1104",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 8.18,
        "base_metal_1": "X52",
        "application_method": "manual",
        "category": "Category I",
        "product_form": "pipe",
        "position": "5F",
        "joint_type": "Fillet (Köşe Kaynağı)",
        "rt_ut_substitution": True,  # RT/UT substitution must not waive §5.8 fillet Nick-Breaks
    })
    assert resp.status_code == 200
    data = resp.json()
    assert "5.8" in data["table_reference"]
    assert data["specimens"]["nick_break"] == 4
    assert data["specimens"]["tensile"] == 0
    assert data["specimens"]["root_bend"] == 0
    assert data["specimens"]["face_bend"] == 0
    assert data["total_destructive_count"] == 4
    coords = data["layout_coordinates"]
    assert [c["angle_deg"] for c in coords] == [0.0, 90.0, 180.0, 270.0]
    assert all(c["shape_type"] == "nick_break" for c in coords)


def test_asme_qw451_3_fillet_pipe_and_plate_counts_and_locations():
    resp_pipe = client.post("/api/pqr/specimen-plan", json={
        "standard": "ASME Section IX",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 10.0,
        "base_metal_1": "SA-106 Gr.B",
        "product_form": "pipe",
        "position": "5F",
        "joint_type": "Fillet",
    })
    assert resp_pipe.status_code == 200
    dp = resp_pipe.json()
    assert "QW-451.3" in dp["table_reference"]
    assert dp["specimens"]["macro"] == 4
    assert dp["specimens"]["macro_hardness"] == 4
    assert dp["specimens"]["tensile"] == 0
    assert dp["total_destructive_count"] == 4
    assert [c["angle_deg"] for c in dp["layout_coordinates"]] == [0, 90, 180, 270]
    assert all(c["shape_type"] == "macro_hardness" for c in dp["layout_coordinates"])

    resp_plate = client.post("/api/pqr/specimen-plan", json={
        "standard": "ASME Section IX",
        "pipe_od_mm": 0,
        "wall_thickness_mm": 12.0,
        "base_metal_1": "SA-516 Gr. 70",
        "product_form": "plate",
        "position": "2F",
        "joint_type": "Fillet",
    })
    assert resp_plate.status_code == 200
    dpl = resp_plate.json()
    assert "QW-451.3" in dpl["table_reference"]
    assert dpl["specimens"]["macro"] == 5
    macros = [c for c in dpl["layout_coordinates"] if c["shape_type"] == "macro_hardness"]
    discards = [c for c in dpl["layout_coordinates"] if c["shape_type"] == "discard"]
    assert len(macros) == 5
    assert len(discards) == 2


def test_iso15614_fillet_level2_and_level1_counts_and_locations():
    resp_l2 = client.post("/api/pqr/specimen-plan", json={
        "standard": "EN ISO 15614-1 (Level 2)",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 10.0,
        "base_metal_1": "S355J2",
        "product_form": "pipe",
        "position": "5F",
        "joint_type": "Fillet",
    })
    assert resp_l2.status_code == 200
    d2 = resp_l2.json()
    assert d2["specimen_counts"]["macro"] == 2
    assert d2["specimen_counts"]["hardness"] == 1
    assert d2["specimen_counts"]["tensile"] == 0
    assert d2["specimen_counts"]["charpy_cvn"] == 0
    assert d2["specimens"]["macro_hardness"] == 3
    assert [c["angle_deg"] for c in d2["layout_coordinates"]] == [0, 180, 90]

    resp_l1 = client.post("/api/pqr/specimen-plan", json={
        "standard": "EN ISO 15614-1 (Level 1)",
        "pipe_od_mm": 0,
        "wall_thickness_mm": 10.0,
        "base_metal_1": "S355J2",
        "product_form": "plate",
        "position": "2F",
        "joint_type": "Fillet",
    })
    assert resp_l1.status_code == 200
    d1 = resp_l1.json()
    assert d1["specimen_counts"]["macro"] == 2
    assert d1["specimen_counts"]["hardness"] == 0
    macros = [c for c in d1["layout_coordinates"] if c["shape_type"] == "macro_hardness"]
    assert len(macros) == 2


def test_api1104_groove_pipe_180_degree_symmetry():
    for od, t in ((219.1, 8.18), (406.4, 12.7)):
        resp = client.post("/api/pqr/specimen-plan", json={
            "standard": "API 1104",
            "pipe_od_mm": od,
            "wall_thickness_mm": t,
            "base_metal_1": "X52",
            "product_form": "pipe",
            "position": "5G",
            "joint_type": "Single-V",
        })
        assert resp.status_code == 200
        coords = resp.json()["layout_coordinates"]
        for st in ("tensile", "nick_break", "root_bend", "face_bend"):
            angs = sorted(float(c["angle_deg"]) % 360.0 for c in coords if c["shape_type"] == st)
            assert len(angs) >= 2
            # Every specimen must have an exact 180° opposite partner
            for a in angs:
                opp = (a + 180.0) % 360.0
                assert any(abs(b - opp) < 0.5 for b in angs), f"Unbalanced {st} angles for OD={od}: {angs}"


def test_asme_pipe_symmetry_and_thin_wall_side_bend_guard():
    # 1. Pipe symmetry across Tensile, Root Bend, Face Bend
    resp = client.post("/api/pqr/specimen-plan", json={
        "standard": "ASME Section IX",
        "pipe_od_mm": 168.3,
        "wall_thickness_mm": 8.0,
        "base_metal_1": "SA-106 Gr.B",
        "product_form": "pipe",
        "position": "5G",
        "side_bend_substitution": True,  # T < 10 mm: must NOT convert to side_bend!
    })
    assert resp.status_code == 200
    coords = resp.json()["layout_coordinates"]
    shapes = [c["shape_type"] for c in coords]
    assert "side_bend" not in shapes
    assert shapes.count("root_bend") == 2
    assert shapes.count("face_bend") == 2
    for st in ("tensile", "root_bend", "face_bend"):
        a0, a1 = sorted(float(c["angle_deg"]) for c in coords if c["shape_type"] == st)
        assert abs((a1 - a0) - 180.0) < 0.5, f"ASME {st} not 180° opposite: {a0}, {a1}"


def test_iso15614_pipe_symmetry_and_level1_macro_label():
    resp = client.post("/api/pqr/specimen-plan", json={
        "standard": "EN ISO 15614-1 (Level 1)",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 10.0,
        "base_metal_1": "S355J2",
        "product_form": "pipe",
        "position": "5G",
    })
    assert resp.status_code == 200
    coords = resp.json()["layout_coordinates"]
    for st in ("tensile", "root_bend", "face_bend"):
        a0, a1 = sorted(float(c["angle_deg"]) for c in coords if c["shape_type"] == st)
        assert abs((a1 - a0) - 180.0) < 0.5, f"ISO {st} not 180° opposite: {a0}, {a1}"
    macro = next(c for c in coords if c["id"] == "ISO-P-MACRO")
    assert "Hardness" not in macro["type"]
