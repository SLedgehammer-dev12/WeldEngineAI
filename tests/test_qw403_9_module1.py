"""P0 — Modül 1 QW-403.9 tutarlılık testleri.

> 13 mm tek paso bir ihlal değildir; nitelenen maks. temel metal 1.1T olur
(QW-451.1 Not 3). Bu kural yalnız ASME işlerinde uygulanır; API 1104'te geçersizdir.
"""

from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)


def _payload(standard: str, t: float = 30.0, target: int = 2, base_metal: str = None):
    if base_metal is None:
        base_metal = "SA-516 Gr. 70" if standard.startswith("ASME") else "X52"
    return {
        "standard": standard,
        "product_form": "pipe",
        "application_method": "manual",
        "welding_process": "SMAW",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": t,
        "base_metal_1": base_metal,
        "joint_type": "Single-V (Tek V)",
        "bevel_angle": 30.0,
        "root_gap_mm": 1.6,
        "root_face_mm": 1.6,
        "category": "Category I",
        "position": "5G",
        "progression": "vertical_up",
        "target_pass_count": target,
    }


def test_asme_single_pass_over_13_caps_qualified_thickness_1_1t():
    res = client.post("/api/pwps/generate-passes", json=_payload("ASME Section IX"))
    assert res.status_code == 200, res.text
    data = res.json()

    # Paso katmanları 13.5 / 16.5 mm -> 1.1T kısıtı devrede
    assert any("QW-403.9 Kısıtı" in n for n in data["notices"])
    assert not any("QW-403.9 İhlali" in n for n in data["notices"])

    qr = data["pqr_forecast"]["qualified_thickness_range"]
    assert qr["max_base_metal_mm"] == 33.0  # 1.1 x 30
    assert qr["min_base_metal_mm"] <= 33.0


def test_api1104_has_no_qw403_9_notice():
    res = client.post("/api/pwps/generate-passes", json=_payload("API 1104", t=30.0))
    assert res.status_code == 200, res.text
    data = res.json()
    assert not any("QW-403.9" in n for n in data["notices"])


def test_asme_thin_layers_no_qw403_notice():
    # t = 10 mm, 3 paso -> tüm katmanlar <= 13 mm
    res = client.post("/api/pwps/generate-passes", json=_payload("ASME Section IX", t=10.0, target=3))
    assert res.status_code == 200, res.text
    data = res.json()
    assert not any("QW-403.9" in n for n in data["notices"])
    qr = data["pqr_forecast"]["qualified_thickness_range"]
    assert qr["max_base_metal_mm"] == 20.0  # 2T


def test_register_asme_snapshot_reflects_1_1t():
    """pWPS'te >13 mm paso varsa PQR nitelenen aralık anlık görüntüsü 1.1T olmalı."""
    import uuid
    sfx = uuid.uuid4().hex[:6].upper()
    pwps = {
        "doc_number": f"pWPS-QW403-{sfx}",
        "standard": "ASME Section IX",
        "manufacturing_type": "mainline",
        "application_method": "manual",
        "category": "Category I",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 30.0,
        "base_metal_1": "SA-516 Gr. 70",
        "joint_type": "Single-V",
        "bevel_angle": 30.0,
        "root_face_mm": 1.6,
        "root_gap_mm": 1.6,
        "welding_process": "SMAW",
        "position": "5G",
        "progression": "vertical_up",
        "passes": [{
            "pass_number": 1, "pass_name": "Root", "process": "SMAW",
            "filler_metal": "E7018", "diameter_mm": 3.2,
            "amperage": 120, "voltage": 24, "travel_speed_mm_min": 180,
            "layer_thickness_mm": 15.0,
        }],
    }
    pqr = {
        "pqr_number": f"PQR-QW403-{sfx}",
        "standard": "ASME Section IX",
        "manufacturing_type": "Girth Weld",
        "application_method": "manual",
        "category": "Category I",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 30.0,
        "base_metal_1": "SA-516 Gr. 70",
        "welding_process": "SMAW",
        "position": "5G",
        "progression": "vertical_up",
        "filler_metal_class": "E7018",
        "filler_group": 4,
        "test_results": {"tensile_1": {"status": "PASS"}, "bend": {"status": "PASS"}},
    }
    res = client.post("/api/pqr/register", json={"pwps": pwps, "pqr": pqr})
    assert res.status_code == 200, res.text
    pqr_id = res.json()["pqr_id"]

    row = client.get(f"/api/pqr/{pqr_id}").json()
    snapshot = row["qualified_range_data"]
    assert "33.0" in snapshot["thickness"]  # 1.1 x 30
