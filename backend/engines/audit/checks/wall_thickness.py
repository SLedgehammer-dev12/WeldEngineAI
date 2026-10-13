"""
Audit Check: Wall Thickness Evaluation
API 1104 Table 1 / Table 20 / Table B.1
ASME Section IX Table QW-451.1
"""

from ..base import AuditContext, CheckResult, pass_check, fail_check, warning_check
from backend.engines.api1104_engine import get_api1104_qualified_thickness_range
from backend.engines.asme_engine import get_asme_test_specimens_and_range
from backend.engines.heat_input import (
    evaluate_annex_b_burn_through,
    evaluate_annex_b_hardness_detail,
)
from backend.engines.thermal_engine import get_material_metallurgy


def check_wall_thickness(ctx: AuditContext) -> CheckResult:
    """Check wall thickness compatibility."""
    checks = []
    violations = []
    qualified_ranges = {}
    
    pqr_t = ctx.pqr_float("wall_thickness_mm", 10.0)
    wps_t = ctx.wps_float("wall_thickness_mm", 10.0)
    
    if ctx.is_api:
        category = ctx.pqr_get("category", "Category I")
        std_route = ctx.pqr_get("standard_route", "section_5")
        if category == "Annex B":
            std_route = "annex_b"
        
        t_range_info = get_api1104_qualified_thickness_range(
            tested_t_mm=pqr_t,
            category=category,
            application_method=ctx.pqr_app,
            standard_route=std_route
        )
        t_min = t_range_info["t_min_mm"]
        t_max = t_range_info["t_max_mm"]
        qualified_ranges["wall_thickness"] = t_range_info["display_range"]
        
        is_t_ok = (wps_t >= t_min) if t_range_info["is_unlimited"] else (t_min <= wps_t <= t_max)
        if not is_t_ok:
            msg = (
                f"Et Kalınlığı Kapsama İhlali: WPS et kalınlığı ({wps_t} mm), "
                f"PQR ({pqr_t} mm, {category}, {std_route}) yasal kapsam alanı olan "
                f"[{t_range_info['display_range']}] sınırlarının dışındadır! "
                f"Referans Kural: {t_range_info['rule_basis']}"
            )
            violations.append(msg)
            checks.append(fail_check(
                "Et Kalınlığı Kapsamı (Wall Thickness Range)",
                "API 1104 Table 1 / Table 20 / Table B.1",
                msg
            ))
        else:
            checks.append(pass_check(
                "Et Kalınlığı Kapsamı (Wall Thickness Range)",
                "API 1104 Table 1 / Table 20 / Table B.1",
                f"WPS kalınlığı ({wps_t} mm) yasal aralıkta ({t_range_info['display_range']})."
            ))
        
        # Annex B In-Service Specific Burn-Through & Hardness Evaluation
        if std_route == "annex_b":
            wps_hi = ctx.wps_float("heat_input_kj_mm") or 0.95
            flow_rate = ctx.wps_get("flow_rate_m3s") or ctx.pqr_get("flow_rate_m3s")
            pressure = ctx.wps_get("pressure_bar") or ctx.pqr_get("pressure_bar")
            fluid = ctx.wps_get("fluid_type") or ctx.pqr_get("fluid_type") or "gas"
            
            bt_eval = evaluate_annex_b_burn_through(
                wps_t, wps_hi,
                flow_rate_m3s=flow_rate,
                pressure_bar=pressure,
                fluid_type=fluid
            )
            if bt_eval["risk_level"] == "CRITICAL_BURN_THROUGH_RISK":
                violations.append(bt_eval["warning"])
                checks.append(fail_check(
                    "Annex B Delinme Riski (Burn-Through)",
                    "API 1104 Annex B B.1",
                    bt_eval["warning"]
                ))
            else:
                checks.append(pass_check(
                    "Annex B Delinme Riski (Burn-Through)",
                    "API 1104 Annex B B.1",
                    f"Kalan et kalınlığı ({wps_t} mm) için delinme riski emniyetli "
                    f"seviyede ({bt_eval['risk_level']})."
                ))
            
            # API 1104 Tablo B.4 hesaplı sertlik değerlendirmesi
            _ce = ctx.pqr_float("ce_iiw")
            _ce_source = "PQR kaydı (ce_iiw)"
            if _ce is None:
                _bm = str(ctx.pqr_get("base_metal_1") or ctx.pqr_get("base_metal") or "")
                try:
                    _ce = get_material_metallurgy(_bm).get("ce_iiw")
                    _ce_source = f"malzeme kataloğu ({_bm or 'varsayılan'})"
                except (TypeError, ValueError):
                    _ce = None
            
            _ta = ctx.wps_float("fitting_thickness_mm") or ctx.pqr_float("fitting_thickness_mm")
            if _ta is None:
                _ta, _ta_note = wps_t, "ataşman kalınlığı verilmedi; boru kalınlığı kullanıldı"
            else:
                _ta_note = "ataşman (fitting) kalınlığı"
            
            _filler = str(ctx.wps_get("filler_metal_class") or ctx.pqr_get("filler_metal_class") or "").upper()
            _is_lohi = any(k in _filler for k in ("7018", "8018", "9018", "E71T-1", "ER70S", "ER80S"))
            _proc_type = "low_hydrogen_4ml" if _is_lohi else "any_process"
            _proc_note = "düşük hidrojen varsayımı (H≤4 ml/100g)" if _is_lohi else "muhafazakar satır (any_process)"
            
            _b4 = None
            if _ce is not None:
                try:
                    _b4 = evaluate_annex_b_hardness_detail(wps_t, _ta, float(_ce), _proc_type)
                except (TypeError, ValueError):
                    _b4 = None
            
            if _b4 is None:
                checks.append(warning_check(
                    "Annex B Sertlik (Table B.4)",
                    "API 1104 Annex B B.2.5.4.3 / Table B.4",
                    "Tablo B.4 hesabı için karbon eşdeğeri (CE_IIW) bulunamadı; "
                    "sertlik saha ölçümüyle doğrulanmalıdır."
                ))
            else:
                _hv = _b4["max_hardness_hv10"]
                qualified_ranges["annex_b_hardness"] = (
                    f"Tablo B.4 izin verilen maks. {_hv} HV10 "
                    f"(te={_b4['te_mm']} mm, CE={_b4['ce_iiw']})"
                )
                if _b4["is_clamped"]:
                    checks.append(warning_check(
                        "Annex B Sertlik (Table B.4)",
                        "API 1104 Annex B B.2.5.4.3 / Table B.4",
                        f"te={_b4['te_mm']} mm / CE={_b4['ce_iiw']} tablo aralığı dışında; "
                        f"sınır değere kısıtlandı ({'; '.join(_b4['warnings'])}). "
                        f"Hesaplanan maks. {_hv} HV10 saha sertlik ölçümüyle teyit edilmelidir."
                    ))
                else:
                    checks.append(pass_check(
                        "Annex B Sertlik (Table B.4)",
                        "API 1104 Annex B B.2.5.4.3 / Table B.4",
                        f"Tablo B.4 izin verilen maks. sertlik {_hv} HV10 "
                        f"(te={_b4['te_mm']} mm, CE={_b4['ce_iiw']} [{_ce_source}], "
                        f"{_ta_note}, {_proc_note}). Akışkan basıncı/debisi ve soğuma hızı "
                        "sahada izlenmeli; sertlik ve temper bead saha deneme kaynağında "
                        "teyit edilmelidir."
                    ))
                
                if not _b4["sour_service_compliant"]:
                    checks.append(warning_check(
                        "Annex B Sour Servis Sertlik Uyarısı",
                        "NACE MR0175 / ISO 15156 (Tablo B.4 sour için governing standard'a atıf yapar)",
                        f"Hesaplanan {_hv} HV10, sour servis 250 HV10 sınırını aşıyor. "
                        "Ekşi servis uygulamalarında governing standarda göre değerlendirme zorunludur."
                    ))
    elif ctx.is_iso:
        from backend.engines.iso15614_engine import get_iso15614_thickness_range
        iso_level = 1 if ("Level 1" in ctx.standard or "Seviye 1" in ctx.standard) else 2
        iso_range = get_iso15614_thickness_range(pqr_t, level=iso_level, is_multi_pass=True, impact_tested=ctx.impact_required)
        t_min = iso_range["min_mm"]
        t_max = iso_range["max_mm"]
        qualified_ranges["wall_thickness"] = iso_range["display"]
        if not (t_min <= wps_t <= t_max):
            msg = (
                f"EN ISO 15614-1 Kalınlık İhlali: WPS kalınlığı ({wps_t} mm) "
                f"nitelendirilen [{t_min} - {t_max} mm] aralığı dışındadır. "
                f"Kural: {iso_range['rule_basis']}"
            )
            violations.append(msg)
            checks.append(fail_check("EN ISO 15614-1 Et Kalınlığı", "Tablo 5/6", msg))
        else:
            checks.append(pass_check("EN ISO 15614-1 Et Kalınlığı", "Tablo 5/6", f"WPS kalınlığı ({wps_t} mm) uygundur ({iso_range['display']})."))
    else:
        pqr_proc = ctx.pqr_get("welding_process", "SMAW")
        side_sub = bool(ctx.pqr_get("side_bend_substitution", False))
        dep_t = ctx.pqr_get("deposit_thickness_t_mm")
        pqr_passes = ctx.pqr_get("passes", [])
        pqr_single_pass_over_13 = bool(
            (isinstance(pqr_passes, list) and any(
                isinstance(p, dict) and p.get("layer_thickness_mm", 0.0) > 13.0 
                for p in pqr_passes
            ))
            or (dep_t is not None and float(dep_t) > 13.0)
        )
        
        asme_range = get_asme_test_specimens_and_range(
            coupon_thickness_t_mm=pqr_t,
            welding_process=pqr_proc,
            side_bend_substitution=side_sub,
            deposit_thickness_t_mm=dep_t,
            impact_testing_required=ctx.impact_required,
            single_pass_over_13mm=pqr_single_pass_over_13
        )
        t_min = asme_range["qualified_thickness_range"]["min_base_metal_mm"]
        t_max = asme_range["qualified_thickness_range"]["max_base_metal_mm"]
        qualified_ranges["wall_thickness"] = asme_range["qualified_thickness_range"]["display"]
        
        if not (t_min <= wps_t <= t_max):
            msg = (
                f"ASME Section IX Table QW-451.1 İhlali: WPS kalınlığı ({wps_t} mm) "
                f"izin verilen [{t_min} - {t_max} mm] aralığı dışındadır."
            )
            violations.append(msg)
            checks.append(fail_check(
                "ASME Et Kalınlığı",
                "QW-451.1",
                msg
            ))
        else:
            checks.append(pass_check(
                "ASME Et Kalınlığı",
                "QW-451.1",
                f"WPS kalınlığı ({wps_t} mm) uygundur."
            ))
        
        # QW-403.9: Tek paso > 13 mm bir İHLAL DEĞİLDİR; nitelenen maks. temel metal 1.1T ile sınırlanır.
        wps_passes = ctx.wps_get("passes", [])
        if pqr_single_pass_over_13:
            cap_11t = round(1.1 * pqr_t, 2)
            if wps_t > cap_11t:
                msg = (
                    f"ASME QW-403.9: PQR'da tek pasoda > 13 mm birikinti nedeniyle nitelenen "
                    f"maksimum temel metal kalınlığı 2T yerine 1.1T = {cap_11t} mm'dir. "
                    f"WPS kalınlığı ({wps_t} mm) bu sınırı aşmaktadır!"
                )
                violations.append(msg)
                checks.append(fail_check(
                    "Tek Paso Kalınlık Sınırı (QW-403.9)",
                    "ASME QW-403.9",
                    msg
                ))
            else:
                checks.append(pass_check(
                    "Tek Paso Kalınlık Sınırı (QW-403.9)",
                    "ASME QW-403.9",
                    f"Tek paso > 13 mm: nitelenen maks. temel metal 1.1T = {cap_11t} mm; "
                    f"WPS kalınlığı ({wps_t} mm) uygundur."
                ))
        elif isinstance(wps_passes, list) and any(
            isinstance(p, dict) and p.get("layer_thickness_mm", 0.0) > 13.0 
            for p in wps_passes
        ):
            checks.append(warning_check(
                "Tek Paso Kalınlık Sınırı (QW-403.9)",
                "ASME QW-403.9",
                "WPS'te tek pasoda > 13 mm birikinti var; bu durumda nitelenen "
                "maks. temel metal 1.1T ile sınırlanır (ihlal değildir)."
            ))
        else:
            checks.append(pass_check(
                "Tek Paso Kalınlık Sınırı (QW-403.9)",
                "ASME QW-403.9 / QW-451.1 Not 3",
                "Tüm pasoların birikinti kalınlığı <= 13 mm (QW-403.9'a uygun)."
            ))
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}