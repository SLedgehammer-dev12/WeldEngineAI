"""
ReportLab PDF Base Configuration - Styles, Fonts, Sanitizers and TableStyle Factories.
"""

import io
import os
import re
from typing import Dict, Any, List, Optional, Tuple
from xml.sax.saxutils import escape as _xml_escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, TableStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from backend.version import get_resource_root

_ALLOWED_HEX_COLOR = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def _sanitize_tree(value):
    """Recursively XML-escape user-supplied strings."""
    if isinstance(value, dict):
        return {k: _sanitize_tree(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_sanitize_tree(v) for v in value]
    if isinstance(value, str):
        return _xml_escape(value)
    return value


def _safe_color(value, default: str = "#10b981") -> str:
    """Kullanıcı kaynaklı renk değerini yalnız #RRGGBB / #RGB ise kabul et."""
    if isinstance(value, str) and _ALLOWED_HEX_COLOR.match(value.strip()):
        return value.strip()
    return default


# Unicode Font Registration for Turkish Character Support
FONTS_DIR = str(get_resource_root() / "backend" / "fonts")

FONT_REGULAR = "Helvetica"
FONT_BOLD = "Helvetica-Bold"

try:
    dejavu_regular = os.path.join(FONTS_DIR, "DejaVuSans.ttf")
    dejavu_bold = os.path.join(FONTS_DIR, "DejaVuSans-Bold.ttf")
    if os.path.exists(dejavu_regular) and os.path.exists(dejavu_bold):
        pdfmetrics.registerFont(TTFont("DejaVuSans", dejavu_regular))
        pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", dejavu_bold))
        FONT_REGULAR = "DejaVuSans"
        FONT_BOLD = "DejaVuSans-Bold"
    elif os.path.exists("/System/Library/Fonts/Supplemental/Arial.ttf"):
        pdfmetrics.registerFont(TTFont("ArialUnicode", "/System/Library/Fonts/Supplemental/Arial.ttf"))
        pdfmetrics.registerFont(TTFont("ArialUnicode-Bold", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"))
        FONT_REGULAR = "ArialUnicode"
        FONT_BOLD = "ArialUnicode-Bold"
except Exception as e:
    import logging
    logging.warning(f"PDF Font registration failed, falling back to Helvetica: {e}")


def _doc_title(tr: str, en: str, lang: str = "bilingual") -> str:
    """Çift dilli doküman başlığı (tr / en / bilingual)."""
    lang = (lang or "bilingual").lower()
    if lang == "tr":
        return tr
    if lang == "en":
        return en
    return f"{tr}<br/>{en}"


def _to_color(val: Any) -> Any:
    """Helper to accept either a ReportLab Color instance or a hex string."""
    if isinstance(val, colors.Color):
        return val
    return colors.HexColor(str(val))


def _table_style_header_panel(
    header_bg: Any = "#f1f5f9",
    box_color: Any = "#94a3b8",
    grid_color: Optional[Any] = "#e2e8f0",
    box_width: float = 0.5,
    grid_width: float = 0.5,
    top_pad: float = 3.0,
    bottom_pad: float = 3.0,
    left_pad: float = 4.0,
    right_pad: float = 4.0,
    valign: Optional[str] = None,
    extra_cmds: Optional[List[Any]] = None,
) -> TableStyle:
    """Reusable TableStyle with shaded header row, outer box border and inner grid."""
    cmds: List[Any] = [
        ("BOX", (0, 0), (-1, -1), box_width, _to_color(box_color)),
        ("BACKGROUND", (0, 0), (-1, 0), _to_color(header_bg)),
        ("TOPPADDING", (0, 0), (-1, -1), top_pad),
        ("BOTTOMPADDING", (0, 0), (-1, -1), bottom_pad),
        ("LEFTPADDING", (0, 0), (-1, -1), left_pad),
        ("RIGHTPADDING", (0, 0), (-1, -1), right_pad),
    ]
    if grid_color is not None:
        cmds.append(("INNERGRID", (0, 0), (-1, -1), grid_width, _to_color(grid_color)))
    if valign is not None:
        cmds.append(("VALIGN", (0, 0), (-1, -1), valign))
    if extra_cmds:
        cmds.extend(extra_cmds)
    return TableStyle(cmds)


def _table_style_card_panel(
    bg_color: Any = "#f8fafc",
    box_color: Any = "#94a3b8",
    grid_color: Optional[Any] = "#cbd5e1",
    box_width: float = 0.5,
    grid_width: float = 0.5,
    top_pad: float = 3.0,
    bottom_pad: float = 3.0,
    left_pad: float = 4.0,
    right_pad: float = 4.0,
    valign: Optional[str] = None,
    extra_cmds: Optional[List[Any]] = None,
) -> TableStyle:
    """Reusable TableStyle with uniform card background, outer box and optional inner grid."""
    cmds: List[Any] = [
        ("BOX", (0, 0), (-1, -1), box_width, _to_color(box_color)),
        ("BACKGROUND", (0, 0), (-1, -1), _to_color(bg_color)),
        ("TOPPADDING", (0, 0), (-1, -1), top_pad),
        ("BOTTOMPADDING", (0, 0), (-1, -1), bottom_pad),
        ("LEFTPADDING", (0, 0), (-1, -1), left_pad),
        ("RIGHTPADDING", (0, 0), (-1, -1), right_pad),
    ]
    if grid_color is not None:
        cmds.append(("INNERGRID", (0, 0), (-1, -1), grid_width, _to_color(grid_color)))
    if valign is not None:
        cmds.append(("VALIGN", (0, 0), (-1, -1), valign))
    if extra_cmds:
        cmds.extend(extra_cmds)
    return TableStyle(cmds)


def _table_style_bordered_box(
    box_color: Any = "#cbd5e1",
    box_width: float = 0.5,
    top_pad: float = 6.0,
    bottom_pad: float = 6.0,
    left_pad: float = 8.0,
    right_pad: float = 8.0,
    valign: Optional[str] = None,
    extra_cmds: Optional[List[Any]] = None,
) -> TableStyle:
    """Reusable TableStyle for signature and certification blocks with outer border only."""
    cmds: List[Any] = [
        ("BOX", (0, 0), (-1, -1), box_width, _to_color(box_color)),
        ("TOPPADDING", (0, 0), (-1, -1), top_pad),
        ("BOTTOMPADDING", (0, 0), (-1, -1), bottom_pad),
        ("LEFTPADDING", (0, 0), (-1, -1), left_pad),
        ("RIGHTPADDING", (0, 0), (-1, -1), right_pad),
    ]
    if valign is not None:
        cmds.append(("VALIGN", (0, 0), (-1, -1), valign))
    if extra_cmds:
        cmds.extend(extra_cmds)
    return TableStyle(cmds)


def _layer_bead_annotation(p: Dict[str, Any]) -> str:
    """Paso adı hücresine katman/bead (split-pass) ek açıklaması üretir."""
    parts = []
    li = p.get("layer_index")
    if li:
        try:
            parts.append(f"L{int(li)}")
        except (TypeError, ValueError):
            pass
    try:
        bc = int(p.get("bead_count") or 1)
    except (TypeError, ValueError):
        bc = 1
    if bc > 1:
        seg = f"{bc} yan yana paso"
        span = p.get("bead_span_mm")
        if span:
            try:
                seg += f" / {float(span):.1f} mm"
            except (TypeError, ValueError):
                pass
        parts.append(seg)
    if not parts:
        return ""
    return f"<br/><font size=6 color='#64748b'>Katman: {' • '.join(parts)}</font>"


def _layer_settings_dict(data: Dict[str, Any]) -> Dict[str, Any]:
    """Katman/paso eşiklerini (layer_settings veya düz alanlar) döndürür."""
    ls = data.get("layer_settings")
    if isinstance(ls, dict) and ls:
        return ls
    flat = {}
    for key in ("bead_dia_factor", "max_bead_width_mm", "min_bead_width_mm",
                "target_layer_thickness_mm", "max_layer_thickness_mm"):
        val = data.get(key)
        if val is not None:
            flat[key] = val
    return flat


def _layer_settings_note(data: Dict[str, Any], en: bool = False) -> str:
    """Katman/paso tasarım varsayımlarını PDF notu olarak biçimlendirir."""
    ls = _layer_settings_dict(data)
    if not ls:
        return ""
    if en:
        parts = []
        if ls.get("bead_dia_factor"):
            parts.append(f"Bead width factor = {ls['bead_dia_factor']}x electrode dia")
        if ls.get("max_bead_width_mm"):
            parts.append(f"Max bead width = {ls['max_bead_width_mm']} mm")
        if ls.get("min_bead_width_mm"):
            parts.append(f"Min bead width = {ls['min_bead_width_mm']} mm")
        if ls.get("target_layer_thickness_mm"):
            parts.append(f"Target layer thickness = {ls['target_layer_thickness_mm']} mm")
        if ls.get("max_layer_thickness_mm"):
            parts.append(f"Max layer thickness = {ls['max_layer_thickness_mm']} mm")
        if not parts:
            return ""
        return ("<font size=6 color='#64748b'><b>Note (Layer/Pass Design Assumptions):</b> "
                + " • ".join(parts) + ". (Screening value; confirm against project WPS/spec.)</font>")
    parts = []
    if ls.get("bead_dia_factor"):
        parts.append(f"Bead genişliği faktörü = {ls['bead_dia_factor']}× elektrot çapı")
    if ls.get("max_bead_width_mm"):
        parts.append(f"Maks. bead genişliği = {ls['max_bead_width_mm']} mm")
    if ls.get("min_bead_width_mm"):
        parts.append(f"Min. bead genişliği = {ls['min_bead_width_mm']} mm")
    if ls.get("target_layer_thickness_mm"):
        parts.append(f"Hedef katman kalınlığı = {ls['target_layer_thickness_mm']} mm")
    if ls.get("max_layer_thickness_mm"):
        parts.append(f"Maks. katman kalınlığı = {ls['max_layer_thickness_mm']} mm")
    if not parts:
        return ""
    return ("<font size=6 color='#64748b'><b>Not (Katman/Paso Tasarım Varsayımları):</b> "
            + " • ".join(parts) + ". (Tarama değeri; proje WPS/şartnamesine göre teyit edilmelidir.)</font>")


def _iso4063_label(proc: str) -> str:
    p = (proc or "").strip().upper()
    if "111" in p or "SMAW" in p or "MMA" in p:
        return "111 (Manuel Metal Ark - MMA)"
    if "141" in p or "GTAW" in p or "TIG" in p:
        return "141 (Gaz Altı Tungsten Ark - TIG)"
    if "135" in p or ("GMAW" in p and "MAG" in p) or "MAG" in p:
        return "135 (Gaz Altı Metal Ark - MAG Masif)"
    if "131" in p or ("GMAW" in p and "MIG" in p) or "MIG" in p:
        return "131 (Gaz Altı Metal Ark - MIG)"
    if "136" in p or "FCAW" in p:
        return "136 (Gaz Korumalı Özlü Tel Ark - FCAW)"
    if "121" in p or "SAW" in p:
        return "121 (Tozaltı Ark - SAW)"
    if "138" in p:
        return "138 (Metal Özlü Tel Ark - MAG)"
    if p:
        return f"{p} (EN ISO 4063)"
    return "111 (MMA)"


def _iso6947_label(pos: str, prog: str = "") -> str:
    p = (pos or "").strip().upper()
    pr = (prog or "").strip().lower()
    if "1F" in p:
        return "PA (Düz Köşe / Flat Fillet)"
    if "2F" in p or "PB" in p:
        return "PB (Yatay Köşe / Horizontal-Vertical Fillet)"
    if "3F" in p:
        return "PG (Dikey Aşağı Köşe)" if "down" in pr else "PF (Dikey Yukarı Köşe)"
    if "4F" in p or "PD" in p:
        return "PD (Tavan Köşe / Overhead Fillet)"
    if "5F" in p:
        return "PJ (Sabit Boru Köşe Aşağı)" if "down" in pr else "PH (Sabit Boru Köşe Yukarı)"
    if "6F" in p:
        return "J-L045 (45° Eğimli Boru Köşe Aşağı)" if "down" in pr else "H-L045 (45° Eğimli Boru Köşe Yukarı)"
    if "1G" in p or "PA" in p:
        return "PA (Yatay / Oluk)"
    if "2G" in p or "PC" in p:
        return "PC (Yatay-Düşey)"
    if "3G" in p or "PF" in p or "PG" in p:
        if "down" in pr or "PG" in p:
            return "PG (Dikey Aşağı)"
        return "PF (Dikey Yukarı)"
    if "4G" in p or "PE" in p:
        return "PE (Tavan)"
    if "5G" in p or "PH" in p or "PJ" in p:
        if "down" in pr or "PJ" in p:
            return "PJ (Sabit Boru Aşağı)"
        return "PH / PF (Sabit Boru Yukarı)"
    if "6G" in p or "H-L045" in p or "J-L045" in p:
        if "down" in pr or "J-L045" in p:
            return "J-L045 (Eğimli Boru 45° Aşağı)"
        return "H-L045 (Eğimli Boru 45° Yukarı)"
    return f"{pos or 'PA'} (EN ISO 6947)"


def _create_pdf_doc(
    pagesize: Any = A4,
    margins: Tuple[int, int, int, int] = (30, 30, 26, 26),
) -> Tuple[io.BytesIO, SimpleDocTemplate]:
    """Ortak BytesIO + SimpleDocTemplate kurucusu (right, left, top, bottom)."""
    buffer = io.BytesIO()
    rm, lm, tm, bm = margins
    doc = SimpleDocTemplate(
        buffer,
        pagesize=pagesize,
        rightMargin=rm,
        leftMargin=lm,
        topMargin=tm,
        bottomMargin=bm,
    )
    return buffer, doc


def _create_doc_styles(
    prefix: str,
    title_color: str = "#0f172a",
    title_size: float = 12.0,
    subtitle_color: str = "#475569",
    subtitle_size: float = 8.0,
    sec_color: str = "#0f172a",
    sec_size: float = 8.0,
    sec_bg: Optional[str] = None,
    cell_color: str = "#0f172a",
    cell_bold_color: str = "#0f172a",
    cell_header_color: str = "#0f172a",
    cell_size: float = 7.0,
) -> Dict[str, ParagraphStyle]:
    """Standart WPS/PQR belge stilleri paketi üretir."""
    sec_kwargs: Dict[str, Any] = {
        "fontName": FONT_BOLD,
        "fontSize": sec_size,
        "leading": sec_size + 2.0,
        "textColor": colors.HexColor(sec_color),
    }
    if sec_bg:
        sec_kwargs["backColor"] = colors.HexColor(sec_bg)
    cell_leading = cell_size + 2.0
    return {
        "title": ParagraphStyle(
            f"{prefix}Title",
            fontName=FONT_BOLD,
            fontSize=title_size,
            leading=title_size + 3.0,
            alignment=1,
            textColor=colors.HexColor(title_color),
        ),
        "subtitle": ParagraphStyle(
            f"{prefix}Sub",
            fontName=FONT_REGULAR,
            fontSize=subtitle_size,
            leading=subtitle_size + 2.0,
            alignment=1,
            textColor=colors.HexColor(subtitle_color),
        ),
        "sec_hdr": ParagraphStyle(f"{prefix}SecHdr", **sec_kwargs),
        "cell": ParagraphStyle(
            f"{prefix}Cell",
            fontName=FONT_REGULAR,
            fontSize=cell_size,
            leading=cell_leading,
            textColor=colors.HexColor(cell_color),
        ),
        "cell_bold": ParagraphStyle(
            f"{prefix}CellB",
            fontName=FONT_BOLD,
            fontSize=cell_size,
            leading=cell_leading,
            textColor=colors.HexColor(cell_bold_color),
        ),
        "cell_header": ParagraphStyle(
            f"{prefix}CellH",
            fontName=FONT_BOLD,
            fontSize=cell_size,
            leading=cell_leading,
            textColor=colors.HexColor(cell_header_color),
            alignment=1,
        ),
    }
