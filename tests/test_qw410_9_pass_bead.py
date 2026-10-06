"""QW-410.9 tek/çok paso ve katman/bead yapısı denetim testleri."""

from backend.engines.audit.base import AuditContext
from backend.engines.audit.checks.single_multi_pass import check_single_multi_pass


def _ctx(pqr, wps):
    base = {"standard": "ASME IX", "category": "Category I"}
    return AuditContext({**base, **pqr}, {**base, **wps})


def test_qw410_9_single_to_multi_is_violation():
    r = check_single_multi_pass(_ctx(
        {"passes": [{"pass_type": "root"}]},
        {"passes": [{"pass_type": "root"}, {"pass_type": "fill"}]},
    ))
    assert r["violations"]
    assert any(c["status"] == "FAIL" for c in r["checks"])


def test_qw410_9_bead_count_increase_is_warning():
    pqr = {"passes": [{"layer_index": 1, "bead_count": 1}, {"layer_index": 2, "bead_count": 1}]}
    wps = {"passes": [{"layer_index": 1, "bead_count": 1}, {"layer_index": 2, "bead_count": 3}]}
    r = check_single_multi_pass(_ctx(pqr, wps))
    assert any(
        c["parameter"].startswith("Katman Başına Bead") and c["status"] == "WARNING"
        for c in r["checks"]
    )
    assert any(c["parameter"] == "Katman / Paso Yapısı" for c in r["checks"])


def test_qw410_9_bead_within_scope_is_pass():
    pqr = {"passes": [{"layer_index": 1, "bead_count": 3}, {"layer_index": 2, "bead_count": 3}]}
    wps = {"passes": [{"layer_index": 1, "bead_count": 2}, {"layer_index": 2, "bead_count": 3}]}
    r = check_single_multi_pass(_ctx(pqr, wps))
    assert any(
        c["parameter"].startswith("Katman Başına Bead") and c["status"] == "PASS"
        for c in r["checks"]
    )


def test_qw410_9_expanded_bead_rows_max_per_layer():
    # Aynı katman birden fazla satırda (expanded) temsil edilebilir; maksimum alınır.
    pqr = {"passes": [{"layer_index": 2, "bead_count": 2}, {"layer_index": 2, "bead_count": 2}]}
    wps = {"passes": [{"layer_index": 2, "bead_count": 1}, {"layer_index": 2, "bead_count": 1}]}
    r = check_single_multi_pass(_ctx(pqr, wps))
    assert any(
        c["parameter"].startswith("Katman Başına Bead") and c["status"] == "PASS"
        for c in r["checks"]
    )


def test_api1104_uses_api_rule_reference():
    ctx = AuditContext(
        {"standard": "API 1104", "category": "Category I",
         "passes": [{"layer_index": 1, "bead_count": 1}]},
        {"standard": "API 1104", "category": "Category I",
         "passes": [{"layer_index": 1, "bead_count": 3}]},
    )
    r = check_single_multi_pass(ctx)
    assert any("API 1104 Sec. 5.4" in c["rule"] for c in r["checks"])
    assert any("5.2.15" in c["details"] for c in r["checks"])


def test_asme_uses_qw410_9_reference():
    r = check_single_multi_pass(_ctx(
        {"passes": [{"layer_index": 1, "bead_count": 2}]},
        {"passes": [{"layer_index": 1, "bead_count": 2}]},
    ))
    assert all(c["rule"] == "ASME QW-410.9" for c in r["checks"] if c["rule"])
