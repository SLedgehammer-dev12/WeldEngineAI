"""
API 1104 (22nd Edition, July 2021 w/ Errata 1 & Addendum 1, September 2026) Rule and Calculation Engine
Handles:
- Section 5: Manual and Semiautomatic Procedure Qualification
- Section 10: Repair and Removal of Weld Defects (Table 9/10/11, §10.3.6.4.3 -> §9.6.2.1, §10.6)
- Section 12: Mechanized Welding with Filler Metal Additions (Table 21 incl. metal-cored wires)
- Annex A: Alternative Acceptance Standards for Girth Welds
- Annex B: In-Service Welding
- Annex C: Engineering Critical Assessment of Offshore Pipelines Installed by Reeling
- Annex D: Requests for Interpretation and Requests for Revision (Addendum 1'de C->D taşındı)
- Table 3 / Table 22 Destructive Specimen Quantities and Types
- Figure 3 / Figure 12 Clock Quadrant Locations
- Table 1 / Table 20 Essential Variables & Qualified Ranges
"""

from typing import Dict, List, Any, Optional
import math


def _require_positive(value, name: str) -> float:
    """NaN/Inf/0/negatif girdileri reddeder; karşılaştırma zincirlerinin sessizce
    'limitsiz' sonuca düşmesini engeller (API 1104 kalınlık/çap aralıkları)."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} sayısal olmalıdır.")
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{name} pozitif ve sonlu olmalıdır.")
    return number

# ---------------------------------------------------------------------------
# API 1104 Section 10 (Repair and Removal of Weld Defects) - Table 11
# Tamir tipine ve et kalınlığına göre zorunlu tahribatlı kuponlar.
#   thin  = t <= 12.7 mm (0.500 in.)
#   thick = t >  12.7 mm
# Not: Back weld (ince) ve Internal partial (ince) yüz eğme numunesinin
#      kaynak yüzü borunun iç (konkav) tarafındadır (Tablo 11 dipnot a).
# ---------------------------------------------------------------------------
API1104_REPAIR_TABLE = {
    "full_thickness": {
        "thin":  {"tensile": 1, "root_bend": 1, "face_bend": 1, "side_bend": 0},
        "thick": {"tensile": 1, "root_bend": 0, "face_bend": 0, "side_bend": 2},
    },
    "internal_partial": {
        "thin":  {"tensile": 1, "root_bend": 0, "face_bend": 1, "side_bend": 0},
        "thick": {"tensile": 1, "root_bend": 0, "face_bend": 0, "side_bend": 1},
    },
    "external_partial": {
        "thin":  {"tensile": 1, "root_bend": 0, "face_bend": 1, "side_bend": 0},
        "thick": {"tensile": 1, "root_bend": 0, "face_bend": 0, "side_bend": 1},
    },
    "cover_pass": {
        "thin":  {"tensile": 0, "root_bend": 0, "face_bend": 1, "side_bend": 0},
        "thick": {"tensile": 0, "root_bend": 0, "face_bend": 0, "side_bend": 1},
    },
    "back_weld": {
        "thin":  {"tensile": 0, "root_bend": 0, "face_bend": 1, "side_bend": 0},
        "thick": {"tensile": 0, "root_bend": 0, "face_bend": 0, "side_bend": 1},
    },
}

API1104_REPAIR_TYPE_LABELS = {
    "full_thickness": "Tam Kalınlık (Full-thickness)",
    "internal_partial": "İç Kısmi Kalınlık (Internal partial-thickness)",
    "external_partial": "Dış Kısmi Kalınlık (External partial-thickness)",
    "cover_pass": "Kapak Pasosu (Cover pass)",
    "back_weld": "Arka (Kök) Kaynağı (Back weld)",
}

# Tablo 9 - Repair WPS Essential Variables (10.3.4.x)
API1104_REPAIR_ESSENTIAL_VARIABLES = [
    ("10.3.4.1", "Welding Process or Filler Metal / Method of Application (manuel, semiautomatic, ...)"),
    ("10.3.4.2", "Type of Repair (Tablo 10 izni hariç)"),
    ("10.3.4.3", "Repair with Multiple vs Single Bead (Category II)"),
    ("10.3.4.4", "Location of Excavation (centerline -> fusion line)"),
    ("10.3.4.5", "Bevel Angle (+/- %25)"),
]

def get_api1104_test_specimens(
    od_mm: float, 
    wall_thickness_mm: float, 
    smys_ksi: float = 42.0,
    application_method: str = "manual",
    rt_ut_substitution: bool = False,
    is_category_2: bool = False,
    standard_route: str = "section_5",
    manufacturing_type: str = "mainline",
    hot_tap_fitting: str = "split_tee",
    is_annex_b: bool = False,
    hot_tap_view: Optional[str] = None,
    is_repair: bool = False,
    repair_type: str = "full_thickness",
    is_fillet: bool = False,
) -> Dict[str, Any]:
    """
    Determines the number and types of destructive test specimens.
    - Manual/Semiautomatic: Section 5 Table 3
    - Mechanized/Automatic: Section 12 Table 22
    - In-Service Welding: Annex B Table B.1 & Figure B.1/B.2
    """
    od_mm = _require_positive(od_mm, "Boru dış çapı (od_mm)")
    wall_thickness_mm = _require_positive(wall_thickness_mm, "Et kalınlığı (wall_thickness_mm)")
    is_thick = wall_thickness_mm > 12.7  # 0.500 in.
    is_mechanized = application_method in ["mechanized", "automatic"]
    is_annex_b = is_annex_b or (standard_route == "annex_b" or manufacturing_type == "hot_tap")
    is_repair = is_repair or (standard_route == "repair" or manufacturing_type == "repair")
    
    # SMYS threshold for tensile test requirement in small diameters
    # Table 3 Footnote (a): "nominal SMYS greater than Grade X42" -> X42 (42.1 ksi) haric,
    # X46+ icin kucuk capta min 1 cekme. Esik X42 katalog degeri 42.1 ksi'dir.
    requires_small_dia_tensile = smys_ksi > 42.1
    
    tensile = 0
    nick_break = 0
    root_bend = 0
    face_bend = 0
    side_bend = 0
    macro_hardness = 0
    notes = []
    seams: Dict[str, Dict[str, int]] = {}
    active_seam: Optional[str] = None
    
    if is_repair:
        # =============================================================
        # API 1104 Section 10 - Repair of Weld Defects (Table 9/10/11)
        # Kupon adetleri Table 11'den; Essential Variables Table 9.
        # Manuel/semiautomatic tamir -> Section 5 temelleri (çap essential DEĞİL)
        # Mekanize/otomatik tamir -> Section 12 / Table 20 (çap ve ısı girdisi essential)
        # =============================================================
        table_ref = "Table 9 / Table 10 / Table 11 (API 1104 Section 10 - Repair of Weld Defects)"
        rk = (repair_type or "full_thickness").lower()
        _tbl = API1104_REPAIR_TABLE.get(rk, API1104_REPAIR_TABLE["full_thickness"])
        req = _tbl["thick"] if is_thick else _tbl["thin"]
        tensile = req["tensile"]
        nick_break = 0
        root_bend = req["root_bend"]
        face_bend = req["face_bend"]
        side_bend = req["side_bend"]
        macro_hardness = 0
        _rt_label = API1104_REPAIR_TYPE_LABELS.get(rk, repair_type or "full_thickness")
        _method = "Mekanize/Otomatik (Section 12 / Table 20)" if is_mechanized else "Manuel/Yarı-Otomatik (Section 5)"
        notes.append(
            f"API 1104 Section 10 (Repair): Tamir tipi '{_rt_label}', uygulama yöntemi {_method}. "
            f"Table 11 - {'t > 12.7 mm' if is_thick else 't <= 12.7 mm'} kademesi: "
            f"{tensile} Çekme + {root_bend} Kök + {face_bend} Yüz + {side_bend} Yan Eğme eğme numunesi."
        )
        notes.append(
            "Table 9 (Repair Essential Variables): welding process/filler metal VEYA uygulama yöntemi (manuel/semiautomatic/...), "
            "tamir tipi (Table 10 izni hariç), tek/çoklu paso (Category II), kazı yeri (centerline->fusion line) ve "
            "pah açısı (+/-%25) değişimi yeniden kalifikasyon gerektirir."
        )
        if is_mechanized:
            notes.append(
                "Mekanize tamir: Table 20 uyarınca boru dış çapı (0.5D-2.0D), et kalınlığı kademeleri ve ısı girdisi "
                "(+/-%20) ilave Essential Variable'dır (Section 12)."
            )
        notes.append(
            "Table 11 Dipnot 1/2: Kaynak sertliği ve/veya Charpy darbe testi, orijinal üretim kaynağı için yapıldıysa "
            "tamir kaynağı için de zorunludur."
        )
        notes.append(
            "Section 10.2.6.2: Her tamir alanı en az 50 mm (2 in.) uzunluğunda olmalıdır. "
            "Section 10.3.5: Tamir prosedürleri tam çevresel alın kaynağı ile kalifiye edilir."
        )
        notes.append(
            "Section 10.3.6.4.3 (Addendum 1): Tamir makro kesiti çatlaksız olmalı ve diğer süreksizlikler "
            "doğrudan Section 9.6.2.1 (UT düzlemsel/çizgisel) kabul sınırları içinde kalmalıdır; tamir bölgesi "
            "dışındaki ana kaynak kusurları tamir prosedürü testini geçersiz kılmaz."
        )
        notes.append(
            "Section 10.6 (Addendum 1): Tamir kaynağı NDT muayenesi en az toplam tamir alanı uzunluğu + "
            "her iki tarafında 50 mm (2 in.) [toplam L_tamir + 100 mm] kapsamalıdır."
        )
    elif is_annex_b:
        # API 1104 Annex B (In-Service Welding) Table B.3 & Figure B.3 (counts) + Table B.4 (hardness) & ASME B31.8 §851.4 (fitting types)
        table_ref = "Table B.3 & Figure B.3 (API 1104 Annex B - In-Service Welding Procedure Qualification)"
        if od_mm <= 114.3:
            notes.append("Tablo B.3 Dipnot (a): Boru/branşman dış çapı ≤ 4.500 in. (114.3 mm) olduğundan gerekli numunelerin temini için iki (2) adet deneme kaynağı gerekebilir.")

        if hot_tap_fitting in ["split_tee", "full_encirclement_sleeve"]:
            # Full-encirclement sleeve (Split-Tee / Type B) Table B.3 satırları:
            #  Longitudinal groove seam: 2T + 2NB + (2RB + 2FB | 4SB)       = 8
            #  Circumferential fillet:   4NB + 4RB + 4 Macro                = 12
            #  (+ full sleeve'de) Branch groove: 4NB + 4RB + 4 Macro        = 12
            #  (+ full sleeve'de) Sleeve-to-branch fillet: 4NB + 4RB + 4 Macro = 12
            _long = {"tensile": 2, "nick_break": 2,
                     "root_bend": 2 if not is_thick else 0,
                     "face_bend": 2 if not is_thick else 0,
                     "side_bend": 4 if is_thick else 0, "macro_hardness": 0}
            _long["total"] = sum(_long.values())
            _fillet = {"tensile": 0, "nick_break": 4, "root_bend": 4, "face_bend": 0,
                       "side_bend": 0, "macro_hardness": 4}
            _fillet["total"] = sum(_fillet.values())
            tensile = 2  # Longitudinal seam (B.2.5.2, tested per 5.6)
            nick_break = 6 + (8 if hot_tap_fitting == "full_encirclement_sleeve" else 0)  # +branch 4 +sb-fillet 4
            root_bend = (6 if not is_thick else 4) + (8 if hot_tap_fitting == "full_encirclement_sleeve" else 0)
            side_bend = 4 if is_thick else 0  # Longitudinal guided bend (t > 0.500 in.)
            face_bend = 2 if not is_thick else 0  # Longitudinal face bend (t <= 0.500 in.)
            macro_hardness = 4 + (8 if hot_tap_fitting == "full_encirclement_sleeve" else 0)
            seams = {"longitudinal_seam": _long, "fillet_ring": _fillet}
            if hot_tap_fitting == "full_encirclement_sleeve":
                _branch = {"tensile": 0, "nick_break": 4, "root_bend": 4, "face_bend": 0,
                           "side_bend": 0, "macro_hardness": 4}
                _branch["total"] = sum(_branch.values())
                _sb = {"tensile": 0, "nick_break": 4, "root_bend": 4, "face_bend": 0,
                       "side_bend": 0, "macro_hardness": 4}
                _sb["total"] = sum(_sb.values())
                seams["branch"] = _branch
                seams["sleeve_branch_fillet"] = _sb
            fit_name = "Split-Tee" if hot_tap_fitting == "split_tee" else "Full Encirclement Sleeve (Tip B)"
            notes.append(f"API 1104 Tablo B.3 ({fit_name} - Boyuna Alın Dikişi): 2 Çekme + 2 Nick-Break + {'4 Yan Eğme' if is_thick else '2 Kök + 2 Yüz Eğme'} = 8 numune (B.2.5.2: altlık laması sökülür, numuneler oda sıcaklığında düzleştirilebilir).")
            notes.append(f"API 1104 Tablo B.3 ({fit_name} - Çevresel Köşe Kaynağı): 4 Nick-Break + 4 Kök Eğme + 4 Makro = 12 numune (B.2.5.4: makro ≥ 13 mm genişlik; B.2.5.4.3: 4 makrodan 2'sinde HV10 sertlik taraması + Tablo B.4).")
            notes.append("API 1104 Annex B: Ana boru köşe dikiş ayağında (toe) HICC çatlak riskini önlemek için kontrollü Temper Bead (Tavlama Pasosu) uygulanmalıdır.")
        elif hot_tap_fitting == "reinforcing_sleeve":
            # Branşmanlı takviye kovanı (ASME B31.8 §831.4, Fig I-1.1-3(b)/I-1.1-4):
            # boyuna alın (8) + branch groove (12) + branşman fillet W1 (12) = 32.
            # Açık uç yalnızca çevresel uç filletini kaldırır; branşman kaynakları zorunludur.
            _long = {"tensile": 2, "nick_break": 2,
                     "root_bend": 2 if not is_thick else 0,
                     "face_bend": 2 if not is_thick else 0,
                     "side_bend": 4 if is_thick else 0, "macro_hardness": 0}
            _long["total"] = sum(_long.values())
            _branch = {"tensile": 0, "nick_break": 4, "root_bend": 4, "face_bend": 0,
                       "side_bend": 0, "macro_hardness": 4}
            _branch["total"] = sum(_branch.values())
            _bfillet = {"tensile": 0, "nick_break": 4, "root_bend": 4, "face_bend": 0,
                        "side_bend": 0, "macro_hardness": 4}
            _bfillet["total"] = sum(_bfillet.values())
            tensile = 2
            nick_break = 2 + 4 + 4
            root_bend = (2 if not is_thick else 0) + 4 + 4
            face_bend = 2 if not is_thick else 0
            side_bend = 4 if is_thick else 0
            macro_hardness = 8
            seams = {"longitudinal_seam": _long, "branch_groove": _branch, "branch_fillet": _bfillet}
            notes.append("API 1104 Tablo B.3 (Reinforcing Sleeve - Boyuna Alın): 2 Çekme + 2 Nick-Break + 2 Eğme (ince) / 4 Yan Eğme (kalın) = 8 numune.")
            notes.append("API 1104 Tablo B.3 (Reinforcing Sleeve - Branşman Oluk): 4 Nick-Break + 4 Kök Eğme + 4 Makro = 12 numune.")
            notes.append("API 1104 Tablo B.3 (Reinforcing Sleeve - Branşman Köşe/Fillet W1): 4 Nick-Break + 4 Kök Eğme + 4 Makro = 12 numune; makroların 2'sinde HV10 (B.2.5.4.3 / Tablo B.4).")
            notes.append("ASME B31.8 §831.4.2(j): Açık uç yalnızca çevresel uç filletini kaldırır; branşman oluk ve branşman köşe kaynakları zorunludur. Toplam 32 numune.")
        else:
            # Reinforcement Pad (Dairesel Takviye Pedi) or Welding Saddle (Takviye Semeri)
            # Table B.3 satırları (ASME B31.8 Fig I-1.1-2: 1 branch groove + 2 fillet):
            #  Branch groove: 4 Nick-Break + 4 Root Bend + 4 Macro = 12 (çekme YOK)
            #  Fillet (iç+dış): 4 Nick-Break + 4 Root Bend + 4 Macro = 12  -> TOPLAM 24
            _branch = {"tensile": 0, "nick_break": 4, "root_bend": 4, "face_bend": 0,
                       "side_bend": 0, "macro_hardness": 4}
            _branch["total"] = sum(_branch.values())
            _fillet = {"tensile": 0, "nick_break": 4, "root_bend": 4, "face_bend": 0,
                       "side_bend": 0, "macro_hardness": 4}
            _fillet["total"] = sum(_fillet.values())
            tensile = 0  # Branch/fillet rows have no tensile column in Table B.3
            nick_break = 8  # 4 Branch + 4 Fillet
            root_bend = 8   # 4 Branch + 4 Fillet
            face_bend = 0
            side_bend = 0
            macro_hardness = 8  # 4 Branch + 4 Fillet (B.2.5.4.3 + Table B.4)
            seams = {"branch": _branch, "fillet": _fillet}
            pad_name = "Reinforcement Pad" if hot_tap_fitting == "reinforcement_pad" else "Welding Saddle"
            notes.append(f"API 1104 Tablo B.3 ({pad_name} - Branşman Dikişi, Şekil B.3 sağ panel): 4 Nick-Break + 4 Kök Eğme + 4 Makro = 12 numune; çekme numunesi YOKTUR.")
            notes.append("Tablo B.3 Dipnot (b): Nick-break artıklarından yüz eğme numunesi hazırlanabilir (şirket opsiyonu).")
            notes.append("API 1104 Annex B: Canlı hat cidarında aşırı sertleşmeyi önlemek amacıyla çevre köşe dikişinin ana boruya basan ayağına (toe) Temper Bead uygulanmalıdır.")

        # Aktif dikiş eşlemesi (görünüm → Table B.3 satırı)
        _view = (hot_tap_view or "").lower()
        if hot_tap_fitting in ["split_tee", "full_encirclement_sleeve"]:
            _view_map = {"fillet": "fillet_ring", "longitudinal": "longitudinal_seam",
                         "branch": "branch", "sb_fillet": "sleeve_branch_fillet"}
        elif hot_tap_fitting in ["reinforcement_pad", "saddle"]:
            # İç boğaz köşesi de fillet türündendir
            _view_map = {"fillet": "fillet", "longitudinal": "fillet", "branch": "branch"}
        else:  # reinforcing_sleeve (branşmanlı takviye kovanı)
            _view_map = {"longitudinal": "longitudinal_seam", "branch": "branch_groove", "fillet": "branch_fillet"}
        active_seam = _view_map.get(_view)
        if active_seam not in seams:
            active_seam = None

            
    elif is_fillet:
        # Section 5.8 - Fillet Weld Procedure Qualification (Figure 10/11)
        table_ref = "Section 5.8 (Fillet Weld Procedure Qualification — Fig. 10/11)"
        nick_break = 4
        notes.append(
            "API 1104 §5.8.2 (Köşe Kaynağı / Fillet Weld): Çekme veya eğme testi uygulanmaz; "
            "4 adet Nick-Break (kırılma/makro kesit) numunesi 12:00, 03:00, 06:00 ve 09:00 kadranlarından alınır."
        )
        if od_mm < 60.3:
            notes.append("Boru OD < 60.3 mm (2.375 in): 4 köşe numunesini çıkarmak için iki (2) adet deneme kaynağı yapılmalıdır (§5.8.1).")

    elif is_mechanized:
        # Section 12 - Table 22
        table_ref = "Table 22 (Mechanized Welding Procedure Qualification)"
        if not is_thick:
            if od_mm < 60.3:  # < 2.375"
                tensile = 1 if requires_small_dia_tensile else 0
                root_bend = 2
            elif od_mm <= 114.3:  # 2.375" to 4.500"
                tensile = 1 if requires_small_dia_tensile else 0
                root_bend = 2
            elif od_mm <= 323.9:  # > 4.500" to 12.750"
                tensile = 2
                root_bend = 2
                face_bend = 2
            else:  # > 12.750"
                tensile = 4
                root_bend = 4
                face_bend = 4
        else:
            # Mechanized, t > 12.7 mm
            if od_mm <= 114.3:
                tensile = 1 if requires_small_dia_tensile else 0
                side_bend = 2
            elif od_mm <= 323.9:
                tensile = 2
                side_bend = 4
            else:
                tensile = 4
                side_bend = 8
    else:
        # Section 5 - Table 3 (Manual / Semiautomatic)
        table_ref = "Table 3 (Procedure Qualification Test - Section 5)"
        if not is_thick:
            if od_mm < 60.3:  # < 2.375 in. (60.3 mm)
                tensile = 1 if requires_small_dia_tensile else 0
                nick_break = 2
                root_bend = 2
                face_bend = 0
                notes.append("Boru OD < 60.3 mm (2.375 in): Gerekli numunelerin temini için iki (2) adet deneme kaynağı yapılmalıdır.")
            elif od_mm <= 114.3:  # 2.375 in. to 4.500 in.
                tensile = 1 if requires_small_dia_tensile else 0
                nick_break = 2
                root_bend = 2
                face_bend = 0
            elif od_mm <= 323.9:  # > 4.500 in. to 12.750 in.
                tensile = 2
                nick_break = 2
                root_bend = 2
                face_bend = 2
            else:  # > 12.750 in. (323.9 mm)
                tensile = 4
                nick_break = 4
                root_bend = 4
                face_bend = 4
        else:
            # Wall thickness > 0.500 in. (12.7 mm) -> Side Bends
            if od_mm <= 114.3:  # <= 4.500 in.
                tensile = 1 if requires_small_dia_tensile else 0
                nick_break = 2
                side_bend = 2
            elif od_mm <= 323.9:  # > 4.500 in. to 12.750 in.
                tensile = 2
                nick_break = 2
                side_bend = 4
            else:  # > 12.750 in.
                tensile = 4
                nick_break = 4
                side_bend = 8

    # Nick-break RT/UT substitution rule (Table 3 Footnote b — butt welds only, not fillet §5.8)
    if not is_mechanized and not is_annex_b and not is_fillet and nick_break > 0:
        if rt_ut_substitution:
            notes.append(f"Table 3 Dipnot (b) uygulandı: Section 9 uyarınca onaylı RT veya UT yapıldığı için {nick_break} adet Nick-Break testi muaf tutulmuştur.")
            nick_break = 0
        else:
            notes.append("Table 3 Dipnot (b) hatırlatması: İstenirse Section 9 kabul kriterlerini sağlayan RT veya UT ile Nick-break testleri ikame edilebilir.")

    # Annex A (ECA) Fracture Mechanics & Impact Testing (Clause A.3.2)
    is_annex_a = (standard_route == "annex_a")
    ctod = 0
    if is_annex_a:
        table_ref = f"{table_ref} + Annex A (Clause A.3.2 ECA)"
        ctod = 6  # 3 Weld Metal + 3 HAZ per Clause A.3.2.3
        notes.append(
            "API 1104 Annex A (Clause A.3.2): ECA prosedür kalifikasyonu için Section 5/12 mekanik testlerine ilave olarak "
            "6 adet Kırılma Mekaniği (CTOD) numunesi (3 Kaynak Metali + 3 ITAB) ve 6 adet Charpy V-Notch darbe testi (3 Kaynak Metali + 3 ITAB) zorunludur. "
            "Numune Yerleşim Kuralı: Boru çevresel kaynağında pozisyonel ısı girdisi ve soğuma hızı farklılıklarını (düz/üst, dikey/yan, tavan/dip) temsil etmek üzere "
            "CTOD numuneleri 3 ana kadrana (saat 01:00/02:00, 04:00/05:00 ve 07:00/08:00) 1 WM + 1 HAZ çifti olarak yerleştirilir."
        )

    # Category II Charpy Toughness Impact Sets
    charpy_specimens = 0
    cat2_details = None
    if is_category_2:
        # Minimum 3 positions around pipe (12:00, 6:00, 3:00/9:00), 6 sets (3 weld metal + 3 HAZ) = 18 Charpy specimens
        charpy_specimens = 18
        
        t = wall_thickness_mm
        if t >= 12.0:
            ss_name = "Full-size (Tam Boy - 10×10 mm)"
            ef_pct = 100
        elif t >= 9.5:
            ss_name = "3/4 Alt Boy (Sub-size - 10×7.5 mm)"
            ef_pct = 83
        elif t >= 6.5:
            ss_name = "1/2 Alt Boy (Sub-size - 10×5.0 mm)"
            ef_pct = 67
        elif t >= 5.0:
            ss_name = "1/3 Alt Boy (Sub-size - 10×3.3 mm)"
            ef_pct = 50
        else:
            ss_name = "Sub-size Kısıtlı (t < 5.0 mm)"
            ef_pct = 40
            
        notes.append(
            f"Category II Çentik Darbe (CVN) - Numune Sayısı ve Yerleşim Kuralı: Çevresel boru kaynağında kaynak pozisyonu "
            f"(12:00 Düz/Tepe, 03:00 Dikey/Yan, 06:00 Tavan/Dip) ısı girdisi ve katılaşma mikroyapısını doğrudan değiştirdiğinden, "
            f"bu 3 kritik pozisyonun her birinden 1 set Kaynak Metali (3 adet) ve 1 set HAZ (3 adet) olmak üzere toplam "
            f"6 set (18 adet) Charpy V-Notch numunesi planlanmıştır "
            f"(Normatif Dayanak: CSA Z662 §7.2.5, DNV-ST-F101 Tablo B-1, ASTM A370 Tablo 9. "
            f"API 1104 §5.4.1 tokluk testini şart koşar ancak absorbe enerji ve adetleri normatif vermez; şirket şartnamesi / proje spesifikasyonu ile teyit edilmelidir). "
            f"Boru et kalınlığına ({t:.2f} mm) göre belirlenen numune tipi: {ss_name} (Enerji çarpanı: %{ef_pct})."
        )
        cat2_details = {
            "total_specimens": 18,
            "total_sets": 6,
            "quadrants": [
                {"clock": "12:00", "position": "Tepe (Flat / Düz)", "wm_specimens": 3, "haz_specimens": 3},
                {"clock": "03:00", "position": "Yan (Vertical / Dikey)", "wm_specimens": 3, "haz_specimens": 3},
                {"clock": "06:00", "position": "Dip (Overhead / Tavan)", "wm_specimens": 3, "haz_specimens": 3}
            ],
            "subsize_name": ss_name,
            "energy_factor_pct": ef_pct,
            "standards": [
                "API 1104 (22. Baskı) Madde 5.4.1 & Ek A.3.2 (Category II Tokluk İlkesi — Kabul kriterleri ve adetler şirket şartnamesine tabidir)",
                "CSA Z662 Madde 7.2.5 & Tablo 7.3 (Boru Hattı Çevresel Kaynak CVN Dağılımı - 18 Numune Pratiği)",
                "DNV-ST-F101 Kısım 13 / Ek B Tablo B-1 (5G Boru Kaynağı 12-3-6 Saat Kadranı Dağılımı)",
                "ASTM A370 Tablo 9 & ISO 148-1 (Çentik Darbe Metodu ve Alt Boy Enerji Çarpanları)"
            ]
        }
    elif is_annex_a:
        # Clause A.3.2.4: 6 Charpy specimens (2 sets: 3 weld metal + 3 HAZ)
        charpy_specimens = 6

    total_specimens = tensile + nick_break + root_bend + face_bend + side_bend + charpy_specimens + ctod + (macro_hardness if is_annex_b else 0)

    # ---- Yapısal tablo dipnot eşlemesi (PQR tahmin kartı rozet işaretleri) ----
    # footnote_refs: {numune_anahtarı: [dipnot_id]} ; footnote_legend: {dipnot_id: {table, mark, text}}
    footnote_refs: Dict[str, List[str]] = {}
    footnote_legend: Dict[str, Dict[str, str]] = {}

    def _fn(key: str, fid: str, table: str, mark: str, text: str):
        footnote_refs.setdefault(key, [])
        if fid not in footnote_refs[key]:
            footnote_refs[key].append(fid)
        if fid not in footnote_legend:
            footnote_legend[fid] = {"table": table, "mark": mark, "text": text}

    _present = [(k, v) for k, v in (("tensile", tensile), ("nick_break", nick_break),
                ("root_bend", root_bend), ("face_bend", face_bend),
                ("side_bend", side_bend)) if v > 0]
    _present_keys = [k for k, _ in _present]
    if charpy_specimens > 0:
        _present_keys.append("charpy_cvn")
    if ctod > 0:
        _present_keys.append("ctod")
    if is_annex_b and macro_hardness > 0:
        _present_keys.append("macro_hardness")

    def _fn_all(fids, keys):
        for _k in keys:
            for _fid, _table, _mark, _text in fids:
                _fn(_k, _fid, _table, _mark, _text)

    if is_annex_b:
        if od_mm <= 114.3:
            _fn_all([("B3-a", "Tablo B.3", "a",
                       "Tablo B.3 Dipnot (a): Boru/branşman dış çapı ≤ 4.500 in. (114.3 mm) olduğundan gerekli numunelerin temini için iki (2) adet deneme kaynağı gerekebilir.")],
                      _present_keys)
        if nick_break > 0:
            _fn("nick_break", "B3-b", "Tablo B.3", "b",
                "Tablo B.3 Dipnot (b): Nick-break artıklarından yüz eğme numunesi hazırlanabilir (şirket opsiyonu).")
    elif is_fillet:
        # Section 5.8 - Fillet Weld Procedure Qualification (Figure 10/11)
        table_ref = "Section 5.8 (Fillet Weld Procedure Qualification — Fig. 10/11)"
        nick_break = 4
        notes.append(
            "API 1104 §5.8.2 (Köşe Kaynağı / Fillet Weld): Çekme veya eğme testi uygulanmaz; "
            "4 adet Nick-Break (kırılma/makro kesit) numunesi 12:00, 03:00, 06:00 ve 09:00 kadranlarından alınır."
        )
        if od_mm < 60.3:
            notes.append("Boru OD < 60.3 mm (2.375 in): 4 köşe numunesini çıkarmak için iki (2) adet deneme kaynağı yapılmalıdır (§5.8.1).")

    elif is_mechanized:
        if tensile > 0 and requires_small_dia_tensile and od_mm <= 114.3:
            _fn("tensile", "T22-a", "Tablo 22", "a",
                "Tablo 22 Dipnot (a): Nominal SMYS değeri X42'den büyük malzemelerde küçük çap kuşağında minimum bir çekme testi zorunludur.")
    else:
        if tensile > 0 and requires_small_dia_tensile and od_mm <= 114.3:
            _fn("tensile", "T3-a", "Table 3", "a",
                "Table 3 Dipnot (a): Nominal SMYS değeri X42'den (42.1 ksi) büyük malzemelerde minimum bir çekme testi zorunludur.")
        if not is_fillet and nick_break > 0 and not rt_ut_substitution:
            _fn("nick_break", "T3-b", "Table 3", "b",
                "Table 3 Dipnot (b): Section 9 kabul kriterlerini sağlayan RT veya UT ile nick-break testleri ikame edilebilir.")
        if od_mm < 60.3:
            _fn_all([("2W", "Table 3", "2×",
                       "Boru OD < 60.3 mm (2.375 in): Gerekli numunelerin temini için iki (2) adet deneme kaynağı yapılmalıdır.")],
                      _present_keys)
    if is_annex_a and ctod > 0:
        for _k in ("ctod", "charpy_cvn"):
            if _k in _present_keys:
                _fn(_k, "AX", "Annex A", "ECA",
                    "API 1104 Annex A (Clause A.3.2): ECA prosedür kalifikasyonu için 6 adet CTOD (3 Kaynak Metali + 3 ITAB) ve 6 adet Charpy V-Notch (3 Kaynak Metali + 3 ITAB) zorunludur.")
    if is_category_2 and charpy_specimens > 0:
        _fn("charpy_cvn", "C2", "Category II", "C-II",
            "Category II Çentik Darbe (CVN): 12:00, 3:00 ve 6:00 kadranlarından 3 set Kaynak Metali + 3 set HAZ olmak üzere toplam 18 adet Charpy V-Notch numunesi planlanır (şirket şartnamesi ile teyit edilmelidir).")

    # Dikiş-bazlı dipnot eşlemesi (seam_breakdown anahtarları → numune anahtarı → dipnotlar)
    seam_footnote_refs: Dict[str, Dict[str, List[str]]] = {}
    if is_annex_b and seams:
        for _seam_id, _seam_counts in seams.items():
            _srefs: Dict[str, List[str]] = {}
            for _k in ("tensile", "nick_break", "root_bend", "face_bend", "side_bend", "macro_hardness"):
                if _seam_counts.get(_k, 0) <= 0:
                    continue
                _srefs.setdefault(_k, [])
                if od_mm <= 114.3 and "B3-a" not in _srefs[_k]:
                    _srefs[_k].append("B3-a")
                if _k == "nick_break" and "B3-b" not in _srefs[_k]:
                    _srefs[_k].append("B3-b")
            if _srefs:
                seam_footnote_refs[_seam_id] = _srefs

    spec_locations = generate_api1104_specimen_locations(
        od_mm=od_mm, 
        is_thick=is_thick, 
        tensile_count=tensile, 
        nick_break_count=nick_break, 
        bend_count=(root_bend + face_bend + side_bend),
        is_category_2=is_category_2,
        wall_thickness_mm=wall_thickness_mm,
        is_annex_b=is_annex_b,
        hot_tap_fitting=hot_tap_fitting,
        is_annex_a=is_annex_a,
        is_repair=is_repair,
        repair_type=repair_type,
        is_fillet=is_fillet,
    )

    return {
        "standard": "API 1104 (22nd Edition)",
        "table_reference": table_ref,
        "is_thick": is_thick,
        "is_mechanized": is_mechanized,
        "is_annex_b": is_annex_b,
        "is_annex_a": is_annex_a,
        "is_repair": is_repair,
        "repair_type": (repair_type if is_repair else None),
        "hot_tap_fitting": hot_tap_fitting if is_annex_b else None,
        "specimens": {
            "tensile": tensile,
            "nick_break": nick_break,
            "root_bend": root_bend,
            "face_bend": face_bend,
            "side_bend": side_bend,
            "charpy_cvn": charpy_specimens,
            "ctod": ctod,
            "macro_hardness": macro_hardness if is_annex_b else 0
        },
        "total_destructive_count": total_specimens,
        "category_2_cvn_details": cat2_details,
        "notes": notes,
        "footnote_refs": footnote_refs,
        "footnote_legend": footnote_legend,
        "seam_breakdown": seams,
        "seam_footnote_refs": seam_footnote_refs,
        "active_seam": active_seam,
        "layout_coordinates": spec_locations,
        "specimen_locations": spec_locations
    }

def _build_api1104_specimen_meta(sp_type: str, wall_thickness_mm: float, is_thick: bool, angle_deg: float, clock: str, od_mm: float = 219.1) -> Dict[str, Any]:
    t = round(wall_thickness_mm, 2)
    s_low = sp_type.lower()
    
    if "charpy" in s_low or "cvn" in s_low or "darbe" in s_low:
        is_haz = "haz" in s_low or "itab" in s_low
        is_wm = "wm" in s_low or "kaynak" in s_low
        if is_haz:
            zone_str = "Isıdan Etkilenen Bölge (HAZ / Erime Hattı FL)"
        elif is_wm:
            zone_str = "Kaynak Metali Ekseni (Weld Centerline WM)"
        else:
            zone_str = "Kaynak Metali ve HAZ"

        # ASTM A370 Table 9 Sub-size sizing
        if t >= 12.0:
            subsize_name = "Full-size (Tam Boy)"
            w_dim = 10.0
            th_dim = 10.0
            energy_factor_pct = 100
        elif t >= 9.5:
            subsize_name = "3/4 Alt Boy (Sub-size)"
            w_dim = 10.0
            th_dim = 7.5
            energy_factor_pct = 83
        elif t >= 6.5:
            subsize_name = "1/2 Alt Boy (Sub-size)"
            w_dim = 10.0
            th_dim = 5.0
            energy_factor_pct = 67
        elif t >= 5.0:
            subsize_name = "1/3 Alt Boy (Sub-size)"
            w_dim = 10.0
            th_dim = 3.3
            energy_factor_pct = 50
        else:
            subsize_name = "Sub-size Kısıtlı (t < 5.0 mm)"
            w_dim = 10.0
            th_dim = t
            energy_factor_pct = 40

        dim_display = f"55 × {w_dim:.1f} × {th_dim:.1f} mm ({subsize_name})"
        std_ref = "CSA Z662 §7.2.5, DNV-ST-F101 Tablo B-1, ASTM A370 (API 1104 §5.4.1 Tipik Şirket Şartı Tavsiyesi)"
        
        return {
            "shape_type": "charpy_cvn",
            "standard_ref": std_ref,
            "dimensions": {
                "length_mm": 55.0,
                "width_mm": w_dim,
                "thickness_mm": th_dim,
                "reduced_width_mm": w_dim,
                "notch_depth_mm": 2.0,
                "notch_angle_deg": 45.0,
                "corner_radius_mm": 0.25,
                "display_str": dim_display,
                "subsize_name": subsize_name,
                "energy_factor_pct": energy_factor_pct
            },
            "test_purpose": f"Çentik Darbe (Charpy V-Notch) Testi - {zone_str} düşük sıcaklık tokluk enerjisi.",
            "acceptance_criteria": f"Tipik şirket şartı: min. {int(round(27 * energy_factor_pct / 100))} J (%{energy_factor_pct} sub-size çarpanlı, tam boy eşdeğeri min. 27 J). (ÖNEMLİ: API 1104 §5.4.1 normatif adet ve J değeri vermez; şirket şartnamesi ve proje spesifikasyonu ile teyit edilmelidir).",
            "extraction_location": f"Saat {clock} ({angle_deg}°) kadranı - {zone_str}"
        }
    elif "ctod" in s_low or "kırılma mekaniği" in s_low:
        is_haz = "haz" in s_low or "itab" in s_low
        zone_str = "Isıdan Etkilenen Bölge (HAZ / FL)" if is_haz else "Kaynak Metali Ekseni (WM Centerline)"
        b_dim = t
        w_dim = 2.0 * t  # B x 2B specimen per BS 7448 / ASTM E1290 / ISO 12135
        return {
            "shape_type": "ctod",
            "standard_ref": "API 1104 Annex A (Clause A.3.2.3) / BS 7448 / ASTM E1290",
            "dimensions": {
                "length_mm": round(4.6 * w_dim, 1),
                "width_mm": round(w_dim, 1),
                "thickness_mm": round(b_dim, 1),
                "reduced_width_mm": round(w_dim, 1),
                "notch_depth_mm": round(w_dim * 0.5, 1),
                "notch_angle_deg": 45.0,
                "corner_radius_mm": 0.1,
                "display_str": f"{round(4.6 * w_dim, 1)} × {round(w_dim, 1)} × {round(b_dim, 1)} mm (B×2B CTOD)"
            },
            "test_purpose": f"Kırılma Mekaniği (CTOD) Testi - {zone_str} çatlak ucu açılma ötelenmesi (δc/δm/δu) kritik tokluk tayini.",
            "acceptance_criteria": "ECA (Mühendislik Kritik Değerlendirme) analiziyle hesaplanan izin verilen minimum CTOD değerini aşmalıdır (tipik >= 0.15 - 0.25 mm).",
            "extraction_location": f"Saat {clock} ({angle_deg}°) kadranı - {zone_str} (3 numune)"
        }
    elif "tensile" in s_low or "çekme" in s_low:
        if od_mm <= 33.4:
            return {
                "shape_type": "full_section_tensile",
                "standard_ref": "API 1104 Section 5.6.2.2 & Figure 4 (Full-Section Specimen)",
                "dimensions": {
                    "length_mm": 230.0,
                    "od_mm": od_mm,
                    "width_mm": od_mm,
                    "thickness_mm": t,
                    "reduced_width_mm": od_mm,
                    "corner_radius_mm": 0.0,
                    "notch_depth_mm": 0.0,
                    "notch_angle_deg": 0.0,
                    "display_str": f"Tam Boru Kesiti (OD {od_mm} mm × {t} mm - API 1104 §5.6.2.2)"
                },
                "test_purpose": "Tam Kesit Çekme (Full-Section Tensile) - OD <= 33.4 mm (1.315 in) küçük çaplı borularda tam boru kesiti çekilir.",
                "acceptance_criteria": "Kopma gerilmesi SMTS üzerinde olmalı veya ana metalde kopma halinde minimum %95 SMTS sağlamalıdır.",
                "extraction_location": f"Tam boru kesiti (Saat {clock})",
                "coupon_index": 2,
                "extraction_note": "Tam kesit çekme borunun tamamını tüketir — 2. test kuponundan alınır (API 1104 §5.6.2.2 / Tablo 3)",
            }
        return {
            "shape_type": "tensile",
            "standard_ref": "API 1104 Figure 4 & Figure 5 (5.6.2)",
            "dimensions": {
                "length_mm": 230.0,
                "width_mm": 25.4,
                "thickness_mm": t,
                "reduced_width_mm": 19.0,
                "corner_radius_mm": 2.5,
                "notch_depth_mm": 0.0,
                "notch_angle_deg": 0.0,
                "display_str": f"230 × 25.4 × {t} mm (Boyun: 19 mm)"
            },
            "test_purpose": "Çekme Mukavemeti (Tensile Strength) - Akma ve çekme mukavemeti sınırlarını doğrular.",
            "acceptance_criteria": "Kopma gerilmesi SMTS üzerinde olmalı veya ana metalde kopma halinde minimum %95 SMTS sağlamalıdır.",
            "extraction_location": f"Saat {clock} ({angle_deg}°) çevresel kadran kesiti"
        }
    elif "nick" in s_low or "kırılma" in s_low:
        return {
            "shape_type": "nick_break",
            "standard_ref": "API 1104 Figure 6 (5.6.3)",
            "dimensions": {
                "length_mm": 230.0,
                "width_mm": 25.4,
                "thickness_mm": t,
                "reduced_width_mm": 25.4,
                "notch_depth_mm": 1.6,
                "notch_angle_deg": 60.0,
                "corner_radius_mm": 0.0,
                "display_str": f"230 × 25.4 × {t} mm (Çentik: 1.6 mm)"
            },
            "test_purpose": "Kırılma (Nick-Break) Testi - Kaynak içi gözenek, cüruf ve füzyon noksanlığı incelemesi.",
            "acceptance_criteria": "Tam nüfuziyet ve füzyon görülmeli. Gaz gözeneği maks 1.6 mm, cüruf kalıntısı maks 0.8 mm derinlik ve 1.6 mm boy.",
            "extraction_location": f"Saat {clock} ({angle_deg}°) çevresel kadran kesiti"
        }
    elif "side" in s_low or "yan" in s_low:
        return {
            "shape_type": "side_bend",
            "standard_ref": "API 1104 Figure 8 (5.6.4)",
            "dimensions": {
                "length_mm": 230.0,
                "width_mm": 12.7,
                "thickness_mm": t,
                "reduced_width_mm": 12.7,
                "corner_radius_mm": 2.5,
                "notch_depth_mm": 0.0,
                "notch_angle_deg": 0.0,
                "display_str": f"230 × 12.7 × {t} mm (Yan Kesit)"
            },
            "test_purpose": "Yan Eğme (Side Bend) Testi - t > 12.7 mm kalın cidarda tüm paso katmanlarının füzyonu.",
            "acceptance_criteria": "Kesit yan bükülerek 180° eğme; 3.2 mm üzeri çatlak kabul edilmez.",
            "extraction_location": f"Saat {clock} ({angle_deg}°) çevresel kadran kesiti"
        }
    elif "root" in s_low or "kök" in s_low:
        return {
            "shape_type": "root_bend",
            "standard_ref": "API 1104 Figure 7 (5.6.4)",
            "dimensions": {
                "length_mm": 230.0,
                "width_mm": 25.4,
                "thickness_mm": t,
                "reduced_width_mm": 25.4,
                "corner_radius_mm": 2.5,
                "notch_depth_mm": 0.0,
                "notch_angle_deg": 0.0,
                "display_str": f"230 × 25.4 × {t} mm (R: 2.5 mm)"
            },
            "test_purpose": "Kök Eğme (Root Bend) Testi - Kök paso füzyon ve nüfuziyet sürekliliği.",
            "acceptance_criteria": "Kök dış bükey olacak şekilde 180° bükme; herhangi bir yönde 3.2 mm'den büyük çatlak olmamalıdır.",
            "extraction_location": f"Saat {clock} ({angle_deg}°) çevresel kadran kesiti"
        }
    elif "face" in s_low or "yüz" in s_low:
        return {
            "shape_type": "face_bend",
            "standard_ref": "API 1104 Figure 7 (5.6.4)",
            "dimensions": {
                "length_mm": 230.0,
                "width_mm": 25.4,
                "thickness_mm": t,
                "reduced_width_mm": 25.4,
                "corner_radius_mm": 2.5,
                "notch_depth_mm": 0.0,
                "notch_angle_deg": 0.0,
                "display_str": f"230 × 25.4 × {t} mm (R: 2.5 mm)"
            },
            "test_purpose": "Yüz Eğme (Face Bend) Testi - Kapak ve sıcak paso yanma çentiği ve cüruf kusurları.",
            "acceptance_criteria": "Kaynak yüzü dış bükey olacak şekilde 180° bükme; 3.2 mm üzeri çatlak kabul edilmez.",
            "extraction_location": f"Saat {clock} ({angle_deg}°) çevresel kadran kesiti"
        }
    elif "macro" in s_low or "hardness" in s_low or "sertlik" in s_low or "hv10" in s_low:
        return {
            "shape_type": "macro_hardness",
            "standard_ref": "API 1104 Annex B Tablo B.4 & ASTM E384",
            "dimensions": {
                "length_mm": 50.0,
                "width_mm": 25.0,
                "thickness_mm": t,
                "display_str": f"50 × 25 × {t} mm (Makro Enine Kesit)"
            },
            "test_purpose": "Canlı Hat Kaynağı (Annex B): Ana boru ITAB, manşon ITAB ve kaynak metali sertlik taraması (HV10) ve Temper Bead tavlama kontrolü.",
            "acceptance_criteria": "Maks. sertlik API 1104 Tablo B.4'te te ve CE'ye göre belirlenen aralıkta (250-425 HV10) olmalıdır; sour serviste üst sınır 250 HV10 (ASME B31.8 B823.2.4 / NACE MR0175 / ISO 15156).",
            "extraction_location": f"Saat {clock} ({angle_deg}°) - Çevresel Köşe Kaynağı & Temper Bead Bölgesi"
        }
    else:
        return {
            "shape_type": "generic",
            "standard_ref": "API 1104",
            "dimensions": {"length_mm": 230.0, "width_mm": 25.4, "thickness_mm": t, "display_str": f"230 × 25.4 × {t} mm"},
            "test_purpose": "Mekanik Yeterlilik Testi",
            "acceptance_criteria": "Standart kabul kriterlerine uygunluk.",
            "extraction_location": f"Saat {clock} ({angle_deg}°)"
        }


def _format_clock_pos(angle_deg: float) -> str:
    """Açıyı (0-360) saat pozisyonuna ("HH:MM") çevirir (12 saatlik kadran). Dakika 60 yuvarlamasını önler."""
    norm_angle = float(angle_deg) % 360.0
    hour = int(norm_angle // 30)
    minute = int(round(((norm_angle % 30) / 30.0) * 60))
    if minute >= 60:
        minute -= 60
        hour = (hour + 1) % 12
    if hour == 0:
        hour = 12
    return f"{hour:02d}:{minute:02d}"


def generate_api1104_specimen_locations(
    od_mm: float, 
    is_thick: bool, 
    tensile_count: int, 
    nick_break_count: int, 
    bend_count: int,
    is_category_2: bool,
    wall_thickness_mm: float = 8.18,
    is_annex_b: bool = False,
    hot_tap_fitting: str = "split_tee",
    is_annex_a: bool = False,
    is_repair: bool = False,
    repair_type: str = "full_thickness",
    is_fillet: bool = False,
) -> List[Dict[str, Any]]:
    """
    Generates exact circumferential clock positions (degrees and hours:minutes)
    and full standard dimensional CAD metadata adhering strictly to API 1104 Figure 3, Figure 12,
    Annex A (Clause A.3.2 ECA CTOD & CVN), Annex B (In-Service Welding), and
    Section 10 (Repair of Weld Defects - Table 11).
    """
    raw_locations: List[Dict[str, Any]] = []

    if is_repair:
        rk = (repair_type or "full_thickness").lower()
        tbl = API1104_REPAIR_TABLE.get(rk, API1104_REPAIR_TABLE["full_thickness"])
        req = tbl["thick"] if is_thick else tbl["thin"]
        repair_ordered: List[tuple[str, str]] = []
        if req["tensile"] > 0:
            repair_ordered.append(("Repair Tensile", "#10b981"))
        for _ in range(req["root_bend"]):
            repair_ordered.append(("Repair Root Bend", "#3b82f6"))
        for _ in range(req["face_bend"]):
            repair_ordered.append(("Repair Face Bend", "#6366f1"))
        for _ in range(req["side_bend"]):
            repair_ordered.append(("Repair Side Bend", "#3b82f6"))
        total = len(repair_ordered)
        for idx, (label, col) in enumerate(repair_ordered):
            angle = round(idx * 360.0 / total, 1) if total else 0.0
            clock = _format_clock_pos(angle)
            raw_locations.append({
                "id": f"RP-{idx + 1}",
                "type": label,
                "angle_deg": angle,
                "clock": clock,
                "color": col,
                "weld_seam": "repair_area",
            })
        for loc in raw_locations:
            meta = _build_api1104_specimen_meta(str(loc["type"]), wall_thickness_mm, is_thick, float(loc["angle_deg"]), str(loc["clock"]), od_mm=od_mm)
            loc.update(meta)
        return raw_locations

    if is_annex_b:
        # Figure B.3 (Suggested Locations): left panel = fillet + longitudinal seam (sleeves),
        # right panel = branch groove/fillet at 12/3/6/9 o'clock stations. Each marker carries
        # a machine-readable "weld_seam" tag so 3D viewers anchor it on the correct fitting weld.
        if hot_tap_fitting in ["reinforcement_pad", "saddle"]:
            # Table B.3 Branch groove row: 4 NB + 4 RB + 4 Macro = 12 (no tensile).
            # Figure B.3 right panel: 4 perimeter stations (12/3/6/9), NB+RB per station + MT ring.
            prefix = "SAD" if hot_tap_fitting == "saddle" else "PAD"
            raw_locations = [
                {"id": f"{prefix}-NB1", "type": "Branşman Nick-Break (12:00)", "angle_deg": 0, "clock": "12:00", "color": "#ef4444", "weld_seam": "branch_perimeter"},
                {"id": f"{prefix}-RB1", "type": "Branşman Kök Eğme (12:00)", "angle_deg": 12, "clock": "12:24", "color": "#3b82f6", "weld_seam": "branch_perimeter"},
                {"id": f"{prefix}-MAC1", "type": "Branşman Makro + HV10 (01:30)", "angle_deg": 45, "clock": "01:30", "color": "#f59e0b", "weld_seam": "branch_perimeter"},
                {"id": f"{prefix}-NB2", "type": "Branşman Nick-Break (03:00)", "angle_deg": 90, "clock": "03:00", "color": "#ef4444", "weld_seam": "branch_perimeter"},
                {"id": f"{prefix}-RB2", "type": "Branşman Kök Eğme (03:00)", "angle_deg": 102, "clock": "03:24", "color": "#3b82f6", "weld_seam": "branch_perimeter"},
                {"id": f"{prefix}-MAC2", "type": "Branşman Makro + HV10 (04:30)", "angle_deg": 135, "clock": "04:30", "color": "#f59e0b", "weld_seam": "branch_perimeter"},
                {"id": f"{prefix}-NB3", "type": "Branşman Nick-Break (06:00)", "angle_deg": 180, "clock": "06:00", "color": "#ef4444", "weld_seam": "branch_perimeter"},
                {"id": f"{prefix}-RB3", "type": "Branşman Kök Eğme (06:00)", "angle_deg": 192, "clock": "06:24", "color": "#3b82f6", "weld_seam": "branch_perimeter"},
                {"id": f"{prefix}-MAC3", "type": "Branşman Makro + HV10 (07:30)", "angle_deg": 225, "clock": "07:30", "color": "#f59e0b", "weld_seam": "branch_perimeter"},
                {"id": f"{prefix}-NB4", "type": "Branşman Nick-Break (09:00)", "angle_deg": 270, "clock": "09:00", "color": "#ef4444", "weld_seam": "branch_perimeter"},
                {"id": f"{prefix}-RB4", "type": "Branşman Kök Eğme (09:00)", "angle_deg": 282, "clock": "09:24", "color": "#3b82f6", "weld_seam": "branch_perimeter"},
                {"id": f"{prefix}-MAC4", "type": "Branşman Makro + HV10 (10:30)", "angle_deg": 315, "clock": "10:30", "color": "#f59e0b", "weld_seam": "branch_perimeter"},
                # Table B.3 Fillet row (iç+dış köşe, ASME B31.8 Fig I-1.1-2): 4 NB + 4 RB + 4 Macro = 12
                {"id": f"{prefix}-F-NB1", "type": "Köşe Halka Nick-Break (12:00)", "angle_deg": 6, "clock": "12:12", "color": "#ef4444", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-F-RB1", "type": "Köşe Halka Kök Eğme (12:00)", "angle_deg": 20, "clock": "12:40", "color": "#3b82f6", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-F-MAC1", "type": "Köşe Halka Makro + HV10 (01:45)", "angle_deg": 52, "clock": "01:45", "color": "#f59e0b", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-F-NB2", "type": "Köşe Halka Nick-Break (03:00)", "angle_deg": 96, "clock": "03:12", "color": "#ef4444", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-F-RB2", "type": "Köşe Halka Kök Eğme (03:00)", "angle_deg": 110, "clock": "03:40", "color": "#3b82f6", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-F-MAC2", "type": "Köşe Halka Makro + HV10 (04:45)", "angle_deg": 142, "clock": "04:45", "color": "#f59e0b", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-F-NB3", "type": "Köşe Halka Nick-Break (06:00)", "angle_deg": 186, "clock": "06:12", "color": "#ef4444", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-F-RB3", "type": "Köşe Halka Kök Eğme (06:00)", "angle_deg": 200, "clock": "06:40", "color": "#3b82f6", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-F-MAC3", "type": "Köşe Halka Makro + HV10 (07:45)", "angle_deg": 232, "clock": "07:45", "color": "#f59e0b", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-F-NB4", "type": "Köşe Halka Nick-Break (09:00)", "angle_deg": 276, "clock": "09:12", "color": "#ef4444", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-F-RB4", "type": "Köşe Halka Kök Eğme (09:00)", "angle_deg": 290, "clock": "09:40", "color": "#3b82f6", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-F-MAC4", "type": "Köşe Halka Makro + HV10 (10:45)", "angle_deg": 322, "clock": "10:45", "color": "#f59e0b", "weld_seam": "fillet_ring"},
            ]
        elif hot_tap_fitting == "reinforcing_sleeve":
            # Type A: Table B.3 Longitudinal groove seam row only (no fillet, no macro column) = 8.
            # Specimens taken along the two longitudinal seam axes (03:00 / 09:00), cf. Fig. B.3 left.
            lg_bends = [("Side Bend 1", "#3b82f6"), ("Side Bend 2", "#6366f1")] if is_thick else [("Root Bend", "#3b82f6"), ("Face Bend", "#6366f1")]
            raw_locations = [
                {"id": "SLV-LG-T1", "type": "Boyuna Alın Çekme (Tensile - Saat 03:00)", "angle_deg": 90, "clock": "03:00", "color": "#10b981", "weld_seam": "longitudinal_seam"},
                {"id": "SLV-LG-NB1", "type": "Boyuna Alın Nick-Break (Saat 03:00)", "angle_deg": 105, "clock": "03:30", "color": "#ef4444", "weld_seam": "longitudinal_seam"},
                {"id": "SLV-LG-B1", "type": f"Boyuna Alın {lg_bends[0][0]} (Saat 03:00)", "angle_deg": 75, "clock": "02:30", "color": lg_bends[0][1], "weld_seam": "longitudinal_seam"},
                {"id": "SLV-LG-B2", "type": f"Boyuna Alın {lg_bends[1][0]} (Saat 03:00)", "angle_deg": 120, "clock": "04:00", "color": lg_bends[1][1], "weld_seam": "longitudinal_seam"},
                {"id": "SLV-LG-T2", "type": "Boyuna Alın Çekme (Tensile - Saat 09:00)", "angle_deg": 270, "clock": "09:00", "color": "#10b981", "weld_seam": "longitudinal_seam"},
                {"id": "SLV-LG-NB2", "type": "Boyuna Alın Nick-Break (Saat 09:00)", "angle_deg": 285, "clock": "09:30", "color": "#ef4444", "weld_seam": "longitudinal_seam"},
                {"id": "SLV-LG-B3", "type": f"Boyuna Alın {lg_bends[0][0]} (Saat 09:00)", "angle_deg": 255, "clock": "08:30", "color": lg_bends[0][1], "weld_seam": "longitudinal_seam"},
                {"id": "SLV-LG-B4", "type": f"Boyuna Alın {lg_bends[1][0]} (Saat 09:00)", "angle_deg": 300, "clock": "10:00", "color": lg_bends[1][1], "weld_seam": "longitudinal_seam"},
            ]
            # Branşman oluk (12) + branşman köşe/fillet W1 (12) — Fig B.3 sağ panel (12/3/6/9)
            for _i, (_clk, _ang) in enumerate((("12:00", 0), ("03:00", 90), ("06:00", 180), ("09:00", 270))):
                for _kind, _color, _suffix, _off in (("NB", "#ef4444", "Nick-Break", 0),
                                                      ("RB", "#3b82f6", "Kök Eğme", 12),
                                                      ("MAC", "#f59e0b", "Makro + HV10", 24)):
                    _a = _ang + _off
                    raw_locations.append({
                        "id": f"SLV-BG-{_kind}{_i+1}",
                        "type": f"Branşman Oluk {_suffix} ({_clk})",
                        "angle_deg": _a, "clock": _format_clock_pos(_a),
                        "color": _color, "weld_seam": "branch_groove",
                    })
                    _b = _a + 6
                    raw_locations.append({
                        "id": f"SLV-BF-{_kind}{_i+1}",
                        "type": f"Branşman Köşe {_suffix} ({_clk})",
                        "angle_deg": _b, "clock": _format_clock_pos(_b),
                        "color": _color, "weld_seam": "branch_fillet",
                    })
        else:
            # Split-Tee & Full-Encirclement Sleeve (Type B): Fig. B.3 left panel.
            # Fillet rings: 4 NB + 4 RB + 4 Macro at 12/3/6/9 stations = 12.
            # Longitudinal seams (03:00/09:00 axes): thin 2T+2NB+2RB+2FB=8 / thick 2T+2NB+4SB=8. TOTAL 20.
            prefix = "FES" if hot_tap_fitting == "full_encirclement_sleeve" else "ST"
            lg_bends = ([("Side Bend 1", "#3b82f6"), ("Side Bend 2", "#6366f1"), ("Side Bend 3", "#3b82f6"), ("Side Bend 4", "#6366f1")]
                        if is_thick else [("Root Bend", "#3b82f6"), ("Face Bend", "#6366f1"), ("Root Bend", "#3b82f6"), ("Face Bend", "#6366f1")])
            lg_b1, lg_b2, lg_b3, lg_b4 = lg_bends
            raw_locations = [
                # Çevresel Köşe Halkaları (iki uç halka, 12/3/6/9 istasyonları & Temper Bead)
                {"id": f"{prefix}-CF-NB1", "type": "Köşe Halka Nick-Break (12:00)", "angle_deg": 0, "clock": "12:00", "color": "#ef4444", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-CF-RB1", "type": "Köşe Halka Kök Eğme (12:00)", "angle_deg": 14, "clock": "12:28", "color": "#3b82f6", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-CF-MAC1", "type": "Köşe Halka Makro + Temper Bead HV10 (01:30)", "angle_deg": 45, "clock": "01:30", "color": "#f59e0b", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-CF-NB2", "type": "Köşe Halka Nick-Break (03:00)", "angle_deg": 90, "clock": "03:00", "color": "#ef4444", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-CF-RB2", "type": "Köşe Halka Kök Eğme (03:00)", "angle_deg": 104, "clock": "03:28", "color": "#3b82f6", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-CF-MAC2", "type": "Köşe Halka Makro + Temper Bead HV10 (04:30)", "angle_deg": 135, "clock": "04:30", "color": "#f59e0b", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-CF-NB3", "type": "Köşe Halka Nick-Break (06:00)", "angle_deg": 180, "clock": "06:00", "color": "#ef4444", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-CF-RB3", "type": "Köşe Halka Kök Eğme (06:00)", "angle_deg": 194, "clock": "06:28", "color": "#3b82f6", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-CF-MAC3", "type": "Köşe Halka Makro + Temper Bead HV10 (07:30)", "angle_deg": 225, "clock": "07:30", "color": "#f59e0b", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-CF-NB4", "type": "Köşe Halka Nick-Break (09:00)", "angle_deg": 270, "clock": "09:00", "color": "#ef4444", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-CF-RB4", "type": "Köşe Halka Kök Eğme (09:00)", "angle_deg": 284, "clock": "09:28", "color": "#3b82f6", "weld_seam": "fillet_ring"},
                {"id": f"{prefix}-CF-MAC4", "type": "Köşe Halka Makro + Temper Bead HV10 (10:30)", "angle_deg": 315, "clock": "10:30", "color": "#f59e0b", "weld_seam": "fillet_ring"},
                # Boyuna Alın Dikişleri (Altlık Lamalı, Saat 03:00 ve 09:00 Eksenleri)
                {"id": f"{prefix}-LG-T1", "type": "Boyuna Alın Çekme (Tensile - Saat 03:00)", "angle_deg": 90, "clock": "03:00", "color": "#10b981", "weld_seam": "longitudinal_seam"},
                {"id": f"{prefix}-LG-NB1", "type": "Boyuna Alın Nick-Break (Saat 03:00)", "angle_deg": 105, "clock": "03:30", "color": "#ef4444", "weld_seam": "longitudinal_seam"},
                {"id": f"{prefix}-LG-B1", "type": f"Boyuna Alın {lg_b1[0]} (Saat 03:00)", "angle_deg": 75, "clock": "02:30", "color": lg_b1[1], "weld_seam": "longitudinal_seam"},
                {"id": f"{prefix}-LG-B2", "type": f"Boyuna Alın {lg_b4[0]} (Saat 03:00)", "angle_deg": 120, "clock": "04:00", "color": lg_b2[1], "weld_seam": "longitudinal_seam"},
                {"id": f"{prefix}-LG-T2", "type": "Boyuna Alın Çekme (Tensile - Saat 09:00)", "angle_deg": 270, "clock": "09:00", "color": "#10b981", "weld_seam": "longitudinal_seam"},
                {"id": f"{prefix}-LG-NB2", "type": "Boyuna Alın Nick-Break (Saat 09:00)", "angle_deg": 285, "clock": "09:30", "color": "#ef4444", "weld_seam": "longitudinal_seam"},
                {"id": f"{prefix}-LG-B3", "type": f"Boyuna Alın {lg_b1[0]} (Saat 09:00)", "angle_deg": 255, "clock": "08:30", "color": lg_b1[1], "weld_seam": "longitudinal_seam"},
                {"id": f"{prefix}-LG-B4", "type": f"Boyuna Alın {lg_b4[0]} (Saat 09:00)", "angle_deg": 300, "clock": "10:00", "color": lg_b2[1], "weld_seam": "longitudinal_seam"},
            ]
            if hot_tap_fitting == "full_encirclement_sleeve":
                # Table B.3 Branch groove satırı: 4 NB + 4 RB + 4 Macro = 12
                raw_locations += [
                    {"id": f"{prefix}-BG-NB1", "type": "Branşman Oluk Nick-Break (12:00)", "angle_deg": 8, "clock": "12:16", "color": "#ef4444", "weld_seam": "branch_groove"},
                    {"id": f"{prefix}-BG-RB1", "type": "Branşman Oluk Kök Eğme (12:00)", "angle_deg": 22, "clock": "12:44", "color": "#3b82f6", "weld_seam": "branch_groove"},
                    {"id": f"{prefix}-BG-MAC1", "type": "Branşman Oluk Makro + HV10 (01:45)", "angle_deg": 52, "clock": "01:45", "color": "#f59e0b", "weld_seam": "branch_groove"},
                    {"id": f"{prefix}-BG-NB2", "type": "Branşman Oluk Nick-Break (03:00)", "angle_deg": 98, "clock": "03:16", "color": "#ef4444", "weld_seam": "branch_groove"},
                    {"id": f"{prefix}-BG-RB2", "type": "Branşman Oluk Kök Eğme (03:00)", "angle_deg": 112, "clock": "03:44", "color": "#3b82f6", "weld_seam": "branch_groove"},
                    {"id": f"{prefix}-BG-MAC2", "type": "Branşman Oluk Makro + HV10 (04:45)", "angle_deg": 142, "clock": "04:45", "color": "#f59e0b", "weld_seam": "branch_groove"},
                    {"id": f"{prefix}-BG-NB3", "type": "Branşman Oluk Nick-Break (06:00)", "angle_deg": 188, "clock": "06:16", "color": "#ef4444", "weld_seam": "branch_groove"},
                    {"id": f"{prefix}-BG-RB3", "type": "Branşman Oluk Kök Eğme (06:00)", "angle_deg": 202, "clock": "06:44", "color": "#3b82f6", "weld_seam": "branch_groove"},
                    {"id": f"{prefix}-BG-MAC3", "type": "Branşman Oluk Makro + HV10 (07:45)", "angle_deg": 232, "clock": "07:45", "color": "#f59e0b", "weld_seam": "branch_groove"},
                    {"id": f"{prefix}-BG-NB4", "type": "Branşman Oluk Nick-Break (09:00)", "angle_deg": 278, "clock": "09:16", "color": "#ef4444", "weld_seam": "branch_groove"},
                    {"id": f"{prefix}-BG-RB4", "type": "Branşman Oluk Kök Eğme (09:00)", "angle_deg": 292, "clock": "09:44", "color": "#3b82f6", "weld_seam": "branch_groove"},
                    {"id": f"{prefix}-BG-MAC4", "type": "Branşman Oluk Makro + HV10 (10:45)", "angle_deg": 322, "clock": "10:45", "color": "#f59e0b", "weld_seam": "branch_groove"},
                    # Manşon-branşman köşe dikişi (ayrı Table B.3 fillet satırı): 4 NB + 4 RB + 4 Macro = 12
                    {"id": f"{prefix}-SB-NB1", "type": "Manşon-Branşman Köşe Nick-Break (12:00)", "angle_deg": 4, "clock": "12:08", "color": "#ef4444", "weld_seam": "sleeve_branch_fillet"},
                    {"id": f"{prefix}-SB-RB1", "type": "Manşon-Branşman Köşe Kök Eğme (12:00)", "angle_deg": 18, "clock": "12:36", "color": "#3b82f6", "weld_seam": "sleeve_branch_fillet"},
                    {"id": f"{prefix}-SB-MAC1", "type": "Manşon-Branşman Köşe Makro + HV10 (01:15)", "angle_deg": 38, "clock": "01:15", "color": "#f59e0b", "weld_seam": "sleeve_branch_fillet"},
                    {"id": f"{prefix}-SB-NB2", "type": "Manşon-Branşman Köşe Nick-Break (03:00)", "angle_deg": 94, "clock": "03:08", "color": "#ef4444", "weld_seam": "sleeve_branch_fillet"},
                    {"id": f"{prefix}-SB-RB2", "type": "Manşon-Branşman Köşe Kök Eğme (03:00)", "angle_deg": 108, "clock": "03:36", "color": "#3b82f6", "weld_seam": "sleeve_branch_fillet"},
                    {"id": f"{prefix}-SB-MAC2", "type": "Manşon-Branşman Köşe Makro + HV10 (04:15)", "angle_deg": 128, "clock": "04:15", "color": "#f59e0b", "weld_seam": "sleeve_branch_fillet"},
                    {"id": f"{prefix}-SB-NB3", "type": "Manşon-Branşman Köşe Nick-Break (06:00)", "angle_deg": 184, "clock": "06:08", "color": "#ef4444", "weld_seam": "sleeve_branch_fillet"},
                    {"id": f"{prefix}-SB-RB3", "type": "Manşon-Branşman Köşe Kök Eğme (06:00)", "angle_deg": 198, "clock": "06:36", "color": "#3b82f6", "weld_seam": "sleeve_branch_fillet"},
                    {"id": f"{prefix}-SB-MAC3", "type": "Manşon-Branşman Köşe Makro + HV10 (07:15)", "angle_deg": 218, "clock": "07:15", "color": "#f59e0b", "weld_seam": "sleeve_branch_fillet"},
                    {"id": f"{prefix}-SB-NB4", "type": "Manşon-Branşman Köşe Nick-Break (09:00)", "angle_deg": 274, "clock": "09:08", "color": "#ef4444", "weld_seam": "sleeve_branch_fillet"},
                    {"id": f"{prefix}-SB-RB4", "type": "Manşon-Branşman Köşe Kök Eğme (09:00)", "angle_deg": 288, "clock": "09:36", "color": "#3b82f6", "weld_seam": "sleeve_branch_fillet"},
                    {"id": f"{prefix}-SB-MAC4", "type": "Manşon-Branşman Köşe Makro + HV10 (10:15)", "angle_deg": 308, "clock": "10:15", "color": "#f59e0b", "weld_seam": "sleeve_branch_fillet"},
                ]
    elif is_fillet and not is_annex_b and not is_repair:
        # API 1104 §5.8.2 (Figure 10/11): 4 adet Fillet Nick-Break 12:00, 03:00, 06:00, 09:00
        raw_locations = []
        for idx in range(max(4, nick_break_count)):
            angle = round((idx * 360.0 / max(4, nick_break_count)) % 360.0, 1)
            raw_locations.append({
                "id": f"F-NB-{idx + 1}",
                "type": f"Köşe Nick-Break {idx + 1}",
                "angle_deg": angle,
                "clock": _format_clock_pos(angle),
                "color": "#ef4444",
                "weld_seam": "fillet",
            })
    else:
        # Section 5 (Table 3) / Section 12 (Table 22) mekanik numuneler:
        # specimens sözlüğündeki tensile / nick_break / bend sayılarını BİREBİR
        # yansıt (sabit 8'li şablon kullanılmaz). Küçük çaplı Table 3 satırı
        # (ör. 1 çekme + 2 NB + 2 kök eğme = 5) doğru üretilir.
        # Full-section çekme yalnızca OD <= 33.4 mm (API 1104 §5.6.2.2);
        # daha büyük çaplarda reduced-section (Figure 4) kullanılır.
        ten_label = "Full-Section Tensile" if od_mm <= 33.4 else "Tensile"
        tens_list = ([ten_label] if tensile_count == 1
                     else [f"{ten_label} {i + 1}" for i in range(tensile_count)])
        nick_list = (["Nick-Break"] if nick_break_count == 1
                     else [f"Nick-Break {i + 1}" for i in range(nick_break_count)])
        if is_thick:
            half_sb = bend_count // 2
            bend_a = [f"Side Bend {i + 1}" for i in range(half_sb)]
            bend_b = [f"Side Bend {i + 1}" for i in range(half_sb, bend_count)]
        else:
            if bend_count == 2:
                n_root, n_face = 2, 0
            elif bend_count == 4:
                n_root, n_face = 2, 2
            elif bend_count == 8:
                n_root, n_face = 4, 4
            else:
                n_root, n_face = bend_count, 0
            bend_a = [f"Root Bend {i + 1}" for i in range(n_root)]
            bend_b = [f"Face Bend {i + 1}" for i in range(n_face)]

        # Figure 3 simetrik çevresel dağılım: her yarıda/kadranda [T, NB, RB/SB1, FB/SB2]
        buckets = [b for b in (tens_list, nick_list, bend_a, bend_b) if b]
        distrib_ordered: List[str] = []
        while any(buckets):
            for b in buckets:
                if b:
                    distrib_ordered.append(b.pop(0))

        total = len(distrib_ordered)
        start_offset = 30.0 if total == 8 else (15.0 if total == 16 else 0.0)
        raw_locations = []
        for idx, label in enumerate(distrib_ordered):
            angle = round((start_offset + idx * 360.0 / total) % 360.0, 1) if total else 0.0
            clock = _format_clock_pos(angle)
            low = label.lower()
            if "full" in low or "tensile" in low:
                col = "#10b981"
            elif "nick" in low:
                col = "#ef4444"
            elif "root" in low:
                col = "#3b82f6"
            elif "face" in low:
                col = "#6366f1"
            else:
                col = "#3b82f6"
            raw_locations.append({
                "id": f"SP-{idx + 1}",
                "type": label,
                "angle_deg": angle,
                "clock": clock,
                "color": col,
            })

    if is_category_2:
        # Category II: 3 quadrants (12:00, 03:00, 06:00) with 1 WM set (3 specimens) + 1 HAZ set (3 specimens) = 6 sets (18 specimens)
        raw_locations.append({"id": "CVN-1", "type": "Charpy CVN Set WM (12:00 Tepe / Düz)", "angle_deg": 0, "clock": "12:00", "color": "#f59e0b"})
        raw_locations.append({"id": "CVN-2", "type": "Charpy CVN Set HAZ (12:00 Tepe / Düz)", "angle_deg": 10, "clock": "12:20", "color": "#d97706"})
        raw_locations.append({"id": "CVN-3", "type": "Charpy CVN Set WM (03:00 Yan / Dikey)", "angle_deg": 90, "clock": "03:00", "color": "#f59e0b"})
        raw_locations.append({"id": "CVN-4", "type": "Charpy CVN Set HAZ (03:00 Yan / Dikey)", "angle_deg": 100, "clock": "03:20", "color": "#d97706"})
        raw_locations.append({"id": "CVN-5", "type": "Charpy CVN Set WM (06:00 Dip / Tavan)", "angle_deg": 180, "clock": "06:00", "color": "#f59e0b"})
        raw_locations.append({"id": "CVN-6", "type": "Charpy CVN Set HAZ (06:00 Dip / Tavan)", "angle_deg": 190, "clock": "06:20", "color": "#d97706"})

    if is_annex_a:
        # Annex A Clause A.3.2: 6 CTOD (3 WM + 3 HAZ) + 6 CVN (3 WM + 3 HAZ)
        raw_locations.append({"id": "CTOD-1", "type": "CTOD Set WM (Saat 01:00 Tepe / Düz)", "angle_deg": 30, "clock": "01:00", "color": "#14b8a6"})
        raw_locations.append({"id": "CTOD-2", "type": "CTOD Set HAZ (Saat 02:00 Tepe / Düz)", "angle_deg": 60, "clock": "02:00", "color": "#0d9488"})
        raw_locations.append({"id": "CTOD-3", "type": "CTOD Set WM (Saat 04:00 Yan / Dikey)", "angle_deg": 120, "clock": "04:00", "color": "#14b8a6"})
        raw_locations.append({"id": "CTOD-4", "type": "CTOD Set HAZ (Saat 05:00 Yan / Dikey)", "angle_deg": 150, "clock": "05:00", "color": "#0d9488"})
        raw_locations.append({"id": "CTOD-5", "type": "CTOD Set WM (Saat 07:00 Dip / Tavan)", "angle_deg": 210, "clock": "07:00", "color": "#14b8a6"})
        raw_locations.append({"id": "CTOD-6", "type": "CTOD Set HAZ (Saat 08:00 Dip / Tavan)", "angle_deg": 240, "clock": "08:00", "color": "#0d9488"})
        if not is_category_2:
            raw_locations.append({"id": "CVN-A1", "type": "Charpy CVN Set WM (Saat 03:00 Yan)", "angle_deg": 90, "clock": "03:00", "color": "#f59e0b"})
            raw_locations.append({"id": "CVN-A2", "type": "Charpy CVN Set HAZ (Saat 09:00 Yan)", "angle_deg": 270, "clock": "09:00", "color": "#d97706"})

    # Aynı dikiş grubu (girth vs hot-tap alt dikişleri) içindeki açı çakışmalarını çöz
    seam_groups: Dict[str, List[Dict[str, Any]]] = {}
    for loc in raw_locations:
        seam_key = str(loc.get("weld_seam") or "girth")
        seam_groups.setdefault(seam_key, []).append(loc)

    def _ang_dist(a: float, b: float) -> float:
        d = abs((a - b) % 360.0)
        return min(d, 360.0 - d)

    for seam_items in seam_groups.values():
        min_step = 12.0 if len(seam_items) <= 24 else 8.0
        placed: List[float] = []
        # Öncelik: CVN (12/3/6 saat kadranları) ve CTOD sabit kalır, çakışan SP-* kaydırılır
        prioritized = sorted(
            seam_items,
            key=lambda x: (
                0 if str(x.get("id", "")).startswith("CVN")
                else (1 if str(x.get("id", "")).startswith("CTOD") else 2)
            ),
        )
        for loc in prioritized:
            base_a = float(loc.get("angle_deg", 0.0) or 0.0) % 360.0
            cand = base_a
            if any(_ang_dist(cand, p) < (min_step - 1e-6) for p in placed):
                step_idx = 1
                while step_idx * min_step <= 180.0:
                    found = False
                    for sign in (1.0, -1.0):
                        trial = (base_a + sign * step_idx * min_step) % 360.0
                        if all(_ang_dist(trial, p) >= (min_step - 1e-6) for p in placed):
                            cand = round(trial, 1)
                            found = True
                            break
                    if found:
                        break
                    step_idx += 1
            loc["angle_deg"] = round(cand, 1)
            loc["clock"] = _format_clock_pos(loc["angle_deg"])
            placed.append(loc["angle_deg"])

    # Attach rich standardized dimension metadata to every specimen
    for loc in raw_locations:
        meta = _build_api1104_specimen_meta(str(loc["type"]), wall_thickness_mm, is_thick, float(loc["angle_deg"]), str(loc["clock"]), od_mm=od_mm)
        loc.update(meta)

    return raw_locations

def get_api1104_qualified_thickness_range(
    tested_t_mm: float, 
    category: str = "Category I",
    application_method: str = "manual",
    standard_route: str = "section_5"
) -> Dict[str, Any]:
    """
    API 1104 22nd Edition Wall Thickness Qualified Range:
    
    1. Section 12 (Mechanized - Table 20, 12.5.2.2.b):
       - t <= 4.8 mm (0.188 in.)   -> [t, 2t]
       - 4.8 mm < t <= 9.5 mm      -> [4.8 mm, 2t]
       - 9.5 mm < t < 25.4 mm      -> [0.5t, 2t]
       - t >= 25.4 mm (1.000 in.)  -> [0.5t, unlimited]
       
    2. Annex A (ECA - Table A.1, A.3.2.2.g):
       - Change in nominal wall thickness > +/- 3.18 mm (0.125 in.).
       
    3. Section 5 (Manual / Semiautomatic - Table 1, 5.4.2.2.b & c):
       - Category I:
         i.   t < 3.9 mm (0.154 in.)  -> [t, 2t]
         ii.  3.9 mm <= t <= 25.4 mm   -> [3.9 mm, 2t]
         iii. t > 25.4 mm (1.00 in.)   -> [0.5t, unlimited]
       - Category II:
         Nominal wall thickness +/- 25% [0.75t, 1.25t]
    """
    tested_t_mm = _require_positive(tested_t_mm, "Et kalınlığı (tested_t_mm)")
    app_norm = application_method.lower() if application_method else "manual"
    route_norm = standard_route.lower() if standard_route else "section_5"
    cat_norm = category.upper() if category else "CATEGORY I"

    t_min: float = 0.0
    t_max: Optional[float] = None

    # Annex A (ECA)
    if route_norm == "annex_a":
        delta = 3.18  # Exact 0.125 in. per API 1104 Annex A Clause A.3.2.2.g & Table A.1
        t_min = max(0.1, round(tested_t_mm - delta, 2))
        t_max = round(tested_t_mm + delta, 2)
        return {
            "tested_t_mm": tested_t_mm,
            "category": category,
            "standard_route": "annex_a",
            "t_min_mm": t_min,
            "t_max_mm": t_max,
            "is_unlimited": False,
            "display_range": f"{t_min} mm - {t_max} mm (±3.2 mm)",
            "rule_basis": "API 1104 22. Baskı Annex A Table A.1 & Clause A.3.2.2.g: ECA prosedürlerinde nominal boru et kalınlığında ±3.18 mm (±0.125 in.) değişim Essential Variable'dır."
        }

    # Annex B (In-Service Welding)
    if route_norm == "annex_b":
        if tested_t_mm < 4.8:
            t_min = round(tested_t_mm, 2)
            t_max = 4.80
            rule_text = "API 1104 Annex B Tablo B.1 (B.2.2.1): t < 4.8 mm (0.188 in.) kademesi. Kalan et kalınlığı kalifiye edilenin altına düşemez."
            is_unlimited = False
        elif tested_t_mm <= 9.5:
            t_min = 4.80
            t_max = 9.50
            rule_text = "API 1104 Annex B Tablo B.1 (B.2.2.1): 4.8 mm <= t <= 9.5 mm (0.188 - 0.375 in.) kademesi."
            is_unlimited = False
        else:
            t_min = 9.50
            t_max = None
            rule_text = "API 1104 Annex B Tablo B.1 (B.2.2.1): t > 9.5 mm (0.375 in.) kademesi [9.5 mm, Sınırsız]."
            is_unlimited = True

        return {
            "tested_t_mm": tested_t_mm,
            "category": category,
            "standard_route": "annex_b",
            "t_min_mm": t_min,
            "t_max_mm": t_max,
            "is_unlimited": is_unlimited,
            "display_range": f"{t_min} mm - {t_max} mm" if not is_unlimited else f"{t_min} mm - Sınırsız (Tablo B.1)",
            "rule_basis": rule_text
        }

    # Section 12 (Mechanized / Automatic)
    if app_norm in ["mechanized", "automatic"] or route_norm == "section_12":
        if tested_t_mm <= 4.8:
            t_min = round(tested_t_mm, 2)
            t_max = round(tested_t_mm * 2.0, 2)
            rule_text = "API 1104 Section 12 Table 20 (12.5.2.2.b.1): t <= 4.8 mm (0.188 in.) için [t, 2t]."
            is_unlimited = False
        elif tested_t_mm <= 9.5:
            t_min = 4.80
            t_max = round(tested_t_mm * 2.0, 2)
            rule_text = "API 1104 Section 12 Table 20 (12.5.2.2.b.2): 4.8 mm < t <= 9.5 mm için [4.8 mm, 2t]."
            is_unlimited = False
        elif tested_t_mm < 25.4:
            t_min = round(tested_t_mm * 0.5, 2)
            t_max = round(tested_t_mm * 2.0, 2)
            rule_text = "API 1104 Section 12 Table 20 (12.5.2.2.b.3): 9.5 mm < t < 25.4 mm için [0.5t, 2t]."
            is_unlimited = False
        else:
            t_min = round(tested_t_mm * 0.5, 2)
            t_max = None
            rule_text = "API 1104 Section 12 Table 20 (12.5.2.2.b.4): t >= 25.4 mm (1.000 in.) için [0.5t, Sınırsız]."
            is_unlimited = True

        return {
            "tested_t_mm": tested_t_mm,
            "category": category,
            "standard_route": "section_12",
            "t_min_mm": t_min,
            "t_max_mm": t_max,
            "is_unlimited": is_unlimited,
            "display_range": f"{t_min} mm - {t_max} mm" if not is_unlimited else f"{t_min} mm - Sınırsız (Unlimited)",
            "rule_basis": rule_text
        }

    # Section 5 (Manual / Semiautomatic)
    if cat_norm == "CATEGORY II":
        t_min = round(tested_t_mm * 0.75, 2)
        t_max = round(tested_t_mm * 1.25, 2)
        rule_text = "API 1104 22. Baskı Table 1 (5.4.2.2.c): Category II uyarınca ±%25 nominal et kalınlığı aralığı [0.75t, 1.25t]."
        is_unlimited = False
    else:
        if tested_t_mm < 3.9:
            t_min = round(tested_t_mm, 2)
            t_max = round(tested_t_mm * 2.0, 2)
            rule_text = "API 1104 22. Baskı Table 1 (5.4.2.2.b.i): t < 3.9 mm (0.154 in.) için [t, 2t]."
            is_unlimited = False
        elif tested_t_mm <= 25.4:
            t_min = 3.90
            t_max = round(tested_t_mm * 2.0, 2)
            rule_text = "API 1104 22. Baskı Table 1 (5.4.2.2.b.ii): 3.9 mm <= t <= 25.4 mm için [3.9 mm, 2t]."
            is_unlimited = False
        else:
            t_min = round(tested_t_mm * 0.5, 2)
            t_max = None
            rule_text = "API 1104 22. Baskı Table 1 (5.4.2.2.b.iii): t > 25.4 mm (1.00 in.) için [0.5t, Sınırsız]."
            is_unlimited = True

    return {
        "tested_t_mm": tested_t_mm,
        "category": category,
        "standard_route": "section_5",
        "t_min_mm": t_min,
        "t_max_mm": t_max,
        "is_unlimited": is_unlimited,
        "display_range": f"{t_min} mm - {t_max} mm" if not is_unlimited else f"{t_min} mm - Sınırsız (Unlimited)",
        "rule_basis": rule_text
    }

def calculate_repair_ndt_min_length_mm(repair_length_mm: float) -> Dict[str, Any]:
    """API 1104 §10.6 (Addendum 1) & §10.2.6.2 uyarınca tamir NDT asgari muayene uzunluğu.

    Tamir alanı en az 50 mm (2 in.) olmalı ve NDT muayenesi toplam tamir uzunluğu + her iki
    tarafına 50 mm (toplam +100 mm) boyunca uygulanmalıdır.
    """
    raw_len = _require_positive(repair_length_mm, "repair_length_mm")
    effective_repair_mm = max(raw_len, 50.0)
    margin_each_side_mm = 50.0
    total_ndt_mm = round(effective_repair_mm + 2.0 * margin_each_side_mm, 2)
    return {
        "requested_repair_length_mm": round(raw_len, 2),
        "effective_repair_length_mm": round(effective_repair_mm, 2),
        "margin_each_side_mm": margin_each_side_mm,
        "min_ndt_length_mm": total_ndt_mm,
        "clamped_to_min_repair": raw_len < 50.0,
        "rule": "API 1104 §10.6 (Addendum 1) & §10.2.6.2",
    }


def get_api1104_qualified_diameter_range(
    tested_d_mm: float, 
    application_method: str = "manual",
    standard_route: str = "section_5"
) -> Dict[str, Any]:
    """
    Crucial Rule Distinction:
    - Section 5 (Manual/Semiautomatic): Pipe diameter is NOT an essential variable for procedure qualification.
    - Section 12 (Mechanized - Table 20, 12.5.2.2.d): Pipe diameter IS an essential variable:
      * D < 323.9 mm (12.75 in.) -> [0.5D, 2D]
      * D >= 323.9 mm (12.75 in.) -> [0.5D, unlimited]
    - Annex A (ECA - Table A.1, A.3.2.2.h):
      * Range is [-0.25D, +0.5D] -> [0.75D, 1.5D]
    """
    tested_d_mm = _require_positive(tested_d_mm, "Boru dış çapı (tested_d_mm)")
    app_norm = (application_method or "manual").lower()
    route_norm = (standard_route or "section_5").lower()

    d_min: float = 0.0
    d_max: Optional[float] = None

    if route_norm == "annex_a":
        d_min = round(tested_d_mm * 0.75, 1)
        d_max = round(tested_d_mm * 1.50, 1)
        return {
            "is_essential": True,
            "d_min_mm": d_min,
            "d_max_mm": d_max,
            "display_range": f"{d_min} mm - {d_max} mm (-0.25D ile +0.5D)",
            "rule_basis": "API 1104 Annex A Table A.1 (A.3.2.2.h): ECA prosedürlerinde çap Essential Variable'dır (-%25D / +%50D)."
        }

    if route_norm == "annex_b":
        if tested_d_mm < 114.3:
            d_min = round(tested_d_mm * 0.5, 1)
            d_max = 114.3
            basis = "API 1104 Annex B (B.2.2.2): D < 114.3 mm (4.5 in.) çap kademesi."
        elif tested_d_mm <= 323.9:
            d_min = 114.3
            d_max = 323.9
            basis = "API 1104 Annex B (B.2.2.2): 114.3 mm <= D <= 323.9 mm (4.5 - 12.75 in.) çap kademesi."
        else:
            d_min = 323.9
            d_max = None
            basis = "API 1104 Annex B (B.2.2.2): D > 323.9 mm (12.75 in.) çap kademesi [323.9 mm, Sınırsız]."
        return {
            "is_essential": True,
            "d_min_mm": d_min,
            "d_max_mm": d_max,
            "display_range": f"{d_min} mm - {d_max} mm" if d_max else f"{d_min} mm - Sınırsız (Tablo B.1)",
            "rule_basis": basis
        }
        
    if app_norm in ["mechanized", "automatic"] or route_norm == "section_12":
        if tested_d_mm < 323.9:
            d_min = round(0.5 * tested_d_mm, 1)
            d_max = round(2.0 * tested_d_mm, 1)
            return {
                "is_essential": True,
                "d_min_mm": d_min,
                "d_max_mm": d_max,
                "display_range": f"{d_min} mm - {d_max} mm (0.5D - 2D)",
                "rule_basis": "API 1104 Section 12 Table 20 (12.5.2.2.d.1): D < 323.9 mm için Mekanize kaynakta çap [0.5D, 2D] Essential Variable'dır."
            }
        else:
            d_min = round(0.5 * tested_d_mm, 1)
            return {
                "is_essential": True,
                "d_min_mm": d_min,
                "d_max_mm": None,
                "display_range": f"{d_min} mm - Sınırsız (0.5D - Unlimited)",
                "rule_basis": "API 1104 Section 12 Table 20 (12.5.2.2.d.2): D >= 323.9 mm için Mekanize kaynakta çap [0.5D, Sınırsız] Essential Variable'dır."
            }

    # Manual or Semiautomatic (Section 5)
    return {
        "is_essential": False,
        "d_min_mm": 0.0,
        "d_max_mm": None,
        "display_range": "Tüm Çaplar Kapsam Dahilindedir (All Diameters Qualified)",
        "rule_basis": "API 1104 Section 5 (5.4.2 & Table 1): Manuel ve Yarı-Otomatik alın kaynaklarında boru dış çapı WPS için Essential Variable DEĞİLDİR (Yalnızca kaynakçı yeterliliği ve PQR numune adedini belirler)."
    }
