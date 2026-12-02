"""
pWPS Consumables & Strategy Engine - Consumable selection, electrode matching and pass parameters.
"""

from typing import List, Optional, Dict, Any, Tuple
from backend.engines.pwps.schemas import PassParam, GeneratePassesRequest
from backend.database.seed_data import FILLER_METALS, CONSUMABLE_STRATEGIES
from backend.engines.heat_input import (
    calculate_arc_energy,
    PROCESS_EFFICIENCY
)
from backend.engines.consumable_engine import (
    compute_heat_input_envelope,
    API1104_HEAT_INPUT_ESSENTIAL_PCT
)


def get_filler_by_classification(cls_name: str) -> Optional[Dict[str, Any]]:
    for f in FILLER_METALS:
        if str(f.get("classification", "")).upper() == cls_name.upper():
            return f
    return None


def find_strategy_by_id_or_alias(sid: str) -> Optional[Dict[str, Any]]:
    for s in CONSUMABLE_STRATEGIES:
        if s.get("id") == sid:
            return s
    for s in CONSUMABLE_STRATEGIES:
        if s.get("legacy_alias") == sid:
            return s
    return None


def is_strategy_compatible(strategy: Dict[str, Any], process: str) -> bool:
    procs = strategy.get("compatible_processes") or []
    return (process or "SMAW").upper() in [str(p).upper() for p in procs]


def resolve_consumable_strategy(req: GeneratePassesRequest) -> Tuple[Dict[str, Any], List[str]]:
    notices: List[str] = []
    requested = req.consumable_strategy or "auto"
    proc = (req.welding_process or "SMAW").upper()
    is_asme = (req.standard or "").startswith("ASME")

    # API 1104 Section 10 (Repair): otomatik seçimde tamir stratejisine yönlendir
    if req.manufacturing_type == "repair_weld" and not is_asme and (requested in ("auto", "", None)):
        strat = find_strategy_by_id_or_alias("api_repair_sec10") or CONSUMABLE_STRATEGIES[0]
        notices.append(
            "API 1104 Kısım 10 (Repair of Weld Defects): Tamir kaynağı için 'api_repair_sec10' stratejisi uygulandı. "
            "Table 9 Essential Variables ve Table 10 ikame izinleri geçerlidir; şirket onayı ve ayrı kalifiye tamir prosedürü gerekir."
        )
        return strat, notices

    def auto_for_process_and_standard() -> Dict[str, Any]:
        sector = str(getattr(req, "sector", None) or "").lower()
        service = str(getattr(req, "service_condition", None) or "").lower()
        is_sour = any(k in service for k in ["sour", "nace", "eksi"]) or "sour" in sector
        is_subsea = any(k in sector for k in ["subsea", "offshore", "denizalti", "denizaltı"]) or "subsea" in service
        is_lowtemp = any(k in service for k in ["low_temp", "low-temp", "cryo", "dusuk_sicaklik", "category_ii"]) or req.category == "Category II"
        # Sektor/servis bazli otomatik yonlendirme (acik strateji istenmediyse)
        if is_sour and not is_asme:
            notices.append("Eksi servis (NACE/ISO 15156) profili: dusuk hidrojenli bazik + ≤250 HV10 stratejisine yonlendirildi.")
            return find_strategy_by_id_or_alias("api_sour_service_nace") or CONSUMABLE_STRATEGIES[0]
        if is_sour and is_asme:
            notices.append("Eksi servis (NACE MR0103) profili: ASME sour stratejisine yonlendirildi.")
            return find_strategy_by_id_or_alias("asme_sour_service_nace_mr0103") or CONSUMABLE_STRATEGIES[0]
        if is_subsea and not is_asme:
            notices.append("Denizalti/offshore profili: yuksek tokluklu Category II stratejisine yonlendirildi.")
            return find_strategy_by_id_or_alias("api_category_2_toughness") or CONSUMABLE_STRATEGIES[0]
        if is_lowtemp and not is_asme:
            return find_strategy_by_id_or_alias("api_category_2_toughness") or CONSUMABLE_STRATEGIES[0]
        base_up = str(getattr(req, "base_metal_1", "") or "").upper()
        is_crmo_base = any(k in base_up for k in ["P11", "P22", "335", "CR-MO", "CRMO"])
        is_hightemp = any(k in service for k in ["high_temp", "high-temp", "creep", "yuksek_sicaklik"]) or is_crmo_base
        # P1.1 CRA / Duplex profilleri
        if any(k in base_up for k in ["DUPLEX", "2205", "2507", "SDSS"]):
            notices.append("Duplex/Super Duplex profili: 'api_duplex' stratejisine (ER2209/E2209-16 veya ER2594/E2594-16) yonlendirildi.")
            return find_strategy_by_id_or_alias("api_duplex") or CONSUMABLE_STRATEGIES[0]
        if any(k in base_up for k in ["625", "INCONEL", "CRA", "CLADD"]):
            notices.append("CRA / Inconel 625 profili: 'api_cra_inconel' stratejisine (ERNiCrMo-3 / ENiCrMo-3) yonlendirildi.")
            return find_strategy_by_id_or_alias("api_cra_inconel") or CONSUMABLE_STRATEGIES[0]
        if is_hightemp and is_asme:
            notices.append("Yuksek sicaklik / Cr-Mo (P11/P22) profili: eslesen kok (ER80S-B2/P11, ER90S-B3/P22) stratejisine yonlendirildi.")
            return find_strategy_by_id_or_alias("asme_cr_mo_high_temp_p11_p22") or CONSUMABLE_STRATEGIES[0]
        if req.category == "Annex B":
            return find_strategy_by_id_or_alias("api_annex_b_standard_low_h2") or CONSUMABLE_STRATEGIES[0]
        if proc == "GTAW":
            sid = "asme_power_piping_tig_smaw" if is_asme else "api_station_piping_tig_smaw"
            return find_strategy_by_id_or_alias(sid) or CONSUMABLE_STRATEGIES[0]
        if proc == "GMAW":
            sid = "asme_gmaw_solid_spool" if is_asme else "api_mechanized_pipeline_gmaw_fcaw"
            return find_strategy_by_id_or_alias(sid) or CONSUMABLE_STRATEGIES[0]
        if proc == "FCAW":
            sid = "asme_fcaw_gas_shielded_heavy" if is_asme else "api_mechanized_pipeline_gmaw_fcaw"
            return find_strategy_by_id_or_alias(sid) or CONSUMABLE_STRATEGIES[0]
        if proc == "SAW":
            sid = "asme_saw_vessel_seam" if is_asme else "api_saw_shop_girth"
            return find_strategy_by_id_or_alias(sid) or CONSUMABLE_STRATEGIES[0]
        if is_asme:
            return find_strategy_by_id_or_alias("asme_process_piping_basic") or CONSUMABLE_STRATEGIES[0]
        return find_strategy_by_id_or_alias("api_pipeline_cellulosic") or CONSUMABLE_STRATEGIES[0]

    # 1. Hot-Tap / Annex B: selülozikte ısrar edilirse uyar, düşük hidrojene zorla
    if req.category == "Annex B":
        if requested == "auto":
            strat = find_strategy_by_id_or_alias("api_annex_b_standard_low_h2") or CONSUMABLE_STRATEGIES[0]
            notices.append("API 1104 Annex B (Canlı Hat): Aşırı hızlı soğuma ve çatlama (HICC) riskine karşı selülozik yerine düşük hidrojenli bazik elektrot (E7018-1) seçilmiştir.")
            return strat, notices
        explicit = find_strategy_by_id_or_alias(requested)
        if explicit and "E6010" in (explicit.get("root") or ""):
            notices.append("DİKKAT: Annex B canlı hat kaynaklarında selülozik elektrot kullanımı yüksek hidrojen içeriği nedeniyle HICC çatlama riski taşır; düşük hidrojenli bazik elektrot şiddetle tavsiye edilir.")
            return explicit, notices

    # 2. Auto selection based on process and standard
    if requested == "auto":
        return auto_for_process_and_standard(), notices

    # 3. Explicit requested strategy (id veya legacy alias) + proses uyumluluk kontrolü
    explicit = find_strategy_by_id_or_alias(requested)
    if explicit:
        if not is_strategy_compatible(explicit, proc):
            fallback = auto_for_process_and_standard()
            notices.append(
                f"Proses Uyumsuzluğu: '{explicit['id']}' stratejisi {proc} prosesi ile uyumlu değildir "
                f"(uyumlu: {', '.join(explicit.get('compatible_processes') or [])}). "
                f"Otomatik uyumlu stratejiye geçildi: '{fallback['id']}'."
            )
            return fallback, notices
        scope = explicit.get("standard_scope") or ""
        if is_asme and scope.startswith("API"):
            notices.append(f"Not: '{explicit['id']}' API 1104 kapsamlıdır; ASME Section IX işinde kullanılıyor. Kod referanslarını kontrol ediniz.")
        if (not is_asme) and scope.startswith("ASME"):
            notices.append(f"Not: '{explicit['id']}' ASME kapsamlıdır; API 1104 hattında kullanılıyor. Kod referanslarını kontrol ediniz.")
        return explicit, notices

    return auto_for_process_and_standard(), notices


def resolve_electrode_for_pass(
    base_metal: str,
    pass_type: str,
    progression: str,
    welding_process: str,
    category: str,
    wall_thickness_mm: float,
    custom_filler: Optional[str] = None
) -> str:
    """
    Multi-criteria dynamic consumable determination engine based on:
    - Base metal tensile strength grade
    - Pass type (root, hot, fill, cap)
    - Progression (vertical_down vs vertical_up)
    - Process (SMAW, GTAW, GMAW, FCAW)
    - Service category (Annex B in-service / Category II toughness)
    """
    if custom_filler:
        return custom_filler

    # CRA / Duplex / Super Duplex yönlendirmesi
    _bu = str(base_metal or "").upper()
    if "2205" in _bu or ("DUPLEX" in _bu and "SUPER" not in _bu):
        return "ER2209" if welding_process in ("GTAW", "GMAW") else "E2209-16"
    if "2507" in _bu or "SUPER DUPLEX" in _bu or "SDSS" in _bu:
        return "ER2594" if welding_process in ("GTAW", "GMAW") else "E2594-16"
    if "625" in _bu or "INCONEL" in _bu or "CRA" in _bu or "CLADD" in _bu:
        return "ERNiCrMo-3" if welding_process in ("GTAW", "GMAW") else "ENiCrMo-3"

    # 1. Non-SMAW processes
    if welding_process == "GTAW":
        if "304" in base_metal:
            return "ER308L"
        if "316" in base_metal:
            return "ER316L"
        bu = str(base_metal or "").upper()
        if "P22" in bu or "5A" in bu:
            return "ER90S-B3"
        if "P11" in bu or "P5" in bu or "P9" in bu or "335" in bu or "CR-MO" in bu or "CRMO" in bu:
            return "ER80S-B2"
        return "ER80S-G" if base_metal in ["X70", "X80"] else "ER70S-6"
    elif welding_process == "GMAW":
        if "304" in base_metal:
            return "ER308L"
        if "316" in base_metal:
            return "ER316L"
        return "ER80S-G" if base_metal in ["X70", "X80"] else "ER70S-6"
    elif welding_process == "FCAW":
        return "E71T-8" if "vertical_down" in (progression or "").lower() else "E71T-1M"
    elif welding_process == "SAW":
        return "F7A2-EM12K"

    # 2. Stainless SMAW
    if "304" in base_metal:
        return "E308L-16"
    if "316" in base_metal:
        return "E316L-16"

    # 3. Annex B (Hot-Tap / In-Service) Rule: Strictly Low Hydrogen Basic
    if category == "Annex B":
        if base_metal in ["X70", "X80"]:
            return "E8018-G"
        return "E7018-1"

    # 4. Category II (Toughness Required)
    if category in ["Category II", "Toughness Required"]:
        if base_metal in ["X70", "X80"]:
            return "E8018-G"
        return "E7018-1"

    # 5. Position & Progression Rules:
    is_uphill = (progression or "").lower() in ["vertical_up", "uphill", "up"]

    if is_uphill:
        if base_metal in ["X70", "X80"]:
            return "E8018-G" if pass_type != "cap" else "E9018-G"
        elif base_metal in ["X60", "X65"]:
            return "E8018-G"
        else:
            return "E7018"
    else:
        # Dikey aşağıda (Downhill) boru hattı selülozik elektrotları
        if base_metal == "X80":
            return "E7010-P1" if pass_type == "root" else "E9010-G"
        if base_metal in ["X70"]:
            return "E7010-P1" if pass_type == "root" else "E8010-P1"
        elif base_metal in ["X60", "X65"]:
            return "E6010" if pass_type == "root" else "E8010-P1"
        elif base_metal in ["X42", "X52"]:
            return "E6010" if pass_type == "root" else "E7010-P1"
        elif "Grade B" in base_metal or base_metal == "B":
            return "E6010" if pass_type == "root" else "E7010-P1"
        else:
            return "E6010" if pass_type == "root" else "E7010-P1"


def build_pass_param(
    pass_number: int,
    pass_name: str,
    pass_type: str,
    classification: str,
    wall_thickness_mm: float,
    selected_brand: str,
    default_process: str,
    forced_progression: Optional[str] = None,
    forced_diameter_mm: Optional[float] = None,
    layer_thickness_mm: Optional[float] = None
) -> PassParam:
    raw_filler = get_filler_by_classification(classification)
    filler: Dict[str, Any] = raw_filler if isinstance(raw_filler, dict) else (FILLER_METALS[0] if isinstance(FILLER_METALS[0], dict) else {})

    process = str(filler.get("process", default_process))

    # Select diameter based on process, pass_type and thickness or forced
    if forced_diameter_mm and forced_diameter_mm > 0:
        dia_mm = float(forced_diameter_mm)
    else:
        dia_mm = 3.2
        if process == "SMAW":
            if pass_type == "root":
                dia_mm = 2.4 if wall_thickness_mm < 4.0 else 3.2
            elif pass_type == "hot":
                dia_mm = 3.2 if wall_thickness_mm < 10.0 else 4.0
            elif pass_type in ["fill", "cap", "temper_bead"]:
                dia_mm = 3.2 if wall_thickness_mm < 6.0 else 4.0
        elif process == "GTAW":
            dia_mm = 2.0 if wall_thickness_mm < 5.0 else 2.4
        elif process == "GMAW":
            dia_mm = 0.9 if wall_thickness_mm < 5.0 else (1.0 if wall_thickness_mm < 12.0 else 1.2)
        elif process == "FCAW":
            dia_mm = 1.2 if wall_thickness_mm < 12.0 else 1.6
        elif process == "SAW":
            dia_mm = 2.4 if pass_type == "root" else 3.2

    # Marka-özel parametreler (varsa)
    detailed_brand_entry: Optional[Dict[str, Any]] = None
    if isinstance(filler.get("detailed_brands"), dict):
        detailed_brand_entry = filler["detailed_brands"].get(selected_brand)

    # Çap listesi: seçilen markanın kendi çap seti varsa onu kullan, yoksa sarf geneli
    available_diameters = [float(s["diameter_mm"]) for s in filler.get("sizes", []) if isinstance(s, dict) and "diameter_mm" in s]
    if detailed_brand_entry:
        _rec_map = detailed_brand_entry.get("recommended_by_dia") or {}
        brand_dias = sorted({float(k) for k in _rec_map.keys()})
        if brand_dias:
            available_diameters = brand_dias
            if not any(abs(d - dia_mm) < 0.2 for d in brand_dias):
                dia_mm = min(brand_dias, key=lambda d: abs(d - dia_mm))
    if not available_diameters:
        if process == "SMAW":
            available_diameters = [2.4, 3.2, 4.0, 5.0]
        elif process in ("GMAW", "FCAW"):
            available_diameters = [0.8, 0.9, 1.0, 1.2, 1.6]
        elif process == "GTAW":
            available_diameters = [1.6, 2.0, 2.4, 3.2]
        elif process == "SAW":
            available_diameters = [2.4, 3.2, 4.0, 4.8]
        else:
            available_diameters = [2.4, 3.2, 4.0]

    # Find matching size in filler["sizes"]
    matching_size: Optional[Dict[str, Any]] = None
    sizes_list = filler.get("sizes", [])
    if isinstance(sizes_list, list):
        for s in sizes_list:
            if isinstance(s, dict) and abs(float(s.get("diameter_mm", 0.0)) - dia_mm) < 0.2:
                matching_size = s
                break
        if not matching_size and sizes_list and isinstance(sizes_list[0], dict):
            matching_size = sizes_list[0]
            dia_mm = float(matching_size.get("diameter_mm", dia_mm))

    # Extract manufacturer operating envelope
    comm_brands: Dict[str, str] = {str(k): str(v) for k, v in filler.get("commercial_brands", {}).items()} if isinstance(filler.get("commercial_brands"), dict) else {}
    model_name = comm_brands.get(selected_brand, str(filler.get("classification", "")))
    rec_amps = float(matching_size["rec_amps"]) if matching_size and "rec_amps" in matching_size else 120.0
    rec_volts = float(matching_size["rec_volts"]) if matching_size and "rec_volts" in matching_size else 24.0
    rec_speed = float(matching_size["rec_speed"]) if matching_size and "rec_speed" in matching_size else 180.0
    min_amps = float(matching_size["min_amps"]) if matching_size and "min_amps" in matching_size else rec_amps * 0.8
    max_amps = float(matching_size["max_amps"]) if matching_size and "max_amps" in matching_size else rec_amps * 1.2
    min_volts = float(matching_size["min_volts"]) if matching_size and "min_volts" in matching_size else rec_volts * 0.9
    max_volts = float(matching_size["max_volts"]) if matching_size and "max_volts" in matching_size else rec_volts * 1.1

    # Check detailed_brands for exact manufacturer parameters
    if detailed_brand_entry:
        model_name = str(detailed_brand_entry.get("model_name", model_name))
        rec_map = detailed_brand_entry.get("recommended_by_dia", {})
        best_key = None
        min_diff = 999.0
        for k in rec_map.keys():
            try:
                diff = abs(float(k) - dia_mm)
                if diff < min_diff:
                    min_diff = diff
                    best_key = k
            except (ValueError, TypeError):
                continue
        if best_key is not None and min_diff < 0.6:
            m_params = rec_map[best_key]
            rec_amps = float(m_params.get("rec_amps", rec_amps))
            rec_volts = float(m_params.get("rec_volts", rec_volts))
            rec_speed = float(m_params.get("rec_speed", rec_speed))
            min_amps = float(m_params.get("min_amps", min_amps))
            max_amps = float(m_params.get("max_amps", max_amps))
            min_volts = float(m_params.get("min_volts", min_volts))
            max_volts = float(m_params.get("max_volts", max_volts))

    prog = forced_progression or str(filler.get("progression", "vertical_down"))
    if prog in ["vertical_up", "uphill", "up"]:
        if rec_speed > 130:
            rec_speed = round(rec_speed * 0.62, 0)

    # Dynamic travel speed adjustment based on layer thickness (thinner bead -> faster speed)
    if layer_thickness_mm and layer_thickness_mm > 0:
        speed_factor = max(0.85, min(1.35, (2.2 / layer_thickness_mm) ** 0.25))
        rec_speed = round(rec_speed * speed_factor, 0)

    arc_e = calculate_arc_energy(rec_volts, rec_amps, rec_speed)
    k_factor = float(PROCESS_EFFICIENCY.get(process.upper(), 0.80))
    net_hi = round(k_factor * arc_e, 3)

    min_speed = round(rec_speed * 0.90, 1)
    max_speed = round(rec_speed * 1.10, 1)

    # API 1104 Isı Girdisi (Heat Input) — ESSENTIAL VARIABLE
    env = compute_heat_input_envelope(
        process, min_volts, max_volts, rec_volts,
        min_amps, max_amps, rec_amps,
        min_speed, max_speed, rec_speed
    )
    hi_nom = env["nominal_heat_input_kj_mm"]
    hi_min = env["min_heat_input_kj_mm"]
    hi_max = env["max_heat_input_kj_mm"]
    hi_range_str = env["heat_input_range"]

    amp_range_str = f"{int(min_amps)} - {int(max_amps)} A"
    volt_range_str = f"{int(min_volts) if float(min_volts).is_integer() else min_volts:.1f} - {int(max_volts) if float(max_volts).is_integer() else max_volts:.1f} V"

    raw_pos = filler.get("positions", ["1G", "5G"])
    positions_list = [str(x) for x in raw_pos] if isinstance(raw_pos, list) else ["1G", "5G"]

    return PassParam(
        pass_number=pass_number,
        pass_name=pass_name,
        process=process,
        filler_metal=str(filler.get("classification", "")),
        diameter_mm=dia_mm,
        polarity=str(filler.get("polarity", "DCEP")),
        amperage=float(rec_amps),
        voltage=float(rec_volts),
        travel_speed_mm_min=float(rec_speed),
        heat_input_kj_mm=hi_nom,
        min_heat_input_kj_mm=hi_min,
        max_heat_input_kj_mm=hi_max,
        heat_input_range=hi_range_str,
        heat_input_essential_variable=True,
        heat_input_essential_pct=API1104_HEAT_INPUT_ESSENTIAL_PCT,
        arc_energy_kj_mm=round(arc_e, 3),
        net_heat_input_kj_mm=net_hi,
        thermal_efficiency_k=k_factor,
        min_amps=float(min_amps),
        max_amps=float(max_amps),
        min_volts=float(min_volts),
        max_volts=float(max_volts),
        min_travel_speed_mm_min=min_speed,
        max_travel_speed_mm_min=max_speed,
        amperage_range=amp_range_str,
        voltage_range=volt_range_str,
        commercial_brands=comm_brands,
        selected_brand=selected_brand,
        selected_model=model_name,
        available_diameters=available_diameters,
        brand_data_available=bool(detailed_brand_entry),
        mechanical_properties=dict(filler["mechanical_properties"]) if isinstance(filler.get("mechanical_properties"), dict) else None,
        is_low_hydrogen=bool(filler.get("is_low_hydrogen", True)),
        positions=positions_list,
        progression=prog,
        layer_thickness_mm=round(float(layer_thickness_mm), 2) if layer_thickness_mm else None,
        pass_type=pass_type
    )
