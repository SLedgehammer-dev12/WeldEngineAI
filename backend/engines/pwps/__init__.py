"""
pWPS Domain Engine Package
Intelligent pass generation, consumable selection, and joint geometry modeling.
"""

from backend.engines.pwps.schemas import (
    PassParam,
    GeneratePassesRequest,
    RecalculatePassRequest,
    SavePWPSRequest,
    ThermalRecommendationRequest
)
from backend.engines.pwps.consumables import (
    get_filler_by_classification,
    find_strategy_by_id_or_alias,
    is_strategy_compatible,
    resolve_consumable_strategy,
    resolve_electrode_for_pass,
    build_pass_param
)
from backend.engines.pwps.geometry import (
    LAYER_TARGET_BY_PROCESS,
    LAYER_MAX_BY_PROCESS,
    _layer_target_mm,
    _groove_width_at_height,
    _max_bead_width_mm,
    compute_pass_layer_thicknesses,
    _resolve_pass_types_and_thicknesses
)
from backend.engines.pwps.models import (
    _apply_hot_tap_split_model,
    _apply_split_pass_model,
    _apply_repair_weld_model,
    _pass_display_name,
    _append_construction_notices,
    _expand_beads,
    _forecast_pqr_specimens,
    _evaluate_inservice_burn_through
)
from backend.engines.pwps.generator import (
    generate_pwps_passes_logic
)

__all__ = [
    "PassParam",
    "GeneratePassesRequest",
    "RecalculatePassRequest",
    "SavePWPSRequest",
    "ThermalRecommendationRequest",
    "get_filler_by_classification",
    "find_strategy_by_id_or_alias",
    "is_strategy_compatible",
    "resolve_consumable_strategy",
    "resolve_electrode_for_pass",
    "build_pass_param",
    "LAYER_TARGET_BY_PROCESS",
    "LAYER_MAX_BY_PROCESS",
    "_layer_target_mm",
    "_groove_width_at_height",
    "_max_bead_width_mm",
    "compute_pass_layer_thicknesses",
    "_resolve_pass_types_and_thicknesses",
    "_apply_hot_tap_split_model",
    "_apply_split_pass_model",
    "_apply_repair_weld_model",
    "_pass_display_name",
    "_append_construction_notices",
    "_expand_beads",
    "_forecast_pqr_specimens",
    "_evaluate_inservice_burn_through",
    "generate_pwps_passes_logic"
]
