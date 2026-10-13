"""
Audit Check: Application Method & Automation
API 1104 Table 1 (5.4.2.1.b) / Section 12
ASME Section IX QW-401
"""

from typing import List, Dict, Any
from ..base import AuditContext, CheckResult, AuditCheck, pass_check, fail_check, warning_check


def check_application_method(ctx: AuditContext) -> CheckResult:
    """Check application method compatibility between PQR and WPS."""
    checks: List[AuditCheck] = []
    violations: List[str] = []
    qualified_ranges: Dict[str, Any] = {}
    
    pqr_app = ctx.pqr_app
    wps_app = ctx.wps_app
    
    if ctx.is_api:
        if pqr_app != wps_app:
            msg = (
                f"API 1104 Table 1 (5.4.2.1.b) / Section 12: "
                f"Uygulama yöntemi değişimi ({pqr_app} -> {wps_app}) Essential Variable ihlalidir. "
                f"Yeniden kalifikasyon (Requalification) gerekir."
            )
            violations.append(msg)
            checks.append(fail_check(
                "Uygulama Yöntemi (Application Method)",
                "API 1104 5.4.2.1.b / 12.5.2.1",
                msg
            ))
        else:
            checks.append(pass_check(
                "Uygulama Yöntemi (Application Method)",
                "API 1104 5.4.2.1.b",
                f"Uygulama yöntemi uyumlu ({wps_app})."
            ))
    else:
        if pqr_app != wps_app:
            msg = (
                f"ASME Section IX QW-401: Uygulama yöntemi değişimi "
                f"({pqr_app} -> {wps_app}) prosedür revizyonu veya yeniden kalifikasyon gerektirebilir."
            )
            checks.append(warning_check(
                "Uygulama Yöntemi",
                "ASME Sec IX",
                msg
            ))
        else:
            checks.append(pass_check(
                "Uygulama Yöntemi",
                "ASME Sec IX",
                "Uygulama yöntemi aynı."
            ))
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}