"""
Thermal & Metallurgical Engineering Engine
Compliant with:
- API 1104 22nd Edition (§5.2.10 Time Between Passes, §5.2.16 Preheat, §5.4.2.9 Preheat Mandatory Thresholds, Annex A & B)
- ASME Section IX (QW-406 Preheat, QW-407 PWHT)
- ASME Section VIII Div 1 (Table UCS-56 PWHT Requirements)
- EN 1011-2 / AWS D1.1 Annex H (Preheat Determination from CE, Thickness, Hydrogen Level, and Ambient Temp)
"""

from typing import Dict, Any, Optional
import math

from backend.engines.heat_input import PROCESS_EFFICIENCY

# Representative chemical compositions & Carbon Equivalents for common pipeline & pressure vessel steels
#
# chemistry: Standart bazlı temsili kompozisyon (ağırlık %).
#   - API 5L: API 5L Table 4 (PSL1) / Table 5 (PSL2) üst aralık temsili değerler.
#   - ASME : ASME BPVC Section II Part A (Material Specifications) aralık üst/orta değerleri.
#   - ce_iiw / pcm: Bu kompozisyondan türetilmiş değerlerdir (stainless hariç; P-No 8
#     östenitiklerde CE_IIW/Pcm uygulanmaz, preheat QW-406/EN 1011-3 ile belirlenir).
#   - Kullanıcı MTC değeri girerse (resolve_chemistry) hesaplamalarda MTC geçerli olur.
MATERIAL_METALLURGY = {
    # API 5L Pipeline Steels
    "Grade A": {"ce_iiw": 0.334, "pcm": 0.227, "p_no": 1, "is_stainless": False,
                "chemistry": {"C": 0.17, "Mn": 0.90, "Si": 0.20, "P": 0.020, "S": 0.010,
                              "Cr": 0.03, "Ni": 0.03, "Mo": 0.01, "Cu": 0.03, "V": 0.01, "Nb": 0.01, "Ti": 0.01, "B": 0.0},
                "chemistry_basis": "standard_range_representative", "chemistry_source": "API 5L Table 4/5 (PSL1/PSL2) temsili üst aralık"},
    "Grade B": {"ce_iiw": 0.364, "pcm": 0.222, "p_no": 1, "is_stainless": False,
                "chemistry": {"C": 0.15, "Mn": 1.20, "Si": 0.20, "P": 0.020, "S": 0.010,
                              "Cr": 0.03, "Ni": 0.03, "Mo": 0.01, "Cu": 0.03, "V": 0.01, "Nb": 0.01, "Ti": 0.01, "B": 0.0},
                "chemistry_basis": "standard_range_representative", "chemistry_source": "API 5L Table 4/5 (PSL1/PSL2) temsili üst aralık"},
    "X42": {"ce_iiw": 0.371, "pcm": 0.217, "p_no": 1, "is_stainless": False,
            "chemistry": {"C": 0.14, "Mn": 1.30, "Si": 0.20, "P": 0.020, "S": 0.010,
                          "Cr": 0.03, "Ni": 0.03, "Mo": 0.01, "Cu": 0.03, "V": 0.01, "Nb": 0.01, "Ti": 0.01, "B": 0.0},
            "chemistry_basis": "standard_range_representative", "chemistry_source": "API 5L Table 4/5 (PSL1/PSL2) temsili üst aralık"},
    "X46": {"ce_iiw": 0.384, "pcm": 0.224, "p_no": 1, "is_stainless": False,
            "chemistry": {"C": 0.145, "Mn": 1.35, "Si": 0.20, "P": 0.020, "S": 0.010,
                          "Cr": 0.03, "Ni": 0.03, "Mo": 0.01, "Cu": 0.03, "V": 0.01, "Nb": 0.01, "Ti": 0.01, "B": 0.0},
            "chemistry_basis": "standard_range_representative", "chemistry_source": "API 5L Table 4/5 (PSL1/PSL2) temsili üst aralık"},
    "X52": {"ce_iiw": 0.392, "pcm": 0.227, "p_no": 1, "is_stainless": False,
            "chemistry": {"C": 0.145, "Mn": 1.40, "Si": 0.20, "P": 0.020, "S": 0.010,
                          "Cr": 0.03, "Ni": 0.03, "Mo": 0.01, "Cu": 0.03, "V": 0.01, "Nb": 0.01, "Ti": 0.01, "B": 0.0},
            "chemistry_basis": "standard_range_representative", "chemistry_source": "API 5L Table 4/5 (PSL1/PSL2) temsili üst aralık"},
    "X56": {"ce_iiw": 0.401, "pcm": 0.229, "p_no": 1, "is_stainless": False,
            "chemistry": {"C": 0.145, "Mn": 1.45, "Si": 0.20, "P": 0.020, "S": 0.010,
                          "Cr": 0.03, "Ni": 0.03, "Mo": 0.01, "Cu": 0.03, "V": 0.01, "Nb": 0.01, "Ti": 0.01, "B": 0.0},
            "chemistry_basis": "standard_range_representative", "chemistry_source": "API 5L Table 4/5 (PSL1/PSL2) temsili üst aralık"},
    "X60": {"ce_iiw": 0.409, "pcm": 0.232, "p_no": 1, "is_stainless": False,
            "chemistry": {"C": 0.145, "Mn": 1.50, "Si": 0.20, "P": 0.020, "S": 0.010,
                          "Cr": 0.03, "Ni": 0.03, "Mo": 0.01, "Cu": 0.03, "V": 0.01, "Nb": 0.01, "Ti": 0.01, "B": 0.0},
            "chemistry_basis": "standard_range_representative", "chemistry_source": "API 5L Table 4/5 (PSL1/PSL2) temsili üst aralık"},
    "X65": {"ce_iiw": 0.426, "pcm": 0.237, "p_no": 1, "is_stainless": False,
            "chemistry": {"C": 0.145, "Mn": 1.60, "Si": 0.20, "P": 0.020, "S": 0.010,
                          "Cr": 0.03, "Ni": 0.03, "Mo": 0.01, "Cu": 0.03, "V": 0.01, "Nb": 0.01, "Ti": 0.01, "B": 0.0},
            "chemistry_basis": "standard_range_representative", "chemistry_source": "API 5L Table 4/5 (PSL1/PSL2) temsili üst aralık"},
    "X70": {"ce_iiw": 0.434, "pcm": 0.239, "p_no": 1, "is_stainless": False,
            "chemistry": {"C": 0.145, "Mn": 1.65, "Si": 0.20, "P": 0.020, "S": 0.010,
                          "Cr": 0.03, "Ni": 0.03, "Mo": 0.01, "Cu": 0.03, "V": 0.01, "Nb": 0.01, "Ti": 0.01, "B": 0.0},
            "chemistry_basis": "standard_range_representative", "chemistry_source": "API 5L Table 4/5 (PSL1/PSL2) temsili üst aralık"},
    "X80": {"ce_iiw": 0.442, "pcm": 0.224, "p_no": 1, "is_stainless": False,
            "chemistry": {"C": 0.12, "Mn": 1.85, "Si": 0.20, "P": 0.020, "S": 0.010,
                          "Cr": 0.03, "Ni": 0.03, "Mo": 0.01, "Cu": 0.03, "V": 0.01, "Nb": 0.01, "Ti": 0.01, "B": 0.0},
            "chemistry_basis": "standard_range_representative", "chemistry_source": "API 5L Table 4/5 (PSL1/PSL2) temsili üst aralık"},
    "X90": {"ce_iiw": 0.449, "pcm": 0.219, "p_no": 1, "is_stainless": False,
            "chemistry": {"C": 0.11, "Mn": 1.95, "Si": 0.20, "P": 0.020, "S": 0.010,
                          "Cr": 0.03, "Ni": 0.03, "Mo": 0.01, "Cu": 0.03, "V": 0.01, "Nb": 0.01, "Ti": 0.01, "B": 0.0},
            "chemistry_basis": "standard_range_representative", "chemistry_source": "API 5L Table 4/5 (PSL1/PSL2) temsili üst aralık"},
    "X100": {"ce_iiw": 0.452, "pcm": 0.217, "p_no": 1, "is_stainless": False,
             "chemistry": {"C": 0.105, "Mn": 2.00, "Si": 0.20, "P": 0.020, "S": 0.010,
                           "Cr": 0.03, "Ni": 0.03, "Mo": 0.01, "Cu": 0.03, "V": 0.01, "Nb": 0.01, "Ti": 0.01, "B": 0.0},
             "chemistry_basis": "standard_range_representative", "chemistry_source": "API 5L Table 4/5 (PSL1/PSL2) temsili üst aralık"},

    # ASME Pressure Vessel & Piping Steels
    "SA-106 Gr. A": {"ce_iiw": 0.384, "pcm": 0.279, "p_no": 1, "is_stainless": False,
                     "chemistry": {"C": 0.22, "Mn": 0.90, "Si": 0.25, "P": 0.020, "S": 0.010,
                                   "Cr": 0.03, "Ni": 0.03, "Mo": 0.01, "Cu": 0.03, "V": 0.01, "Nb": 0.01, "Ti": 0.01, "B": 0.0},
                     "chemistry_basis": "standard_range_representative", "chemistry_source": "ASME II Part A Table 1A (SA-106)"},
    "SA-106 Gr. B": {"ce_iiw": 0.402, "pcm": 0.291, "p_no": 1, "is_stainless": False,
                     "chemistry": {"C": 0.23, "Mn": 0.95, "Si": 0.25, "P": 0.020, "S": 0.010,
                                   "Cr": 0.03, "Ni": 0.03, "Mo": 0.01, "Cu": 0.03, "V": 0.01, "Nb": 0.01, "Ti": 0.01, "B": 0.0},
                     "chemistry_basis": "standard_range_representative", "chemistry_source": "ASME II Part A Table 1A (SA-106)"},
    "SA-106 Gr. C": {"ce_iiw": 0.451, "pcm": 0.334, "p_no": 1, "is_stainless": False,
                     "chemistry": {"C": 0.27, "Mn": 1.00, "Si": 0.25, "P": 0.020, "S": 0.010,
                                   "Cr": 0.03, "Ni": 0.03, "Mo": 0.01, "Cu": 0.03, "V": 0.01, "Nb": 0.01, "Ti": 0.01, "B": 0.0},
                     "chemistry_basis": "standard_range_representative", "chemistry_source": "ASME II Part A Table 1A (SA-106)"},
    "SA-516 Gr. 60": {"ce_iiw": 0.387, "pcm": 0.276, "p_no": 1, "is_stainless": False,
                      "chemistry": {"C": 0.215, "Mn": 0.95, "Si": 0.25, "P": 0.020, "S": 0.010,
                                    "Cr": 0.03, "Ni": 0.03, "Mo": 0.01, "Cu": 0.03, "V": 0.01, "Nb": 0.01, "Ti": 0.01, "B": 0.0},
                      "chemistry_basis": "standard_range_representative", "chemistry_source": "ASME II Part A Table 1A (SA-516)"},
    "SA-516 Gr. 70": {"ce_iiw": 0.437, "pcm": 0.308, "p_no": 1, "is_stainless": False,
                      "chemistry": {"C": 0.24, "Mn": 1.10, "Si": 0.25, "P": 0.020, "S": 0.010,
                                    "Cr": 0.03, "Ni": 0.03, "Mo": 0.01, "Cu": 0.03, "V": 0.01, "Nb": 0.01, "Ti": 0.01, "B": 0.0},
                      "chemistry_basis": "standard_range_representative", "chemistry_source": "ASME II Part A Table 1A (SA-516)"},
    "SA-53 Gr. B": {"ce_iiw": 0.382, "pcm": 0.269, "p_no": 1, "is_stainless": False,
                    "chemistry": {"C": 0.21, "Mn": 0.95, "Si": 0.20, "P": 0.020, "S": 0.010,
                                  "Cr": 0.03, "Ni": 0.03, "Mo": 0.01, "Cu": 0.03, "V": 0.01, "Nb": 0.01, "Ti": 0.01, "B": 0.0},
                    "chemistry_basis": "standard_range_representative", "chemistry_source": "ASME II Part A Table 1A (SA-53)"},
    "SA-333 Gr. 6": {"ce_iiw": 0.401, "pcm": 0.266, "p_no": 1, "is_stainless": False,
                     "chemistry": {"C": 0.195, "Mn": 1.15, "Si": 0.25, "P": 0.020, "S": 0.010,
                                   "Cr": 0.03, "Ni": 0.03, "Mo": 0.01, "Cu": 0.03, "V": 0.01, "Nb": 0.01, "Ti": 0.01, "B": 0.0},
                     "chemistry_basis": "standard_range_representative", "chemistry_source": "ASME II Part A Table 1A (SA-333)"},
    "SA-335 P11": {"ce_iiw": 0.657, "pcm": 0.308, "p_no": 4, "is_stainless": False,
                   "chemistry": {"C": 0.15, "Mn": 0.60, "Si": 0.50, "P": 0.020, "S": 0.010,
                                 "Cr": 1.50, "Ni": 0.05, "Mo": 0.50, "Cu": 0.05, "V": 0.0, "Nb": 0.0, "Ti": 0.0, "B": 0.0},
                   "chemistry_basis": "standard_range_representative", "chemistry_source": "ASME II Part A Table 1A (SA-335 P11)"},
    "SA-335 P22": {"ce_iiw": 0.857, "pcm": 0.329, "p_no": "5A", "is_stainless": False,
                   "chemistry": {"C": 0.10, "Mn": 0.60, "Si": 0.50, "P": 0.020, "S": 0.010,
                                 "Cr": 2.25, "Ni": 0.05, "Mo": 1.00, "Cu": 0.05, "V": 0.0, "Nb": 0.0, "Ti": 0.0, "B": 0.0},
                   "chemistry_basis": "standard_range_representative", "chemistry_source": "ASME II Part A Table 1A (SA-335 P22)"},
    "SA-335 P5": {"ce_iiw": 1.200, "pcm": 0.407, "p_no": "5B", "is_stainless": False,
                  "chemistry": {"C": 0.10, "Mn": 0.50, "Si": 0.50, "P": 0.020, "S": 0.010,
                                "Cr": 4.50, "Ni": 0.05, "Mo": 0.55, "Cu": 0.05, "V": 0.0, "Nb": 0.0, "Ti": 0.0, "B": 0.0},
                  "chemistry_basis": "standard_range_representative", "chemistry_source": "ASME II Part A Table 1A (SA-335 P5); yüksek Cr nedeniyle CE_IIW bilgi amaçlıdır (P-No 5B ön ısıtma kuralı geçerlidir)"},
    "SA-335 P9": {"ce_iiw": 2.082, "pcm": 0.634, "p_no": "5C", "is_stainless": False,
                  "chemistry": {"C": 0.10, "Mn": 0.45, "Si": 0.50, "P": 0.020, "S": 0.010,
                                "Cr": 8.50, "Ni": 0.05, "Mo": 1.00, "Cu": 0.05, "V": 0.0, "Nb": 0.0, "Ti": 0.0, "B": 0.0},
                  "chemistry_basis": "standard_range_representative", "chemistry_source": "ASME II Part A Table 1A (SA-335 P9); yüksek Cr nedeniyle CE_IIW bilgi amaçlıdır (P-No 5C ön ısıtma kuralı geçerlidir)"},
    "SA-312 TP304": {"ce_iiw": 0.0, "pcm": 0.0, "p_no": 8, "is_stainless": True,
                     "chemistry": {"C": 0.08, "Mn": 2.00, "Si": 0.75, "P": 0.030, "S": 0.010,
                                   "Cr": 18.5, "Ni": 8.5, "Mo": 0.0, "Cu": 0.0, "V": 0.0, "Nb": 0.0, "Ti": 0.0, "B": 0.0},
                     "chemistry_basis": "standard_range_representative", "chemistry_source": "ASME II Part A Table 1A (SA-312 TP304); östenitik - CE_IIW uygulanmaz"},
    "SA-312 TP316": {"ce_iiw": 0.0, "pcm": 0.0, "p_no": 8, "is_stainless": True,
                     "chemistry": {"C": 0.08, "Mn": 2.00, "Si": 0.75, "P": 0.030, "S": 0.010,
                                   "Cr": 17.0, "Ni": 11.0, "Mo": 2.25, "Cu": 0.0, "V": 0.0, "Nb": 0.0, "Ti": 0.0, "B": 0.0},
                     "chemistry_basis": "standard_range_representative", "chemistry_source": "ASME II Part A Table 1A (SA-312 TP316); östenitik - CE_IIW uygulanmaz"},
    "SA-312 TP316L": {"ce_iiw": 0.0, "pcm": 0.0, "p_no": 8, "is_stainless": True,
                      "chemistry": {"C": 0.03, "Mn": 2.00, "Si": 0.75, "P": 0.030, "S": 0.010,
                                    "Cr": 17.0, "Ni": 12.0, "Mo": 2.25, "Cu": 0.0, "V": 0.0, "Nb": 0.0, "Ti": 0.0, "B": 0.0},
                      "chemistry_basis": "standard_range_representative", "chemistry_source": "ASME II Part A Table 1A (SA-312 TP316L); östenitik - CE_IIW uygulanmaz"},
}

CHEMISTRY_KEYS = ("C", "Mn", "Si", "P", "S", "Cr", "Ni", "Mo", "Cu", "V", "Nb", "Ti", "B")

# Bilinmeyen malzeme için genel karbon çeliği varsayılanı (P-No 1)
GENERIC_CHEMISTRY = {"C": 0.20, "Mn": 1.00, "Si": 0.25, "P": 0.020, "S": 0.010,
                     "Cr": 0.03, "Ni": 0.03, "Mo": 0.01, "Cu": 0.03, "V": 0.01, "Nb": 0.01, "Ti": 0.01, "B": 0.0}


def get_material_metallurgy(base_metal: str) -> Dict[str, Any]:
    """Resolves material metallurgical properties with fallback guessing.

    NOT: En uzun anahtar önce denenir; aksi halde 'SA-312 TP316L' girdisi
    'SA-312 TP316' kaydıyla eşleşir ve yanlış (yüksek karbonlu) kimya döner.
    """
    bm_clean = base_metal.strip()
    for key, val in sorted(MATERIAL_METALLURGY.items(), key=lambda kv: -len(kv[0])):
        if key.lower() in bm_clean.lower():
            return val
    # Default generic carbon steel
    return {"ce_iiw": 0.40, "pcm": 0.18, "p_no": 1, "is_stainless": False,
            "chemistry": dict(GENERIC_CHEMISTRY), "chemistry_basis": "generic_default",
            "chemistry_source": "Genel karbon çeliği varsayılanı (MTC ile doğrulanmalıdır)"}


def get_material_chemistry(base_metal: str) -> Dict[str, float]:
    """Seçilen malzeme için standart bazlı varsayılan kimyasal kompozisyonu döner."""
    meta = get_material_metallurgy(base_metal)
    chem = meta.get("chemistry") or GENERIC_CHEMISTRY
    return {k: float(chem.get(k, 0.0)) for k in CHEMISTRY_KEYS}


def resolve_chemistry(base_metal: str, overrides: Optional[Dict[str, float]] = None) -> tuple:
    """
    Varsayılan (standart bazlı) kimya ile kullanıcı MTC değerlerini birleştirir.

    Returns:
        (chemistry, source, source_note)
        source: "mtc" (en az bir kullanıcı değeri) | "default" (tamamen standart varsayılan)
    """
    meta = get_material_metallurgy(base_metal)
    chem = get_material_chemistry(base_metal)
    note = meta.get("chemistry_source", "Standart varsayılan")
    if not overrides:
        return chem, "default", note

    normalized = {}
    for k, v in overrides.items():
        key = str(k).strip().upper()
        # Yaygın alias'lar
        alias = {"NI": "Ni", "CR": "Cr", "MO": "Mo", "MN": "Mn", "CU": "Cu", "SI": "Si",
                 "NB": "Nb", "TI": "Ti", "AL": "Al"}.get(key, key)
        if alias in CHEMISTRY_KEYS and v is not None and str(v) != "":
            try:
                val = float(v)
            except (TypeError, ValueError):
                continue
            if 0.0 <= val <= 100.0:
                normalized[alias] = val

    if not normalized:
        return chem, "default", note
    chem.update(normalized)
    return chem, "mtc", "Kullanıcı MTC değerleri (standart varsayılanların üzerine uygulandı)"

def calculate_recommended_preheat(
    base_metal: str,
    wall_thickness_mm: float,
    ambient_temp_c: float = 20.0,
    is_cellulosic: bool = False,
    mtc_ce: Optional[float] = None,
    mtc_pcm: Optional[float] = None,
    dissimilar_metal: Optional[str] = None,
    dissimilar_wall_thickness_mm: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Computes recommended minimum preheat temperature (°C) based on:
    1. Base metal CE_IIW / Pcm Ito-Bessyo (from MTC if provided, otherwise catalog)
    2. Combined thickness (t)
    3. Hydrogen diffusibility (Cellulosic E6010 has H > 30 ml/100g; Low hydrogen E7018 has H < 5 ml/100g)
    4. Ambient site air temperature (API 1104 §5.4.2.9 threshold < 16°C / cold weather <= 0°C)
    5. Net heat input
    6. B31.8 CE = C + Mn/4 (for pipeline steels)
    7. Dissimilar metal rule: use higher preheat of the two metals
    NOT: Bu fonksiyon CE_IIW + Pcm esikli basamaklasmis muhendislik on-tarama modelidir.
    EN 1011-2 kapali-form CET + birlesik kalinlik + t8/5 hesabi icin
    build_en1011_2_section() / get_en1011_2_preheat() kullanilir (get_complete_thermal_package
    ciktisindaki 'en1011_2' bolumu). Nihai deger PQR ile dogrulanmalidir.
    """
    # Get base metal metallurgy
    meta = get_material_metallurgy(base_metal)
    if meta.get("is_stainless", False):
        return {
            "preheat_temp_c": 20.0,
            "rationale": "Östenitik Paslanmaz Çelik (P-No 8): Ön ısıtma gerektirmez (20°C taban / korozyon direnci korunur).",
            "ce_iiw": 0.0,
            "pcm": 0.0,
            "is_mandatory": False,
            "advisory_label": "Standart Kural (P-No 8 Muaf)",
            "rules_applied": ["ASME QW-406", "EN 1011-3"]
        }

    p_no = meta.get("p_no", 1)
    ce = mtc_ce if mtc_ce is not None else meta.get("ce_iiw", 0.40)
    pcm = mtc_pcm if mtc_pcm is not None else meta.get("pcm", 0.18)

    # B31.8 CE = C + Mn/4 (for pipeline steels per B31.8 Part 5)
    # Get chemistry from MTC or catalog
    chemistry = meta.get("chemistry", {})
    c_val = chemistry.get("C", 0.0)
    mn_val = chemistry.get("Mn", 0.0)
    ce_b31_8 = calculate_ce_b31_8(c_val, mn_val) if (c_val or mn_val) else 0.0

    # Dissimilar metal preheat handling (B31.8 §841.1 / AWS D1.1)
    # If joining dissimilar metals, use the higher preheat requirement
    dm_preheat = 0.0
    if dissimilar_metal and dissimilar_wall_thickness_mm:
        # Recursively calculate preheat for the dissimilar metal using its own
        # catalog CE_IIW/Pcm (B31.8 C+Mn/4 burada geçersiz — yanlış yüksek değer üretiyordu).
        dm_result = calculate_recommended_preheat(
            base_metal=dissimilar_metal,
            wall_thickness_mm=dissimilar_wall_thickness_mm or wall_thickness_mm,
            ambient_temp_c=ambient_temp_c,
            is_cellulosic=is_cellulosic,
        )
        dm_preheat = dm_result.get("preheat_temp_c", 0.0)
    else:
        dm_preheat = 0.0

    def _with_dissimilar(result: Dict[str, Any]) -> Dict[str, Any]:
        """Daha yüksek olan farklı malzeme ön ısıtmasını sonuca uygular."""
        result["dissimilar_metal_preheat_c"] = dm_preheat if dm_preheat > 0.0 else None
        if dm_preheat > float(result.get("preheat_temp_c") or 0.0):
            result["preheat_temp_c"] = dm_preheat
            result.setdefault("rules_applied", []).append(
                f"Farklı malzeme kuralı (B31.8): Farklı malzeme ({dissimilar_metal}) için daha yüksek ön ısıtma ({dm_preheat}°C) uygulanıyor."
            )
        cap = result.get("preheat_max_c")
        if cap is not None and float(result["preheat_temp_c"]) > float(cap):
            result["preheat_exceeded"] = True
        return result

    # Alloy steel P-No 4 and P-No 5A mandatory preheat (ASME Sec IX QW-406 & Sec VIII Div 1 UCS-56 / App R & ASME B31.3 Tablo 330.1.1)
    if p_no == 4:
        t_req = max(150.0, 120.0 + wall_thickness_mm * 1.5)
        return _with_dissimilar({
            "preheat_temp_c": round(t_req, 0),
            "rationale": f"Düşük Alaşımlı Çelik (P-No 4 / 1.25Cr-0.5Mo): ASME Sec IX QW-406 & Sec VIII Div 1 UCS-56 / Ek R ve ASME B31.3 Tablo 330.1.1 uyarınca min. {round(t_req, 0)}°C zorunlu ön ısıtma gereklidir.",
            "ce_iiw": ce,
            "pcm": pcm,
            "is_mandatory": True,
            "preheat_max_c": 200.0,
            "preheat_max_ref": "ASME B31.3 Table 330.1.1",
            "preheat_exceeded": False,
            "advisory_label": "Yasal Zorunlu Ön Isıtma (ASME Sec IX QW-406 & Sec VIII Div 1 UCS-56 / ASME B31.3 Tablo 330.1.1)",
            "rules_applied": [
                "ASME Section IX QW-406 & Section VIII Div 1 UCS-56 / Nonmandatory Appendix R",
                "ASME B31.3 Tablo 330.1.1"
            ]
        })
    elif p_no in ["5A", 5]:
        t_req = max(175.0, 150.0 + wall_thickness_mm * 1.5)
        return _with_dissimilar({
            "preheat_temp_c": round(t_req, 0),
            "rationale": f"Düşük Alaşımlı Çelik (P-No 5A / 2.25Cr-1Mo): ASME Sec IX QW-406 & Sec VIII Div 1 UCS-56 / Ek R ve ASME B31.3 Tablo 330.1.1 uyarınca min. {round(t_req, 0)}°C zorunlu ön ısıtma gereklidir.",
            "ce_iiw": ce,
            "pcm": pcm,
            "is_mandatory": True,
            "preheat_max_c": 200.0,
            "preheat_max_ref": "ASME B31.3 Table 330.1.1",
            "preheat_exceeded": False,
            "advisory_label": "Yasal Zorunlu Ön Isıtma (ASME Sec IX QW-406 & Sec VIII Div 1 UCS-56 / ASME B31.3 Tablo 330.1.1)",
            "rules_applied": [
                "ASME Section IX QW-406 & Section VIII Div 1 UCS-56 / Nonmandatory Appendix R",
                "ASME B31.3 Tablo 330.1.1"
            ]
        })
    elif p_no in ["5B", "5C"]:
        # P-No 5B/5C (SA-335 P5/P9): yüksek Cr içeriği nedeniyle HAZ sertleşmesi ve
        # soğuk çatlama riski çok yüksektir; karbon çeliği taramasına düşmemelidir.
        t_req = max(200.0, 175.0 + wall_thickness_mm * 1.5)
        label = "P-No 5B / 4-6Cr (SA-335 P5)" if p_no == "5B" else "P-No 5C / 8-10Cr (SA-335 P9)"
        return _with_dissimilar({
            "preheat_temp_c": round(t_req, 0),
            "rationale": (
                f"Düşük Alaşımlı Çelik ({label}): Yüksek Cr içeriği nedeniyle HAZ martenzit/sertleşme riski yüksektir; "
                f"min. {round(t_req, 0)}°C zorunlu ön ısıtma önerilir (yasal zorunluluk referans yapı kodundan doğrulanmalıdır)."
            ),
            "ce_iiw": ce,
            "pcm": pcm,
            "is_mandatory": True,
            "preheat_max_c": 200.0,
            "preheat_max_ref": "ASME B31.3 Table 330.1.1 (proje bazında teyit)",
            "preheat_exceeded": False,
            "advisory_label": "Zorunlu Ön Isıtma (ASME Sec IX QW-406 & referans yapı kodu; proje bazında doğrulanmalıdır)",
            "rules_applied": [
                "ASME Section IX QW-406",
                "ASME B31.3 Tablo 330.1.1 / ASME VIII UCS-56 (tablo değeri proje bazında teyit edilmelidir)"
            ],
            "traceability_note": (
                "P-No 5B/5C zorunlu ön ısıtma sıcaklığı yapı kodunun tablosundan "
                "(B31.3 Tablo 330.1.1 / UCS-56) proje bazında doğrulanmalıdır."
            )
        })

    # Carbon & Microalloyed Steels (P-No 1 / API 5L Grade B to X80)
    rules_applied = []
    base_tp = 20.0
    
    # Thickness contribution (3D heat sink acceleration)
    if wall_thickness_mm > 25.4: # > 1 inch
        base_tp = max(base_tp, 95.0)
        rules_applied.append(f"Kalın et (> 25.4 mm / {wall_thickness_mm:.1f} mm): 3D kütlesel ısı emilimini önlemek için taban ön ısıtma 95°C'ye çıkarıldı.")
    elif wall_thickness_mm > 19.05: # > 3/4 inch
        base_tp = max(base_tp, 65.0)
        rules_applied.append(f"Et kalınlığı > 19 mm ({wall_thickness_mm:.1f} mm): Hızlı soğumayı önlemek için taban ön ısıtma 65°C belirlendi.")
    elif wall_thickness_mm > 12.7: # > 1/2 inch
        base_tp = max(base_tp, 40.0)
        rules_applied.append(f"Et kalınlığı > 12.7 mm ({wall_thickness_mm:.1f} mm): Taban ön ısıtma 40°C.")

    # High CE contribution (CE_IIW >= 0.42 or X65/X70/X80)
    if ce >= 0.44:
        base_tp = max(base_tp, 75.0)
        rules_applied.append(f"Yüksek karbon eşdeğeri (CE={ce:.2f} >= 0.44): Sertleşebilirlik ve HAZ martenzit riski nedeniyle ön ısıtma artırıldı.")
    elif ce >= 0.42 and wall_thickness_mm >= 12.0:
        base_tp = max(base_tp, 60.0)
        rules_applied.append(f"Orta-yüksek CE ({ce:.2f}) ve kalın et ({wall_thickness_mm:.1f} mm): Tokluk ve çatlak direnci için ön ısıtma 60°C'ye yükseltildi.")

    # Pcm (Ito-Bessyo) contribution — soguk catlak duyarliligi gostergesi
    if pcm >= 0.30:
        base_tp = max(base_tp, 100.0)
        rules_applied.append(f"Yüksek Pcm (Ito-Bessyo Pcm={pcm:.2f} >= 0.30): Soguk catlak riski yuksek; on isitma 100°C tabanina yukseltildi.")
    elif pcm >= 0.25:
        base_tp = max(base_tp, 75.0)
        rules_applied.append(f"Yuksek Pcm (Pcm={pcm:.2f} >= 0.25): Hidrojen catlagi direnci icin on isitma 75°C'ye yukseltildi.")
    elif pcm >= 0.22 and wall_thickness_mm >= 12.7:
        base_tp = max(base_tp, 50.0)
        rules_applied.append(f"Pcm ({pcm:.2f}) + kalin et ({wall_thickness_mm:.1f} mm): On isitma 50°C tabanina yukseltildi (Ito-Bessyo).")

    # Cellulosic electrode penalty (High diffusible hydrogen > 30 ml/100g)
    if is_cellulosic:
        if wall_thickness_mm >= 12.7:
            base_tp = max(base_tp, 80.0)
            rules_applied.append("Selülozik elektrot (E6010, H > 30 ml/100g) + kalın et: Hidrojen kaynaklı soğuk çatlamayı (HICC) önlemek için min. 80°C ön ısıtma zorunludur.")
        elif wall_thickness_mm >= 9.5:
            base_tp = max(base_tp, 50.0)
            rules_applied.append("Selülozik elektrot (H > 30 ml/100g): Kök paso hidrojen difüzyonunu hızlandırmak için min. 50°C ön ısıtma tavsiye edilir.")

    # Ambient Site Air Temperature Correction (API 1104 §5.4.2.9.a & AWS D1.1)
    is_mandatory = False
    if ambient_temp_c < 16.0:
        is_mandatory = True
        rules_applied.append(f"API 1104 Madde 5.4.2.9.a Şartı: Saha ortam sıcaklığı ({ambient_temp_c}°C < 16°C / 60°F) eşiğinin altında; yüzey ısıtması zorunludur.")
        if ambient_temp_c <= 0.0: # Freezing / Sub-zero winter conditions
            base_tp = max(base_tp, 80.0)
            rules_applied.append(f"Donma ve Soğuk Hava Koşulu ({ambient_temp_c}°C <= 0°C): Çelik yüzeyindeki buz/yoğuşma nemi hidrojen kaynağıdır; min. 80°C ön ısıtma şarttır.")
        elif ambient_temp_c < 10.0:
            base_tp = max(base_tp, 50.0)
            rules_applied.append(f"Düşük Saha Sıcaklığı ({ambient_temp_c}°C): Ön ısıtma 50°C tabanına yükseltildi.")
        else:
            base_tp = max(base_tp, 30.0)
            rules_applied.append(f"Ortam sıcaklığı 16°C altında ({ambient_temp_c}°C): Yüzey nemini kurutmak için min. 30°C ısıtma.")

    final_tp = max(20.0, float(int(math.ceil(base_tp / 5.0) * 5)))

    # Dissimilar metal preheat: use higher of the two
    if dm_preheat > 0.0:
        if dm_preheat > final_tp:
            rules_applied.append(f"Farklı malzeme kuralı (B31.8): Farklı malzeme ({dissimilar_metal}) için daha yüksek ön ısıtma ({dm_preheat}°C) uygulanıyor.")
            final_tp = max(final_tp, dm_preheat)
        else:
            rules_applied.append(f"Farklı malzeme kuralı (B31.8): Baz malzeme ön ısıtması ({final_tp}°C) farklı malzemeden ({dm_preheat}°C) daha yüksek, bu değer korunuyor.")

    # --- Preheat upper limit checks (CR-THERMO-3.6) ---
    # API 1104 §5.4.2.9: No explicit upper limit, but PQR max +55°C for interpass
    # ASME QW-406.1: Preheat decrease > 55°C is essential variable
    # ASME QW-406.3: Interpass increase > 55°C is essential variable
    # B31.3 Table 330.1.1: Maximum preheat limits by P-No
    # B31.8 §841.1: Maximum preheat limits
    preheat_max_c = None
    preheat_max_ref = None

    if p_no == 1:
        # Carbon steel P-No 1: B31.3 Table 330.1.1 max 200°C (or per PQR)
        preheat_max_c = 200.0
        preheat_max_ref = "ASME B31.3 Table 330.1.1 / B31.8 §841.1"
    elif p_no == 4:
        # P-No 4 (1.25Cr-0.5Mo): B31.3 Table 330.1.1 max 200°C
        preheat_max_c = 200.0
        preheat_max_ref = "ASME B31.3 Table 330.1.1 / B31.8"
    elif p_no in ["5A", 5, "5B", "5C"]:
        # Cr-Mo steels: max 200°C per B31.3
        preheat_max_c = 200.0
        preheat_max_ref = "ASME B31.3 Table 330.1.1 / B31.8"
    elif meta.get("is_stainless", False):
        # Austenitic stainless: max 150°C to avoid sensitization
        preheat_max_c = 150.0
        preheat_max_ref = "ASME QW-406.1 / B31.3 Table 330.1.1"
    
    preheat_exceeded = False
    if preheat_max_c is not None and final_tp > preheat_max_c:
        preheat_exceeded = True
        rules_applied.append(
            f"ÖN ISITMA ÜST SINIRI AŞILDI: Hesaplanan {final_tp}°C, "
            f"maksimum izin verilen {preheat_max_c}°C ({preheat_max_ref}). "
            "PQR onayı gerekebilir (ASME QW-406.1)."
        )
        final_tp = preheat_max_c  # Cap at maximum

    rationale_str = " | ".join(rules_applied) if rules_applied else "Standart oda sıcaklığı yeterlidir (t <= 12.7 mm, CE normal, ılıman hava)."
    return {
        "preheat_temp_c": final_tp,
        "rationale": rationale_str,
        "ce_iiw": ce,
        "ce_b31_8": ce_b31_8 if (c_val or mn_val) else None,
        "pcm": pcm,
        "is_mandatory": is_mandatory or (final_tp > 20.0),
        "advisory_label": "Tavsiye Edilen Mühendislik Değeri (PQR ile doğrulanmalıdır)",
        "rules_applied": rules_applied,
        "dissimilar_metal_preheat_c": dm_preheat if dm_preheat > 0.0 else None,
        "preheat_max_c": preheat_max_c,
        "preheat_max_ref": preheat_max_ref,
        "preheat_exceeded": preheat_exceeded,
    }

def evaluate_recommended_interpass(
    base_metal: str,
    category: str = "Category I",
    standard: str = "API 1104"
) -> Dict[str, Any]:
    """
    Evaluates maximum interpass temperature based on grain coarsening & toughness constraints.
    - Austenitic stainless: 150°C (ASME QW-406.3 / QW-406.3)
    - Category II / Toughness required or TMCP steels (X65, X70, X80): 220°C
    - Standard Carbon Steel: 250°C (API 1104 §5.4.2.10 / ASME QW-406.3)
    
    API 1104 §5.4.2.10: Increase > 100°F (55°C) above PQR max is Essential Variable
    ASME QW-406.3: Interpass increase > 100°F (55°C) is Essential Variable
    """
    meta = get_material_metallurgy(base_metal)
    if meta.get("is_stainless", False):
        return {
            "interpass_temp_max_c": 150.0,
            "rationale": "Östenitik Paslanmaz Çelik (P-No 8): Krom karbür çökelmesini (duyarlılaşma) ve korozyon kaybını önlemek için maks. 150°C (ASME QW-406.3 / QW-406.3).",
            "interpass_max_ref": "ASME QW-406.3 / QW-461.9"
        }

    is_cat2 = category in ["Category II", "Toughness Required"]
    bm_clean = base_metal.upper()
    is_high_grade = any(g in bm_clean for g in ["X65", "X70", "X80", "SA-516 GR. 70"])

    if is_cat2 or is_high_grade:
        return {
            "interpass_temp_max_c": 220.0,
            "rationale": "Şirket Şartnamesi Tavsiyesi (Company Spec Recommendation): Yüksek mukavemetli / tokluk şartlı çeliklerde (örn. SA-516 Gr. 70, X70) HAZ bölgesinde aşırı tane irileşmesi ve tokluk kaybını önlemek için tavsiye edilen limit 220°C'dir (Standart genel üst kabul sınırı 250°C'dir; API 1104 §5.4.2.10 / ASME QW-406.3).",
            "interpass_max_ref": "API 1104 §5.4.2.10 / ASME QW-406.3"
        }
    
    return {
        "interpass_temp_max_c": 250.0,
        "rationale": "Standart Karbon Çeliği: Endüstriyel standart maks. 250°C interpass sınırı (API 1104 §5.4.2.10 / ASME QW-406.3).",
        "interpass_max_ref": "API 1104 §5.4.2.10 / ASME QW-406.3"
    }

def evaluate_root_to_hot_pass_time(
    wall_thickness_mm: float,
    ambient_temp_c: float = 20.0,
    base_metal: str = "X52",
    is_cellulosic: bool = True
) -> Dict[str, Any]:
    """
    API 1104 §5.2.10 & §5.4.2.10 Time between root and hot pass recommendation.
    """
    meta = get_material_metallurgy(base_metal)
    if meta.get("is_stainless", False) or not is_cellulosic:
        return {
            "time_str": "Maks. 15-30 dakika (Ön ısıtma korunduğu sürece serbest)",
            "minutes": 30,
            "rationale": "Düşük hidrojenli / paslanmaz dolgu metali: Hidrojen çatlağı riski düşüktür; ön ısıtma sıcaklığı korunduğu sürece bekleme esnektir."
        }

    bm_clean = base_metal.upper()
    is_high_smys = any(g in bm_clean for g in ["X65", "X70", "X80"])
    
    # Critical risk: Thick wall OR cold weather OR high strength steel with cellulosic root
    if wall_thickness_mm >= 12.7 or ambient_temp_c < 10.0 or is_high_smys:
        return {
            "time_str": "Maks. 5 dakika (Önerilen: 3-5 dk)",
            "minutes": 5,
            "rationale": (
                f"Kritik HICC Çatlak Riski: Selülozik kök paso (E6010) + "
                f"{'Kalın et (' + str(round(wall_thickness_mm,1)) + ' mm)' if wall_thickness_mm >= 12.7 else ''} "
                f"{'Soğuk hava (' + str(round(ambient_temp_c,1)) + '°C)' if ambient_temp_c < 10.0 else ''} "
                f"{'Yüksek mukavemet (' + base_metal + ')' if is_high_smys else ''}. "
                "Kök paso 100°C altına soğumadan sıcak paso ile temperlenmeli ve hidrojen tahliye edilmelidir (API 1104 §5.2.10)."
            )
        }
    
    return {
        "time_str": "Maks. 5-10 dakika (Root to Hot Pass)",
        "minutes": 10,
        "rationale": "Standart boru hattı selülozik kök prosedürü: Kök paso tamamlandıktan sonra azami 10 dakika içinde sıcak paso vurulmalıdır."
    }


def evaluate_postheat_requirement(
    base_metal: str,
    wall_thickness_mm: float,
    welding_process: str = "SMAW",
    is_cellulosic: bool = False,
    hydrogen_class: str = "H10",
    mtc_ce: Optional[float] = None,
    mtc_pcm: Optional[float] = None,
    used_pipe: bool = False,
    sour_service: bool = False,
) -> Dict[str, Any]:
    """
    Kaynak sonrası hidrojen difüzyonu için postheat (hydrogen bake-out) taraması.

    Sayısal öneri YALNIZCA kaynaklı kurallardan üretilir:
    - ASME B31.8 B824.5: sour serviste KULLANILMIŞ boru -> >= 204 °C / >= 20 dk.
    - EN 1011-2 C.3.5 örneği: yüksek mukavemet + t > 30 mm + tozaltı (SAW) ->
      250 °C / 2 sa (standarttaki örnek değer; danışma amaçlı).
    Diğer hallerde sayı uydurulmaz; yüksek hidrojen + kalın et kombinasyonunda
    postheat "değerlendirilmeli" (consider) bayrağı döner ve nihai karar PQR'ya bırakılır.
    """
    meta = get_material_metallurgy(base_metal)
    ce = mtc_ce if mtc_ce is not None else meta.get("ce_iiw", 0.40)
    pcm = mtc_pcm if mtc_pcm is not None else meta.get("pcm", 0.18)
    bm = str(base_metal or "").upper()
    is_high_strength = any(g in bm for g in ("X65", "X70", "X80", "X90", "X100"))
    is_saw = str(welding_process or "").upper() == "SAW"
    h = str(hydrogen_class or "H10").upper()
    hd = {"H5": 5.0, "H10": 10.0, "H15": 15.0}.get(h, 10.0)

    essential_note = (
        "API 1104 5.4.2.13 / ASME QW-406.11: PQR'da uygulanan postheat'in kaldırılması, "
        "sıcaklıkta > 33 °C düşüş veya süre azalması essential variable'dır; WPS-PQR "
        "tutarlılığı denetimde kontrol edilir."
    )

    if used_pipe and sour_service:
        return {
            "postheat_recommended": True,
            "consider_postheat": True,
            "soak_temp_c": 204.0,
            "soak_time_min": 20.0,
            "rationale": (
                "Sour serviste kullanılmış boru: metaldeki hidrojeni sürmek için kaynak "
                "hemen öncesinde min. 204 °C'de en az 20 dk ısıtma (ASME B31.8 B824.5). "
                "Bu ısıtma, prosedürdeki ön ısıtmaya ek olarak ve hemen öncesinde uygulanır."
            ),
            "summary": "Postheat: 204 °C / 20 dk (B31.8 B824.5, kullanılmış+sour boru)",
            "rules_applied": ["ASME B31.8 B824.5"],
            "essential_variable_note": essential_note,
        }

    if is_high_strength and wall_thickness_mm > 30.0 and is_saw:
        return {
            "postheat_recommended": True,
            "consider_postheat": True,
            "soak_temp_c": 250.0,
            "soak_time_min": 120.0,
            "rationale": (
                "Yüksek mukavemet + kalın et (> 30 mm) + tozaltı kaynağı: hidrojen "
                "içeriğini düşürmek için kaynak hemen sonrası tavlama (soaking) önerilir; "
                "örnek değer 250 °C / 2 sa (EN 1011-2 C.3.5, danışma amaçlı)."
            ),
            "summary": "Postheat: 250 °C / 2 sa önerilir (EN 1011-2 C.3.5 örneği)",
            "rules_applied": ["EN 1011-2 C.3.5 (örnek değer)"],
            "essential_variable_note": essential_note,
        }

    consider = bool(
        is_cellulosic
        and (wall_thickness_mm >= 20.0 or ce >= 0.42 or pcm >= 0.25 or hd >= 15.0)
    )
    if consider:
        return {
            "postheat_recommended": False,
            "consider_postheat": True,
            "soak_temp_c": None,
            "soak_time_min": None,
            "rationale": (
                "Yüksek hidrojenli (selülozik) kök + kalın et / yüksek CE-Pcm: postheat "
                "(hidrojen difüzyon tavlaması) değerlendirilmeli; sıcaklık/süre PQR "
                "kalifikasyonuyla belirlenmelidir (sayı uydurulmadı)."
            ),
            "summary": "Postheat değerlendirilmeli (PQR ile netleştir)",
            "rules_applied": ["API 1104 5.4.2.13 (essential variable çerçevesi)"],
            "essential_variable_note": essential_note,
        }

    return {
        "postheat_recommended": False,
        "consider_postheat": False,
        "soak_temp_c": None,
        "soak_time_min": None,
        "rationale": "Bu kombinasyonda postheat gerektiren kaynaklı kural yok; PQR'da postheat kullanıldıysa korunmalıdır.",
        "summary": "Postheat gerekli değil",
        "rules_applied": [],
        "essential_variable_note": essential_note,
    }


def evaluate_temper_bead_qw290(
    base_metal: str,
    wall_thickness_mm: float,
    welding_process: str = "SMAW",
    temper_bead_passes: int = 0,
    temper_bead_applied: bool = False,
    temper_bead_heat_input_kj_mm: Optional[float] = None,
    root_pass_heat_input_kj_mm: Optional[float] = None,
    fill_pass_heat_input_kj_mm: Optional[float] = None,
    interpass_temp_c: Optional[float] = None,
) -> Dict[str, Any]:
    """
    ASME Section IX QW-290 Temper Bead Welding Evaluation.
    
    QW-290 Temper Bead Welding Requirements:
    - Temper bead placement must be at or near the base metal surface
    - Heat input of temper bead passes must be controlled
    - Interpass temperature control required
    - Minimum number of temper bead passes based on thickness
    - Temper bead heat input ratio to root/fill passes
    
    References:
    - ASME Section IX QW-290
    - ASME Section IX QW-410.63 (Temper Bead Welding)
    - API 1104 5.4.2.11 (Temper Bead Sequence)
    """
    violations = []
    warnings = []
    
    # Only run QW-290 checks if temper bead is actually being used
    # (temper_bead_passes > 0 or temper_bead_applied flag)
    use_temper_bead = temper_bead_passes > 0 or bool(temper_bead_applied)
    
    if not use_temper_bead:
        return {
            "is_compliant": True,
            "standard": "ASME Section IX QW-290",
            "min_temper_passes_required": 0,
            "temper_bead_passes_provided": temper_bead_passes,
            "violations": [],
            "warnings": [],
            "rules_applied": [],
            "summary": "Temper bead not applied; QW-290 checks skipped.",
        }
    
    # QW-290.1: Minimum temper bead passes based on thickness
    # (screening: kalın cidarda ek temper paso gerekir)
    min_temper_passes = 2 if wall_thickness_mm > 50.0 else 1

    if temper_bead_passes < min_temper_passes:
        violations.append({
            "parameter": "Temper Bead Passes",
            "status": "FAIL",
            "rule": "ASME QW-290.1 / API 1104 5.4.2.11",
            "details": f"Temper bead pass sayısı ({temper_bead_passes}) minimum gereken ({min_temper_passes}) altındadır. Minimum {min_temper_passes} temper bead passi gereklidir (API 1104 5.4.2.11 / ASME QW-290.1)."
        })
    
    # QW-409.29: izin verilen ısı girdisi oranı P-No 1/3 için ±%20, diğerlerinde ±%10.
    _p_no = get_material_metallurgy(base_metal).get("p_no")
    _tol = 0.20 if _p_no in (1, 3, "1", "3") else 0.10
    _lo, _hi = 1.0 - _tol, 1.0 + _tol

    # QW-290.2: Temper bead heat input control
    if temper_bead_heat_input_kj_mm is not None and root_pass_heat_input_kj_mm is not None:
        # QW-409.29: Temper bead heat input ratio to root pass
        hi_ratio = temper_bead_heat_input_kj_mm / root_pass_heat_input_kj_mm
        if hi_ratio < _lo or hi_ratio > _hi:
            violations.append({
                "parameter": "Temper Bead Heat Input Ratio",
                "status": "FAIL",
                "rule": "ASME QW-409.29",
                "details": f"Temper bead ısı girdisi oranı ({hi_ratio:.2f}) {_lo:.2f}-{_hi:.2f} aralığı dışında. Kök paso ısı girdisine oran P-No {_p_no} için ±%{int(_tol*100)} olmalıdır."
            })
    
    # QW-290.3: Temper bead heat input vs fill pass (advisory)
    if temper_bead_heat_input_kj_mm is not None and fill_pass_heat_input_kj_mm:
        hi_ratio_fill = temper_bead_heat_input_kj_mm / fill_pass_heat_input_kj_mm
        if hi_ratio_fill < _lo or hi_ratio_fill > _hi:
            warnings.append({
                "parameter": "Temper Bead vs Fill Pass Heat Input Ratio",
                "status": "WARNING",
                "rule": "ASME QW-290",
                "details": f"Temper bead ısı girdisi dolgu paso ısı girdisine oranı ({hi_ratio_fill:.2f}) 0.8-1.2 aralığı önerilir."
            })
    
    # QW-290.4: Interpass temperature control
    if interpass_temp_c is not None:
        max_interpass = 250.0  # Default max interpass for carbon steel
        bm_upper = str(base_metal or "").upper()
        if "X65" in bm_upper or "X70" in bm_upper or "X80" in bm_upper:
            max_interpass = 220.0
        if interpass_temp_c > max_interpass:
            violations.append({
                "parameter": "Interpass Temperature",
                "status": "FAIL",
                "rule": "ASME QW-406.3 / QW-290",
                "details": f"Arka arkaya gelen pasolar arası sıcaklık ({interpass_temp_c}°C) izin verilen maksimum ({max_interpass}°C) değerini aşıyor. Temper bead uygulamasında interpass sıcaklık kontrolü zorunludur."
            })
    
    # QW-290.5: Temper bead placement - must be at/near base metal surface
    # This is a procedural check - flagged as informational
    
    # QW-290.6: Minimum number of layers for temper bead (already checked above)
    
    # Build result
    is_compliant = len(violations) == 0
    
    result = {
        "is_compliant": is_compliant,
        "standard": "ASME Section IX QW-290",
        "min_temper_passes_required": min_temper_passes,
        "temper_bead_passes_provided": temper_bead_passes,
        "violations": violations,
        "warnings": warnings,
        "rules_applied": [
            "ASME QW-290.1 (Minimum temper bead passes)",
            "ASME QW-409.29 (Temper bead heat input ratio to root)",
            "ASME QW-290 (Temper bead heat input ratio to fill)",
            "ASME QW-406.3 / QW-290 (Interpass temperature control)",
            "ASME QW-290.5 (Temper bead placement at base metal surface)"
        ],
        "summary": (
            "Temper bead uygulaması QW-290'a uygun." if is_compliant
            else "Temper bead uygulamasında QW-290 ihlalleri tespit edildi."
        )
    }
    
    return result


def _pwht_soaking_hours(wall_thickness_mm: float) -> float:
    """UCS-56 bekleme suresi: 1 saat/inc, minimum 1 saat (yukari yuvarlanir, 0.5h hassasiyet)."""
    import math as _m
    inches = wall_thickness_mm / 25.4
    return max(1.0, _m.ceil(inches * 2.0) / 2.0)


def evaluate_pwht_requirement(
    standard: str,
    base_metal: str,
    wall_thickness_mm: float,
    preheat_c: float = 20.0,
    heating_rate_fph: Optional[float] = None,
    cooling_rate_fph: Optional[float] = None,
) -> Dict[str, Any]:
    """
    ASME Section VIII Div 1 UCS-56 & API 1104 PWHT evaluation.
    Bekleme suresi (soaking): UCS-56 1 saat/inc, min 1 saat.
    Isıtma/soğutma hızı: UCS-56 max 400°F/saat / inc kalınlık, min 100°F/saat.
    """
    meta = get_material_metallurgy(base_metal)
    p_no = meta.get("p_no", 1)
    std = str(standard or "").upper()
    
    # UCS-56 Isıtma/soğutma hızı sınırları
    # 400°F/saat / inc kalınlık (max), minimum 100°F/saat
    inches = wall_thickness_mm / 25.4
    max_heat_rate_fph = 400.0 / max(inches, 0.1) if inches > 0 else 4000.0
    
    if heating_rate_fph is not None and heating_rate_fph > max_heat_rate_fph:
        heating_rate_warning = f"Isıtma hızı ({heating_rate_fph:.0f} °F/saat) UCS-56 max ({max_heat_rate_fph:.0f} °F/saat) aşıyor!"
    else:
        heating_rate_warning = None
    
    if cooling_rate_fph is not None and cooling_rate_fph > max_heat_rate_fph:
        cooling_rate_warning = f"Soğutma hızı ({cooling_rate_fph:.0f} °F/saat) UCS-56 max ({max_heat_rate_fph:.0f} °F/saat) aşıyor!"
    else:
        cooling_rate_warning = None
    
    # Bekleme süresi hesapla (1 saat/inc, minimum 1 saat, 0.5 saat hassasiyet)
    soak_hours = _pwht_soaking_hours(wall_thickness_mm)
    
    # ısıl işlem detayları
    pwht_details = {
        "soaking_time_h": soak_hours,
        "soaking_rule": "UCS-56: 1 saat/inc, minimum 1 saat",
        "heating_rate_max_fph": round(max_heat_rate_fph, 1),
        "cooling_rate_max_fph": round(max_heat_rate_fph, 1),
        "heating_rate_warning": heating_rate_warning,
        "cooling_rate_warning": cooling_rate_warning,
    }

    if "ASME" in std:
        if p_no == 8:
            return {
                "pwht_str": "Genel olarak uygulanmaz (ASME Sec VIII Div 1 Part UHA-51 / Sec IX QW-407.1(b))",
                "is_required": False,
                "soaking_time_h": 0.0,
                "soaking_rule": "Östenitik P-No 8: rutin PWHT yerine gerektiğinde çözelti tavlaması (solution heat treatment) değerlendirilir.",
                "pwht_temp_range_c": None,
                "rationale": (
                    "Östenitik paslanmaz çelik (P-No 8): Sensitizasyon/krom-karbür çökelmesi riski nedeniyle "
                    "rutin PWHT uygulanmaz; ısıl işlem gereksinimi referans yapı koduna (UHA-51) göre belirlenir."
                ),
            }
        if p_no == 1:
            if wall_thickness_mm > 38.1:
                soak = _pwht_soaking_hours(wall_thickness_mm)
                return {
                    "pwht_str": f"Zorunlu (ASME Sec VIII Div 1 Tablo UCS-56-1: 595°C - 650°C, bekleme {soak:.1f} saat)",
                    "is_required": True,
                    "soaking_time_h": soak_hours,
                    "soaking_rule": "UCS-56: 1 saat/inc, minimum 1 saat",
                    "pwht_temp_range_c": [595.0, 650.0],
                    "rationale": f"ASME UCS-56 Zorunluluğu: P-No 1 karbon çeliğinde et kalınlığı {wall_thickness_mm:.1f} mm > 38.1 mm (1.5 in) olduğu için PWHT yasal olarak zorunludur. Bekleme suresi {soak_hours:.1f} saat (1 saat/inc).",
                    **pwht_details
                }
            elif wall_thickness_mm > 31.75 and preheat_c < 93.3:
                soak = _pwht_soaking_hours(wall_thickness_mm)
                return {
                    "pwht_str": f"Zorunlu (ASME Sec VIII Div 1 Tablo UCS-56-1: 595°C - 650°C, bekleme {soak:.1f} saat)",
                    "is_required": True,
                    "soaking_time_h": soak_hours,
                    "soaking_rule": "UCS-56: 1 saat/inc, minimum 1 saat",
                    "pwht_temp_range_c": [595.0, 650.0],
                    "rationale": f"ASME UCS-56 Dipnot Şartı: 31.8 mm < t <= 38.1 mm aralığında ön ısıtma 93.3°C altında kaldığı için PWHT zorunludur. Bekleme {soak_hours:.1f} saat.",
                    **pwht_details
                }
            else:
                return {
                    "pwht_str": "Yok (As-Welded / Isıl İşlemsiz)",
                    "is_required": False,
                    "soaking_time_h": 0.0,
                    "soaking_rule": "UCS-56: 1 saat/inc, minimum 1 saat (muafiyette uygulanmaz)",
                    "pwht_temp_range_c": None,
                    "rationale": f"ASME UCS-56 Muafiyeti: Et kalınlığı ({wall_thickness_mm:.1f} mm <= 38.1 mm) PWHT zorunluluk sınırının altındadır.",
                    **pwht_details
                }
        elif p_no == 4:
            soak = _pwht_soaking_hours(wall_thickness_mm)
            return {
                "pwht_str": f"Zorunlu (ASME Sec VIII UCS-56-3: 650°C - 700°C, bekleme {soak:.1f} saat)",
                "is_required": True,
                "soaking_time_h": soak_hours,
                "soaking_rule": "UCS-56: 1 saat/inc, minimum 1 saat",
                "pwht_temp_range_c": [650.0, 700.0],
                "rationale": f"P-No 4 Düşük Alaşımlı Çelik (1.25Cr-0.5Mo): ASME UCS-56 uyarınca PWHT zorunludur. Bekleme {soak_hours:.1f} saat.",
                **pwht_details
            }
        elif p_no in ["5A", 5, "5B", "5C"]:
            soak = _pwht_soaking_hours(wall_thickness_mm)
            label = "P-No 5A (2.25Cr-1Mo)" if p_no in ["5A", 5] else f"P-No {p_no}"
            temp = [675.0, 730.0]
            return {
                "pwht_str": f"Zorunlu (ASME Sec VIII UCS-56-4: 675°C - 730°C, bekleme {soak:.1f} saat)",
                "is_required": True,
                "soaking_time_h": soak_hours,
                "soaking_rule": "UCS-56: 1 saat/inc, minimum 1 saat",
                "pwht_temp_range_c": temp,
                "rationale": f"{label} Düşük Alaşımlı Çelik: ASME UCS-56 uyarınca PWHT zorunludur. Bekleme {soak_hours:.1f} saat.",
                **pwht_details
            }
        else:
            return {
                "pwht_str": f"ASME dalı uygulanamadı (P-No {p_no}) — referans yapı kodu doğrulanmalıdır",
                "is_required": False,
                "soaking_time_h": 0.0,
                "soaking_rule": "UCS-56 eşlemesi tanımlı olmayan malzeme sınıfı.",
                "pwht_temp_range_c": None,
                "rationale": (
                    f"P-No {p_no} için UCS-56 eşlemesi tanımlı değildir; PWHT gereksinimi ASME Sec VIII / "
                    "B31.3 / B31.8 referans yapı kodundan doğrulanmalıdır."
                ),
                "traceability_note": "ASME P-No eşleme tablosu genişletilmelidir.",
                **pwht_details
            }

    # API 1104 Pipeline Welds
    return {
        "pwht_str": "Yok (As-Welded / None)",
        "is_required": False,
        "soaking_time_h": 0.0,
        "soaking_rule": "UCS-56: 1 saat/inc, minimum 1 saat (API 1104 saha kaynaginda uygulanmaz)",
        "pwht_temp_range_c": None,
        "rationale": "API 1104 Saha Boru Hattı Kaynağı: Saha şartlarında boru hattı çevresel kaynakları geleneksel olarak ısıl işlemsiz (As-Welded) bırakılır; çatlak kontrolü ön ısıtma ile sağlanır.",
        **pwht_details
    }

def get_complete_thermal_package(
    standard: str,
    base_metal: str,
    wall_thickness_mm: float,
    ambient_temp_c: float = 20.0,
    is_cellulosic: bool = True,
    category: str = "Category I",
    mtc_ce: Optional[float] = None,
    mtc_pcm: Optional[float] = None,
    heat_input_kj_mm: Optional[float] = None,
    chemistry: Optional[Dict[str, float]] = None,
    d2_mm: float = 0.0,
    d3_mm: float = 0.0,
    hydrogen_class: str = "H10",
    process: Optional[str] = None,
    used_pipe: bool = False,
    sour_service: bool = False,
    weld_chemistry: Optional[Dict[str, float]] = None,
    weld_length_mm: Optional[float] = None,
    is_multi_pass: Optional[bool] = None,
    postheat_applied: Optional[bool] = None,
) -> Dict[str, Any]:
    """
    Returns unified bundle of all thermal and metallurgical parameters:
    - 4 screening items: preheat / interpass / time between passes / PWHT
    - en1011_2: kapalı-form EN 1011-2 bölümü (kimya/CET/t8-5/birleşik kalınlık).
      Kimya verilmezse seçilen malzemenin standart bazlı varsayılan kompozisyonu kullanılır.
    - process: net ısı girdisi dönüşümü (Q_net = k·E) ve EN Method B için kullanılır.
    - governing_preheat_c / preheat_consistency: EN 1011-2 Ek C.8 danışma değeridir;
      yasal zorunlu minimumun (QW-406 / B31.3) altına inmez ve preheat_max_c tavanını aşmaz.
      İki modelin farkı preheat_consistency içinde şeffaf raporlanır.
    - Ek C.3.3 koşulları (a-d) weld_chemistry / weld_length_mm / is_multi_pass /
      postheat_applied ile denetlenir.
    """
    preheat_res = calculate_recommended_preheat(
        base_metal=base_metal,
        wall_thickness_mm=wall_thickness_mm,
        ambient_temp_c=ambient_temp_c,
        is_cellulosic=is_cellulosic,
        mtc_ce=mtc_ce,
        mtc_pcm=mtc_pcm
    )
    
    interpass_res = evaluate_recommended_interpass(
        base_metal=base_metal,
        category=category,
        standard=standard
    )
    
    time_res = evaluate_root_to_hot_pass_time(
        wall_thickness_mm=wall_thickness_mm,
        ambient_temp_c=ambient_temp_c,
        base_metal=base_metal,
        is_cellulosic=is_cellulosic
    )
    
    pwht_res = evaluate_pwht_requirement(
        standard=standard,
        base_metal=base_metal,
        wall_thickness_mm=wall_thickness_mm,
        preheat_c=preheat_res["preheat_temp_c"]
    )

    en1011_res = build_en1011_2_section(
        base_metal=base_metal,
        wall_thickness_mm=wall_thickness_mm,
        preheat_c=preheat_res["preheat_temp_c"],
        ambient_c=ambient_temp_c,
        heat_input_kj_mm=heat_input_kj_mm,
        chemistry=chemistry,
        d2_mm=d2_mm,
        d3_mm=d3_mm,
        hydrogen_class=hydrogen_class,
        process=process,
        weld_chemistry=weld_chemistry,
        weld_length_mm=weld_length_mm,
        is_multi_pass=is_multi_pass,
        postheat_applied=postheat_applied,
    )

    screening_c = float(preheat_res.get("preheat_temp_c") or 0.0)
    # Yasal zorunlu ön ısıtma (P-No 4/5 vb.) danışma modeliyle DÜŞÜRÜLEMEZ (QW-406 / B31.3).
    mandatory_min_c = screening_c if preheat_res.get("is_mandatory") else 0.0
    en_c = en1011_res.get("recommended_preheat_c")
    preheat_max_c = preheat_res.get("preheat_max_c")

    if en_c is None:
        governing_c = screening_c
        note = "EN 1011-2 Method B hesabı için ısı girdisi (net) gerekli; öneri tarama modeline dayanıyor."
    else:
        # EN 1011-2 Ek C.8 danışma değeri; zorunlu minimumun altına inmez.
        governing_c = max(float(en_c), mandatory_min_c)
        if mandatory_min_c and governing_c > float(en_c):
            note = (
                f"EN C.8 ({float(en_c):.0f}°C) yasal zorunlu minimumun ({mandatory_min_c:.0f}°C) altında; "
                "zorunlu minimum uygulandı (QW-406 / B31.3)."
            )
        elif abs(float(en_c) - screening_c) <= 25.0:
            note = "EN 1011-2 Ek C.8 tek doğruluk kaynağı; tarama modeli ayrı P-No tabanı."
        else:
            note = (
                f"EN C.8 ({float(en_c):.0f}°C) ve tarama modeli ({screening_c:.0f}°C) arasında > 25 °C fark; "
                "nihai öneri EN C.8'dir. Proje bazında yapı kodu tablosu ve PQR ile doğrulanmalıdır."
            )

    # Üst sınır: hesaplanan değer izin verilen maksimumu aşıyorsa kırp — ama zorunlu minimumun altına indirmeden.
    governing_exceeded = False
    if preheat_max_c is not None:
        allowed_max = max(float(preheat_max_c), mandatory_min_c)
        if governing_c > allowed_max:
            governing_c = allowed_max
            governing_exceeded = True

    preheat_consistency = {
        "screening_preheat_c": screening_c,
        "en1011_preheat_c": None if en_c is None else float(en_c),
        "governing_preheat_c": governing_c,
        "delta_c": None if en_c is None else round(float(en_c) - screening_c, 1),
        "mandatory_min_c": mandatory_min_c or None,
        "preheat_max_c": preheat_max_c,
        "preheat_exceeded": governing_exceeded,
        "note": note,
    }
    # Form/PDF tek değer kullanır (badge ile aynı): tarama bloğunu nihai değere hizala.
    # screening_preheat_c yukarıda saklandığı için tarama tabanı kaybolmaz.
    preheat_res["preheat_temp_c"] = governing_c
    preheat_res["preheat_exceeded"] = governing_exceeded

    badge = (
        f"Ön Isıtma: {governing_c}°C | "
        f"Interpass: {interpass_res['interpass_temp_max_c']}°C | "
        f"Kök-Sıcak: {time_res['minutes']} dk"
    )
    t8_5 = (en1011_res.get("t8_5") or {}).get("t8_5_seconds")
    if t8_5 is not None:
        badge += f" | t8/5: {t8_5} s"

    postheat_res = evaluate_postheat_requirement(
        base_metal=base_metal,
        wall_thickness_mm=wall_thickness_mm,
        welding_process=process or "SMAW",
        is_cellulosic=is_cellulosic,
        hydrogen_class=hydrogen_class,
        mtc_ce=mtc_ce,
        mtc_pcm=mtc_pcm,
        used_pipe=used_pipe,
        sour_service=sour_service,
    )

    return {
        "preheat": preheat_res,
        "interpass": interpass_res,
        "time_between_passes": time_res,
        "pwht": pwht_res,
        "postheat": postheat_res,
        "temper_bead": evaluate_temper_bead_qw290(
            base_metal=base_metal,
            wall_thickness_mm=wall_thickness_mm,
            welding_process=process or "SMAW",
            temper_bead_passes=1,  # Default, can be overridden by caller
        ),
        "en1011_2": en1011_res,
        "governing_preheat_c": governing_c,
        "preheat_consistency": preheat_consistency,
        "summary_badge": badge,
    }


def build_en1011_2_section(
    base_metal: str,
    wall_thickness_mm: float,
    preheat_c: float = 20.0,
    ambient_c: float = 20.0,
    heat_input_kj_mm: Optional[float] = None,
    chemistry: Optional[Dict[str, float]] = None,
    d2_mm: float = 0.0,
    d3_mm: float = 0.0,
    hydrogen_class: str = "H10",
    process: Optional[str] = None,
    weld_chemistry: Optional[Dict[str, float]] = None,
    weld_length_mm: Optional[float] = None,
    is_multi_pass: Optional[bool] = None,
    postheat_applied: Optional[bool] = None,
) -> Dict[str, Any]:
    """
    EN 1011-2 kapalı-form bölümü: kimyasal kompozisyon (MTC veya standart varsayılan),
    CE_IIW / Pcm / CET, birleşik kalınlık d=d1+d2+d3, t8/5 soğuma süresi ve
    CET tabanlı ön ısıtma önerisi (danışma amaçlı; ekranlama modeli değişmez).

    Isı girdisi EN 1011-2 gereği NET ısı girdisidir: Q_net = k · E_brüt.
    - heat_input_kj_mm: brüt ark enerjisi (API 1104 §5.3.2.6) olarak beklenir.
    - process verilirse net değere çevrilir; verilmezse brüt kabul edilir (uyarı döner).
    - Isı girdisi verilmezse t8/5 ve Method B hesabı yapılmaz (uydurma değer üretilmez).
    - Ek C.3.3 koşulları (a-d) weld_chemistry / weld_length_mm / is_multi_pass /
      postheat_applied ile denetlenir ve validity_warnings'a eklenir.
    """
    meta = get_material_metallurgy(base_metal)
    chem, source, source_note = resolve_chemistry(base_metal, chemistry)
    d_combined = calculate_combined_thickness(wall_thickness_mm, d2_mm, d3_mm)

    gross_hi = (
        float(heat_input_kj_mm)
        if (heat_input_kj_mm is not None and float(heat_input_kj_mm) > 0)
        else None
    )
    efficiency_note = None
    if gross_hi is None:
        net_hi = None
        t8_res = None
        efficiency_note = "Isı girdisi verilmediği için t8/5 ve EN Method B ön ısıtma hesabı yapılmadı."
    elif process:
        k = PROCESS_EFFICIENCY.get(str(process).upper(), 0.80)
        net_hi = round(k * gross_hi, 3)
    else:
        k = None
        net_hi = round(gross_hi, 3)
        efficiency_note = (
            "Kaynak prosesi verilmediği için ısı girdisi net değere çevrilemedi; "
            "EN 1011-2 Q değeri brüt kabul edildi (proses verilerek netleştirilmelidir)."
        )

    t8_res = (
        calculate_t8_5(net_hi, d_combined, preheat_c=preheat_c, mode="auto")
        if net_hi is not None
        else None
    )

    section: Dict[str, Any] = {
        "chemistry": chem,
        "chemistry_source": source,
        "chemistry_source_note": source_note,
        "combined_thickness_mm": d_combined,
        "heat_input_kj_mm": net_hi,
        "gross_heat_input_kj_mm": gross_hi,
        "thermal_efficiency_k": k if gross_hi is not None else None,
        "t8_5": t8_res,
        "is_stainless": bool(meta.get("is_stainless")),
    }
    if efficiency_note:
        section["heat_input_note"] = efficiency_note

    if meta.get("is_stainless", False):
        section.update({
            "cet": None, "ce_iiw": None, "pcm": None, "recommended_preheat_c": None,
            "note": "Östenitik paslanmaz (P-No 8): EN 1011-2 CET uygulanmaz; EN 1011-3 / ASME QW-406 geçerlidir.",
        })
        return section

    en = get_en1011_2_preheat(
        chem, d_combined,
        hydrogen_class=hydrogen_class, ambient_c=ambient_c,
        heat_input_kj_mm=net_hi,
        weld_chemistry=weld_chemistry,
        weld_length_mm=weld_length_mm,
        is_multi_pass=is_multi_pass,
        postheat_applied=postheat_applied,
    )
    section.update({
        "cet": en["cet"],
        "ce_iiw": en["ce_iiw"],
        "pcm": en["pcm"],
        "recommended_preheat_c": en["recommended_preheat_c"],
        "components": en["components"],
        "diffusible_hydrogen_ml_100g": en["diffusible_hydrogen_ml_100g"],
        "heat_input_required": en["heat_input_required"],
        "is_valid": en["is_valid"],
        "validity_warnings": en["validity_warnings"],
        "weld_cet": en["weld_cet"],
        "c33_conditions": en["c33_conditions"],
        "note": (
            "Kimya: kullanıcı MTC değerleri." if source == "mtc"
            else "Kimya: standart bazlı malzeme varsayılanı (MTC ile doğrulanmalıdır)."
        ),
    })
    return section


# =============================================================================
# P1.3 EN 1011-2 Kapalı-Form Hesaplamaları
#   - CE_IIW, Pcm (Ito-Bessyo), CET
#   - Birleşik ısı emilme kalınlığı d = d1 + d2 + d3
#   - t8/5 soğuma süresi (Rykalin/Rosenthal 2D & 3D, EN 1011-2 Ek C)
#   - CET + kalınlık + hidrojen sınıfına göre ön ısıtma önerisi
# =============================================================================

def calculate_ce_iiw(c: float, mn: float, cr: float = 0.0, mo: float = 0.0, v: float = 0.0,
                     ni: float = 0.0, cu: float = 0.0) -> float:
    """CE_IIW = C + Mn/6 + (Cr+Mo+V)/5 + (Ni+Cu)/15  (ağırlık %)."""
    return round(c + mn / 6.0 + (cr + mo + v) / 5.0 + (ni + cu) / 15.0, 4)


def calculate_pcm(c: float, si: float = 0.0, mn: float = 0.0, cu: float = 0.0, cr: float = 0.0,
                  ni: float = 0.0, mo: float = 0.0, v: float = 0.0, b: float = 0.0) -> float:
    """Pcm (Ito-Bessyo) = C + Si/30 + (Mn+Cu+Cr)/20 + Ni/60 + Mo/15 + V/10 + 5B."""
    return round(c + si / 30.0 + (mn + cu + cr) / 20.0 + ni / 60.0 + mo / 15.0 + v / 10.0 + 5.0 * b, 4)


def calculate_cet(c: float, mn: float = 0.0, mo: float = 0.0, cr: float = 0.0, cu: float = 0.0,
                  ni: float = 0.0) -> float:
    """CET = C + (Mn+Mo)/10 + (Cr+Cu)/20 + Ni/40  (EN 1011-2)."""
    return round(c + (mn + mo) / 10.0 + (cr + cu) / 20.0 + ni / 40.0, 4)


def calculate_ce_b31_8(c: float, mn: float) -> float:
    """B31.8 CE = C + Mn/4 (ağırlık %) — ASME B31.8 Kısım 5 / Bölüm 8.
    
    Referans: ASME B31.8 §841.1 / §841.2 — Karbon çelik kaynak ön ısıtması
    CE = C + Mn/4 (ağırlık %)
    """
    return round(c + mn / 4.0, 4)


def calculate_combined_thickness(d1: float, d2: float = 0.0, d3: float = 0.0) -> float:
    """EN 1011-2 birleşik ısı emilme kalınlığı d = d1 + d2 + d3 (mm)."""
    return round(float(d1) + float(d2) + float(d3), 3)


def calculate_t8_5(heat_input_kj_mm: float, thickness_mm: float, preheat_c: float = 20.0,
                   mode: str = "auto", f2: float = 1.0, f3: float = 1.0) -> Dict[str, Any]:
    """
    EN 1011-2 Ek C / Rykalin t8/5 soğuma süresi (sn).
      2D (ince plaka): t8/5 = (4300 - 4.3·T0) · 10^5 · F2 · (Q/d)^2 · [1/(500-T0)^2 - 1/(800-T0)^2]
      3D (kalın plaka): t8/5 = (6700 - 5·T0) · F3 · Q · [1/(500-T0) - 1/(800-T0)]
    Q = NET ısı girdisi (kJ/mm), d = birleşik kalınlık (mm), T0 = ön ısıtma (°C),
    F2/F3 = 2D/3D şekil faktörleri (EN 1011-2 Ek C).
    mode: '2d' | '3d' | 'auto'. auto seçiminde geçiş kalınlığı ısı girdisine bağlıdır:
        2D ve 3D denklemleri eşitlenerek d_t = sqrt(F2·k2·Q / (F3·k3)) bulunur;
        d < d_t -> 2D, aksi 3D. (Q=1 kJ/mm, T0=20 °C, F2=F3=1 -> d_t ≈ 14.7 mm)
    """
    Q = float(heat_input_kj_mm)
    d = max(float(thickness_mm), 0.1)
    T0 = float(preheat_c)
    if not (math.isfinite(Q) and math.isfinite(d) and math.isfinite(T0)):
        raise ValueError("Isı girdisi, kalınlık ve ön ısıtma sonlu sayılar olmalıdır.")
    if T0 >= 500:
        raise ValueError("Ön ısıtma sıcaklığı 500 °C'den düşük olmalıdır.")
    if Q <= 0:
        raise ValueError("Isı girdisi 0'dan büyük olmalıdır.")
    if f2 <= 0 or f3 <= 0:
        raise ValueError("Şekil faktörleri (F2, F3) 0'dan büyük olmalıdır.")

    k2 = (4300.0 - 4.3 * T0) * 1e5 * (
        1.0 / (500.0 - T0) ** 2 - 1.0 / (800.0 - T0) ** 2)
    k3 = (6700.0 - 5.0 * T0) * (
        1.0 / (500.0 - T0) - 1.0 / (800.0 - T0))

    two_d = f2 * k2 * (Q / d) ** 2
    three_d = f3 * k3 * Q
    d_transition = math.sqrt((f2 * k2 * Q) / (f3 * k3)) if (k3 > 0 and f3 > 0) else float("inf")

    mode_norm = str(mode or "auto").strip().lower()
    mode_note = None
    if mode_norm == "2d":
        chosen, m = two_d, "2D"
    elif mode_norm == "3d":
        chosen, m = three_d, "3D"
    else:
        if mode_norm != "auto":
            mode_note = f"Geçersiz mod '{mode}'; otomatik (Q'ya bağlı geçiş) kullanıldı."
        chosen, m = (two_d, "2D") if d < d_transition else (three_d, "3D")

    result = {
        "t8_5_seconds": round(chosen, 2),
        "mode": m,
        "mode_selection": "Q'ya bağlı geçiş kalınlığı (EN 1011-2 Ek C)"
        if mode_norm not in ("2d", "3d") else "Kullanıcı seçimi",
        "transition_thickness_mm": round(d_transition, 2) if math.isfinite(d_transition) else None,
        "t8_5_2d_seconds": round(two_d, 2),
        "t8_5_3d_seconds": round(three_d, 2),
        "heat_input_kj_mm": Q,
        "thickness_mm": d,
        "preheat_c": T0,
        "shape_factors": {"F2": f2, "F3": f3},
        "rule": "EN 1011-2 Ek C / Rykalin-Rosenthal (t8/5)",
    }
    if mode_note:
        result["mode_note"] = mode_note
    return result


def get_en1011_2_preheat(chemistry: Dict[str, float], thickness_mm: float,
                         hydrogen_class: str = "H10", ambient_c: float = 20.0,
                         d2: float = 0.0, d3: float = 0.0,
                         heat_input_kj_mm: Optional[float] = None,
                         weld_chemistry: Optional[Dict[str, float]] = None,
                         weld_length_mm: Optional[float] = None,
                         is_multi_pass: Optional[bool] = None,
                         postheat_applied: Optional[bool] = None) -> Dict[str, Any]:
    """
    EN 1011-2 Ek C.8 (Method B) kapalı-form ön ısıtma hesabı:

        Tp = 697·CET + 160·tanh(d/35) + 62·HD^0.35 + (53·CET − 32)·Q − 328   [°C]

    Geçerlilik aralığı (EN 1011-2 C.8):
        CET = %0.2–0.5 · d = 10–90 mm · HD = 1–20 ml/100g · Q = 0.5–4.0 kJ/mm
        (akma dayanımı <= 1000 N/mm²)

    Ek C.3.3 koşulları (Method B geçerliliği):
        (a) Ana metal CET >= kaynak metal CET + 0.03
        (b) Min. 50 mm dikiş boyu
        (c) Çok paslı ısı transferi
        (d) Post-heating (gerekliyse)

    - HD, hidrojen sınıfından üst sınır olarak eşlenir: H5→5, H10→10, H15→15 ml/100g.
    - Q net ısı girdisidir; verilmezse hesap yapılmaz (uydurma değer üretilmez).
    - Sonuç negatif çıkarsa 0 °C'ye kırpılır ("ön ısıtma gerekmez").
    - Ortam sıcaklığı C.8 denkleminde parametre değildir; bilgi amaçlı döner
      (soğuk ortam etkisi için EN 1011-2 Ek C.3.6/C.8 koşulları ve t8/5 kullanılır).
    """
    c = float(chemistry.get("C", 0.0))
    mn = float(chemistry.get("Mn", 0.0))
    si = float(chemistry.get("Si", 0.0))
    cr = float(chemistry.get("Cr", 0.0))
    mo = float(chemistry.get("Mo", 0.0))
    ni = float(chemistry.get("Ni", 0.0))
    cu = float(chemistry.get("Cu", 0.0))
    v = float(chemistry.get("V", 0.0))
    b = float(chemistry.get("B", 0.0))

    cet = calculate_cet(c, mn, mo, cr, cu, ni)
    ce_iiw = calculate_ce_iiw(c, mn, cr, mo, v, ni, cu)
    pcm = calculate_pcm(c, si, mn, cu, cr, ni, mo, v, b)
    d_combined = calculate_combined_thickness(thickness_mm, d2, d3)

    h = str(hydrogen_class or "H10").upper()
    hd = {"H5": 5.0, "H10": 10.0, "H15": 15.0}.get(h, 10.0)

    q = (
        float(heat_input_kj_mm)
        if (heat_input_kj_mm is not None and float(heat_input_kj_mm) > 0)
        else None
    )

    validity_warnings = []
    if not (0.20 <= cet <= 0.50):
        validity_warnings.append(
            f"CET={cet:.3f} EN 1011-2 C.8 geçerlilik aralığı [0.20 - 0.50] dışındadır."
        )
    if not (10.0 <= d_combined <= 90.0):
        validity_warnings.append(
            f"Birleşik kalınlık d={d_combined:.1f} mm EN 1011-2 C.8 geçerlilik aralığı [10 - 90 mm] dışındadır."
        )
    if q is not None and not (0.50 <= q <= 4.0):
        validity_warnings.append(
            f"Isı girdisi Q={q:.3f} kJ/mm EN 1011-2 C.8 geçerlilik aralığı [0.5 - 4.0 kJ/mm] dışındadır."
        )

    # --- EN 1011-2 Ek C.3.3 koşulları ---
    # C.3.3(a): Ana metal CET >= kaynak metal CET + 0.03
    weld_cet = None
    if weld_chemistry is not None:
        wc = weld_chemistry
        weld_cet = calculate_cet(
            float(wc.get("C", 0.0)), float(wc.get("Mn", 0.0)),
            float(wc.get("Mo", 0.0)), float(wc.get("Cr", 0.0)),
            float(wc.get("Cu", 0.0)), float(wc.get("Ni", 0.0)),
        )
        if cet < weld_cet + 0.03:
            validity_warnings.append(
                f"EN 1011-2 Ek C.3.3(a): Ana metal CET ({cet:.3f}), kaynak metal CET "
                f"({weld_cet:.3f}) + 0.03 eşiğinin altında; Method B geçerliliği sınırlı."
            )
    # C.3.3(b): Min. 50 mm dikiş boyu
    if weld_length_mm is not None:
        if float(weld_length_mm) < 50.0:
            validity_warnings.append(
                f"EN 1011-2 Ek C.3.3(b): Dikiş boyu {float(weld_length_mm):.0f} mm < 50 mm; "
                "Method B geçerliliği sınırlı."
            )
    # C.3.3(c): Çok paslı ısı transferi
    if is_multi_pass is False:
        validity_warnings.append(
            "EN 1011-2 Ek C.3.3(c): Tek paslı kaynak; Method B çok paslı ısı transferi varsayımıyla ilişkilidir."
        )
    # C.3.3(d): Post-heating
    if postheat_applied is False:
        validity_warnings.append(
            "EN 1011-2 Ek C.3.3(d): Post-heating uygulanmıyor; yüksek hidrojen / kalın et kombinasyonunda gerekli olabilir."
        )

    components = None
    recommended = None
    if q is not None:
        cet_term = round(697.0 * cet, 1)
        thickness_term = round(160.0 * math.tanh(d_combined / 35.0), 1)
        hydrogen_term = round(62.0 * (hd ** 0.35), 1)
        heat_input_term = round((53.0 * cet - 32.0) * q, 1)
        raw_tp = cet_term + thickness_term + hydrogen_term + heat_input_term - 328.0
        recommended = round(max(0.0, raw_tp), 0)
        components = {
            "cet_term_c": cet_term,
            "thickness_term_c": thickness_term,
            "hydrogen_term_c": hydrogen_term,
            "heat_input_term_c": heat_input_term,
            "constant_c": -328.0,
            "raw_preheat_c": round(raw_tp, 1),
            "no_preheat_required": raw_tp <= 0.0,
        }

    return {
        "cet": cet, "ce_iiw": ce_iiw, "pcm": pcm,
        "combined_thickness_mm": d_combined,
        "hydrogen_class": h,
        "diffusible_hydrogen_ml_100g": hd,
        "heat_input_kj_mm": q,
        "heat_input_required": q is None,
        "ambient_c": ambient_c,
        "recommended_preheat_c": recommended,
        "components": components,
        "is_valid": len(validity_warnings) == 0,
        "validity_warnings": validity_warnings,
        "weld_cet": weld_cet,
        "c33_conditions": {
            "a_parent_cet_ge_weld_plus_003": (
                cet >= weld_cet + 0.03 if weld_cet is not None else None
            ),
            "b_min_50mm_weld_length": (
                float(weld_length_mm) >= 50.0 if weld_length_mm is not None else None
            ),
            "c_multi_pass": is_multi_pass,
            "d_postheat_applied": postheat_applied,
        },
        "rule": "EN 1011-2 Ek C.8 (Method B): Tp = 697·CET + 160·tanh(d/35) + 62·HD^0.35 + (53·CET−32)·Q − 328",
    }
