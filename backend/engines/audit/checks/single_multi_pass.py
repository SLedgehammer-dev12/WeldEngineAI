"""
Audit Check: Single Pass vs Multi Pass Per Side
ASME QW-410.9
"""

from ..base import AuditContext, CheckResult, pass_check, fail_check


def check_single_multi_pass(ctx: AuditContext) -> CheckResult:
    """Check single/multi pass per side compatibility."""
    checks = []
    violations = []
    qualified_ranges = {}
    
    pqr_passes = ctx.pqr_get("passes") or []
    wps_passes = ctx.wps_get("passes") or []
    
    if isinstance(pqr_passes, list) and isinstance(wps_passes, list) and len(pqr_passes) > 0 and len(wps_passes) > 0:
        pqr_is_single = len(pqr_passes) == 1
        wps_is_single = len(wps_passes) == 1
        if pqr_is_single != wps_is_single:
            act = "Çoklu pasodan tek pasoya geçiş" if wps_is_single else "Tek pasodan çoklu pasoya geçiş"
            msg = (
                f"ASME QW-410.9: ({act}) Essential Variable ihlalidir! "
                f"Yeniden kalifikasyon gerekir."
            )
            violations.append(msg)
            checks.append(fail_check(
                "Tek/Çok Paso Değişimi (QW-410.9)",
                "ASME QW-410.9",
                msg
            ))
        else:
            checks.append(pass_check(
                "Tek/Çok Paso Değişimi (QW-410.9)",
                "ASME QW-410.9",
                f"Paso yapısı uyumlu ({'Tek Paso' if wps_is_single else 'Çoklu Paso'})."
            ))
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}