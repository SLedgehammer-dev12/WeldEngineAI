"""
Audit Check: Waveform Controlled Process
API 1104 5.4.2.8.b
ASME QW-409.12
"""

from typing import Dict, Any, List
from ..base import AuditContext, CheckResult, pass_check, fail_check


def check_waveform(ctx: AuditContext) -> CheckResult:
    """Check waveform controlled process compatibility."""
    checks = []
    violations = []
    qualified_ranges: Dict[str, Any] = {}
    
    pqr_wf = ctx.pqr_get("waveform_controlled")
    wps_wf = ctx.wps_get("waveform_controlled")
    
    if pqr_wf is not None and wps_wf is not None:
        if bool(pqr_wf) != bool(wps_wf):
            act = "Waveform kontrollü moda geçiş" if wps_wf else "Waveform modunun iptal edilmesi"
            msg = (
                f"Dalga Formu Kontrolü (Waveform): ({act}) "
                f"API 1104 5.4.2.8.b ve ASME QW-409.12 uyarınca Essential Variable ihlalidir!"
            )
            violations.append(msg)
            checks.append(fail_check(
                "Dalga Formu Kontrolü (Waveform)",
                "API 1104 5.4.2.8.b / ASME QW-409.12",
                msg
            ))
        else:
            checks.append(pass_check(
                "Dalga Formu Kontrolü (Waveform)",
                "API 1104 5.4.2.8.b / ASME QW-409.12",
                "Dalga formu çalışma modu uyumlu."
            ))
    else:
        checks.append({
            "parameter": "Dalga Formu Kontrolü (Waveform)",
            "status": "SKIPPED",
            "rule": "API 1104 5.4.2.8.b / ASME QW-409.12",
            "details": "Dalga formu (waveform) modu belirtilmediği için denetim atlandı (NOT CHECKED)."
        })
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}