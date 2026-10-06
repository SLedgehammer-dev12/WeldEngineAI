"""Çoklu-bead (split-pass) ısı girdisi denetim testleri."""

from backend.engines.audit.base import AuditContext
from backend.engines.audit.checks.heat_input import check_heat_input


def _ctx(pqr, wps):
    base = {"standard": "ASME IX", "category": "Category I"}
    return AuditContext({**base, **pqr}, {**base, **wps})


def _split_item(r, key="Çoklu-Bead Isı Girdisi"):
    return next((c for c in r["checks"] if c["parameter"] == key), None)


def test_split_pass_heat_input_present_and_in_range():
    wps = {"passes": [
        {"pass_type": "fill", "layer_index": 2, "bead_count": 3, "heat_input_kj_mm": 1.1},
    ]}
    r = check_heat_input(_ctx({"heat_input_kj_mm": 1.0}, wps))
    item = _split_item(r)
    assert item and item["status"] == "PASS"
    assert "split_pass_heat_input" in r["qualified_ranges"]


def test_split_pass_missing_heat_input_warns():
    wps = {"passes": [
        {"pass_type": "fill", "layer_index": 2, "bead_count": 3},
    ]}
    r = check_heat_input(_ctx({"heat_input_kj_mm": 1.0}, wps))
    item = _split_item(r)
    assert item and item["status"] == "WARNING"


def test_split_pass_out_of_range_warns():
    wps = {"passes": [
        {"pass_type": "fill", "layer_index": 2, "bead_count": 2, "heat_input_kj_mm": 2.5},
    ]}
    r = check_heat_input(_ctx({"heat_input_kj_mm": 1.0}, wps))
    item = _split_item(r, "Çoklu-Bead Isı Girdisi Aralığı")
    assert item and item["status"] == "WARNING"


def test_no_split_pass_no_check():
    wps = {"passes": [
        {"pass_type": "fill", "layer_index": 2, "bead_count": 1, "heat_input_kj_mm": 1.0},
    ]}
    r = check_heat_input(_ctx({"heat_input_kj_mm": 1.0}, wps))
    assert _split_item(r) is None


def test_split_pass_runs_without_top_level_hi():
    wps = {"passes": [
        {"pass_type": "fill", "layer_index": 2, "bead_count": 2, "heat_input_kj_mm": 1.0},
    ]}
    r = check_heat_input(_ctx({}, wps))
    assert _split_item(r) is not None
