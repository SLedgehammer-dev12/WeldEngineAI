"""Comprehensive tests for Welder (WPQ) and Welding Operator (WOPQ) module, continuity, and PDF export."""

from datetime import date, timedelta
from fastapi.testclient import TestClient
from backend.main import app
from backend.engines.wpq_engine import evaluate_continuity, evaluate_wpq, wpq_is_valid_for

client = TestClient(app)


def test_asme_welder_vs_operator_rules():
    w = evaluate_wpq(
        standard="ASME Section IX",
        position="6G",
        coupon_thickness_mm=10.0,
        coupon_od_mm=219.1,
        welding_process="SMAW",
        qualification_role="welder",
        backing_used=False,
        filler_f_number="F-4",
    )
    assert w["qualification_role"] == "welder"
    assert w["form_reference"] == "ASME Form QW-484A"
    assert w["qualified_thickness_min_mm"] == 3.0
    assert w["qualified_thickness_max_mm"] == 20.0
    assert w["qualified_f_numbers"] == ["F-1", "F-2", "F-3", "F-4"]
    assert "Altlıksız" in w["qualified_backing"]

    op = evaluate_wpq(
        standard="ASME Section IX",
        position="1G",
        coupon_thickness_mm=12.0,
        coupon_od_mm=219.1,
        welding_process="SAW",
        qualification_role="operator",
        equipment_type="Kolon & Bum",
        visual_control="remote",
        auto_voltage_control=True,
        auto_joint_tracking=True,
    )
    assert op["qualification_role"] == "operator"
    assert op["form_reference"] == "ASME Form QW-484B"
    assert op["qualified_thickness_min_mm"] is None
    assert op["qualified_thickness_max_mm"] is None
    assert op["qualified_diameter_min_mm"] is None
    assert op["operator_controls"]["visual_control"] == "remote"
    assert op["operator_controls"]["auto_voltage_control"] is True
    assert op["operator_controls"]["auto_joint_tracking"] is True


def test_api1104_and_iso_welder_operator_modes():
    api_w = evaluate_wpq("API 1104", "5G", 10.0, 219.1, "SMAW", qualification_role="welder")
    assert api_w["form_reference"] == "API 1104 Sec. 6"
    assert api_w["qualified_diameter_min_mm"] == 60.3

    api_op = evaluate_wpq("API 1104", "5G", 10.0, 219.1, "GMAW", qualification_role="operator")
    assert api_op["form_reference"] == "API 1104 Sec. 12.6"
    assert api_op["qualified_thickness_max_mm"] is None

    iso_w = evaluate_wpq("EN ISO 9606-1 / 14732", "6G", 10.0, 200.0, "SMAW", qualification_role="welder")
    assert iso_w["form_reference"] == "EN ISO 9606-1"
    assert iso_w["qualified_diameter_min_mm"] == 100.0

    iso_op = evaluate_wpq("EN ISO 9606-1 / 14732", "2G", 10.0, 200.0, "SAW", qualification_role="operator")
    assert iso_op["form_reference"] == "EN ISO 14732"
    assert iso_op["qualified_thickness_max_mm"] is None


def test_continuity_and_validity_checks():
    today = date(2026, 6, 1)
    assert evaluate_continuity(test_date="2026-05-01", today=today)["status"] == "ACTIVE"
    assert evaluate_continuity(test_date="2025-12-20", today=today)["status"] == "EXPIRING_SOON"
    assert evaluate_continuity(test_date="2025-11-01", today=today)["status"] == "EXPIRED"

    expired_wpq = {
        "qualification_role": "welder",
        "welding_process": "SMAW",
        "qualified_positions": ["1G", "5G"],
        "qualified_thickness_min_mm": 3.0,
        "qualified_thickness_max_mm": 20.0,
        "backing_used": 1,
        "expiry_date": (date.today() - timedelta(days=5)).isoformat(),
    }
    chk = wpq_is_valid_for(expired_wpq, "5G", 10.0, 219.1, "SMAW", backing_used=False)
    assert chk["is_valid"] is False
    assert any("süreklilik" in r for r in chk["reasons"])
    assert any("altlıksız" in r for r in chk["reasons"])


def test_wpq_wopq_routes_continuity_pdf_and_delete():
    today_str = date.today().isoformat()
    save_resp = client.post("/api/wpq/save", json={
        "welder_id": "OP-TEST-99",
        "welder_name": "K. Demir",
        "qualification_role": "operator",
        "standard": "ASME Section IX",
        "welding_process": "SAW",
        "position": "1G",
        "coupon_thickness_mm": 15.0,
        "coupon_od_mm": 323.9,
        "equipment_type": "Kolon & Bum",
        "visual_control": "direct",
        "auto_voltage_control": True,
        "auto_joint_tracking": False,
        "test_date": today_str,
    })
    assert save_resp.status_code == 200
    assert save_resp.json()["qualified"]["form_reference"] == "ASME Form QW-484B"

    rows = client.get("/api/wpq/list").json()
    rec = next(r for r in rows if r["welder_id"] == "OP-TEST-99")
    wpq_id = rec["id"]
    assert rec["qualification_role"] == "operator"
    assert rec["continuity"]["status"] == "ACTIVE"

    cont_resp = client.post(f"/api/wpq/{wpq_id}/continuity", json={"continuity_date": today_str})
    assert cont_resp.status_code == 200
    assert cont_resp.json()["continuity"]["status"] == "ACTIVE"

    pdf_resp = client.get(f"/api/wpq/{wpq_id}/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-") and len(pdf_resp.content) > 1000

    del_resp = client.delete(f"/api/wpq/{wpq_id}")
    assert del_resp.status_code == 200
    assert client.get(f"/api/wpq/{wpq_id}").status_code == 404
