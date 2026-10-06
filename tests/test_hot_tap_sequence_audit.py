"""Hot-tap paso/katman dizilimi (API 1104 Annex B / Fig B.8) denetim testleri."""

from backend.engines.audit.base import AuditContext
from backend.engines.audit.checks.hot_tap_sequence import check_hot_tap_sequence


def _ctx(pqr, wps):
    return AuditContext(pqr, wps)


def test_non_hot_tap_returns_no_checks():
    r = check_hot_tap_sequence(_ctx({"standard": "API 1104"}, {"standard": "API 1104"}))
    assert r["checks"] == []


def test_hot_tap_complete_layers_pass_and_split_warns():
    passes = [
        {"pass_type": "root", "layer_index": 1, "bead_count": 1},
        {"pass_type": "fill", "layer_index": 2, "bead_count": 3, "bead_span_mm": 25.6},
        {"pass_type": "cap", "layer_index": 3, "bead_count": 2},
    ]
    r = check_hot_tap_sequence(_ctx(
        {"standard": "API 1104"},
        {"standard": "API 1104", "manufacturing_type": "hot_tap", "passes": passes},
    ))
    statuses = {c["parameter"]: c["status"] for c in r["checks"]}
    assert statuses["Hot-Tap Katman Bütünlüğü"] == "PASS"
    assert statuses["Hot-Tap Paso Sırası"] == "PASS"
    assert statuses["Hot-Tap Split-Pass"] == "WARNING"


def test_hot_tap_missing_cap_warns():
    passes = [
        {"pass_type": "root", "layer_index": 1},
        {"pass_type": "fill", "layer_index": 2},
    ]
    r = check_hot_tap_sequence(_ctx(
        {"standard": "API 1104"},
        {"standard": "API 1104", "manufacturing_type": "hot_tap", "passes": passes},
    ))
    assert any(
        c["parameter"] == "Hot-Tap Katman Bütünlüğü" and c["status"] == "WARNING"
        for c in r["checks"]
    )


def test_hot_tap_bad_order_warns():
    passes = [
        {"pass_type": "cap", "layer_index": 1},
        {"pass_type": "root", "layer_index": 2},
        {"pass_type": "fill", "layer_index": 3},
    ]
    r = check_hot_tap_sequence(_ctx(
        {"standard": "API 1104"},
        {"standard": "API 1104", "manufacturing_type": "hot_tap", "passes": passes},
    ))
    assert any(
        c["parameter"] == "Hot-Tap Paso Sırası" and c["status"] == "WARNING"
        for c in r["checks"]
    )


def test_hot_tap_without_passes_skipped():
    r = check_hot_tap_sequence(_ctx(
        {"standard": "API 1104"},
        {"standard": "API 1104", "manufacturing_type": "hot_tap"},
    ))
    assert any(c["status"] == "SKIPPED" for c in r["checks"])
