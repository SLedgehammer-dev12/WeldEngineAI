"""
Audit Check: Backing Gas
API 1104 5.4.2.7.c
ASME QW-408.8
"""

from typing import List, Dict, Any
from ..base import AuditContext, CheckResult, AuditCheck, pass_check, fail_check


def check_backing_gas(ctx: AuditContext) -> CheckResult:
    """Check backing gas compatibility."""
    checks: List[AuditCheck] = []
    violations: List[str] = []
    qualified_ranges: Dict[str, Any] = {}
    
    pqr_bg = ctx.pqr_get("backing_gas")
    wps_bg = ctx.wps_get("backing_gas")
    
    if pqr_bg is not None and wps_bg is not None:
        p_bg_bool = bool(pqr_bg) and str(pqr_bg).lower() not in [
            "none", "none (open root)", "yok", "false"
        ]
        w_bg_bool = bool(wps_bg) and str(wps_bg).lower() not in [
            "none", "none (open root)", "yok", "false"
        ]
        if p_bg_bool != w_bg_bool:
            act = "eklenmesi" if w_bg_bool else "kaldırılması"
            msg = (
                f"Kök Koruma Gazı (Backing Gas) {act}: "
                f"API 1104 5.4.2.7.c ve ASME QW-408.8 uyarınca Essential Variable ihlalidir!"
            )
            violations.append(msg)
            checks.append(fail_check(
                "Kök Koruma Gazı (Backing Gas)",
                "API 1104 5.4.2.7.c / ASME QW-408.8",
                msg
            ))
        else:
            checks.append(pass_check(
                "Kök Koruma Gazı (Backing Gas)",
                "API 1104 5.4.2.7.c / ASME QW-408.8",
                "Kök koruma gazı kullanımı uyumlu."
            ))
    else:
        checks.append({
            "parameter": "Kök Koruma Gazı (Backing Gas)",
            "status": "SKIPPED",
            "rule": "API 1104 5.4.2.7.c / ASME QW-408.8",
            "details": "Kök koruma gazı bilgisi belirtilmediği için denetim atlandı (NOT CHECKED)."
        })
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}