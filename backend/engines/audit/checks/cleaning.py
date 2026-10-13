"""
Audit Check: Cleaning / Grinding
API 1104 5.4.2.12
ASME QW-410.26
"""

from typing import List, Dict, Any
from ..base import AuditContext, CheckResult, AuditCheck, pass_check, warning_check


def check_cleaning(ctx: AuditContext) -> CheckResult:
    """Check cleaning method compatibility."""
    checks: List[AuditCheck] = []
    violations: List[str] = []
    qualified_ranges: Dict[str, Any] = {}
    
    pqr_clean = ctx.pqr_get("cleaning_method")
    wps_clean = ctx.wps_get("cleaning_method")
    
    if pqr_clean and wps_clean:
        is_pqr_power = any(k in str(pqr_clean).lower() for k in [
            "power", "motor", "taşlama", "taslama", "grind"
        ])
        is_wps_power = any(k in str(wps_clean).lower() for k in [
            "power", "motor", "taşlama", "taslama", "grind"
        ])
        if is_pqr_power != is_wps_power:
            msg = (
                f"Temizleme Yöntemi Değişimi: ({pqr_clean} -> {wps_clean}) "
                f"API 1104 5.4.2.12 uyarınca mekanik güç aletinden el aletine geçiş "
                f"Essential Variable kontrolü gerektirir."
            )
            checks.append(warning_check(
                "Pasolar Arası Temizleme (Cleaning)",
                "API 1104 5.4.2.12",
                msg
            ))
        else:
            checks.append(pass_check(
                "Pasolar Arası Temizleme (Cleaning)",
                "API 1104 5.4.2.12",
                f"Temizleme yöntemi uyumlu ({wps_clean})."
            ))
    else:
        checks.append({
            "parameter": "Pasolar Arası Temizleme (Cleaning)",
            "status": "SKIPPED",
            "rule": "API 1104 5.4.2.12",
            "details": "Temizleme yöntemi bilgisi belirtilmediği için denetim atlandı (NOT CHECKED)."
        })
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}