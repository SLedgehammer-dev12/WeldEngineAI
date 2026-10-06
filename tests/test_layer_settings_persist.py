"""Katman ayarlarının pWPS kaydına gömülmesi (serileştirme) testleri."""

import json

from backend.routes.pwps import SavePWPSRequest, _build_layer_settings


def _req(**overrides):
    base = dict(
        doc_number="pWPS-TEST-1",
        standard="API 1104",
        manufacturing_type="girth_weld",
        application_method="manual",
        category="Category I",
        wall_thickness_mm=20.0,
        base_metal_1="X52",
        joint_type="Single-V",
        bevel_angle=30.0,
        root_face_mm=1.6,
        root_gap_mm=1.6,
        welding_process="SMAW",
        position="5G",
        progression="vertical_down",
        passes=[],
    )
    base.update(overrides)
    return SavePWPSRequest(**base)


def test_layer_settings_serialized_when_present():
    req = _req(bead_dia_factor=3.0, max_bead_width_mm=16.0)
    out = _build_layer_settings(req)
    d = json.loads(out)
    assert d == {"bead_dia_factor": 3.0, "max_bead_width_mm": 16.0}


def test_layer_settings_none_when_absent():
    assert _build_layer_settings(_req()) is None


def test_layer_settings_partial_only_present_keys():
    req = _req(min_bead_width_mm=6.0, target_layer_thickness_mm=2.2)
    d = json.loads(_build_layer_settings(req))
    assert set(d.keys()) == {"min_bead_width_mm", "target_layer_thickness_mm"}
