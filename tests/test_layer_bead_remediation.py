"""Katman/bead ve hot-tap denetim bulguları için remediation testleri."""

from backend.engines.audit_engine import generate_audit_remediations


def test_remediation_for_bead_count_warning():
    items = [{"parameter": "Katman Başına Bead Sayısı (QW-410.9)",
              "rule": "ASME QW-410.9", "status": "WARNING", "details": "x"}]
    rems = generate_audit_remediations({"standard": "ASME IX"}, {}, items)
    assert len(rems) == 1
    assert "QW-410.9" in rems[0]["remediation"]
    assert rems[0]["can_auto_fix"] is False


def test_remediation_for_multi_bead_heat_input_uses_layer_branch():
    items = [{"parameter": "Çoklu-Bead Isı Girdisi",
              "rule": "ASME QW-409.1", "status": "WARNING", "details": "x"}]
    rems = generate_audit_remediations({"standard": "ASME IX"}, {}, items)
    assert "QW-410.9" in rems[0]["remediation"]  # katman dalı, genel Isı Girdisi değil


def test_remediation_for_hot_tap_sequence():
    items = [{"parameter": "Hot-Tap Paso Sırası",
              "rule": "API 1104 Annex B", "status": "WARNING", "details": "x"}]
    rems = generate_audit_remediations({"standard": "API 1104"}, {}, items)
    assert "Fig B.8" in rems[0]["remediation"]


def test_generic_heat_input_still_matches_heat_input_branch():
    items = [{"parameter": "Isı Girdisi (Heat Input)",
              "rule": "API 1104 5.4.2.8.c", "status": "FAIL", "details": "x"}]
    rems = generate_audit_remediations({"standard": "API 1104", "heat_input_kj_mm": 1.0}, {}, items)
    assert rems[0]["can_auto_fix"] is True
