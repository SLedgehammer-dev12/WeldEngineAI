"""
Heat Input and Thermal Analysis Engine
Compliant with:
- API 1104 22nd Edition (Section 5.3.2.6 Equations 1, 2, 3 and Annex B)
- ASME Section IX QW-409.1
"""

import math
from typing import Dict, Any, Optional

PROCESS_EFFICIENCY = {
    "SMAW": 0.80,
    "GTAW": 0.60,
    "GMAW": 0.85,
    "GMAW-P": 0.85,
    "FCAW": 0.80,
    "FCAW-G": 0.80,
    "FCAW-S": 0.80,
    "PAW": 0.60,
    "SAW": 1.00
}

def calculate_arc_energy(
    voltage: float, 
    amperage: float, 
    travel_speed_mm_min: float
) -> float:
    """
    API 1104 22nd Ed. Section 5.3.2.6 Equation (1) & ASME Section IX QW-409.1:
    Gross Arc Energy (kJ/mm): E = (60 * V * A) / (1000 * S)
    This is the standard value recorded on PQR and verified under Category II (+/-20%).
    """
    for _name, _val in (("Gerilim", voltage), ("Akım", amperage), ("İlerleme hızı", travel_speed_mm_min)):
        try:
            _f = float(_val)
        except (TypeError, ValueError):
            raise ValueError(f"{_name} sayısal olmalıdır.")
        if not math.isfinite(_f) or _f <= 0:
            raise ValueError(f"{_name} pozitif ve sonlu olmalıdır.")
    if travel_speed_mm_min <= 0:
        raise ValueError("İlerleme hızı (travel speed) 0'dan büyük olmalıdır.")
    return round((60.0 * voltage * amperage) / (1000.0 * travel_speed_mm_min), 3)

def calculate_heat_input_standard(
    voltage: float, 
    amperage: float, 
    travel_speed_mm_min: float
) -> float:
    """
    API 1104 22nd Ed. Section 5.3.2.6 Equation (1) Standard Heat Input / Arc Energy.
    """
    return calculate_arc_energy(voltage, amperage, travel_speed_mm_min)

def calculate_net_heat_input(
    voltage: float,
    amperage: float,
    travel_speed_mm_min: float,
    welding_process: str = "SMAW"
) -> float:
    """
    ISO/TR 18491 & EN 1011-1 Thermal Efficiency Corrected Net Heat Input:
    Q_net (kJ/mm) = k * Arc Energy
    Used for metallographic cooling rate (t8/5), HAZ microstructure, and Annex B thermal models.
    """
    arc_e = calculate_arc_energy(voltage, amperage, travel_speed_mm_min)
    proc = str(welding_process or "").strip().upper()
    if proc not in PROCESS_EFFICIENCY:
        raise ValueError(
            f"Bilinmeyen kaynak prosesi: '{welding_process}'. Geçerli: {', '.join(sorted(PROCESS_EFFICIENCY))}"
        )
    return round(PROCESS_EFFICIENCY[proc] * arc_e, 3)

def calculate_heat_input_waveform_energy(
    instantaneous_energy_kj: float, 
    weld_length_mm: float
) -> float:
    """
    API 1104 22nd Ed. Section 5.3.2.6 Equation (2):
    HI (kJ/mm) = E_I / L
    """
    if not math.isfinite(float(weld_length_mm)) or weld_length_mm <= 0:
        raise ValueError("Kaynak uzunluğu (weld length) pozitif ve sonlu olmalıdır.")
    if not math.isfinite(float(instantaneous_energy_kj)) or instantaneous_energy_kj < 0:
        raise ValueError("Anlık enerji negatif veya sonsuz olamaz.")
    return round(instantaneous_energy_kj / weld_length_mm, 3)

def calculate_heat_input_waveform_power(
    instantaneous_power_w: float, 
    arc_time_s: float, 
    weld_length_mm: float
) -> float:
    """
    API 1104 22nd Ed. Section 5.3.2.6 Equation (3):
    HI (kJ/mm) = (P_I * Ts) / (1000 * L)
    """
    if not math.isfinite(float(weld_length_mm)) or weld_length_mm <= 0:
        raise ValueError("Kaynak uzunluğu (weld length) pozitif ve sonlu olmalıdır.")
    for _name, _val in (("Anlık güç", instantaneous_power_w), ("Ark süresi", arc_time_s)):
        if not math.isfinite(float(_val)) or float(_val) < 0:
            raise ValueError(f"{_name} negatif veya sonsuz olamaz.")
    return round((instantaneous_power_w * arc_time_s) / (1000.0 * weld_length_mm), 3)

def check_heat_input_category2_compliance(
    pqr_heat_input: float, 
    wps_heat_input: float, 
    tolerance_pct: float = 20.0
) -> Dict[str, Any]:
    """
    API 1104 Table 1 (5.4.2.8.c):
    A change in heat input exceeding ±20% of that recorded during qualification.
    """
    def _invalid(msg: str) -> Dict[str, Any]:
        return {
            "is_compliant": False,
            "pqr_heat_input_kj_mm": pqr_heat_input,
            "wps_heat_input_kj_mm": wps_heat_input,
            "min_allowed_kj_mm": None,
            "max_allowed_kj_mm": None,
            "delta_percent": None,
            "message": f"Değerlendirilemedi: {msg}",
            "error": msg,
        }

    try:
        pqr_val = float(pqr_heat_input)
        wps_val = float(wps_heat_input)
    except (TypeError, ValueError):
        return _invalid("Isı girdisi değerleri sayısal olmalıdır.")
    if not math.isfinite(pqr_val) or pqr_val <= 0:
        return _invalid("PQR ısı girdisi geçersiz (0, boş veya sonsuz).")
    if not math.isfinite(wps_val) or wps_val < 0:
        return _invalid("WPS ısı girdisi geçersiz (negatif veya sonsuz).")
    pqr_heat_input, wps_heat_input = pqr_val, wps_val
    min_allowed = round(pqr_heat_input * (1.0 - tolerance_pct / 100.0), 3)
    max_allowed = round(pqr_heat_input * (1.0 + tolerance_pct / 100.0), 3)
    is_compliant = min_allowed <= wps_heat_input <= max_allowed
    delta_pct = round(((wps_heat_input - pqr_heat_input) / pqr_heat_input) * 100.0, 1)

    return {
        "is_compliant": is_compliant,
        "pqr_heat_input_kj_mm": pqr_heat_input,
        "wps_heat_input_kj_mm": wps_heat_input,
        "min_allowed_kj_mm": min_allowed,
        "max_allowed_kj_mm": max_allowed,
        "delta_percent": delta_pct,
        "message": (
            f"Uygun: Isı girdisi %{delta_pct:+} değişimle izin verilen ±%{tolerance_pct:.0f} sınırları içinde."
            if is_compliant else
            f"UYGUNSUZLUK: Isı girdisi ({wps_heat_input} kJ/mm) PQR referansından ({pqr_heat_input} kJ/mm) "
            f"%{delta_pct:+} sapmıştır. (İzin verilen aralık: {min_allowed} - {max_allowed} kJ/mm). Requalification gerekir!"
        )
    }

def evaluate_annex_b_burn_through(
    remaining_wall_thickness_mm: float, 
    heat_input_kj_mm: float,
    flow_rate_m3s: Optional[float] = None,
    pressure_bar: Optional[float] = None,
    fluid_type: str = "gas",
) -> Dict[str, Any]:
    """
    API 1104 Annex B In-Service Welding:
    Evaluate burn-through risk when remaining thickness is < 6.4 mm (0.250 in).

    NOT: İnce cidar emniyet sınırı tarama amaçlı bir yaklaşımdır
    (max_safe_hi = max(0.6, 0.4 + 0.12·t)); akışkan debisi/basıncı içeren
    tam termal analiz (PRCI L51660/L51837) yerine geçmez.
    
    Geliştirilmiş model: PRCI tabanlı akışkan soğuma etkisi modeli
    - Akışkan hızı ve basıncı soğuma hızını etkiler
    - Gaz sıvıdan daha hızlı soğutur (daha yüksek delinme riski)
    - Basınç artışı soğumayı hızlandırır
    """
    is_thin_wall = remaining_wall_thickness_mm < 6.35
    risk_level = "LOW"
    warning = ""
    max_safe_hi = None

    if is_thin_wall:
        # Temel model: max_safe_hi = max(0.6, 0.4 + 0.12 * t)
        base_max_safe = max(0.6, 0.4 + 0.12 * remaining_wall_thickness_mm)
        
        # PRCI tabanlı akışkan soğuma düzeltme faktörü
        # Gaz soğutma faktörü ~1.5-2.5x, sıvı ~1.0-1.5x
        flow_factor = 1.0
        if flow_rate_m3s is not None and flow_rate_m3s > 0:
            # Reynolds sayısına bağlı düzeltme (basitleştirilmiş)
            re_factor = min(max(flow_rate_m3s * 1000, 0.5), 3.0)  # 0.5-3.0 aralığında
            if fluid_type.lower() == "gas":
                flow_factor = 1.5 * re_factor  # Gaz soğutma daha etkili
            elif fluid_type.lower() == "liquid":
                flow_factor = 1.0 + 0.5 * re_factor
            else:
                flow_factor = 1.2 * re_factor
        
        pressure_factor = 1.0
        if pressure_bar is not None and pressure_bar > 0:
            # Basınç artışı soğumayı hızlandırır (sıvı için ~1% per bar, gaz için ~2% per bar)
            if fluid_type.lower() == "gas":
                pressure_factor = 1.0 + 0.02 * pressure_bar
            else:
                pressure_factor = 1.0 + 0.01 * pressure_bar
        
        # Kombine soğuma faktörü (maksimum 3x güvenli taraf)
        cooling_factor = min(flow_factor * pressure_factor, 3.0)
        
        # Güvenli ısı girdisi = temel / soğuma_faktörü (daha soğuk = daha az güvenli HI)
        max_safe_hi = base_max_safe / cooling_factor
        if heat_input_kj_mm > max_safe_hi:
            risk_level = "CRITICAL_BURN_THROUGH_RISK"
            warning = (
                f"KRİTİK UYARI: Kalan et kalınlığı ({remaining_wall_thickness_mm:.2f} mm < 6.35 mm) "
                f"ve hesaplanan ısı girdisi ({heat_input_kj_mm:.2f} kJ/mm) güvenli sınır olan "
                f"{max_safe_hi:.2f} kJ/mm değerini aşıyor! Delinme (burn-through) riski yüksektir. "
                f"Akışkan soğuma faktörü: {cooling_factor:.2f}x. "
                "Temper bead sekansı veya düşük amperli paso tercih edilmelidir."
            )
        elif heat_input_kj_mm > max_safe_hi * 0.85:
            risk_level = "MODERATE_RISK"
            warning = f"DİKKAT: Isı girdisi ({heat_input_kj_mm:.2f} kJ/mm) delinme emniyet sınırına yakın. Soğuma faktörü: {cooling_factor:.2f}x."
        else:
            risk_level = "SAFE"
            warning = f"Isı girdisi ince et kalınlığı için güvenli sınırda tutulmuştur. Soğuma faktörü: {cooling_factor:.2f}x."
    else:
        if heat_input_kj_mm < 0.8:
            risk_level = "HYDROGEN_CRACKING_RISK"
            warning = (
                "DİKKAT: Canlı hatta akan akışkanın hızlı soğutma etkisi nedeniyle düşük ısı girdisi "
                "(< 0.8 kJ/mm) martenzitik mikroyapı ve hidrojen çatlağı riskini artırabilir."
            )
        else:
            risk_level = "NORMAL"
            warning = "Et kalınlığı >= 6.35 mm; standart Annex B çalışma aralığı."

    return {
        "risk_level": risk_level,
        "is_thin_wall": is_thin_wall,
        "remaining_thickness_mm": remaining_wall_thickness_mm,
        "heat_input_kj_mm": heat_input_kj_mm,
        "max_safe_heat_input_kj_mm": round(max_safe_hi, 3) if max_safe_hi is not None else None,
        "cooling_factor": round(cooling_factor, 2) if max_safe_hi is not None else 1.0,
        "warning": warning
    }

def calculate_annex_b_max_hardness(
    pipe_thickness_mm: float,
    appurtenance_thickness_mm: float,
    ce_iiw: float,
    welding_process_type: str = "low_hydrogen_4ml"
) -> float:
    """
    API 1104 Table B.4 - Weld Maximum Hardness Values (Non-Sour Service, HV10).
    Calculates effective thickness te = (2*ts + ta)/3 and performs 2D bilinear interpolation.
    """
    te = (2.0 * pipe_thickness_mm + appurtenance_thickness_mm) / 3.0
    
    # Table B.4 anchor points:
    # t_steps = [9.5, 12.7, 15.9, 19.1] (mm)
    # ce_steps = [0.35, 0.50]
    tables = {
        "low_hydrogen_4ml": {
            9.5: {0.35: 375, 0.50: 425},
            12.7: {0.35: 358, 0.50: 408},
            15.9: {0.35: 342, 0.50: 392},
            19.1: {0.35: 325, 0.50: 375},
        },
        "low_hydrogen_8ml": {
            9.5: {0.35: 350, 0.50: 400},
            12.7: {0.35: 335, 0.50: 383},
            15.9: {0.35: 317, 0.50: 367},
            19.1: {0.35: 300, 0.50: 350},
        },
        "any_process": {
            9.5: {0.35: 300, 0.50: 350},
            12.7: {0.35: 285, 0.50: 335},
            15.9: {0.35: 265, 0.50: 315},
            19.1: {0.35: 250, 0.50: 300},
        }
    }
    
    tab = tables.get(welding_process_type, tables["any_process"])
    
    # Boundary tracking for Table B.4 validity
    warnings = []
    is_clamped = False
    if te < 9.5 or te > 19.1:
        is_clamped = True
        warnings.append(f"Etkili kalınlık te ({round(te, 2)} mm) API 1104 Tablo B.4 sınırları [9.5 - 19.1 mm] dışındadır; değer sınır değerlere ({min(max(te, 9.5), 19.1)} mm) kısıtlanarak interpolasyon yapılmıştır.")
    if ce_iiw < 0.35 or ce_iiw > 0.50:
        is_clamped = True
        warnings.append(f"Karbon eşdeğeri CE ({ce_iiw}) Tablo B.4 sınırları [0.35 - 0.50] dışındadır; sınır değerlere kısıtlanmıştır.")

    # Clamp te to [9.5, 19.1]
    t_clamped = min(max(te, 9.5), 19.1)
    
    # Find t interval
    t_keys = sorted(tab.keys())
    t1, t2 = t_keys[0], t_keys[-1]
    for i in range(len(t_keys) - 1):
        if t_keys[i] <= t_clamped <= t_keys[i+1]:
            t1, t2 = t_keys[i], t_keys[i+1]
            break
            
    # Interpolate for CE at t1 and t2
    def interp_ce(t_val, ce_val):
        ce_c = min(max(ce_val, 0.35), 0.50)
        v0 = tab[t_val][0.35]
        v1 = tab[t_val][0.50]
        return v0 + ((ce_c - 0.35) * (v1 - v0) / (0.50 - 0.35))
        
    h_t1 = interp_ce(t1, ce_iiw)
    h_t2 = interp_ce(t2, ce_iiw)
    
    if t2 == t1:
        final_hv = h_t1
    else:
        final_hv = h_t1 + ((t_clamped - t1) * (h_t2 - h_t1) / (t2 - t1))

    return round(final_hv, 1)

def evaluate_annex_b_hardness_detail(
    pipe_thickness_mm: float,
    appurtenance_thickness_mm: float,
    ce_iiw: float,
    welding_process_type: str = "low_hydrogen_4ml"
) -> Dict[str, Any]:
    """
    Detailed Annex B Table B.4 evaluation returning computed hardness, warnings, and boundary flags.
    """
    te = (2.0 * pipe_thickness_mm + appurtenance_thickness_mm) / 3.0
    warnings = []
    is_clamped = False
    if te < 9.5 or te > 19.1:
        is_clamped = True
        warnings.append(f"Etkili kalınlık te ({round(te, 2)} mm) API 1104 Tablo B.4 sınırları [9.5 - 19.1 mm] dışındadır; sınır değerine kısıtlandı.")
    if ce_iiw < 0.35 or ce_iiw > 0.50:
        is_clamped = True
        warnings.append(f"Karbon eşdeğeri CE ({ce_iiw}) Tablo B.4 sınırları [0.35 - 0.50] dışındadır; sınır değerine kısıtlandı.")

    hv = calculate_annex_b_max_hardness(pipe_thickness_mm, appurtenance_thickness_mm, ce_iiw, welding_process_type)
    return {
        "te_mm": round(te, 2),
        "ce_iiw": ce_iiw,
        "max_hardness_hv10": hv,
        "is_clamped": is_clamped,
        "warnings": warnings,
        "sour_service_limit_hv10": 250.0,
        "sour_service_compliant": hv <= 250.0
    }
