"""
ASME Boiler and Pressure Vessel Code (BPVC) Engine
Compliant with:
- ASME Section IX (2023 Edition)
  * QW-250 (Welding Variables for SMAW, GMAW, GTAW, FCAW, SAW)
  * Table QW-451.1 / QW-451.2 (Thickness Limits and Test Specimens)
  * QW-403.6 (Impact Testing Minimum Thickness)
  * QW-403.5 & QW-424 (Base Metal P-Numbers & Group Numbers)
  * QW-404 (F-Numbers and A-Numbers)
  * Table QW-461.9 (Position Qualifications)
- ASME Section VIII Division 1 UCS-66 (MDMT & Impact Testing Screening)
"""

import math
import re
from typing import Dict, List, Any, Optional

def get_asme_test_specimens_and_range(
    coupon_thickness_t_mm: float,
    weld_metal_thickness_t_mm: Optional[float] = None,
    welding_process: str = "SMAW",
    side_bend_substitution: bool = False,
    impact_testing_required: bool = False,
    deposit_thickness_t_mm: Optional[float] = None,
    product_form: str = "pipe",
    pipe_od_mm: float = 219.1,
    single_pass_over_13mm: bool = False,
    is_fillet: bool = False,
) -> Dict[str, Any]:
    """
    ASME BPVC Section IX (2023) Table QW-451.1:
    - Thickness limits and required test specimens for procedure qualification (PQR).
    - Note 3: 200 mm max thickness qualified applies to SMAW, SAW, GMAW, PAW, GTAW (single pass <= 13 mm).
    - Note 4: Multiple specimens for coupon thickness > 25 mm (1 in.).
    - Note 5: 4 Transverse Side-Bend tests may be substituted for required face and root bends when T >= 10 mm.
    """
    T = float(coupon_thickness_t_mm)
    effective_t = deposit_thickness_t_mm if deposit_thickness_t_mm is not None else weld_metal_thickness_t_mm
    t = float(effective_t) if effective_t is not None else T
    # NaN/Inf girdiler karşılaştırma zincirlerini sessizce "limitsiz" sonuca düşürür.
    if not math.isfinite(T) or T <= 0:
        raise ValueError("Kupon kalınlığı (T) pozitif ve sonlu olmalıdır.")
    if effective_t is not None and (not math.isfinite(t) or t <= 0):
        raise ValueError("Birikinti/kaynak metal kalınlığı (t) pozitif ve sonlu olmalıdır.")

    tension = 2
    root_bend = 0
    face_bend = 0
    side_bend = 0
    charpy_specimens = 0
    notes = []

    proc_norm = welding_process.upper() if welding_process else "SMAW"

    if is_fillet:
        pf_norm = (product_form or "pipe").lower()
        macro_count = 5 if pf_norm == "plate" else 4
        fig_ref = "Figure QW-462.4(a) (Plaka — 5 kesit)" if pf_norm == "plate" else "Figure QW-462.4(d) (Boru — 4 çeyrek)"
        notes = [
            f"ASME BPVC Section IX Table QW-451.3 ({fig_ref}): Köşe kaynağı prosedür kalifikasyonunda "
            f"çekme veya eğme deneyi yapılmaz; {macro_count} adet makro kesit incelemesi (QW-183) zorunludur.",
            "Table QW-451.3: Başarılı köşe kaynağı PQR tüm temel metal kalınlıklarını ve tüm köşe boyutlarını niteler.",
        ]
        return {
            "standard": "ASME BPVC Section IX (2023)",
            "table_reference": "Table QW-451.3 (Fillet-Weld Procedure Qualification)",
            "coupon_thickness_T_mm": T,
            "deposited_thickness_t_mm": t,
            "qualified_thickness_range": {
                "min_base_metal_mm": 1.5,
                "max_base_metal_mm": 200.0,
                "max_weld_metal_mm": 200.0,
                "display": "Tüm kalınlıklar & Tüm köşe boyutları (QW-451.3)",
            },
            "specimens": {
                "tensile": 0,
                "root_bend": 0,
                "face_bend": 0,
                "side_bend": 0,
                "charpy_impact": 0,
                "macro": macro_count,
                "macro_hardness": macro_count,
            },
            "total_destructive_tests": macro_count,
            "total_destructive_count": macro_count,
            "impact_details": None,
            "rule_basis": f"Table QW-451.3: {macro_count} Makro Kesit ({fig_ref})",
            "notes": notes,
            "footnote_refs": {},
            "footnote_legend": {},
            "layout_coordinates": generate_asme_specimen_locations(
                coupon_thickness_T_mm=T,
                pipe_od_mm=pipe_od_mm,
                product_form=product_form,
                impact_testing_required=False,
                side_bend_substitution=False,
                is_fillet=True,
            ),
        }

    is_note3_eligible_proc = proc_norm in ["SMAW", "SAW", "GMAW", "PAW", "GTAW"]

    # Table QW-451.1 standard thickness ranges
    if T < 1.5:  # < 1/16 in.
        t_min = T
        t_max = 2.0 * T
        root_bend = 2
        face_bend = 2
        rule_range = "T < 1.5 mm (1/16 in): Min = T, Max = 2T (2 Yüz + 2 Kök)"
    elif 1.5 <= T < 10.0:  # 1/16 in. to 3/8 in.
        t_min = 1.5
        t_max = 2.0 * T
        root_bend = 2
        face_bend = 2
        rule_range = "1.5 mm <= T < 10 mm (3/8 in): Min = 1.5 mm, Max = 2T (2 Yüz + 2 Kök)"
    elif 10.0 <= T < 19.0:  # 3/8 in. to 3/4 in.
        t_min = 5.0
        t_max = 2.0 * T
        if side_bend_substitution:
            side_bend = 4
            rule_range = "10 mm <= T < 19 mm: Min = 5 mm, Max = 2T (QW-451.1 Not 5 İkamesi: 4 Yan Eğme)"
            notes.append("QW-451.1 Not 5: 4 adet yan eğme testi, gerekli 2 yüz ve 2 kök eğme testi yerine ikame edilmiştir.")
        else:
            root_bend = 2
            face_bend = 2
            rule_range = "10 mm <= T < 19 mm: Min = 5 mm, Max = 2T (Standart: 2 Yüz + 2 Kök Eğme; Not 5 ile 4 Yan Eğme ikame edilebilir)"
    elif 19.0 <= T < 38.0:  # 3/4 in. to 1.5 in.
        t_min = 5.0
        t_max = 2.0 * T
        side_bend = 4
        rule_range = "19 mm <= T < 38 mm: Min = 5 mm, Max = 2T (4 Yan Eğme / Side Bend)"
    elif 38.0 <= T < 150.0:  # 1.5 in. to 6 in.
        t_min = 5.0
        if is_note3_eligible_proc:
            t_max = 200.0  # 8 in.
            rule_range = f"38 mm <= T < 150 mm: Min = 5 mm, Max = 200 mm (QW-451.1 Not 3 - {proc_norm})"
            notes.append(f"QW-451.1 Not 3 uyarınca {proc_norm} yöntemi için (tek paso <= 13 mm) maks. nitelenen temel metal 200 mm (8 in.) olarak kabul edilmiştir.")
        else:
            t_max = round(2.0 * T, 2)
            rule_range = f"38 mm <= T < 150 mm: Min = 5 mm, Max = 2T ({round(t_max, 2)} mm) - ({proc_norm} Not 3 dışı)"
            notes.append(f"{proc_norm} yöntemi QW-451.1 Not 3 proses muafiyeti kapsamında olmadığından maks. nitelenen kalınlık 2T ({round(t_max, 2)} mm)'dir.")
        side_bend = 4
    else:  # T >= 150.0 mm (6 in. and over)
        t_min = 5.0
        t_max = round(1.33 * T, 2)
        side_bend = 4
        rule_range = f"T >= 150 mm (6 in.): Min = 5 mm, Max = 1.33T ({round(t_max, 2)} mm)"
        notes.append(f"QW-451.1: T >= 150 mm için nitelendirilen azami temel metal kalınlığı 1.33T ({round(t_max, 2)} mm)'dir.")

    # Maximum deposited weld metal thickness (QW-451.1 column)
    if T > 150.0 and t >= 19.0:
        # shortcut: QW-451.1 deposited-weld-metal kolonu tam modellenmedi; muhafazakâr 1.33t
        # uygulanıyor (aşırı nitelendirme yapmamak için). Standarda göre genişletmeden önce teyit et.
        max_deposited_weld_metal = round(1.33 * t, 2)
        notes.append(
            f"QW-451.1: T > 150 mm (6 in.) ve t >= 19 mm için muhafazakâr birikinti sınırı "
            f"1.33t ({max_deposited_weld_metal} mm) uygulandı (standart teyidi gerekir)."
        )
    elif t < 19.0:
        max_deposited_weld_metal = round(2.0 * t, 2)
    else:
        # Note 3 requires eligible process (SMAW, SAW, GMAW spray/pulse/glob, GTAW), t >= 19 mm, AND 38 <= T <= 150
        if is_note3_eligible_proc and 38.0 <= T <= 150.0 and t >= 19.0:
            max_deposited_weld_metal = 200.0  # 8 in.
            notes.append(f"QW-451.1 Not 3: t >= 19 mm, 38 <= T <= 150 mm ve {proc_norm} için nitelenen birikinti metal kalınlığı maks. 200 mm (8 in.)'dir.")
        else:
            # shortcut: QW-451.1 deposited-weld-metal kolonu tam modellenmedi; muhafazakâr 2t.
            max_deposited_weld_metal = round(2.0 * t, 2)

    # Note 4 Multiple Specimen Warning for Heavy Section
    if T > 25.0:
        notes.append("QW-451.1 Not 4: T > 25 mm (1 in.) kalın kuponlarda test makinesi kapasitesine bağlı olarak tek parça veya çoklu dilimlenmiş çekme numuneleri kullanılabilir.")

    # QW-403.6 Impact Testing Minimum Thickness Modification
    asme_impact_details = None
    if impact_testing_required:
        charpy_specimens = 6  # 3 Weld Metal + 3 HAZ per QW-170 / QW-403.6
        asme_impact_details = {
            "total_specimens": 6,
            "total_sets": 2,
            "weld_metal_specimens": 3,
            "haz_specimens": 3,
            "standard_ref": "ASME BPVC Section IX QW-170 / Figure QW-463.1(f) & Section VIII Div. 1 UCS-66/UG-84",
            "acceptance_criteria": "ASME Sec VIII Div 1 UG-84 uyarınca tasarım MDMT sıcaklığında asgari absorbe enerji değerini (tipik min. 27 J ortalama / min. 20 J tekil) sağlamalıdır.",
            "extraction_info": "Kaynak dikiş merkez ekseni (3 adet WM) ve ergime hattından (FL) 1 mm mesafedeki ITAB (3 adet HAZ)."
        }
        notes.append(
            "Charpy Numune Sayısı ve Yerleşim Kuralı (ASME Section IX QW-170 / QW-451.1 / Şekil QW-463.1(f)): "
            "Tasarım kodları (ASME Sec VIII Div 1 UCS-66/UG-84 veya ASME B31.3 §323) darbe tokluğu testi talep ettiğinde; "
            "1 set Kaynak Metali (3 adet) ve 1 set Isı Tesiri Altındaki Bölge (ITAB / HAZ, 3 adet) olmak üzere toplam 6 adet "
            "Charpy V-Notch numunesi zorunludur. Numuneler kupon yüzeyine paralel ve dikiş eksenine dik kesitlerden "
            "(kaynak merkez hattı ve ergime sınırından 1 mm mesafede) çıkarılır. Boru kuponlarında numuneler dikey konumu "
            "temsil eden saat 03:00 (WM) ve 09:00 (HAZ) kadranlarından alınır."
        )
        if T < 6.0:
            t_min_impact = round(T / 2.0, 2)
            # QW-403.6: tokluk testi gerektiğinde bu değer min. nitelenen kalınlığı BELİRLER (min() ile genişletilemez).
            t_min = t_min_impact
            notes.append(f"QW-403.6 uyarınca tokluk testi gerektiğinden min. kalınlık T/2 ({t_min_impact} mm) olarak kısıtlanmıştır.")
        elif 6.0 <= T < 16.0:
            t_min = T
            notes.append(f"QW-403.6 uyarınca tokluk testi gerektiğinden min. kalınlık kupon kalınlığı T ({T} mm) ile sınırlandırılmıştır.")
        else:
            t_min = 16.0
            notes.append("QW-403.6 uyarınca tokluk testi gerektiğinde T >= 16 mm için min. nitelenen kalınlık 16 mm'dir.")

    total_destructive = tension + root_bend + face_bend + side_bend + charpy_specimens

    # QW-403.9: Tek pasoda yatırılan birikinti > 13 mm (0.5 in.) ise,
    # nitelenen maksimum temel metal kalınlığı 2T yerine 1.1T ile SINIRLANDIRILIR.
    # (Bu bir İHLAL değildir; yalnızca kalifiye aralığı daraltır.)
    if single_pass_over_13mm:
        capped = round(1.1 * T, 2)
        if t_max is None or t_max > capped:
            t_max = capped
        rule_range = f"{rule_range} | QW-403.9: tek paso > 13 mm -> maks. temel metal 1.1T ({capped} mm)"
        notes.append(
            f"QW-403.9: Tek pasoda yatırılan birikinti kalınlığı 13 mm (0.5 in.)'yi aştığından, nitelenen maksimum temel metal "
            f"kalınlığı 2T yerine 1.1T = {capped} mm ile sınırlandırılmıştır (ihlal değildir)."
        )

    # ---- Yapısal tablo dipnot eşlemesi (PQR tahmin kartı rozet işaretleri) ----
    footnote_refs: Dict[str, List[str]] = {}
    footnote_legend: Dict[str, Dict[str, str]] = {}

    def _fn(key: str, fid: str, table: str, mark: str, text: str):
        footnote_refs.setdefault(key, [])
        if fid not in footnote_refs[key]:
            footnote_refs[key].append(fid)
        if fid not in footnote_legend:
            footnote_legend[fid] = {"table": table, "mark": mark, "text": text}

    if 10.0 <= T < 19.0:
        if side_bend_substitution and side_bend > 0:
            _fn("side_bend", "QW451-5A", "QW-451.1", "N5",
                "QW-451.1 Not 5: 4 adet yan eğme testi, gerekli 2 yüz ve 2 kök eğme testi yerine ikame edilmiştir.")
        elif root_bend > 0 or face_bend > 0:
            for _k, _v in (("root_bend", root_bend), ("face_bend", face_bend)):
                if _v > 0:
                    _fn(_k, "QW451-5B", "QW-451.1", "N5",
                        "QW-451.1 Not 5: 10 mm ≤ T < 19 mm aralığında gerekli 2 yüz + 2 kök eğme yerine 4 yan eğme ikame edilebilir (yan eğme ikamesi kutusu).")
    if 38.0 <= T < 150.0 and side_bend > 0:
        if is_note3_eligible_proc:
            _fn("side_bend", "QW451-3", "QW-451.1", "N3",
                f"QW-451.1 Not 3 uyarınca {proc_norm} yöntemi için (tek paso <= 13 mm) maks. nitelenen temel metal 200 mm (8 in.) olarak kabul edilmiştir.")
        else:
            _fn("side_bend", "QW451-3", "QW-451.1", "N3",
                f"{proc_norm} yöntemi QW-451.1 Not 3 proses muafiyeti kapsamında olmadığından maks. nitelenen kalınlık 2T'dir.")
    if T > 25.0 and tension > 0:
        _fn("tensile", "QW451-4", "QW-451.1", "N4",
            "QW-451.1 Not 4: T > 25 mm (1 in.) kalın kuponlarda test makinesi kapasitesine bağlı olarak tek parça veya çoklu dilimlenmiş çekme numuneleri kullanılabilir.")
    if impact_testing_required and charpy_specimens > 0:
        if T < 6.0:
            _qt = f"QW-403.6 uyarınca tokluk testi gerektiğinden min. kalınlık T/2 ({round(T / 2.0, 2)} mm) olarak kısıtlanmıştır."
        elif T < 16.0:
            _qt = f"QW-403.6 uyarınca tokluk testi gerektiğinden min. kalınlık kupon kalınlığı T ({T} mm) ile sınırlandırılmıştır."
        else:
            _qt = "QW-403.6 uyarınca tokluk testi gerektiğinde T >= 16 mm için min. nitelenen kalınlık 16 mm'dir."
        _fn("charpy_impact", "QW403-6", "QW-403.6", "QW", _qt)

    return {
        "standard": "ASME BPVC Section IX (2023)",
        "table_reference": "Table QW-451.1",
        "coupon_thickness_T_mm": T,
        "deposited_thickness_t_mm": t,
        "qualified_thickness_range": {
            "min_base_metal_mm": round(t_min, 2),
            "max_base_metal_mm": round(t_max, 2),
            "max_weld_metal_mm": max_deposited_weld_metal,
            "display": f"{round(t_min, 2)} mm - {round(t_max, 2)} mm (Kaynak metali maks: {max_deposited_weld_metal} mm)"
        },
        "specimens": {
            "tensile": tension,
            "root_bend": root_bend,
            "face_bend": face_bend,
            "side_bend": side_bend,
            "charpy_impact": charpy_specimens
        },
        "total_destructive_tests": total_destructive,
        "total_destructive_count": total_destructive,
        "impact_details": asme_impact_details,
        "rule_basis": rule_range,
        "notes": notes,
        "footnote_refs": footnote_refs,
        "footnote_legend": footnote_legend,
        "layout_coordinates": generate_asme_specimen_locations(
            coupon_thickness_T_mm=T,
            pipe_od_mm=pipe_od_mm,
            product_form=product_form,
            impact_testing_required=impact_testing_required,
            side_bend_substitution=side_bend_substitution
        )
    }

def evaluate_asme_p_number_scope(
    pqr_p_no: int,
    pqr_group_no: int,
    wps_p_no: int,
    wps_group_no: int,
    impact_testing_required: bool = False
) -> Dict[str, Any]:
    """
    ASME Section IX QW-424.1 Base Metal Qualification Scope:
    - Without Impact Testing: One P-Number qualifies all Group Numbers in that P-Number (QW-424.1).
    - With Impact Testing (QW-403.5): Group Number is a Supplementary Essential Variable!
      P-No X Group Y only qualifies P-No X Group Y.
    """
    if pqr_p_no != wps_p_no:
        return {
            "is_compliant": False,
            "rule": "ASME Section IX QW-424.1",
            "details": f"P-Number Değişimi: PQR (P-No {pqr_p_no}), WPS (P-No {wps_p_no}) için geçerli değildir! Requalification zorunludur."
        }

    if impact_testing_required:
        if pqr_group_no != wps_group_no:
            return {
                "is_compliant": False,
                "rule": "ASME Section IX QW-403.5",
                "details": (
                    f"UYGUNSUZLUK (QW-403.5): Darbe tokluğu testi gerektiği için P-No {pqr_p_no} içindeki "
                    f"Grup Numarası değişimi (PQR Gr. {pqr_group_no} -> WPS Gr. {wps_group_no}) "
                    "Supplementary Essential Variable ihlalidir! Requalification gerekir."
                )
            }
        else:
            return {
                "is_compliant": True,
                "rule": "ASME Section IX QW-403.5",
                "details": f"Tokluk şartı altında P-No {pqr_p_no} Grup {pqr_group_no} eşleşmesi tam uyumludur."
            }
    else:
        return {
            "is_compliant": True,
            "rule": "ASME Section IX QW-424.1",
            "details": f"Uygun (QW-424.1): Tokluk aranmadığı için P-No {pqr_p_no} tüm grup numaralarını kapsar."
        }

def evaluate_asme_ucs66_impact_requirement(
    material_spec: str,
    thickness_mm: float,
    mdmt_celsius: float,
    coincident_ratio: float = 1.0,
    pwht_applied: bool = False
) -> Dict[str, Any]:
    """
    ASME Section VIII Div 1 Impact Testing Exemption & Screening:
    - Austenitic Stainless Steels (Part UHA-51): Exempt down to -196°C (-320°F).
    - Carbon & Low Alloy Steels:
      1. Figure UCS-66 Curves (A, B, C, D) governing unadjusted exemption temperature.
      2. Figure UCS-66.1 reduction for coincident stress ratio (R = design_stress / allowable_stress).
      3. UCS-68(c) PWHT bonus (-17°C / -30°F) when PWHT is performed when not otherwise required.
    """
    mat_upper = material_spec.upper() if material_spec else ""
    
    # 1. High Alloy / Austenitic Stainless Steels -> ASME Section VIII Div 1 Part UHA-51
    if any(ss in mat_upper for ss in ["304", "316", "TP304", "TP316", "304L", "316L", "SA-312", "A312"]):
        is_exempt = mdmt_celsius >= -196.0
        return {
            "material_spec": material_spec,
            "standard_regime": "ASME Section VIII Div 1 Part UHA-51 (High Alloy Steels)",
            "governing_code": "UHA-51",
            "curve": "N/A (Austenitic - UHA-51)",
            "thickness_mm": thickness_mm,
            "mdmt_celsius": mdmt_celsius,
            "coincident_ratio": coincident_ratio,
            "pwht_applied": pwht_applied,
            "base_exempt_temp_celsius": -196.0,
            "ratio_reduction_celsius": 0.0,
            "pwht_reduction_celsius": 0.0,
            "threshold_temp_celsius": -196.0,
            "requires_impact_test": not is_exempt,
            "reason": (
                f"Östenitik paslanmaz çelik ({material_spec}), ASME Section VIII Div 1 Part UHA-51 "
                f"kapsamında değerlendirilir (UCS-66 karbon çeliği eğrilerine tabi değildir). "
                f"Tasarım sıcaklığı MDMT ({mdmt_celsius}°C) >= -196°C olduğu için UHA-51(d) uyarınca "
                f"KAYNAK PROSEDÜRÜ İÇİN CHARPY DARBE TESTİNDEN MUAFTIR."
                if is_exempt else
                f"MDMT ({mdmt_celsius}°C) kriyo-sınır olan -196°C'nin altındadır; özel UHA-51 darbe testi gerekir."
            )
        }

    # 2. Carbon & Low Alloy Steels -> ASME Section VIII Div 1 Figure UCS-66
    curve_mapping = {
        "SA-106 Gr. A": "B",
        "SA-106 Gr. B": "B",
        "SA-106 Gr. C": "B",
        "SA-516 Gr. 60": "B",
        "SA-516 Gr. 65": "B",
        "SA-516 Gr. 70": "B",
        "SA-516 Gr. 70 (As-Rolled)": "B",
        "SA-516 Gr. 70 (Normalized)": "D",
        "SA-516 Gr. 70 (Normalized / Fine Grain)": "D",
        "SA-53 Gr. B": "B",  # Seamless (Type S) or ERW (Type E) is Curve B per UCS-66
        "SA-53 Gr. B (Type E/S)": "B",
        "SA-53 Gr. B (Type E/S - Seamless/ERW)": "B",
        "SA-53 Gr. B (Type F)": "A",
        "SA-53 Gr. B (Type F - Furnace Butt Welded)": "A",
        "SA-333 Gr. 6": "D",
        "SA-335 P11": "C",
        "SA-335 P22": "C",
        "SA-335 P5": "C",
        "SA-335 P5 (5Cr-0.5Mo)": "C",
        "SA-335 P9": "C",
        "SA-335 P9 (9Cr-1Mo)": "C"
    }
    curve = curve_mapping.get(material_spec, "B")

    # Figure UCS-66 Tabular Curve Coordinates in mm vs Celsius
    ucs66_curve_points = {
        "A": [(2.5, 15.0), (10.0, 15.0), (15.0, 24.0), (25.0, 35.0), (38.0, 44.0), (50.0, 49.0), (75.0, 57.0), (100.0, 65.0), (150.0, 75.0)],
        "B": [(2.5, -29.0), (6.0, -18.0), (10.0, -7.0), (15.0, 1.0), (25.0, 10.0), (38.0, 22.0), (50.0, 31.0), (75.0, 43.0), (100.0, 52.0), (150.0, 62.0)],
        "C": [(2.5, -48.0), (6.0, -32.0), (10.0, -20.0), (15.0, -15.0), (25.0, -8.0), (38.0, 4.0), (50.0, 16.0), (75.0, 32.0), (100.0, 42.0), (150.0, 53.0)],
        "D": [(2.5, -48.0), (6.0, -48.0), (10.0, -45.0), (15.0, -40.0), (25.0, -32.0), (38.0, -18.0), (50.0, -4.0), (75.0, 16.0), (100.0, 28.0), (150.0, 42.0)],
    }
    pts = ucs66_curve_points.get(curve, ucs66_curve_points["B"])
    t_val = max(2.5, float(thickness_mm))
    if t_val <= pts[0][0]:
        base_exempt_temp = pts[0][1]
    elif t_val >= pts[-1][0]:
        base_exempt_temp = pts[-1][1]
    else:
        base_exempt_temp = pts[-1][1]
        for i in range(len(pts) - 1):
            t1, temp1 = pts[i]
            t2, temp2 = pts[i + 1]
            if t1 <= t_val <= t2:
                base_exempt_temp = temp1 + (t_val - t1) / (t2 - t1) * (temp2 - temp1)
                break

    # Figure UCS-66.1 Coincident Ratio Temperature Reduction
    # R = coincident_ratio (design stress / allowable stress)
    r = max(0.2, min(1.0, float(coincident_ratio)))
    if r >= 1.0:
        ratio_reduction = 0.0
    elif r <= 0.35:
        ratio_reduction = 55.6
    else:
        red_pts = [(1.0, 0.0), (0.9, 5.6), (0.8, 11.1), (0.7, 18.9), (0.6, 27.8), (0.5, 36.7), (0.4, 45.6), (0.35, 55.6)]
        ratio_reduction = 55.6
        for i in range(len(red_pts) - 1):
            r1, d1 = red_pts[i]
            r2, d2 = red_pts[i + 1]
            if r2 <= r <= r1:
                ratio_reduction = d1 + (r1 - r) / (r1 - r2) * (d2 - d1)
                break

    # UCS-68(c) PWHT Temperature Reduction (17°C / 30°F) — yalnız P-No 1 karbon çelikleri için.
    # Tam spec eşleşmesi: "SA-53" alt-dizisi "SA-533"ü yanlışlıkla yakalamamalı.
    _is_pno1 = bool(re.match(r"^(?:SA|A)-(?:53|105|106|178|192|210|299|333|350|515|516)\b", mat_upper))
    pwht_reduction = 17.0 if (pwht_applied and _is_pno1) else 0.0

    threshold_temp = base_exempt_temp - ratio_reduction - pwht_reduction

    # Lower bound limits per UCS-66(b)(1)(b) (-48°C / -55°F) or UCS-66(b)(3) (-105°C for R <= 0.35)
    min_cap = -105.0 if r <= 0.35 else -48.0
    threshold_temp = max(min_cap, threshold_temp)

    requires_impact = mdmt_celsius < threshold_temp

    return {
        "material_spec": material_spec,
        "standard_regime": "ASME Section VIII Div 1 Figure UCS-66 (Carbon & Low-Alloy Steels)",
        "governing_code": "UCS-66 / UCS-66.1 / UCS-68(c)",
        "curve": curve,
        "thickness_mm": thickness_mm,
        "mdmt_celsius": mdmt_celsius,
        "coincident_ratio": round(r, 2),
        "pwht_applied": bool(pwht_applied),
        "base_exempt_temp_celsius": round(base_exempt_temp, 1),
        "ratio_reduction_celsius": round(ratio_reduction, 1),
        "pwht_reduction_celsius": round(pwht_reduction, 1),
        "threshold_temp_celsius": round(threshold_temp, 1),
        "requires_impact_test": requires_impact,
        "screening_method": "ASME Section VIII Div 1 Tabüler UCS-66 + Şekil UCS-66.1 + UCS-68(c)",
        "engineering_disclaimer": "Mühendislik Şerhi: Bu hesaplama ASME Section VIII Div. 1 Şekil UCS-66 eğrileri, Şekil UCS-66.1 coincident ratio düşümü ve UCS-68(c) PWHT indirimi baz alınarak gerçekleştirilmiştir. Nihai imalat onayı için UG-84 darbe tokluğu test hükümleri doğrulanmalıdır.",
        "reason": (
            f"MDMT ({mdmt_celsius}°C), ASME Sec VIII Div 1 Şekil UCS-66 Eğri {curve} için "
            f"hesaplanan düzeltilmiş muafiyet sınırının ({round(threshold_temp, 1)}°C) altındadır. "
            f"[Temel Muafiyet: {round(base_exempt_temp, 1)}°C, Gerilme Oranı İndirimi: -{round(ratio_reduction, 1)}°C, "
            f"PWHT İndirimi: -{round(pwht_reduction, 1)}°C]. "
            "KAYNAK PROSEDÜRÜ İÇİN CHARPY DARBE TOKLUĞU TESTİ ZORUNLUDUR! "
            "(Section IX Supplementary Essential Variables devreye girer)."
            if requires_impact else
            f"MDMT ({mdmt_celsius}°C), ASME UCS-66 düzeltilmiş muafiyet sınırının ({round(threshold_temp, 1)}°C) "
            f"üzerindedir [Temel: {round(base_exempt_temp, 1)}°C, Oran İndirimi: -{round(ratio_reduction, 1)}°C, "
            f"PWHT: -{round(pwht_reduction, 1)}°C]. "
            "Standart darbe testi muafiyeti (Exempt) geçerlidir."
        )
    }

# Backward compatible alias
check_asme_ucs66_impact_requirement = evaluate_asme_ucs66_impact_requirement

def _get_asme_charpy_dimensions(t: float) -> Dict[str, Any]:
    """
    ASME Section IX QW-170 / ASTM A370 Tablo 9 uyarınca kupon et kalınlığına (t) göre
    Charpy V-Notch numune boyutlarını ve gösterim metnini türetir:
    - t >= 10.0 mm: Tam boy (Full-size) 10 × 10 mm
    - 7.5 <= t < 10.0 mm: 3/4 Alt boy (Sub-size) 10 × 7.5 mm
    - 5.0 <= t < 7.5 mm: 1/2 Alt boy (Sub-size) 10 × 5.0 mm
    - 2.5 <= t < 5.0 mm: 1/4 Alt boy (Sub-size) 10 × 2.5 mm
    - t < 2.5 mm: Kısıtlı alt boy 10 × t mm
    """
    if t >= 10.0:
        th_dim = 10.0
        subsize_name = "Full-size 10×10 mm"
    elif t >= 7.5:
        th_dim = 7.5
        subsize_name = "3/4 Alt Boy 10×7.5 mm"
    elif t >= 5.0:
        th_dim = 5.0
        subsize_name = "1/2 Alt Boy 10×5.0 mm"
    elif t >= 2.5:
        th_dim = 2.5
        subsize_name = "1/4 Alt Boy 10×2.5 mm"
    else:
        th_dim = round(t, 2)
        subsize_name = f"Kısıtlı Alt Boy 10×{th_dim:.1f} mm"

    display_str = f"55 × 10 × {th_dim:.1f} mm (3 Adet - {subsize_name})"
    return {
        "length_mm": 55.0,
        "width_mm": 10.0,
        "thickness_mm": th_dim,
        "reduced_width_mm": 10.0,
        "notch_depth_mm": 2.0,
        "notch_angle_deg": 45.0,
        "corner_radius_mm": 0.25,
        "display_str": display_str,
        "subsize_name": subsize_name,
    }

def generate_asme_specimen_locations(
    coupon_thickness_T_mm: float,
    pipe_od_mm: float = 219.1,
    product_form: str = "pipe",
    impact_testing_required: bool = False,
    side_bend_substitution: bool = False,
    is_fillet: bool = False,
) -> List[Dict[str, Any]]:
    """
    Generates authentic 3D specimen coordinates, standard figures, and CAD dimensions
    adhering to ASME Section IX QW-463.1(d)/(e) for Pipe, QW-463.1(a) for Plate,
    and QW-462.4(a)/(d) for Fillet welds.
    """
    t = round(coupon_thickness_T_mm, 2)
    locations = []

    if is_fillet:
        if product_form == "plate":
            locations = [{
                "id": "ASME-PL-DISC1",
                "type": "Discard (Atık Uç)",
                "shape_type": "discard",
                "standard_ref": "ASME QW-462.4(a)",
                "clock": "Üst Kenar",
                "angle_deg": 0,
                "color": "#64748b",
                "dimensions": {"length_mm": 150.0, "width_mm": 25.0, "thickness_mm": t, "reduced_width_mm": 25.0, "display_str": f"150 × 25 × {t} mm (Atık)"},
                "test_purpose": "Kupon Başlangıç Atık Kesiti.",
                "acceptance_criteria": "Test edilmez, hurdaya ayrılır.",
                "extraction_location": "Plaka başlangıç kenarı",
            }]
            for i in range(1, 6):
                locations.append({
                    "id": f"ASME-PL-MAC{i}",
                    "type": f"Macro Examination {i} (Köşe)",
                    "shape_type": "macro_hardness",
                    "standard_ref": "ASME Figure QW-462.4(a) / QW-183",
                    "clock": f"Kesit {i}/5",
                    "angle_deg": 0,
                    "color": "#f59e0b",
                    "dimensions": {"length_mm": 50.0, "width_mm": 25.0, "thickness_mm": t, "reduced_width_mm": 25.0, "display_str": f"50 × 25 × {t} mm (Makro)"},
                    "test_purpose": "Köşe Kaynağı Makroskopik İnceleme (QW-183) - Kök nüfuziyeti ve tam ergime.",
                    "acceptance_criteria": "Çatlak olmamalı, kök füzyonu tam ve eşit bacak farkı <= 3.2 mm olmalıdır.",
                    "extraction_location": f"Köşe dikişi boyunca 5 eşit kesitten {i}. bölüm",
                })
            locations.append({
                "id": "ASME-PL-DISC2",
                "type": "Discard (Atık Uç)",
                "shape_type": "discard",
                "standard_ref": "ASME QW-462.4(a)",
                "clock": "Alt Kenar",
                "angle_deg": 0,
                "color": "#64748b",
                "dimensions": {"length_mm": 150.0, "width_mm": 25.0, "thickness_mm": t, "reduced_width_mm": 25.0, "display_str": f"150 × 25 × {t} mm (Atık)"},
                "test_purpose": "Kupon Bitiş Atık Kesiti.",
                "acceptance_criteria": "Test edilmez, hurdaya ayrılır.",
                "extraction_location": "Plaka bitiş kenarı",
            })
        else:
            clocks_pipe = [(0, "12:00", "Tepe"), (90, "03:00", "Sağ"), (180, "06:00", "Dip"), (270, "09:00", "Sol")]
            for idx, (ang, clk, desc) in enumerate(clocks_pipe, start=1):
                locations.append({
                    "id": f"ASME-F-MAC{idx}",
                    "type": f"Macro Examination {idx} ({clk})",
                    "shape_type": "macro_hardness",
                    "standard_ref": "ASME Figure QW-462.4(d) / QW-183",
                    "angle_deg": ang,
                    "clock": clk,
                    "color": "#f59e0b",
                    "dimensions": {"length_mm": 50.0, "width_mm": 25.0, "thickness_mm": t, "reduced_width_mm": 25.0, "display_str": f"50 × 25 × {t} mm (Makro)"},
                    "test_purpose": "Köşe Kaynağı Makroskopik İnceleme (QW-183) - Tam kök nüfuziyeti ve füzyon.",
                    "acceptance_criteria": "Çatlak yok; köke kadar tam ergime ve bacak farkı <= 3.2 mm.",
                    "extraction_location": f"Saat {clk} ({ang}°) - {desc} kadran",
                })
        return locations

    use_side_bends = (coupon_thickness_T_mm >= 19.0) or (side_bend_substitution and coupon_thickness_T_mm >= 10.0)

    if product_form == "plate":
        # ASME Section IX Figure QW-463.1(a) Plate Order:
        # Discard (top) -> Tensile 1 -> Root/Side 1 -> Face/Side 1 -> Root/Side 2 -> Face/Side 2 -> Tensile 2 -> Discard (bottom)
        bend_w = 10.0 if use_side_bends else 38.0
        bend_type_root_1 = "Side Bend 1" if use_side_bends else "Root Bend 1"
        bend_type_face_1 = "Side Bend 2" if use_side_bends else "Face Bend 1"
        bend_type_root_2 = "Side Bend 3" if use_side_bends else "Root Bend 2"
        bend_type_face_2 = "Side Bend 4" if use_side_bends else "Face Bend 2"
        b_shape_root = "side_bend" if use_side_bends else "root_bend"
        b_shape_face = "side_bend" if use_side_bends else "face_bend"

        locations = [
            {
                "id": "ASME-PL-DISC1",
                "type": "Discard (Atık Uç)",
                "shape_type": "discard",
                "standard_ref": "ASME QW-463.1(a)",
                "clock": "Üst Kenar",
                "angle_deg": 0,
                "color": "#64748b",
                "dimensions": {"length_mm": 150.0, "width_mm": 25.4, "thickness_mm": t, "reduced_width_mm": 25.4, "display_str": f"150 × 25.4 × {t} mm (Atık)"},
                "test_purpose": "Kupon Başlangıç Atık Kesiti - Kararsız ark ve krater kusurları elenir.",
                "acceptance_criteria": "Test edilmez, hurdaya ayrılır.",
                "extraction_location": "Plaka üst kenarından min. 25 mm"
            },
            {
                "id": "ASME-PL-T1",
                "type": "Tensile 1 (Reduced Section)",
                "shape_type": "tensile",
                "standard_ref": "ASME Figure QW-462.1(a)",
                "clock": "Üst Kesit",
                "angle_deg": 0,
                "color": "#10b981",
                "dimensions": {"length_mm": 250.0, "width_mm": 30.0, "reduced_width_mm": 19.0, "thickness_mm": t, "corner_radius_mm": 25.0, "display_str": f"250 × 19.0 × {t} mm (R: 25 mm)"},
                "test_purpose": "Çekme Testi (QW-150) - Enine daraltılmış kesit minimum çekme mukavemeti.",
                "acceptance_criteria": "Kopma gerilmesi ana metal minimum çekme mukavemeti (UTS) üzerinde olmalıdır (QW-153).",
                "extraction_location": "Plaka dikişine dik, üst çeyrek"
            },
            {
                "id": "ASME-PL-B1",
                "type": bend_type_root_1,
                "shape_type": b_shape_root,
                "standard_ref": "ASME Figure QW-462.2",
                "clock": "Üst-Orta",
                "angle_deg": 0,
                "color": "#3b82f6",
                "dimensions": {"length_mm": 150.0, "width_mm": bend_w, "thickness_mm": t, "reduced_width_mm": bend_w, "corner_radius_mm": 3.0, "display_str": f"150 × {bend_w} × {t} mm"},
                "test_purpose": "Enine Eğme Testi (QW-160) - Füzyon ve iç nüfuziyet sürekliliği.",
                "acceptance_criteria": "180° mandrel etrafında bükmede 3.2 mm'den büyük süreksizlik olmamalıdır (QW-163).",
                "extraction_location": "Plaka dikişine dik, orta-üst bölge"
            },
            {
                "id": "ASME-PL-B2",
                "type": bend_type_face_1,
                "shape_type": b_shape_face,
                "standard_ref": "ASME Figure QW-462.2",
                "clock": "Orta Kesit",
                "angle_deg": 0,
                "color": "#6366f1",
                "dimensions": {"length_mm": 150.0, "width_mm": bend_w, "thickness_mm": t, "reduced_width_mm": bend_w, "corner_radius_mm": 3.0, "display_str": f"150 × {bend_w} × {t} mm"},
                "test_purpose": "Enine Eğme Testi (QW-160) - Yüzey füzyonu ve yanma çentikleri.",
                "acceptance_criteria": "180° mandrel etrafında bükmede 3.2 mm'den büyük süreksizlik olmamalıdır.",
                "extraction_location": "Plaka dikişine dik, plaka merkezi"
            },
            {
                "id": "ASME-PL-B3",
                "type": bend_type_root_2,
                "shape_type": b_shape_root,
                "standard_ref": "ASME Figure QW-462.2",
                "clock": "Orta-Alt",
                "angle_deg": 0,
                "color": "#3b82f6",
                "dimensions": {"length_mm": 150.0, "width_mm": bend_w, "thickness_mm": t, "reduced_width_mm": bend_w, "corner_radius_mm": 3.0, "display_str": f"150 × {bend_w} × {t} mm"},
                "test_purpose": "Enine Eğme Testi (QW-160) - İkinci kök/yan füzyon sürekliliği.",
                "acceptance_criteria": "180° mandrel etrafında bükmede 3.2 mm'den büyük süreksizlik olmamalıdır.",
                "extraction_location": "Plaka dikişine dik, orta-alt bölge"
            },
            {
                "id": "ASME-PL-B4",
                "type": bend_type_face_2,
                "shape_type": b_shape_face,
                "standard_ref": "ASME Figure QW-462.2",
                "clock": "Alt-Orta",
                "angle_deg": 0,
                "color": "#6366f1",
                "dimensions": {"length_mm": 150.0, "width_mm": bend_w, "thickness_mm": t, "reduced_width_mm": bend_w, "corner_radius_mm": 3.0, "display_str": f"150 × {bend_w} × {t} mm"},
                "test_purpose": "Enine Eğme Testi (QW-160) - İkinci yüzey/yan füzyon kontrolü.",
                "acceptance_criteria": "180° mandrel etrafında bükmede 3.2 mm'den büyük süreksizlik olmamalıdır.",
                "extraction_location": "Plaka dikişine dik, alt-orta bölge"
            },
            {
                "id": "ASME-PL-T2",
                "type": "Tensile 2 (Reduced Section)",
                "shape_type": "tensile",
                "standard_ref": "ASME Figure QW-462.1(a)",
                "clock": "Alt Kesit",
                "angle_deg": 0,
                "color": "#10b981",
                "dimensions": {"length_mm": 250.0, "width_mm": 30.0, "reduced_width_mm": 19.0, "thickness_mm": t, "corner_radius_mm": 25.0, "display_str": f"250 × 19.0 × {t} mm (R: 25 mm)"},
                "test_purpose": "Çekme Testi (QW-150) - Doğrulayıcı ikinci çekme deneyi.",
                "acceptance_criteria": "Kopma gerilmesi ana metal minimum çekme mukavemeti (UTS) üzerinde olmalıdır (QW-153).",
                "extraction_location": "Plaka dikişine dik, alt çeyrek"
            },
            {
                "id": "ASME-PL-DISC2",
                "type": "Discard (Atık Uç)",
                "shape_type": "discard",
                "standard_ref": "ASME QW-463.1(a)",
                "clock": "Alt Kenar",
                "angle_deg": 0,
                "color": "#64748b",
                "dimensions": {"length_mm": 150.0, "width_mm": 25.4, "thickness_mm": t, "reduced_width_mm": 25.4, "display_str": f"150 × 25.4 × {t} mm (Atık)"},
                "test_purpose": "Kupon Bitiş Atık Kesiti - Krater çatlakları ve bitiş süreksizlikleri elenir.",
                "acceptance_criteria": "Test edilmez, hurdaya ayrılır.",
                "extraction_location": "Plaka alt kenarından min. 25 mm"
            }
        ]

        if impact_testing_required:
            cvn_dims = _get_asme_charpy_dimensions(t)
            locations.insert(6, {
                "id": "ASME-PL-CVN1",
                "type": "Charpy CVN Set (Weld Metal)",
                "shape_type": "charpy_cvn",
                "standard_ref": "ASME QW-463.1(f) / ASTM A370",
                "clock": "Dikiş Hattı",
                "angle_deg": 0,
                "color": "#f59e0b",
                "dimensions": cvn_dims,
                "test_purpose": "Darbe Tokluğu Testi (QW-170) - Kaynak metali çentik darbe enerjisi.",
                "acceptance_criteria": "Tasarım kodu (ASME Sec VIII Div 1 UCS-68/UG-84) kriterlerini karşılamalıdır.",
                "extraction_location": "Kaynak metali merkez ekseni (3 numune)"
            })
            locations.insert(7, {
                "id": "ASME-PL-CVN2",
                "type": "Charpy CVN Set (HAZ / ITAB)",
                "shape_type": "charpy_cvn",
                "standard_ref": "ASME QW-463.1(f) / ASTM A370",
                "clock": "ITAB Hattı",
                "angle_deg": 0,
                "color": "#f59e0b",
                "dimensions": cvn_dims,
                "test_purpose": "Darbe Tokluğu Testi (QW-170) - Isı Tesiri Altındaki Bölge (ITAB) darbe enerjisi.",
                "acceptance_criteria": "Ergime hattından 1 mm mesafede ITAB darbe kriterini sağlamalıdır.",
                "extraction_location": "Kaynak ergime sınırı / ITAB (3 numune)"
            })
    else:
        # ASME Section IX Figure QW-463.1(d) & (e) Pipe Layout (4 Quadrants)
        bend_w = 10.0 if use_side_bends else 38.0
        bend_type_1 = "Side Bend 1" if use_side_bends else "Root Bend 1"
        bend_type_2 = "Side Bend 2" if use_side_bends else "Face Bend 1"
        b_shape_1 = "side_bend" if use_side_bends else "root_bend"
        b_shape_2 = "side_bend" if use_side_bends else "face_bend"

        locations = [
            {
                "id": "ASME-T1",
                "type": "Tensile 1 (Reduced Section)",
                "shape_type": "tensile",
                "standard_ref": "ASME Figure QW-462.1(b)",
                "angle_deg": 45,
                "clock": "01:30",
                "color": "#10b981",
                "dimensions": {"length_mm": 250.0, "width_mm": 30.0, "reduced_width_mm": 19.0, "thickness_mm": t, "corner_radius_mm": 25.0, "display_str": f"250 × 19.0 × {t} mm (R: 25 mm)"},
                "test_purpose": "Çekme Testi (QW-150) - Üst sağ çeyrek mukavemet doğrulaması.",
                "acceptance_criteria": "Kopma gerilmesi ana metal minimum çekme mukavemeti (UTS) üzerinde olmalıdır (QW-153).",
                "extraction_location": "Saat 01:30 (45°) - Üst sağ kadran"
            },
            {
                "id": "ASME-B1",
                "type": bend_type_1,
                "shape_type": b_shape_1,
                "standard_ref": "ASME Figure QW-462.2",
                "angle_deg": 135,
                "clock": "04:30",
                "color": "#3b82f6",
                "dimensions": {"length_mm": 150.0, "width_mm": bend_w, "thickness_mm": t, "reduced_width_mm": bend_w, "corner_radius_mm": 3.0, "display_str": f"150 × {bend_w} × {t} mm"},
                "test_purpose": "Enine Eğme Testi (QW-160) - Kök/yan füzyon sürekliliği.",
                "acceptance_criteria": "180° bükmede 3.2 mm'den büyük süreksizlik olmamalıdır (QW-163).",
                "extraction_location": "Saat 04:30 (135°) - Alt sağ kadran"
            },
            {
                "id": "ASME-T2",
                "type": "Tensile 2 (Reduced Section)",
                "shape_type": "tensile",
                "standard_ref": "ASME Figure QW-462.1(b)",
                "angle_deg": 225,
                "clock": "07:30",
                "color": "#10b981",
                "dimensions": {"length_mm": 250.0, "width_mm": 30.0, "reduced_width_mm": 19.0, "thickness_mm": t, "corner_radius_mm": 25.0, "display_str": f"250 × 19.0 × {t} mm (R: 25 mm)"},
                "test_purpose": "Çekme Testi (QW-150) - Alt sol çeyrek mukavemet doğrulaması.",
                "acceptance_criteria": "Kopma gerilmesi ana metal minimum çekme mukavemeti (UTS) üzerinde olmalıdır (QW-153).",
                "extraction_location": "Saat 07:30 (225°) - Alt sol kadran"
            },
            {
                "id": "ASME-B3",
                "type": "Side Bend 3" if use_side_bends else "Root Bend 2",
                "shape_type": "side_bend" if use_side_bends else "root_bend",
                "standard_ref": "ASME Figure QW-462.2",
                "angle_deg": 315,
                "clock": "10:30",
                "color": "#3b82f6",
                "dimensions": {"length_mm": 150.0, "width_mm": bend_w, "thickness_mm": t, "reduced_width_mm": bend_w, "corner_radius_mm": 3.0, "display_str": f"150 × {bend_w} × {t} mm"},
                "test_purpose": "Enine Eğme Testi (QW-160) - Kök/yan füzyon kontrolü (ASME-B1 karşısı).",
                "acceptance_criteria": "180° bükmede 3.2 mm'den büyük çatlak olmamalıdır.",
                "extraction_location": "Saat 10:30 (315°) - Üst sol kadran"
            },
            {
                "id": "ASME-B2",
                "type": bend_type_2,
                "shape_type": b_shape_2,
                "standard_ref": "ASME Figure QW-462.2",
                "angle_deg": 165,
                "clock": "05:30",
                "color": "#6366f1",
                "dimensions": {"length_mm": 150.0, "width_mm": bend_w, "thickness_mm": t, "reduced_width_mm": bend_w, "corner_radius_mm": 3.0, "display_str": f"150 × {bend_w} × {t} mm"},
                "test_purpose": "Enine Eğme Testi (QW-160) - Yüzey/yan füzyon kontrolü.",
                "acceptance_criteria": "180° bükmede 3.2 mm'den büyük süreksizlik olmamalıdır.",
                "extraction_location": "Saat 05:30 (165°) - Alt bölge"
            },
            {
                "id": "ASME-B4",
                "type": "Side Bend 4" if use_side_bends else "Face Bend 2",
                "shape_type": "side_bend" if use_side_bends else "face_bend",
                "standard_ref": "ASME Figure QW-462.2",
                "angle_deg": 345,
                "clock": "11:30",
                "color": "#6366f1",
                "dimensions": {"length_mm": 150.0, "width_mm": bend_w, "thickness_mm": t, "reduced_width_mm": bend_w, "corner_radius_mm": 3.0, "display_str": f"150 × {bend_w} × {t} mm"},
                "test_purpose": "Enine Eğme Testi (QW-160) - İlave yüzey/yan kontrolü.",
                "acceptance_criteria": "180° bükmede 3.2 mm'den büyük çatlak olmamalıdır.",
                "extraction_location": "Saat 11:30 (345°) - Üst bölge"
            }
        ]

        if impact_testing_required:
            cvn_dims = _get_asme_charpy_dimensions(t)
            locations.append({
                "id": "ASME-CVN1",
                "type": "Charpy CVN Set (Weld Metal)",
                "shape_type": "charpy_cvn",
                "standard_ref": "ASME QW-463.1(f) / ASTM A370",
                "angle_deg": 90,
                "clock": "03:00",
                "color": "#f59e0b",
                "dimensions": cvn_dims,
                "test_purpose": "Darbe Tokluğu Testi (QW-170) - 3:00 kadranı kaynak metali tokluğu.",
                "acceptance_criteria": "Tasarım kodu (ASME Sec VIII Div 1 UCS-68/UG-84) kriterlerini karşılamalıdır.",
                "extraction_location": "Saat 03:00 (90°) - Yatay sağ kadran (3 numune)"
            })
            locations.append({
                "id": "ASME-CVN2",
                "type": "Charpy CVN Set (HAZ / ITAB)",
                "shape_type": "charpy_cvn",
                "standard_ref": "ASME QW-463.1(f) / ASTM A370",
                "angle_deg": 270,
                "clock": "09:00",
                "color": "#f59e0b",
                "dimensions": cvn_dims,
                "test_purpose": "Darbe Tokluğu Testi (QW-170) - 9:00 kadranı ITAB tokluğu.",
                "acceptance_criteria": "Ergime hattından 1 mm mesafede ITAB darbe kriterini sağlamalıdır.",
                "extraction_location": "Saat 09:00 (270°) - Yatay sol kadran (3 numune)"
            })

    return locations
