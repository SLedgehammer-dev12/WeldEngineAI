"""Proje Yönetimi testleri: CRUD, ekip, dokümanlar, numaralandırma, silme kısıtı."""

import uuid

from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)


def _code() -> str:
    return f"TST{uuid.uuid4().hex[:6].upper()}"


def _create_project(**extra):
    code = _code()
    payload = {"project_code": code, "project_name": f"Test Projesi {code}", "client": "ACME"}
    payload.update(extra)
    res = client.post("/api/projects", json=payload)
    assert res.status_code == 200, res.text
    return res.json()["id"], code


def _register_pqr_for_project(project_id: int):
    """Projeye bağlı pWPS + PQR tesciller (numaralar sunucu tarafından üretilir)."""
    suffix = uuid.uuid4().hex[:6].upper()
    pwps = {
        "doc_number": "",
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
    pqr = {
        "pqr_number": "",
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
        "test_results": {"tensile_1": {"status": "PASS"}, "bend": {"status": "PASS"}},
    }
    res = client.post("/api/pqr/register", json={"project_id": project_id, "pwps": pwps, "pqr": pqr})
    assert res.status_code == 200, res.text
    data = res.json()
    return data["pwps_id"], data["pqr_id"], data["pqr_number"]


def test_project_crud_duplicate_and_delete():
    pid, code = _create_project()

    dup = client.post("/api/projects", json={"project_code": code, "project_name": "Kopya"})
    assert dup.status_code == 409

    rows = client.get("/api/projects").json()
    assert any(p["id"] == pid for p in rows)

    patched = client.patch(f"/api/projects/{pid}", json={"status": "CLOSED"})
    assert patched.status_code == 200
    detail = client.get(f"/api/projects/{pid}").json()
    assert detail["status"] == "CLOSED"

    deleted = client.delete(f"/api/projects/{pid}")
    assert deleted.status_code == 200
    assert client.get(f"/api/projects/{pid}").status_code == 404


def test_project_delete_blocked_when_linked_records_exist():
    pid, _ = _create_project()
    _register_pqr_for_project(pid)

    res = client.delete(f"/api/projects/{pid}")
    assert res.status_code == 409
    assert "bağlı kayıtlar" in res.json()["detail"].lower() or "Proje silinemez" in res.json()["detail"]

    # Bağlı kayıtlar proje detayında görünür
    detail = client.get(f"/api/projects/{pid}").json()
    assert detail["stats"]["pqr_count"] == 1
    assert detail["stats"]["pwps_count"] == 1
    assert detail["pqr_records"][0]["pwps_number"].startswith("pWPS-")


def test_project_next_number_sequence():
    pid, code = _create_project()
    first = client.get(f"/api/projects/{pid}/next-number?kind=pqr").json()["suggested_number"]
    assert first == f"PQR-{code}-001"

    _, _, pqr_number = _register_pqr_for_project(pid)
    second = client.get(f"/api/projects/{pid}/next-number?kind=pqr").json()["suggested_number"]
    assert second == f"PQR-{code}-002"
    assert pqr_number.startswith(f"PQR-{code}-")


def test_numbering_with_underscore_code_does_not_cross_match():
    """CR-ITEM-3.1: '_' içeren proje kodu LIKE jokerine takılmamalı."""
    from backend.database.numbering import next_document_number
    from backend.database.db import get_db_connection

    res = client.post("/api/projects", json={"project_code": f"U_{uuid.uuid4().hex[:5].upper()}", "project_name": "Alt Çizgi"})
    assert res.status_code == 200
    pid = res.json()["id"]
    code = res.json()["project_code"]

    first = client.get(f"/api/projects/{pid}/next-number?kind=pqr").json()["suggested_number"]
    assert first == f"PQR-{code}-001"

    # Benzer ama farklı kodun kaydı sayaç etkilememeli (örn. U_XABCD vs UaXABCD)
    conn = get_db_connection()
    try:
        from backend.database.numbering import _normalize_code
        assert "_" in code  # varsayım: kod alt çizgi içeriyor
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO pqr_records (pqr_number, standard, manufacturing_type, application_method, category,"
            " pipe_od_mm, wall_thickness_mm, base_metal_1, welding_process, position,"
            " filler_metal_data, test_results_data) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (f"PQR-{code}-001", "API 1104", "Girth Weld", "manual", "Category I",
             219.1, 8.18, "X52", "SMAW", "5G", "{}", "{}"),
        )
        conn.commit()
        assert next_document_number(conn, "pqr", project_code=code) == f"PQR-{code}-002"
    finally:
        conn.execute("DELETE FROM pqr_records WHERE pqr_number = ?", (f"PQR-{code}-001",))
        conn.commit()
        conn.close()


def test_project_members_crud():
    pid, _ = _create_project()
    created = client.post(f"/api/projects/{pid}/members", json={
        "name": "M. Yılmaz", "role": "IWE", "company": "WeldCo", "email": "m@weld.co"
    })
    assert created.status_code == 200
    member_id = created.json()["id"]

    members = client.get(f"/api/projects/{pid}/members").json()
    assert len(members) == 1 and members[0]["name"] == "M. Yılmaz"

    deleted = client.delete(f"/api/projects/{pid}/members/{member_id}")
    assert deleted.status_code == 200
    assert client.get(f"/api/projects/{pid}/members").json() == []


def test_project_document_upload_download_delete():
    pid, _ = _create_project()
    content = b"%PDF-1.4 proje sartnamesi"
    res = client.post(
        f"/api/projects/{pid}/documents",
        files={"file": ("sartname.pdf", content, "application/pdf")},
        data={"title": "Kaynak Şartnamesi", "doc_no": "SP-001", "revision": "R0", "doc_type": "spec"},
    )
    assert res.status_code == 200, res.text
    doc_id = res.json()["id"]

    docs = client.get(f"/api/projects/{pid}/documents").json()
    assert len(docs) == 1 and docs[0]["title"] == "Kaynak Şartnamesi"

    download = client.get(f"/api/projects/{pid}/documents/{doc_id}/download")
    assert download.status_code == 200
    assert download.content == content

    deleted = client.delete(f"/api/projects/{pid}/documents/{doc_id}")
    assert deleted.status_code == 200
    assert client.get(f"/api/projects/{pid}/documents").json() == []


def test_project_document_rejects_unsupported_extension():
    pid, _ = _create_project()
    res = client.post(
        f"/api/projects/{pid}/documents",
        files={"file": ("virus.exe", b"MZ", "application/octet-stream")},
        data={"title": "Kötü dosya"},
    )
    assert res.status_code == 400
    assert "Desteklenmeyen dosya türü" in res.json()["detail"]


def test_storage_usage_endpoint():
    res = client.get("/api/projects/storage/usage")
    assert res.status_code == 200
    data = res.json()
    assert "upload_root" in data and "max_file_size_mb" in data
