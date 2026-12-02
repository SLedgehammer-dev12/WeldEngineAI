"""
Audit Check: Welding Position & Progression
API 1104 5.4.2.5 / 5.4.2.9
ASME Section IX QW-405.1 / QW-405.2 / QW-405.3 / QW-461.9
"""

from typing import List, Dict, Any
from ..base import (
    AuditContext, CheckResult, AuditCheck, pass_check, fail_check, normalize_position, normalize_progression,
    ASME_POSITION_MATRIX_GROOVE, ASME_POSITION_MATRIX_FILLET, is_fillet_position
)


def check_position_progression(ctx: AuditContext) -> CheckResult:
    """Check position and progression compatibility."""
    checks: List[AuditCheck] = []
    violations: List[str] = []
    qualified_ranges: Dict[str, Any] = {}
    
    pqr_pos = normalize_position(ctx.pqr_get("position", "5G"))
    wps_pos = normalize_position(ctx.wps_get("position", "5G"))
    pqr_prog = normalize_progression(ctx.pqr_get("progression", "vertical_down"))
    wps_prog = normalize_progression(ctx.wps_get("progression", "vertical_down"))
    
    if ctx.is_api:
        # Roll vs Fixed check (Alın / Groove ve Köşe / Fillet pozisyonları)
        is_groove_roll_to_fixed = "1G" in pqr_pos and ("5G" in wps_pos or "6G" in wps_pos or "2G" in wps_pos)
        is_fillet_roll_to_fixed = "1F" in pqr_pos and any(k in wps_pos for k in ("2F", "5F", "6F"))
        if is_groove_roll_to_fixed or is_fillet_roll_to_fixed:
            roll_code = "1F Roll" if is_fillet_roll_to_fixed else "1G Roll"
            msg = (
                f"API 1104 Table 1 (5.4.2.5): Döner pozisyondan ({roll_code}) sabit pozisyona "
                f"(Fixed {wps_pos}) geçiş Essential Variable ihlalidir. Sabit pozisyon testi gereklidir."
            )
            violations.append(msg)
            checks.append(fail_check(
                "Kaynak Pozisyonu (5.4.2.5 Roll vs Fixed)",
                "API 1104 5.4.2.5",
                msg
            ))
        else:
            fixed_note = ""
            if "5G" in pqr_pos and "1G" in wps_pos:
                fixed_note = " (Fixed 5G döner 1G pozisyonunu kalifiye eder)"
            elif ("5F" in pqr_pos or "6F" in pqr_pos) and "1F" in wps_pos:
                fixed_note = f" (Fixed {pqr_pos} döner 1F köşe pozisyonunu kalifiye eder)"
            checks.append(pass_check(
                "Kaynak Pozisyonu (5.4.2.5 Roll vs Fixed)",
                "API 1104 5.4.2.5",
                f"Pozisyon uygun ({wps_pos}){fixed_note}."
            ))
        
        # Progression check
        is_hybrid_ok = (
            pqr_prog == wps_prog 
            or (pqr_prog in ["hybrid", "combination"] and wps_prog in ["hybrid", "combination"])
        )
        if not is_hybrid_ok and pqr_prog != wps_prog:
            msg = (
                f"API 1104 Table 1 (5.4.2.9): Kaynak yönü değişimi "
                f"({pqr_prog} -> {wps_prog}) Essential Variable ihlalidir! "
                f"Requalification gerekir."
            )
            violations.append(msg)
            checks.append(fail_check(
                "Kaynak Yönü (Progression)",
                "API 1104 5.4.2.9",
                msg
            ))
        else:
            checks.append(pass_check(
                "Kaynak Yönü (Progression)",
                "API 1104 5.4.2.9",
                f"İlerleme yönü uyumlu ({wps_prog})."
            ))
    else:
        # ASME Section IX
        # Geometri tespiti: köşe (fillet) mi, oluk (groove) mu?
        _jt_txt = (str(ctx.wps_get("joint_type") or "") + " " + str(ctx.pqr_get("joint_type") or "")).lower()
        fillet_geom = (
            "fillet" in _jt_txt or "köşe" in _jt_txt or "kose" in _jt_txt or "corner" in _jt_txt
            or is_fillet_position(pqr_pos) or is_fillet_position(wps_pos)
        )

        if fillet_geom:
            # ASME QW-461.4: köşe (fillet) kaynağı pozisyon matrisi
            allowed_pos = ASME_POSITION_MATRIX_FILLET.get(pqr_pos, [pqr_pos])
            is_base_pos_qualified = wps_pos in allowed_pos or "ALL" in allowed_pos
            if not is_base_pos_qualified:
                msg = (
                    f"ASME Section IX QW-461.4: PQR köşe pozisyonu ({pqr_pos}), "
                    f"WPS pozisyonunu ({wps_pos}) kapsamaz! "
                    f"(İzin verilen pozisyonlar: {allowed_pos}). "
                    f"Tarama matrisidir; nihai kapsam standart metni ve şartnameye göre teyit edilmelidir."
                )
                violations.append(msg)
                checks.append(fail_check(
                    "ASME Köşe Kaynak Pozisyonu",
                    "ASME QW-461.4",
                    msg
                ))
            else:
                checks.append(pass_check(
                    "ASME Köşe Kaynak Pozisyonu",
                    "ASME QW-405.1 / QW-461.4",
                    f"PQR {pqr_pos} köşe pozisyonu WPS {wps_pos} pozisyonunu kalifiye eder."
                ))
        else:
            # 1. Base Essential Variable: Table QW-461.9 groove weld position matrix
            allowed_pos = ASME_POSITION_MATRIX_GROOVE.get(pqr_pos, [pqr_pos])
            is_base_pos_qualified = (
                wps_pos in allowed_pos
                or ("ALL" in allowed_pos and wps_pos != "6GR")
            )

            # Special Rule: 6GR (Restricted Ring for T-, K-, Y-joints)
            if wps_pos == "6GR" and pqr_pos != "6GR":
                is_base_pos_qualified = False

            if not is_base_pos_qualified:
                if wps_pos == "6GR":
                    msg = (
                        "ASME Section IX Table QW-461.9 / AWS D1.1: 6GR pozisyonu "
                        "(Kısıtlama Halkalı / Restriction Ring) standart 6G PQR ile "
                        "kalifiye edilemez! T-, K-, Y-bağlantıları için 6GR test kuponu zorunludur."
                    )
                else:
                    msg = (
                        f"ASME Section IX Table QW-461.9: PQR test pozisyonu ({pqr_pos}), "
                        f"WPS pozisyonunu ({wps_pos}) kapsamaz! "
                        f"(İzin verilen pozisyonlar: {allowed_pos}). "
                        f"Not: 5G pozisyonu yatay (2G) oluk kaynağını kalifiye etmez."
                    )
                violations.append(msg)
                checks.append(fail_check(
                    "ASME Kaynak Pozisyonu",
                    "ASME QW-461.9",
                    msg
                ))
            else:
                checks.append(pass_check(
                    "ASME Kaynak Pozisyonu",
                    "ASME QW-405.1 / QW-461.9",
                    f"PQR {pqr_pos} pozisyonu WPS {wps_pos} pozisyonunu kalifiye eder."
                ))
        
        # 2. Supplementary Essential Variable: QW-405.2 (when notch toughness / CVN is required)
        # Köşe (fillet) kaynağında QW-405.2 pozisyon/dikey-yukarı mantığı uygulanmaz.
        if ctx.impact_required and not fillet_geom:
            pqr_prog_clean = str(pqr_prog).lower()
            wps_prog_clean = str(wps_prog).lower()
            is_pqr_uphill = "up" in pqr_prog_clean or "dikey yukarı" in pqr_prog_clean
            is_wps_uphill = "up" in wps_prog_clean or "dikey yukarı" in wps_prog_clean
            
            if (not is_pqr_uphill) and is_wps_uphill and wps_pos in ["3G", "5G", "6G"]:
                msg = (
                    f"ASME Section IX QW-405.2 (Supplementary Essential Variable): "
                    f"Darbe tokluğu (CVN) gerektiğinde, dikey yukarı ilerlemeye geçiş "
                    f"({pqr_prog} -> {wps_prog}) veya {wps_pos} dikey yukarı pozisyonu ilavesi "
                    f"PQR yeterlilik testi gerektirir!"
                )
                violations.append(msg)
                checks.append(fail_check(
                    "ASME Kaynak Pozisyonu (QW-405.2 CVN)",
                    "ASME QW-405.2",
                    msg
                ))
            elif pqr_pos != wps_pos:
                if is_pqr_uphill and is_base_pos_qualified:
                    details_msg = (
                        f"ASME QW-405.2: PQR dikey yukarı ({pqr_pos} uphill) testi, "
                        f"QW-405.2 ve Tablo QW-461.9 uyarınca {wps_pos} pozisyonunu kapsar. "
                        f"(Not: Proje spesifikasyonunda ilave tokluk testi istenebilir)."
                    )
                    checks.append(pass_check(
                        "ASME Kaynak Pozisyonu (QW-405.2 CVN)",
                        "ASME QW-405.2 / QW-461.9",
                        details_msg
                    ))
                else:
                    msg = (
                        f"ASME Section IX QW-405.2: Darbe tokluğu şartında "
                        f"({pqr_pos} -> {wps_pos}) pozisyon değişimi Supplementary Essential "
                        f"Variable ihlalidir!"
                    )
                    violations.append(msg)
                    checks.append(fail_check(
                        "ASME Kaynak Pozisyonu (QW-405.2 CVN)",
                        "ASME QW-405.2",
                        msg
                    ))
            else:
                checks.append(pass_check(
                    "ASME Kaynak Pozisyonu (QW-405.2 CVN)",
                    "ASME QW-405.2",
                    f"Tokluk şartı altında pozisyon ({wps_pos}) uyumludur."
                ))
        
        # ASME Progression (QW-405.1 & QW-405.3)
        has_root_backgouge = ctx.wps_bool("backgouged_root")
        pqr_backgouged_only = ctx.pqr_bool("backgouged_root") and not has_root_backgouge
        
        if pqr_prog != wps_prog:
            if has_root_backgouge:
                details_text = (
                    "ASME QW-405.3 İstisnası: Kök paso arkadan oyulup sağlam metale "
                    "kaynaklandığından (backgouged to sound metal) kök yön muafiyeti geçerlidir."
                )
                checks.append(pass_check(
                    "Kaynak Yönü",
                    "ASME QW-405.1 / QW-405.3",
                    details_text
                ))
            else:
                backing_note = (
                    " (Not: Altlık [backing] varlığı tek başına genel dolgu/kapak pasolarında "
                    "yön değişimini muaf kılmaz; kök sağlam metale kadar oyulmalıdır [QW-405.3])."
                    if (ctx.wps_bool("backing_used") or ctx.pqr_bool("backing_used") 
                        or ctx.wps_bool("backing") or ctx.pqr_bool("backing")) else ""
                )
                qw4053_note = (
                    " (PQR'da kök oyulmuş olsa bile aday WPS'te backgouged_root "
                    "belirtilmediğinden QW-405.3 muafiyeti uygulanamaz.)"
                    if pqr_backgouged_only else ""
                )
                msg = (
                    f"ASME Sec IX QW-405.1: Dikey kaynakta yön değişimi "
                    f"({pqr_prog} -> {wps_prog}) Essential Variable ihlalidir!"
                    f"{backing_note}{qw4053_note}"
                )
                violations.append(msg)
                checks.append(fail_check(
                    "Kaynak Yönü",
                    "ASME QW-405.1",
                    msg
                ))
        else:
            checks.append(pass_check(
                "Kaynak Yönü",
                "ASME QW-405.1",
                "Kaynak yönü uyumlu."
            ))
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}