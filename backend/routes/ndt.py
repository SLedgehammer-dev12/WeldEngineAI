"""
NDT Router - Kabul Kriterleri (API 1104 Kısım 9 / ASME VIII Div.1 App.12)
"""

from fastapi import APIRouter
from pydantic import BaseModel
from backend.validation import SizeLimitedModel
from typing import List, Optional
from backend.engines.ndt_engine import evaluate_ndt, evaluate_ndt_batch

router = APIRouter(prefix="/api/ndt", tags=["NDT"])


class NdtDefect(BaseModel):
    defect_type: str
    length_mm: Optional[float] = 0.0
    depth_mm: Optional[float] = 0.0
    weld_length_mm: Optional[float] = None


class NdtRequest(SizeLimitedModel):
    method: Optional[str] = "RT"
    standard: Optional[str] = "API 1104"
    thickness_mm: Optional[float] = 8.18
    nominal_wall_thickness_mm: Optional[float] = None
    weld_length_mm: Optional[float] = None
    defect_type: Optional[str] = None
    length_mm: Optional[float] = 0.0
    depth_mm: Optional[float] = 0.0
    defects: Optional[List[NdtDefect]] = None


@router.post("/evaluate")
def ndt_evaluate(req: NdtRequest):
    """Tek kusur veya kusur listesini standart kabul kriterine göre değerlendirir."""
    effective_t = req.nominal_wall_thickness_mm if req.nominal_wall_thickness_mm is not None else (req.thickness_mm or 8.18)
    if req.defects:
        _defs = [d.model_dump() if hasattr(d, "model_dump") else d.dict() for d in req.defects]
        return evaluate_ndt_batch(
            _defs,
            thickness_mm=effective_t,
            method=req.method or "RT",
            standard=req.standard or "API 1104",
            weld_length_mm=req.weld_length_mm,
        )
    return evaluate_ndt(
        defect_type=req.defect_type or "",
        length_mm=req.length_mm or 0.0,
        depth_mm=req.depth_mm or 0.0,
        thickness_mm=effective_t,
        method=req.method or "RT",
        standard=req.standard or "API 1104",
        weld_length_mm=req.weld_length_mm,
    )
