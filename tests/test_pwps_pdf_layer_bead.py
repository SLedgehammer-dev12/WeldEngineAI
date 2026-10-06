"""pWPS PDF çıktısında katman/bead (split-pass) verisi testleri."""

import io

import pytest

pypdf = pytest.importorskip("pypdf")

from backend.engines.pdf_engine import generate_api1104_pwps_pdf, generate_asme_qw482_pdf


def _pwps(standard: str) -> dict:
    return {
        "standard": standard,
        "product_form": "pipe",
        "welding_process": "SMAW",
        "pipe_od_mm": 219.1,
        "wall_thickness_mm": 20.0,
        "base_metal_1": "X52",
        "position": "5G",
        "application_method": "manual",
        "passes": [
            {"pass_name": "Kök Paso", "process": "SMAW", "filler_metal": "E6010",
             "diameter_mm": 3.2, "amperage": 90, "voltage": 22,
             "heat_input_kj_mm": 0.9, "pass_type": "root", "layer_index": 1, "bead_count": 1},
            {"pass_name": "Dolgu", "process": "SMAW", "filler_metal": "E7018",
             "diameter_mm": 3.2, "amperage": 120, "voltage": 24,
             "heat_input_kj_mm": 1.2, "pass_type": "fill", "layer_index": 2,
             "bead_count": 3, "bead_span_mm": 25.6},
        ],
    }


def _text(pdf: bytes) -> str:
    return "\n".join((p.extract_text() or "") for p in pypdf.PdfReader(io.BytesIO(pdf)).pages)


def test_api1104_pwps_pdf_includes_layer_and_bead():
    pdf = generate_api1104_pwps_pdf(_pwps("API 1104"))
    assert pdf[:4] == b"%PDF"
    txt = _text(pdf)
    assert "Katman" in txt
    assert "yan yana paso" in txt
    assert "L2" in txt


def test_asme_qw482_pwps_pdf_includes_layer_and_bead():
    pdf = generate_asme_qw482_pdf(_pwps("ASME IX"))
    assert pdf[:4] == b"%PDF"
    txt = _text(pdf)
    assert "Layer" in txt
    assert "L2" in txt
    assert "Split-Pass" in txt


def test_api1104_pwps_pdf_includes_layer_settings_note():
    d = _pwps("API 1104")
    d.update({"bead_dia_factor": 3.0, "max_bead_width_mm": 16.0,
              "min_bead_width_mm": 6.0, "target_layer_thickness_mm": 2.2,
              "max_layer_thickness_mm": 3.5})
    txt = _text(generate_api1104_pwps_pdf(d))
    assert "Katman/Paso Tasarım Varsayımları" in txt
    assert "elektrot" in txt


def test_asme_pwps_pdf_includes_layer_settings_note():
    d = _pwps("ASME IX")
    d.update({"layer_settings": {"bead_dia_factor": 3.0, "max_bead_width_mm": 16.0}})
    txt = _text(generate_asme_qw482_pdf(d))
    assert "Layer/Pass Design Assumptions" in txt


def test_layer_settings_note_absent_when_missing():
    txt = _text(generate_api1104_pwps_pdf(_pwps("API 1104")))
    assert "Tasarım Varsayımları" not in txt
