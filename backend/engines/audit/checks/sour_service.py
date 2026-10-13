"""
Audit Check: Sour Service (NACE MR0175/ISO 15156 & MR0103)
"""

from typing import List, Dict, Any
from ..base import AuditContext, CheckResult, AuditCheck, pass_check, fail_check, warning_check
from backend.database.seed_data import get_filler_safety_meta


def check_sour_service(ctx: AuditContext) -> CheckResult:
    """Check sour service (NACE) requirements."""
    checks: List[AuditCheck] = []
    violations: List[str] = []
    qualified_ranges: Dict[str, Any] = {}
    
    _service = str(ctx.wps_get("service_condition") or ctx.pqr_get("service_condition") or "").lower()
    is_sour = any(k in _service for k in ["sour", "nace", "eksi", "h2s", "mr0175", "mr0103"])
    
    if not is_sour:
        return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}
    
    _filler_cls = (
        ctx.wps_get("filler_metal_class")
        or ctx.pqr_get("filler_metal_class")
        or ctx.wps_get("filler_metal")
        or ctx.pqr_get("filler_metal") or ""
    )
    _meta = get_filler_safety_meta(_filler_cls)
    _ni = _meta.get("nickel_pct")
    _aust = bool(_meta.get("austenitic"))
    
    # Nikel sınırı: karbon / az alaşımlı çelik kaynak metalinde <= %1.0 (SSC önleme)
    if _ni is not None and (not _aust) and float(_ni) > 1.0:
        msg = (
            f"NACE MR0175 / ISO 15156 (A.2.1.4) / MR0103: Ekşi serviste "
            f"karbon/az alaşımlı çelik kaynak metalinde Nikel oranı ({_ni}%) "
            f"%1.0 sınırını aşmaktadır. SSC (Sülfür Gerilimli Korozyon Çatlaması) "
            f"riski nedeniyle FAIL."
        )
        violations.append(msg)
        checks.append(fail_check(
            "NACE Nikel Sınırı (Ni <= %1.0)",
            "NACE MR0175 A.2.1.4 / MR0103",
            msg
        ))
    else:
        details = (
            f"Ostenitik paslanmaz ({_filler_cls}): Ni yüksek ancak MR0175 kapsamında "
            f"sertlik sınırıyla değerlendirilir."
            if _aust else
            f"Nikel oranı ({_ni if _ni is not None else 'tanımsız'}%) <= %1.0 veya uygulanamaz."
        )
        checks.append(pass_check(
            "NACE Nikel Sınırı (Ni <= %1.0)",
            "NACE MR0175 A.2.1.4 / MR0103",
            details
        ))
    
    # Difüze hidrojen sınıfı: H4/H4R (<=4 ml/100g) tercih/zorunlu
    _hd = (
        ctx.wps_get("hydrogen_designation") or ctx.pqr_get("hydrogen_designation")
        or _meta.get("hydrogen_designation")
    )
    _model = str(ctx.wps_get("selected_model") or "").upper()
    if "H4" in _model:
        _hd = "H4"
    
    if _hd in ("H4", "H4R"):
        checks.append(pass_check(
            "NACE Difüze Hidrojen (H4/H4R)",
            "NACE MR0175 / ISO 15156",
            f"Difüze hidrojen sınıfı {_hd} (<= 4 ml/100 g) ekşi servis için uygundur."
        ))
    else:
        msg = (
            f"NACE MR0175 / ISO 15156 & MR0103: Ekşi serviste ultra düşük hidrojenli "
            f"elektrot (H4/H4R, <= 4 ml/100 g) zorunludur. Seçilen sarf malzemesi "
            f"hidrojen sınıfı: {_hd or 'tanımsız'}."
        )
        violations.append(msg)
        checks.append(fail_check(
            "NACE Difüze Hidrojen (H4/H4R)",
            "NACE MR0175 / ISO 15156",
            msg
        ))
    
    # Sertlik: <= 250 HV10 (sour service)
    checks.append(warning_check(
        "NACE Sertlik Sınırı (<= 250 HV10)",
        "NACE MR0175 / ISO 15156",
        "Ekşi serviste kaynak metali ve HAZ maks. sertliği 250 HV10 (rafineri MR0103'te "
        "200-248 HV) ile sınırlandırılmalıdır; PQR sertlik taraması ile teyit edilmelidir."
    ))
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}