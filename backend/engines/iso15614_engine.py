"""
EN ISO 15614-1:2017+A1:2019 Rule and Calculation Engine
Covers:
- Level 1 (ASME Section IX aligned) vs Level 2 (Standard European comprehensive)
- ISO/TR 15608 Material Groupings (Groups 1 to 11) & Scope Matrix (Table 3 / Table 4)
- Butt Welds Qualified Thickness Range (Table 5 & Table 6)
- Qualified Outside Diameter Range (Table 7)
- Destructive & Non-Destructive Test Matrix (Table 1)
- Hardness Acceptance Limits (Table 2 / Vickers HV10)
- Specimen Cutting Quadrant & Geometry Layouts (Figure 1 & Figure 2)
"""

from typing import Dict, List, Any, Optional
import math


def _require_positive(value: Any, name: str) -> float:
    try:
        val = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} sayısal olmalıdır.")
    if not math.isfinite(val) or val <= 0:
        raise ValueError(f"{name} pozitif ve sonlu olmalıdır.")
    return val


# ---------------------------------------------------------------------------
# ISO/TR 15608 Material Groups
# ---------------------------------------------------------------------------
ISO15608_GROUPS: Dict[str, Dict[str, Any]] = {
    "1.1": {
        "group": "1.1",
        "description": "Karbon çelikleri (ReH <= 275 MPa)",
        "examples": ["S235JR", "S235J2", "P235GH", "St 37-2", "Grade A", "Grade B"],
        "min_yield_mpa": 235.0,
        "min_tensile_mpa": 360.0
    },
    "1.2": {
        "group": "1.2",
        "description": "Karbon-mangan çelikleri (275 < ReH <= 360 MPa)",
        "examples": ["S355JR", "S355J2", "P355GH", "P355NH", "SA-106 Gr. B", "SA-516 Gr. 70", "X52", "L360"],
        "min_yield_mpa": 355.0,
        "min_tensile_mpa": 490.0
    },
    "1.3": {
        "group": "1.3",
        "description": "Normalleştirilmiş ince taneli çelikler (ReH > 360 MPa)",
        "examples": ["S420N", "S420NL", "P420NH", "P460NH"],
        "min_yield_mpa": 420.0,
        "min_tensile_mpa": 520.0
    },
    "1.4": {
        "group": "1.4",
        "description": "Atmosferik korozyona dayanıklı / yüksek akmalı yapı çelikleri",
        "examples": ["S460N", "X65", "L450"],
        "min_yield_mpa": 460.0,
        "min_tensile_mpa": 540.0
    },
    "2.1": {
        "group": "2.1",
        "description": "Termomekanik haddelenmiş ince taneli çelikler (360 < ReH <= 460 MPa)",
        "examples": ["S420M", "S460M", "X65M", "X70", "L485"],
        "min_yield_mpa": 460.0,
        "min_tensile_mpa": 530.0
    },
    "2.2": {
        "group": "2.2",
        "description": "Termomekanik haddelenmiş yüksek dayanımlı çelikler (ReH > 460 MPa)",
        "examples": ["S500M", "X80", "L555"],
        "min_yield_mpa": 500.0,
        "min_tensile_mpa": 600.0
    },
    "3.1": {
        "group": "3.1",
        "description": "Su verilmiş ve temperlenmiş (QT) çelikler (ReH <= 690 MPa)",
        "examples": ["S690Q", "S690QL"],
        "min_yield_mpa": 690.0,
        "min_tensile_mpa": 770.0
    },
    "5.1": {
        "group": "5.1",
        "description": "Cr-Mo alaşımlı çelikler (0.75 <= Cr <= 1.5%, Mo <= 0.7%)",
        "examples": ["13CrMo4-5", "SA-335 P11", "SA-387 Gr. 11"],
        "min_yield_mpa": 290.0,
        "min_tensile_mpa": 440.0
    },
    "5.2": {
        "group": "5.2",
        "description": "Cr-Mo alaşımlı çelikler (1.5 < Cr <= 3.5%, Mo <= 1.2%)",
        "examples": ["10CrMo9-10", "SA-335 P22", "SA-387 Gr. 22"],
        "min_yield_mpa": 280.0,
        "min_tensile_mpa": 450.0
    },
    "6.4": {
        "group": "6.4",
        "description": "Yüksek vanadyumlu Cr-Mo-V çelikleri (9Cr-1Mo-V)",
        "examples": ["X10CrMoVNb9-1", "SA-335 P91"],
        "min_yield_mpa": 415.0,
        "min_tensile_mpa": 585.0
    },
    "8.1": {
        "group": "8.1",
        "description": "Östenitik paslanmaz çelikler (Cr <= 19%)",
        "examples": ["1.4301", "1.4307", "304", "304L", "1.4401", "1.4404", "316", "316L", "SA-312 TP304", "SA-312 TP316"],
        "min_yield_mpa": 205.0,
        "min_tensile_mpa": 515.0
    },
    "8.2": {
        "group": "8.2",
        "description": "Östenitik paslanmaz çelikler (Cr > 19%)",
        "examples": ["1.4845", "310S", "317L"],
        "min_yield_mpa": 215.0,
        "min_tensile_mpa": 530.0
    },
    "10.1": {
        "group": "10.1",
        "description": "Östenitik-ferritik paslanmaz çelikler (Standart Dupleks)",
        "examples": ["1.4462", "2205", "S31803", "S32205"],
        "min_yield_mpa": 450.0,
        "min_tensile_mpa": 680.0
    },
    "10.2": {
        "group": "10.2",
        "description": "Süper Dupleks paslanmaz çelikler",
        "examples": ["1.4410", "2507", "S32750"],
        "min_yield_mpa": 550.0,
        "min_tensile_mpa": 750.0
    }
}


def evaluate_iso15608_group(spec: str) -> Dict[str, Any]:
    """
    Malzeme spesifikasyonunu ISO/TR 15608 malzeme grubuna eşler.
    Eşleşme bulunamazsa varsayılan olarak Grup 1.2 (Karbon-Mangan Çeliği) atar.
    """
    spec_clean = (spec or "").strip().upper()

    # Exact or substring mapping rules
    if any(k in spec_clean for k in ["2507", "1.4410", "S32750"]):
        g_id = "10.2"
    elif any(k in spec_clean for k in ["2205", "1.4462", "S31803", "S32205"]):
        g_id = "10.1"
    elif any(k in spec_clean for k in ["310", "1.4845", "317"]):
        g_id = "8.2"
    elif any(k in spec_clean for k in ["304", "316", "1.4301", "1.4307", "1.4401", "1.4404", "TP304", "TP316", "SA-312"]):
        g_id = "8.1"
    elif any(k in spec_clean for k in ["P91", "9CR", "1.4903", "X10CRMOV"]):
        g_id = "6.4"
    elif any(k in spec_clean for k in ["P22", "10CRMO9", "2.25CR", "10CRMO9-10"]):
        g_id = "5.2"
    elif any(k in spec_clean for k in ["P11", "13CRMO4", "13CRMO4-5", "1CR-0.5MO"]):
        g_id = "5.1"
    elif any(k in spec_clean for k in ["S690", "690Q"]):
        g_id = "3.1"
    elif any(k in spec_clean for k in ["X80", "S500M", "L555"]):
        g_id = "2.2"
    elif any(k in spec_clean for k in ["X70", "S460M", "L485"]):
        g_id = "2.1"
    elif any(k in spec_clean for k in ["X65", "S460N", "L450"]):
        g_id = "1.4"
    elif any(k in spec_clean for k in ["S420", "P420"]):
        g_id = "1.3"
    elif any(k in spec_clean for k in ["S235", "P235", "ST 37", "GRADE A"]):
        g_id = "1.1"
    elif any(k in spec_clean for k in ["S355", "P355", "SA-106", "SA-516", "X52", "L360", "GRADE B", "X42"]):
        g_id = "1.2"
    else:
        g_id = "1.2"

    group_info = ISO15608_GROUPS.get(g_id, ISO15608_GROUPS["1.2"])
    return {
        "material_spec": spec,
        "iso15608_group": g_id,
        "description": group_info["description"],
        "min_yield_mpa": group_info["min_yield_mpa"],
        "min_tensile_mpa": group_info["min_tensile_mpa"]
    }


def evaluate_iso15614_material_scope(
    pqr_group: str,
    target_group: str,
    level: int = 2
) -> Dict[str, Any]:
    """
    EN ISO 15614-1 Tablo 3 ve Tablo 4 (Level 2) veya ASME QW-424 uyumlu (Level 1)
    ana malzeme nitelendirme kapsamını denetler.
    """
    pqr_clean = pqr_group.strip()
    target_clean = target_group.strip()

    if pqr_clean == target_clean:
        return {
            "is_qualified": True,
            "rule_basis": f"EN ISO 15614-1 Seviye {level}: Aynı ISO/TR 15608 grubu ({pqr_clean}) doğrudan kapsanır.",
            "pqr_group": pqr_clean,
            "target_group": target_clean
        }

    if level == 1:
        # Seviye 1: ASME Section IX QW-424 temelli (Grup 1 kendi içinde tüm grup 1'leri kapsar)
        pqr_main = pqr_clean.split(".")[0]
        target_main = target_clean.split(".")[0]
        if pqr_main == target_main and pqr_main in ["1", "8"]:
            return {
                "is_qualified": True,
                "rule_basis": f"EN ISO 15614-1 Seviye 1 (ASME QW-424 benzeri): Ana grup {pqr_main} alt grupları kapsar.",
                "pqr_group": pqr_clean,
                "target_group": target_clean
            }
        return {
            "is_qualified": False,
            "rule_basis": f"EN ISO 15614-1 Seviye 1: Grup {pqr_clean}, Grup {target_clean} malzemesini kapsamaz.",
            "pqr_group": pqr_clean,
            "target_group": target_clean
        }

    # Seviye 2 (EN ISO 15614-1 Tablo 3 / Tablo 4)
    # Grup 1 kuralı: 1.2 nitelendirilirse 1.2 ve 1.1 kapsanır. 1.3 nitelendirilirse 1.3, 1.2 ve 1.1 kapsanır.
    qualified = False
    details = ""

    if pqr_clean.startswith("1.") and target_clean.startswith("1."):
        pqr_sub = float(pqr_clean.split(".")[1])
        target_sub = float(target_clean.split(".")[1])
        if pqr_sub >= target_sub:
            qualified = True
            details = f"Tablo 3: Grup {pqr_clean} nitelendirmesi eşit ve daha düşük akma mukavemetli Grup {target_clean}'i kapsar."
        else:
            qualified = False
            details = f"Tablo 3: Grup {pqr_clean} daha yüksek mukavemetli Grup {target_clean}'i kapsayamaz!"

    elif pqr_clean.startswith("2.") and target_clean.startswith("1."):
        # Grup 2 nitelendirmesi Grup 1'i kapsar (Tablo 3)
        qualified = True
        details = f"Tablo 3: Termomekanik Grup {pqr_clean} nitelendirmesi Grup 1 çeliklerini kapsar."

    elif pqr_clean.startswith("3.") and (target_clean.startswith("1.") or target_clean.startswith("2.")):
        # Grup 3 nitelendirmesi Grup 1 ve Grup 2'yi kapsar
        qualified = True
        details = f"Tablo 3: Su verilmiş Grup {pqr_clean} nitelendirmesi Grup 1 ve Grup 2 çeliklerini kapsar."

    elif pqr_clean.startswith("8.") and target_clean.startswith("8."):
        if pqr_clean == "8.2" and target_clean == "8.1":
            qualified = True
            details = "Tablo 3: Grup 8.2 nitelendirmesi Grup 8.1'i kapsar."
        else:
            qualified = False
            details = f"Tablo 3: Grup {pqr_clean}, Grup {target_clean}'i kapsamaz."
    else:
        qualified = False
        details = f"Tablo 3: Grup {pqr_clean} ile Grup {target_clean} arasında çapraz nitelendirme izni yoktur."

    return {
        "is_qualified": qualified,
        "rule_basis": details,
        "pqr_group": pqr_clean,
        "target_group": target_clean
    }


# ---------------------------------------------------------------------------
# Thickness Qualification Range (Table 5 & Table 6)
# ---------------------------------------------------------------------------
def get_iso15614_thickness_range(
    t_mm: float,
    level: int = 2,
    is_multi_pass: bool = True,
    impact_tested: bool = False
) -> Dict[str, Any]:
    """
    EN ISO 15614-1 Alın Kaynakları için Nitelendirilen Et Kalınlığı Aralığı:
    - Seviye 1: Tablo 6 (ASME Section IX QW-451.1 ile uyumlu)
    - Seviye 2: Tablo 5 (Avrupa standart şartları, tek/çok pasolu ayrımı)
    """
    t = _require_positive(t_mm, "Et kalınlığı (t)")

    if level == 1:
        # Tablo 6: Seviye 1 Kalınlık Aralığı
        if t < 1.5:
            t_min = t
            t_max = 2.0 * t
        elif t < 10.0:
            t_min = 1.5
            t_max = 2.0 * t
        elif t < 19.0:
            t_min = 5.0
            t_max = 2.0 * t
        elif t < 38.0:
            t_min = 5.0
            t_max = 2.0 * t
        else:
            t_min = 5.0
            t_max = 200.0

        rule_text = "EN ISO 15614-1 Tablo 6 (Seviye 1 / ASME IX QW-451.1 uyumlu)"
        display = f"{round(t_min, 1)} - {round(t_max, 1)} mm"

        return {
            "level": 1,
            "tested_t_mm": t,
            "min_mm": round(t_min, 2),
            "max_mm": round(t_max, 2),
            "display": display,
            "rule_basis": rule_text,
            "is_multi_pass": is_multi_pass
        }

    # Seviye 2 (Tablo 5: Alın Kaynakları)
    if is_multi_pass:
        if t <= 3.0:
            t_min = 0.7 * t
            t_max = 2.0 * t
            rule_text = "EN ISO 15614-1 Tablo 5 (Seviye 2, t <= 3 mm, Çok Pasolu: 0.7t - 2.0t)"
        elif t <= 12.0:
            # Not b: Darbe tokluğu şart koşulduğunda alt limit 0.5t (min 3 mm değil)
            t_min = min(3.0, 0.5 * t) if impact_tested else 3.0
            t_max = 2.0 * t
            rule_text = (
                "EN ISO 15614-1 Tablo 5 (Seviye 2, 3 < t <= 12 mm, Çok Pasolu [Darbe Şartı]: 0.5t - 2.0t)"
                if impact_tested else
                "EN ISO 15614-1 Tablo 5 (Seviye 2, 3 < t <= 12 mm, Çok Pasolu: 3.0 mm - 2.0t)"
            )
        elif t <= 100.0:
            t_min = 0.5 * t
            t_max = 2.0 * t
            rule_text = "EN ISO 15614-1 Tablo 5 (Seviye 2, 12 < t <= 100 mm, Çok Pasolu: 0.5t - 2.0t)"
        else:
            t_min = 50.0
            t_max = 1.4 * t
            rule_text = "EN ISO 15614-1 Tablo 5 (Seviye 2, t > 100 mm, Çok Pasolu: 50 mm - 1.4t)"
    else:
        # Tek pasolu (Single-run)
        if t <= 3.0:
            t_min = 0.7 * t
            t_max = 1.3 * t
            rule_text = "EN ISO 15614-1 Tablo 5 (Seviye 2, t <= 3 mm, Tek Pasolu: 0.7t - 1.3t)"
        else:
            t_min = 0.8 * t
            t_max = 1.1 * t
            rule_text = "EN ISO 15614-1 Tablo 5 (Seviye 2, t > 3 mm, Tek Pasolu: 0.8t - 1.1t)"

    display = f"{round(t_min, 1)} - {round(t_max, 1)} mm"
    return {
        "level": 2,
        "tested_t_mm": t,
        "min_mm": round(t_min, 2),
        "max_mm": round(t_max, 2),
        "display": display,
        "rule_basis": rule_text,
        "is_multi_pass": is_multi_pass
    }


# ---------------------------------------------------------------------------
# Diameter Qualification Range (Table 7)
# ---------------------------------------------------------------------------
def get_iso15614_diameter_range(
    d_mm: float,
    level: int = 2,
    product_form: str = "pipe"
) -> Dict[str, Any]:
    """
    EN ISO 15614-1 Boru Dış Çapı Nitelendirme Kapsamı (Tablo 7).
    """
    if (product_form or "").lower() == "plate":
        return {
            "level": level,
            "product_form": "plate",
            "tested_d_mm": None,
            "min_mm": None,
            "max_mm": None,
            "display": "Uygulanmaz (Plaka Alın Kaynağı)",
            "rule_basis": "EN ISO 15614-1 Tablo 7: Plaka kaynağı genel boru kaynağını kapsamaz (D > 500 mm hariç)."
        }

    d = _require_positive(d_mm, "Boru dış çapı (D)")

    if level == 1:
        # Seviye 1: ASME benzeri çap kapsamı
        if d < 73.0:
            d_min = d
            rule_text = f"EN ISO 15614-1 Seviye 1: D < 73 mm için test edilen çap ({d} mm) ve üzeri kapsanır."
        else:
            d_min = 73.0
            rule_text = "EN ISO 15614-1 Seviye 1: D >= 73 mm için min. 73 mm ve üzeri tüm çaplar kapsanır."
        return {
            "level": 1,
            "product_form": "pipe",
            "tested_d_mm": d,
            "min_mm": round(d_min, 1),
            "max_mm": None,
            "display": f"≥ {round(d_min, 1)} mm",
            "rule_basis": rule_text
        }

    # Seviye 2 (Tablo 7: Borular ve branşmanlar)
    if d <= 25.0:
        d_min = 0.5 * d
        d_max = 2.0 * d
        display = f"{round(d_min, 1)} - {round(d_max, 1)} mm"
        rule_text = f"EN ISO 15614-1 Tablo 7 (Seviye 2, D <= 25 mm): 0.5D ({round(d_min, 1)} mm) ile 2.0D ({round(d_max, 1)} mm) arası."
    else:
        d_min = max(25.0, 0.5 * d)
        d_max = None
        display = f"≥ {round(d_min, 1)} mm ve Plakalar"
        rule_text = "EN ISO 15614-1 Tablo 7 (Seviye 2, D > 25 mm): >= 0.5D (min. 25 mm) ve tüm plakalar kapsanır."

    return {
        "level": 2,
        "product_form": "pipe",
        "tested_d_mm": d,
        "min_mm": round(d_min, 1),
        "max_mm": round(d_max, 1) if d_max else None,
        "display": display,
        "rule_basis": rule_text
    }


# ---------------------------------------------------------------------------
# Test Requirements & Specimen Counts (Table 1 & Table 2)
# ---------------------------------------------------------------------------
def get_iso15614_test_specimens_and_range(
    coupon_thickness_t_mm: float,
    pipe_od_mm: Optional[float] = None,
    product_form: str = "pipe",
    level: int = 2,
    material_group: str = "1.2",
    impact_testing_required: Optional[bool] = None,
    is_multi_pass: bool = True,
    is_sour: bool = False,
    pwht_applied: bool = False,
    is_fillet: bool = False,
) -> Dict[str, Any]:
    """
    EN ISO 15614-1 Tablo 1 Test Matrisi ve Nitelendirme Kapsamı:
    - Çekme Deneyi: 2 adet (ISO 4136)
    - Eğme Deneyi: 4 adet (ISO 5173 - t < 12 mm ise 2 yüz + 2 kök, t >= 12 mm ise 4 yan)
    - Darbe Deneyi (Charpy V): Seviye 2'de t >= 12 mm ise veya tasarım şart koşarsa zorunlu (ISO 9016, 3 WM + 3 HAZ)
    - Sertlik Deneyi (HV10): Seviye 2'de Grup 1-6, 9, 10 için zorunlu (ISO 9015-1)
    - Makroskopik Muayene: 1 adet (ISO 17639)
    - NDT: VT %100, RT/UT %100, PT/MT %100
    """
    t = _require_positive(coupon_thickness_t_mm, "Kupon et kalınlığı (t)")
    is_pipe = (product_form or "").lower() == "pipe"
    od = _require_positive(pipe_od_mm, "Boru dış çapı (D)") if is_pipe and pipe_od_mm else (219.1 if is_pipe else None)

    # 1. Destructive Specimen Breakdown
    if is_fillet:
        # EN ISO 15614-1 Tablo 2: Köşe kaynağında (T-birleştirme) çekme, eğme ve darbe testi yoktur;
        # 2 adet makroskopik muayene (ISO 17639) + Seviye 2'de 1 adet sertlik (ISO 9015-1) zorunludur.
        tensile_count = 0
        root_bend_count = 0
        face_bend_count = 0
        side_bend_count = 0
        needs_impact = False
        charpy_count = 0
        hardness_count = 1 if level == 2 else 0
        macro_count = 2
    else:
        tensile_count = 2

        use_side_bends = t >= 12.0
        if use_side_bends:
            root_bend_count = 0
            face_bend_count = 0
            side_bend_count = 4
        else:
            root_bend_count = 2
            face_bend_count = 2
            side_bend_count = 0

        # Impact Testing logic:
        # Level 2 requires impact testing if t >= 12 mm for impact-rated parent steels,
        # OR if specified by design code (or user impact_testing_required = True).
        needs_impact = False
        if impact_testing_required is True:
            needs_impact = True
        elif impact_testing_required is False:
            needs_impact = False
        else:
            # Auto evaluation: Level 2 default for t >= 12 mm or toughness groups
            if level == 2 and t >= 12.0:
                needs_impact = True
            elif level == 2 and material_group in ["1.2", "1.3", "1.4", "2.1", "2.2", "3.1", "10.1", "10.2"]:
                needs_impact = True

        charpy_count = 6 if needs_impact else 0  # 3 weld metal + 3 HAZ
        hardness_count = 1 if level == 2 else 0
        macro_count = 1

    total_destructive = (
        tensile_count +
        root_bend_count +
        face_bend_count +
        side_bend_count +
        charpy_count +
        hardness_count +
        macro_count
    )

    # Hardness Limits (Table 2)
    max_hv = 380.0
    if is_sour:
        max_hv = 250.0  # ISO 15156 / NACE MR0175
    elif pwht_applied:
        max_hv = 320.0 if material_group.startswith("1.") or material_group.startswith("2.") else 350.0
    else:
        if material_group.startswith("3.") or material_group.startswith("6."):
            max_hv = 450.0
        else:
            max_hv = 380.0

    # Qualified ranges
    t_range = get_iso15614_thickness_range(t, level=level, is_multi_pass=is_multi_pass, impact_tested=needs_impact)
    d_range = get_iso15614_diameter_range(od if od else 0.0, level=level, product_form=product_form)

    # Specimen Cutting Layout Coordinates
    layout_coords = generate_iso15614_specimen_locations(
        coupon_thickness_t_mm=t,
        pipe_od_mm=od,
        product_form=product_form,
        level=level,
        impact_required=needs_impact,
        is_fillet=is_fillet,
    )

    if is_fillet:
        notes = [
            f"EN ISO 15614-1:2017+A1:2019 Tablo 2 (Köşe Kaynağı — Seviye {level}): Çekme, eğme ve darbe testi uygulanmaz; 2 adet makro kesit (ISO 17639) zorunludur.",
        ]
    else:
        notes = [
            f"EN ISO 15614-1:2017+A1:2019 Seviye {level} Kalifikasyon Kapsamı.",
            "Çekme Testi: ISO 4136 uyarınca 2 adet enine çekme numunesi gereklidir (Rm >= Rm,min).",
            f"Eğme Testi: ISO 5173 uyarınca {'4 adet yan eğme (t >= 12 mm)' if use_side_bends else '2 kök + 2 yüz eğme (t < 12 mm)'} gereklidir. Mandrel çapı d = 4t.",
        ]
        if needs_impact:
            notes.append(
                "Darbe Testi: ISO 9016 / ISO 148-1 uyarınca 3 adet kaynak metali + 3 adet ITAB olmak üzere 6 adet Charpy V-çentik numunesi zorunludur (Ortalama min. 27 J)."
            )
    if level == 2:
        notes.append(
            f"Sertlik ve Makro: ISO 9015-1 uyarınca Vickers HV10 sertlik taraması (Maks: {int(max_hv)} HV10) ve ISO 17639 makroskopik inceleme zorunludur."
        )

    counts_dict = {
        "tensile": tensile_count,
        "root_bend": root_bend_count,
        "face_bend": face_bend_count,
        "side_bend": side_bend_count,
        "charpy_cvn": charpy_count,
        "charpy_weld_metal": 3 if needs_impact else 0,
        "charpy_haz": 3 if needs_impact else 0,
        "hardness": hardness_count,
        "macro": macro_count,
        "macro_hardness": macro_count + hardness_count,
        "total_destructive": total_destructive
    }

    return {
        "standard": f"EN ISO 15614-1 (Level {level})",
        "level": level,
        "product_form": product_form,
        "coupon_thickness_t_mm": t,
        "pipe_od_mm": od,
        "material_group": material_group,
        "impact_testing_required": needs_impact,
        "pwht_applied": pwht_applied,
        "is_sour": is_sour,
        "max_hardness_hv10": max_hv,
        "specimen_counts": counts_dict,
        "specimens": counts_dict,
        "total_destructive_count": total_destructive,
        "ndt_requirements": {
            "visual_testing_vt": "100% (EN ISO 17637)",
            "radiographic_rt_or_ut": "100% (EN ISO 17636 / EN ISO 17640)",
            "surface_crack_pt_or_mt": "100% (EN ISO 3452-1 / EN ISO 17638)"
        },
        "qualified_thickness_range": t_range,
        "qualified_diameter_range": d_range,
        "layout_coordinates": layout_coords,
        "notes": notes
    }


# ---------------------------------------------------------------------------
# 2D/3D Specimen Layout Locations (Figure 1 & Figure 2)
# ---------------------------------------------------------------------------
def generate_iso15614_specimen_locations(
    coupon_thickness_t_mm: float,
    pipe_od_mm: Optional[float] = None,
    product_form: str = "pipe",
    level: int = 2,
    impact_required: bool = False,
    is_fillet: bool = False,
) -> List[Dict[str, Any]]:
    """
    EN ISO 15614-1 Şekil 1 (Plaka), Şekil 2 (Boru Alın) ve Şekil 3/4 (Köşe) numune kesim lokasyonları.
    """
    t = float(coupon_thickness_t_mm)
    use_side = t >= 12.0
    bend_w = 10.0 if use_side else min(30.0, max(20.0, 1.5 * t))
    macro_label = "Macro & Hardness" if level == 2 else "Macro (ISO 17639)"

    locations: List[Dict[str, Any]] = []

    if is_fillet:
        if (product_form or "").lower() == "plate":
            locations = [
                {
                    "id": "ISO-PL-DISC1",
                    "type": "Discard (Atık Giriş)",
                    "shape_type": "discard",
                    "standard_ref": "EN ISO 15614-1 Şekil 3",
                    "clock": "Üst Kenar",
                    "angle_deg": 0,
                    "color": "#64748b",
                    "dimensions": {"length_mm": 150.0, "width_mm": 25.0, "thickness_mm": t, "reduced_width_mm": 25.0, "display_str": f"150 × 25 × {t} mm (Atık)"},
                    "test_purpose": "Kupon Başlangıç Atık Kesiti.",
                    "acceptance_criteria": "Test edilmez.",
                    "extraction_location": "Plaka üst kenarı",
                },
                {
                    "id": "ISO-PL-MAC1",
                    "type": "Macro Examination 1 (ISO 17639)",
                    "shape_type": "macro_hardness",
                    "standard_ref": "EN ISO 17639 / Şekil 3",
                    "clock": "Üst-Orta",
                    "angle_deg": 0,
                    "color": "#ec4899",
                    "dimensions": {"length_mm": 50.0, "width_mm": 30.0, "thickness_mm": t, "reduced_width_mm": 30.0, "display_str": f"50 × 30 × {t} mm (Makro)"},
                    "test_purpose": "Köşe Kaynağı Makro Muayenesi (1/2) — Kök nüfuziyeti ve boyun kalınlığı.",
                    "acceptance_criteria": "Çatlak yok; tam kök füzyonu.",
                    "extraction_location": "Plaka köşe dikişi üst-orta kesit",
                },
            ]
            if level == 2:
                locations.append({
                    "id": "ISO-PL-HV",
                    "type": "Hardness Survey (HV10 — ISO 9015-1)",
                    "shape_type": "macro_hardness",
                    "standard_ref": "EN ISO 9015-1 / Şekil 3",
                    "clock": "Merkez",
                    "angle_deg": 0,
                    "color": "#f59e0b",
                    "dimensions": {"length_mm": 50.0, "width_mm": 30.0, "thickness_mm": t, "reduced_width_mm": 30.0, "display_str": f"50 × 30 × {t} mm (HV10)"},
                    "test_purpose": "Vickers HV10 Sertlik Taraması (WM, HAZ, BM).",
                    "acceptance_criteria": "Sertlik <= Tablo 2 sınırları.",
                    "extraction_location": "Plaka köşe dikişi merkez kesiti",
                })
            locations.extend([
                {
                    "id": "ISO-PL-MAC2",
                    "type": "Macro Examination 2 (ISO 17639)",
                    "shape_type": "macro_hardness",
                    "standard_ref": "EN ISO 17639 / Şekil 3",
                    "clock": "Alt-Orta",
                    "angle_deg": 0,
                    "color": "#ec4899",
                    "dimensions": {"length_mm": 50.0, "width_mm": 30.0, "thickness_mm": t, "reduced_width_mm": 30.0, "display_str": f"50 × 30 × {t} mm (Makro)"},
                    "test_purpose": "Köşe Kaynağı Makro Muayenesi (2/2).",
                    "acceptance_criteria": "Çatlak yok; tam kök füzyonu.",
                    "extraction_location": "Plaka köşe dikişi alt-orta kesit",
                },
                {
                    "id": "ISO-PL-DISC2",
                    "type": "Discard (Atık Çıkış)",
                    "shape_type": "discard",
                    "standard_ref": "EN ISO 15614-1 Şekil 3",
                    "clock": "Alt Kenar",
                    "angle_deg": 0,
                    "color": "#64748b",
                    "dimensions": {"length_mm": 150.0, "width_mm": 25.0, "thickness_mm": t, "reduced_width_mm": 25.0, "display_str": f"150 × 25 × {t} mm (Atık)"},
                    "test_purpose": "Kupon Bitiş Atık Kesiti.",
                    "acceptance_criteria": "Test edilmez.",
                    "extraction_location": "Plaka alt kenarı",
                },
            ])
        else:
            locations = [
                {
                    "id": "ISO-PF-MAC1",
                    "type": "Macro Examination 1 (12:00)",
                    "shape_type": "macro_hardness",
                    "standard_ref": "EN ISO 17639 / Şekil 4",
                    "clock": "12:00",
                    "angle_deg": 0,
                    "color": "#ec4899",
                    "dimensions": {"length_mm": 40.0, "width_mm": 25.0, "thickness_mm": t, "reduced_width_mm": 25.0, "display_str": f"40 × 25 × {t} mm (Makro)"},
                    "test_purpose": "Boru Köşe Kaynağı Makro Muayenesi (1/2) — Saat 12:00.",
                    "acceptance_criteria": "Çatlak yok; tam kök nüfuziyeti.",
                    "extraction_location": "Saat 12:00 (0°) — Tepe kadran",
                },
                {
                    "id": "ISO-PF-MAC2",
                    "type": "Macro Examination 2 (06:00)",
                    "shape_type": "macro_hardness",
                    "standard_ref": "EN ISO 17639 / Şekil 4",
                    "clock": "06:00",
                    "angle_deg": 180,
                    "color": "#ec4899",
                    "dimensions": {"length_mm": 40.0, "width_mm": 25.0, "thickness_mm": t, "reduced_width_mm": 25.0, "display_str": f"40 × 25 × {t} mm (Makro)"},
                    "test_purpose": "Boru Köşe Kaynağı Makro Muayenesi (2/2) — Saat 06:00 karşı kadran.",
                    "acceptance_criteria": "Çatlak yok; tam kök nüfuziyeti.",
                    "extraction_location": "Saat 06:00 (180°) — Dip kadran",
                },
            ]
            if level == 2:
                locations.append({
                    "id": "ISO-PF-HV",
                    "type": "Hardness Survey (HV10 — 03:00)",
                    "shape_type": "macro_hardness",
                    "standard_ref": "EN ISO 9015-1 / Şekil 4",
                    "clock": "03:00",
                    "angle_deg": 90,
                    "color": "#f59e0b",
                    "dimensions": {"length_mm": 40.0, "width_mm": 25.0, "thickness_mm": t, "reduced_width_mm": 25.0, "display_str": f"40 × 25 × {t} mm (HV10)"},
                    "test_purpose": "Vickers HV10 Sertlik Taraması (WM, HAZ, BM).",
                    "acceptance_criteria": "Sertlik <= Tablo 2 limitleri.",
                    "extraction_location": "Saat 03:00 (90°) — Dikey yan kadran",
                })
        return locations

    if (product_form or "").lower() == "plate":
        # Şekil 1: Plaka Numune Yerleşimi
        locations = [
            {
                "id": "ISO-PL-DISC1",
                "type": "Discard (Atık Giriş)",
                "shape_type": "discard",
                "standard_ref": "EN ISO 15614-1 Şekil 1",
                "clock": "Üst Kenar",
                "angle_deg": 0,
                "color": "#64748b",
                "dimensions": {"length_mm": 150.0, "width_mm": 25.0, "thickness_mm": t, "reduced_width_mm": 25.0, "display_str": f"150 × 25 × {t} mm (Atık)"},
                "test_purpose": "Kupon Başlangıç Atık Kesiti - Krater ve başlangıç kusurları elenir.",
                "acceptance_criteria": "Test edilmez, hurdaya ayrılır.",
                "extraction_location": "Plaka üst kenarından ilk 25 mm"
            },
            {
                "id": "ISO-PL-T1",
                "type": "Tensile 1 (Enine Çekme)",
                "shape_type": "tensile",
                "standard_ref": "EN ISO 4136 / Şekil 1",
                "clock": "Üst Kadran",
                "angle_deg": 0,
                "color": "#10b981",
                "dimensions": {"length_mm": 250.0, "width_mm": 35.0, "reduced_width_mm": 25.0, "thickness_mm": t, "corner_radius_mm": 25.0, "display_str": f"250 × 25 × {t} mm"},
                "test_purpose": "Enine Çekme Testi (ISO 4136) - Akma ve kopma mukavemeti tayini.",
                "acceptance_criteria": "Kopma mukavemeti ana metal minimum şartını sağlamalıdır (Rm >= Rm,min).",
                "extraction_location": "Plaka dikişine dik, üst çeyrek kesit"
            },
            {
                "id": "ISO-PL-B1",
                "type": "Side Bend 1" if use_side else "Root Bend 1",
                "shape_type": "side_bend" if use_side else "root_bend",
                "standard_ref": "EN ISO 5173 / Şekil 1",
                "clock": "Üst-Orta",
                "angle_deg": 0,
                "color": "#3b82f6",
                "dimensions": {"length_mm": 150.0, "width_mm": bend_w, "thickness_mm": t, "reduced_width_mm": bend_w, "corner_radius_mm": 3.0, "display_str": f"150 × {bend_w} × {t} mm"},
                "test_purpose": "Enine Eğme Testi (ISO 5173) - Yan/Kök füzyon kusurları kontrolü.",
                "acceptance_criteria": "180° mandrel bükmede kusur boyutu <= 3.0 mm olmalıdır.",
                "extraction_location": "Plaka dikişine dik, üst-orta bölge"
            },
            {
                "id": "ISO-PL-B2",
                "type": "Side Bend 2" if use_side else "Face Bend 1",
                "shape_type": "side_bend" if use_side else "face_bend",
                "standard_ref": "EN ISO 5173 / Şekil 1",
                "clock": "Orta Kesit",
                "angle_deg": 0,
                "color": "#6366f1",
                "dimensions": {"length_mm": 150.0, "width_mm": bend_w, "thickness_mm": t, "reduced_width_mm": bend_w, "corner_radius_mm": 3.0, "display_str": f"150 × {bend_w} × {t} mm"},
                "test_purpose": "Enine Eğme Testi (ISO 5173) - Yüzey füzyon ve yan süreksizlik kontrolü.",
                "acceptance_criteria": "180° mandrel bükmede kusur boyutu <= 3.0 mm olmalıdır.",
                "extraction_location": "Plaka dikişine dik, orta kesit"
            },
            {
                "id": "ISO-PL-MACRO",
                "type": macro_label,
                "shape_type": "macro_hardness",
                "standard_ref": "EN ISO 17639 / ISO 9015-1" if level == 2 else "EN ISO 17639",
                "clock": "Merkez",
                "angle_deg": 0,
                "color": "#ec4899",
                "dimensions": {"length_mm": 50.0, "width_mm": 30.0, "thickness_mm": t, "reduced_width_mm": 30.0, "display_str": f"50 × 30 × {t} mm"},
                "test_purpose": "Makroskopik İnceleme ve Vickers HV10 Sertlik Taraması.",
                "acceptance_criteria": "Tam ergime, çatlak yokluğu ve sertlik <= Tablo 2 sınırları.",
                "extraction_location": "Plaka kuponu tam merkez enine kesiti"
            }
        ]

        if impact_required:
            locations.extend([
                {
                    "id": "ISO-PL-CVN1",
                    "type": "Charpy CVN Set (Kaynak Metali)",
                    "shape_type": "charpy_cvn",
                    "standard_ref": "EN ISO 9016 / ISO 148-1",
                    "clock": "Dikiş Ekseni",
                    "angle_deg": 0,
                    "color": "#f59e0b",
                    "dimensions": {"length_mm": 55.0, "width_mm": 10.0, "thickness_mm": min(10.0, t), "reduced_width_mm": 10.0, "display_str": f"55 × 10 × {min(10.0, t):.1f} mm"},
                    "test_purpose": "Kaynak Metali Çentik Darbe Tokluğu Testi (3 numune ortalaması).",
                    "acceptance_criteria": "Ortalama min. 27 J, hiçbir münferit değer < 19 J olmamalıdır.",
                    "extraction_location": "Kaynak metali ekseni (VWT)"
                },
                {
                    "id": "ISO-PL-CVN2",
                    "type": "Charpy CVN Set (ITAB / HAZ)",
                    "shape_type": "charpy_cvn",
                    "standard_ref": "EN ISO 9016 / ISO 148-1",
                    "clock": "ITAB Ekseni",
                    "angle_deg": 0,
                    "color": "#f59e0b",
                    "dimensions": {"length_mm": 55.0, "width_mm": 10.0, "thickness_mm": min(10.0, t), "reduced_width_mm": 10.0, "display_str": f"55 × 10 × {min(10.0, t):.1f} mm"},
                    "test_purpose": "ITAB Çentik Darbe Tokluğu Testi (3 numune ortalaması).",
                    "acceptance_criteria": "Ortalama min. 27 J, hiçbir münferit değer < 19 J olmamalıdır.",
                    "extraction_location": "Ergime sınırı + 1 mm (VHT)"
                }
            ])

        locations.extend([
            {
                "id": "ISO-PL-B3",
                "type": "Side Bend 3" if use_side else "Root Bend 2",
                "shape_type": "side_bend" if use_side else "root_bend",
                "standard_ref": "EN ISO 5173 / Şekil 1",
                "clock": "Alt-Orta",
                "angle_deg": 0,
                "color": "#3b82f6",
                "dimensions": {"length_mm": 150.0, "width_mm": bend_w, "thickness_mm": t, "reduced_width_mm": bend_w, "corner_radius_mm": 3.0, "display_str": f"150 × {bend_w} × {t} mm"},
                "test_purpose": "Enine Eğme Testi (ISO 5173) - İkinci kök/yan kontrolü.",
                "acceptance_criteria": "180° bükmede kusur <= 3.0 mm.",
                "extraction_location": "Plaka alt-orta bölge"
            },
            {
                "id": "ISO-PL-B4",
                "type": "Side Bend 4" if use_side else "Face Bend 2",
                "shape_type": "side_bend" if use_side else "face_bend",
                "standard_ref": "EN ISO 5173 / Şekil 1",
                "clock": "Alt Kadran",
                "angle_deg": 0,
                "color": "#6366f1",
                "dimensions": {"length_mm": 150.0, "width_mm": bend_w, "thickness_mm": t, "reduced_width_mm": bend_w, "corner_radius_mm": 3.0, "display_str": f"150 × {bend_w} × {t} mm"},
                "test_purpose": "Enine Eğme Testi (ISO 5173) - İkinci yüzey/yan kontrolü.",
                "acceptance_criteria": "180° bükmede kusur <= 3.0 mm.",
                "extraction_location": "Plaka alt çeyrek"
            },
            {
                "id": "ISO-PL-T2",
                "type": "Tensile 2 (Enine Çekme)",
                "shape_type": "tensile",
                "standard_ref": "EN ISO 4136 / Şekil 1",
                "clock": "Alt Kesit",
                "angle_deg": 0,
                "color": "#10b981",
                "dimensions": {"length_mm": 250.0, "width_mm": 35.0, "reduced_width_mm": 25.0, "thickness_mm": t, "corner_radius_mm": 25.0, "display_str": f"250 × 25 × {t} mm"},
                "test_purpose": "Enine Çekme Testi (ISO 4136) - Doğrulayıcı ikinci çekme deneyi.",
                "acceptance_criteria": "Rm >= Rm,min.",
                "extraction_location": "Plaka alt kesit"
            },
            {
                "id": "ISO-PL-DISC2",
                "type": "Discard (Atık Çıkış)",
                "shape_type": "discard",
                "standard_ref": "EN ISO 15614-1 Şekil 1",
                "clock": "Alt Kenar",
                "angle_deg": 0,
                "color": "#64748b",
                "dimensions": {"length_mm": 150.0, "width_mm": 25.0, "thickness_mm": t, "reduced_width_mm": 25.0, "display_str": f"150 × 25 × {t} mm (Atık)"},
                "test_purpose": "Kupon Bitiş Atık Kesiti.",
                "acceptance_criteria": "Test edilmez, hurdaya ayrılır.",
                "extraction_location": "Plaka alt kenarından min. 25 mm"
            }
        ])

    else:
        # Şekil 2: Boru Numune Yerleşimi (Saat Kadranı ve Açılar)
        locations = [
            {
                "id": "ISO-P-T1",
                "type": "Tensile 1 (Enine Çekme)",
                "shape_type": "tensile",
                "standard_ref": "EN ISO 4136 / Şekil 2",
                "angle_deg": 45,
                "clock": "01:30",
                "color": "#10b981",
                "dimensions": {"length_mm": 250.0, "width_mm": 30.0, "reduced_width_mm": 20.0, "thickness_mm": t, "corner_radius_mm": 25.0, "display_str": f"250 × 20 × {t} mm"},
                "test_purpose": "Enine Çekme Deneyi (ISO 4136) - Üst sağ kadran mukavemeti.",
                "acceptance_criteria": "Rm >= Rm,min.",
                "extraction_location": "Saat 01:30 (45°) - Üst sağ çeyrek"
            },
            {
                "id": "ISO-P-B1",
                "type": "Side Bend 1" if use_side else "Root Bend 1",
                "shape_type": "side_bend" if use_side else "root_bend",
                "standard_ref": "EN ISO 5173 / Şekil 2",
                "angle_deg": 90,
                "clock": "03:00",
                "color": "#3b82f6",
                "dimensions": {"length_mm": 150.0, "width_mm": bend_w, "thickness_mm": t, "reduced_width_mm": bend_w, "corner_radius_mm": 3.0, "display_str": f"150 × {bend_w} × {t} mm"},
                "test_purpose": "Eğme Deneyi (ISO 5173) - Yatay sağ kök/yan füzyon kontrolü.",
                "acceptance_criteria": "180° bükmede kusur <= 3.0 mm.",
                "extraction_location": "Saat 03:00 (90°) - Yatay sağ kadran"
            },
            {
                "id": "ISO-P-MACRO",
                "type": macro_label,
                "shape_type": "macro_hardness",
                "standard_ref": "EN ISO 17639 / ISO 9015-1" if level == 2 else "EN ISO 17639",
                "angle_deg": 135,
                "clock": "04:30",
                "color": "#ec4899",
                "dimensions": {"length_mm": 40.0, "width_mm": 25.0, "thickness_mm": t, "reduced_width_mm": 25.0, "display_str": f"40 × 25 × {t} mm"},
                "test_purpose": "Makro İnceleme ve Sertlik Taraması (HV10)." if level == 2 else "Makroskopik İnceleme (ISO 17639).",
                "acceptance_criteria": "Kusursuz füzyon, sertlik <= Tablo 2 limitleri." if level == 2 else "Kusursuz ergime ve tam nüfuziyet.",
                "extraction_location": "Saat 04:30 (135°) - Alt sağ kadran"
            },
            {
                "id": "ISO-P-B2",
                "type": "Side Bend 2" if use_side else "Face Bend 1",
                "shape_type": "side_bend" if use_side else "face_bend",
                "standard_ref": "EN ISO 5173 / Şekil 2",
                "angle_deg": 150,
                "clock": "05:00",
                "color": "#6366f1",
                "dimensions": {"length_mm": 150.0, "width_mm": bend_w, "thickness_mm": t, "reduced_width_mm": bend_w, "corner_radius_mm": 3.0, "display_str": f"150 × {bend_w} × {t} mm"},
                "test_purpose": "Eğme Deneyi (ISO 5173) - Alt sağ yüzey/yan füzyon kontrolü.",
                "acceptance_criteria": "180° bükmede kusur <= 3.0 mm.",
                "extraction_location": "Saat 05:00 (150°) - Alt sağ kadran"
            },
            {
                "id": "ISO-P-T2",
                "type": "Tensile 2 (Enine Çekme)",
                "shape_type": "tensile",
                "standard_ref": "EN ISO 4136 / Şekil 2",
                "angle_deg": 225,
                "clock": "07:30",
                "color": "#10b981",
                "dimensions": {"length_mm": 250.0, "width_mm": 30.0, "reduced_width_mm": 20.0, "thickness_mm": t, "corner_radius_mm": 25.0, "display_str": f"250 × 20 × {t} mm"},
                "test_purpose": "Enine Çekme Deneyi (ISO 4136) - Alt sol kadran mukavemeti.",
                "acceptance_criteria": "Rm >= Rm,min.",
                "extraction_location": "Saat 07:30 (225°) - Alt sol çeyrek"
            },
            {
                "id": "ISO-P-B3",
                "type": "Side Bend 3" if use_side else "Root Bend 2",
                "shape_type": "side_bend" if use_side else "root_bend",
                "standard_ref": "EN ISO 5173 / Şekil 2",
                "angle_deg": 270,
                "clock": "09:00",
                "color": "#3b82f6",
                "dimensions": {"length_mm": 150.0, "width_mm": bend_w, "thickness_mm": t, "reduced_width_mm": bend_w, "corner_radius_mm": 3.0, "display_str": f"150 × {bend_w} × {t} mm"},
                "test_purpose": "Eğme Deneyi (ISO 5173) - Yatay sol kök/yan kontrolü (B1 karşısı).",
                "acceptance_criteria": "180° bükmede kusur <= 3.0 mm.",
                "extraction_location": "Saat 09:00 (270°) - Yatay sol kadran"
            },
            {
                "id": "ISO-P-B4",
                "type": "Side Bend 4" if use_side else "Face Bend 2",
                "shape_type": "side_bend" if use_side else "face_bend",
                "standard_ref": "EN ISO 5173 / Şekil 2",
                "angle_deg": 330,
                "clock": "11:00",
                "color": "#6366f1",
                "dimensions": {"length_mm": 150.0, "width_mm": bend_w, "thickness_mm": t, "reduced_width_mm": bend_w, "corner_radius_mm": 3.0, "display_str": f"150 × {bend_w} × {t} mm"},
                "test_purpose": "Eğme Deneyi (ISO 5173) - Üst sol yüzey/yan kontrolü (B2 karşısı).",
                "acceptance_criteria": "180° bükmede kusur <= 3.0 mm.",
                "extraction_location": "Saat 11:00 (330°) - Üst sol kadran"
            }
        ]

        if impact_required:
            locations.extend([
                {
                    "id": "ISO-P-CVN1",
                    "type": "Charpy CVN Set (Kaynak Metali)",
                    "shape_type": "charpy_cvn",
                    "standard_ref": "EN ISO 9016 / ISO 148-1",
                    "angle_deg": 180,
                    "clock": "06:00",
                    "color": "#f59e0b",
                    "dimensions": {"length_mm": 55.0, "width_mm": 10.0, "thickness_mm": min(10.0, t), "reduced_width_mm": 10.0, "display_str": f"55 × 10 × {min(10.0, t):.1f} mm"},
                    "test_purpose": "Kaynak Metali Darbe Tokluğu (Saat 06:00 alt pozisyon, 3 numune).",
                    "acceptance_criteria": "Ortalama min. 27 J.",
                    "extraction_location": "Saat 06:00 (180°) - Dikiş alt tepe noktası"
                },
                {
                    "id": "ISO-P-CVN2",
                    "type": "Charpy CVN Set (ITAB / HAZ)",
                    "shape_type": "charpy_cvn",
                    "standard_ref": "EN ISO 9016 / ISO 148-1",
                    "angle_deg": 0,
                    "clock": "12:00",
                    "color": "#f59e0b",
                    "dimensions": {"length_mm": 55.0, "width_mm": 10.0, "thickness_mm": min(10.0, t), "reduced_width_mm": 10.0, "display_str": f"55 × 10 × {min(10.0, t):.1f} mm"},
                    "test_purpose": "ITAB Darbe Tokluğu (Saat 12:00 üst karşı kadran, ergime sınırı + 1 mm, 3 numune).",
                    "acceptance_criteria": "Ortalama min. 27 J.",
                    "extraction_location": "Saat 12:00 (0°) - Üst kadran ITAB hattı"
                }
            ])

    return locations


# ---------------------------------------------------------------------------
# Destructive Test Acceptance Evaluation
# ---------------------------------------------------------------------------
def evaluate_iso15614_test_result(
    test_type: str,
    measured_val: float,
    material_group: str = "1.2",
    specimen_thickness_mm: Optional[float] = None,
    pwht_applied: bool = False,
    is_sour: bool = False
) -> Dict[str, Any]:
    """
    EN ISO 15614-1 Tahribatlı Deney Kabul Kriterleri Değerlendirmesi.
    """
    t_type = (test_type or "").strip().lower()

    if t_type == "tensile":
        group_info = ISO15608_GROUPS.get(material_group, ISO15608_GROUPS["1.2"])
        rm_min = float(group_info["min_tensile_mpa"])
        is_pass = measured_val >= rm_min
        return {
            "test_type": "tensile",
            "status": "PASS" if is_pass else "FAIL",
            "measured_val": measured_val,
            "threshold_mpa": rm_min,
            "unit": "MPa",
            "evaluation_note": (
                f"KABUL: Ölçülen çekme mukavemeti ({measured_val} MPa) >= ISO/TR 15608 Grup {material_group} "
                f"minimum çekme mukavemeti ({rm_min} MPa). EN ISO 4136 / EN ISO 15614-1 şartı sağlandı."
                if is_pass else
                f"RED: Ölçülen çekme mukavemeti ({measured_val} MPa) < ISO/TR 15608 Grup {material_group} "
                f"minimum şartı ({rm_min} MPa)! EN ISO 15614-1 uyarınca RED."
            )
        }

    elif t_type in ["bend", "root_bend", "face_bend", "side_bend"]:
        # ISO 5173 / ISO 15614-1 §7.4.3: 180° bükme sonrası herhangi bir yönde kusur boyutu <= 3.0 mm
        limit = 3.0
        is_pass = measured_val <= limit
        return {
            "test_type": test_type,
            "status": "PASS" if is_pass else "FAIL",
            "measured_val": measured_val,
            "threshold": limit,
            "unit": "mm",
            "evaluation_note": (
                f"KABUL: Eğme testi süreksizlik boyutu ({measured_val} mm) <= {limit} mm limitindedir. "
                "EN ISO 5173 / EN ISO 15614-1 kabul kriteri sağlandı."
                if is_pass else
                f"RED: Eğme testi kusur boyutu ({measured_val} mm) izin verilen maks. {limit} mm sınırını aşmıştır! "
                "EN ISO 15614-1 uyarınca RED."
            )
        }

    elif t_type in ["charpy", "impact", "cvn", "charpy_v_notch"]:
        base_min = 27.0  # Joule
        is_pass = measured_val >= base_min
        return {
            "test_type": "charpy",
            "status": "PASS" if is_pass else "FAIL",
            "measured_val": measured_val,
            "threshold": base_min,
            "unit": "Joule",
            "evaluation_note": (
                f"KABUL: Charpy darbe enerjisi ({measured_val} J) >= zorunlu ortalama {base_min} J. "
                "EN ISO 9016 / ISO 148-1 tokluk şartı sağlandı."
                if is_pass else
                f"RED: Charpy darbe enerjisi ({measured_val} J) < minimum {base_min} J! "
                "EN ISO 15614-1 uyarınca RED."
            )
        }

    elif t_type in ["hardness", "hv10", "vickers"]:
        max_limit = 380.0
        if is_sour:
            max_limit = 250.0
        elif pwht_applied:
            max_limit = 320.0 if material_group.startswith("1.") or material_group.startswith("2.") else 350.0
        else:
            if material_group.startswith("3.") or material_group.startswith("6."):
                max_limit = 450.0
            else:
                max_limit = 380.0

        is_pass = measured_val <= max_limit
        return {
            "test_type": "hardness",
            "status": "PASS" if is_pass else "FAIL",
            "measured_val": measured_val,
            "threshold": max_limit,
            "unit": "HV10",
            "evaluation_note": (
                f"KABUL: Vickers sertlik ({measured_val} HV10) <= izin verilen maks. {max_limit} HV10. "
                f"EN ISO 15614-1 Tablo 2 (Grup {material_group}) şartı sağlandı."
                if is_pass else
                f"RED: Vickers sertlik ({measured_val} HV10) > izin verilen maks. {max_limit} HV10 limitini aşmıştır! "
                f"EN ISO 15614-1 Tablo 2 uyarınca RED."
            )
        }

    return {
        "test_type": test_type,
        "status": "UNKNOWN",
        "measured_val": measured_val,
        "evaluation_note": f"Tanımlanmamış test türü: {test_type}"
    }
