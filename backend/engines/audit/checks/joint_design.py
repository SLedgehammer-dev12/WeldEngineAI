"""
Audit Check: Joint Design
API 1104 5.4.2.3
ASME QW-402.1
"""

from typing import List, Dict, Any
from ..base import AuditContext, CheckResult, AuditCheck, pass_check, fail_check


def _norm_joint(j: str) -> str:
    """Normalize joint type for comparison."""
    if not j:
        return ""
    jc = str(j).strip().upper()
    # 1. Compound / Bileşik grooves
    if "COMPOUND" in jc or "BİLEŞİK" in jc or "BILESIK" in jc:
        return "COMPOUND_V"
    # 2. Square / I-Groove / Düz Alın
    if "SQUARE" in jc or "KARE" in jc or "I-GROOVE" in jc or "I GROOVE" in jc or "FLAT BUTT" in jc:
        return "SQUARE"
    # 3. Double-V / X-Groove
    if "DOUBLE-V" in jc or "DOUBLE V" in jc or "ÇIFT V" in jc or "CIFT V" in jc or "X-GROOVE" in jc or "X GROOVE" in jc:
        return "DOUBLE_V"
    # 4. Single-V
    if "SINGLE-V" in jc or "SINGLE V" in jc or "TEK V" in jc or "V-GROOVE" in jc or "V GROOVE" in jc:
        return "SINGLE_V"
    # 5. U and J grooves
    u_j_tokens = [
        "SINGLE-U", "SINGLE U", "TEK U", "DOUBLE-U", "DOUBLE U", "ÇIFT U", "CIFT U",
        "U-GROOVE", "U GROOVE",
        "SINGLE-J", "SINGLE J", "TEK J", "DOUBLE-J", "DOUBLE J", "ÇIFT J", "CIFT J",
        "J-GROOVE", "J GROOVE"
    ]
    if any(t in jc for t in u_j_tokens):
        return "U_J_GROOVE"
    # 6. Bevel
    if "BEVEL" in jc or "K-GROOVE" in jc or "K GROOVE" in jc:
        return "BEVEL"
    return jc.replace(" ", "_").replace("-", "_")


def check_joint_design(ctx: AuditContext) -> CheckResult:
    """Check joint design compatibility."""
    checks: List[AuditCheck] = []
    violations: List[str] = []
    qualified_ranges: Dict[str, Any] = {}
    
    pqr_joint = ctx.pqr_get("joint_type")
    wps_joint = ctx.wps_get("joint_type")
    
    if pqr_joint and wps_joint:
        if _norm_joint(pqr_joint) != _norm_joint(wps_joint):
            msg = (
                f"Kaynak Ağzı Tasarımı Değişimi: ({pqr_joint} -> {wps_joint}) "
                f"API 1104 5.4.2.3 ve ASME QW-402 uyarınca majör geometri değişimi "
                f"Essential Variable ihlalidir!"
            )
            violations.append(msg)
            checks.append(fail_check(
                "Kaynak Ağzı Tasarımı (Joint Design)",
                "API 1104 5.4.2.3 / ASME QW-402",
                msg
            ))
        else:
            checks.append(pass_check(
                "Kaynak Ağzı Tasarımı (Joint Design)",
                "API 1104 5.4.2.3 / ASME QW-402",
                f"Ağız geometrisi uyumlu ({wps_joint})."
            ))
    else:
        checks.append({
            "parameter": "Kaynak Ağzı Tasarımı (Joint Design)",
            "status": "SKIPPED",
            "rule": "API 1104 5.4.2.3 / ASME QW-402",
            "details": "Kaynak ağzı tipi belirtilmediği için denetim atlandı (NOT CHECKED)."
        })
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}