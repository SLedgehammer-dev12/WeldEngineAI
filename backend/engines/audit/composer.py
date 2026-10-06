"""
Audit Check Composer - Orchestrates all modular audit checks.
Replaces the monolithic perform_wps_audit function.
"""

from typing import Dict, List, Any
from .base import AuditContext, CheckResult
from .checks.application_method import check_application_method
from .checks.repair_welding import check_repair_welding
from .checks.sour_service import check_sour_service
from .checks.welding_process import check_welding_process
from .checks.base_metal import check_base_metal
from .checks.wall_thickness import check_wall_thickness
from .checks.pipe_diameter import check_pipe_diameter
from .checks.position_progression import check_position_progression
from .checks.filler_metal import check_filler_metal
from .checks.heat_input import check_heat_input
from .checks.preheat_interpass import check_preheat_interpass
from .checks.pwht import check_pwht_postheat
from .checks.shielding_gas import check_shielding_gas
from .checks.electrical import check_electrical
from .checks.joint_design import check_joint_design
from .checks.backing import check_backing
from .checks.backing_gas import check_backing_gas
from .checks.waveform import check_waveform
from .checks.temper_bead import check_temper_bead
from .checks.cleaning import check_cleaning
from .checks.single_multi_pass import check_single_multi_pass
from .checks.hot_tap_sequence import check_hot_tap_sequence
from .checks.technique import check_technique
from .checks.clamp_type import check_clamp_type
from .checks.travel_speed import check_travel_speed
from .checks.pipe_mfg import check_pipe_mfg


# Ordered list of all audit check functions
AUDIT_CHECKS = [
    check_application_method,
    check_repair_welding,
    check_sour_service,
    check_welding_process,
    check_base_metal,
    check_wall_thickness,
    check_pipe_diameter,
    check_position_progression,
    check_filler_metal,
    check_heat_input,
    check_preheat_interpass,
    check_pwht_postheat,
    check_shielding_gas,
    check_electrical,
    check_joint_design,
    check_backing,
    check_backing_gas,
    check_waveform,
    check_temper_bead,
    check_cleaning,
    check_single_multi_pass,
    check_hot_tap_sequence,
    check_technique,
    check_clamp_type,
    check_travel_speed,
    check_pipe_mfg,
]


def perform_wps_audit(
    pqr_data: Dict[str, Any],
    wps_data: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Compares a candidate WPS against reference PQR using modular audit checks.
    Returns:
    - Overall status: 'APPROVED' (PASS) or 'REJECTED' (FAIL)
    - List of essential variable audits (each with status, standard clause, details)
    - Qualified range summary table
    """
    ctx = AuditContext(pqr_data, wps_data)
    
    all_checks = []
    all_violations = []
    all_qualified_ranges = {}
    
    # Run all checks in order
    for check_func in AUDIT_CHECKS:
        result: CheckResult = check_func(ctx)
        all_checks.extend(result["checks"])
        all_violations.extend(result["violations"])
        all_qualified_ranges.update(result["qualified_ranges"])
    
    overall_status = "REJECTED" if all_violations else "APPROVED"
    
    # Generate remediations for failed/warning items (lazy import to avoid circular)
    from backend.engines.audit_engine import generate_audit_remediations
    remediations = generate_audit_remediations(pqr_data, wps_data, all_checks)
    
    return {
        "overall_status": overall_status,
        "is_compliant": len(all_violations) == 0,
        "total_checks": len(all_checks),
        "violations_count": len(all_violations),
        "violations": all_violations,
        "audit_items": all_checks,
        "qualified_ranges": all_qualified_ranges,
        "summary_text": (
            "ONAYLANDI (PASS): Teklif edilen WPS, dayandığı referans PQR'ın yasal imalat "
            "sınırları ve standart Essential Variable kurallarına tam uyumludur."
            if not all_violations else
            f"REDDEDİLDİ (FAIL): Teklif edilen WPS'te {len(all_violations)} adet kritik "
            f"Essential Variable ihlali tespit edilmiştir. İmalatta kullanılamaz, revizyon "
            f"veya PQR kalifikasyonu zorunludur!"
        ),
        "remediations": remediations
    }