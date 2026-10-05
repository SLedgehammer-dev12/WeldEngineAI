"""
NDT Router - Kabul Kriterleri (API 1104 Kısım 9 / ASME VIII Div.1 App.12)
"""

from fastapi import APIRouter
from pydantic import BaseModel
from backend.validation import SizeLimitedModel
from typing import List, Optional, Dict, Any
from backend.engines.ndt_engine import evaluate_ndt, evaluate_ndt_batch

router = APIRouter(prefix="/api/ndt", tags=["NDT"])


class NdtDefect(BaseModel):
    defect_type: str
    length_mm: Optional[float] = 0.0
    depth_mm: Optional[float] = 0.0


class NdtRequest(SizeLimitedModel):
    method: Optional[str] = "RT"
    standard: Optional[str] = "API 1104"
    thickness_mm: Optional[float] = 8.18
    defect_type: Optional[str] = None
    length_mm: Optional[float] = 0.0
    depth_mm: Optional[float] = 0.0
    defects: Optional[List[NdtDefect]] = None


@router.post("/evaluate")
def ndt_evaluate(req: NdtRequest):
    """Tek kusur veya kusur listesini standart kabul kriterine göre değerlendirir."""
    if req.defects:
        _defs = [d.model_dump() if hasattr(d, "model_dump") else d.dict() for d in req.defects]
        return evaluate_ndt_batch(
            _defs,
            thickness_mm=req.thickness_mm or 8.18,
            method=req.method or "RT",
            standard=req.standard or "API 1104",
        )
    return evaluate_ndt(
        defect_type=req.defect_type or "",
        length_mm=req.length_mm or 0.0,
        depth_mm=req.depth_mm or 0.0,
        thickness_mm=req.thickness_mm or 8.18,
        method=req.method or "RT",
        standard=req.standard or "API 1104",
    )
