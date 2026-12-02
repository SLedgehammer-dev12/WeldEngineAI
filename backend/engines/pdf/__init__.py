"""
ReportLab PDF Generation Subpackage - Modular PDF architectures for audit, drawings, WPS and PQR.
"""

from backend.engines.pdf.base import (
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
    _layer_settings_note
)
from backend.engines.pdf.drawings import (
    create_2d_weld_joint_drawing,
    _layout_kind,
    _clock_xy,
    _seam_lbl,
    create_pqr_specimen_clock_drawing,
    create_plate_specimen_layout_drawing,
    create_hot_tap_specimen_layout_drawing,
    create_repair_specimen_layout_drawing,
    create_pqr_specimen_layout_drawing
)
from backend.engines.pdf.audit import (
    generate_audit_report_pdf
)
from backend.engines.pdf.wps import (
    generate_api1104_pwps_pdf,
    generate_asme_qw482_pdf,
    generate_iso15609_wps_pdf,
    generate_pwps_pdf
)
from backend.engines.pdf.pqr import (
    generate_asme_qw483_pqr_pdf,
    generate_api1104_pqr_pdf,
    generate_iso15614_wpqr_pdf,
    generate_pqr_pdf
)
from backend.engines.pdf.wpq import (
    generate_wpq_certificate_pdf
)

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
    "generate_pwps_pdf",
    "generate_asme_qw483_pqr_pdf",
    "generate_api1104_pqr_pdf",
    "generate_iso15614_wpqr_pdf",
    "generate_pqr_pdf",
    "generate_wpq_certificate_pdf",
]
