"""
PDF Generation Engine using ReportLab
Coordinator and entry points for:
1. API 1104 Form-compatible WPS & PQR documents
2. ASME Section IX Form QW-482 / QW-483
3. Official WPS vs PQR Compliance Audit Certificate & Report
"""

from typing import Dict, Any, List, Optional
from reportlab.graphics.shapes import Drawing

# Modular subpackage imports
from backend.engines.pdf import (
    FONT_REGULAR,
    FONT_BOLD,
    _sanitize_tree,
    _safe_color,
    _doc_title,
    _to_color,
    _table_style_header_panel,
    _table_style_card_panel,
    _table_style_bordered_box,
    _layer_bead_annotation,
    _layer_settings_dict,
    _layer_settings_note,
    create_2d_weld_joint_drawing,
    _layout_kind,
    _clock_xy,
    _seam_lbl,
    create_pqr_specimen_clock_drawing,
    create_plate_specimen_layout_drawing,
    create_hot_tap_specimen_layout_drawing,
    create_repair_specimen_layout_drawing,
    create_pqr_specimen_layout_drawing,
    generate_audit_report_pdf as _generate_audit_report_pdf,
    generate_api1104_pwps_pdf as _generate_api1104_pwps_pdf,
    generate_asme_qw482_pdf as _generate_asme_qw482_pdf,
    generate_iso15609_wps_pdf as _generate_iso15609_wps_pdf,
    generate_pwps_pdf as _generate_pwps_pdf,
    generate_asme_qw483_pqr_pdf as _generate_asme_qw483_pqr_pdf,
    generate_api1104_pqr_pdf as _generate_api1104_pqr_pdf,
    generate_iso15614_wpqr_pdf as _generate_iso15614_wpqr_pdf,
    generate_pqr_pdf as _generate_pqr_pdf,
)


def generate_audit_report_pdf(audit_result: Dict[str, Any], wps_data: Dict[str, Any], pqr_data: Dict[str, Any]) -> bytes:
    """Produces a professional, high-contrast engineering audit report PDF."""
    audit_result = _sanitize_tree(audit_result)
    wps_data = _sanitize_tree(wps_data)
    pqr_data = _sanitize_tree(pqr_data)
    return _generate_audit_report_pdf(audit_result, wps_data, pqr_data)


def generate_api1104_pwps_pdf(pwps_data: Dict[str, Any]) -> bytes:
    """Produces official API Standard 1104 (22nd Edition) Welding Procedure Specification (WPS / pWPS)."""
    pwps_data = _sanitize_tree(pwps_data)
    return _generate_api1104_pwps_pdf(pwps_data)


def generate_asme_qw482_pdf(pwps_data: Dict[str, Any]) -> bytes:
    """Produces official ASME BPVC Section IX Form QW-482."""
    pwps_data = _sanitize_tree(pwps_data)
    return _generate_asme_qw482_pdf(pwps_data)


def generate_iso15609_wps_pdf(pwps_data: Dict[str, Any]) -> bytes:
    """Produces official EN ISO 15609-1:2019 Welding Procedure Specification (WPS / pWPS)."""
    pwps_data = _sanitize_tree(pwps_data)
    return _generate_iso15609_wps_pdf(pwps_data)


def generate_asme_qw483_pqr_pdf(pqr_data: Dict[str, Any]) -> bytes:
    """Generates authentic ASME Section IX Form QW-483 (Procedure Qualification Record - PQR) PDF document."""
    pqr_data = _sanitize_tree(pqr_data)
    return _generate_asme_qw483_pqr_pdf(pqr_data)


def generate_api1104_pqr_pdf(pqr_data: Dict[str, Any]) -> bytes:
    """Generates official API Standard 1104 (22nd Edition) Procedure Qualification Record (PQR)."""
    pqr_data = _sanitize_tree(pqr_data)
    return _generate_api1104_pqr_pdf(pqr_data)


def generate_iso15614_wpqr_pdf(pqr_data: Dict[str, Any]) -> bytes:
    """Generates authentic EN ISO 15614-1:2017+A1:2019 Welding Procedure Qualification Record (WPQR)."""
    pqr_data = _sanitize_tree(pqr_data)
    return _generate_iso15614_wpqr_pdf(pqr_data)


def generate_pqr_pdf(pqr_data: Dict[str, Any]) -> bytes:
    """Dispatcher: Generates authentic API 1104 22nd Ed. PQR, ASME Sec IX Form QW-483, or EN ISO 15614-1 WPQR based on standard."""
    pqr_data = _sanitize_tree(pqr_data)
    return _generate_pqr_pdf(pqr_data)


def generate_pwps_pdf(pwps_data: Dict[str, Any]) -> bytes:
    """Dispatcher: Generates authentic API 1104 22nd Ed. WPS, ASME Sec IX Form QW-482, or EN ISO 15609-1 WPS based on standard."""
    pwps_data = _sanitize_tree(pwps_data)
    return _generate_pwps_pdf(pwps_data)


__all__ = [
    "FONT_REGULAR",
    "FONT_BOLD",
    "_sanitize_tree",
    "_safe_color",
    "_doc_title",
    "_to_color",
    "_table_style_header_panel",
    "_table_style_card_panel",
    "_table_style_bordered_box",
    "_layer_bead_annotation",
    "_layer_settings_dict",
    "_layer_settings_note",
    "create_2d_weld_joint_drawing",
    "_layout_kind",
    "_clock_xy",
    "_seam_lbl",
    "create_pqr_specimen_clock_drawing",
    "create_plate_specimen_layout_drawing",
    "create_hot_tap_specimen_layout_drawing",
    "create_repair_specimen_layout_drawing",
    "create_pqr_specimen_layout_drawing",
    "generate_audit_report_pdf",
    "generate_api1104_pwps_pdf",
    "generate_asme_qw482_pdf",
    "generate_iso15609_wps_pdf",
    "generate_asme_qw483_pqr_pdf",
    "generate_api1104_pqr_pdf",
    "generate_iso15614_wpqr_pdf",
    "generate_pqr_pdf",
    "generate_pwps_pdf"
]
