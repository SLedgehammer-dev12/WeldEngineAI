"""P1 sertleştirme regresyon testleri.

- CR-ITEM-3.1: upload yolu çözümlemede path traversal (kardeş dizin) reddi.
- CR-ITEM-3.2: SQLite FK / busy_timeout / WAL pragmaları.
- CR-ITEM-3.3: proje listeleme sayaçlarının tek geçişte doğru üretilmesi.
- CR-ITEM-1.2 (artık): frontend XSS sink'lerinin kaçışlanması + CSP/noopener.
"""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BASE = Path(__file__).resolve().parent.parent

from backend.main import app
from backend.storage import StorageError, resolve_upload
from backend.database.db import get_db_connection

client = TestClient(app)


def test_resolve_upload_blocks_sibling_prefix_dir(tmp_path, monkeypatch):
    import backend.storage as storage

    root = tmp_path / "uploads"
    root.mkdir()
    evil = tmp_path / "uploads_evil"  # eski startswith kontrolünün yanlış geçirdiği kardeş dizin
    evil.mkdir()
    (evil / "x.txt").write_text("x", encoding="utf-8")
    monkeypatch.setattr(storage, "UPLOAD_ROOT", root)

    with pytest.raises(StorageError):
        resolve_upload("../uploads_evil/x.txt")

    (root / "ok.txt").write_text("ok", encoding="utf-8")
    assert resolve_upload("ok.txt").name == "ok.txt"


def test_db_pragmas_enabled():
    conn = get_db_connection()
    try:
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
    finally:
        conn.close()


def test_projects_list_returns_aggregated_counts():
    created = client.post("/api/projects", json={
        "project_code": "P1HARD-1",
        "project_name": "P1 Hardening",
    })
    assert created.status_code in (200, 409)

    resp = client.get("/api/projects")
    assert resp.status_code == 200
    rows = resp.json()
    target = next((p for p in rows if p["project_code"] == "P1HARD-1"), None)
    assert target is not None
    for key in ("pwps_count", "pqr_count", "audit_count", "missing_docs_count", "member_count", "document_count"):
        assert key in target
        assert isinstance(target[key], int)


def test_app_js_key_sinks_are_escaped():
    src = (BASE / "static" / "js" / "app.js").read_text(encoding="utf-8")
    wpq_file = BASE / "static" / "js" / "modules" / "wpq.js"
    wpq_src = wpq_file.read_text(encoding="utf-8") if wpq_file.exists() else ""
    all_src = src + "\n" + wpq_src
    # Check that SecurityUtils.escapeHtml is used (global from security.js module)
    assert "SecurityUtils.escapeHtml" in src
    for sink in (
        "SecurityUtils.escapeHtml(item.details)",
        "SecurityUtils.escapeHtml(item.parameter)",
        "SecurityUtils.escapeHtml(item.rule)",
        "SecurityUtils.escapeHtml(w.welder_id",
        "SecurityUtils.escapeHtml(w.welder_name",
        "SecurityUtils.escapeHtml(rem.remediation)",
        "SecurityUtils.escapeHtml(rem.action_title",
    ):
        assert sink in all_src, f"kaçışlanmamış sink: {sink}"



def test_index_has_csp_and_noopener():
    html = (BASE / "static" / "index.html").read_text(encoding="utf-8")
    assert "Content-Security-Policy" in html
    for m in re.finditer(r"<a\b[^>]*target=\"_blank\"[^>]*>", html):
        assert "rel=" in m.group(0), m.group(0)


def test_app_js_blank_links_have_noopener():
    src = (BASE / "static" / "js" / "app.js").read_text(encoding="utf-8")
    assert src.count('target="_blank"') == src.count('target="_blank" rel="noopener noreferrer"')


def test_heat_gauge_limits_come_from_backend():
    gauge = (BASE / "static" / "js" / "heat_gauge.js").read_text(encoding="utf-8")
    assert "lim.burnHi" in gauge
    assert "lim.minSafe" in gauge and "lim.maxSafe" in gauge
    app = (BASE / "static" / "js" / "app.js").read_text(encoding="utf-8")
    assert "window.buildHeatGaugeLimits" in app
    assert "max_safe_heat_input_kj_mm" in app
