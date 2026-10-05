"""
Audit Check: Preheat & Interpass Temperature
API 1104 5.4.2.9.a/b / 5.4.2.10
ASME QW-406.1 / QW-406.3
"""

from ..base import AuditContext, CheckResult, pass_check, fail_check, warning_check


def check_preheat_interpass(ctx: AuditContext) -> CheckResult:
    """Check preheat and interpass temperature compatibility."""
    checks = []
    violations = []
    qualified_ranges = {}
    
    # Preheat
    pqr_preheat = ctx.pqr_float("preheat_c", 20.0)
    wps_preheat = ctx.wps_float("preheat_c", 20.0)
    
    if ctx.is_api:
        if wps_preheat < pqr_preheat:
            msg = (
                f"API 1104 5.4.2.9.a: Ön ısıtma sıcaklığı düşüşü "
                f"({wps_preheat}°C < {pqr_preheat}°C) Essential Variable ihlalidir!"
            )
            violations.append(msg)
            checks.append(fail_check(
                "Ön Isıtma Sıcaklığı (Preheat)",
                "API 1104 5.4.2.9.a",
                msg
            ))
        else:
            checks.append(pass_check(
                "Ön Isıtma Sıcaklığı (Preheat)",
                "API 1104 5.4.2.9.a",
                f"Ön ısıtma ({wps_preheat}°C >= {pqr_preheat}°C) uygundur."
            ))
    else:
        # ASME Section IX QW-406.1: Decrease of more than 55°C (100°F) is Essential Variable
        if wps_preheat < (pqr_preheat - 55.0):
            msg = (
                f"ASME Section IX QW-406.1: Ön ısıtma sıcaklığı ({wps_preheat}°C), "
                f"PQR değerinden ({pqr_preheat}°C) 55°C'den (100°F) fazla düşmüştür! "
                f"Essential Variable ihlalidir."
            )
            violations.append(msg)
            checks.append(fail_check(
                "ASME Ön Isıtma Sıcaklığı",
                "ASME QW-406.1",
                msg
            ))
        elif wps_preheat < pqr_preheat:
            checks.append(warning_check(
                "ASME Ön Isıtma Sıcaklığı",
                "ASME QW-406.1",
                f"Ön ısıtma PQR'a göre düşmüştür ({wps_preheat}°C < {pqr_preheat}°C) "
                f"ancak 55°C yasal sınır dahilindedir."
            ))
        else:
            checks.append(pass_check(
                "ASME Ön Isıtma Sıcaklığı",
                "ASME QW-406.1",
                f"Ön ısıtma ({wps_preheat}°C >= {pqr_preheat}°C) uygundur."
            ))
    qualified_ranges["min_preheat"] = f">= {pqr_preheat}°C"
    
    # API 1104 5.4.2.9.b: Unheated qualification minimum ambient temperature 16°C (60°F)
    if ctx.is_api and pqr_preheat < 16.0 and wps_preheat < 16.0:
        msg = (
            "API 1104 Madde 5.4.2.9.b: Ön ısıtmasız yapılan kalifikasyonlarda "
            "çalışma ortam sıcaklığı min. 16°C (60°F) olmalıdır."
        )
        checks.append(warning_check(
            "Asgari Ortam Sıcaklığı",
            "API 1104 5.4.2.9.b",
            msg
        ))
    
    # Interpass temperature
    pqr_interpass = ctx.pqr_float("max_interpass_c", 250.0)
    wps_interpass = ctx.wps_float("max_interpass_c", 250.0)
    interpass_increase = wps_interpass - pqr_interpass
    
    if wps_interpass > 260.0:
        msg = (
            f"Şirket Şartnamesi Tavsiyesi: Pasolar arası sıcaklık ({wps_interpass}°C), "
            f"önerilen üst sınır olan 260°C'yi (500°F) aşıyor. C-Mn çeliklerde aşırı "
            f"tane irileşmesi riskine karşı dikkat edilmelidir."
        )
        checks.append(warning_check(
            "Pasolar Arası Sıcaklık (Interpass)",
            "Şirket Şartnamesi Tavsiyesi (>260°C)",
            msg
        ))
    
    if ctx.is_api:
        # API 1104 5.4.2.10: Interpass increase > 55°C (100°F) is Essential Variable FOR ALL CATEGORIES
        if interpass_increase > 55.0:
            msg = (
                f"API 1104 5.4.2.10: Pasolar arası sıcaklık artışı "
                f"({interpass_increase:.1f}°C), PQR değerinden ({pqr_interpass}°C) "
                f"55°C'den (100°F) fazla artmıştır! Essential Variable ihlalidir."
            )
            violations.append(msg)
            checks.append(fail_check(
                "Pasolar Arası Sıcaklık (Interpass)",
                "API 1104 5.4.2.10",
                msg
            ))
        else:
            checks.append(pass_check(
                "Pasolar Arası Sıcaklık (Interpass)",
                "API 1104 5.4.2.10 / ASME QW-406.3",
                f"Interpass sıcaklık artışı ({interpass_increase:.1f}°C <= 55°C) uygundur."
            ))
    else:
        # ASME QW-406.3: Interpass increase > 55°C is Essential Variable ONLY when impact testing required
        if ctx.impact_required and interpass_increase > 55.0:
            msg = (
                f"ASME QW-406.3: Pasolar Arası Sıcaklık Artışı "
                f"({interpass_increase:.1f}°C) 55°C'yi aşıyor! "
                f"Tokluk şartlarında Essential Variable ihlalidir."
            )
            violations.append(msg)
            checks.append(fail_check(
                "Pasolar Arası Sıcaklık (Interpass)",
                "ASME QW-406.3",
                msg
            ))
        else:
            checks.append(pass_check(
                "Pasolar Arası Sıcaklık (Interpass)",
                "API 1104 5.4.2.10 / ASME QW-406.3",
                f"Interpass sıcaklığı ({wps_interpass}°C <= maks. izin verilen) uygundur."
            ))
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}