"""Proje bazlı katman varsayılanları (projects.layer_settings) round-trip testi."""

import uuid

from fastapi.testclient import TestClient

from backend.main import app


def test_project_layer_settings_roundtrip():
    code = "TST-LAY-" + uuid.uuid4().hex[:8].upper()
    with TestClient(app) as c:  # lifespan -> init_db -> migration
        r = c.post("/api/projects", json={"project_code": code, "project_name": "Layer Defaults Test"})
        assert r.status_code == 200, r.text
        pid = r.json()["id"]

        payload = {
            "bead_dia_factor": 3.0,
            "max_bead_width_mm": 16.0,
            "min_bead_width_mm": 6.0,
            "target_layer_thickness_mm": 2.2,
            "max_layer_thickness_mm": 3.5,
        }
        r2 = c.put(f"/api/projects/{pid}/layer-settings", json=payload)
        assert r2.status_code == 200, r2.text
        assert r2.json()["layer_settings"] == payload

        g = c.get(f"/api/projects/{pid}").json()
        assert g["layer_settings"] == payload

        # Kısmi güncelleme: yalnız dolu alanlar saklanır
        r3 = c.put(f"/api/projects/{pid}/layer-settings", json={"bead_dia_factor": 4.0})
        assert r3.status_code == 200
        g2 = c.get(f"/api/projects/{pid}").json()
        assert g2["layer_settings"] == {"bead_dia_factor": 4.0}

        c.delete(f"/api/projects/{pid}")
