"""PQR Tescil (register) testleri: atomik pWPS+PQR kaydı, FAIL gating,
proje bazlı numaralandırma, arşiv filtreleri, dışa aktarım ve eksik belge takibi."""

import uuid

from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)


def _suffix() -> str:
    return uuid.uuid4().hex[:6].upper()


def _create_project():
    code = f"REG{uuid.uuid4().hex[:5].upper()}"
    res = client.post("/api/projects", json={"project_code": code, "project_name": f"Register Test {code}"})
    assert res.status_code == 200, res.text
    return res.json()["id"], code


def _pwps_payload(doc_number: str):
    return {
        "doc_number": doc_number,
        "standard": "API 1104",
        "manufacturing_type": "mainline",
        "application_method": "manual",
        "category": "Category I",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 8.18,
        "base_metal_1": "X52",
        "joint_type": "Single-V",
        "bevel_angle": 30.0,
        "root_face_mm": 1.6,
        "root_gap_mm": 1.6,
        "welding_process": "SMAW",
        "position": "5G",
        "progression": "vertical_down",
        "passes": [{
            "pass_number": 1, "pass_name": "Root", "process": "SMAW",
            "filler_metal": "E6010", "diameter_mm": 3.2,
            "amperage": 120, "voltage": 24, "travel_speed_mm_min": 180,
        }],
    }


def _pqr_payload(pqr_number: str, test_results=None):
    return {
        "pqr_number": pqr_number,
        "standard": "API 1104",
        "manufacturing_type": "Girth Weld",
        "application_method": "manual",
        "category": "Category I",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 8.18,
        "base_metal_1": "X52",
        "welding_process": "SMAW",
        "position": "5G",
        "progression": "vertical_down",
        "filler_metal_class": "E6010",
        "filler_group": 2,
        "test_results": test_results or {"tensile_1": {"status": "PASS"}, "bend": {"status": "PASS"}},
    }


def test_register_creates_linked_pwps_and_pqr_with_auto_numbers():
    pid, code = _create_project()
    sfx = _suffix()
    res = client.post("/api/pqr/register", json={
        "project_id": pid,
        "pwps": _pwps_payload(""),   # boş -> sunucu üretir
        "pqr": _pqr_payload(""),
    })
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["status"] == "REGISTERED"
    assert data["doc_number"] == f"pWPS-{code}-001"
    assert data["pqr_number"] == f"PQR-{code}-001"
    assert data["document_status"] == "EKSIK"
    assert "Rapor Eksik" in data["message"] or "rapor" in data["message"].lower()

    # pWPS projeye ve REGISTERED statüsüne bağlandı
    pwps = client.get(f"/api/pwps/{data['pwps_id']}").json()
    assert pwps["project_id"] == pid
    assert pwps["status"] == "REGISTERED"

    # PQR pWPS'e ve projeye bağlandı
    pqr = client.get(f"/api/pqr/{data['pqr_id']}").json()
    assert pqr["pwps_id"] == data["pwps_id"]
    assert pqr["project_id"] == pid
    assert pqr["pwps_number"] == data["doc_number"]
    assert pqr["project_code"] == code
    assert pqr["status"] == "REGISTERED"


def test_register_fail_without_reason_is_rejected():
    pid, _ = _create_project()
    sfx = _suffix()
    failing = {"tensile_1": {"status": "FAIL", "evaluation_note": "540 MPa < 455 MPa sınırı"}}
    res = client.post("/api/pqr/register", json={
        "project_id": pid,
        "pwps": _pwps_payload(f"pWPS-REJ-{sfx}"),
        "pqr": _pqr_payload(f"PQR-REJ-{sfx}", failing),
    })
    assert res.status_code == 400
    detail = res.json()["detail"]
    assert detail["failures"] and "tensile_1" in detail["failures"][0]

    # Kayıt oluşmadı
    assert client.get(f"/api/pqr/PQR-REJ-{sfx}").status_code == 404


def test_register_fail_with_reason_is_conditional_and_note_is_stored():
    pid, _ = _create_project()
    sfx = _suffix()
    failing = {"bend": {"status": "FAIL", "evaluation_note": "Çatlak 4.2 mm > 3.0 mm"}}
    res = client.post("/api/pqr/register", json={
        "project_id": pid,
        "pwps": _pwps_payload(f"pWPS-CON-{sfx}"),
        "pqr": _pqr_payload(f"PQR-CON-{sfx}", failing),
        "override_reason": "Numune yeniden alınacak, geçici kabul.",
    })
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["status"] == "CONDITIONAL"
    assert "Numune yeniden alınacak" in data["registration_note"]

    pqr = client.get(f"/api/pqr/{data['pqr_id']}").json()
    assert pqr["status"] == "CONDITIONAL"
    assert "ŞARTLI TESCİL GEREKÇESİ" in pqr["registration_note"]


def test_register_with_unknown_project_returns_404():
    sfx = _suffix()
    res = client.post("/api/pqr/register", json={
        "project_id": 99999999,
        "pwps": _pwps_payload(f"pWPS-NF-{sfx}"),
        "pqr": _pqr_payload(f"PQR-NF-{sfx}"),
    })
    assert res.status_code == 404


def test_register_duplicate_pqr_number_conflicts():
    pid, _ = _create_project()
    sfx = _suffix()
    body = {
        "project_id": pid,
        "pwps": _pwps_payload(f"pWPS-DUP-{sfx}"),
        "pqr": _pqr_payload(f"PQR-DUP-{sfx}"),
    }
    assert client.post("/api/pqr/register", json=body).status_code == 200
    res = client.post("/api/pqr/register", json=body)
    assert res.status_code == 409  # açıkça verilen çakışan numara -> 409 Conflict
    assert "zaten kayıtlı" in res.json()["detail"]


def test_pqr_list_filters_by_project_status_and_doc_status():
    pid, code = _create_project()
    sfx = _suffix()
    data = client.post("/api/pqr/register", json={
        "project_id": pid,
        "pwps": _pwps_payload(f"pWPS-FLT-{sfx}"),
        "pqr": _pqr_payload(f"PQR-FLT-{sfx}"),
    }).json()

    rows = client.get(f"/api/pqr/list?project_id={pid}").json()
    assert any(r["pqr_number"] == data["pqr_number"] for r in rows)
    assert all(r["project_id"] == pid for r in rows)

    reg_rows = client.get(f"/api/pqr/list?project_id={pid}&status=REGISTERED").json()
    assert all(r["status"] == "REGISTERED" for r in reg_rows)

    eksik_rows = client.get(f"/api/pqr/list?project_id={pid}&doc_status=EKSIK").json()
    assert any(r["pqr_number"] == data["pqr_number"] for r in eksik_rows)

    tam_rows = client.get(f"/api/pqr/list?project_id={pid}&doc_status=TAM").json()
    assert all(r["pqr_number"] != data["pqr_number"] for r in tam_rows)


def test_pqr_export_csv_and_xlsx():
    pid, code = _create_project()
    sfx = _suffix()
    client.post("/api/pqr/register", json={
        "project_id": pid,
        "pwps": _pwps_payload(f"pWPS-EXP-{sfx}"),
        "pqr": _pqr_payload(f"PQR-EXP-{sfx}"),
    })

    csv_res = client.get(f"/api/pqr/export?project_id={pid}&fmt=csv")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    text = csv_res.content.decode("utf-8-sig")
    assert "PQR No" in text and f"PQR-EXP-{sfx}" in text and code in text

    xlsx_res = client.get(f"/api/pqr/export?project_id={pid}&fmt=xlsx")
    assert xlsx_res.status_code == 200
    assert "spreadsheetml" in xlsx_res.headers["content-type"]
    assert len(xlsx_res.content) > 0


def test_missing_documents_tracking_lists_registered_without_reports():
    pid, _ = _create_project()
    sfx = _suffix()
    data = client.post("/api/pqr/register", json={
        "project_id": pid,
        "pwps": _pwps_payload(f"pWPS-MIS-{sfx}"),
        "pqr": _pqr_payload(f"PQR-MIS-{sfx}"),
    }).json()

    res = client.get(f"/api/pqr/missing-documents?project_id={pid}")
    assert res.status_code == 200
    body = res.json()
    assert body["count"] >= 1
    assert any(item["pqr_number"] == data["pqr_number"] for item in body["items"])


def test_pqr_list_pagination_limit_and_offset():
    pid, _ = _create_project()
    numbers = set()
    for _ in range(3):
        sfx = _suffix()
        data = client.post("/api/pqr/register", json={
            "project_id": pid,
            "pwps": _pwps_payload(f"pWPS-PG-{sfx}"),
            "pqr": _pqr_payload(f"PQR-PG-{sfx}"),
        }).json()
        numbers.add(data["pqr_number"])

    page1 = client.get(f"/api/pqr/list?project_id={pid}&limit=2&offset=0").json()
    assert len(page1) == 2
    page2 = client.get(f"/api/pqr/list?project_id={pid}&limit=2&offset=2").json()
    assert len(page2) == 1

    page1_nums = {r["pqr_number"] for r in page1}
    page2_nums = {r["pqr_number"] for r in page2}
    assert page1_nums | page2_nums == numbers
    assert page1_nums & page2_nums == set()

    # Geçersiz değerler güvenli varsayılanlara düşer
    fallback = client.get(f"/api/pqr/list?project_id={pid}&limit=abc&offset=-5").json()
    assert isinstance(fallback, list) and len(fallback) == 3


def test_legacy_save_endpoint_still_works_without_project():
    sfx = _suffix()
    pqr_number = f"PQR-LEG-{sfx}"
    res = client.post("/api/pqr/save", json=_pqr_payload(pqr_number))
    assert res.status_code == 200
    assert res.json()["success"] is True
    row = client.get(f"/api/pqr/{pqr_number}").json()
    assert row["pqr_number"] == pqr_number
    assert row["project_id"] is None


def test_audit_records_project_id_and_document_integrity_warning():
    pid, _ = _create_project()
    sfx = _suffix()
    reg = client.post("/api/pqr/register", json={
        "project_id": pid,
        "pwps": _pwps_payload(f"pWPS-AUD-{sfx}"),
        "pqr": _pqr_payload(f"PQR-AUD-{sfx}"),
    }).json()

    audit_number = f"AUD-TST-{sfx}"
    res = client.post("/api/audit/run", json={
        "audit_number": audit_number,
        "project_id": pid,
        "pqr_data": {
            "id": reg["pqr_id"],
            "pqr_number": reg["pqr_number"],
            "standard": "API 1104",
            "application_method": "manual",
            "base_metal_1": "X52",
            "wall_thickness_mm": 8.18,
            "position": "5G",
            "welding_process": "SMAW",
        },
        "wps_data": {
            "doc_number": "WPS-PROD-TST",
            "standard": "API 1104",
            "application_method": "manual",
            "base_metal_1": "X52",
            "wall_thickness_mm": 8.18,
            "position": "5G",
            "welding_process": "SMAW",
        },
    })
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["document_integrity"]["status"] == "EKSIK"
    assert any("Belge Bütünlüğü" in i["parameter"] for i in body["audit_items"])

    audits = client.get(f"/api/audit/list?project_id={pid}").json()
    assert any(a["audit_number"] == audit_number for a in audits)


def test_register_persists_layer_settings():
    pid, _ = _create_project()
    pwps = _pwps_payload(f"pWPS-LS-{_suffix()}")
    pwps.update({"bead_dia_factor": 3.0, "max_bead_width_mm": 16.0, "min_bead_width_mm": 6.0})
    res = client.post("/api/pqr/register", json={
        "project_id": pid,
        "pwps": pwps,
        "pqr": _pqr_payload(f"PQR-LS-{_suffix()}"),
    })
    assert res.status_code == 200, res.text
    data = res.json()
    g = client.get(f"/api/pwps/{data['pwps_id']}").json()
    assert g["layer_settings"] == {
        "bead_dia_factor": 3.0,
        "max_bead_width_mm": 16.0,
        "min_bead_width_mm": 6.0,
    }
    client.delete(f"/api/projects/{pid}")


def test_hot_tap_fitting_and_view_persist_for_pdf():
    """PQR PDF doğru 2D kesiti seçebilmek için fitting/view kalıcı olmalı."""
    from backend.engines.pdf.drawings import _hot_tap_2d_kind
    pid, _ = _create_project()

    # Tip A reinforcing sleeve: yalnız boyuna alın (groove) — çevresel fillet yok
    pqr1 = _pqr_payload(f"PQR-HT-A-{_suffix()}")
    pqr1.update({"manufacturing_type": "hot_tap", "hot_tap_fitting": "reinforcing_sleeve",
                 "hot_tap_view": "longitudinal"})
    r1 = client.post("/api/pqr/register", json={
        "project_id": pid, "pwps": _pwps_payload(f"pWPS-HT-A-{_suffix()}"), "pqr": pqr1})
    assert r1.status_code == 200, r1.text
    got1 = client.get(f"/api/pqr/{r1.json()['pqr_id']}").json()
    assert got1.get("hot_tap_fitting") == "reinforcing_sleeve"
    assert got1.get("hot_tap_view") == "longitudinal"
    assert _hot_tap_2d_kind(got1) == "groove"

    # Saddle + longitudinal = iç köşe (boğaz) fillet
    pqr2 = _pqr_payload(f"PQR-HT-S-{_suffix()}")
    pqr2.update({"manufacturing_type": "hot_tap", "hot_tap_fitting": "saddle",
                 "hot_tap_view": "longitudinal"})
    r2 = client.post("/api/pqr/register", json={
        "project_id": pid, "pwps": _pwps_payload(f"pWPS-HT-S-{_suffix()}"), "pqr": pqr2})
    assert r2.status_code == 200, r2.text
    got2 = client.get(f"/api/pqr/{r2.json()['pqr_id']}").json()
    assert _hot_tap_2d_kind(got2) == "pad_inner_fillet"
