"""
Audit Check: Repair Welding (API 1104 Section 10 / ASME)
API 1104 Table 9 (10.3.4.x)
ASME Section IX QW-409 / Reference Code
"""

from typing import List, Dict, Any
from ..base import AuditContext, CheckResult, AuditCheck, pass_check, fail_check, warning_check


def check_repair_welding(ctx: AuditContext) -> CheckResult:
    """Check repair welding parameters per API 1104 Section 10."""
    checks: List[AuditCheck] = []
    violations: List[str] = []
    qualified_ranges: Dict[str, Any] = {}
    
    is_repair = (
        ctx.pqr_get("manufacturing_type") == "repair_weld"
        or ctx.wps_get("manufacturing_type") == "repair_weld"
        or ctx.pqr_get("standard_route") == "section_10"
        or ctx.wps_get("standard_route") == "section_10"
    )
    
    if not is_repair:
        return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}
    
    if ctx.is_api:
        p_rt = ctx.pqr_get("repair_type") or "full_thickness"
        w_rt = ctx.wps_get("repair_type") or "full_thickness"
        
        # 10.3.4.2 Type of Repair
        if p_rt != w_rt:
            msg = (
                f"API 1104 Table 9 (10.3.4.2): Tamir tipi değişimi ({p_rt} -> {w_rt}) "
                f"Essential Variable ihlalidir. Yalnızca Table 10'daki ikame izinleri "
                f"(örn. tam kalınlık -> kısmi/kapak) geçerlidir ve WPS her tamir tipi için "
                f"proses/filler belirtmelidir."
            )
            violations.append(msg)
            checks.append(fail_check(
                "Tamir Tipi (Repair Type)",
                "API 1104 Table 9 (10.3.4.2)",
                msg
            ))
        else:
            checks.append(pass_check(
                "Tamir Tipi (Repair Type)",
                "API 1104 Table 9 (10.3.4.2)",
                f"Tamir tipi uyumlu ({w_rt})."
            ))
        
        # 10.3.4.1 Method of application
        if ctx.pqr_app != ctx.wps_app:
            checks.append(fail_check(
                "Tamir Uygulama Yöntemi (Method of Application)",
                "API 1104 Table 9 (10.3.4.1)",
                f"Tamir WPS'i uygulama yöntemi değişimi ({ctx.pqr_app} -> {ctx.wps_app}) "
                f"Table 9 uyarınca Essential Variable'dır."
            ))
        else:
            checks.append(pass_check(
                "Tamir Uygulama Yöntemi (Method of Application)",
                "API 1104 Table 9 (10.3.4.1)",
                f"Tamir WPS'i uygulama yöntemi uyumlu ({ctx.wps_app})."
            ))
        
        # 10.3.4.3 Multiple vs single bead (Category II)
        if ctx.pqr_get("category") == "Category II" or ctx.wps_get("category") == "Category II":
            p_bd = ctx.pqr_get("repair_beads") or "multiple"
            w_bd = ctx.wps_get("repair_beads") or "multiple"
            if p_bd != w_bd:
                msg = (
                    f"API 1104 Table 9 (10.3.4.3): Category II tamirde çoklu paso -> tek paso "
                    f"değişimi ({p_bd} -> {w_bd}) Essential Variable ihlalidir."
                )
                violations.append(msg)
                checks.append(fail_check(
                    "Tamir Paso Biçimi (Multiple/Single Bead)",
                    "API 1104 Table 9 (10.3.4.3)",
                    msg
                ))
            else:
                checks.append(pass_check(
                    "Tamir Paso Biçimi (Multiple/Single Bead)",
                    "API 1104 Table 9 (10.3.4.3)",
                    f"Paso biçimi uyumlu ({w_bd})."
                ))
        
        # 10.3.4.4 Location of excavation
        if w_rt in ("internal_partial", "external_partial", "cover_pass"):
            p_lc = ctx.pqr_get("excavation_location") or "centerline"
            w_lc = ctx.wps_get("excavation_location") or "centerline"
            if p_lc != w_lc:
                msg = (
                    f"API 1104 Table 9 (10.3.4.4): Kısmi/kapak tamirde kazı yeri değişimi "
                    f"({p_lc} -> {w_lc}) Essential Variable ihlalidir."
                )
                violations.append(msg)
                checks.append(fail_check(
                    "Kazı Yeri (Excavation Location)",
                    "API 1104 Table 9 (10.3.4.4)",
                    msg
                ))
        
        # 10.3.4.5 Bevel angle ±25%
        p_bv = ctx.pqr_get("bevel_angle")
        w_bv = ctx.wps_get("bevel_angle")
        try:
            if p_bv is not None and w_bv is not None and float(p_bv) > 0:
                if abs(float(w_bv) - float(p_bv)) > 0.25 * float(p_bv):
                    msg = (
                        f"API 1104 Table 9 (10.3.4.5): Pah açısı değişimi ±%25 sınırını aşmıştır "
                        f"({p_bv}° -> {w_bv}°). Essential Variable ihlalidir."
                    )
                    violations.append(msg)
                    checks.append(fail_check(
                        "Pah Açısı (Bevel Angle)",
                        "API 1104 Table 9 (10.3.4.5)",
                        msg
                    ))
        except (ValueError, TypeError):
            checks.append(warning_check(
                "Pah Açısı (Bevel Angle)",
                "API 1104 Table 9 (10.3.4.5)",
                f"Pah açısı verisi geçersiz (sayısal değil): "
                f"{ctx.pqr_get('bevel_angle')!r} -> {ctx.wps_get('bevel_angle')!r}. "
                f"Denetim yapılamadı."
            ))
        
        # 10.2.6.2 Minimum repair area length (50 mm)
        w_len = ctx.wps_get("repair_area_length_mm")
        try:
            if w_len is not None and float(w_len) < 50.0:
                msg = (
                    f"API 1104 10.2.6.2: Tamir alanı uzunluğu ({w_len} mm), "
                    f"asgari 50 mm (2 in.) sınırının altındadır."
                )
                violations.append(msg)
                checks.append(fail_check(
                    "Tamir Alanı Uzunluğu",
                    "API 1104 10.2.6.2",
                    msg
                ))
        except (ValueError, TypeError):
            checks.append(warning_check(
                "Tamir Alanı Uzunluğu",
                "API 1104 10.2.6.2",
                f"Tamir alanı uzunluğu verisi geçersiz (sayısal değil): "
                f"{ctx.wps_get('repair_area_length_mm')!r}. Denetim yapılamadı."
            ))
        
        # Table 11 kuponları - info
        checks.append(pass_check(
            "Tamir Kuponları (Table 11)",
            "API 1104 Table 11",
            "Tamir tipine göre çekme/eğme (ince) veya çekme/yan eğme (kalın) kuponları "
            "Table 11'den hesaplanır; sertlik ve/veya Charpy orijinal kaynakta yapıldıysa "
            "tamirde de zorunludur."
        ))
    else:
        # ASME Section IX
        checks.append(warning_check(
            "Tamir Kaynağı (ASME)",
            "ASME Sec IX QW-409 / Referans Kod",
            "ASME Section IX'te ayrı bir tamir WPS kalifikasyonu yoktur; tamir, mevcut "
            "nitelikli WPS ve referans kod (örn. ASME B31.3) ile yapılır. Uygulama "
            "yöntemine bağlı QW-409 değişkenleri (polarite/akım/transfer modu) ve referans "
            "kodun onay, NDT ve tekrar-tamir şartları kontrol edilmelidir."
        ))
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}