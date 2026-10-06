"""
pWPS Router - Module 1
Generates intelligent pass sequences, consumable suggestions, boundary enforcement,
dynamic heat input, and PQR destructive specimen forecast.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from backend.validation import SizeLimitedModel
from typing import List, Optional, Dict, Any
import json
import math
import sqlite3
from backend.engines.heat_input import (
    calculate_arc_energy,
    calculate_net_heat_input,
    calculate_heat_input_standard, 
    evaluate_annex_b_burn_through,
    PROCESS_EFFICIENCY
)
from backend.engines.api1104_engine import get_api1104_test_specimens
from backend.engines.consumable_engine import compute_heat_input_envelope, API1104_HEAT_INPUT_ESSENTIAL_PCT
from backend.engines.asme_engine import get_asme_test_specimens_and_range
from backend.engines.thermal_engine import (
    get_complete_thermal_package,
    calculate_recommended_preheat,
    evaluate_recommended_interpass,
    evaluate_root_to_hot_pass_time,
    evaluate_pwht_requirement
)
from backend.database.seed_data import FILLER_METALS, API5L_MATERIALS, ASME_MATERIALS, CONSUMABLE_STRATEGIES
from backend.database.db import get_db_connection, raise_db_http_error

router = APIRouter(prefix="/api/pwps", tags=["pWPS"])

class PassParam(BaseModel):
    pass_number: int
    pass_name: str
    process: str
    filler_metal: str
    diameter_mm: float
    polarity: str = "DCEP"
    amperage: float
    voltage: float
    travel_speed_mm_min: float
    heat_input_kj_mm: Optional[float] = None
    min_heat_input_kj_mm: Optional[float] = None
    max_heat_input_kj_mm: Optional[float] = None
    heat_input_range: Optional[str] = None
    heat_input_essential_variable: Optional[bool] = None
    heat_input_essential_pct: Optional[float] = None
    arc_energy_kj_mm: Optional[float] = None
    net_heat_input_kj_mm: Optional[float] = None
    thermal_efficiency_k: Optional[float] = None
    min_amps: Optional[float] = None
    max_amps: Optional[float] = None
    min_volts: Optional[float] = None
    max_volts: Optional[float] = None
    min_travel_speed_mm_min: Optional[float] = None
    max_travel_speed_mm_min: Optional[float] = None
    amperage_range: Optional[str] = None
    voltage_range: Optional[str] = None
    commercial_brands: Optional[Dict[str, str]] = None
    selected_brand: Optional[str] = None
    selected_model: Optional[str] = None
    available_diameters: Optional[List[float]] = None
    mechanical_properties: Optional[Dict[str, Any]] = None
    is_low_hydrogen: Optional[bool] = None
    positions: Optional[List[str]] = None
    progression: Optional[str] = None
    layer_thickness_mm: Optional[float] = None
    pass_type: Optional[str] = None
    repair_depth_mm: Optional[float] = None
    repair_localized: Optional[bool] = None
    bead_count: Optional[int] = None
    bead_index: Optional[int] = None
    lateral_position_mm: Optional[float] = None
    bead_positions_mm: Optional[List[float]] = None
    bead_span_mm: Optional[float] = None
    layer_index: Optional[int] = None
    expanded: Optional[bool] = None
    brand_data_available: Optional[bool] = None

class GeneratePassesRequest(SizeLimitedModel):
    standard: str = "API 1104"
    product_form: str = "pipe" # "pipe" or "plate"
    application_method: str = "manual"
    welding_process: str = "SMAW"
    pipe_od_mm: Optional[float] = 219.1
    wall_thickness_mm: float = 8.18
    base_metal_1: str = "X52"
    base_metal_2: Optional[str] = None
    joint_type: str = "Single-V (Tek V)"
    bevel_angle: float = 30.0
    root_gap_mm: float = 1.6
    root_face_mm: float = 1.6
    category: str = "Category I"
    manufacturing_type: Optional[str] = "mainline" # "mainline" or "hot_tap"
    hot_tap_fitting: Optional[str] = "split_tee" # "split_tee", "reinforcement_pad", "saddle", "full_encirclement_sleeve", "reinforcing_sleeve"
    fitting_thickness_mm: Optional[float] = 9.5
    branch_thickness_mm: Optional[float] = None  # bransman duvari B (branch groove); verilmezse fitting kalinligi kullanilir
    branch_diameter_mm: Optional[float] = None  # bransman dis capi OD (3D oranti); verilmezse oran varsayilani kullanilir
    sleeve_required_thickness_mm: Optional[float] = None  # kovan hesap cidarı (Fig I-1.1-4 end face); verilmezse boru cidarı kullanılır
    standoff_mm: Optional[float] = 2.0  # set-on montaj mesafesi (branch groove 2D görseli; kalifikasyonu etkilemez)
    hot_tap_view: Optional[str] = "fillet" # "fillet" (dış köşe) / "longitudinal" (boyuna alın veya iç boğaz) / "branch" (branşman oluk) / "sb_fillet" (manşon-branşman köşe, yalnızca full sleeve)
    # API 1104 Section 10 - Repair of Weld Defects (manufacturing_type == "repair_weld")
    repair_type: Optional[str] = "full_thickness"  # full_thickness|internal_partial|external_partial|cover_pass|back_weld
    repair_beads: Optional[str] = "multiple"       # multiple|single (Category II essential, Table 9 10.3.4.3)
    excavation_location: Optional[str] = "centerline"  # centerline|fusion_line (10.3.4.4)
    repair_area_length_mm: Optional[float] = None
    repair_of_repair: Optional[bool] = False
    base_weld_method: Optional[str] = None         # orijinal üretim kaynağının yöntemi
    temper_bead_applied: Optional[bool] = False
    position: Optional[str] = "5G"
    progression: Optional[str] = "vertical_down"
    pass_progressions: Optional[Dict[str, str]] = None
    pass_brands: Optional[Dict[str, str]] = None
    pass_fillers: Optional[Dict[str, str]] = None
    pass_diameters: Optional[Dict[str, float]] = None
    consumable_strategy: Optional[str] = "auto"
    sector: Optional[str] = None  # ornegin: cross_country, offshore_subsea, station, refinery, cryogenic
    service_condition: Optional[str] = None  # ornegin: standard, sour_service, low_temp, high_temp, subsea
    used_pipe: Optional[bool] = False  # kullanılmış boru (sour serviste B31.8 B824.5 bake-out tetikler)
    sour_service: Optional[bool] = None  # None ise service_condition/sector'dan türetilir
    # Annex B canlı hat parametreleri
    flow_rate_m3s: Optional[float] = None  # akışkan hızı (m³/s)
    pressure_bar: Optional[float] = None   # işletme basıncı (bar)
    fluid_type: Optional[str] = "gas"      # "gas" | "liquid"
    enable_temper_bead: Optional[bool] = None
    selected_brand: Optional[str] = "Lincoln Electric"
    custom_fillers: Optional[Dict[str, str]] = None
    target_pass_count: Optional[int] = None
    # Tek paso (weave) genişliği kuralları — proje şartnamesine göre ayarlanabilir.
    # None ise modül varsayılanları (factor=3, cap=16mm, floor=6mm) kullanılır.
    bead_dia_factor: Optional[float] = None   # weave <= factor x elektrot çapı
    max_bead_width_mm: Optional[float] = None # mutlak üst sınır
    min_bead_width_mm: Optional[float] = None # taban
    # Katman kalınlığı kuralları — süreç/pozisyon bazlı (proje şartnamesine göre ayarlanabilir)
    target_layer_thickness_mm: Optional[float] = None  # hedef katman kalınlığı
    max_layer_thickness_mm: Optional[float] = None     # üst sınır
    # True ise çoklu-bead katmanları her bead ayrı düzenlenebilir paso satırı olarak döner.
    expand_beads: Optional[bool] = False
    side_bend_substitution: Optional[bool] = False
    ambient_temp_c: Optional[float] = 20.0
    mtc_ce: Optional[float] = None
    mtc_pcm: Optional[float] = None
    mtc_chemistry: Optional[Dict[str, float]] = None
    pass_overrides: Optional[List[Dict[str, Any]]] = None

class RecalculatePassRequest(SizeLimitedModel):
    pass_number: int
    pass_name: str
    pass_type: str = "fill" # root, hot, fill, cap
    base_metal: str = "X52"
    welding_process: str = "SMAW"
    progression: str = "vertical_down" # vertical_down or vertical_up
    category: str = "Category I"
    wall_thickness_mm: float = 8.18
    selected_brand: str = "Lincoln Electric"
    custom_filler: Optional[str] = None
    diameter_mm: Optional[float] = None
    layer_thickness_mm: Optional[float] = None

class SavePWPSRequest(SizeLimitedModel):
    doc_number: str
    standard: str
    product_form: str = "pipe"
    manufacturing_type: str
    application_method: str
    category: str
    pipe_nps: Optional[str] = None
    pipe_od_mm: Optional[float] = 219.1
    pipe_od_in: Optional[float] = None
    wall_thickness_mm: float
    wall_thickness_in: Optional[float] = None
    base_metal_1: str
    base_metal_2: Optional[str] = None
    joint_type: str
    bevel_angle: float
    root_face_mm: float
    root_gap_mm: float
    welding_process: str
    position: str
    progression: str
    hot_tap_fitting: Optional[str] = "split_tee"
    fitting_thickness_mm: Optional[float] = 9.5
    passes: List[PassParam]
    author: Optional[str] = "Kaynak Koordinatörü"
    project_id: Optional[int] = None
    status: Optional[str] = None
    bead_dia_factor: Optional[float] = None
    max_bead_width_mm: Optional[float] = None
    min_bead_width_mm: Optional[float] = None
    target_layer_thickness_mm: Optional[float] = None
    max_layer_thickness_mm: Optional[float] = None

def get_filler_by_classification(cls_name: str) -> Optional[Dict[str, Any]]:
    for f in FILLER_METALS:
        if f["classification"].upper() == cls_name.upper():
            return f
    return None

def find_strategy_by_id_or_alias(sid: str) -> Optional[Dict[str, Any]]:
    for s in CONSUMABLE_STRATEGIES:
        if s["id"] == sid:
            return s
    for s in CONSUMABLE_STRATEGIES:
        if s.get("legacy_alias") == sid:
            return s
    return None

def is_strategy_compatible(strategy: Dict[str, Any], process: str) -> bool:
    procs = strategy.get("compatible_processes") or []
    return (process or "SMAW").upper() in [p.upper() for p in procs]

def resolve_consumable_strategy(req: GeneratePassesRequest) -> (Dict[str, Any], List[str]):
    notices = []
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
        # Standart kapsamı uyarısı (katı engel değil, bilgi)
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

    # P1.1 CRA / Duplex / Super Duplex yönlendirmesi (base metal adına göre)
    _bu = str(base_metal or "").upper()
    if "2205" in _bu or ("DUPLEX" in _bu and "SUPER" not in _bu):
        return "ER2209" if welding_process in ("GTAW", "GMAW") else "E2209-16"
    if "2507" in _bu or "SUPER DUPLEX" in _bu or "SDSS" in _bu:
        return "ER2594" if welding_process in ("GTAW", "GMAW") else "E2594-16"
    if "625" in _bu or "INCONEL" in _bu or "CRA" in _bu or "CLADD" in _bu:
        return "ERNiCrMo-3" if welding_process in ("GTAW", "GMAW") else "ENiCrMo-3"

    # 1. Non-SMAW processes
    if welding_process == "GTAW":
        if "304" in base_metal: return "ER308L"
        if "316" in base_metal: return "ER316L"
        bu = str(base_metal or "").upper()
        if "P22" in bu or "5A" in bu: return "ER90S-B3"
        if "P11" in bu or "P5" in bu or "P9" in bu or "335" in bu or "CR-MO" in bu or "CRMO" in bu: return "ER80S-B2"
        return "ER80S-G" if base_metal in ["X70", "X80"] else "ER70S-6"
    elif welding_process == "GMAW":
        if "304" in base_metal: return "ER308L"
        if "316" in base_metal: return "ER316L"
        return "ER80S-G" if base_metal in ["X70", "X80"] else "ER70S-6"
    elif welding_process == "FCAW":
        return "E71T-8" if "vertical_down" in (progression or "").lower() else "E71T-1M"
    elif welding_process == "SAW":
        return "F7A2-EM12K"

    # 2. Stainless SMAW
    if "304" in base_metal: return "E308L-16"
    if "316" in base_metal: return "E316L-16"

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
        # Dikey yukarı pozisyonda selülozik elektrot kullanılmaz; düşük hidrojenli bazik elektrot atanır.
        if base_metal in ["X70", "X80"]:
            return "E8018-G" if pass_type != "cap" else "E9018-G"
        elif base_metal in ["X60", "X65"]:
            return "E8018-G"
        else:
            # Gr. B, X42, X52, SA-106 Gr. B, SA-516 Gr. 70
            return "E7018"
    else:
        # Dikey aşağıda (Downhill) boru hattı selülozik elektrotları
        if base_metal == "X80":
            # X80 için overmatching yüksek mukavemetli selülozik (E9010-G)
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
            # Boru hattı dikey aşağıda selülozik elektrot (E6010 kök, E7010-P1 dolgu/kapak)
            return "E6010" if pass_type == "root" else "E7010-P1"

def compute_pass_layer_thicknesses(wall_thickness_mm: float, pass_types: List[str]) -> List[float]:
    t = float(wall_thickness_mm)
    n = len(pass_types)
    if n <= 0:
        return []
    if n == 1:
        return [round(t, 2)]
    if n == 2:
        return [round(t * 0.45, 2), round(t * 0.55, 2)]

    # For 3 or more passes:
    # Root typically 1.6 - 2.2 mm
    root_t = round(min(2.2, max(1.4, t * 0.22)), 2)
    has_hot = "hot" in pass_types
    hot_t = round(min(2.0, max(1.2, t * 0.18)), 2) if has_hot else 0.0
    cap_t = round(min(2.2, max(1.4, t * 0.22)), 2)

    rem_t = max(0.2, t - (root_t + hot_t + cap_t))
    num_fills = sum(1 for pt in pass_types if pt == "fill")

    if num_fills > 0:
        fill_t = round(rem_t / num_fills, 2)
    else:
        fill_t = 0.0

    thicknesses = []
    for pt in pass_types:
        if pt == "root":
            thicknesses.append(root_t)
        elif pt == "hot":
            thicknesses.append(hot_t)
        elif pt == "cap":
            thicknesses.append(cap_t)
        else:
            thicknesses.append(fill_t)

    # Rebalance rounding discrepancies so sum == t
    diff = round(t - sum(thicknesses), 2)
    if abs(diff) > 0.001 and len(thicknesses) > 0:
        idx_to_adjust = -2 if num_fills > 0 else -1
        thicknesses[idx_to_adjust] = round(thicknesses[idx_to_adjust] + diff, 2)

    return thicknesses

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
    filler = get_filler_by_classification(classification)
    if not filler:
        filler = FILLER_METALS[0]

    process = filler.get("process", default_process)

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
    detailed_brand_entry = filler.get("detailed_brands", {}).get(selected_brand)

    # Çap listesi: seçilen markanın kendi çap seti varsa onu kullan, yoksa sarf geneli
    available_diameters = [float(s["diameter_mm"]) for s in filler.get("sizes", [])]
    if detailed_brand_entry:
        _rec_map = detailed_brand_entry.get("recommended_by_dia") or {}
        brand_dias = sorted({float(k) for k in _rec_map.keys()})
        if brand_dias:
            available_diameters = brand_dias
            if not any(abs(d - dia_mm) < 0.2 for d in brand_dias):
                dia_mm = min(brand_dias, key=lambda d: abs(d - dia_mm))
    if not available_diameters:
        available_diameters = [2.4, 3.2, 4.0, 5.0] if process == "SMAW" else [1.6, 2.0, 2.4, 3.2]

    # Find matching size in filler["sizes"]
    matching_size = None
    for s in filler.get("sizes", []):
        if abs(s["diameter_mm"] - dia_mm) < 0.2:
            matching_size = s
            break
    if not matching_size and filler.get("sizes"):
        matching_size = filler["sizes"][0]
        dia_mm = matching_size["diameter_mm"]

    # Extract manufacturer operating envelope
    model_name = filler.get("commercial_brands", {}).get(selected_brand, filler["classification"])
    rec_amps = matching_size["rec_amps"] if matching_size else 120
    rec_volts = matching_size["rec_volts"] if matching_size else 24
    rec_speed = matching_size["rec_speed"] if matching_size else 180
    min_amps = matching_size["min_amps"] if matching_size else rec_amps * 0.8
    max_amps = matching_size["max_amps"] if matching_size else rec_amps * 1.2
    min_volts = matching_size["min_volts"] if matching_size else rec_volts * 0.9
    max_volts = matching_size["max_volts"] if matching_size else rec_volts * 1.1

    # Check detailed_brands for exact manufacturer parameters
    if detailed_brand_entry:
        model_name = detailed_brand_entry.get("model_name", model_name)
        rec_map = detailed_brand_entry.get("recommended_by_dia", {})
        best_key = None
        min_diff = 999.0
        for k in rec_map.keys():
            if abs(float(k) - dia_mm) < min_diff:
                min_diff = abs(float(k) - dia_mm)
                best_key = k
        if best_key is not None and min_diff < 0.6:
            m_params = rec_map[best_key]
            rec_amps = m_params.get("rec_amps", rec_amps)
            rec_volts = m_params.get("rec_volts", rec_volts)
            rec_speed = m_params.get("rec_speed", rec_speed)
            min_amps = m_params.get("min_amps", min_amps)
            max_amps = m_params.get("max_amps", max_amps)
            min_volts = m_params.get("min_volts", min_volts)
            max_volts = m_params.get("max_volts", max_volts)

    prog = forced_progression or filler.get("progression", "vertical_down")
    if prog in ["vertical_up", "uphill", "up"]:
        if rec_speed > 130:
            rec_speed = round(rec_speed * 0.62, 0)

    # Dynamic travel speed adjustment based on layer thickness (thinner bead -> faster speed)
    if layer_thickness_mm and layer_thickness_mm > 0:
        speed_factor = max(0.85, min(1.35, (2.2 / layer_thickness_mm) ** 0.25))
        rec_speed = round(rec_speed * speed_factor, 0)

    arc_e = calculate_arc_energy(rec_volts, rec_amps, rec_speed)
    k_factor = PROCESS_EFFICIENCY.get(process.upper(), 0.80)
    net_hi = round(k_factor * arc_e, 3)

    min_speed = round(rec_speed * 0.90, 1)
    max_speed = round(rec_speed * 1.10, 1)

    # API 1104 Isı Girdisi (Heat Input) — ESSENTIAL VARIABLE:
    # Zarf (V/A/hız) tabanlı aralık + §5.4.2.8 ±%20 essential-variable bandı.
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

    return PassParam(
        pass_number=pass_number,
        pass_name=pass_name,
        process=process,
        filler_metal=filler["classification"],
        diameter_mm=dia_mm,
        polarity=filler.get("polarity", "DCEP"),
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
        commercial_brands=filler.get("commercial_brands", {}),
        selected_brand=selected_brand,
        selected_model=model_name,
        available_diameters=available_diameters,
        brand_data_available=bool(detailed_brand_entry),
        mechanical_properties=filler.get("mechanical_properties"),
        is_low_hydrogen=filler.get("is_low_hydrogen", True),
        positions=filler.get("positions", ["1G", "5G"]),
        progression=prog,
        layer_thickness_mm=round(float(layer_thickness_mm), 2) if layer_thickness_mm else None,
        pass_type=pass_type
    )

@router.post("/recalculate-pass")
def recalculate_pass(req: RecalculatePassRequest):
    """
    Recalculates an individual pass when the user toggles progression (uphill/downhill)
    or modifies brand, electrode model, or diameter in the pass table.
    """
    p_type = req.pass_type or "fill"
    p_name_low = req.pass_name.lower()
    if "kök" in p_name_low or "root" in p_name_low:
        p_type = "root"
    elif "sıcak" in p_name_low or "hot" in p_name_low:
        p_type = "hot"
    elif "temper" in p_name_low or "tavlama" in p_name_low:
        p_type = "temper_bead"
    elif "kapak" in p_name_low or "cap" in p_name_low:
        p_type = "cap"
    elif "dolgu" in p_name_low or "fill" in p_name_low:
        p_type = "fill"

    electrode = resolve_electrode_for_pass(
        base_metal=req.base_metal,
        pass_type=p_type,
        progression=req.progression,
        welding_process=req.welding_process,
        category=req.category,
        wall_thickness_mm=req.wall_thickness_mm,
        custom_filler=req.custom_filler
    )
    param = build_pass_param(
        pass_number=req.pass_number,
        pass_name=req.pass_name,
        pass_type=p_type,
        classification=electrode,
        wall_thickness_mm=req.wall_thickness_mm,
        selected_brand=req.selected_brand,
        default_process=req.welding_process,
        forced_progression=req.progression,
        forced_diameter_mm=req.diameter_mm,
        layer_thickness_mm=req.layer_thickness_mm
    )
    return param.model_dump()

LAYER_TARGET_BY_PROCESS = {"SMAW": 2.2, "GTAW": 2.0, "GMAW": 2.5, "FCAW": 2.5, "SAW": 3.5}
LAYER_MAX_BY_PROCESS = {"SMAW": 3.5, "GTAW": 3.0, "GMAW": 4.0, "FCAW": 4.5, "SAW": 5.0}


def _layer_target_mm(req: GeneratePassesRequest) -> float:
    """Katman başına hedef doldurma kalınlığı (süreç/pozisyon) — tarama değeri.

    ASME IX / API 1104 sayısal bir "katman kalınlığı" sınırı VERMEZ; bu, süreç ve
    pozisyona göre saha pratiğidir. Dikey/tavan pozisyonlarda (3G/4G/5G/6G/6GR)
    katman ~%10 inceltilir. `target_layer_thickness_mm` / `max_layer_thickness_mm`
    ile proje bazlı geçersiz kılınabilir; hedef, süreç üst sınırına kısıtlanır.
    """
    proc = (req.welding_process or "SMAW").upper()
    target = req.target_layer_thickness_mm or LAYER_TARGET_BY_PROCESS.get(proc, 2.2)
    cap = req.max_layer_thickness_mm or LAYER_MAX_BY_PROCESS.get(proc, 3.5)
    pos = (req.position or "").upper()
    if any(k in pos for k in ("3G", "4G", "5G", "6G", "6GR")):
        target = float(target) * 0.9
    return round(max(1.0, min(float(target), float(cap))), 2)


def _resolve_pass_types_and_thicknesses(
    req: GeneratePassesRequest,
    strategy: Dict[str, Any],
    is_hot_tap: bool,
    hot_tap_view: str,
    hot_tap_fitting: str,
    t: float,
    th: float,
    tf: float,
    branch_b: float,
    t_branch_groove: float,
) -> tuple:
    """Determine the pass-type sequence and per-layer thicknesses for the geometry."""
    lt = _layer_target_mm(req)
    # Determine pass types based on target_pass_count, thickness, and hot-tap weld seam
    if is_hot_tap:
        if hot_tap_view == "fillet":
            if hot_tap_fitting == "reinforcing_sleeve":
                # Tip A Açık Uçlu Takviye Kovanı: Çevresel köşe kaynağı yapılmaz (ASME B31.8 §851.4)
                pass_types = []
                thicknesses = []
            else:
                # Temper Bead mühendislik kararı: toggle (True/False) veya otomatik (None->strateji)
                if req.enable_temper_bead is False:
                    want_temper = False
                elif req.enable_temper_bead is True:
                    want_temper = True
                else:
                    want_temper = bool(strategy.get("has_temper_bead")) or strategy.get("id") == "api_annex_b_temper_bead"
                base_count = 3 if want_temper else 2  # root+cap(+temper)

                gap_mm = 1.6
                if hot_tap_fitting == "saddle":
                    # ASME B31.8 Fig I-1.1-2(a): W3 = M, ancak H'yi geçemez;
                    # not (b): M > H ise etek header kalınlığına pahlanır.
                    fillet_leg = round(min(tf, th), 2)
                    leg_min = fillet_leg
                    leg_max = fillet_leg
                else:
                    leg_min = 1.0 * th + gap_mm
                    leg_max = 1.4 * th + gap_mm
                    fillet_leg = max(leg_min, min(tf, 1.2 * th + gap_mm))
                throat_a = round(0.707 * fillet_leg, 2)

                if req.target_pass_count is not None and req.target_pass_count > 0:
                    req_count = max(base_count, min(12, req.target_pass_count))
                    num_intermediate = max(0, req_count - base_count)
                else:
                    num_intermediate = max(0, int(math.ceil((throat_a - 4.5) / lt))) if throat_a > 5.0 else 0

                pass_types = ["root"] + (["fill"] * num_intermediate) + ["cap"] + (["temper_bead"] if want_temper else [])

                tb_t = 1.5 if want_temper else 0.0
                rem_throat = max(1.0, throat_a - tb_t)
                root_t = min(2.5, round(rem_throat * 0.4, 2))
                cap_t = min(2.0, round(rem_throat * 0.3, 2))
                rem_fill = max(0.0, rem_throat - (root_t + cap_t))
                fill_t = round(rem_fill / num_intermediate, 2) if num_intermediate > 0 else 0.0

                thicknesses = []
                for pt in pass_types:
                    if pt == "root":
                        thicknesses.append(root_t)
                    elif pt == "cap":
                        thicknesses.append(cap_t)
                    elif pt == "temper_bead":
                        thicknesses.append(tb_t)
                    else:
                        thicknesses.append(fill_t)
        elif hot_tap_view in ("branch", "sb_fillet"):
            # Branşman oluk (branch groove) veya manşon-branşman köşe (sb_fillet, yalnızca full sleeve)
            t_groove = t_branch_groove
            if hot_tap_view == "sb_fillet":
                # Köşe bacak hesabı branşman duvarına göre (temper yok — ana boruya temas etmez)
                gap_mm = 1.6
                sb_leg = max(1.0 * t_groove + gap_mm, min(tf, 1.2 * t_groove + gap_mm))
                sb_throat = round(0.707 * sb_leg, 2)
                if req.target_pass_count is not None and req.target_pass_count > 0:
                    req_count = max(2, min(8, req.target_pass_count))
                    num_intermediate = max(0, req_count - 2)
                else:
                    num_intermediate = max(0, int(math.ceil((sb_throat - 4.5) / lt))) if sb_throat > 5.0 else 0
                pass_types = ["root"] + (["fill"] * num_intermediate) + ["cap"]
                sb_root_t = min(2.5, round(sb_throat * 0.4, 2))
                sb_cap_t = min(2.0, round(sb_throat * 0.3, 2))
                sb_rem = max(0.0, sb_throat - (sb_root_t + sb_cap_t))
                sb_fill_t = round(sb_rem / num_intermediate, 2) if num_intermediate > 0 else 0.0
                thicknesses = []
                for pt in pass_types:
                    if pt == "root":
                        thicknesses.append(sb_root_t)
                    elif pt == "cap":
                        thicknesses.append(sb_cap_t)
                    else:
                        thicknesses.append(sb_fill_t)
            else:
                # Branch groove: kaynak alani kalinligi = kose bogazi (throat),
                # throat = 0.707 * W1; W1 = max(3B/8, 6.35). H paso adedine girmez (delinme + geometri).
                branch_w1 = max(3.0 * branch_b / 8.0, 6.35)
                t_weld = round(0.707 * branch_w1, 2)
                if req.target_pass_count is not None and req.target_pass_count > 0:
                    req_count = max(2, min(12, req.target_pass_count))
                    if req_count == 2:
                        pass_types = ["root", "cap"]
                    elif req_count == 3:
                        pass_types = ["root", "hot" if t_weld >= 4.0 else "fill", "cap"]
                    else:
                        has_hot = t_weld >= 4.0
                        num_fills = req_count - 3 if has_hot else req_count - 2
                        pass_types = ["root"] + (["hot"] if has_hot else []) + (["fill"] * num_fills) + ["cap"]
                else:
                    has_hot = t_weld >= 4.0
                    num_fills = max(1, int(math.ceil((t_weld - 3.5) / lt))) if t_weld > 4.5 else 0
                    pass_types = ["root"] + (["hot"] if has_hot else []) + (["fill"] * num_fills) + ["cap"]
                thicknesses = compute_pass_layer_thicknesses(t_weld, pass_types)
        else: # hot_tap_view == "longitudinal"
            if hot_tap_fitting in ["split_tee", "full_encirclement_sleeve", "reinforcing_sleeve"]:
                t_seam = tf
                if req.target_pass_count is not None and req.target_pass_count > 0:
                    req_count = max(2, min(16, req.target_pass_count))
                    if req_count == 2:
                        pass_types = ["root", "cap"]
                    elif req_count == 3:
                        pass_types = ["root", "hot" if t_seam >= 4.0 else "fill", "cap"]
                    else:
                        has_hot = t_seam >= 4.0
                        num_fills = req_count - 3 if has_hot else req_count - 2
                        pass_types = ["root"] + (["hot"] if has_hot else []) + (["fill"] * num_fills) + ["cap"]
                else:
                    fill_thickness = max(0.0, t_seam - 3.5)
                    num_fills = max(1, int(math.ceil(fill_thickness / lt))) if t_seam > 4.5 else 0
                    has_hot = t_seam >= 4.0
                    pass_types = ["root"] + (["hot"] if has_hot else []) + (["fill"] * num_fills) + ["cap"]
                thicknesses = compute_pass_layer_thicknesses(t_seam, pass_types)
            else:
                # Welding Saddle veya Reinforcement Pad: İç Branşman Boğaz Kaynağı
                t_branch = min(tf, 9.5)
                if req.target_pass_count is not None and req.target_pass_count > 0:
                    req_count = max(2, min(8, req.target_pass_count))
                    if req_count == 2:
                        pass_types = ["root", "cap"]
                    else:
                        pass_types = ["root"] + (["fill"] * (req_count - 2)) + ["cap"]
                else:
                    # Otomatik: fillet koluyla aynı ölçek — ara = ceil((T-4.5)/2.2),
                    # tek dolgu ~2-2.5mm bandında kalır (t<6 → dolgusuz)
                    if t_branch >= 6.0:
                        num_fills_auto = max(1, int(math.ceil((t_branch - 4.5) / lt)))
                    else:
                        num_fills_auto = 0
                    pass_types = ["root"] + (["fill"] * num_fills_auto) + ["cap"]
                thicknesses = compute_pass_layer_thicknesses(t_branch, pass_types)
    else:
        # Standart boru çevresel alın kaynağı
        if req.target_pass_count is not None and req.target_pass_count > 0:
            req_count = max(2, min(16, req.target_pass_count))
            if req_count == 2:
                pass_types = ["root", "cap"]
            elif req_count == 3:
                pass_types = ["root", "hot" if t >= 4.0 else "fill", "cap"]
            else:
                has_hot = t >= 4.0
                num_fills = req_count - 3 if has_hot else req_count - 2
                pass_types = ["root"] + (["hot"] if has_hot else []) + (["fill"] * num_fills) + ["cap"]
        else:
            fill_thickness = max(0.0, t - 3.5)
            num_fills = max(1, int(math.ceil(fill_thickness / lt))) if t > 4.5 else 0
            has_hot = t >= 4.0
            pass_types = ["root"] + (["hot"] if has_hot else []) + (["fill"] * num_fills) + ["cap"]
        thicknesses = compute_pass_layer_thicknesses(t, pass_types)
    return pass_types, thicknesses


def _forecast_pqr_specimens(
    req: GeneratePassesRequest,
    passes: List[Any],
    is_hot_tap: bool,
    hot_tap_view: str,
    notices: List[str],
) -> tuple:
    """Compute the destructive-test specimen forecast + active process + single-pass flag."""
    # Determine PQR Destructive Test Specimen Forecast
    smys_val = 42.0
    for mat in API5L_MATERIALS:
        if mat["grade"] == req.base_metal_1:
            smys_val = mat["smys_ksi"]
            break

    active_proc = (passes[0].process if passes else None) or req.welding_process or "SMAW"

    # ASME QW-403.9: Tek pasoda > 13 mm birikinti bir ihlal DEĞİLDİR; nitelenen maks.
    # temel metal kalınlığını 2T yerine 1.1T ile sınırlar (QW-451.1 Not 3).
    single_pass_over_13mm = any(getattr(p, "layer_thickness_mm", 0.0) > 13.0 for p in passes)

    if req.product_form == "plate":
        forecast = get_asme_test_specimens_and_range(
            coupon_thickness_t_mm=req.wall_thickness_mm,
            impact_testing_required=(req.category in ["Category II", "Toughness Required"]),
            product_form="plate",
            side_bend_substitution=bool(req.side_bend_substitution),
            welding_process=active_proc,
            single_pass_over_13mm=single_pass_over_13mm
        )
    elif req.standard.startswith("API"):
        od_val = req.pipe_od_mm if req.pipe_od_mm and req.pipe_od_mm > 0 else 219.1
        is_annex_a = (req.category in ["Annex A", "Annex A (ECA)"])
        is_annex_b = (req.category == "Annex B" or req.manufacturing_type == "hot_tap")
        is_repair = (req.manufacturing_type == "repair_weld")
        std_route = "annex_a" if is_annex_a else ("annex_b" if is_annex_b else ("section_10" if is_repair else "section_5"))
        forecast = get_api1104_test_specimens(
            od_mm=od_val,
            wall_thickness_mm=req.wall_thickness_mm,
            smys_ksi=smys_val,
            application_method=req.application_method,
            is_category_2=(req.category == "Category II"),
            is_annex_b=is_annex_b,
            standard_route=std_route,
            manufacturing_type=req.manufacturing_type or "mainline",
            hot_tap_fitting=req.hot_tap_fitting or "split_tee",
            hot_tap_view=hot_tap_view if is_hot_tap else None,
            is_repair=is_repair,
            repair_type=req.repair_type or "full_thickness"
        )
        if is_annex_a:
            notices.append(
                "API 1104 Annex A (ECA): Mühendislik Kritik Değerlendirme rotası devrededir. "
                "Tablo A.1 uyarınca nitelendirilen et kalınlığı aralığı t ± 3.18 mm (±0.125 in.) ve çap aralığı sınırlandırılmıştır. "
                "Kırılma mekaniği (CTOD) ve Charpy V-Notch (CVN) darbe tokluğu testleri zorunludur."
            )
    else:
        forecast = get_asme_test_specimens_and_range(
            coupon_thickness_t_mm=req.wall_thickness_mm,
            impact_testing_required=(req.category in ["Category II", "Toughness Required"]),
            product_form=req.product_form or "pipe",
            pipe_od_mm=req.pipe_od_mm or 219.1,
            side_bend_substitution=bool(req.side_bend_substitution),
            welding_process=active_proc,
            single_pass_over_13mm=single_pass_over_13mm
        )

    return forecast, active_proc, single_pass_over_13mm


def _evaluate_inservice_burn_through(
    req: GeneratePassesRequest,
    passes: List[Any],
    is_hot_tap: bool,
    hot_tap_view: str,
    tf: float,
) -> Dict[str, Any]:
    """Evaluate burn-through risk for hot-tap / Annex B in-service welding."""
    root_net_hi = passes[0].net_heat_input_kj_mm if (passes and passes[0].net_heat_input_kj_mm) else (passes[0].heat_input_kj_mm if passes else 0.8)
    root_net_hi = passes[0].net_heat_input_kj_mm if (passes and passes[0].net_heat_input_kj_mm) else (passes[0].heat_input_kj_mm if passes else 0.8)

    if is_hot_tap:
        if hot_tap_view in ("longitudinal", "sb_fillet"):
            if hot_tap_view == "sb_fillet":
                burn_through_eval = {
                    "risk_level": "SAFE",
                    "is_thin_wall": False,
                    "remaining_thickness_mm": min(tf, 9.5),
                    "heat_input_kj_mm": root_net_hi,
                    "warning": "Manşon-branşman köşe kaynağı branşman borusu ile manşon boğazı arasında kaynatılmaktadır; ana boruda delinme riski yoktur."
                }
            elif req.hot_tap_fitting in ["split_tee", "full_encirclement_sleeve", "reinforcing_sleeve"]:
                burn_through_eval = {
                    "risk_level": "SAFE",
                    "is_thin_wall": False,
                    "remaining_thickness_mm": tf,
                    "heat_input_kj_mm": root_net_hi,
                    "warning": "Boyuna dikiş çelik altlık laması (backing strip) üzerinde kaynatılmaktadır; ana boru cidarında delinme (burn-through) riski yoktur."
                }
            else:
                burn_through_eval = {
                    "risk_level": "SAFE",
                    "is_thin_wall": False,
                    "remaining_thickness_mm": min(tf, 9.5),
                    "heat_input_kj_mm": root_net_hi,
                    "warning": "İç branşman boğaz kaynağı branşman borusu ile takviye elemanı arasında kaynatılmaktadır; ana boruda delinme riski yoktur."
                }
        elif req.hot_tap_fitting == "reinforcing_sleeve":
            burn_through_eval = {
                "risk_level": "SAFE",
                "is_thin_wall": False,
                "remaining_thickness_mm": req.wall_thickness_mm,
                "heat_input_kj_mm": 0.0,
                "warning": "Tip A manşonlarda ana boruya köşe kaynağı yapılmaz (ASME B31.8 §851.4). Delinme riski yoktur."
            }
        else:
            burn_through_eval = evaluate_annex_b_burn_through(req.wall_thickness_mm, root_net_hi)
    else:
        # Burn-through evaluation only for hot-tap / Annex B in-service welding
        is_hot_tap = req.manufacturing_type == "hot_tap" or req.category == "Annex B"
        if is_hot_tap:
            burn_through_eval = evaluate_annex_b_burn_through(
                req.wall_thickness_mm,
                root_net_hi,
                flow_rate_m3s=req.flow_rate_m3s,
                pressure_bar=req.pressure_bar,
                fluid_type=req.fluid_type or "gas",
            )
        else:
            burn_through_eval = {
                "risk_level": "NOT_APPLICABLE",
                "is_thin_wall": False,
                "remaining_thickness_mm": req.wall_thickness_mm,
                "heat_input_kj_mm": root_net_hi,
                "warning": "Delinme (burn-through) riski yalnızca Annex B / Hot-Tap senaryolarında değerlendirilir."
            }

    return burn_through_eval


# Tek paso (weave) genişliği üst sınırı — MÜHENDİSLİK TARAMA VARSAYIMI.
# NOT: ASME Section IX ve API 1104 sayısal bir weave/bead genişliği sınırı
# VERMEZ; bunlar proje şartnamesi / saha pratiği değerleridir (yaygın: tek paso
# weave <= 3–5× elektrot çapı; mutlak üst sınır ~16 mm). Nihai değer proje
# WPS/şartnamesine göre teyit edilmelidir. Essential Variable olanlar ayrıdır:
# QW-410.9 (tek/çok paso per side) ve QW-409 (ısı girdisi).
MAX_BEAD_DIA_FACTOR = 3.0   # weave <= 3× elektrot çapı (muhafazakâr şartname varsayılanı; 5×'e çıkarılabilir)
MAX_BEAD_WIDTH_MM = 16.0    # mutlak üst sınır (bazı projeler 12.5 mm / 0.5 in kullanır)
MIN_BEAD_WIDTH_MM = 6.0     # taban (ince elektrotta paso sayısını sınırlar)


def _max_bead_width_mm(
    diameter_mm: Any,
    factor: Optional[float] = None,
    cap_mm: Optional[float] = None,
    floor_mm: Optional[float] = None,
) -> float:
    """Maks. tek paso (weave) genişliği — tarama değeri (bkz. üstteki sabitler).

    ASME IX / API 1104 sayısal sınır vermez; proje şartnamesi/saha pratiği
    temel alınır. `factor`, `cap_mm`, `floor_mm` ile proje bazlı geçersiz
    kılınabilir; None ise modül varsayılanları kullanılır. Bu varsayım aşırı
    weave'i (tane irileşmesi, tokluk düşüşü, ısı girdisi kontrolü) sınırlar ve
    yalnızca yönlendiricidir.
    """
    try:
        dia = float(diameter_mm)
    except (TypeError, ValueError):
        dia = 3.2
    f = MAX_BEAD_DIA_FACTOR if factor is None else max(1.0, float(factor))
    cap = MAX_BEAD_WIDTH_MM if cap_mm is None else max(1.0, float(cap_mm))
    floor = MIN_BEAD_WIDTH_MM if floor_mm is None else max(0.5, float(floor_mm))
    return max(floor, min(cap, f * dia))


def _groove_width_at_height(height_mm: float, joint_type: str, bevel_half_deg: float, root_gap_mm: float) -> float:
    """Ağız genişliği W(y) — ağız tipine duyarlı.

    - Square / I-groove: W ≈ kök boşluğu (tek bead).
    - U / J: yanlar hemen hemen paralel; W ≈ kök + küçük land (tek bead).
    - Single-Bevel (tek taraflı): W(y) = y·tan(α) + kök.
    - Single-V / Compound-V / Double-Bevel (iki taraflı): W(y) = 2·y·tan(α) + kök.
    """
    jt = str(joint_type or "").lower()
    y = max(0.0, float(height_mm))
    gap = max(0.0, float(root_gap_mm))
    slope = math.tan(math.radians(max(1.0, float(bevel_half_deg))))

    if ("square" in jt) or ("kare" in jt) or ("i-groove" in jt) or ("i groove" in jt) or ("flat butt" in jt):
        return gap
    if any(k in jt for k in (
        "single-u", "single u", "double-u", "double u", "tek u", "çift u", "cift u",
        "u-groove", "u groove", "single-j", "single j", "double-j", "double j",
        "tek j", "çift j", "cift j", "j-groove", "j groove",
    )):
        return gap + 2.0 * min(y, 1.5)  # U/J: neredeyse paralel kenar -> tek bead

    one_sided = ("single-bevel" in jt) or ("tek yarık" in jt) or ("tek yarik" in jt) or (
        "bevel" in jt and "double" not in jt and "compound" not in jt
    )
    factor = 1.0 if one_sided else 2.0
    return factor * y * slope + gap


def _apply_hot_tap_split_model(req: GeneratePassesRequest, passes: List[Any], notices: List[str]) -> None:
    """Hot-tap kaynaklarında görünüme göre yan yana çoklu paso (split-pass).

    Görünüme göre 'kapsama genişliği' hesaplanır; bu genişlik tek paso sınırını
    (w_max) aşarsa dolgu/kapak katmanları N = clamp(1..4, ceil(w / w_max)) pasoya
    bölünür:
      - fillet   : köşe bacağı (leg)
      - sb_fillet: manşon-branşman köşe bacağı (t_groove tabanlı)
      - branch   : branşman oluk açıklığı W1 = max(3B/8, 6.35)
      - longitudinal: altlık lamalı boyuna V-alın (yüksekliğe bağlı)
    Tarama değeri; proje WPS/şartnamesine göre teyit edilmelidir.
    """
    view = (req.hot_tap_view or "fillet").lower()
    th = float(req.wall_thickness_mm or 8.18)
    tf = float(req.fitting_thickness_mm or 9.5)
    gap = 1.6
    bevel = float(req.bevel_angle or 30.0)
    fitting = (req.hot_tap_fitting or "split_tee").lower()
    branch_b = float(req.branch_thickness_mm or req.fitting_thickness_mm or 9.5)

    def coverage(y_mid: float) -> float:
        if view == "fillet":
            if fitting == "saddle":
                return round(min(tf, th), 2)
            return round(max(1.0 * th + gap, min(tf, 1.2 * th + gap)), 2)
        if view == "sb_fillet":
            tg = min(branch_b, 9.5)
            return round(max(1.0 * tg + gap, min(tf, 1.2 * tg + gap)), 2)
        if view == "branch":
            return round(max(3.0 * branch_b / 8.0, 6.35), 2)
        # longitudinal: altlık lamalı boyuna V-alın (yüksekliğe bağlı)
        return _groove_width_at_height(y_mid, req.joint_type, bevel, gap)

    height = 0.0
    split_layers = 0
    total_beads = 0
    max_w = 0.0
    for idx, p in enumerate(passes):
        try:
            th_l = float(getattr(p, "layer_thickness_mm", 0.0) or 0.0)
        except (TypeError, ValueError):
            th_l = 0.0
        y_mid = height + th_l / 2.0
        height += th_l

        p.layer_index = idx + 1
        p.bead_index = 0
        p.lateral_position_mm = 0.0
        p.bead_count = 1
        p.bead_positions_mm = None
        p.bead_span_mm = None

        if getattr(p, "pass_type", "") not in ("fill", "cap"):
            continue
        w = coverage(y_mid)
        w_max = _max_bead_width_mm(
            getattr(p, "diameter_mm", 3.2),
            factor=req.bead_dia_factor,
            cap_mm=req.max_bead_width_mm,
            floor_mm=req.min_bead_width_mm,
        )
        if w <= w_max:
            continue
        n = max(1, min(4, int(math.ceil(w / w_max))))
        if n <= 1:
            continue
        p.bead_count = n
        p.bead_span_mm = round(w, 2)
        p.bead_positions_mm = [round(w * (k + 0.5) / n, 2) for k in range(n)]
        split_layers += 1
        total_beads += n
        max_w = max(max_w, w)

    if split_layers:
        notices.append(
            f"Split-Pass (Hot-Tap {view}): Katman kapsama genişliği tek paso sınırını (5×elektrot çapı, ≤16 mm) "
            f"aştığından {split_layers} dolgu/kapak katmanı yan yana paso ile doldurulur. Toplam yan yana paso: {total_beads}; "
            f"en geniş ≈ {max_w:.1f} mm. (Tarama değeri; proje WPS/şartnamesine göre teyit edilmelidir.)"
        )


def _apply_split_pass_model(req: GeneratePassesRequest, passes: List[Any], notices: List[str]) -> None:
    """Katman bazlı çoklu paso (split-pass) planı.

    Kural: bir katmanın ağız genişliği W(y), tek paso en-boy sınırını
    (5×elektrot çapı, proje üst sınırı 16 mm) aşarsa o katman yan yana N paso
    ile doldurulur: N = clamp(1..4, ceil(W / w_max)). Kök ve sıcak paso (dar)
    tek bead kalır. Yalnızca alın (V/bevel) ağızları için geçerlidir; köşe
    (hot-tap) ve tamir kaynakları kendi geometri modellerini kullanır.
    Standart dayanak: ASME QW-410.9 (tek/çok paso per side Essential Variable),
    QW-409 (ısı girdisi), API 1104 Tablo 1.
    """
    if req.manufacturing_type == "repair_weld":
        return
    if req.manufacturing_type == "hot_tap":
        _apply_hot_tap_split_model(req, passes, notices)
        return

    bevel_half = float(req.bevel_angle or 30.0)
    gap = float(req.root_gap_mm if req.root_gap_mm is not None else 1.6)

    height = 0.0
    split_layers = 0
    total_beads = 0
    max_w = 0.0

    for idx, p in enumerate(passes):
        try:
            th = float(getattr(p, "layer_thickness_mm", 0.0) or 0.0)
        except (TypeError, ValueError):
            th = 0.0
        y_mid = height + th / 2.0
        height += th

        # Her paso bir katmandır; varsayılan: tek bead.
        p.layer_index = idx + 1
        p.bead_index = 0
        p.lateral_position_mm = 0.0
        p.bead_count = 1
        p.bead_positions_mm = None
        p.bead_span_mm = None

        if getattr(p, "pass_type", "") not in ("fill", "cap"):
            continue

        w = _groove_width_at_height(y_mid, req.joint_type, bevel_half, gap)
        w_max = _max_bead_width_mm(
            getattr(p, "diameter_mm", 3.2),
            factor=req.bead_dia_factor,
            cap_mm=req.max_bead_width_mm,
            floor_mm=req.min_bead_width_mm,
        )
        if w <= w_max:
            continue

        n = max(1, min(4, int(math.ceil(w / w_max))))
        if n <= 1:
            continue

        p.bead_count = n
        p.bead_span_mm = round(w, 2)
        p.bead_positions_mm = [round(-w / 2.0 + w * (k + 0.5) / n, 2) for k in range(n)]
        split_layers += 1
        total_beads += n
        max_w = max(max_w, w)

    if split_layers:
        notices.append(
            f"Split-Pass (Çoklu Paso / Katman): Maks. tek paso genişliği (5×elektrot çapı, ≤16 mm) "
            f"aşıldığından {split_layers} dolgu/kapak katmanı yan yana paso ile doldurulur. "
            f"Toplam yan yana paso: {total_beads}; en geniş katman ağızı ≈ {max_w:.1f} mm. "
            f"Paso sırası soldan sağa (bindirme ~1/3); ASME QW-410.9 ve QW-409 (ısı girdisi dağılımı) etkilenir. "
            f"(Tek paso genişliği eşiği tarama değeridir; proje WPS/şartnamesine göre teyit edilmelidir.)"
        )



def _apply_repair_weld_model(req: GeneratePassesRequest, passes: List[Any], notices: List[str]) -> List[Any]:
    """Apply API 1104 Section 10 localized repair-pass model; returns (possibly trimmed) passes."""
    # ------------------------------------------------------------------
    # API 1104 Section 10 - Lokalize tamir paso modeli
    # Tamir derinliği, tamir tipine göre belirlenir ve pasolar bu LOKAL
    # derinlik/uzunluk boyunca üretilir (tüm çevresel kaynak değildir).
    # ------------------------------------------------------------------
    if req.manufacturing_type == "repair_weld":
        _rt = (req.repair_type or "full_thickness").lower()
        _t = float(req.wall_thickness_mm)
        if _rt == "full_thickness":
            repair_depth = round(_t, 2)
        elif _rt in ("internal_partial", "external_partial"):
            repair_depth = round(_t * 0.5, 2)
        elif _rt == "cover_pass":
            repair_depth = round(min(3.0, _t * 0.3), 2)
        else:  # back_weld
            repair_depth = round(min(2.5, _t * 0.3), 2)
        # Katman kalınlığı ~2.2 mm hedefiyle lokal paso sayısı
        target_beads = max(1, min(10, int(math.ceil(repair_depth / 2.2))))
        # back_weld ve cover_pass tek katmanlıktır
        if _rt in ("back_weld", "cover_pass"):
            target_beads = 1
        # Mevcut paso listesini lokal derinliğe göre kırp / katman kalınlıklarını ölçekle
        if len(passes) > target_beads:
            passes = passes[:target_beads]
            if passes:
                last = passes[-1]
                if hasattr(last, "pass_name") and "kapak" not in last.pass_name.lower() and "cap" not in last.pass_name.lower():
                    last.pass_name = last.pass_name + " (Tamir Kapak)"
                if hasattr(last, "pass_type"):
                    last.pass_type = "cap"
        per_layer = round(repair_depth / max(len(passes), 1), 2)
        for _p in passes:
            _p.layer_thickness_mm = per_layer
            _p.repair_depth_mm = repair_depth
            _p.repair_localized = True
        notices.append(
            f"API 1104 Section 10 (Repair): Lokalize tamir modeli uygulandı. Tamir tipi: {_rt}, "
            f"tamir derinliği ≈ {repair_depth} mm, lokal paso sayısı: {len(passes)} (katman ≈ {per_layer} mm), "
            f"tamir alanı uzunluğu: {req.repair_area_length_mm if req.repair_area_length_mm else 'belirtilmedi'} mm. "
            f"Her tamir alanı min. 50 mm olmalıdır (10.2.6.2)."
        )

    return passes


def _pass_display_name(p_type: str, is_hot_tap: bool, hot_tap_view: str, hot_tap_fitting: str, fill_idx: int) -> tuple:
    """Return the localized pass name and the updated fill index."""
    if is_hot_tap and hot_tap_view == "fillet":
        if p_type == "root":
            p_name = "Kök Köşe Pasosu (Fillet Root)"
        elif p_type == "temper_bead":
            p_name = "TEMPER BEAD (Tavlama Pasosu - HAZ Sertlik Kırıcı)"
        elif p_type == "cap":
            p_name = "Kapak Köşe Pasosu (Fillet Cap)"
        else:
            p_name = f"Dolgu Köşe Pasosu {fill_idx} (Fillet Fill)"
            fill_idx += 1
    elif is_hot_tap and hot_tap_view == "branch":
        if p_type == "root":
            p_name = "Branşman Oluk Kök Pasosu (Branch Groove Root)"
        elif p_type == "hot":
            p_name = "Branşman Oluk Sıcak Pasosu (Branch Groove Hot Pass)"
        elif p_type == "cap":
            p_name = "Branşman Oluk Kapak Pasosu (Branch Groove Cap)"
        else:
            p_name = f"Branşman Oluk Dolgu Pasosu {fill_idx} (Branch Groove Fill)"
            fill_idx += 1
    elif is_hot_tap and hot_tap_view == "sb_fillet":
        if p_type == "root":
            p_name = "Manşon-Branşman Kök Köşe Pasosu (Sleeve-to-Branch Fillet Root)"
        elif p_type == "cap":
            p_name = "Manşon-Branşman Kapak Köşe Pasosu (Sleeve-to-Branch Fillet Cap)"
        else:
            p_name = f"Manşon-Branşman Dolgu Köşe Pasosu {fill_idx} (Sleeve-to-Branch Fillet Fill)"
            fill_idx += 1
    elif is_hot_tap and hot_tap_view == "longitudinal":
        if hot_tap_fitting in ["split_tee", "full_encirclement_sleeve", "reinforcing_sleeve"]:
            if p_type == "root":
                p_name = "Kök Paso (Altlık Laması Üzeri)"
            elif p_type == "hot":
                p_name = "Sıcak Paso (Hot Pass)"
            elif p_type == "cap":
                p_name = "Kapak Paso (Cap)"
            else:
                p_name = f"Dolgu Paso {fill_idx} (Fill)"
                fill_idx += 1
        else:
            # saddle or reinforcement_pad
            if p_type == "root":
                p_name = "Branşman Kök Pasosu (Branch Root)"
            elif p_type == "cap":
                p_name = "Branşman Kapak Pasosu (Branch Cap)"
            else:
                p_name = f"Boğaz Dolgu Pasosu {fill_idx} (Collar Fill)"
                fill_idx += 1
    else:
        if p_type == "root":
            p_name = "Kök Paso (Root)"
        elif p_type == "hot":
            p_name = "Sıcak Paso (Hot Pass)"
        elif p_type == "cap":
            p_name = "Kapak Paso (Cap)"
        else:
            p_name = f"Dolgu Paso {fill_idx} (Fill)"
            fill_idx += 1

    return p_name, fill_idx


def _append_construction_notices(
    req: GeneratePassesRequest,
    passes: List[Any],
    strategy: Dict[str, Any],
    notices: List[str],
    is_hot_tap: bool,
    hot_tap_view: str,
    single_pass_over_13mm: bool,
    tf: float,
    th: float,
) -> None:
    """Append fit-up / taper / undermatch / temper-bead / tie-in construction notices."""
    # Engineering notices for thin wall, single-pass limit, hot-tap & undermatch
    if req.wall_thickness_mm < 4.0:
        notices.append(
            "İnce Kesit Bildirimi (t < 4.0 mm): İnce et kalınlığı sebebiyle kök pasodan sonra bağımsız sıcak paso (hot pass) "
            "uygulanmamış olup doğrudan dolgu/kapak pasosuna geçilmiştir (API 1104 §5.4.2.5 uyarınca uygundur)."
        )

    # Single-pass layer thickness notice (ASME QW-403.9 / QW-451.1 Note 3)
    # NOT: > 13 mm bir ihlal değildir; nitelenen maks. temel metal 2T yerine 1.1T olur.
    if req.standard.startswith("ASME") and single_pass_over_13mm:
        max_p_t = max(getattr(p, "layer_thickness_mm", 0.0) for p in passes)
        cap_11t = round(1.1 * float(req.wall_thickness_mm), 2)
        notices.append(
            f"ASME QW-403.9 Kısıtı (İhlal Değil): Tek pasoda yatırılan birikinti kalınlığı ({max_p_t} mm) > 13 mm (0.5 in.) olduğundan "
            f"bu prosedürün nitelediği maksimum temel metal kalınlığı 2T yerine 1.1T = {cap_11t} mm ile sınırlandırılır "
            "(QW-451.1 Not 3). Daha geniş kalınlık kapsamı için paso sayısını artırınız."
        )

    if req.manufacturing_type == "hot_tap" or req.category == "Annex B":
        fit_labels = {
            "split_tee": "Split-Tee (Tam Saran T-Manşon)",
            "reinforcement_pad": "Reinforcement Pad (Dairesel Takviye Pedi)",
            "saddle": "Welding Saddle (Takviye Semeri)",
            "full_encirclement_sleeve": "Full Encirclement Sleeve (Tip B Basınç Kovanı)",
            "reinforcing_sleeve": "Reinforcing Sleeve (Tip A Takviye Kovanı)"
        }
        fit_name = fit_labels.get(req.hot_tap_fitting, req.hot_tap_fitting or "Split-Tee")
        tf = float(req.fitting_thickness_mm or 9.5)
        th = float(req.wall_thickness_mm)

        if hot_tap_view == "fillet":
            has_temper_fillet = any(getattr(p, "pass_type", "") == "temper_bead" for p in passes)
            temper_suffix = (
                " Son paso olarak ana boru ayak ucuna (toe) kontrollü Temper Bead uygulanmıştır (1.0-2.5 mm içeride, arc-strike yasak)."
                if has_temper_fillet else
                " Bu dizilimde Temper Bead kapatılmıştır; standart Cap ile bitirilmiştir."
            )
            if req.hot_tap_fitting == "reinforcing_sleeve":
                notices.append(
                    "Canlı Hat / Hot-Tap Kaynağı (Annex B & ASME B31.8 §851.4): Tip A Açık Uçlu Takviye Kovanında "
                    "ana boruya çevresel köşe kaynağı YAPILMAZ (çentik gerilmesi ve delinme riskini önlemek için). "
                    "Bu kaynak türünde paso dizilimi sıfırdır. Yalnızca boyuna dikişler çelik altlık laması ile kaynatılır."
                )
            elif req.hot_tap_fitting == "saddle":
                _w3 = round(min(tf, th), 2)
                notices.append(
                    "Welding Saddle (Takviye Semeri - Fig I-1.1-2(a)): Semerin branşman ve header cidarını birleştiren "
                    f"her iki kaynağı da W3'tür (W3 = min(M, H) = {_w3} mm; M = tf = {tf} mm, H = th = {th} mm). "
                    "Min boğaz a = 0.707 × W3 [not (a)]. M > H ise etek header kalınlığına pahlanır [not (b)]. "
                    "ASME B31.8 §831.4.1(h) uyarınca kaynak öncesi gaz tahliye deliği (weep hole min. 1/4\" NPT) bırakılmalı "
                    "[not (c)] ve HAZ sertliği <= 350 HV10 hedeflenmelidir." + temper_suffix
                )
            elif req.hot_tap_fitting == "reinforcement_pad":
                notices.append(
                    "Reinforcement Pad (Dairesel Takviye Pedi - Dış Çevre Köşe Kaynağı): Takviye pedi dış çevresi ana boruya "
                    "kaynatılmakta olup delinme riski ana boru et kalınlığına bağlıdır. ASME B31.8 §831.4.1(h) uyarınca hava tahliye deliği (weep hole) "
                    "açılmalıdır." + temper_suffix
                )
            else:
                has_temper = any(getattr(p, "pass_type", "") == "temper_bead" for p in passes)
                if has_temper:
                    notices.append(
                        f"Canlı Hat / Hot-Tap Kaynağı (Annex B & ASME B31.8): Ana boru cidarındaki aşırı sertleşmeyi ve HICC çatlak riskini önlemek "
                        f"için {fit_name} çevre köşe dikişlerinde ana boru ayağına (toe) kontrollü Temper Bead (Tavlama Pasosu) uygulanacaktır. "
                        "Ayak ucundan 1.0-2.5 mm içeride, yalnızca kapak pasosu üzerine çekilir; arkın ana boruya dokunması (arc-strike) yasaktır."
                    )
                else:
                    notices.append(
                        f"Canlı Hat / Hot-Tap Kaynağı (Annex B): {fit_name} çevre köşe dikişi Temper Bead uygulanmadan standart Cap ile bitirilmiştir "
                        "(ısı girdisi + ön ısıtma ile HAZ kontrolü öngörülmüştür)."
                    )
        elif hot_tap_view == "branch":
            notices.append(
                f"Branşman Oluk Kaynağı (Branch Groove - {fit_name}): Branşman borusu ile taşıyıcı boru açıklığı arasındaki oluk dikişidir "
                f"(ASME B31.8 Şekil I-1.1-2/I-1.1-3). Oluk doğrudan ana boruya açıldığından delinme (burn-through) kontrolü ana boru cidarına (th = {th} mm) göredir; "
                "düşük hidrojenli (E7018-1) uphill prosedür ve PRCI termal modelle ısı girdisi zarfı zorunludur."
            )
        elif hot_tap_view == "sb_fillet":
            notices.append(
                f"Manşon-Branşman Köşe Kaynağı (Sleeve-to-Branch Fillet - {fit_name}): Branşman çıkış borusu ile manşon boğazı arasındaki "
                "birleştirme köşe kaynağıdır. Ana boru gövdesine doğrudan kaynak yapılmadığından delinme riski bulunmamaktadır."
            )
        else:  # hot_tap_view == "longitudinal"
            if req.hot_tap_fitting in ["split_tee", "full_encirclement_sleeve", "reinforcing_sleeve"]:
                notices.append(
                    f"Boyuna Kaynak Dikişi (Longitudinal Seam - {fit_name}): Manşon boyuna kaynağı çelik altlık laması (backing strip) "
                    f"üzerinde tek taraflı V-alın kaynağı olarak icra edilir. Et kalınlığı manşon kalınlığına (tf = {tf} mm) göredir. "
                    "Altlık laması ana boruyu koruduğundan ana boru cidarında delinme (burn-through) riski yoktur."
                )
            else:
                # saddle or reinforcement_pad: Inner Branch Collar Fillet Weld
                notices.append(
                    f"{fit_name} - İç Branşman Boğaz Kaynağı: Takviye semeri/pedi manşon boğazı ile branşman çıkış borusu "
                    "arasındaki birleştirme köşe kaynağıdır. Ana boru gövdesine doğrudan kaynak yapılmadığından delinme riski bulunmamaktadır."
                )

        if req.fitting_thickness_mm and hot_tap_view == "fillet":
            if req.hot_tap_fitting == "saddle" and tf > th:
                notices.append(
                    f"ASME B31.8 Şekil I-1.1-2 Not (b) Taper Uyarısı: Semer sac kalınlığı (M = tf = {tf} mm), "
                    f"header et kalınlığını (H = th = {th} mm) aştığı için "
                    f"semer eteği header cidar kalınlığına pahlanmalıdır (taper transition)."
                )
            elif req.hot_tap_fitting in ("split_tee", "full_encirclement_sleeve"):
                # Fig I-1.1-4: End face = 1.4 × kovan hesap cidarı (max). Hesap cidarı
                # girilmezse muhafazakar olarak boru cidarı (th) kullanılır.
                t_req_in = req.sleeve_required_thickness_mm
                t_req = float(t_req_in) if (t_req_in is not None and float(t_req_in) > 0) else th
                t_req_src = "girilen hesap cidarı" if (t_req_in is not None and float(t_req_in) > 0) else "boruya göre varsayılan (th)"
                if tf > 1.4 * t_req:
                    notices.append(
                        f"ASME B31.8 Şekil I-1.1-4 Taper Uyarısı: Fitting et kalınlığı (tf = {tf} mm), "
                        f"kovan hesap kalınlığının 1.4 katını (1.4 x {t_req} = {(1.4*t_req):.2f} mm, {t_req_src}) aştığı için "
                        f"fitting köşe uçlarında min. 45° pah kırma (taper transition) zorunludur."
                    )
            elif req.hot_tap_fitting != "saddle" and tf > 1.4 * th:
                notices.append(
                    f"ASME B31.8 Şekil I-1.1-4 Taper Uyarısı: Fitting et kalınlığı (tf = {tf} mm), "
                    f"ana boru et kalınlığının 1.4 katını (1.4 x {th} = {(1.4*th):.2f} mm) aştığı için "
                    f"fitting köşe uçlarında min. 45° pah kırma (taper transition) zorunludur."
                )

        # Sert kural: branşmanOD ≤ headerOD (doğrudan API çağrıları için kontrol)
        try:
            _bod = float(req.branch_diameter_mm) if req.branch_diameter_mm is not None else None
            _hod = float(req.pipe_od_mm) if req.pipe_od_mm is not None else None
        except (TypeError, ValueError):
            _bod, _hod = None, None
        if _bod is not None and _hod is not None and _bod > _hod:
            notices.append(
                f"Branşman çapı kontrolü: branşman OD ({_bod} mm) header OD ({_hod} mm) değerini aşamaz; "
                f"oran 1.0 ile sınırlandırılmıştır."
            )

    if passes and any("E6010" in p.filler_metal for p in passes if p.pass_type == "root"):
        if req.base_metal_1 in ["X60", "X65", "X70", "X80"]:
            notices.append(
                f"Kök Pasoda Undermatch (E6010 / {req.base_metal_1}): API 1104 §5.4.2.2 ve saha boru hattı mühendislik pratiği "
                "uyarınca kök pasoda E6010 kullanımı kök çatlak direncini artırmak ve yüksek nüfuziyet sağlamak amacıyla standart bir saha uygulamasıdır; "
                "mukavemet hesaplarında dolgu ve kapak pasolarının (E8010/E8018) ana metale tam uyumu (matching/overmatching) esastır."
            )

    # Tie-in / Gold Weld mühendislik notu
    if (strategy.get("id") or "") == "api_tiein_gold_weld":
        notices.append(
            "Tie-in / Gold Weld (Kapanış Dikişi): Basınç testi uygulanamaz; B31.8 §841.3.1 / B31.4 §437.1.4 uyarınca %100 RT veya %100 UT "
            "+ kök ve kapakta MT/PT zorunludur. Yüksek kısıtlama nedeniyle düşük hidrojenli uphill prosedür ve yüksek vasıflı kaynakçı gerekir."
        )

    # Akıllı Temper Bead önerisi (CE/Pcm veya ince cidar/düşük HI)
    try:
        ce_val = float(req.mtc_ce) if req.mtc_ce is not None else None
    except (TypeError, ValueError):
        ce_val = None
    try:
        pcm_val = float(req.mtc_pcm) if req.mtc_pcm is not None else None
    except (TypeError, ValueError):
        pcm_val = None
    has_temper_now = any(getattr(p, "pass_type", "") == "temper_bead" for p in passes)
    if is_hot_tap and hot_tap_view == "fillet" and not has_temper_now:
        if (ce_val is not None and ce_val > 0.43) or (pcm_val is not None and pcm_val > 0.20):
            notices.append(
                f"Akıllı Öneri: Karbon eşdeğeri yüksek (CE={ce_val}, Pcm={pcm_val}) olduğundan HAZ sertlik riski artar; "
                "Temper Bead (HAZ Tavlama Pasosu) uygulanması önerilir."
            )

    # HI_TB >= HI_root doğrulaması
    temper_passes = [p for p in passes if getattr(p, "pass_type", "") == "temper_bead"]
    if temper_passes and passes:
        root_hi = passes[0].heat_input_kj_mm or 0.0
        tb_hi = temper_passes[-1].heat_input_kj_mm or 0.0
        if tb_hi + 1e-9 < root_hi:
            notices.append(
                f"DİKKAT: Temper Bead ısı girdisi ({tb_hi} kJ/mm) kök paso ısı girdisinden ({root_hi} kJ/mm) düşüktür; "
                "HI_TB ≥ HI_root şartı için temper paso akımı/hızı gözden geçirilmelidir."
            )
        else:
            notices.append(
                f"Temper Bead doğrulaması: HI_TB ({tb_hi} kJ/mm) ≥ HI_kök ({root_hi} kJ/mm) sağlanmıştır."
            )



def _expand_beads(passes: List[PassParam]) -> List[PassParam]:
    """Çoklu-bead katmanları, her bead ayrı düzenlenebilir paso satırına açar.

    Katman modeli korunur (`layer_index` sabit); her bead kendi `bead_index`,
    `lateral_position_mm` ve benzersiz `pass_number` değerini alır; böylece
    kullanıcı her bead'in parametrelerini (çap/akım/marka/ilerleme) bağımsız
    düzenleyebilir. `expanded=True` ile işaretlenir.
    """
    out: List[PassParam] = []
    num = 0
    for p in passes:
        n = int(getattr(p, "bead_count", 1) or 1)
        positions = getattr(p, "bead_positions_mm", None) or []
        if n <= 1:
            num += 1
            p.pass_number = num
            p.bead_index = 0
            p.lateral_position_mm = 0.0
            p.expanded = True
            out.append(p)
            continue
        for k in range(n):
            q = p.model_copy(deep=True)
            num += 1
            q.pass_number = num
            q.bead_index = k
            q.lateral_position_mm = positions[k] if k < len(positions) else 0.0
            q.pass_name = f"{p.pass_name} · B{k + 1}/{n}"
            q.expanded = True
            out.append(q)
    return out


@router.post("/generate-passes")
def generate_passes(req: GeneratePassesRequest):
    """
    Generates intelligent pass layers, consumable selections, manufacturer operating parameters,
    dynamic heat input, and PQR destructive specimen forecast.
    """
    if req.wall_thickness_mm <= 0:
        raise HTTPException(status_code=400, detail="Et kalınlığı (wall_thickness_mm) 0'dan büyük olmalıdır.")
    if req.product_form == "plate" and req.standard.startswith("API"):
        raise HTTPException(
            status_code=400,
            detail="API 1104 standardı plaka kaynağını kapsamaz (yalnızca boru ve boru hattı bağlantıları). Lütfen standardı ASME Section IX olarak seçiniz."
        )
    if req.product_form == "pipe" and req.pipe_od_mm is not None and req.pipe_od_mm <= 0:
        raise HTTPException(status_code=400, detail="Boru dış çapı (pipe_od_mm) 0'dan büyük olmalıdır.")

    # API 1104 Section 10 (Repair) doğrulaması
    if req.manufacturing_type == "repair_weld" and not str(req.standard or "").startswith("ASME"):
        _valid_rt = {"full_thickness", "internal_partial", "external_partial", "cover_pass", "back_weld"}
        if (req.repair_type or "full_thickness") not in _valid_rt:
            raise HTTPException(
                status_code=400,
                detail=("Geçersiz tamir tipi (repair_type). Geçerli değerler: "
                        "full_thickness, internal_partial, external_partial, cover_pass, back_weld (API 1104 Table 11).")
            )

    t = req.wall_thickness_mm
    passes = []
    brand = req.selected_brand or "Lincoln Electric"

    # Resolve active consumable strategy
    strategy, notices = resolve_consumable_strategy(req)

    def get_pass_overrides(pass_idx: int, pass_type: str, pass_name: str = ""):
        keys = [str(pass_idx), str(pass_idx - 1), pass_type.lower(), pass_name.lower()]

        prog = None
        if req.pass_progressions:
            for k, v in req.pass_progressions.items():
                if k.lower() in keys or k == str(pass_idx):
                    prog = v
                    break
        if not prog and strategy.get("id") in ("pipeline_hybrid", "api_pipeline_hybrid"):
            prog = "vertical_down" if pass_type == "root" else "vertical_up"
        if not prog and (req.consumable_strategy or "auto") != "auto":
            # Explicit senaryo seçiminde strateji ilerleme yönü varsayılan olur
            s_prog = strategy.get("progression")
            if s_prog in ("vertical_up", "vertical_down"):
                prog = s_prog
            elif s_prog == "hybrid":
                prog = "vertical_down" if pass_type == "root" else "vertical_up"
        prog = prog or req.progression or "vertical_down"

        p_brand = None
        if req.pass_brands:
            for k, v in req.pass_brands.items():
                if k.lower() in keys or k == str(pass_idx):
                    p_brand = v
                    break
        p_brand = p_brand or brand

        p_dia = None
        if req.pass_diameters:
            for k, v in req.pass_diameters.items():
                if k.lower() in keys or k == str(pass_idx):
                    p_dia = v
                    break

        custom_f = None
        if req.pass_fillers:
            for k, v in req.pass_fillers.items():
                if k.lower() in keys or k == str(pass_idx):
                    custom_f = v
                    break
        if not custom_f and req.custom_fillers:
            custom_f = req.custom_fillers.get(pass_type)

        return prog, p_brand, p_dia, custom_f

    is_hot_tap = (req.manufacturing_type == "hot_tap" or req.category == "Annex B")
    hot_tap_fitting = (req.hot_tap_fitting or "split_tee").lower()
    tf = float(req.fitting_thickness_mm or 9.5)
    th = float(req.wall_thickness_mm)
    # Bransman duvari B: kullanici girdisi (branch_thickness_mm) oncelikli, yoksa fitting kalinligi
    branch_b = float(req.branch_thickness_mm or req.fitting_thickness_mm or 9.5)
    # Branşman oluk / manşon-branşman köşe kalınlık tabanı (t_branch)
    t_branch_groove = min(branch_b, 9.5)

    # Fitting başına izinli kaynak görünümleri (kaynak kimlik modeli)
    _allowed_views = {
        "split_tee": ["fillet", "longitudinal"],
        "full_encirclement_sleeve": ["fillet", "longitudinal", "branch", "sb_fillet"],
        "reinforcement_pad": ["fillet", "longitudinal", "branch"],
        "saddle": ["fillet", "longitudinal", "branch"],
        "reinforcing_sleeve": ["fillet", "longitudinal"],
    }
    _raw_view = (req.hot_tap_view or "fillet").lower()
    hot_tap_view = _raw_view if _raw_view in _allowed_views.get(hot_tap_fitting, ["fillet", "longitudinal"]) else "fillet"

    # Determine pass types based on target_pass_count, thickness, and hot-tap weld seam
    pass_types, thicknesses = _resolve_pass_types_and_thicknesses(
        req, strategy, is_hot_tap, hot_tap_view, hot_tap_fitting, t, th, tf, branch_b, t_branch_groove
    )

    fill_idx = 1
    for idx, p_type in enumerate(pass_types):
        pass_num = idx + 1
        p_name, fill_idx = _pass_display_name(p_type, is_hot_tap, hot_tap_view, hot_tap_fitting, fill_idx)
        if is_hot_tap and hot_tap_view == "longitudinal":
            effective_weld_t = tf
        elif is_hot_tap and hot_tap_view == "branch":
            effective_weld_t = round(0.707 * max(3.0 * branch_b / 8.0, 6.35), 2)
        elif is_hot_tap and hot_tap_view == "sb_fillet":
            effective_weld_t = t_branch_groove
        else:
            effective_weld_t = t
        p_prog, p_brand, p_dia, custom_p = get_pass_overrides(pass_num, p_type, p_name)
        p_class = resolve_electrode_for_pass(
            base_metal=req.base_metal_1,
            pass_type=p_type,
            progression=p_prog,
            welding_process=req.welding_process,
            category=req.category,
            wall_thickness_mm=effective_weld_t,
            custom_filler=custom_p or (strategy.get(p_type) if req.consumable_strategy and req.consumable_strategy != "auto" else None)
        )
        param = build_pass_param(
            pass_number=pass_num,
            pass_name=p_name,
            pass_type=p_type,
            classification=p_class,
            wall_thickness_mm=effective_weld_t,
            selected_brand=p_brand,
            default_process=req.welding_process,
            forced_progression=p_prog,
            forced_diameter_mm=p_dia,
            layer_thickness_mm=thicknesses[idx] if idx < len(thicknesses) else None
        )
        passes.append(param)

    if req.pass_overrides:
        for po in req.pass_overrides:
            p_idx = po.get("pass_number")
            p_name = po.get("pass_name", "")
            for p in passes:
                if (p_idx is not None and p.pass_number == p_idx) or (p_name and p_name.lower() in p.pass_name.lower()):
                    if "layer_thickness_mm" in po and po["layer_thickness_mm"] is not None:
                        p.layer_thickness_mm = float(po["layer_thickness_mm"])

    _apply_split_pass_model(req, passes, notices)

    passes = _apply_repair_weld_model(req, passes, notices)

    forecast, active_proc, single_pass_over_13mm = _forecast_pqr_specimens(
        req, passes, is_hot_tap, hot_tap_view, notices
    )
    _append_construction_notices(req, passes, strategy, notices, is_hot_tap, hot_tap_view, single_pass_over_13mm, tf, th)
    burn_through_eval = _evaluate_inservice_burn_through(req, passes, is_hot_tap, hot_tap_view, tf)
    if req.expand_beads:
        passes = _expand_beads(passes)
    # Dynamic thermal & metallurgical engineering recommendations
    is_cell = False
    if passes:
        p0_fm = passes[0].filler_metal.upper()
        is_cell = any(x in p0_fm for x in ["E6010", "E7010", "E8010"]) or (getattr(passes[0], "is_low_hydrogen", None) is False)

    thermal_pkg = get_complete_thermal_package(
        standard=req.standard,
        base_metal=req.base_metal_1,
        wall_thickness_mm=req.wall_thickness_mm,
        ambient_temp_c=req.ambient_temp_c if req.ambient_temp_c is not None else 20.0,
        is_cellulosic=is_cell,
        category=req.category,
        mtc_ce=req.mtc_ce,
        mtc_pcm=req.mtc_pcm,
        heat_input_kj_mm=(passes[0].heat_input_kj_mm if passes else None),
        chemistry=req.mtc_chemistry,
        process=active_proc,
        used_pipe=bool(req.used_pipe),
        sour_service=(
            req.sour_service
            if req.sour_service is not None
            else any(k in str(req.service_condition or "").lower() for k in ("sour", "nace", "eksi"))
        ),
    )

    return {
        "passes": [p.model_dump() for p in passes],
        "total_passes": len(passes),
        "active_strategy": strategy,
        "selected_brand": brand,
        "notices": notices,
        "pqr_forecast": forecast,
        "burn_through_risk": burn_through_eval,
        "thermal_recommendations": thermal_pkg
    }

class ThermalRecommendationRequest(SizeLimitedModel):
    standard: str = "API 1104"
    base_metal: str = "X52"
    wall_thickness_mm: float = 8.18
    ambient_temp_c: float = 20.0
    is_cellulosic: bool = True
    category: str = "Category I"
    welding_process: str = "SMAW"
    mtc_ce: Optional[float] = None
    mtc_pcm: Optional[float] = None
    heat_input_kj_mm: Optional[float] = None
    chemistry: Optional[Dict[str, float]] = None
    d2_mm: Optional[float] = 0.0
    d3_mm: Optional[float] = 0.0
    hydrogen_class: Optional[str] = "H10"
    used_pipe: Optional[bool] = False
    sour_service: Optional[bool] = None

@router.post("/thermal-recommendations")
def get_thermal_recommendations_endpoint(req: ThermalRecommendationRequest):
    """
    Computes real-time thermal and metallurgical recommendations based on chemistry, thickness, ambient air temp, and electrode type.
    """
    return get_complete_thermal_package(
        standard=req.standard,
        base_metal=req.base_metal,
        wall_thickness_mm=req.wall_thickness_mm,
        ambient_temp_c=req.ambient_temp_c,
        is_cellulosic=req.is_cellulosic,
        category=req.category,
        mtc_ce=req.mtc_ce,
        mtc_pcm=req.mtc_pcm,
        heat_input_kj_mm=req.heat_input_kj_mm,
        chemistry=req.chemistry,
        d2_mm=req.d2_mm or 0.0,
        d3_mm=req.d3_mm or 0.0,
        hydrogen_class=req.hydrogen_class or "H10",
        process=req.welding_process or "SMAW",
        used_pipe=bool(req.used_pipe),
        sour_service=bool(req.sour_service),
    )

@router.post("/validate-param")
def validate_param(
    classification: str,
    diameter_mm: float,
    amperage: float,
    voltage: float,
    travel_speed_mm_min: float,
    welding_process: str = "SMAW",
    layer_thickness_mm: Optional[float] = None,
    standard: Optional[str] = None,
    coupon_thickness_mm: Optional[float] = None,
    max_layer_thickness_mm: Optional[float] = None,
    min_layer_thickness_mm: Optional[float] = None
):
    """
    Boundary enforcement: Checks against manufacturer catalog limits.
    ASME Section IX QW-403.9: tek paso > 13 mm bir İHLAL DEĞİLDİR; nitelenen maks.
    temel metal kalınlığı 1.1T ile sınırlanır (uyarı olarak raporlanır).
    """
    if travel_speed_mm_min <= 0:
        raise HTTPException(status_code=400, detail="İlerleme hızı (travel_speed_mm_min) 0'dan büyük olmalıdır.")

    matched_filler = None
    matched_size = None
    for f in FILLER_METALS:
        if f["classification"] == classification:
            matched_filler = f
            for s in f["sizes"]:
                if abs(s["diameter_mm"] - diameter_mm) < 0.2:
                    matched_size = s
                    break
            break

    errors = []
    warnings = []
    if matched_size:
        if amperage < matched_size["min_amps"] or amperage > matched_size["max_amps"]:
            errors.append(f"Akım ({amperage} A) üretici güvenli sınırları ({matched_size['min_amps']} - {matched_size['max_amps']} A) dışındadır!")
        if voltage < matched_size["min_volts"] or voltage > matched_size["max_volts"]:
            errors.append(f"Gerilim ({voltage} V) üretici güvenli sınırları ({matched_size['min_volts']} - {matched_size['max_volts']} V) dışındadır!")

    # ASME Section IX QW-403.9 — kısıt (ihlal değil)
    qw403_9 = None
    is_asme = bool(standard and standard.upper().startswith("ASME"))
    if is_asme and layer_thickness_mm is not None and layer_thickness_mm > 13.0:
        cap_11t = None
        if coupon_thickness_mm is not None and coupon_thickness_mm > 0:
            cap_11t = round(1.1 * float(coupon_thickness_mm), 2)
        cap_txt = f"1.1T = {cap_11t} mm" if cap_11t is not None else "1.1T (T: kalifiye kupon kalınlığı)"
        warnings.append(
            f"ASME QW-403.9 Kısıtı (İhlal Değil): Tek paso kalınlığı ({layer_thickness_mm} mm) > 13.0 mm (1/2 in.) olduğundan "
            f"nitelenen maksimum temel metal kalınlığı 2T yerine {cap_txt} ile sınırlandırılır (QW-451.1 Not 3)."
        )
        qw403_9 = {
            "single_pass_over_13mm": True,
            "qualified_max_base_metal_mm": cap_11t,
            "rule": "ASME QW-403.9 / QW-451.1 Not 3",
        }
    elif layer_thickness_mm is not None and layer_thickness_mm <= 13.0 and is_asme:
        qw403_9 = {"single_pass_over_13mm": False, "qualified_max_base_metal_mm": None, "rule": "ASME QW-403.9 / QW-451.1 Not 3"}

    # Katman kalınlığı sınır kontrolü (süreç tabanlı + proje)
    layer_limits = None
    if layer_thickness_mm is not None:
        proc_lt = (welding_process or "SMAW").upper()
        proc_target = LAYER_TARGET_BY_PROCESS.get(proc_lt, 2.2)
        proc_max = LAYER_MAX_BY_PROCESS.get(proc_lt, 3.5)
        eff_max = max_layer_thickness_mm if (max_layer_thickness_mm and max_layer_thickness_mm > 0) else proc_max
        layer_limits = {
            "process": proc_lt,
            "target_mm": proc_target,
            "process_max_mm": proc_max,
            "effective_max_mm": eff_max,
        }
        enforce_layer = bool(max_layer_thickness_mm and max_layer_thickness_mm > 0) or is_asme
        if enforce_layer and layer_thickness_mm > eff_max:
            warnings.append(
                f"Katman kalınlığı ({layer_thickness_mm} mm), {proc_lt} için etkin maksimumu "
                f"({eff_max} mm) aşıyor. Katman daha ince pasolara bölünmelidir (Split-Pass). "
                f"(Tarama değeri; proje WPS/şartnamesine göre teyit edilmelidir.)"
            )
        if min_layer_thickness_mm is not None and min_layer_thickness_mm > 0 and layer_thickness_mm < min_layer_thickness_mm:
            warnings.append(
                f"Katman kalınlığı ({layer_thickness_mm} mm), belirtilen minimumun "
                f"({min_layer_thickness_mm} mm) altındadır."
            )

    arc_e = calculate_arc_energy(voltage, amperage, travel_speed_mm_min)
    proc_key = welding_process.upper() if welding_process else "SMAW"
    k_val = PROCESS_EFFICIENCY.get(proc_key, 0.80)
    net_hi = round(k_val * arc_e, 3)

    hi_nom = round(arc_e, 2)
    hi_min = round(arc_e * 0.80, 2)
    hi_max = round(arc_e * 1.20, 2)

    return {
        "is_valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "qw403_9": qw403_9,
        "layer_limits": layer_limits,
        "heat_input_kj_mm": hi_nom,
        "min_heat_input_kj_mm": hi_min,
        "max_heat_input_kj_mm": hi_max,
        "heat_input_range": f"{hi_min:.2f} - {hi_max:.2f} kJ/mm",
        "arc_energy_kj_mm": arc_e,
        "net_heat_input_kj_mm": net_hi,
        "thermal_efficiency_k": k_val,
        "catalog_limits": matched_size,
        "api1104_essential_variable": True,
        "api1104_rule": "API 1104 22. Baskı Tablo 1 (5.4.2.8.c) & Tablo 20 (12.5.2.9.c): ±%20 Isı Girdisi Essential Variable'dır."
    }

def _build_layer_settings(req: SavePWPSRequest) -> Optional[str]:
    """Katman/çoklu-paso eşiklerini JSON olarak serileştirir (yoksa None)."""
    data = {
        k: v for k, v in {
            "bead_dia_factor": req.bead_dia_factor,
            "max_bead_width_mm": req.max_bead_width_mm,
            "min_bead_width_mm": req.min_bead_width_mm,
            "target_layer_thickness_mm": req.target_layer_thickness_mm,
            "max_layer_thickness_mm": req.max_layer_thickness_mm,
        }.items() if v is not None
    }
    return json.dumps(data) if data else None


@router.post("/save")
def save_pwps(req: SavePWPSRequest):
    conn = get_db_connection()
    cursor = conn.cursor()
    layer_settings_json = _build_layer_settings(req)
    try:
        cursor.execute("""
        INSERT INTO pwps_records (
            doc_number, standard, manufacturing_type, application_method, category,
            pipe_nps, pipe_od_mm, pipe_od_in, wall_thickness_mm, wall_thickness_in,
            base_metal_1, base_metal_2, joint_type, bevel_angle, root_face_mm, root_gap_mm,
            welding_process, position, progression, passes_data, author, project_id, status,
            layer_settings
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(doc_number) DO UPDATE SET
            standard=excluded.standard,
            manufacturing_type=excluded.manufacturing_type,
            application_method=excluded.application_method,
            category=excluded.category,
            pipe_nps=excluded.pipe_nps,
            pipe_od_mm=excluded.pipe_od_mm,
            pipe_od_in=excluded.pipe_od_in,
            wall_thickness_mm=excluded.wall_thickness_mm,
            wall_thickness_in=excluded.wall_thickness_in,
            base_metal_1=excluded.base_metal_1,
            base_metal_2=excluded.base_metal_2,
            joint_type=excluded.joint_type,
            bevel_angle=excluded.bevel_angle,
            root_face_mm=excluded.root_face_mm,
            root_gap_mm=excluded.root_gap_mm,
            welding_process=excluded.welding_process,
            position=excluded.position,
            progression=excluded.progression,
            passes_data=excluded.passes_data,
            author=excluded.author,
            project_id=COALESCE(excluded.project_id, pwps_records.project_id),
            layer_settings=excluded.layer_settings
        """, (
            req.doc_number, req.standard, req.manufacturing_type, req.application_method, req.category,
            req.pipe_nps, req.pipe_od_mm, req.pipe_od_in, req.wall_thickness_mm, req.wall_thickness_in,
            req.base_metal_1, req.base_metal_2, req.joint_type, req.bevel_angle, req.root_face_mm, req.root_gap_mm,
            req.welding_process, req.position, req.progression, json.dumps([p.model_dump() for p in req.passes]),
            req.author, req.project_id, (req.status or "DRAFT"), layer_settings_json
        ))
        conn.commit()
        return {"success": True, "message": f"{req.doc_number} başarıyla kaydedildi."}
    except (sqlite3.Error, ValueError, TypeError) as e:
        conn.rollback()
        raise_db_http_error(e, "pWPS kaydı")
    finally:
        conn.close()

@router.get("/list")
def list_pwps(project_id: Optional[int] = None, status: Optional[str] = None):
    conn = get_db_connection()
    cursor = conn.cursor()
    sql = """
        SELECT w.id, w.doc_number, w.standard, w.application_method, w.pipe_od_mm, w.wall_thickness_mm,
               w.base_metal_1, w.welding_process, w.created_at, w.status, w.project_id,
               p.project_code AS project_code, p.project_name AS project_name
        FROM pwps_records w
        LEFT JOIN projects p ON p.id = w.project_id
        WHERE 1=1
    """
    params: List[Any] = []
    if project_id is not None:
        sql += " AND w.project_id = ?"
        params.append(project_id)
    if status:
        sql += " AND w.status = ?"
        params.append(status.upper())
    sql += " ORDER BY w.id DESC"
    cursor.execute(sql, params)
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows

@router.get("/{pwps_id}")
def get_pwps(pwps_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT w.*, p.project_code AS project_code, p.project_name AS project_name
        FROM pwps_records w
        LEFT JOIN projects p ON p.id = w.project_id
        WHERE w.id = ?
        """,
        (pwps_id,),
    )
    row = cursor.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="pWPS kaydı bulunamadı.")
    d = dict(row)
    if d.get("passes_data"):
        try:
            d["passes"] = json.loads(d["passes_data"])
        except (json.JSONDecodeError, TypeError):
            d["passes"] = []
    if d.get("layer_settings"):
        try:
            d["layer_settings"] = json.loads(d["layer_settings"])
        except (json.JSONDecodeError, TypeError):
            d["layer_settings"] = {}
    else:
        d["layer_settings"] = {}
    return d
