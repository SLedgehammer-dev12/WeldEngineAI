"""
pWPS Data Schemas - Domain request and response models
"""

from typing import List, Optional, Dict, Any, Tuple
from pydantic import BaseModel, Field
from backend.validation import SizeLimitedModel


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
    product_form: str = "pipe"  # "pipe" or "plate"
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
    manufacturing_type: Optional[str] = "mainline"  # "mainline" or "hot_tap"
    hot_tap_fitting: Optional[str] = "split_tee"  # "split_tee", "reinforcement_pad", "saddle", "full_encirclement_sleeve", "reinforcing_sleeve"
    fitting_thickness_mm: Optional[float] = 9.5
    branch_thickness_mm: Optional[float] = None  # bransman duvari B (branch groove)
    branch_diameter_mm: Optional[float] = None  # bransman dis capi OD (3D oranti)
    sleeve_required_thickness_mm: Optional[float] = None  # kovan hesap cidarı
    standoff_mm: Optional[float] = 2.0  # set-on montaj mesafesi
    hot_tap_view: Optional[str] = "fillet"  # "fillet" / "longitudinal" / "branch" / "sb_fillet"
    # API 1104 Section 10 - Repair of Weld Defects
    repair_type: Optional[str] = "full_thickness"
    repair_beads: Optional[str] = "multiple"
    excavation_location: Optional[str] = "centerline"
    repair_area_length_mm: Optional[float] = None
    repair_of_repair: Optional[bool] = False
    base_weld_method: Optional[str] = None
    temper_bead_applied: Optional[bool] = False
    position: Optional[str] = "5G"
    progression: Optional[str] = "vertical_down"
    pass_progressions: Optional[Dict[str, str]] = None
    pass_brands: Optional[Dict[str, str]] = None
    pass_fillers: Optional[Dict[str, str]] = None
    pass_diameters: Optional[Dict[str, float]] = None
    consumable_strategy: Optional[str] = "auto"
    sector: Optional[str] = None
    service_condition: Optional[str] = None
    used_pipe: Optional[bool] = False
    sour_service: Optional[bool] = None
    # Annex B canlı hat parametreleri
    flow_rate_m3s: Optional[float] = None
    pressure_bar: Optional[float] = None
    fluid_type: Optional[str] = "gas"
    enable_temper_bead: Optional[bool] = None
    selected_brand: Optional[str] = "Lincoln Electric"
    custom_fillers: Optional[Dict[str, str]] = None
    target_pass_count: Optional[int] = None
    bead_dia_factor: Optional[float] = None
    max_bead_width_mm: Optional[float] = None
    min_bead_width_mm: Optional[float] = None
    target_layer_thickness_mm: Optional[float] = None
    max_layer_thickness_mm: Optional[float] = None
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
    pass_type: str = "fill"  # root, hot, fill, cap
    base_metal: str = "X52"
    welding_process: str = "SMAW"
    progression: str = "vertical_down"  # vertical_down or vertical_up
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
    hot_tap_view: Optional[str] = "fillet"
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
    # EN 1011-2 Ek C.3.3 geçerlilik koşulları (opsiyonel; verilirse denetlenir)
    weld_chemistry: Optional[Dict[str, float]] = None
    weld_length_mm: Optional[float] = None
    is_multi_pass: Optional[bool] = None
    postheat_applied: Optional[bool] = None
