"""pWPS hot-tap kimliğinin (fitting/view) kayda yazılıp geri okunması."""

import uuid
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)


def _payload(doc_number: str) -> dict:
    return {
        "doc_number": doc_number,
        "standard": "API 1104",
        "manufacturing_type": "hot_tap",
        "application_method": "manual",
        "category": "Annex B",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 8.18,
        "base_metal_1": "X52",
        "joint_type": "Fillet",
        "bevel_angle": 0.0,
        "root_face_mm": 0.0,
        "root_gap_mm": 1.6,
        "welding_process": "SMAW",
        "position": "5G",
        "progression": "vertical_down",
        "hot_tap_fitting": "saddle",
        "hot_tap_view": "longitudinal",
        "fitting_thickness_mm": 10.0,
        "passes": [{
            "pass_number": 1, "pass_name": "Kök", "process": "SMAW",
            "filler_metal": "E7018", "diameter_mm": 3.2,
            "amperage": 110, "voltage": 23, "travel_speed_mm_min": 160,
        }],
    }


def test_pwps_hot_tap_fitting_and_view_persist():
    doc = f"pWPS-HT-{uuid.uuid4().hex[:6].upper()}"
    res = client.post("/api/pwps/save", json=_payload(doc))
    assert res.status_code == 200, res.text

    rows = client.get("/api/pwps/list").json()
    row = next(r for r in rows if r.get("doc_number") == doc)
    got = client.get(f"/api/pwps/{row['id']}").json()
    assert got.get("hot_tap_fitting") == "saddle"
    assert got.get("hot_tap_view") == "longitudinal"
    assert got.get("fitting_thickness_mm") == 10.0
