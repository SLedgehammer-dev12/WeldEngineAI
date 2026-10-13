"""
Materials and Standards Router
"""

from fastapi import APIRouter, Query
from typing import Optional, Dict, Any
from pydantic import BaseModel
from backend.validation import SizeLimitedModel
from backend.database.db import get_materials_catalog, get_strategies_filtered
from backend.engines.asme_engine import check_asme_ucs66_impact_requirement
from backend.engines.consumable_engine import build_api1104_heat_input_table, validate_filler_database
from backend.engines.thermal_engine import get_en1011_2_preheat, calculate_t8_5

router = APIRouter(prefix="/api/materials", tags=["Materials"])

@router.get("/catalog")
def get_catalog():
    return get_materials_catalog()

@router.get("/heat-input-table")
def get_heat_input_table():
    """
    API 1104 uyumlu Isı Girdisi (Heat Input) tablosu.
    Database'deki tüm elektrot/tellerin amperaj, voltaj, çap ve ısı girdisi aralığı.
    Isı girdisi API 1104 Table 1 / §5.4.2.8 uyarınca ESSENTIAL VARIABLE'dır (±%20).
    """
    return build_api1104_heat_input_table()

@router.get("/consumables-audit")
def get_consumables_audit():
    """Database'deki tüm tel/elektrotların amperaj-voltaj-çap denetimi."""
    issues = validate_filler_database()
    return {"issue_count": len(issues), "issues": issues, "is_consistent": len(issues) == 0}


class En1011Request(SizeLimitedModel):
    chemistry: Dict[str, float]
    thickness_mm: float
    hydrogen_class: Optional[str] = "H10"
    ambient_c: Optional[float] = 20.0
    d2_mm: Optional[float] = 0.0
    d3_mm: Optional[float] = 0.0
    heat_input_kj_mm: Optional[float] = None  # NET ısı girdisi (Q = k·E)


@router.post("/en1011-preheat")
def en1011_preheat(req: En1011Request):
    """
    EN 1011-2 Ek C.8 (Method B) kapalı-form ön ısıtma:
    Tp = 697·CET + 160·tanh(d/35) + 62·HD^0.35 + (53·CET−32)·Q − 328.
    Q net ısı girdisidir; verilmezse `recommended_preheat_c` null döner
    (`heat_input_required: true`).
    """
    return get_en1011_2_preheat(
        chemistry=req.chemistry, thickness_mm=req.thickness_mm,
        hydrogen_class=req.hydrogen_class or "H10", ambient_c=req.ambient_c or 20.0,
        d2=req.d2_mm or 0.0, d3=req.d3_mm or 0.0,
        heat_input_kj_mm=req.heat_input_kj_mm,
    )


@router.get("/t8-5")
def t8_5(heat_input_kj_mm: float, thickness_mm: float, preheat_c: float = 20.0, mode: str = "auto"):
    """EN 1011-2 / Rykalin t8/5 soğuma süresi (2D/3D)."""
    return calculate_t8_5(heat_input_kj_mm, thickness_mm, preheat_c, mode)

@router.get("/strategies")
def get_strategies(standard: Optional[str] = Query(default=None), process: Optional[str] = Query(default=None)):
    return get_strategies_filtered(standard=standard, process=process)

@router.get("/asme-ucs66-check")
def check_ucs66(
    spec: str,
    thickness_mm: float,
    mdmt_celsius: float,
    coincident_ratio: float = Query(default=1.0, ge=0.2, le=1.0, description="Gerilme oranı R (ASME Şekil UCS-66.1)"),
    pwht_applied: bool = Query(default=False, description="ASME UCS-68(c) zorunlu olmayan PWHT uygulandı mı?")
):
    # engineering_disclaimer + screening_method dahil doner (UI'da zorunlu gosterim).
    return check_asme_ucs66_impact_requirement(
        material_spec=spec,
        thickness_mm=thickness_mm,
        mdmt_celsius=mdmt_celsius,
        coincident_ratio=coincident_ratio,
        pwht_applied=pwht_applied
    )

