"""
Audit Check: Welding Process
API 1104 5.4.2.1.a / ASME QW-401
"""

from typing import Dict, Any, List
from ..base import AuditContext, CheckResult, pass_check, fail_check


def check_welding_process(ctx: AuditContext) -> CheckResult:
    """Check welding process compatibility."""
    checks = []
    violations = []
    qualified_ranges: Dict[str, Any] = {}
    
    pqr_process = ctx.pqr_str("welding_process").upper()
    wps_process = ctx.wps_str("welding_process").upper()
    
    if pqr_process != wps_process:
        msg = (
            f"Kaynak Yöntemi Değişimi ({pqr_process} -> {wps_process}) "
            f"temel Essential Variable ihlalidir! Prosedür derhal reddedilir."
        )
        violations.append(msg)
        checks.append(fail_check(
            "Kaynak Yöntemi (Welding Process)",
            "API 1104 5.4.2.1.a / ASME QW-401",
            msg
        ))
    else:
        checks.append(pass_check(
            "Kaynak Yöntemi (Welding Process)",
            "API 1104 5.4.2.1.a / ASME QW-401",
            f"Kaynak prosesi ({wps_process}) PQR ile tam eşleşiyor."
        ))
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}