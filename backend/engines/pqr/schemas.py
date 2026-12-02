"""
PQR Domain Schemas - Pydantic request models for specimen planning, test evaluation, and registration.
"""

from typing import Optional, Dict, Any
from backend.validation import SizeLimitedModel
from backend.routes.pwps import SavePWPSRequest


class SpecimenPlanRequest(SizeLimitedModel):
    standard: str = "API 1104"
    manufacturing_type: str = "Girth Weld"
    application_method: str = "manual"
    standard_route: str = "section_5"
    category: str = "Category I"
    pipe_od_mm: float = 219.1
    wall_thickness_mm: float = 8.18
    base_metal_1: str = "X52"
    rt_ut_substitution: bool = False
    side_bend_substitution: Optional[bool] = False
    product_form: Optional[str] = "pipe"
    hot_tap_fitting: Optional[str] = "split_tee"
    hot_tap_view: Optional[str] = None
    fitting_thickness_mm: Optional[float] = 9.5
    welding_process: Optional[str] = "SMAW"
    repair_type: Optional[str] = "full_thickness"
    position: Optional[str] = "5G"
    joint_type: Optional[str] = "Single-V"


class SavePQRRequest(SizeLimitedModel):
    pqr_number: str
    pwps_id: Optional[int] = None
    project_id: Optional[int] = None
    standard: str
    manufacturing_type: str
    hot_tap_fitting: Optional[str] = "split_tee"
    hot_tap_view: Optional[str] = "fillet"
    fitting_thickness_mm: Optional[float] = 9.5
    application_method: str
    standard_route: Optional[str] = "section_5"
    category: str
    pipe_od_mm: float
    wall_thickness_mm: float
    base_metal_1: str
    base_metal_2: Optional[str] = None
    welding_process: str
    position: str
    progression: str
    filler_metal_class: str
    filler_group: Optional[int] = 3
    heat_input_min: Optional[float] = 0.9
    heat_input_max: Optional[float] = 1.3
    max_interpass_c: Optional[float] = 180.0
    min_preheat_c: Optional[float] = 20.0
    pwht_applied: bool = False
    pwht_notes: Optional[str] = None
    backgouged_root: bool = False
    backing_used: bool = False
    joint_type: Optional[str] = "Single-V"
    test_results: Dict[str, Any]
    certified_by: Optional[str] = "IWE Kaynak Mühendisi"
    certified_date: Optional[str] = "2026-09-13"


class RegisterPQRRequest(SizeLimitedModel):
    """pWPS + PQR atomic registration request."""
    project_id: Optional[int] = None
    pwps: SavePWPSRequest
    pqr: SavePQRRequest
    override_reason: Optional[str] = None


class EvaluateTestRequest(SizeLimitedModel):
    test_type: str
    measured_val: Optional[float] = None
    value: Optional[float] = None
    flaw_size_mm: Optional[float] = None
    base_metal: Optional[str] = "X52"
    break_location: Optional[str] = "weld"
    specimen_thickness_mm: Optional[float] = None
    smys_min: Optional[float] = None
    standard: Optional[str] = "API 1104"
