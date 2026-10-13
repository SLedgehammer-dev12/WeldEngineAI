"""
Audit Check: Filler Metal & Classification & A-Number
API 1104 Table 1 (5.4.2.6) - Group/Classification
ASME Section IX QW-404.4 (F-Number) / QW-404.5 (A-Number)
"""

from typing import List, Dict, Any
from ..base import (
    AuditContext, CheckResult, AuditCheck, pass_check, fail_check, warning_check,
    get_fno_from_catalog, get_ano_from_catalog
)


def check_filler_metal(ctx: AuditContext) -> CheckResult:
    """Check filler metal compatibility."""
    checks: List[AuditCheck] = []
    violations: List[str] = []
    qualified_ranges: Dict[str, Any] = {}
    
    pqr_filler = ctx.pqr_get("filler_metal_class", "E7018")
    wps_filler = ctx.wps_get("filler_metal_class", "E7018")
    pqr_fg = ctx.pqr_get("filler_group", 3)
    wps_fg = ctx.wps_get("filler_group", 3)
    
    if ctx.is_api:
        is_cat2 = ctx.pqr_get("category") == "Category II"
        smys_high = ctx.pqr_get("base_metal_smys_ksi", 42.0) >= 65.0
        
        if is_cat2 or smys_high:
            # Classification matching with -1 toughness suffix exemption
            is_toughness_suffix_ok = (
                pqr_filler == "E7018" and wps_filler == "E7018-1"
            ) or (pqr_filler == wps_filler)
            
            if not is_toughness_suffix_ok:
                reason = "Category II sertlik/tokluk şartı" if is_cat2 else "SMYS >= X65 yüksek mukavemet"
                msg = (
                    f"API 1104 Table 1 (5.4.2.6.c/h): {reason} altında sarf malzeme "
                    f"AWS klasifikasyonu değişimi ({pqr_filler} -> {wps_filler}) "
                    f"Essential Variable ihlalidir!"
                )
                violations.append(msg)
                checks.append(fail_check(
                    "Sarf Malzeme Klasifikasyonu",
                    "API 1104 5.4.2.6.c/h",
                    msg
                ))
            else:
                desc = (
                    f"AWS Klasifikasyonu ({wps_filler}) uyumlu."
                    if pqr_filler == wps_filler
                    else (
                        f"API 1104 §5.4.2.6.h İstisnası: {pqr_filler} üzerine -1 tokluk "
                        f"eki ({wps_filler}) nitelendirilmiş kabul edilir."
                    )
                )
                checks.append(pass_check(
                    "Sarf Malzeme Klasifikasyonu",
                    "API 1104 5.4.2.6",
                    desc
                ))
        else:
            # Grouping change (Table 2)
            if pqr_fg != wps_fg:
                msg = (
                    f"API 1104 Table 1 (5.4.2.6.a): SMYS < X65 için Table 2 Sarf Malzeme "
                    f"Grubu değişimi (Grup {pqr_fg} -> Grup {wps_fg}) Essential Variable ihlalidir!"
                )
                violations.append(msg)
                checks.append(fail_check(
                    "Sarf Malzeme Grubu",
                    "API 1104 5.4.2.6.a",
                    msg
                ))
            else:
                checks.append(pass_check(
                    "Sarf Malzeme Grubu",
                    "API 1104 5.4.2.6.a",
                    f"Table 2 Sarf Malzeme Grubu ({wps_fg}) uyumlu."
                ))
    else:
        # ASME F-Number
        pqr_fno = ctx.pqr_get("f_number") or get_fno_from_catalog(pqr_filler)
        wps_fno = ctx.wps_get("f_number") or get_fno_from_catalog(wps_filler)
        
        if pqr_fno is not None and wps_fno is not None:
            if pqr_fno != wps_fno:
                msg = (
                    f"ASME Section IX QW-404.4: F-Number değişimi "
                    f"(F-{pqr_fno} -> F-{wps_fno}) Essential Variable ihlalidir!"
                )
                violations.append(msg)
                checks.append(fail_check(
                    "ASME F-Number",
                    "QW-404.4",
                    msg
                ))
            else:
                checks.append(pass_check(
                    "ASME F-Number",
                    "QW-404.4",
                    f"F-Number (F-{wps_fno}) uyumlu."
                ))
        else:
            checks.append(warning_check(
                "ASME F-Number",
                "QW-404.4",
                "F-Number belirlenemedi (katalogda tanımlı değil veya PQR/WPS verisinde eksik). "
                "Sarf malzeme F-Number sınıfı doğrulanmalıdır."
            ))
        
        # ASME A-Number
        pqr_ano = ctx.pqr_get("a_number") or get_ano_from_catalog(pqr_filler)
        wps_ano = ctx.wps_get("a_number") or get_ano_from_catalog(wps_filler)
        
        if pqr_ano is not None and wps_ano is not None:
            if pqr_ano != wps_ano:
                msg = (
                    f"ASME Section IX QW-404.5: A-Number kimyasal kompozisyon değişimi "
                    f"(A-{pqr_ano} -> A-{wps_ano}) Essential Variable ihlalidir!"
                )
                violations.append(msg)
                checks.append(fail_check(
                    "ASME A-Number",
                    "QW-404.5",
                    msg
                ))
            else:
                checks.append(pass_check(
                    "ASME A-Number",
                    "QW-404.5",
                    f"A-Number (A-{wps_ano}) eşleşiyor."
                ))
        else:
            checks.append(warning_check(
                "ASME A-Number",
                "QW-404.5",
                "A-Number belirlenemedi (katalogda tanımlı değil). Kaynak metal analizi kontrol edilmelidir."
            ))
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}