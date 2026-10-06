"""Denetim PDF raporunda katman/bead özeti testi."""

import io

import pytest

pypdf = pytest.importorskip("pypdf")

from backend.engines.pdf_engine import generate_audit_report_pdf


def test_audit_report_includes_layer_bead_summary():
    audit = {
        "overall_status": "APPROVED",
        "summary_text": "ONAYLANDI (PASS)",
        "audit_items": [
            {"parameter": "Tek/Çok Paso Değişimi (QW-410.9)", "rule": "ASME QW-410.9",
             "status": "PASS", "details": "Paso yapısı uyumlu."}
        ],
        "qualified_ranges": {"heat_input": "0.8 - 1.2 kJ/mm"},
    }
    wps = {
        "doc_number": "pWPS-1",
        "standard": "ASME IX",
        "base_metal_1": "SA-106",
        "passes": [
            {"pass_number": 1, "pass_type": "root", "layer_index": 1, "bead_count": 1},
            {"pass_number": 2, "pass_type": "fill", "layer_index": 2,
             "bead_count": 3, "bead_span_mm": 25.6},
        ],
    }
    pqr = {"pqr_number": "PQR-1", "standard": "ASME IX"}

    pdf = generate_audit_report_pdf(audit, wps, pqr)
    assert pdf[:4] == b"%PDF"
    txt = "\n".join((pg.extract_text() or "") for pg in pypdf.PdfReader(io.BytesIO(pdf)).pages)
    assert "Katman Yapısı" in txt
    assert "L2" in txt
    assert "Split-Pass" in txt


def test_audit_report_without_passes_has_no_layer_section():
    audit = {"summary_text": "x", "audit_items": [], "qualified_ranges": {}}
    pdf = generate_audit_report_pdf(audit, {"doc_number": "p"}, {"pqr_number": "q"})
    txt = "\n".join((pg.extract_text() or "") for pg in pypdf.PdfReader(io.BytesIO(pdf)).pages)
    assert "Katman Yapısı" not in txt
