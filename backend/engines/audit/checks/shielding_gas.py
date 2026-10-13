"""
Audit Check: Shielding Gas & Flow Rate
API 1104 5.4.2.7.a/b
ASME QW-408.2 / QW-408.9
"""

from typing import List, Dict, Any
from ..base import AuditContext, CheckResult, AuditCheck, pass_check, fail_check


def check_shielding_gas(ctx: AuditContext) -> CheckResult:
    """Check shielding gas and flow rate compatibility."""
    checks: List[AuditCheck] = []
    violations: List[str] = []
    qualified_ranges: Dict[str, Any] = {}
    
    # Shielding Gas
    pqr_gas = ctx.pqr_str("shielding_gas")
    wps_gas = ctx.wps_str("shielding_gas")
    
    if pqr_gas and wps_gas:
        if pqr_gas.upper() != wps_gas.upper():
            msg = (
                f"Koruyucu Gaz Değişimi: Gaz bileşimi ({pqr_gas} -> {wps_gas}) değişimi "
                f"API 1104 5.4.2.7.a ve ASME QW-408.2 uyarınca Essential Variable ihlalidir!"
            )
            violations.append(msg)
            checks.append(fail_check(
                "Koruyucu Gaz (Shielding Gas)",
                "API 1104 5.4.2.7.a / ASME QW-408.2",
                msg
            ))
        else:
            checks.append(pass_check(
                "Koruyucu Gaz (Shielding Gas)",
                "API 1104 5.4.2.7.a / ASME QW-408.2",
                f"Koruyucu gaz ({wps_gas}) uyumlu."
            ))
    else:
        checks.append({
            "parameter": "Koruyucu Gaz (Shielding Gas)",
            "status": "SKIPPED",
            "rule": "API 1104 5.4.2.7.a / ASME QW-408.2",
            "details": "PQR veya WPS verisinde koruyucu gaz bilgisi tanımlanmadığı için denetim atlandı (NOT CHECKED)."
        })
    
    # Gas Flow Rate
    pqr_flow = ctx.pqr_float("gas_flow_rate_l_min")
    wps_flow = ctx.wps_float("gas_flow_rate_l_min")
    
    if pqr_flow and wps_flow:
        if wps_flow < (pqr_flow * 0.80):
            msg = (
                f"Koruyucu Gaz Debisi Düşüşü: WPS gaz debisi ({wps_flow} L/dk), "
                f"PQR değerinden ({pqr_flow} L/dk) %20'den fazla azalmıştır! "
                f"API 1104 5.4.2.7.b ve ASME QW-408.9 uyarınca Essential Variable ihlalidir."
            )
            violations.append(msg)
            checks.append(fail_check(
                "Gaz Debisi (Flow Rate)",
                "API 1104 5.4.2.7.b / ASME QW-408.9",
                msg
            ))
        else:
            checks.append(pass_check(
                "Gaz Debisi (Flow Rate)",
                "API 1104 5.4.2.7.b / ASME QW-408.9",
                f"Gaz debisi ({wps_flow} L/dk) izin verilen aralıktadır."
            ))
    elif pqr_gas or wps_gas:
        checks.append({
            "parameter": "Gaz Debisi (Flow Rate)",
            "status": "SKIPPED",
            "rule": "API 1104 5.4.2.7.b / ASME QW-408.9",
            "details": "Gaz debisi değeri belirtilmediği için denetim atlandı (NOT CHECKED)."
        })
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}