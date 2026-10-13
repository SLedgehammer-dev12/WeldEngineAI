"""
pWPS Geometry Engine - Joint groove width, layer targets, and pass type sequences.
"""

import math
from typing import List, Optional, Dict, Any, Tuple
from backend.engines.pwps.schemas import GeneratePassesRequest


LAYER_TARGET_BY_PROCESS = {"SMAW": 2.2, "GTAW": 2.0, "GMAW": 2.5, "FCAW": 2.5, "SAW": 3.5}
LAYER_MAX_BY_PROCESS = {"SMAW": 3.5, "GTAW": 3.0, "GMAW": 4.0, "FCAW": 4.5, "SAW": 5.0}

MAX_BEAD_DIA_FACTOR = 3.0   # weave <= 3× elektrot çapı
MAX_BEAD_WIDTH_MM = 16.0    # mutlak üst sınır
MIN_BEAD_WIDTH_MM = 6.0     # taban


def _layer_target_mm(req: GeneratePassesRequest) -> float:
    """Katman başına hedef doldurma kalınlığı (süreç/pozisyon) — tarama değeri."""
    proc = (req.welding_process or "SMAW").upper()
    target = req.target_layer_thickness_mm or LAYER_TARGET_BY_PROCESS.get(proc, 2.2)
    cap = req.max_layer_thickness_mm or LAYER_MAX_BY_PROCESS.get(proc, 3.5)
    pos = (req.position or "").upper()
    if any(k in pos for k in ("3G", "4G", "5G", "6G", "6GR")):
        target = float(target) * 0.9
    return round(max(1.0, min(float(target), float(cap))), 2)


def _max_bead_width_mm(
    diameter_mm: Any,
    factor: Optional[float] = None,
    cap_mm: Optional[float] = None,
    floor_mm: Optional[float] = None,
) -> float:
    """Maks. tek paso (weave) genişliği — tarama değeri."""
    try:
        dia = float(diameter_mm)
    except (TypeError, ValueError):
        dia = 3.2
    f = MAX_BEAD_DIA_FACTOR if factor is None else max(1.0, float(factor))
    cap = MAX_BEAD_WIDTH_MM if cap_mm is None else max(1.0, float(cap_mm))
    floor = MIN_BEAD_WIDTH_MM if floor_mm is None else max(0.5, float(floor_mm))
    return max(floor, min(cap, f * dia))


def _groove_width_at_height(height_mm: float, joint_type: str, bevel_half_deg: float, root_gap_mm: float) -> float:
    """Ağız genişliği W(y) — ağız tipine duyarlı."""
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
        return gap + 2.0 * min(y, 1.5)

    one_sided = ("single-bevel" in jt) or ("tek yarık" in jt) or ("tek yarik" in jt) or (
        "bevel" in jt and "double" not in jt and "compound" not in jt
    )
    factor = 1.0 if one_sided else 2.0
    return factor * y * slope + gap


def compute_pass_layer_thicknesses(wall_thickness_mm: float, pass_types: List[str]) -> List[float]:
    t = float(wall_thickness_mm)
    n = len(pass_types)
    if n <= 0:
        return []
    if n == 1:
        return [round(t, 2)]
    if n == 2:
        return [round(t * 0.45, 2), round(t * 0.55, 2)]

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

    thicknesses: List[float] = []
    for pt in pass_types:
        if pt == "root":
            thicknesses.append(root_t)
        elif pt == "hot":
            thicknesses.append(hot_t)
        elif pt == "cap":
            thicknesses.append(cap_t)
        else:
            thicknesses.append(fill_t)

    diff = round(t - sum(thicknesses), 2)
    if abs(diff) > 0.001 and len(thicknesses) > 0:
        idx_to_adjust = -2 if num_fills > 0 else -1
        thicknesses[idx_to_adjust] = round(thicknesses[idx_to_adjust] + diff, 2)

    return thicknesses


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
) -> Tuple[List[str], List[float]]:
    """Determine the pass-type sequence and per-layer thicknesses for the geometry."""
    lt = _layer_target_mm(req)
    pass_types: List[str] = []
    thicknesses: List[float] = []

    if is_hot_tap:
        if hot_tap_view == "fillet":
            if hot_tap_fitting == "reinforcing_sleeve":
                pass_types = []
                thicknesses = []
            else:
                if req.enable_temper_bead is False:
                    want_temper = False
                elif req.enable_temper_bead is True:
                    want_temper = True
                else:
                    want_temper = bool(strategy.get("has_temper_bead")) or strategy.get("id") == "api_annex_b_temper_bead"
                base_count = 3 if want_temper else 2

                gap_mm = 1.6
                if hot_tap_fitting == "saddle":
                    fillet_leg = round(min(tf, th), 2)
                else:
                    leg_min = 1.0 * th + gap_mm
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
            t_groove = t_branch_groove
            if hot_tap_view == "sb_fillet":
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
        else:  # hot_tap_view == "longitudinal"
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
                t_branch = min(tf, 9.5)
                if req.target_pass_count is not None and req.target_pass_count > 0:
                    req_count = max(2, min(8, req.target_pass_count))
                    if req_count == 2:
                        pass_types = ["root", "cap"]
                    else:
                        pass_types = ["root"] + (["fill"] * (req_count - 2)) + ["cap"]
                else:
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
