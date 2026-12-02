"""Comprehensive fillet position (1F-6F) tests across standards, WPQ, PDF, catalog, and graphify."""

import subprocess
import sys

from backend.database.db import get_materials_catalog
from backend.engines.audit.base import ASME_POSITION_MATRIX_FILLET, AuditContext, normalize_position
from backend.engines.audit.checks.position_progression import check_position_progression
from backend.engines.pdf.base import _iso6947_label
from backend.engines.wpq_engine import API_FILLET_POSITION_MATRIX, evaluate_wpq


def test_normalize_all_fillet_positions_1f_to_6f():
    for code in ("1F", "2F", "3F", "4F", "5F", "6F"):
        assert normalize_position(code) == code
        assert normalize_position(f"{code} (Fillet)") == code


def test_asme_fillet_matrix_6f_and_5f_qualification():
    assert set(["1F", "2F", "3F", "4F", "5F", "6F"]).issubset(
        set(ASME_POSITION_MATRIX_FILLET["6F"])
    )
    assert ASME_POSITION_MATRIX_FILLET["5F"] == ["1F", "2F", "3F", "4F", "5F"]

    ctx_6f_to_5f = AuditContext(
        {"standard": "ASME IX", "category": "Category I", "joint_type": "Fillet", "position": "6F"},
        {"standard": "ASME IX", "category": "Category I", "joint_type": "Fillet", "position": "5F"},
    )
    res_pass = check_position_progression(ctx_6f_to_5f)
    assert not res_pass["violations"]
    assert any(c["status"] == "PASS" for c in res_pass["checks"])

    ctx_5f_to_6f = AuditContext(
        {"standard": "ASME IX", "category": "Category I", "joint_type": "Fillet", "position": "5F"},
        {"standard": "ASME IX", "category": "Category I", "joint_type": "Fillet", "position": "6F"},
    )
    res_fail = check_position_progression(ctx_5f_to_6f)
    assert res_fail["violations"]

    ctx_1f_to_5f = AuditContext(
        {"standard": "ASME IX", "category": "Category I", "joint_type": "Fillet", "position": "1F"},
        {"standard": "ASME IX", "category": "Category I", "joint_type": "Fillet", "position": "5F"},
    )
    res_fail_1f = check_position_progression(ctx_1f_to_5f)
    assert res_fail_1f["violations"]


def test_api1104_fillet_roll_vs_fixed_audit():
    ctx_roll_fail = AuditContext(
        {"standard": "API 1104", "category": "Category I", "joint_type": "Fillet", "position": "1F"},
        {"standard": "API 1104", "category": "Category I", "joint_type": "Fillet", "position": "5F"},
    )
    res_fail = check_position_progression(ctx_roll_fail)
    assert res_fail["violations"]
    assert any("5.4.2.5" in c.get("rule", "") and c["status"] == "FAIL" for c in res_fail["checks"])

    ctx_roll_6f_fail = AuditContext(
        {"standard": "API 1104", "category": "Category I", "joint_type": "Fillet", "position": "1F"},
        {"standard": "API 1104", "category": "Category I", "joint_type": "Fillet", "position": "6F"},
    )
    assert check_position_progression(ctx_roll_6f_fail)["violations"]

    for fixed_pos in ("5F", "6F"):
        ctx_fixed_ok = AuditContext(
            {"standard": "API 1104", "category": "Category I", "joint_type": "Fillet", "position": fixed_pos},
            {"standard": "API 1104", "category": "Category I", "joint_type": "Fillet", "position": "1F"},
        )
        res_ok = check_position_progression(ctx_fixed_ok)
        assert not res_ok["violations"]


def test_wpq_evaluate_fillet_asme_and_api_1f_to_6f():
    for code in ("1F", "2F", "3F", "4F", "5F", "6F"):
        res_asme = evaluate_wpq("ASME Section IX", code, coupon_thickness_mm=10.0, progression="vertical_up")
        assert code in res_asme["qualified_positions"]
        if code in ("3F", "5F", "6F"):
            assert res_asme["progression_note"]

        res_api = evaluate_wpq("API 1104", code, coupon_thickness_mm=10.0, progression="vertical_down")
        assert res_api["qualified_positions"] == API_FILLET_POSITION_MATRIX[code]
        if code in ("3F", "5F", "6F"):
            assert res_api["progression_note"]


def test_iso6947_labels_for_1f_to_6f():
    assert _iso6947_label("1F").startswith("PA")
    assert _iso6947_label("2F").startswith("PB")
    assert _iso6947_label("3F", "vertical_up").startswith("PF")
    assert _iso6947_label("3F", "vertical_down").startswith("PG")
    assert _iso6947_label("4F").startswith("PD")
    assert _iso6947_label("5F", "vertical_up").startswith("PH")
    assert _iso6947_label("5F", "vertical_down").startswith("PJ")
    assert _iso6947_label("6F", "vertical_up").startswith("H-L045")
    assert _iso6947_label("6F", "vertical_down").startswith("J-L045")


def test_materials_catalog_positions_include_fillet_all_standards():
    positions = get_materials_catalog()["positions"]
    for std_key in ("api1104", "asme", "iso15614"):
        joined = " | ".join(positions[std_key])
        for code in ("1F", "2F", "3F", "4F", "5F", "6F"):
            assert code in joined, f"{code} missing from catalog positions[{std_key}]"


def test_graphify_cli_smoke():
    for args in (["build"], ["stats"], ["impact", "wpq_engine.py"]):
        proc = subprocess.run(
            [sys.executable, ".agents/skills/graphify/scripts/graphify.py", *args],
            capture_output=True,
            text=True,
            check=True,
        )
        assert proc.returncode == 0
