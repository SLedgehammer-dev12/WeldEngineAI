"""
WPQ (Welder Performance Qualification) Motoru
- ASME BPVC Section IX QW-300 serisi (QW-304/QW-305 pozisyon, QW-452.1 kalınlık,
  QW-452.3 çap, QW-461.9 pozisyon matrisi)
- API 1104 Kısım 6 (Qualification of Welders)

Not: Danışma/ön-kontrol amaçlıdır; nihai kalifikasyon ilgili standardın tam
metni ve şirket şartnamesine göre teyit edilmelidir.
"""

from typing import Dict, Any, Optional

# ASME QW-461.9 pozisyon matrisi (audit_engine ile aynı konvansiyon)
POSITION_MATRIX = {
    "1G": ["1G"],
    "2G": ["1G", "2G"],
    "3G": ["1G", "3G"],
    "4G": ["1G", "4G"],
    "5G": ["1G", "5G", "3G", "4G"],
    "6G": ["1G", "2G", "3G", "4G", "5G", "6G", "ALL"],
    "6GR": ["1G", "2G", "3G", "4G", "5G", "6G", "6GR", "ALL"],
    "ALL": ["1G", "2G", "3G", "4G", "5G", "6G", "ALL"],
}

# API 1104 Kısım 6 pozisyon yeterliliği (boru, alın kaynağı)
API_POSITION_MATRIX = {
    "1G": ["1G"],
    "2G": ["2G"],
    "5G": ["1G", "2G", "5G"],
    "6G": ["1G", "2G", "5G", "6G"],
}

# Köşe (fillet) kaynağı pozisyon matrisi (ASME QW-461.4 analog; tarama değeri)
ASME_FILLET_POSITION_MATRIX = {
    "1F": ["1F"],
    "2F": ["1F", "2F"],
    "3F": ["1F", "3F"],
    "4F": ["1F", "4F"],
    "5F": ["1F", "2F", "3F", "4F", "5F"],
    "6F": ["1F", "2F", "3F", "4F", "5F", "6F", "ALL"],
    "ALL": ["1F", "2F", "3F", "4F", "5F", "6F", "ALL"],
}

# API 1104 Kısım 6 köşe (fillet) kaynağı pozisyon yeterliliği
API_FILLET_POSITION_MATRIX = {
    "1F": ["1F"],
    "2F": ["1F", "2F"],
    "3F": ["1F", "3F"],
    "4F": ["1F", "4F"],
    "5F": ["1F", "2F", "3F", "4F", "5F"],
    "6F": ["1F", "2F", "3F", "4F", "5F", "6F"],
}


def _norm_pos(p: str) -> str:
    s = str(p or "5G").upper()
    if "ALL" in s:
        return "ALL"
    for k in ["6GR", "6G", "5G", "4G", "3G", "2G", "1G", "6F", "5F", "4F", "3F", "2F", "1F"]:
        if k in s:
            return k
    return "5G"


def evaluate_wpq(standard: str, position: str, coupon_thickness_mm: float,
                 coupon_od_mm: Optional[float] = None, welding_process: str = "SMAW",
                 progression: str = "vertical_down", product_form: str = "pipe",
                 deposit_layers: Optional[int] = None) -> Dict[str, Any]:
    """
    Bir kaynakçının test kuponundan kalifiye ettiği pozisyon/kalınlık/çap aralığını hesaplar.

    - Kalınlık: ASME QW-452.1(b) — T<3: [T, 2T]; 3<=T<=19: [3, 2T];
      T>19 veya (T>=13 ve >=3 katman): [3, sınırsız (maks. kaynaklanacak)].
      API 1104 Kısım 6 için de aynı muhafazakar aralık uygulanır.
    - Çap: ASME QW-452.3 — test OD<25: yalnız o çap; 25<=OD<73: min 25; OD>=73: tüm çaplar.
    """
    std = "ASME" if str(standard).upper().startswith("ASME") else "API"
    pos = _norm_pos(position)
    T = float(coupon_thickness_mm or 0.0)
    if T <= 0:
        raise ValueError("Kupon kalınlığı pozitif olmalıdır.")
    OD = float(coupon_od_mm) if coupon_od_mm else None

    # Pozisyon yeterliliği
    if std == "ASME":
        if pos.endswith("F"):
            positions = ASME_FILLET_POSITION_MATRIX.get(pos, [pos])
        else:
            positions = POSITION_MATRIX.get(pos, [pos])
    else:
        if pos.endswith("F"):
            positions = API_FILLET_POSITION_MATRIX.get(pos, [pos])
        else:
            positions = API_POSITION_MATRIX.get(pos, [pos])

    # Kalınlık aralığı (QW-452.1(b) / API Kısım 6)
    if T < 3.0:
        t_min = round(T, 2)
        t_max: Optional[float] = round(2.0 * T, 2)
    elif T <= 19.0:
        t_min = 3.0
        t_max = round(2.0 * T, 2)
    else:
        t_min = 3.0
        t_max = None  # sınırsız (maks. kaynaklanacak)
    if deposit_layers is not None and T >= 13.0 and int(deposit_layers) >= 3:
        t_max = None  # QW-452.1(b): >=13 mm, >=3 katman -> sınırsız

    # Çap aralığı (QW-452.3 / API Kısım 6)
    d_min: Optional[float]
    d_max: Optional[float]
    if OD is None or OD <= 0:
        d_min, d_max = None, None
        d_note = "Boru dış çapı belirtilmedi (plaka/boru dışı)."
    elif OD >= 73.0:
        d_min, d_max = None, None
        d_note = "OD >= 73 mm (2-7/8 in.): tüm çaplar kalifiye edilir (min. 73 mm)."
    elif OD >= 25.0:
        d_min, d_max = 25.0, None
        d_note = "25 mm <= OD < 73 mm: en az 25 mm çap kalifiye edilir."
    else:
        d_min, d_max = OD, OD
        d_note = f"OD < 25 mm: yalnızca test çapı ({OD} mm) kalifiye edilir."

    # Progresyon (yalnızca dikey pozisyonlarda kısıt)
    prog_note = ""
    if pos in ("3G", "5G", "6G", "6GR", "3F", "5F", "6F"):
        prog = str(progression or "vertical_down")
        prog_note = f"İlerleme yönü: {prog}. Dikey pozisyonda yön (uphill/downhill) kaynakçı yeterliliğinde ayrıca değerlendirilir."

    return {
        "standard": standard,
        "welder_position": pos,
        "qualified_positions": positions,
        "welding_process": (welding_process or "SMAW").upper(),
        "coupon_thickness_mm": T,
        "qualified_thickness_min_mm": t_min,
        "qualified_thickness_max_mm": t_max,
        "coupon_od_mm": OD,
        "qualified_diameter_min_mm": d_min,
        "qualified_diameter_max_mm": d_max,
        "diameter_note": d_note,
        "progression_note": prog_note,
        "rule_basis": ("ASME Sec IX QW-304/QW-305, QW-452.1, QW-452.3, QW-461.9"
                       if std == "ASME" else "API 1104 Kısım 6 (Welder Qualification)"),
    }


def wpq_is_valid_for(wpq: Dict[str, Any], position: str, thickness_mm: float,
                     od_mm: Optional[float] = None, welding_process: str = "SMAW") -> Dict[str, Any]:
    """Mevcut bir WPQ kaydının belirli bir işi kapsayıp kapsamadığını değerlendirir."""
    reasons = []
    pos = _norm_pos(position)
    qualified_positions = wpq.get("qualified_positions") or []
    if "ALL" not in qualified_positions and pos not in qualified_positions:
        reasons.append(f"Pozisyon {pos}, kalifiye pozisyonlar {qualified_positions} içinde değil.")
    tmin = wpq.get("qualified_thickness_min_mm")
    tmax = wpq.get("qualified_thickness_max_mm")
    if tmin is not None and thickness_mm < tmin:
        reasons.append(f"Kalınlık {thickness_mm} mm < min {tmin} mm.")
    if tmax is not None and thickness_mm > tmax:
        reasons.append(f"Kalınlık {thickness_mm} mm > max {tmax} mm.")
    dmin = wpq.get("qualified_diameter_min_mm")
    dmax = wpq.get("qualified_diameter_max_mm")
    if od_mm is not None and dmin is not None and od_mm < dmin:
        reasons.append(f"Çap {od_mm} mm < min {dmin} mm.")
    if od_mm is not None and dmax is not None and od_mm > dmax:
        reasons.append(f"Çap {od_mm} mm > max {dmax} mm.")
    if (wpq.get("welding_process") or "").upper() != (welding_process or "").upper():
        reasons.append(f"Proses uyuşmazlığı: {wpq.get('welding_process')} != {welding_process}.")
    return {"is_valid": len(reasons) == 0, "reasons": reasons}
