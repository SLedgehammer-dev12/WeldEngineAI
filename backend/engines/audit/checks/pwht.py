"""
Audit Check: PWHT & Postheat Evaluation
API 1104 5.4.2.14 / 5.4.2.13
ASME QW-407.1 / QW-406.11
"""

from ..base import AuditContext, CheckResult, pass_check, fail_check


def check_pwht_postheat(ctx: AuditContext) -> CheckResult:
    """Check PWHT and postheat compatibility."""
    checks = []
    violations = []
    qualified_ranges = {}
    
    # PWHT
    pqr_pwht = ctx.pqr_bool("pwht_applied")
    wps_pwht = ctx.wps_bool("pwht_applied")
    
    if pqr_pwht != wps_pwht:
        act = "eklenmesi" if wps_pwht else "çıkarılması"
        msg = (
            f"Gerilim Giderme (PWHT) Değişimi: PQR'da PWHT "
            f"{'uygulandı' if pqr_pwht else 'uygulanmadı'} iken WPS'te PWHT {act} "
            f"API 1104 Tablo 1 (5.4.2.14) ve ASME QW-407.1 uyarınca Essential Variable ihlalidir!"
        )
        violations.append(msg)
        checks.append(fail_check(
            "Isıl İşlem (PWHT)",
            "API 1104 5.4.2.14 / ASME QW-407",
            msg
        ))
    else:
        pwht_txt = "PWHT uygulandı" if wps_pwht else "PWHT uygulanmadı (Kaynak Sonrası Hali / As-Welded)"
        checks.append(pass_check(
            "Isıl İşlem (PWHT)",
            "API 1104 5.4.2.14 / ASME QW-407",
            f"PWHT durumu PQR ile eşleşiyor ({pwht_txt})."
        ))
    qualified_ranges["pwht"] = "PWHT Uygulanacak" if pqr_pwht else "None (As-Welded)"
    
    # Postheat / Hydrogen Bake-Out
    pqr_ph = ctx.pqr_get("postheat_applied")
    wps_ph = ctx.wps_get("postheat_applied")
    
    if pqr_ph is not None or wps_ph is not None:
        pqr_ph_b, wps_ph_b = bool(pqr_ph), bool(wps_ph)
        if pqr_ph_b != wps_ph_b:
            act = "kaldırılması" if pqr_ph_b else "eklenmesi"
            msg = (
                f"Postheat (Hidrojen Difüzyon Tavlaması) Değişimi: PQR'da postheat "
                f"{'uygulandı' if pqr_ph_b else 'uygulanmadı'} iken WPS'te {act} "
                f"API 1104 5.4.2.13 ve ASME QW-406.11 uyarınca Essential Variable ihlalidir!"
            )
            violations.append(msg)
            checks.append(fail_check(
                "Postheat (Hidrojen Bake-out)",
                "API 1104 5.4.2.13 / ASME QW-406.11",
                msg
            ))
        else:
            pqr_pht = ctx.pqr_float("postheat_temp_c")
            wps_pht = ctx.wps_float("postheat_temp_c")
            if pqr_ph_b and pqr_pht is not None and wps_pht is not None and wps_pht < pqr_pht - 33.0:
                msg = (
                    f"Postheat Sıcaklık Düşüşü: WPS postheat sıcaklığı ({wps_pht}°C), "
                    f"PQR değerinden ({pqr_pht}°C) 33 °C'den (60 °F) fazla düşmüştür! "
                    f"API 1104 5.4.2.13.b uyarınca ihlaldir."
                )
                violations.append(msg)
                checks.append(fail_check(
                    "Postheat (Hidrojen Bake-out)",
                    "API 1104 5.4.2.13.b",
                    msg
                ))
            else:
                ph_txt = "postheat uygulandı" if wps_ph_b else "postheat uygulanmadı"
                checks.append(pass_check(
                    "Postheat (Hidrojen Bake-out)",
                    "API 1104 5.4.2.13 / ASME QW-406.11",
                    f"Postheat durumu PQR ile eşleşiyor ({ph_txt})."
                ))
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}