"""
Audit Check: Electrical Characteristics (Polarity)
API 1104 5.4.2.8.a
ASME QW-409.4
"""

from typing import List, Dict, Any
from ..base import AuditContext, CheckResult, AuditCheck, pass_check, fail_check


def check_electrical(ctx: AuditContext) -> CheckResult:
    """Check polarity compatibility."""
    checks: List[AuditCheck] = []
    violations: List[str] = []
    qualified_ranges: Dict[str, Any] = {}
    
    pqr_pol = ctx.pqr_str("polarity")
    wps_pol = ctx.wps_str("polarity")
    
    if pqr_pol and wps_pol:
        if pqr_pol.upper() != wps_pol.upper():
            msg = (
                f"Akım Kutbu (Polarite) Değişimi: ({pqr_pol} -> {wps_pol}) "
                f"API 1104 Tablo 1 (5.4.2.8.a) ve ASME QW-409.4 uyarınca "
                f"Essential Variable ihlalidir!"
            )
            violations.append(msg)
            checks.append(fail_check(
                "Akım Kutbu (Polarity)",
                "API 1104 5.4.2.8.a / ASME QW-409.4",
                msg
            ))
        else:
            checks.append(pass_check(
                "Akım Kutbu (Polarity)",
                "API 1104 5.4.2.8.a / ASME QW-409.4",
                f"Akım polaritesi ({wps_pol}) uyumlu."
            ))
    else:
        checks.append({
            "parameter": "Akım Kutbu (Polarity)",
            "status": "SKIPPED",
            "rule": "API 1104 5.4.2.8.a / ASME QW-409.4",
            "details": "Akım polaritesi bilgisi belirtilmediği için denetim atlandı (NOT CHECKED)."
        })
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}