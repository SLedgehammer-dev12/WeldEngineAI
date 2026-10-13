"""
Audit Check: Hot-Tap Repair Weld Sequence & Layer/Bead Structure
API 1104 Annex B (Fig B.8) / Sec. 5.2.15

Hot-tap (branşman/manşon üzerine) imalatlarında paso/katman yapısı denetlenir:
  - Kök / dolgu / kapak katmanlarının eksiksiz tanımlı olması
  - Paso sırası: kök ilk, kapak son (Fig B.8)
  - Yan yana bead (split-pass) planı varsa raporlanması

Yalnızca manufacturing_type == hot_tap olduğunda çalışır; aksi halde boş döner.
"""

from typing import List, Dict, Any
from ..base import AuditContext, CheckResult, AuditCheck, pass_check, warning_check, skipped_check

_HOT_TAP_VALUES = {"hot_tap", "hot_tap_repair", "hot tap"}


def _is_hot_tap(ctx: AuditContext) -> bool:
    for val in (ctx.wps_get("manufacturing_type"), ctx.pqr_get("manufacturing_type")):
        if val is not None and str(val).strip().lower() in _HOT_TAP_VALUES:
            return True
    return False


def _pass_list(ctx: AuditContext):
    for src in (ctx.wps_get("passes"), ctx.pqr_get("passes")):
        if isinstance(src, list) and src:
            return [p for p in src if isinstance(p, dict)]
    return []


def _bead_count(p) -> int:
    try:
        return max(1, int(p.get("bead_count") or 1))
    except (TypeError, ValueError):
        return 1


def check_hot_tap_sequence(ctx: AuditContext) -> CheckResult:
    """Hot-tap paso/katman dizilimini API 1104 Annex B (Fig B.8) ile karşılaştırır."""
    checks: List[AuditCheck] = []
    violations: List[str] = []
    qualified_ranges: Dict[str, Any] = {}

    if not _is_hot_tap(ctx):
        return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}

    rule = "API 1104 Annex B (Fig B.8) / Sec. 5.2.15"
    passes = _pass_list(ctx)
    if not passes:
        checks.append(skipped_check(
            "Hot-Tap Paso/Katman Yapısı",
            rule,
            "Paso listesi verilmediği için hot-tap sıra/katman denetimi atlandı (NOT CHECKED).",
        ))
        return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}

    types = [str(p.get("pass_type") or "").lower() for p in passes]
    has_root = "root" in types
    has_fill = "fill" in types or "hot_pass" in types
    has_cap = "cap" in types
    first_type = types[0]
    last_type = types[-1]
    layers = set()
    for p in passes:
        try:
            layers.add(int(p.get("layer_index") or 1))
        except (TypeError, ValueError):
            layers.add(1)

    if has_root and has_fill and has_cap:
        checks.append(pass_check(
            "Hot-Tap Katman Bütünlüğü",
            rule,
            f"Kök–dolgu–kapak katmanları tanımlı ({len(layers)} katman).",
        ))
    else:
        checks.append(warning_check(
            "Hot-Tap Katman Bütünlüğü",
            rule,
            f"Kök/dolgu/kapak katmanlarından biri eksik "
            f"(kök={has_root}, dolgu={has_fill}, kapak={has_cap}). "
            "Fig B.8 sırasına göre tam katman dizilimi doğrulanmalıdır.",
        ))

    order_ok = (not has_root or first_type == "root") and (not has_cap or last_type == "cap")
    if order_ok:
        checks.append(pass_check(
            "Hot-Tap Paso Sırası",
            rule,
            "Paso sırası kök→dolgu→kapak ile uyumlu.",
        ))
    else:
        checks.append(warning_check(
            "Hot-Tap Paso Sırası",
            rule,
            f"Paso sırası Fig B.8 ile uyumsuz olabilir (ilk='{first_type}', son='{last_type}'). "
            "Kök ilk, kapak son olmalıdır.",
        ))

    multi_bead = [p for p in passes if _bead_count(p) > 1]
    if multi_bead:
        max_bead = max(_bead_count(p) for p in multi_bead)
        checks.append(warning_check(
            "Hot-Tap Split-Pass",
            rule,
            f"{len(multi_bead)} paso yan yana bead ile planlanmış (en fazla {max_bead} bead/katman). "
            "Fig B.8 sırası ve her bead için ısı girdisi doğrulanmalıdır.",
        ))

    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}
