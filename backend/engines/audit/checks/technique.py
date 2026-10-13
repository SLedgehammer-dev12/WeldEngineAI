"""
Audit Check: Technique - Stringer vs Weave
ASME QW-410.1
"""

from typing import Dict, Any, List
from ..base import AuditContext, CheckResult, pass_check, fail_check


def check_technique(ctx: AuditContext) -> CheckResult:
    """Check technique (stringer vs weave) compatibility."""
    checks = []
    violations = []
    qualified_ranges: Dict[str, Any] = {}
    
    pqr_tech = ctx.pqr_get("technique") or ctx.pqr_get("bead_type")
    wps_tech = ctx.wps_get("technique") or ctx.wps_get("bead_type")
    
    if pqr_tech and wps_tech:
        pqr_is_string = "string" in str(pqr_tech).lower()
        wps_is_weave = "weave" in str(wps_tech).lower()
        if ctx.impact_required and pqr_is_string and wps_is_weave:
            msg = (
                "ASME Section IX QW-410.1: Darbe tokluğu (impact testing) zorunlu olduğunda "
                "düz pasonun (stringer bead) salınımlı pasoya (weave bead) dönüştürülmesi "
                "Supplementary Essential Variable ihlalidir!"
            )
            violations.append(msg)
            checks.append(fail_check(
                "Teknik (Stringer vs Weave Bead)",
                "ASME QW-410.1",
                msg
            ))
        else:
            checks.append(pass_check(
                "Teknik (Stringer vs Weave Bead)",
                "ASME QW-410.1",
                f"Kaynak tekniği uyumlu ({wps_tech})."
            ))
    else:
        checks.append({
            "parameter": "Teknik (Stringer vs Weave Bead)",
            "status": "SKIPPED",
            "rule": "ASME QW-410.1",
            "details": "Kaynak tekniği (stringer/weave) belirtilmediği için denetim atlandı (NOT CHECKED)."
        })
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}