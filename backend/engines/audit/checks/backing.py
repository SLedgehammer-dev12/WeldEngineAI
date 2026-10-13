"""
Audit Check: Backing
API 1104 5.4.2.4
ASME QW-402.4
"""

from typing import List, Dict, Any
from ..base import AuditContext, CheckResult, AuditCheck, pass_check, fail_check


def check_backing(ctx: AuditContext) -> CheckResult:
    """Check backing compatibility."""
    checks: List[AuditCheck] = []
    violations: List[str] = []
    qualified_ranges: Dict[str, Any] = {}
    
    pqr_backing = ctx.pqr_get("backing")
    if pqr_backing is None:
        pqr_backing = ctx.pqr_get("backing_used")
    wps_backing = ctx.wps_get("backing")
    if wps_backing is None:
        wps_backing = ctx.wps_get("backing_used")
    
    if pqr_backing is not None and wps_backing is not None:
        p_bk = bool(pqr_backing)
        w_bk = bool(wps_backing)
        if ctx.is_api:
            if p_bk != w_bk:
                act = "eklenmesi" if w_bk else "kaldırılması"
                msg = (
                    f"API 1104 Madde 5.4.2.4: Altlık (Backing) {act} "
                    f"Essential Variable ihlalidir. Requalification gerekir."
                )
                violations.append(msg)
                checks.append(fail_check(
                    "Altlık (Backing)",
                    "API 1104 5.4.2.4",
                    msg
                ))
            else:
                checks.append(pass_check(
                    "Altlık (Backing)",
                    "API 1104 5.4.2.4",
                    f"Altlık durumu uyumlu ({'Altlıklı' if w_bk else 'Altlıksız'})."
                ))
        else:
            if p_bk and not w_bk:
                msg = (
                    "ASME Section IX QW-402.4: Tek taraflı kaynakta altlığın (backing) "
                    "kaldırılması Essential Variable ihlalidir!"
                )
                violations.append(msg)
                checks.append(fail_check(
                    "Altlık (Backing)",
                    "ASME QW-402.4",
                    msg
                ))
            else:
                checks.append(pass_check(
                    "Altlık (Backing)",
                    "ASME QW-402.4",
                    "Altlık kullanımı ASME QW-402.4'e uygundur."
                ))
    else:
        checks.append({
            "parameter": "Altlık (Backing)",
            "status": "SKIPPED",
            "rule": "API 1104 5.4.2.4 / ASME QW-402.4",
            "details": "Altlık durumu (backing) veride tanımlanmadığı için denetim atlandı (NOT CHECKED)."
        })
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}