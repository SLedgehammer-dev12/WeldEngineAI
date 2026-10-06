"""Köşe (fillet) pozisyon normalizasyonu, denetim matrisi ve WPQ testleri."""

from backend.engines.audit.base import AuditContext, normalize_position
from backend.engines.audit.checks.position_progression import check_position_progression
from backend.engines.wpq_engine import evaluate_wpq


def test_normalize_fillet_positions():
    assert normalize_position("2F") == "2F"
    assert normalize_position("4F (Tavan Köşe)") == "4F"
    assert normalize_position("5F") == "5F"
    assert normalize_position("1F") == "1F"


def test_normalize_groove_still_works():
    assert normalize_position("5G (Sabit)") == "5G"
    assert normalize_position("6GR") == "6GR"


def _ctx(pqr_pos, wps_pos, joint_type="Fillet / Sleeve-to-Pipe Corner"):
    base = {"standard": "ASME IX", "category": "Category I"}
    return AuditContext(
        {**base, "joint_type": joint_type, "position": pqr_pos},
        {**base, "joint_type": joint_type, "position": wps_pos},
    )


def test_fillet_position_qualification_pass():
    r = check_position_progression(_ctx("4F", "1F"))
    assert any(
        c["parameter"] == "ASME Köşe Kaynak Pozisyonu" and c["status"] == "PASS"
        for c in r["checks"]
    )
    assert not r["violations"]


def test_fillet_position_out_of_scope_fail():
    r = check_position_progression(_ctx("1F", "2F"))
    assert r["violations"]
    assert any(c.get("rule") == "ASME QW-461.4" for c in r["checks"])


def test_groove_geometry_uses_groove_matrix_unaffected():
    ctx = AuditContext(
        {"standard": "ASME IX", "category": "Category I", "joint_type": "Single-V", "position": "1G"},
        {"standard": "ASME IX", "category": "Category I", "joint_type": "Single-V", "position": "2G"},
    )
    r = check_position_progression(ctx)
    assert any(
        c["parameter"] == "ASME Kaynak Pozisyonu" and c["status"] == "FAIL"
        for c in r["checks"]
    )


def test_wpq_fillet_position_qualification():
    r = evaluate_wpq("ASME IX", "4F", coupon_thickness_mm=10.0)
    positions = r["qualified_positions"]
    assert "1F" in positions and "4F" in positions
    assert "2F" not in positions
