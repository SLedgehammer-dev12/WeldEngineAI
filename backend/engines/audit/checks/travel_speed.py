"""
Audit Check: Travel Speed Deviation
API 1104 Table 20 12.5.2.2.i
"""

from typing import Dict, Any, List
from ..base import AuditContext, CheckResult, pass_check, fail_check, warning_check


def check_travel_speed(ctx: AuditContext) -> CheckResult:
    """Check travel speed compatibility."""
    checks = []
    violations = []
    qualified_ranges: Dict[str, Any] = {}
    
    pqr_speed = ctx.pqr_get("travel_speed") or ctx.pqr_get("travel_speed_mm_min")
    wps_speed = ctx.wps_get("travel_speed") or ctx.wps_get("travel_speed_mm_min")
    
    if pqr_speed is not None and wps_speed is not None:
        try:
            ps = float(pqr_speed)
            ws = float(wps_speed)
            if ps > 0:
                delta_speed_pct = abs(ws - ps) / ps * 100.0
                if delta_speed_pct > 10.0:
                    msg = (
                        f"API 1104 Tablo 20 (12.5.2.2.i): Kaynak ilerleme hızı sapması "
                        f"({ws:.1f} mm/dk vs {ps:.1f} mm/dk, %{delta_speed_pct:.1f} sapma) "
                        f"izin verilen ±%10 sınırını aşmıştır! Essential Variable ihlalidir."
                    )
                    violations.append(msg)
                    checks.append(fail_check(
                        "İlerleme Hızı (Travel Speed)",
                        "API 1104 12.5.2.2.i",
                        msg
                    ))
                else:
                    checks.append(pass_check(
                        "İlerleme Hızı (Travel Speed)",
                        "API 1104 12.5.2.2.i",
                        f"İlerleme hızı ({ws:.1f} mm/dk) ±%10 tolerans dahilindedir."
                    ))
        except (ValueError, TypeError):
            checks.append(warning_check(
                "İlerleme Hızı (Travel Speed)",
                "API 1104 12.5.2.2.i",
                "İlerleme hızı verisi geçersiz (sayısal değil); essential variable denetimi yapılamadı."
            ))
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}