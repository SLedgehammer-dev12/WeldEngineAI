"""
Audit Check: Base Metal Evaluation
API 1104 Table 1 (5.4.2.2.a) - SMYS
ASME Section IX QW-424 / QW-403.5 - P-Number/Group-Number
"""

from ..base import AuditContext, CheckResult, pass_check, fail_check
from backend.engines.asme_engine import evaluate_asme_p_number_scope


def check_base_metal(ctx: AuditContext) -> CheckResult:
    """Check base metal compatibility."""
    checks = []
    violations = []
    qualified_ranges = {}
    
    if ctx.is_api:
        pqr_smys = ctx.pqr_float("base_metal_smys_ksi", 42.0)
        wps_smys = ctx.wps_float("base_metal_smys_ksi", 42.0)
        pqr_grade = ctx.pqr_str("base_metal_grade", "X42")
        wps_grade = ctx.wps_str("base_metal_grade", "X42")
        
        if wps_smys > pqr_smys:
            msg = (
                f"API 1104 22. Baskı Table 1 (5.4.2.2.a): WPS malzeme nominal akma dayanımı "
                f"({wps_grade} - {wps_smys} ksi), PQR'da nitelendirilen temel malzeme dayanımından "
                f"({pqr_grade} - {pqr_smys} ksi) yüksektir! Yeniden yeterlilik (Requalification) zorunludur."
            )
            violations.append(msg)
            checks.append(fail_check(
                "Ana Malzeme Kalitesi (SMYS)",
                "API 1104 5.4.2.2.a",
                msg
            ))
        else:
            checks.append(pass_check(
                "Ana Malzeme Kalitesi (SMYS)",
                "API 1104 5.4.2.2.a",
                f"WPS malzemesi ({wps_grade}), PQR kalifikasyon sınırı (<= {pqr_grade}) içindedir."
            ))
        qualified_ranges["base_metal"] = f"Nominal SMYS <= {pqr_smys} ksi ({pqr_grade} ve daha düşük kaliteler)"
    elif ctx.is_iso:
        from backend.engines.iso15614_engine import evaluate_iso15608_group, evaluate_iso15614_material_scope
        pqr_bm = ctx.pqr_str("base_metal_1") or ctx.pqr_str("base_metal") or "S355"
        wps_bm = ctx.wps_str("base_metal_1") or ctx.wps_str("base_metal") or "S355"
        pqr_grp = ctx.pqr_get("iso15608_group") or evaluate_iso15608_group(pqr_bm)["iso15608_group"]
        wps_grp = ctx.wps_get("iso15608_group") or evaluate_iso15608_group(wps_bm)["iso15608_group"]
        iso_level = 1 if ("Level 1" in ctx.standard or "Seviye 1" in ctx.standard) else 2
        res = evaluate_iso15614_material_scope(pqr_grp, wps_grp, level=iso_level)
        qualified_ranges["base_metal"] = f"ISO/TR 15608 Grup {pqr_grp} Kapsamı"
        if not res["is_qualified"]:
            violations.append(res["rule_basis"])
            checks.append(fail_check("Ana Malzeme Grubu (ISO/TR 15608)", "EN ISO 15614-1 Tablo 3/4", res["rule_basis"]))
        else:
            checks.append(pass_check("Ana Malzeme Grubu (ISO/TR 15608)", "EN ISO 15614-1 Tablo 3/4", f"WPS grubu ({wps_grp}) PQR grubu ({pqr_grp}) kapsamındadır."))
    else:
        p_eval = evaluate_asme_p_number_scope(
            pqr_p_no=ctx.pqr_get("p_number", 1),
            pqr_group_no=ctx.pqr_get("group_number", 1),
            wps_p_no=ctx.wps_get("p_number", 1),
            wps_group_no=ctx.wps_get("group_number", 1),
            impact_testing_required=ctx.impact_required
        )
        if not p_eval["is_compliant"]:
            violations.append(p_eval["details"])
            checks.append(fail_check(
                "ASME P-Number / Group-Number",
                "QW-424 / QW-403.5",
                p_eval["details"]
            ))
        else:
            checks.append(pass_check(
                "ASME P-Number / Group-Number",
                "QW-424 / QW-403.5",
                p_eval["details"]
            ))
        qualified_ranges["base_metal"] = f"P-No {ctx.pqr_get('p_number', 1)} Gr. {ctx.pqr_get('group_number', 1)}"
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}