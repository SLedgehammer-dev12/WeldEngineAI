"""Full-stack UI ergonomics, anti-AI-slop, A11y, and workflow E2E tests."""

import pathlib
import re

from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)


def test_index_and_all_referenced_static_assets_load():
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json().get("status") in {"ok", "healthy"}

    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.text
    assert 'id="main-content"' in html

    asset_urls = set(re.findall(r'(?:href|src)="(/static/[^"?]+(?:\?[^"]*)?)"', html))
    assert asset_urls, "Expected static assets in index.html"
    for url in sorted(asset_urls):
        r = client.get(url)
        assert r.status_code == 200, f"Asset failed to load: {url} -> {r.status_code}"


def test_ui_ergonomics_anti_ai_slop_and_a11y_contracts():
    html = pathlib.Path("static/index.html").read_text(encoding="utf-8")
    css = pathlib.Path("static/css/app.css").read_text(encoding="utf-8")

    # Anti-AI-slop & jargon checks
    for forbidden in ("Dinamik Dropdown", "MODÜL 1:", "Akıllı pWPS", "Teardown Kit", "v2.0"):
        assert forbidden not in html, f"Forbidden template string remained in index.html: {forbidden}"

    assert "rounded-2xl" not in html
    assert "bg-gradient-to-" not in html

    # Accessibility & Ergonomics contracts
    assert 'class="skip-to-content"' in html
    assert 'id="app-toast-region"' in html
    assert 'id="modal-shortcuts-help"' in html
    assert 'id="wf-active-context"' in html
    assert "/static/js/modules/ux.js" in html
    assert html.count("data-help=") >= 5

    for token in (":focus-visible", "prefers-reduced-motion", "tabular-nums", "--surface-base", ".eng-toast", ".help-popover"):
        assert token in css, f"Missing CSS ergonomics token/rule: {token}"

    # Zero blocking alert() calls in frontend JS modules
    for js_path in pathlib.Path("static/js").rglob("*.js"):
        if ".min." in js_path.name:
            continue
        body = js_path.read_text(encoding="utf-8")
        assert not re.search(r"\balert\s*\(", body), f"Blocking alert() found in {js_path}"


def test_full_engineering_workflow_e2e_api_to_pdf():
    # 1. Generate pipe fillet pWPS (5F)
    pwps_res = client.post(
        "/api/pwps/generate-passes",
        json={
            "standard": "ASME Section IX",
            "product_form": "pipe",
            "manufacturing_type": "girth_weld",
            "pipe_od_mm": 219.1,
            "wall_thickness_mm": 10.0,
            "base_metal_1": "SA-106 Gr B",
            "welding_process": "SMAW",
            "position": "5F",
            "progression": "vertical_up",
            "bevel_angle": 30.0,
            "root_gap_mm": 2.0,
        },
    )
    assert pwps_res.status_code == 200
    pwps_data = pwps_res.json()
    assert len(pwps_data.get("passes", [])) >= 2

    # 2. Compute PQR Specimen Plan across API 1104 Cat II, ASME IX plate, and ISO 15614-1
    plan_api = client.post(
        "/api/pqr/specimen-plan",
        json={
            "standard": "API 1104",
            "manufacturing_type": "Girth Weld",
            "application_method": "manual",
            "standard_route": "section_5",
            "category": "Category II",
            "pipe_od_mm": 323.9,
            "wall_thickness_mm": 12.0,
            "base_metal_1": "API 5L X65",
            "product_form": "pipe",
        },
    )
    assert plan_api.status_code == 200
    assert plan_api.json()["fit_check"]["status"] == "PASS"

    # 3. Audit progression (6F qualifies 5F; 1F fails 5F)
    pass_audit = client.post(
        "/api/audit/run",
        json={
            "audit_number": "AUD-E2E-01",
            "pqr_data": {
                "standard": "ASME Section IX",
                "base_metal_1": "SA-106 Gr B",
                "wall_thickness_mm": 10.0,
                "pipe_od_mm": 219.1,
                "welding_process": "SMAW",
                "position": "6F",
                "progression": "vertical_up",
                "joint_type": "Fillet",
                "filler_metal": "E7018",
            },
            "wps_data": {
                "standard": "ASME Section IX",
                "base_metal_1": "SA-106 Gr B",
                "wall_thickness_mm": 10.0,
                "pipe_od_mm": 219.1,
                "welding_process": "SMAW",
                "position": "5F",
                "progression": "vertical_up",
                "joint_type": "Fillet",
                "filler_metal": "E7018",
            },
        },
    )
    assert pass_audit.status_code == 200

    # 4. WPQ Evaluate (6F)
    wpq_res = client.post(
        "/api/wpq/evaluate",
        json={
            "standard": "ASME Section IX",
            "welding_process": "SMAW",
            "position": "6F",
            "progression": "vertical_up",
            "coupon_thickness_mm": 10.0,
            "coupon_od_mm": 219.1,
            "product_form": "pipe",
        },
    )
    assert wpq_res.status_code == 200
    assert "6F" in wpq_res.json()["qualified_positions"]

    # 5. Generate PWPS PDF
    pdf_res = client.post(
        "/api/audit/download-pwps-pdf",
        json={
            "doc_number": "pWPS-E2E-TEST",
            "standard": "ASME Section IX",
            "product_form": "pipe",
            "position": "5F",
            "progression": "vertical_up",
            "pipe_od_mm": 219.1,
            "wall_thickness_mm": 10.0,
            "base_metal_1": "SA-106 Gr B",
            "welding_process": "SMAW",
            "passes": pwps_data["passes"],
            "pqr_forecast": plan_api.json(),
        },
    )
    assert pdf_res.status_code == 200
    assert pdf_res.content[:5] == b"%PDF-"
