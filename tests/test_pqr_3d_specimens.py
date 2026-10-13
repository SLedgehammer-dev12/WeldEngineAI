import pytest
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)

def test_api1104_standard_pipe_specimen_3d_coords():
    """Verify standard pipe girth weld produces complete 3D layout coordinates and shape types."""
    resp = client.post("/api/pqr/specimen-plan", json={
        "standard": "API 1104",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 8.18,
        "base_metal_1": "X52",
        "application_method": "manual",
        "category": "Category I",
        "product_form": "pipe"
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_destructive_count"] == 8
    coords = data["layout_coordinates"]
    assert len(coords) == 8

    shape_types = [c["shape_type"] for c in coords]
    assert "tensile" in shape_types
    assert "nick_break" in shape_types
    assert "root_bend" in shape_types
    assert "face_bend" in shape_types

    # Verify CAD metadata on tensile
    tensiles = [c for c in coords if c["shape_type"] == "tensile"]
    assert len(tensiles) == 2
    for t in tensiles:
        assert t["dimensions"]["length_mm"] == 230.0
        assert t["dimensions"]["reduced_width_mm"] == 19.0
        assert t["dimensions"]["thickness_mm"] == 8.18
        assert "Figure 4" in t["standard_ref"]

def test_api1104_small_od_full_section_tensile():
    """API 1104 §5.6.2.2: Pipe with OD <= 33.4 mm requires full-section tensile specimens."""
    resp = client.post("/api/pqr/specimen-plan", json={
        "standard": "API 1104",
        "pipe_od_mm": 25.4,
        "wall_thickness_mm": 3.2,
        "base_metal_1": "X52",
        "application_method": "manual",
        "category": "Category I",
        "product_form": "pipe"
    })
    assert resp.status_code == 200
    data = resp.json()
    coords = data["layout_coordinates"]
    fst = [c for c in coords if c["shape_type"] == "full_section_tensile"]
    assert len(fst) >= 1
    sample = fst[0]
    assert sample["dimensions"]["od_mm"] == 25.4
    assert sample["dimensions"]["thickness_mm"] == 3.2
    assert "Section 5.6.2.2" in sample["standard_ref"]
    assert "Tam Boru Kesiti" in sample["dimensions"]["display_str"]

def test_api1104_thick_pipe_side_bends():
    """API 1104: t > 12.7 mm requires side-bend specimens."""
    resp = client.post("/api/pqr/specimen-plan", json={
        "standard": "API 1104",
        "pipe_od_mm": 323.9,
        "wall_thickness_mm": 15.88,
        "base_metal_1": "X65",
        "application_method": "manual",
        "category": "Category I",
        "product_form": "pipe"
    })
    assert resp.status_code == 200
    data = resp.json()
    coords = data["layout_coordinates"]
    side_bends = [c for c in coords if c["shape_type"] == "side_bend"]
    assert len(side_bends) == 4
    for sb in side_bends:
        assert sb["dimensions"]["width_mm"] == 12.7
        assert "Figure 8" in sb["standard_ref"]

def test_asme_section_ix_pipe_layout():
    """ASME QW-463.1(d)(e): Pipe 4-quadrant layout."""
    resp = client.post("/api/pqr/specimen-plan", json={
        "standard": "ASME Section IX",
        "pipe_od_mm": 168.3,
        "wall_thickness_mm": 7.11,
        "base_metal_1": "P-No 1 Gr 1",
        "application_method": "manual",
        "category": "Standard",
        "product_form": "pipe"
    })
    assert resp.status_code == 200
    data = resp.json()
    coords = data["layout_coordinates"]
    assert len(coords) == 6
    clocks = [c["clock"] for c in coords]
    assert "01:30" in clocks
    assert "04:30" in clocks
    assert "07:30" in clocks
    assert "10:30" in clocks
    assert "05:30" in clocks
    assert "11:30" in clocks

def test_asme_section_ix_plate_layout():
    """ASME QW-463.1(a): Plate transverse cutting layout with discard tabs and 4 bends."""
    resp = client.post("/api/pqr/specimen-plan", json={
        "standard": "ASME Section IX",
        "pipe_od_mm": 0,
        "wall_thickness_mm": 10.0,
        "base_metal_1": "P-No 1 Gr 1",
        "application_method": "manual",
        "category": "Standard",
        "product_form": "plate"
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["product_form"] == "plate"
    coords = data["layout_coordinates"]
    assert len(coords) == 8

    # Top & Bottom Discard tabs
    assert coords[0]["shape_type"] == "discard"
    assert "ASME QW-463.1(a)" in coords[0]["standard_ref"]
    assert coords[-1]["shape_type"] == "discard"

    # Tensile and bend specimens (Table QW-451.1: 2 tension + 4 bends)
    shapes = [c["shape_type"] for c in coords]
    assert shapes.count("tensile") == 2
    assert shapes.count("root_bend") == 2
    assert shapes.count("face_bend") == 2

def test_api1104_plate_rejected_and_asme_qw463_plate_supported():
    """Item 8: When plate is chosen for API 1104, 400 Bad Request is returned (§1.1 pipe only). When ASME is chosen, plate layout works."""
    resp_api = client.post("/api/pqr/specimen-plan", json={
        "standard": "API 1104",
        "pipe_od_mm": 0,
        "wall_thickness_mm": 8.18,
        "base_metal_1": "X52",
        "application_method": "manual",
        "category": "Category I",
        "product_form": "plate"
    })
    assert resp_api.status_code == 400
    assert "API 1104 standardı plaka kaynağını kapsamaz" in resp_api.json()["detail"]

    resp_asme = client.post("/api/pqr/specimen-plan", json={
        "standard": "ASME Section IX",
        "pipe_od_mm": 0,
        "wall_thickness_mm": 8.18,
        "base_metal_1": "SA-516 Gr. 70",
        "application_method": "manual",
        "category": "Category I",
        "product_form": "plate"
    })
    assert resp_asme.status_code == 200
    data = resp_asme.json()
    assert data["product_form"] == "plate"
    coords = data["layout_coordinates"]
    assert len(coords) == 8
    assert coords[0]["id"] == "ASME-PL-DISC1"
    assert data["table_reference"] == "Table QW-451.1"
    assert "qualified_ranges" in data

def test_api1104_category_2_cvn_coordinates():
    """API 1104 Category II: CVN specimens placed at 12:00, 03:00, and 06:00 quadrants."""
    resp = client.post("/api/pqr/specimen-plan", json={
        "standard": "API 1104",
        "pipe_od_mm": 323.9,
        "wall_thickness_mm": 12.0,
        "base_metal_1": "X65",
        "application_method": "manual",
        "category": "Category II",
        "product_form": "pipe"
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["specimens"]["charpy_cvn"] == 18
    coords = data["layout_coordinates"]
    cvns = [c for c in coords if c["shape_type"] == "charpy_cvn"]
    assert len(cvns) == 6  # 3 locations for WM + 3 locations for HAZ
    clocks = set(c["clock"] for c in cvns)
    assert "12:00" in clocks
    assert "03:00" in clocks
    assert "06:00" in clocks

def test_api1104_intermediate_od_reduced_tensile_count_matches_layout():
    """Table 3 küçük/orta çap bandı (33.4 < OD <= 114.3, SMYS > X42):
    1 reduced-section çekme + 2 nick-break + 2 kök eğme = 5 numune.
    Layout, specimens sözlüğüyle birebir eşleşmeli; full-section YALNIZCA OD <= 33.4 mm."""
    resp = client.post("/api/pqr/specimen-plan", json={
        "standard": "API 1104",
        "pipe_od_mm": 88.9,
        "wall_thickness_mm": 5.5,
        "base_metal_1": "X65",
        "application_method": "manual",
        "category": "Category I",
        "product_form": "pipe"
    })
    assert resp.status_code == 200
    data = resp.json()
    coords = data["layout_coordinates"]
    assert data["total_destructive_count"] == 5
    assert len(coords) == 5
    shapes = [c["shape_type"] for c in coords]
    assert shapes.count("tensile") == 1
    assert shapes.count("nick_break") == 2
    assert shapes.count("root_bend") == 2
    assert "face_bend" not in shapes
    assert "full_section_tensile" not in shapes  # OD > 33.4 -> reduced section
    tens = [c for c in coords if c["shape_type"] == "tensile"][0]
    assert tens["dimensions"]["reduced_width_mm"] == 19.0
    assert "Figure 4" in tens["standard_ref"]

def test_api1104_cvn_set_marker_consistency():
    """Cat II: specimens.charpy_cvn fiziksel adet (3/set) = 18; layout'ta 6 SET marker.
    3D gösterim marker başına 3'lü set olarak çizilir; marker*3 == fiziksel adet."""
    resp = client.post("/api/pqr/specimen-plan", json={
        "standard": "API 1104",
        "pipe_od_mm": 323.9,
        "wall_thickness_mm": 12.0,
        "base_metal_1": "X65",
        "application_method": "manual",
        "category": "Category II",
        "product_form": "pipe"
    })
    assert resp.status_code == 200
    data = resp.json()
    cvn_markers = [c for c in data["layout_coordinates"] if c["shape_type"] == "charpy_cvn"]
    assert len(cvn_markers) * 3 == data["specimens"]["charpy_cvn"]
    # Mechanik (non-CVN) numuneler: 2 çekme + 2 NB + 2 kök + 2 yüz = 8
    assert len(data["layout_coordinates"]) - len(cvn_markers) == 8


def test_iso15614_level2_pipe_specimen_plan():
    """Verify EN ISO 15614-1 Level 2 pipe girth weld specimen planning and qualified ranges."""
    resp = client.post("/api/pqr/specimen-plan", json={
        "standard": "EN ISO 15614-1 (Level 2)",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 10.0,
        "base_metal_1": "S355J2",
        "category": "Standard",
        "product_form": "pipe"
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["level"] == 2
    assert "EN ISO 15614-1" in data["standard"]
    # t=10mm: 2 tensile, 2 root, 2 face, 6 charpy (toughness group 1.2), 1 hardness, 1 macro = 14
    assert data["specimen_counts"]["tensile"] == 2
    assert data["specimen_counts"]["root_bend"] == 2
    assert data["specimen_counts"]["face_bend"] == 2
    assert data["specimen_counts"]["charpy_cvn"] == 6
    assert data["specimen_counts"]["macro"] == 1
    assert data["specimen_counts"]["hardness"] == 1

    # Qualified ranges
    t_rng = data["qualified_ranges"]["thickness"]
    assert t_rng["min_mm"] in [3.0, 5.0]
    assert t_rng["max_mm"] == 20.0

    d_rng = data["qualified_ranges"]["diameter"]
    assert d_rng["min_mm"] in [109.5, 109.6]
    assert "Plakalar" in d_rng["display_range"]


def test_iso15614_plate_specimen_plan():
    """Verify EN ISO 15614-1 Level 2 plate planning with t >= 12 mm gives 4 side bends."""
    resp = client.post("/api/pqr/specimen-plan", json={
        "standard": "EN ISO 15614-1 (Level 2)",
        "pipe_od_mm": 0.0,
        "wall_thickness_mm": 15.0,
        "base_metal_1": "S355JR",
        "category": "Standard",
        "product_form": "plate"
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["specimen_counts"]["side_bend"] == 4
    assert data["specimen_counts"]["root_bend"] == 0
    assert data["specimen_counts"]["face_bend"] == 0
    assert data["specimen_counts"]["charpy_cvn"] == 6
    assert data["specimen_counts"]["macro"] == 1

    coords = data["layout_coordinates"]
    side_bends = [c for c in coords if c["shape_type"] == "side_bend"]
    assert len(side_bends) == 4


def test_iso15614_evaluate_test_endpoint():
    """Verify /api/pqr/evaluate-test correctly assesses results under EN ISO 15614-1."""
    # Tensile test for S355 (Group 1.2, min Rm = 490 MPa)
    r1 = client.post("/api/pqr/evaluate-test", json={
        "standard": "EN ISO 15614-1 (Level 2)",
        "test_type": "tensile",
        "measured_val": 520.0,
        "base_metal": "S355J2"
    })
    assert r1.status_code == 200
    assert r1.json()["status"] == "PASS"

    # Bend test: 2.2 mm <= 3.0 mm (PASS), 4.1 mm > 3.0 mm (FAIL)
    r2 = client.post("/api/pqr/evaluate-test", json={
        "standard": "EN ISO 15614-1 (Level 2)",
        "test_type": "side_bend",
        "measured_val": 2.2,
        "base_metal": "S355J2"
    })
    assert r2.status_code == 200
    assert r2.json()["status"] == "PASS"

    r3 = client.post("/api/pqr/evaluate-test", json={
        "standard": "EN ISO 15614-1 (Level 2)",
        "test_type": "side_bend",
        "measured_val": 4.1,
        "base_metal": "S355J2"
    })
    assert r3.status_code == 200
    assert r3.json()["status"] == "FAIL"

    # Hardness test: 310 HV10 <= 380 HV10 (PASS), 420 HV10 > 380 HV10 (FAIL)
    r4 = client.post("/api/pqr/evaluate-test", json={
        "standard": "EN ISO 15614-1 (Level 2)",
        "test_type": "hardness",
        "measured_val": 310.0,
        "base_metal": "S355J2"
    })
    assert r4.status_code == 200
    assert r4.json()["status"] == "PASS"

    r5 = client.post("/api/pqr/evaluate-test", json={
        "standard": "EN ISO 15614-1 (Level 2)",
        "test_type": "hardness",
        "measured_val": 420.0,
        "base_metal": "S355J2"
    })
    assert r5.status_code == 200
    assert r5.json()["status"] == "FAIL"

