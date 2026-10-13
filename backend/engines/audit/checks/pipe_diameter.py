"""
Audit Check: Pipe Diameter (OD) Evaluation
API 1104 Table 20 / Table A.1
ASME Section IX QW-451
"""

from ..base import AuditContext, CheckResult, pass_check, fail_check
from backend.engines.api1104_engine import get_api1104_qualified_diameter_range


def check_pipe_diameter(ctx: AuditContext) -> CheckResult:
    """Check pipe diameter compatibility."""
    checks = []
    violations = []
    qualified_ranges = {}
    
    is_plate = (
        ctx.pqr_get("product_form") == "plate" 
        or ctx.wps_get("product_form") == "plate"
    )
    pqr_d = ctx.pqr_get("pipe_od_mm", 219.1)
    wps_d = ctx.wps_get("pipe_od_mm", 219.1)
    
    if is_plate:
        checks.append(pass_check(
            "Boru Dış Çapı (Pipe OD)",
            "N/A (Plaka)",
            "Plaka kaynağı — boru çapı uygulanamaz (N/A)."
        ))
        qualified_ranges["pipe_diameter"] = "Uygulanamaz (Plaka Geometrisi)"
    elif ctx.is_api:
        std_route = ctx.pqr_get("standard_route", "section_5")
        d_range_info = get_api1104_qualified_diameter_range(
            tested_d_mm=pqr_d,
            application_method=ctx.pqr_app,
            standard_route=std_route
        )
        qualified_ranges["pipe_diameter"] = d_range_info["display_range"]
        
        if d_range_info["is_essential"]:
            d_min = d_range_info["d_min_mm"]
            d_max = d_range_info["d_max_mm"]
            is_d_ok = (wps_d >= d_min) if d_max is None else (d_min <= wps_d <= d_max)
            if not is_d_ok:
                msg = (
                    f"Boru Çapı Kapsama İhlali: Uygulama yöntemi ({ctx.pqr_app}) / "
                    f"{std_route} için boru çapı Essential Variable'dır. "
                    f"WPS çapı ({wps_d} mm), izin verilen "
                    f"[{d_range_info['display_range']}] aralığı dışındadır! "
                    f"Referans: {d_range_info['rule_basis']}"
                )
                violations.append(msg)
                checks.append(fail_check(
                    "Boru Dış Çapı (Pipe OD)",
                    "API 1104 Table 20 / Table A.1",
                    msg
                ))
            else:
                checks.append(pass_check(
                    "Boru Dış Çapı (Pipe OD)",
                    "API 1104 Table 20 / Table A.1",
                    f"WPS çapı ({wps_d} mm) yasal aralıkta ({d_range_info['display_range']})."
                ))
        else:
            checks.append(pass_check(
                "Boru Dış Çapı (Pipe OD)",
                "API 1104 Section 5.4.2",
                f"WPS Çapı ({wps_d} mm) - Section 5 Manuel/Yarı-Otomatik prosedür "
                f"kalifikasyonunda çap Essential Variable DEĞİLDİR; tüm çaplar nitelendirilmiştir."
            ))
    elif ctx.is_iso:
        from backend.engines.iso15614_engine import get_iso15614_diameter_range
        iso_level = 1 if ("Level 1" in ctx.standard or "Seviye 1" in ctx.standard) else 2
        d_range_info = get_iso15614_diameter_range(pqr_d, level=iso_level, product_form="pipe")
        qualified_ranges["pipe_diameter"] = d_range_info["display"]
        d_min = d_range_info["min_mm"]
        d_max = d_range_info["max_mm"]
        is_d_ok = (wps_d >= d_min) if d_max is None else (d_min <= wps_d <= d_max)
        if not is_d_ok:
            msg = (
                f"EN ISO 15614-1 Çap İhlali: WPS çapı ({wps_d} mm) "
                f"izin verilen [{d_range_info['display']}] aralığı dışındadır! "
                f"Kural: {d_range_info['rule_basis']}"
            )
            violations.append(msg)
            checks.append(fail_check("Boru Dış Çapı (Pipe OD)", "EN ISO 15614-1 Tablo 7", msg))
        else:
            checks.append(pass_check("Boru Dış Çapı (Pipe OD)", "EN ISO 15614-1 Tablo 7", f"WPS çapı ({wps_d} mm) yasal aralıkta ({d_range_info['display']})."))
    else:
        # ASME Section IX
        checks.append(pass_check(
            "Boru Dış Çapı",
            "ASME Section IX QW-451",
            f"ASME Sec. IX alın kaynaklarında prosedür için boru çapı Essential Variable "
            f"değildir. Tüm boru çapları nitelendirilmiştir."
        ))
        qualified_ranges["pipe_diameter"] = "Tüm Çaplar (All Diameters)"
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}