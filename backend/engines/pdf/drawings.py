"""
ReportLab 2D Parametric Drawings - Weld joints, specimen quadrant clock dials, plate/hot-tap/repair specimen layouts.
"""

import math
from typing import Dict, Any, Tuple
from reportlab.lib import colors
from reportlab.graphics.shapes import (
    Drawing, Rect, Polygon, Line, String, Circle, PolyLine
)
from backend.engines.pdf.base import FONT_REGULAR, FONT_BOLD, _safe_color


def _create_groove_2d(pwps_data: Dict[str, Any]) -> Drawing:
    """
    Constructs a parametric, professional 2D vector technical drawing of the groove (butt) joint
    and stacked numbered weld passes for inclusion in official WPS / pWPS reports.
    """
    d = Drawing(535, 120)
    # Background Box
    d.add(Rect(0, 0, 535, 120, fillColor=colors.HexColor('#f8fafc'), strokeColor=colors.HexColor('#cbd5e1'), rx=4, ry=4, strokeWidth=0.75))
    
    # Title & Subtitle
    t_val = float(pwps_data.get("wall_thickness_mm", 8.18))
    bevel_ang = float(pwps_data.get("bevel_angle", 30.0))
    gap_val = float(pwps_data.get("root_gap_mm", 1.6))
    face_val = float(pwps_data.get("root_face_mm", 1.6))
    j_type = pwps_data.get("joint_type", "Single-V (Tek V-Ağız)")
    
    d.add(String(10, 107, "ŞEKİL: 2D PARAMETRİK KAYNAK AĞZI VE PASO KATMAN DİZİLİMİ", fontSize=8, fontName=FONT_BOLD, fillColor=colors.HexColor('#0f172a')))
    d.add(String(310, 107, f"{j_type} | t = {t_val} mm | {round(bevel_ang*2, 1)}° Toplam Ağız Açısı", fontSize=7.5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#475569')))

    Xc = 267.0
    Yb = 20.0
    H = 68.0
    Yt = Yb + H
    
    jt_low = str(j_type or "").lower()
    is_square = any(k in jt_low for k in ("square", "kare", "i-groove", "i groove", "flat butt"))
    is_single_bevel = ("single-bevel" in jt_low or "tek yarık" in jt_low or "tek yarik" in jt_low or ("bevel" in jt_low and "double" not in jt_low))

    # Scaled parameters
    Hrf = 0 if is_square else max(10, min(22, int(H * (face_val / max(t_val, 1.0)))))
    Wgap = 14
    gh = Wgap / 2.0
    Wbev = 0 if is_square else min(42, max(22, int((H - Hrf) * math.tan(math.radians(bevel_ang)))))
    Wbev_l = 0 if is_single_bevel else Wbev
    Wbev_r = Wbev

    # Base Metal Left Plate
    left_pts = [
        Xc - 180, Yb,
        Xc - gh, Yb,
        Xc - gh, Yb + Hrf,
        Xc - gh - Wbev_l, Yt,
        Xc - 180, Yt
    ]
    d.add(Polygon(left_pts, fillColor=colors.HexColor('#94a3b8'), strokeColor=colors.HexColor('#334155'), strokeWidth=1))

    # Base Metal Right Plate
    right_pts = [
        Xc + 180, Yb,
        Xc + gh, Yb,
        Xc + gh, Yb + Hrf,
        Xc + gh + Wbev_r, Yt,
        Xc + 180, Yt
    ]
    d.add(Polygon(right_pts, fillColor=colors.HexColor('#94a3b8'), strokeColor=colors.HexColor('#334155'), strokeWidth=1))

    # Metal hatchings/texture lines
    d.add(String(Xc - 140, Yb + 28, "ANA METAL (Base Metal)", fontSize=8, fontName=FONT_BOLD, fillColor=colors.HexColor('#1e293b')))
    d.add(String(Xc + 65, Yb + 28, "ANA METAL (Base Metal)", fontSize=8, fontName=FONT_BOLD, fillColor=colors.HexColor('#1e293b')))

    # Backing strip for hot_tap longitudinal or if requested
    mfg_type = pwps_data.get("manufacturing_type", "")
    if "hot_tap" in mfg_type or "Annex B" in pwps_data.get("category", "") or "Boyuna" in pwps_data.get("pass_name", ""):
        d.add(Rect(Xc - gh - 8, Yb - 6, Wgap + 16, 6, fillColor=colors.HexColor('#64748b'), strokeColor=colors.HexColor('#334155'), strokeWidth=0.8))
        d.add(String(Xc + gh + 14, Yb - 5, "Çelik Altlık Laması (Backing Strip)", fontSize=6, fontName=FONT_REGULAR, fillColor=colors.HexColor('#475569')))

    # Stacked Passes in Groove (grouped by layer_index so split-pass beads render side-by-side)
    raw_passes = pwps_data.get("passes", []) or []
    if not raw_passes:
        raw_passes = [{"pass_number": 1, "pass_type": "root"}, {"pass_number": 2, "pass_type": "hot"}, {"pass_number": 3, "pass_type": "fill"}, {"pass_number": 4, "pass_type": "cap"}]

    layer_groups: Dict[int, list] = {}
    for idx, p in enumerate(raw_passes):
        li_raw = p.get("layer_index")
        try:
            li = int(li_raw) if li_raw is not None else (idx + 1)
            if li <= 0:
                li = idx + 1
        except (TypeError, ValueError):
            li = idx + 1
        layer_groups.setdefault(li, []).append((idx, p))

    ordered_layers = [layer_groups[k] for k in sorted(layer_groups.keys())]
    n_layers = max(1, len(ordered_layers))
    raw_layer_th = []
    for grp in ordered_layers:
        th = next((float(p.get("layer_thickness_mm")) for _, p in grp if isinstance(p.get("layer_thickness_mm"), (int, float)) and float(p.get("layer_thickness_mm")) > 0), 0.0)
        raw_layer_th.append(th if th > 0 else (t_val / n_layers))
    sum_th = sum(raw_layer_th) or t_val
    tot_passes_h = H - 2
    layer_heights = [(th / sum_th) * tot_passes_h for th in raw_layer_th]

    def _left_x_at(y_pos: float) -> float:
        rel = max(0.0, min(1.0, (y_pos - (Yb + Hrf)) / max(H - Hrf, 1.0)))
        return Xc - (gh + Wbev_l * rel)

    def _right_x_at(y_pos: float) -> float:
        rel = max(0.0, min(1.0, (y_pos - (Yb + Hrf)) / max(H - Hrf, 1.0)))
        return Xc + (gh + Wbev_r * rel)

    curr_y = Yb + 2
    for li_idx, grp in enumerate(ordered_layers):
        pass_h = layer_heights[li_idx]
        ny = curr_y + pass_h
        lx1, rx1 = _left_x_at(curr_y), _right_x_at(curr_y)
        lx2, rx2 = _left_x_at(ny), _right_x_at(ny)
        m = len(grp)
        is_top_layer = li_idx == (n_layers - 1)

        for j, (idx, p) in enumerate(grp):
            p_num = p.get("pass_number", idx + 1)
            p_type = p.get("pass_type", "fill")
            if p_type == "root":
                f_col = colors.HexColor('#f59e0b')
                lbl_col = colors.HexColor('#78350f')
            elif p_type == "hot":
                f_col = colors.HexColor('#ef4444')
                lbl_col = colors.HexColor('#7f1d1d')
            elif p_type == "temper_bead":
                f_col = colors.HexColor('#8b5cf6')
                lbl_col = colors.HexColor('#4c1d95')
            elif p_type == "cap":
                f_col = colors.HexColor('#10b981')
                lbl_col = colors.HexColor('#064e3b')
            else:
                f_col = colors.HexColor('#38bdf8')
                lbl_col = colors.HexColor('#0c4a6e')

            u0, u1 = j / m, (j + 1) / m
            xb0 = lx1 + (rx1 - lx1) * u0 + 0.8
            xb1 = lx1 + (rx1 - lx1) * u1 - 0.8
            xt0 = lx2 + (rx2 - lx2) * u0 + 0.8
            xt1 = lx2 + (rx2 - lx2) * u1 - 0.8

            if is_top_layer and m == 1:
                bead_pts = [xb0, curr_y, xb1, curr_y, xt1, ny, (xt0 + xt1) / 2.0, ny + 3.0, xt0, ny]
            else:
                bead_pts = [xb0, curr_y, xb1, curr_y, xt1, ny, xt0, ny]
            d.add(Polygon(bead_pts, fillColor=f_col, strokeColor=colors.HexColor('#0f172a'), strokeWidth=0.55))

            cx = (xb0 + xb1 + xt0 + xt1) / 4.0
            my = (curr_y + ny) / 2.0
            slice_w = max(4.0, min(abs(xb1 - xb0), abs(xt1 - xt0)))
            r = max(2.4, min(4.5, pass_h * 0.40, slice_w * 0.34))
            fs = max(4.2, min(6.0, r * 1.35))
            d.add(Circle(cx, my, r, fillColor=colors.white, strokeColor=lbl_col, strokeWidth=0.7))
            lbl = str(p_num)
            d.add(String(cx - (len(lbl) * fs * 0.28), my - (fs * 0.35), lbl, fontSize=fs, fontName=FONT_BOLD, fillColor=lbl_col))

        curr_y = ny

    # Dimension lines & annotations
    # 1. Root Gap dimension
    d.add(Line(Xc - gh, Yb - 4, Xc + gh, Yb - 4, strokeColor=colors.HexColor('#dc2626'), strokeWidth=0.8))
    d.add(Line(Xc - gh, Yb - 8, Xc - gh, Yb, strokeColor=colors.HexColor('#dc2626'), strokeWidth=0.8))
    d.add(Line(Xc + gh, Yb - 8, Xc + gh, Yb, strokeColor=colors.HexColor('#dc2626'), strokeWidth=0.8))
    d.add(String(Xc - 10, Yb - 13, f"Gap: {gap_val}mm", fontSize=6.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#dc2626')))

    # 2. Root Face dimension (if Hrf > 0)
    if Hrf > 0:
        rf_x = Xc + gh + 14
        d.add(Line(rf_x, Yb, rf_x, Yb + Hrf, strokeColor=colors.HexColor('#2563eb'), strokeWidth=0.8))
        d.add(Line(rf_x - 3, Yb, rf_x + 3, Yb, strokeColor=colors.HexColor('#2563eb'), strokeWidth=0.8))
        d.add(Line(rf_x - 3, Yb + Hrf, rf_x + 3, Yb + Hrf, strokeColor=colors.HexColor('#2563eb'), strokeWidth=0.8))
        d.add(String(rf_x + 5, Yb + (Hrf/2) - 2, f"Face: {face_val}mm", fontSize=6.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#2563eb')))

    # 3. Wall thickness dimension
    t_x = Xc - 165
    d.add(Line(t_x, Yb, t_x, Yt, strokeColor=colors.HexColor('#0f172a'), strokeWidth=0.8))
    d.add(Line(t_x - 4, Yb, t_x + 4, Yb, strokeColor=colors.HexColor('#0f172a'), strokeWidth=0.8))
    d.add(Line(t_x - 4, Yt, t_x + 4, Yt, strokeColor=colors.HexColor('#0f172a'), strokeWidth=0.8))
    d.add(String(t_x - 32, Yb + (H/2) - 2, f"t = {t_val}mm", fontSize=7, fontName=FONT_BOLD, fillColor=colors.HexColor('#0f172a')))

    # Bevel Angle labels
    if Wbev_l > 0:
        d.add(String(Xc - gh - Wbev_l - 34, Yt - 12, f"{bevel_ang}° Bevel", fontSize=6.5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#1e293b')))
    if Wbev_r > 0:
        d.add(String(Xc + gh + Wbev_r + 6, Yt - 12, f"{bevel_ang}° Bevel", fontSize=6.5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#1e293b')))

    return d


def _layout_kind(pwps_data: Dict[str, Any]) -> str:
    """Yerleşim türünü belirler: 'plate', 'hot_tap', 'repair' veya 'pipe_girth'."""
    pf = str(pwps_data.get("product_form", "pipe") or "pipe").lower()
    if pf == "plate":
        return "plate"
    cat = str(pwps_data.get("category", "") or "")
    mfg = str(pwps_data.get("manufacturing_type", "") or "").lower()
    fit = str(pwps_data.get("hot_tap_fitting", "") or "").lower()
    if (pwps_data.get("is_repair")
            or str(pwps_data.get("manufacturing_type_code", "") or "").lower() == "repair_weld"
            or "tamir" in mfg or "repair" in mfg):
        return "repair"
    if ("hot-tap" in mfg or "hot_tap" in mfg or "canlı hat" in mfg or "annex b" in mfg.lower()
            or cat == "Annex B" or pwps_data.get("is_annex_b")
            or fit in ["split_tee", "reinforcement_pad", "saddle", "full_encirclement_sleeve", "reinforcing_sleeve"]):
        return "hot_tap"
    return "pipe_girth"


def _clock_xy(cx: float, cy: float, r: float, deg: float) -> Tuple[float, float]:
    """Kanonik saat eşlemesi: 0°=12:00 üst, saat yönü (90°=03:00 sağ)."""
    rad = math.radians(deg or 0)
    return cx + r * math.sin(rad), cy + r * math.cos(rad)


def _seam_lbl(item: Dict[str, Any]) -> str:
    explicit = item.get("lbl")
    if explicit:
        return str(explicit)[:3].upper()
    st = str(item.get("shape_type") or "").lower()
    tp = str(item.get("type") or "").lower()
    if "full_section" in st or "tam kesit" in tp:
        return "FT"
    if "tensile" in st or "tensile" in tp or "çekme" in tp:
        return "T"
    if "nick" in st or "nick" in tp or "kırılma" in tp:
        return "NB"
    if "root" in st or "root" in tp or "kök" in tp:
        return "RB"
    if "face" in st or "face" in tp or "yüz" in tp:
        return "FB"
    if "side" in st or "side" in tp or "yan" in tp:
        return "SB"
    if "charpy" in st or "cvn" in st or "charpy" in tp or "darbe" in tp:
        return "CV"
    if "ctod" in st or "ctod" in tp:
        return "CT"
    if "macro" in st or "hardness" in st or "makro" in tp or "sertlik" in tp:
        return "MH"
    if "discard" in st or "discard" in tp or "atık" in tp:
        return "DC"
    return str(item.get("type", "S") or "S")[:2].upper()


def create_pqr_specimen_clock_drawing(pwps_data: Dict[str, Any]) -> Drawing:
    """
    Boru çevresel alın kaynağı (girth) numune kadran haritası ve geometri silüetleri.
    """
    d = Drawing(535, 115)
    d.add(Rect(0, 0, 535, 115, fillColor=colors.HexColor('#f8fafc'), strokeColor=colors.HexColor('#cbd5e1'), rx=4, ry=4, strokeWidth=0.75))

    # Title
    d.add(String(10, 103, "ŞEKİL: PQR TEST NUMUNELERİ KADRAN HARİTASI VE NUMUNE GEOMETRİLERİ (API 1104 Figür 3 / ASME QW-462)", fontSize=8, fontName=FONT_BOLD, fillColor=colors.HexColor('#0f172a')))

    # Left: Pipe Cross-Section Dial
    cx = 80
    cy = 52
    r_out = 38
    r_in = 31
    d.add(Circle(cx, cy, r_out, fillColor=colors.HexColor('#e2e8f0'), strokeColor=colors.HexColor('#475569'), strokeWidth=1))
    d.add(Circle(cx, cy, r_in, fillColor=colors.white, strokeColor=colors.HexColor('#94a3b8'), strokeWidth=1))

    # Crosshairs & Clock Badges
    d.add(Line(cx - r_out - 6, cy, cx + r_out + 6, cy, strokeColor=colors.HexColor('#cbd5e1'), strokeWidth=0.5))
    d.add(Line(cx, cy - r_out - 6, cx, cy + r_out + 6, strokeColor=colors.HexColor('#cbd5e1'), strokeWidth=0.5))

    # 12:00 Top Red Indicator
    d.add(Polygon([cx, cy + r_out + 10, cx - 3, cy + r_out + 14, cx + 3, cy + r_out + 14], fillColor=colors.HexColor('#dc2626'), strokeColor=colors.HexColor('#b91c1c'), strokeWidth=0.5))
    d.add(String(cx - 7, cy + r_out + 16, "12:00 (Top)", fontSize=5.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#dc2626')))
    d.add(String(cx + r_out + 4, cy - 2, "03:00", fontSize=5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#64748b')))
    d.add(String(cx - 6, cy - r_out - 10, "06:00 (Bottom)", fontSize=5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#64748b')))
    d.add(String(cx - r_out - 18, cy - 2, "09:00", fontSize=5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#64748b')))

    # Specimen Markers along circumference
    pqr_f = pwps_data.get("pqr_forecast", {}) or {}
    spec_coords = pqr_f.get("layout_coordinates", []) or []
    if not spec_coords:
        spec_coords = [
            {"type": "Tensile 1", "angle_deg": 45, "clock": "01:30", "color": "#10b981"},
            {"type": "Bend 1 (Root)", "angle_deg": 135, "clock": "04:30", "color": "#0284c7"},
            {"type": "Tensile 2", "angle_deg": 225, "clock": "07:30", "color": "#10b981"},
            {"type": "Nick-Break", "angle_deg": 315, "clock": "10:30", "color": "#f59e0b"},
        ]
    multi_ring = len(spec_coords) > 8
    inner_r = 24.0
    outer_r = 34.5
    for idx, item in enumerate(spec_coords):
        deg = item.get("angle_deg", 0)
        col = _safe_color(item.get("color", "#10b981"))
        lbl = _seam_lbl(item)
        rr = (inner_r if (idx % 2 == 1) else outer_r) if multi_ring else 34.5
        x, y = _clock_xy(cx, cy, rr, deg)
        d.add(Circle(x, y, 4, fillColor=colors.HexColor(col), strokeColor=colors.white, strokeWidth=0.5))
        d.add(String(x - 2.5, y - 2, lbl, fontSize=4.5, fontName=FONT_BOLD, fillColor=colors.white))

    # Center label in pipe
    od = pwps_data.get("pipe_od_mm", 219.1)
    d.add(String(cx - 16, cy - 2, f"OD {od}mm", fontSize=5.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#0f172a')))

    # Right: Plan & Standarda Uygun Numune Şekil Silüetleri
    tx = 185
    shapes = {str(item.get("shape_type") or "").lower() for item in spec_coords}
    types_txt = " ".join(str(item.get("type") or "").lower() for item in spec_coords)
    std_str = str(pwps_data.get("standard") or "")
    has_nick = "nick_break" in shapes or "nick" in types_txt or (not spec_coords and std_str.startswith("API"))
    has_ctod = "ctod" in shapes or "ctod" in types_txt
    has_cvn = "charpy_cvn" in shapes or "charpy" in types_txt or "cvn" in types_txt
    has_macro = "macro_hardness" in shapes or "macro" in types_txt or "makro" in types_txt

    # Slot 1: Çekme (Tensile / Full-Section Tensile)
    d.add(String(tx, 88, "1. ÇEKME (TENSILE) - Daraltılmış Kesit (API 1104 Fig. 4/5, QW-462.1)", fontSize=6.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#166534')))
    dog_pts = [
        tx, 66, tx+18, 66, tx+28, 72, tx+58, 72, tx+68, 66, tx+86, 66,
        tx+86, 80, tx+68, 80, tx+58, 75, tx+28, 75, tx+18, 80, tx, 80
    ]
    d.add(Polygon(dog_pts, fillColor=colors.HexColor('#dcfce7'), strokeColor=colors.HexColor('#166534'), strokeWidth=0.75))
    d.add(Line(tx+43, 72, tx+43, 75, strokeColor=colors.HexColor('#dc2626'), strokeWidth=1.2))
    d.add(String(tx+90, 71, "Weld Seam in Center (Daraltılmış Boyun)", fontSize=5.5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#475569')))

    # Slot 2: Plana özgü kırılma / tokluk / makro testi
    nx = 185
    if has_ctod:
        d.add(String(nx, 54, "2. KIRILMA MEKANİĞİ (CTOD) - B×2B SENB (API 1104 Annex A / BS 7448)", fontSize=6.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#0f766e')))
        ct_pts = [nx, 35, nx+36, 35, nx+38, 42, nx+40, 35, nx+86, 35, nx+86, 46, nx, 46]
        d.add(Polygon(ct_pts, fillColor=colors.HexColor('#ccfbf1'), strokeColor=colors.HexColor('#0f766e'), strokeWidth=0.75))
        d.add(Line(nx+38, 35, nx+38, 42, strokeColor=colors.HexColor('#dc2626'), strokeWidth=1.0))
        d.add(String(nx+90, 38, "a/W=0.5 Yorulma Ön Çatlağı (SENB)", fontSize=5.5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#475569')))
    elif has_cvn:
        d.add(String(nx, 54, "2. DARBE TOKLUGU (CHARPY V-NOTCH) - 55×10×10mm 3'lü Set (ASTM A370 / ISO 148)", fontSize=6.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#b45309')))
        cv_pts = [nx, 35, nx+36, 35, nx+38, 39, nx+40, 35, nx+86, 35, nx+86, 46, nx, 46]
        d.add(Polygon(cv_pts, fillColor=colors.HexColor('#fef3c7'), strokeColor=colors.HexColor('#b45309'), strokeWidth=0.75))
        d.add(Line(nx+38, 39, nx+38, 46, strokeColor=colors.HexColor('#dc2626'), strokeWidth=1.0))
        d.add(String(nx+90, 38, "45° / 2mm V-Çentik (×3 Çubuk Seti)", fontSize=5.5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#475569')))
    elif has_nick:
        d.add(String(nx, 54, "2. KIRILMA (NICK-BREAK) - Kenar Çentikli Kupon (API 1104 Fig. 6)", fontSize=6.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#b45309')))
        nb_pts = [
            nx, 35, nx+36, 35, nx+38, 39, nx+40, 35, nx+86, 35,
            nx+86, 46, nx+40, 46, nx+38, 42, nx+36, 46, nx, 46
        ]
        d.add(Polygon(nb_pts, fillColor=colors.HexColor('#fef3c7'), strokeColor=colors.HexColor('#b45309'), strokeWidth=0.75))
        d.add(Line(nx+38, 39, nx+38, 42, strokeColor=colors.HexColor('#dc2626'), strokeWidth=1.2))
        d.add(String(nx+90, 38, "1.6mm V-Çentikler (Hacksaw Notches)", fontSize=5.5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#475569')))
    elif has_macro:
        d.add(String(nx, 54, "2. MAKRO & VICKERS SERTLİK (MACRO / HV10) - Enine Dağlama Kesiti", fontSize=6.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#9d174d')))
        d.add(Rect(nx, 35, 86, 11, fillColor=colors.HexColor('#e2e8f0'), strokeColor=colors.HexColor('#475569'), strokeWidth=0.75))
        d.add(Polygon([nx+32, 35, nx+54, 35, nx+48, 46, nx+38, 46], fillColor=colors.HexColor('#fde68a'), strokeColor=colors.HexColor('#b45309'), strokeWidth=0.6))
        d.add(String(nx+90, 38, "Kaynak / ITAB / Ana Metal HV10 Tarama", fontSize=5.5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#475569')))
    else:
        d.add(String(nx, 54, "2. YAN EĞME (SIDE BEND) - Tam Et Kalınlığı Kesiti (ASME QW-462.2)", fontSize=6.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#4338ca')))
        d.add(Rect(nx, 35, 86, 11, rx=2, ry=2, fillColor=colors.HexColor('#e0e7ff'), strokeColor=colors.HexColor('#4338ca'), strokeWidth=0.75))
        d.add(Line(nx+43, 35, nx+43, 46, strokeColor=colors.HexColor('#dc2626'), strokeWidth=1.2))
        d.add(String(nx+90, 38, "t >= 10-12 mm için ~10mm Dilimli Kesit", fontSize=5.5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#475569')))

    # Slot 3: Eğme (Root / Face / Side Bend)
    bx = 185
    d.add(String(bx, 22, "3. EĞME (BEND - ROOT/FACE/SIDE) - Yuvarlatılmış Bükme Kuponu (QW-462.2 / Fig. 7-9)", fontSize=6.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#1d4ed8')))
    d.add(Rect(bx, 6, 86, 11, rx=2.5, ry=2.5, fillColor=colors.HexColor('#dbeafe'), strokeColor=colors.HexColor('#1d4ed8'), strokeWidth=0.75))
    d.add(Line(bx+43, 6, bx+43, 17, strokeColor=colors.HexColor('#dc2626'), strokeWidth=1.2))
    d.add(String(bx+90, 9, "R = 1.6-3.2mm Köşe Yuvarlatma (Flush Ground)", fontSize=5.5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#475569')))

    return d


def create_plate_specimen_layout_drawing(pwps_data: Dict[str, Any]) -> Drawing:
    """
    ASME Section IX QW-463.1(a) plaka numune yerleşimi (2D üst görünüm).
    """
    d = Drawing(535, 160)
    d.add(Rect(0, 0, 535, 160, fillColor=colors.HexColor('#f8fafc'), strokeColor=colors.HexColor('#cbd5e1'), rx=4, ry=4, strokeWidth=0.75))
    d.add(String(10, 148, "ŞEKİL: PLAKA NUMUNE YERLEŞİMİ VE KESİM SIRASI (ASME QW-463.1(a) — Boyuna Dikişe Transverse)", fontSize=8, fontName=FONT_BOLD, fillColor=colors.HexColor('#0f172a')))

    px, py, pw, ph = 40, 55, 455, 70
    d.add(Rect(px, py, pw / 2 - 4, ph, fillColor=colors.HexColor('#e2e8f0'), strokeColor=colors.HexColor('#475569'), strokeWidth=0.8))
    d.add(Rect(px + pw / 2 + 4, py, pw / 2 - 4, ph, fillColor=colors.HexColor('#e2e8f0'), strokeColor=colors.HexColor('#475569'), strokeWidth=0.8))
    weld_y = py + ph / 2
    d.add(Line(px, weld_y, px + pw, weld_y, strokeColor=colors.HexColor('#0284c7'), strokeWidth=2.2))
    d.add(String(px + pw / 2 - 28, weld_y + 3, "BOYUNA DİKİŞ (Weld)", fontSize=6, fontName=FONT_BOLD, fillColor=colors.HexColor('#0369a1')))

    coords = (pwps_data.get("pqr_forecast", {}) or {}).get("layout_coordinates", []) or []
    n = len(coords)
    for i, item in enumerate(coords):
        cx = px + 14 + (i * (pw - 28) / max(n - 1, 1)) if n > 1 else px + pw / 2
        col = _safe_color(item.get("color", "#10b981"))
        stype = str(item.get("shape_type", "")).lower()
        is_disc = "discard" in stype
        d.add(Line(cx, py, cx, py + ph, strokeColor=colors.HexColor('#94a3b8'), strokeWidth=0.4))
        r = 5 if not is_disc else 4
        d.add(Circle(cx, weld_y, r, fillColor=colors.HexColor(col), strokeColor=colors.white, strokeWidth=0.5))
        d.add(String(cx - 2.5, weld_y - 2, str(i + 1), fontSize=4.5, fontName=FONT_BOLD, fillColor=colors.white))
        d.add(String(cx - 10, py - 9, str(item.get("clock", ""))[:9], fontSize=4.5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#475569')))

    d.add(String(px, py - 22, "Kesim Sırası:  Soldan (üst kenar) → sağa (alt kenar). Atık (Discard) uçlar gri işaretlidir.", fontSize=5.5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#475569')))
    return d


def create_hot_tap_specimen_layout_drawing(pwps_data: Dict[str, Any]) -> Drawing:
    """
    API 1104 Annex B / ASME B31.8 hot-tap numune yerleşimi.
    """
    d = Drawing(535, 340)
    d.add(Rect(0, 0, 535, 340, fillColor=colors.HexColor('#f8fafc'), strokeColor=colors.HexColor('#cbd5e1'), rx=4, ry=4, strokeWidth=0.75))
    d.add(String(10, 328, "ŞEKİL: HOT-TAP / CANLI HAT NUMUNE YERLEŞİMİ (API 1104 Annex B / ASME B31.8)", fontSize=8, fontName=FONT_BOLD, fillColor=colors.HexColor('#0f172a')))

    coords = (pwps_data.get("pqr_forecast", {}) or {}).get("layout_coordinates", []) or []
    fit = str(pwps_data.get("hot_tap_fitting", "split_tee") or "split_tee")
    fit_tr = {"split_tee": "Split-Tee", "reinforcement_pad": "Takviye Pedi (Donut)",
              "saddle": "Takviye Semeri (Saddle)", "full_encirclement_sleeve": "Tip B Tam Saran Kovan",
              "reinforcing_sleeve": "Tip A Açık Uçlu Kovan"}.get(fit, fit)

    def seam_of(item):
        return str(item.get("weld_seam", "") or "").lower()

    # (a) Boyuna dikiş görünümü
    ay0 = 258
    d.add(String(10, ay0 + 30, f"(a) BOYUNA DİKİŞ GÖRÜNÜMÜ (Longitudinal Seam) — {fit_tr}", fontSize=6.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#4338ca')))
    cx0, cw = 120, 300
    d.add(Rect(cx0, ay0 - 24, cw, 34, fillColor=colors.HexColor('#e2e8f0'), strokeColor=colors.HexColor('#475569'), strokeWidth=0.8))
    d.add(Rect(cx0 - 14, ay0 - 20, 14, 26, fillColor=colors.HexColor('#cbd5e1'), strokeColor=colors.HexColor('#64748b'), strokeWidth=0.6))
    d.add(Rect(cx0 + cw, ay0 - 20, 14, 26, fillColor=colors.HexColor('#cbd5e1'), strokeColor=colors.HexColor('#64748b'), strokeWidth=0.6))
    for sx, lbl in [(cx0 + 70, "03:00"), (cx0 + 230, "09:00")]:
        d.add(Line(sx, ay0 - 24, sx, ay0 + 10, strokeColor=colors.HexColor('#0284c7'), strokeWidth=2))
        d.add(String(sx - 14, ay0 + 12, f"Boyuna Dikiş {lbl}", fontSize=5, fontName=FONT_BOLD, fillColor=colors.HexColor('#0369a1')))
    d.add(Rect(cx0 + 70 - 2, ay0 - 26, 4, 36, fillColor=colors.HexColor('#10b981'), strokeColor=colors.HexColor('#047857'), strokeWidth=0.4))
    d.add(Rect(cx0 + 230 - 2, ay0 - 26, 4, 36, fillColor=colors.HexColor('#10b981'), strokeColor=colors.HexColor('#047857'), strokeWidth=0.4))
    long_specs = [c for c in coords if "longitudinal" in seam_of(c)]
    for i, item in enumerate(long_specs):
        side = (cx0 + 70) if (i % 2 == 0) else (cx0 + 230)
        yy = ay0 + 6 - (i // 2) * 9
        d.add(Circle(side, yy, 4, fillColor=colors.HexColor(_safe_color(item.get("color", "#10b981"))), strokeColor=colors.white, strokeWidth=0.5))
        d.add(String(side - 2.5, yy - 2, _seam_lbl(item), fontSize=4.5, fontName=FONT_BOLD, fillColor=colors.white))

    # (b) Branşman / çevresel görünüm
    by0 = 158
    d.add(String(10, by0 + 42, "(b) BRANŞMAN / ÇEVRESEL GÖRÜNÜM (Branch Groove & Fillet Ring)", fontSize=6.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#b45309')))
    bcx, bcy = 95, by0
    r_branch, r_groove, r_fillet = 14, 24, 34
    d.add(Circle(bcx, bcy, r_fillet, fillColor=colors.HexColor('#f1f5f9'), strokeColor=colors.HexColor('#475569'), strokeWidth=0.9))
    d.add(Circle(bcx, bcy, r_groove, fillColor=colors.white, strokeColor=colors.HexColor('#0284c7'), strokeWidth=0.9))
    d.add(Circle(bcx, bcy, r_branch, fillColor=colors.HexColor('#e2e8f0'), strokeColor=colors.HexColor('#64748b'), strokeWidth=0.8))
    d.add(String(bcx - 9, bcy - 2, "BRANŞMAN", fontSize=4.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#334155')))
    for lbl, deg in [("12", 0), ("3", 90), ("6", 180), ("9", 270)]:
        x, y = _clock_xy(bcx, bcy, r_fillet + 8, deg)
        d.add(String(x - 3, y - 2, lbl, fontSize=4.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#94a3b8')))
    d.add(String(bcx + r_groove + 4, bcy - 30, "Oluk (Groove)", fontSize=5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#0284c7')))
    d.add(String(bcx + r_fillet + 4, bcy - 40, "Çevre Köşe (Fillet)", fontSize=5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#475569')))

    for item in coords:
        s = seam_of(item)
        deg = item.get("angle_deg", 0)
        col = colors.HexColor(_safe_color(item.get("color", "#f59e0b"), "#f59e0b"))
        if "branch" in s:
            x, y = _clock_xy(bcx, bcy, r_groove, deg)
        elif "fillet" in s or "sleeve_branch" in s or "sb_" in s:
            x, y = _clock_xy(bcx, bcy, r_fillet, deg)
        else:
            continue
        d.add(Circle(x, y, 4, fillColor=col, strokeColor=colors.white, strokeWidth=0.5))
        d.add(String(x - 2.5, y - 2, _seam_lbl(item), fontSize=4.5, fontName=FONT_BOLD, fillColor=colors.white))

    # seam özeti
    d.add(String(300, by0 + 36, "Dikiş Dağılımı (weld_seam):", fontSize=5.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#0f172a')))
    summary: Dict[str, int] = {}
    for c in coords:
        k = seam_of(c) or "diger"
        summary[k] = summary.get(k, 0) + 1
    seam_tr = {"longitudinal_seam": "Boyuna Alın", "fillet_ring": "Çevresel Köşe Halka",
               "branch_groove": "Branşman Oluk", "branch_perimeter": "Branşman Çevre",
               "sleeve_branch_fillet": "Manşon-Branşman Köşe"}
    for i, (k, v) in enumerate(summary.items()):
        d.add(String(300, by0 + 26 - i * 8, f"• {seam_tr.get(k, k)}: {v} adet", fontSize=5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#475569')))

    # (c) Eyer eğrisi birebir izdüşümü
    ccy0 = 60
    d.add(String(10, ccy0 + 60, "(c) EYER EĞRİSİ BİREBİR İZDÜŞÜMÜ (Exact Saddle Curve Projection — 3D ile aynı formül)", fontSize=6.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#047857')))

    header_od = float(pwps_data.get("pipe_od_mm") or 219.1)
    branch_od = float(pwps_data.get("branch_diameter_mm") or 0) or header_od * 0.5
    ratio = max(0.15, min(0.92, branch_od / header_od if header_od else 0.5))
    R = 34.0
    r = R * ratio
    x_min = math.sqrt(max(R * R - r * r, 1.0))
    ccx = 110.0
    VS = 5.0
    SHEAR = 0.35

    def proj_saddle(phi_rad, lift=0.0):
        z = r * math.sin(phi_rad)
        y = r * math.cos(phi_rad)
        x = math.sqrt(max(R * R - z * z, 0.0)) + lift
        sx = ccx + z + y * SHEAR
        sy = ccy0 + (x - x_min) * VS
        return sx, sy

    N = 96
    saddle_pts = []
    for i in range(N + 1):
        sx, sy = proj_saddle(2 * math.pi * i / N)
        saddle_pts.extend([sx, sy])
    d.add(PolyLine(saddle_pts, strokeColor=colors.HexColor('#047857'), strokeWidth=1.2))

    d.add(Line(ccx - R - 6, ccy0, ccx + R + 6, ccy0, strokeColor=colors.HexColor('#94a3b8'), strokeWidth=0.5, strokeDashArray=[3, 2]))
    btop = 22.0
    for sgn in (-1, 1):
        bz = sgn * r
        bx0 = ccx + bz
        d.add(Line(bx0, proj_saddle(0 if sgn > 0 else math.pi)[1], bx0, ccy0 + (R - x_min) * VS + btop,
                   strokeColor=colors.HexColor('#64748b'), strokeWidth=0.7))
    d.add(String(ccx + r + 3, ccy0 + (R - x_min) * VS + btop - 2, "Branşman Duvarı", fontSize=4.5,
                 fontName=FONT_REGULAR, fillColor=colors.HexColor('#64748b')))

    for lbl, phi_deg in [("12", 0), ("3", 90), ("6", 180), ("9", 270)]:
        sx, sy = proj_saddle(math.radians(phi_deg))
        d.add(Circle(sx, sy, 2, fillColor=colors.HexColor('#f59e0b'), strokeColor=colors.white, strokeWidth=0.4))
        d.add(String(sx - 4, sy + 3, lbl, fontSize=5, fontName=FONT_BOLD, fillColor=colors.HexColor('#b45309')))

    for item in coords:
        s = seam_of(item)
        if "branch" not in s:
            continue
        sx, sy = proj_saddle(math.radians(item.get("angle_deg", 0) or 0), lift=0.0)
        col = colors.HexColor(_safe_color(item.get("color", "#ef4444"), "#ef4444"))
        d.add(Circle(sx, sy, 3.5, fillColor=col, strokeColor=colors.white, strokeWidth=0.5))
        d.add(String(sx - 2, sy - 1.6, _seam_lbl(item), fontSize=4, fontName=FONT_BOLD, fillColor=colors.white))

    d.add(String(ccx + R + 14, ccy0 + 4, "Eyer Eğrisi (Saddle Curve — boru×boru kesişimi)",
                 fontSize=5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#047857')))
    d.add(String(ccx + R + 14, ccy0 - 4, f"R = {header_od:.0f} mm (header), r = {branch_od:.0f} mm (branşman)",
                 fontSize=4.5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#475569')))
    return d


def create_repair_specimen_layout_drawing(pwps_data: Dict[str, Any]) -> Drawing:
    """
    API 1104 Section 10 (Repair of Weld Defects) - Tamir ağzı kesiti ve
    Table 11 kupon yerleşim/dağılım diyagramı.
    """
    d = Drawing(535, 215)
    d.add(Rect(0, 0, 535, 215, fillColor=colors.HexColor('#f8fafc'), strokeColor=colors.HexColor('#cbd5e1'), rx=4, ry=4, strokeWidth=0.75))
    d.add(String(10, 203, "ŞEKİL: TAMİR KAYNAĞI (API 1104 Section 10) — TAMİR AĞZI KESİTİ VE TABLE 11 KUPONLARI", fontSize=8, fontName=FONT_BOLD, fillColor=colors.HexColor('#065f46')))

    coords = (pwps_data.get("pqr_forecast", {}) or {}).get("layout_coordinates", []) or []
    rt = str(pwps_data.get("repair_type") or "full_thickness").lower()
    rt_tr = {"full_thickness": "Tam Kalınlık (Full-thickness)", "internal_partial": "İç Kısmi (Internal partial)",
             "external_partial": "Dış Kısmi (External partial)", "cover_pass": "Kapak Pasosu (Cover pass)",
             "back_weld": "Arka/Kök Kaynağı (Back weld)"}.get(rt, rt)
    app_m = str(pwps_data.get("application_method") or "manual").lower()
    is_mech = app_m in ("mechanized", "automatic")

    # Sol: Duvar kesiti + tamir ağzı
    wx0, wy0, ww, wh = 40, 60, 180, 90
    d.add(String(40, 160, f"(a) Tamir Ağzı Kesiti — {rt_tr}", fontSize=6.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#065f46')))
    d.add(Rect(wx0, wy0, ww, wh, fillColor=colors.HexColor('#e2e8f0'), strokeColor=colors.HexColor('#475569'), strokeWidth=0.8))
    wall_mid = wy0 + wh / 2
    d.add(Line(wx0, wall_mid, wx0 + ww, wall_mid, strokeColor=colors.HexColor('#cbd5e1'), strokeWidth=0.4))
    d.add(String(wx0 - 2, wy0 + wh - 8, "Dış yüz", fontSize=4.5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#64748b')))
    d.add(String(wx0 - 2, wy0 + 2, "İç yüz", fontSize=4.5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#64748b')))
    gx = wx0 + ww / 2
    gr = colors.HexColor('#dc2626')
    if rt == "full_thickness":
        d.add(Polygon([gx - 12, wy0 + wh, gx + 12, wy0 + wh, gx + 5, wy0, gx - 5, wy0], fillColor=colors.HexColor('#fecaca'), strokeColor=gr, strokeWidth=0.8))
    elif rt == "external_partial":
        d.add(Rect(gx - 14, wall_mid, 28, wh / 2 - 1, fillColor=colors.HexColor('#fecaca'), strokeColor=gr, strokeWidth=0.8))
    elif rt == "internal_partial":
        d.add(Rect(gx - 14, wy0 + 1, 28, wh / 2 - 1, fillColor=colors.HexColor('#fecaca'), strokeColor=gr, strokeWidth=0.8))
    elif rt == "cover_pass":
        d.add(Rect(gx - 16, wy0 + wh - wh / 4, 32, wh / 4 - 1, fillColor=colors.HexColor('#fecaca'), strokeColor=gr, strokeWidth=0.8))
    elif rt == "back_weld":
        d.add(Rect(gx - 14, wy0, 28, wh / 4, fillColor=colors.HexColor('#fecaca'), strokeColor=gr, strokeWidth=0.8))
    d.add(String(gx - 22, wy0 - 12, "Tamir Ağzı (Excavation)", fontSize=5, fontName=FONT_BOLD, fillColor=gr))

    # Sağ: Table 11 kupon dağılımı
    d.add(String(260, 160, "(b) Table 11 — Tamir Tipine Göre Kuponlar", fontSize=6.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#065f46')))
    ty = 148
    if coords:
        for i, c in enumerate(coords):
            col = colors.HexColor(_safe_color(c.get("color", "#10b981")))
            d.add(Circle(268, ty - i * 12, 4, fillColor=col, strokeColor=colors.white, strokeWidth=0.5))
            d.add(String(276, ty - i * 12 - 2, f"{c.get('type', 'Numune')}  ({c.get('clock', '')})", fontSize=5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#1e293b')))
    else:
        d.add(String(268, 140, "Kupon verisi yok.", fontSize=5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#94a3b8')))

    method_txt = ("Uygulama Yöntemi: Mekanize/Otomatik → Section 12 / Table 20 (çap 0.5D-2.0D ve ısı girdisi ±%20 Essential Variable)"
                  if is_mech else
                  "Uygulama Yöntemi: Manuel/Yarı-Otomatik → Section 5 / Table 1 (boru çapı Essential Variable DEĞİL)")
    d.add(String(10, 30, method_txt, fontSize=5, fontName=FONT_BOLD, fillColor=colors.HexColor('#b45309')))
    d.add(String(10, 20, "Table 9 Essential Variables: process/filler VEYA uygulama yöntemi, tamir tipi, tek/çoklu paso (Cat II), kazı yeri (centerline->fusion line), pah ±%25.", fontSize=4.5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#475569')))
    d.add(String(10, 11, "Table 11 Dipnot 1/2: Sertlik ve/veya Charpy, orijinal üretim kaynağı için yapıldıysa tamirde de zorunludur. 10.2.6.2: Her tamir alanı min. 50 mm.", fontSize=4.5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#475569')))
    return d


def create_pqr_specimen_layout_drawing(pwps_data: Dict[str, Any]) -> Drawing:
    """Yerleşim türüne göre doğru 2D numune diyagramını döndürür."""
    kind = _layout_kind(pwps_data)
    if kind == "plate":
        return create_plate_specimen_layout_drawing(pwps_data)
    if kind == "hot_tap":
        return create_hot_tap_specimen_layout_drawing(pwps_data)
    if kind == "repair":
        return create_repair_specimen_layout_drawing(pwps_data)
    return create_pqr_specimen_clock_drawing(pwps_data)


# =============================================================================
# Hot-Tap (Annex B) 2D cross-sections: fillet vs branch groove vs longitudinal
# Fillet görünümleri V-alın ağzı olarak ÇİZİLMEMELİDİR.
# =============================================================================

def _hot_tap_2d_kind(pwps_data: Dict[str, Any]) -> str:
    """Hot-tap görünümüne veya pozisyon/birleştirme tipine göre 2D kesit türünü döndürür."""
    mfg = str(pwps_data.get("manufacturing_type") or "").lower()
    cat = str(pwps_data.get("category") or "").lower()
    code = str(pwps_data.get("manufacturing_type_code") or "").lower()
    is_hot = ("hot_tap" in mfg or "hot-tap" in mfg or "canlı" in mfg
              or "annex b" in cat or code == "hot_tap")
    if not is_hot:
        pos = str(pwps_data.get("position") or "").upper()
        jt = str(pwps_data.get("joint_type") or "").lower()
        wc = str(pwps_data.get("weld_category") or "").lower()
        if wc == "fillet" or "fillet" in jt or "köşe" in jt or any(f"{n}F" in pos for n in range(1, 7)):
            return "standard_fillet"
        return "groove"
    view = str(pwps_data.get("hot_tap_view") or "fillet").lower()
    fit = str(pwps_data.get("hot_tap_fitting") or "split_tee").lower()
    # Trust boundary: fitting için geçerli olmayan görünümü varsayılana düşür.
    _allowed = {
        "split_tee": ("fillet", "longitudinal"),
        "full_encirclement_sleeve": ("fillet", "longitudinal", "branch", "sb_fillet"),
        "reinforcement_pad": ("fillet", "longitudinal", "branch"),
        "saddle": ("fillet", "longitudinal", "branch"),
        "reinforcing_sleeve": ("longitudinal", "branch", "fillet"),
    }
    if view not in _allowed.get(fit, ("fillet",)):
        view = _allowed.get(fit, ("fillet",))[0]
    if view == "branch":
        return "branch_groove"
    if view == "sb_fillet":
        return "sleeve_branch_fillet"
    if fit in ("reinforcement_pad", "saddle"):
        # UI'da pad/saddle için "longitudinal" = İÇ köşe (boğaz) fillet'i
        return "pad_inner_fillet" if view == "longitudinal" else "pad_outer_fillet"
    if fit == "reinforcing_sleeve" and view == "fillet":
        return "sleeve_branch_fillet"
    if view == "longitudinal":
        return "groove"
    return "fillet"


def _hot_tap_frame(d: Drawing, title: str, subtitle: str) -> None:
    d.add(Rect(0, 0, 535, 120, fillColor=colors.HexColor('#f8fafc'),
               strokeColor=colors.HexColor('#cbd5e1'), rx=4, ry=4, strokeWidth=0.75))
    d.add(String(10, 107, title, fontSize=8, fontName=FONT_BOLD, fillColor=colors.HexColor('#0f172a')))
    d.add(String(10, 98, subtitle, fontSize=7, fontName=FONT_REGULAR, fillColor=colors.HexColor('#475569')))
    # Taşıyıcı ana boru cidarı
    d.add(Rect(40, 18, 455, 16, fillColor=colors.HexColor('#94a3b8'),
               strokeColor=colors.HexColor('#334155'), strokeWidth=1))
    d.add(String(50, 24, "ANA BORU (Header)", fontSize=7, fontName=FONT_BOLD,
                 fillColor=colors.HexColor('#1e293b')))


def _draw_fillet_triangle(d: Drawing, x: float, y: float, leg: float, dx: int = 1, dy: int = 1) -> None:
    """Köşe kaynağı üçgenini paso katmanlarıyla çizer (en dıştaki cap önce, köşedeki root en son)."""
    for _name, f, col in (("cap", 1.0, "#0ea5e9"), ("fill", 0.66, "#0369a1"), ("root", 0.33, "#065f46")):
        L = leg * f
        pts = [x, y, x + dx * L, y, x, y + dy * L]
        d.add(Polygon(pts, fillColor=colors.HexColor(col),
                      strokeColor=colors.HexColor('#0f172a'), strokeWidth=0.6))


def _create_standard_fillet_2d(pwps_data: Dict[str, Any]) -> Drawing:
    """Standart boru/plaka köşe kaynağı (1F–6F) için 2D T-birleştirme kesiti."""
    d = Drawing(535, 120)
    t = float(pwps_data.get("wall_thickness_mm", 8.18) or 8.18)
    pos = str(pwps_data.get("position") or "5F")
    pf = str(pwps_data.get("product_form") or "pipe").lower()
    leg_mm = max(4.0, min(t, 16.0))
    throat_mm = round(0.707 * leg_mm, 2)
    leg = max(16.0, min(36.0, leg_mm * 2.4))

    d.add(Rect(0, 0, 535, 120, fillColor=colors.HexColor('#f8fafc'),
               strokeColor=colors.HexColor('#cbd5e1'), rx=4, ry=4, strokeWidth=0.75))
    d.add(String(10, 107, f"ŞEKİL: 2D KÖŞE KAYNAĞI KESİTİ (FILLET — {pos})", fontSize=8, fontName=FONT_BOLD, fillColor=colors.HexColor('#0f172a')))
    d.add(String(285, 107, f"t = {t:.1f} mm | Bacak z ≈ {leg_mm:.1f} mm | Boğaz a = {throat_mm:.1f} mm", fontSize=7, fontName=FONT_REGULAR, fillColor=colors.HexColor('#475569')))

    # Horizontal base member + vertical flange/collar
    d.add(Rect(60, 18, 415, 16, fillColor=colors.HexColor('#94a3b8'), strokeColor=colors.HexColor('#334155'), strokeWidth=1))
    d.add(Rect(242, 34, 20, 62, fillColor=colors.HexColor('#64748b'), strokeColor=colors.HexColor('#334155'), strokeWidth=1))
    d.add(String(70, 23, "ANA BORU / TABAN PLAKASI" if pf == "pipe" else "TABAN PLAKASI (BASE PLATE)", fontSize=6.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#1e293b')))
    d.add(String(148, 72, "FLANŞ / DİK PARÇA", fontSize=6.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#334155')))

    _draw_fillet_triangle(d, 262, 34, leg, dx=1, dy=1)
    d.add(String(262 + leg + 8, 44, f"Köşe Dikişi (z={leg_mm:.1f}mm)", fontSize=6.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#0c4a6e')))
    d.add(String(10, 8, "Katman sırası (içten dışa): root (köşe) → fill → cap. Etkin boğaz a = 0.707 × z.", fontSize=5.5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#475569')))
    return d


def _create_fillet_2d(pwps_data: Dict[str, Any], mode: str = "circumferential") -> Drawing:
    d = Drawing(535, 120)
    t = float(pwps_data.get("wall_thickness_mm", 8.18) or 8.18)
    tf = float(pwps_data.get("fitting_thickness_mm", 9.5) or 9.5)
    fit = str(pwps_data.get("hot_tap_fitting") or "split_tee").replace("_", " ").upper()
    fit_key = str(pwps_data.get("hot_tap_fitting") or "split_tee").lower()
    if mode in ("outer", "inner"):
        if fit_key == "saddle":
            leg_mm = max(6.35, min(tf, t))          # W3 = min(M, H)
        elif mode == "outer":
            leg_mm = max(6.35, tf / 2.0)            # W2 = M/2 (min 6.35)
        else:
            leg_mm = max(6.35, 0.7 * min(t, tf))    # iç köşe ~0.7·tmin
    else:
        leg_mm = max(1.0 * t + 1.6, min(tf, 1.2 * t + 1.6))
    leg = max(14.0, min(30.0, leg_mm * 2.2))
    throat = round(0.707 * leg_mm, 2)
    _hot_tap_frame(d, "2D KESİT: KÖŞE KAYNAĞI (FILLET WELD)",
                   f"{fit} | leg ≈ {leg_mm:.1f} mm | a = 0.707·leg ≈ {throat:.1f} mm | API 1104 Annex B / ASME B31.8 §831.4")

    if mode == "circumferential":
        d.add(Rect(250, 34, 22, 54, fillColor=colors.HexColor('#64748b'),
                   strokeColor=colors.HexColor('#334155'), strokeWidth=1))
        d.add(String(276, 80, "FITTING / MANŞON", fontSize=6.5, fontName=FONT_BOLD,
                     fillColor=colors.HexColor('#334155')))
        _draw_fillet_triangle(d, 272, 34, leg, dx=1, dy=1)
        d.add(String(272 + leg + 6, 44, "Çevresel Köşe (Fillet)", fontSize=6.5,
                     fontName=FONT_BOLD, fillColor=colors.HexColor('#0c4a6e')))
    elif mode == "outer":
        d.add(Rect(80, 34, 170, 14, fillColor=colors.HexColor('#0f172a'),
                   strokeColor=colors.HexColor('#38bdf8'), strokeWidth=1))
        d.add(String(90, 38, "TAKVİYE PEDİ / SEMER", fontSize=6.5, fontName=FONT_BOLD,
                     fillColor=colors.HexColor('#38bdf8')))
        # Dış köşe, pedin DIŞ kenarında (x=80) olmalı.
        _draw_fillet_triangle(d, 80, 34, leg, dx=-1, dy=1)
        d.add(String(18, 52, "Dış Köşe (Outer Fillet)", fontSize=6.5,
                     fontName=FONT_BOLD, fillColor=colors.HexColor('#0c4a6e')))
    else:  # inner
        d.add(Rect(80, 34, 170, 14, fillColor=colors.HexColor('#0f172a'),
                   strokeColor=colors.HexColor('#38bdf8'), strokeWidth=1))
        d.add(Rect(250, 48, 20, 40, fillColor=colors.HexColor('#64748b'),
                   strokeColor=colors.HexColor('#334155'), strokeWidth=1))
        _draw_fillet_triangle(d, 250, 48, leg, dx=-1, dy=1)
        d.add(String(250 - leg - 60, 56, "İç Köşe / Boğaz (Inner Fillet)", fontSize=6.5,
                     fontName=FONT_BOLD, fillColor=colors.HexColor('#0c4a6e')))

    d.add(String(10, 11, "Paso katmanları: root → fill → cap. Köşe kaynağında boğaz kalınlığı a = 0.707 × leg.",
                 fontSize=5, fontName=FONT_REGULAR, fillColor=colors.HexColor('#475569')))
    return d


def _create_sb_fillet_2d(pwps_data: Dict[str, Any]) -> Drawing:
    d = Drawing(535, 120)
    tf = float(pwps_data.get("fitting_thickness_mm", 9.5) or 9.5)
    leg = max(12.0, min(20.0, tf * 1.6))
    _hot_tap_frame(d, "2D KESİT: MANŞON–BRANŞMAN KÖŞE KAYNAĞI (SLEEVE-TO-BRANCH FILLET)",
                   f"tf = {tf:.1f} mm | API 1104 Annex B sleeve/branch köşe dikişi | ana boruya temas yok")
    d.add(Rect(60, 72, 420, 14, fillColor=colors.HexColor('#0f172a'),
               strokeColor=colors.HexColor('#38bdf8'), strokeWidth=1))
    d.add(String(70, 76, "MANŞON LEVHASI", fontSize=6.5, fontName=FONT_BOLD,
                 fillColor=colors.HexColor('#38bdf8')))
    d.add(Rect(250, 34, 12, 72, fillColor=colors.HexColor('#64748b'),
               strokeColor=colors.HexColor('#334155'), strokeWidth=1))
    d.add(Rect(278, 34, 12, 72, fillColor=colors.HexColor('#64748b'),
               strokeColor=colors.HexColor('#334155'), strokeWidth=1))
    d.add(String(295, 96, "BRANŞMAN", fontSize=5.5, fontName=FONT_REGULAR,
                 fillColor=colors.HexColor('#475569')))
    _draw_fillet_triangle(d, 250, 86, leg, dx=-1, dy=1)
    _draw_fillet_triangle(d, 290, 86, leg, dx=1, dy=1)
    d.add(String(190, 96, "Köşe 1", fontSize=6.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#0c4a6e')))
    d.add(String(316, 92, "Köşe 2", fontSize=6.5, fontName=FONT_BOLD, fillColor=colors.HexColor('#0c4a6e')))
    return d


def _create_branch_groove_2d(pwps_data: Dict[str, Any]) -> Drawing:
    d = Drawing(535, 120)
    b = float(pwps_data.get("branch_thickness_mm") or pwps_data.get("fitting_thickness_mm") or 9.5)
    w1 = max(3 * b / 8, 6.35)
    _hot_tap_frame(d, "2D KESİT: BRANŞMAN OLUK KAYNAĞI (BRANCH GROOVE)",
                   f"Branşman cidarı {b:.1f} mm | W1 = max(3B/8, 6.35) ≈ {w1:.1f} mm | API 1104 Annex B")
    d.add(Rect(244, 34, 12, 54, fillColor=colors.HexColor('#64748b'),
               strokeColor=colors.HexColor('#334155'), strokeWidth=1))
    d.add(Rect(274, 34, 12, 54, fillColor=colors.HexColor('#64748b'),
               strokeColor=colors.HexColor('#334155'), strokeWidth=1))
    d.add(String(247, 74, "BRANŞMAN", fontSize=6, fontName=FONT_BOLD, fillColor=colors.HexColor('#334155')))
    d.add(Polygon([244, 34, 226, 34, 244, 54], fillColor=colors.HexColor('#f59e0b'),
                  strokeColor=colors.HexColor('#78350f'), strokeWidth=0.8))
    d.add(Polygon([286, 34, 304, 34, 286, 54], fillColor=colors.HexColor('#f59e0b'),
                  strokeColor=colors.HexColor('#78350f'), strokeWidth=0.8))
    d.add(String(310, 44, "Dış Pah Oluk (Branch Groove)", fontSize=6.5, fontName=FONT_BOLD,
                 fillColor=colors.HexColor('#78350f')))
    return d


def create_2d_weld_joint_drawing(pwps_data: Dict[str, Any]) -> Drawing:
    """Hot-tap görünümüne veya standart köşe/alın tipine göre doğru 2D kesiti seçer."""
    kind = _hot_tap_2d_kind(pwps_data)
    if kind == "branch_groove":
        return _create_branch_groove_2d(pwps_data)
    if kind == "sleeve_branch_fillet":
        return _create_sb_fillet_2d(pwps_data)
    if kind == "pad_inner_fillet":
        return _create_fillet_2d(pwps_data, mode="inner")
    if kind == "pad_outer_fillet":
        return _create_fillet_2d(pwps_data, mode="outer")
    if kind == "fillet":
        return _create_fillet_2d(pwps_data, mode="circumferential")
    if kind == "standard_fillet":
        return _create_standard_fillet_2d(pwps_data)
    return _create_groove_2d(pwps_data)
