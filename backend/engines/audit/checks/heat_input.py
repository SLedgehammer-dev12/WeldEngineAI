"""
Audit Check: Heat Input (API 1104 & ASME Essential Variable)
API 1104 5.4.2.8 / Annex A / Annex B / Table 20
ASME QW-409.1 / QW-409.26
"""

from typing import List, Dict, Any
from ..base import AuditContext, CheckResult, AuditCheck, pass_check, fail_check, warning_check
from backend.engines.heat_input import check_heat_input_category2_compliance


def _bead_count(p) -> int:
    try:
        return max(1, int(p.get("bead_count") or 1))
    except (TypeError, ValueError):
        return 1


def _pass_hi(p):
    for key in ("heat_input_kj_mm", "heat_input"):
        val = p.get(key)
        if val is None or val == "":
            continue
        try:
            return float(val)
        except (TypeError, ValueError):
            continue
    return None


def _split_pass_heat_input(ctx: AuditContext, checks: list, qualified_ranges: dict, pqr_hi) -> None:
    """Çoklu-bead (split-pass) katmanlarda ısı girdisi bütünlüğü/aralığı denetimi."""
    passes = None
    for src in (ctx.wps_get("passes"), ctx.pqr_get("passes")):
        if isinstance(src, list) and src:
            passes = [p for p in src if isinstance(p, dict)]
            break
    if not passes:
        return
    multi = [p for p in passes if _bead_count(p) > 1]
    if not multi:
        return

    rule = "ASME QW-409.1 / API 1104 5.4.2.8.c (Split-Pass)"
    his, missing = [], 0
    for p in multi:
        h = _pass_hi(p)
        if h is None:
            missing += 1
        else:
            his.append(h)
    if missing:
        checks.append(warning_check(
            "Çoklu-Bead Isı Girdisi",
            rule,
            f"{len(multi)} yan yana bead'li pasodan {missing} tanesinde ısı girdisi tanımlı değil. "
            "Her bead için ısı girdisi belirlenmelidir.",
        ))
    else:
        checks.append(pass_check(
            "Çoklu-Bead Isı Girdisi",
            rule,
            f"{len(multi)} çoklu-bead paso için ısı girdisi tanımlı "
            f"({min(his):.2f}–{max(his):.2f} kJ/mm).",
        ))

    lo = ctx.pqr_float("heat_input_min")
    up = ctx.pqr_float("heat_input_max")
    if lo is None and pqr_hi:
        lo = round(pqr_hi * 0.8, 3)
    if up is None and pqr_hi:
        up = round(pqr_hi * 1.2, 3)
    if lo is not None and up is not None and his:
        out = [h for h in his if h < lo or h > up]
        if out:
            checks.append(warning_check(
                "Çoklu-Bead Isı Girdisi Aralığı",
                rule,
                f"{len(out)} çoklu-bead paso ısı girdisi kalifiye aralık dışında "
                f"({lo}–{up} kJ/mm; en düşük {min(out):.2f}, en yüksek {max(out):.2f}).",
            ))
        else:
            qualified_ranges["split_pass_heat_input"] = f"{lo} - {up} kJ/mm"


def check_heat_input(ctx: AuditContext) -> CheckResult:
    """Check heat input compatibility."""
    checks: List[AuditCheck] = []
    violations: List[str] = []
    qualified_ranges: Dict[str, Any] = {}
    
    pqr_hi = ctx.pqr_float("heat_input_kj_mm")
    wps_hi = ctx.wps_float("heat_input_kj_mm")

    # Split-pass (çoklu-bead) katmanlarda ısı girdisi kontrolü (üst-düzey HI yoksa da çalışır)
    _split_pass_heat_input(ctx, checks, qualified_ranges, pqr_hi)

    if not (pqr_hi and wps_hi):
        return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}
    
    is_mech = (
        ctx.wps_get("application_method") in ["mechanized", "automatic"]
        or ctx.pqr_get("application_method") in ["mechanized", "automatic"]
    )
    is_cat2 = (
        ctx.pqr_get("category") == "Category II"
        or ctx.wps_get("category") == "Category II"
    )
    std_route_local = ctx.pqr_get("standard_route", "section_5")
    if (ctx.pqr_get("manufacturing_type") == "hot_tap" 
        or ctx.wps_get("manufacturing_type") == "hot_tap"):
        std_route_local = "annex_b"
    is_annex_b = std_route_local == "annex_b"
    is_annex_a = ctx.is_api and (
        std_route_local == "annex_a"
        or ctx.pqr_get("category") == "Annex A"
        or ctx.wps_get("category") == "Annex A"
    )
    
    if ctx.is_api and is_annex_b:
        # B.2.3.1.10: "specified heat input range" değişimi essential'dır
        pqr_lo = ctx.pqr_float("heat_input_min")
        pqr_up = ctx.pqr_float("heat_input_max")
        wps_lo = ctx.wps_float("heat_input_min")
        wps_up = ctx.wps_float("heat_input_max")
        rule_b = "API 1104 Annex B (B.2.3.1.10)"
        
        if None not in (pqr_lo, pqr_up, wps_lo, wps_up):
            qualified_ranges["heat_input"] = f"{pqr_lo} - {pqr_up} kJ/mm (belirtilen aralık)"
            if wps_lo >= pqr_lo and wps_up <= pqr_up:
                checks.append(pass_check(
                    "Isı Girdisi (Heat Input - Belirtilen Aralık)",
                    rule_b,
                    f"WPS aralığı ({wps_lo}-{wps_up} kJ/mm) PQR'da belirtilen "
                    f"aralık ({pqr_lo}-{pqr_up} kJ/mm) içinde."
                ))
            else:
                msg = (
                    f"Annex B ısı girdisi aralığı değişimi: WPS ({wps_lo}-{wps_up} kJ/mm), "
                    f"belirtilen PQR aralığı ({pqr_lo}-{pqr_up} kJ/mm) dışında! "
                    f"Essential Variable ihlalidir."
                )
                violations.append(msg)
                checks.append(fail_check(
                    "Isı Girdisi (Heat Input - Belirtilen Aralık)",
                    rule_b,
                    msg
                ))
        else:
            # Geriye dönük uyumluluk: aralık belirtilmemişse ±20% tarama yap
            hi_eval = check_heat_input_category2_compliance(pqr_hi, wps_hi)
            qualified_ranges["heat_input"] = (
                f"{hi_eval['min_allowed_kj_mm']} - {hi_eval['max_allowed_kj_mm']} "
                f"kJ/mm (±%20 tarama)"
            )
            if not hi_eval["is_compliant"]:
                checks.append(fail_check(
                    "Isı Girdisi (Heat Input - Belirtilen Aralık)",
                    rule_b,
                    hi_eval["message"]
                ))
            else:
                checks.append(pass_check(
                    "Isı Girdisi (Heat Input - Belirtilen Aralık)",
                    rule_b,
                    f"Annex B (tarama ±%20): {hi_eval['message']}"
                ))
    elif ctx.is_api:
        # Section 5/12: ±%20; Annex A not q): ±%10
        tol = 10.0 if is_annex_a else 20.0
        essential = is_cat2 or is_mech or is_annex_a or ctx.impact_required
        hi_eval = check_heat_input_category2_compliance(pqr_hi, wps_hi, tol)
        
        if is_annex_a:
            rule_ref = "API 1104 Annex A (A.3.2 not q, ±%10)"
            param_name = "Isı Girdisi (Heat Input ±%10 - Essential Variable)"
        elif is_mech:
            rule_ref = "API 1104 Tablo 20 (12.5.2.9.c)"
            param_name = "Isı Girdisi (Heat Input ±%20 - Essential Variable)"
        else:
            rule_ref = "API 1104 5.4.2.8.c"
            param_name = "Isı Girdisi (Heat Input ±%20 - Essential Variable)"
        
        if essential or is_cat2 or ctx.impact_required:
            if not hi_eval["is_compliant"]:
                violations.append(f"{rule_ref} Essential Variable İhlali: {hi_eval['message']}")
                checks.append(fail_check(param_name, rule_ref, hi_eval["message"]))
            else:
                checks.append(pass_check(
                    param_name,
                    rule_ref,
                    f"{rule_ref} Essential Variable uyumlu: {hi_eval['message']}"
                ))
            qualified_ranges["heat_input"] = (
                f"{hi_eval['min_allowed_kj_mm']} - {hi_eval['max_allowed_kj_mm']} "
                f"kJ/mm (±%{tol:.0f})"
            )
        else:
            # Category I Manual / Semiautomatic procedure monitoring per §5.3.2.6
            qualified_ranges["heat_input"] = (
                f"{hi_eval['min_allowed_kj_mm']} - {hi_eval['max_allowed_kj_mm']} "
                f"kJ/mm (±%{tol:.0f})"
            )
            if not hi_eval["is_compliant"]:
                warn_msg = (
                    f"API 1104 §5.3.2.6 Uyarısı: Isı girdisi PQR referansından "
                    f"%{hi_eval['delta_percent']:+} sapmıştır. "
                    f"(İzin verilen işletme aralığı: {hi_eval['min_allowed_kj_mm']} - "
                    f"{hi_eval['max_allowed_kj_mm']} kJ/mm)."
                )
                checks.append(warning_check(
                    "Isı Girdisi (Heat Input - §5.3.2.6 İzleme)",
                    "API 1104 §5.3.2.6",
                    warn_msg
                ))
            else:
                checks.append(pass_check(
                    "Isı Girdisi (Heat Input - §5.3.2.6 İzleme)",
                    "API 1104 §5.3.2.6",
                    f"API 1104 §5.3.2.6 uyarınca ısı girdisi nominal işletme aralığında "
                    f"({wps_hi} kJ/mm)."
                ))
    else:
        # ASME QW-409.1: ARTIŞ essential variable'dır (tokluk şartında supplementary essential)
        if ctx.impact_required:
            if wps_hi > pqr_hi:
                msg = (
                    f"ASME QW-409.1: Isı girdisi artışı ({wps_hi} > {pqr_hi} kJ/mm) "
                    f"Essential Variable ihlalidir!"
                )
                violations.append(msg)
                checks.append(fail_check(
                    "Isı Girdisi (Heat Input - Artış)",
                    "ASME QW-409.1",
                    msg
                ))
            else:
                checks.append(pass_check(
                    "Isı Girdisi (Heat Input - Artış)",
                    "ASME QW-409.1",
                    f"Isı girdisi artışı yok ({wps_hi} <= {pqr_hi} kJ/mm)."
                ))
            qualified_ranges["heat_input"] = f"artış yok (PQR {pqr_hi} kJ/mm, QW-409.1)"
            
            pqr_first = ctx.pqr_float("first_layer_heat_input_kj_mm")
            wps_first = ctx.wps_float("first_layer_heat_input_kj_mm")
            if pqr_first and wps_first and wps_first > pqr_first * 1.10:
                msg = (
                    f"ASME QW-409.26: İlk katman ısı girdisi artışı "
                    f"({wps_first} > {round(pqr_first * 1.10, 3)} kJ/mm, +%10) ihlalidir!"
                )
                violations.append(msg)
                checks.append(fail_check(
                    "İlk Katman Isı Girdisi (QW-409.26)",
                    "ASME QW-409.26",
                    msg
                ))
        else:
            # Tokluk şartı yoksa QW-409.1 supplementary essential değildir: bilgilendirme izlemesi
            hi_eval = check_heat_input_category2_compliance(pqr_hi, wps_hi)
            qualified_ranges["heat_input"] = (
                f"{hi_eval['min_allowed_kj_mm']} - {hi_eval['max_allowed_kj_mm']} "
                f"kJ/mm (bilgilendirme)"
            )
            if not hi_eval["is_compliant"]:
                checks.append(warning_check(
                    "Isı Girdisi (Heat Input - İzleme)",
                    "ASME QW-409.1",
                    f"Isı girdisi %{hi_eval['delta_percent']:+} saptı; tokluk şartı olmadığından "
                    f"supplementary essential değildir (bilgilendirme)."
                ))
            else:
                checks.append(pass_check(
                    "Isı Girdisi (Heat Input - İzleme)",
                    "ASME QW-409.1",
                    f"Isı girdisi nominal aralıkta ({wps_hi} kJ/mm)."
                ))
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}