"""PQR kanıt belgesi (test sonuç raporu) testleri: yükleme, kontrol listesi,
soft-delete, sürüm zinciri, indirme ve doğrulamalar."""

import uuid

from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)


def _suffix() -> str:
    return uuid.uuid4().hex[:6].upper()


def _register_pqr():
    sfx = _suffix()
    pwps = {
        "doc_number": f"pWPS-DOC-{sfx}",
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
        "pqr_number": f"PQR-DOC-{sfx}",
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
    res = client.post("/api/pqr/register", json={"pwps": pwps, "pqr": pqr})
    assert res.status_code == 200, res.text
    return res.json()["pqr_id"]


def _upload(pqr_id, doc_type="tensile", filename="rapor.pdf", content=b"%PDF-1.4 rapor", **data):
    payload = {"doc_type": doc_type, "uploaded_by": "Test Mühendisi"}
    payload.update(data)
    return client.post(
        f"/api/pqr/{pqr_id}/documents",
        files={"file": (filename, content, "application/pdf")},
        data=payload,
    )


def test_checklist_transitions_eksik_kismi_tam_and_back():
    pqr_id = _register_pqr()

    checklist = client.get(f"/api/pqr/{pqr_id}/documents/checklist").json()
    assert checklist["status"] == "EKSIK"
    assert set(checklist["missing"]) == {"tensile", "bend"}

    r1 = _upload(pqr_id, "tensile", "tensile_raporu.pdf")
    assert r1.status_code == 200 and r1.json()["document_status"] == "KISMI"

    r2 = _upload(pqr_id, "bend", "egme_raporu.pdf")
    assert r2.status_code == 200 and r2.json()["document_status"] == "TAM"

    checklist = client.get(f"/api/pqr/{pqr_id}/documents/checklist").json()
    assert checklist["status"] == "TAM" and checklist["missing"] == []
    assert checklist["doc_count"] == 2


def test_upload_rejects_invalid_doc_type_and_extension():
    pqr_id = _register_pqr()

    bad_type = _upload(pqr_id, "hacked_type", "rapor.pdf")
    assert bad_type.status_code == 400
    assert "Geçersiz belge türü" in bad_type.json()["detail"]

    bad_ext = _upload(pqr_id, "tensile", "kötü.exe", b"MZ")
    assert bad_ext.status_code == 400
    assert "Desteklenmeyen dosya türü" in bad_ext.json()["detail"]


def test_download_preview_and_soft_delete():
    pqr_id = _register_pqr()
    content = b"%PDF-1.4 tensile sonucu 540 MPa"
    doc_id = _upload(pqr_id, "tensile", "tensile.pdf", content).json()["id"]

    download = client.get(f"/api/pqr/{pqr_id}/documents/{doc_id}/download")
    assert download.status_code == 200
    assert download.content == content
    assert "attachment" in download.headers["content-disposition"]

    preview = client.get(f"/api/pqr/{pqr_id}/documents/{doc_id}/download?inline=true")
    assert preview.status_code == 200
    assert "inline" in preview.headers["content-disposition"]

    deleted = client.delete(
        f"/api/pqr/{pqr_id}/documents/{doc_id}?reason=Yanlış%20dosya&deleted_by=QC"
    )
    assert deleted.status_code == 200
    assert deleted.json()["document_status"] == "EKSIK"

    # Silinen belge indirilemez (410 Gone)
    assert client.get(f"/api/pqr/{pqr_id}/documents/{doc_id}/download").status_code == 410

    # Varsayılan listede görünmez, include_deleted=true ile künye görünür
    active = client.get(f"/api/pqr/{pqr_id}/documents").json()
    assert active == []
    all_docs = client.get(f"/api/pqr/{pqr_id}/documents?include_deleted=true").json()
    assert len(all_docs) == 1
    assert all_docs[0]["is_deleted"] == 1
    assert all_docs[0]["delete_reason"] == "Yanlış dosya"
    assert all_docs[0]["deleted_by"] == "QC"


def test_revision_chain_replaces_document_validation():
    pqr_id = _register_pqr()
    first_id = _upload(pqr_id, "tensile", "tensile_R0.pdf").json()["id"]

    # Aynı PQR'daki aktif belgenin revizyonu olarak yeni belge
    rev = _upload(
        pqr_id, "tensile", "tensile_R1.pdf",
        revision="R1", replaces_document_id=str(first_id),
    )
    assert rev.status_code == 200

    docs = client.get(f"/api/pqr/{pqr_id}/documents").json()
    new_doc = next(d for d in docs if d["revision"] == "R1")
    assert new_doc["replaces_document_id"] == first_id

    # Silinmiş belge revizyon kaynağı gösterilemez
    client.delete(f"/api/pqr/{pqr_id}/documents/{first_id}?reason=Revize%20edildi")
    invalid = _upload(
        pqr_id, "tensile", "tensile_R2.pdf",
        revision="R2", replaces_document_id=str(first_id),
    )
    assert invalid.status_code == 400
    assert "Silinmiş" in invalid.json()["detail"]

    # Başka PQR'ın belgesi revizyon kaynağı gösterilemez
    other_pqr = _register_pqr()
    other_doc = _upload(other_pqr, "bend", "bend.pdf").json()["id"]
    foreign = _upload(
        pqr_id, "bend", "bend_own.pdf",
        replaces_document_id=str(other_doc),
    )
    assert foreign.status_code == 400
    assert "bulunamadı" in foreign.json()["detail"]


def test_documents_for_unknown_pqr_return_404():
    assert client.get("/api/pqr/99999999/documents").status_code == 404
    assert client.post(
        "/api/pqr/99999999/documents",
        files={"file": ("rapor.pdf", b"%PDF", "application/pdf")},
        data={"doc_type": "tensile"},
    ).status_code == 404
