"""
Audit Check: Temper-Bead Sequence (QW-290)
API 1104 5.4.2.11
ASME QW-290 / QW-410.63
"""

from typing import List, Dict, Any
from ..base import AuditContext, CheckResult, AuditCheck, pass_check, fail_check
from backend.engines.thermal_engine import evaluate_temper_bead_qw290


def check_temper_bead(ctx: AuditContext) -> CheckResult:
    """Check temper bead QW-290 compliance."""
    checks: List[AuditCheck] = []
    violations: List[str] = []
    qualified_ranges: Dict[str, Any] = {}
    
    tb_eval = evaluate_temper_bead_qw290(
        base_metal=ctx.pqr_get("base_metal_1") or ctx.wps_get("base_metal_1"),
        wall_thickness_mm=ctx.pqr_float("wall_thickness_mm") 
            or ctx.wps_float("wall_thickness_mm") or 0.0,
        welding_process=ctx.pqr_get("welding_process") or ctx.wps_get("welding_process") or "SMAW",
        temper_bead_passes=int(ctx.pqr_get("temper_bead_passes") or ctx.wps_get("temper_bead_passes") or 0),
        temper_bead_applied=ctx.pqr_bool("temper_bead") or ctx.wps_bool("temper_bead"),
        temper_bead_heat_input_kj_mm=ctx.pqr_float("temper_bead_heat_input_kj_mm") or ctx.wps_float("temper_bead_heat_input_kj_mm"),
        root_pass_heat_input_kj_mm=ctx.pqr_float("first_pass_heat_input_kj_mm") or ctx.wps_float("first_pass_heat_input_kj_mm"),
        fill_pass_heat_input_kj_mm=ctx.pqr_float("fill_pass_heat_input_kj_mm") or ctx.wps_float("fill_pass_heat_input_kj_mm"),
        interpass_temp_c=ctx.pqr_float("max_interpass_c") or ctx.wps_float("max_interpass_c"),
    )
    
    for v in tb_eval.get("violations", []):
        violations.append(v.get("details", ""))
        checks.append(v)
    for w in tb_eval.get("warnings", []):
        checks.append(w)
    
    if tb_eval.get("is_compliant"):
        checks.append(pass_check(
            "Temper-Bead (QW-290)",
            "ASME QW-290 / API 1104 5.4.2.11",
            "Temper bead uygulaması QW-290'a uygun."
        ))
    else:
        violations.append("Temper bead (QW-290) uyumsuzlukları tespit edildi.")
        checks.append(fail_check(
            "Temper-Bead (QW-290)",
            "ASME QW-290 / API 1104 5.4.2.11",
            "Temper bead uygulamasında QW-290 ihlalleri tespit edildi."
        ))
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}