"""
Audit Check: Single Pass vs Multi Pass Per Side
ASME QW-410.9 (teknik değişken) / API 1104 Sec. 5

Katman/paso (bead) modeliyle ilişkilendirme:
  - Tek/çok paso değişimi (per side)         -> hard essential (mevcut)
  - Katman başına yan yana bead sayısı artışı -> teknik değişken (advisory)
"""

from typing import List, Dict, Any
from ..base import AuditContext, CheckResult, AuditCheck, pass_check, fail_check, warning_check


def _beads_per_layer(passes) -> dict:
    """Her katman için en yüksek yan yana bead sayısını döndürür."""
    layers: dict = {}
    if not isinstance(passes, list):
        return layers
    for p in passes:
        if not isinstance(p, dict):
            try:
                layers[1] = max(layers.get(1, 1), int(getattr(p, "bead_count", 1) or 1))
            except (TypeError, ValueError):
                pass
            continue
        try:
            li = int(p.get("layer_index") or 1)
        except (TypeError, ValueError):
            li = 1
        try:
            bc = int(p.get("bead_count") or 1)
        except (TypeError, ValueError):
            bc = 1
        layers[li] = max(layers.get(li, 1), max(1, bc))
    return layers


def check_single_multi_pass(ctx: AuditContext) -> CheckResult:
    """Check single/multi pass per side compatibility and bead structure."""
    checks: List[AuditCheck] = []
    violations: List[str] = []
    qualified_ranges: Dict[str, Any] = {}

    rule = "ASME QW-410.9"
    api_note = ""
    if getattr(ctx, "is_api", False):
        rule = "API 1104 Sec. 5.4 / 5.2.15"
        api_note = (
            " API 1104'te paso/bead sırası ve yan yana paso düzeni 'kaynak tekniği' "
            "(Sec. 5.2.15) kapsamında değerlendirilir; zorunluluk prosese (özellikle GMAW/FCAW) "
            "ve şartnameye göre değişir."
        )
    pqr_passes = ctx.pqr_get("passes") or []
    wps_passes = ctx.wps_get("passes") or []

    pqr_is_list = isinstance(pqr_passes, list)
    wps_is_list = isinstance(wps_passes, list)

    if pqr_is_list and wps_is_list and len(pqr_passes) > 0 and len(wps_passes) > 0:
        pqr_is_single = len(pqr_passes) == 1
        wps_is_single = len(wps_passes) == 1
        if pqr_is_single != wps_is_single:
            act = "Çoklu pasodan tek pasoya geçiş" if wps_is_single else "Tek pasodan çoklu pasoya geçiş"
            msg = (
                f"{rule}: ({act}) Essential Variable ihlalidir! "
                f"Yeniden kalifikasyon gerekir." + api_note
            )
            violations.append(msg)
            checks.append(fail_check(
                "Tek/Çok Paso Değişimi (QW-410.9)",
                rule,
                msg
            ))
        else:
            checks.append(pass_check(
                "Tek/Çok Paso Değişimi (QW-410.9)",
                rule,
                f"Paso yapısı uyumlu ({'Tek Paso' if wps_is_single else 'Çoklu Paso'})."
            ))

    # --- Katman / yan yana bead (bead_count) yapısı ---
    pqr_layers = _beads_per_layer(pqr_passes)
    wps_layers = _beads_per_layer(wps_passes)
    if pqr_layers or wps_layers:
        pqr_max = max(pqr_layers.values()) if pqr_layers else 1
        wps_max = max(wps_layers.values()) if wps_layers else 1
        if wps_max > pqr_max:
            msg = (
                f"{rule} (Teknik): WPS'te katman başına en fazla {wps_max} yan yana paso (bead) "
                f"tanımlı iken PQR kalifikasyonu en fazla {pqr_max} bead kapsıyor. Yan yana bead "
                f"sayısındaki artış teknik değişkendir; PQR kapsamı/sertlik doğrulanmalıdır." + api_note
            )
            checks.append(warning_check("Katman Başına Bead Sayısı (QW-410.9)", rule, msg))
        else:
            checks.append(pass_check(
                "Katman Başına Bead Sayısı (QW-410.9)",
                rule,
                f"Yan yana bead sayısı kalifiye kapsamında (WPS max {wps_max}, PQR max {pqr_max})."
            ))
        checks.append(pass_check(
            "Katman / Paso Yapısı",
            rule,
            f"WPS: {len(wps_layers)} katman, en fazla {wps_max} bead/katman; "
            f"PQR: {len(pqr_layers)} katman, en fazla {pqr_max} bead/katman."
        ))

    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}
