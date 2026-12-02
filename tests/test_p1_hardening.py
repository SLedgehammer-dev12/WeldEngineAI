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


def _read_app_and_modules() -> str:
    src = (BASE / "static" / "js" / "app.js").read_text(encoding="utf-8")
    mod_dir = BASE / "static" / "js" / "modules"
    mods = "\n".join(p.read_text(encoding="utf-8") for p in sorted(mod_dir.glob("*.js")))
    return src + "\n" + mods


def test_app_js_key_sinks_are_escaped():
    all_src = _read_app_and_modules()
    assert "SecurityUtils.escapeHtml" in all_src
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
    src = _read_app_and_modules()
    assert src.count('target="_blank"') == src.count('target="_blank" rel="noopener noreferrer"')


def test_heat_gauge_limits_come_from_backend():
    gauge = (BASE / "static" / "js" / "heat_gauge.js").read_text(encoding="utf-8")
    assert "lim.burnHi" in gauge
    assert "lim.minSafe" in gauge and "lim.maxSafe" in gauge
    app = (BASE / "static" / "js" / "app.js").read_text(encoding="utf-8")
    assert "window.buildHeatGaugeLimits" in app
    assert "max_safe_heat_input_kj_mm" in app


# --- CR review: PDF çift XML-kaçışlama ve CSV/Excel formül enjeksiyonu ---

def test_pdf_wrapper_does_not_double_escape(monkeypatch):
    """pdf_engine sarmalayıcıları _sanitize_tree'yi tekrar uygulamamalı (iç modül bir kez yapar)."""
    import backend.engines.pdf_engine as pe
    captured = {}

    def fake(pwps_data):
        captured.update(pwps_data)
        return b""

    monkeypatch.setattr(pe, "_generate_api1104_pwps_pdf", fake)
    pe.generate_api1104_pwps_pdf({"company": "A & B"})
    # Sarmalayıcı ham değeri geçirir; tek kaçışlama iç generator'da olur.
    assert captured["company"] == "A & B"


def test_pqr_export_neutralizes_formula_injection():
    import io
    from backend.engines.pqr.export import (
        _safe_cell, generate_pqr_csv_bytes, generate_pqr_xlsx_bytes,
    )
    assert _safe_cell("=HYPERLINK(1)") == "'=HYPERLINK(1)"
    assert _safe_cell("+cmd") == "'+cmd"
    assert _safe_cell("@cmd") == "'@cmd"
    assert _safe_cell("-5") == "-5"          # sayısal değer korunur
    assert _safe_cell("-cmd") == "'-cmd"

    csv_text = generate_pqr_csv_bytes([{"pqr_number": "=1+1"}]).decode("utf-8-sig")
    assert "'=1+1" in csv_text

    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(generate_pqr_xlsx_bytes([{"pqr_number": "=1+1"}])))
    assert wb.active["A2"].value == "'=1+1"


def test_pwps_ui_wires_c33_and_renders_validity_warnings():
    src = (BASE / "static" / "js" / "app.js").read_text(encoding="utf-8")
    assert "is_multi_pass:" in src
    assert "en.validity_warnings" in src
    assert "SecurityUtils.escapeHtml(w)" in src


def test_docs_and_openapi_disabled_when_api_key_set():
    """Prod/API-key modunda /docs ve /openapi.json kapatılmalı (keşif yüzeyi)."""
    import subprocess
    import sys
    code = (
        "import os;os.environ['WPS_API_KEY']='test-key';"
        "from backend.main import app;"
        "print(app.openapi_url, app.docs_url, app.redoc_url)"
    )
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, cwd=str(BASE)
    )
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "None None None"


def test_scripts_deferred_and_lucide_initialized_after_dom():
    import re
    html = (BASE / "static" / "index.html").read_text(encoding="utf-8")
    tags = re.findall(r'<script src="[^"]*static/(?:js|vendor)/[^"]*"[^>]*>', html)
    assert tags and all("defer" in t for t in tags), tags
    assert "DOMContentLoaded" in html and "lucide.createIcons" in html


def test_pwps_calculation_is_debounced():
    src = (BASE / "static" / "js" / "app.js").read_text(encoding="utf-8")
    assert "async function _runPWPSCalculation" in src
    assert "setTimeout(_runPWPSCalculation" in src


def test_static_assets_cached_immutably_home_not_cached():
    c = TestClient(app)
    versioned = c.get("/static/js/app.js?v=1")
    assert versioned.status_code == 200
    assert "immutable" in versioned.headers.get("cache-control", "")
    unversioned = c.get("/static/js/joint_simulator.js")
    assert "immutable" not in unversioned.headers.get("cache-control", "")
    home = c.get("/")
    assert home.status_code == 200
    assert "no-store" in home.headers.get("cache-control", "")


def test_3d_animate_loops_pause_when_hidden_or_collapsed():
    for name in ("pipe_3d.js", "position_3d.js", "pqr_forecast_3d.js"):
        src = (BASE / "static" / "js" / name).read_text(encoding="utf-8")
        assert "if (document.hidden) return;" in src, name
        assert "clientWidth === 0" in src, name


def test_form_labels_and_modal_a11y():
    html = (BASE / "static" / "index.html").read_text(encoding="utf-8")
    # Her modal role=dialog taşımalı
    assert html.count("fixed inset-0") == html.count('role="dialog" aria-modal="true"')
    src = (BASE / "static" / "js" / "app.js").read_text(encoding="utf-8")
    assert "associateFormLabels" in src and "label:not([for])" in src
    assert "label.htmlFor = control.id" in src
    assert 'e.key !== "Escape"' in src


# --- 10 döngü otomatik iyileştirme regresyonları ---

def test_modal_focus_trap_and_aria_live():
    src = (BASE / "static" / "js" / "app.js").read_text(encoding="utf-8")
    assert "setupModalFocusTrap" in src
    assert "MutationObserver" in src
    assert "e.key !== \"Tab\"" in src
    html = (BASE / "static" / "index.html").read_text(encoding="utf-8")
    assert 'id="pwps-thermal-rationale" aria-live="polite"' in html


def test_csp_header_and_origin_guard():
    from fastapi.testclient import TestClient
    c = TestClient(app)
    r = c.get("/health")
    assert "frame-ancestors 'none'" in r.headers.get("content-security-policy", "")
    # Yabancı Origin → 403; same-origin → engellenmez
    bad = c.post("/api/audit/run", json={}, headers={"Origin": "http://evil.example"})
    assert bad.status_code == 403
    good = c.post("/api/audit/run", json={}, headers={"Origin": "http://testserver"})
    assert good.status_code != 403


def test_rate_limiter_default_off_and_threshold():
    import backend.main as m
    old = m._RATE_LIMIT_PER_MIN
    try:
        m._RATE_LIMIT_PER_MIN = 0
        assert m._rate_limited("k") is False
        m._RATE_LIMIT_PER_MIN = 2
        m._rate_buckets.clear()
        assert m._rate_limited("k2") is False
        assert m._rate_limited("k2") is False
        assert m._rate_limited("k2") is True
    finally:
        m._RATE_LIMIT_PER_MIN = old
        m._rate_buckets.clear()


def test_thermal_fetch_aborts_previous_request():
    src = (BASE / "static" / "js" / "app.js").read_text(encoding="utf-8")
    assert "AbortController" in src
    assert "signal: state._thermalAbort.signal" in src
    assert 'e.name === "AbortError"' in src


def test_project_tabs_have_aria_roles():
    html = (BASE / "static" / "index.html").read_text(encoding="utf-8")
    assert 'role="tablist"' in html
    assert html.count('role="tab"') >= 6
    src = _read_app_and_modules()
    assert 'btn.setAttribute("aria-selected"' in src


def test_xss_sinks_escaped_for_status_and_svg_titles():
    app_src = _read_app_and_modules()
    assert "SecurityUtils.escapeHtml(status" in app_src
    sim = (BASE / "static" / "js" / "joint_simulator.js").read_text(encoding="utf-8")
    assert "_esc(p.pass_name)" in sim and "_esc(p.filler_metal)" in sim


def test_origin_guard_full_scheme_match_and_early_headers():
    from fastapi.testclient import TestClient
    c = TestClient(app)
    # aynı host ama farklı scheme → 403
    assert c.post("/api/audit/run", json={}, headers={"Origin": "https://testserver"}).status_code == 403
    assert c.post("/api/audit/run", json={}, headers={"Origin": "null"}).status_code == 403
    assert c.post("/api/audit/run", json={}, headers={"Origin": "http://testserver"}).status_code != 403
    # erken dönen 403 yanıtı da güvenlik başlıklarını taşır
    bad = c.post("/api/audit/run", json={}, headers={"Origin": "http://evil.example"})
    assert bad.status_code == 403
    assert bad.headers.get("x-frame-options") == "DENY"
    assert "frame-ancestors 'none'" in bad.headers.get("content-security-policy", "")


def test_trusted_host_rejects_unknown_host():
    from fastapi.testclient import TestClient
    c = TestClient(app)
    assert c.get("/health", headers={"Host": "evil.example"}).status_code == 400
    assert c.get("/health", headers={"Host": "testserver"}).status_code == 200


def test_rate_limit_returns_retry_after():
    import backend.main as m
    from fastapi.testclient import TestClient
    old = m._RATE_LIMIT_PER_MIN
    try:
        m._RATE_LIMIT_PER_MIN = 1
        m._rate_buckets.clear()
        c = TestClient(app)
        assert c.get("/api/projects").status_code == 200
        limited = c.get("/api/projects")
        assert limited.status_code == 429
        assert limited.headers.get("retry-after") == "60"
    finally:
        m._RATE_LIMIT_PER_MIN = old
        m._rate_buckets.clear()


def test_origin_guard_ignores_spoofed_forwarded_host_unless_trusted(monkeypatch):
    from fastapi.testclient import TestClient
    c = TestClient(app)
    monkeypatch.delenv("WPS_TRUST_PROXY", raising=False)
    spoofed = c.post(
        "/api/audit/run",
        json={},
        headers={
            "Origin": "https://evil.example",
            "X-Forwarded-Proto": "https",
            "X-Forwarded-Host": "evil.example",
        },
    )
    assert spoofed.status_code == 403

    monkeypatch.setenv("WPS_TRUST_PROXY", "1")
    proxied = c.post(
        "/api/audit/run",
        json={},
        headers={
            "Origin": "https://proxy.example",
            "X-Forwarded-Proto": "https",
            "X-Forwarded-Host": "proxy.example",
        },
    )
    assert proxied.status_code != 403


def test_run_migrations_creates_missing_parent_dir(tmp_path, monkeypatch):
    import backend.database.db as dbmod
    import backend.database.migrate as mig

    target_db = tmp_path / "missing_app_support" / "WeldEngineAI" / "wps_platform.db"
    monkeypatch.setattr(dbmod, "DB_PATH", target_db)
    monkeypatch.setattr(mig, "DB_PATH", target_db)
    assert not target_db.parent.exists()
    assert mig.run_migrations() is True
    assert target_db.parent.is_dir()
    assert target_db.is_file()
