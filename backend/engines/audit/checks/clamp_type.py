"""
Audit Check: Line-Up Clamp Type
API 1104 Table 20 12.5.2.2.f
"""

from typing import List, Dict, Any
from ..base import AuditContext, CheckResult, AuditCheck, pass_check, fail_check


def check_clamp_type(ctx: AuditContext) -> CheckResult:
    """Check line-up clamp type compatibility."""
    checks: List[AuditCheck] = []
    violations: List[str] = []
    qualified_ranges: Dict[str, Any] = {}
    
    pqr_clamp = ctx.pqr_get("lineup_clamp")
    wps_clamp = ctx.wps_get("lineup_clamp")
    
    if pqr_clamp and wps_clamp:
        if str(pqr_clamp).strip().lower() != str(wps_clamp).strip().lower():
            msg = (
                f"API 1104 Tablo 20 (12.5.2.2.f): Merkezleme klempi türü değişimi "
                f"({pqr_clamp} -> {wps_clamp}) mekanize kaynakta Essential Variable ihlalidir! "
                f"Yeniden yeterlilik gerekir."
            )
            violations.append(msg)
            checks.append(fail_check(
                "Merkezleme Klempi (Line-up Clamp)",
                "API 1104 12.5.2.2.f",
                msg
            ))
        else:
            checks.append(pass_check(
                "Merkezleme Klempi (Line-up Clamp)",
                "API 1104 12.5.2.2.f",
                f"Klemp tipi uyumlu ({wps_clamp})."
            ))
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}