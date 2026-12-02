"""
WPQ / WOPQ (Welder & Welding Operator Performance Qualification) Motoru
- ASME BPVC Section IX QW-300 serisi:
  * Kaynakçı (Welder): QW-304 / QW-350 / Form QW-484A, QW-452.1, QW-452.3, QW-433, QW-461.9
  * Operatör (Welding Operator): QW-305 / QW-360 / Form QW-484B
- API 1104 Kısım 6 (Welder) & Kısım 12.6 (Welding Operator)
- EN ISO 9606-1 (Kaynakçı) & EN ISO 14732 (Kaynak Operatörü)

Not: Ön-kontrol / kalifikasyon takip amaçlıdır; nihai kalifikasyon ilgili standardın tam metniyle teyit edilmelidir.
"""

from datetime import date, timedelta
import re
from typing import Dict, Any, List, Optional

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

# Köşe (fillet) kaynağı pozisyon matrisi (ASME QW-461.4 / QW-461.9)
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

ISO_6947_LABELS = {
    "1G": "PA",
    "2G": "PC",
    "3G": "PF/PG",
    "4G": "PE",
    "5G": "PF/PG/PH/PJ",
    "6G": "H-L045/J-L045",
    "6GR": "H-L045 (Kısıtlı)",
    "1F": "PA",
    "2F": "PB",
    "3F": "PF/PG",
    "4F": "PD",
    "5F": "PH/PJ",
    "6F": "H-L045/J-L045",
}


def _norm_pos(p: str) -> str:
    s = str(p or "5G").upper()
    if "ALL" in s:
        return "ALL"
    for k in ["6GR", "6G", "5G", "4G", "3G", "2G", "1G", "6F", "5F", "4F", "3F", "2F", "1F"]:
        if k in s:
            return k
    return "5G"


def _std_family(standard: str) -> str:
    s = str(standard or "").upper()
    if "ISO" in s or "9606" in s or "14732" in s:
        return "ISO"
    if s.startswith("ASME"):
        return "ASME"
    return "API"


def _parse_iso_date(val: Optional[str]) -> Optional[date]:
    if not val:
        return None
    s = str(val).strip()[:10]
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def evaluate_continuity(
    test_date: Optional[str] = None,
    last_continuity_date: Optional[str] = None,
    expiry_date: Optional[str] = None,
    today: Optional[date] = None,
) -> Dict[str, Any]:
    """6 aylık süreklilik penceresini (+180 gün) hesaplar: ACTIVE / EXPIRING_SOON / EXPIRED / UNKNOWN."""
    ref_today = today or date.today()
    due = _parse_iso_date(expiry_date)
    if due is None:
        base = _parse_iso_date(last_continuity_date) or _parse_iso_date(test_date)
        if base is not None:
            due = base + timedelta(days=180)
    if due is None:
        return {"status": "UNKNOWN", "days_remaining": None, "next_due_date": None}

    days_rem = (due - ref_today).days
    if days_rem < 0:
        status = "EXPIRED"
    elif days_rem <= 30:
        status = "EXPIRING_SOON"
    else:
        status = "ACTIVE"
    return {"status": status, "days_remaining": days_rem, "next_due_date": due.isoformat()}


def _f_number_scope(filler_f_number: Optional[str], std_family: str) -> List[str]:
    raw = str(filler_f_number or "").upper().strip()
    m = re.search(r"([1-6])", raw)
    if not m:
        return []
    f_no = int(m.group(1))
    if std_family == "ASME":
        # ASME IX Table QW-433 (karbon/düşük alaşımlı çelik elektrotlar F-1..F-4)
        if 1 <= f_no <= 4:
            return [f"F-{i}" for i in range(1, f_no + 1)]
    return [f"F-{f_no}"]


def evaluate_wpq(
    standard: str,
    position: str,
    coupon_thickness_mm: float,
    coupon_od_mm: Optional[float] = None,
    welding_process: str = "SMAW",
    progression: str = "vertical_down",
    product_form: str = "pipe",
    deposit_layers: Optional[int] = None,
    qualification_role: str = "welder",
    backing_used: bool = True,
    filler_f_number: Optional[str] = None,
    equipment_type: Optional[str] = None,
    visual_control: str = "direct",
    auto_voltage_control: bool = False,
    auto_joint_tracking: bool = False,
    test_date: Optional[str] = None,
    last_continuity_date: Optional[str] = None,
    expiry_date: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Kaynakçı (WPQ) veya Kaynak Operatörü (WOPQ) test kuponundan kalifiye edilen kapsamı hesaplar.
    """
    std = _std_family(standard)
    role = "operator" if str(qualification_role or "welder").lower() == "operator" else "welder"
    pos = _norm_pos(position)
    proc = (welding_process or ("SAW" if role == "operator" else "SMAW")).upper()
    T = float(coupon_thickness_mm or 0.0)
    if T <= 0:
        raise ValueError("Kupon kalınlığı pozitif olmalıdır.")
    OD = float(coupon_od_mm) if coupon_od_mm else None

    # 1. Pozisyon yeterliliği
    if std in ("ASME", "ISO"):
        positions = (ASME_FILLET_POSITION_MATRIX if pos.endswith("F") else POSITION_MATRIX).get(pos, [pos])
    else:
        positions = (API_FILLET_POSITION_MATRIX if pos.endswith("F") else API_POSITION_MATRIX).get(pos, [pos])

    # 2. Kalınlık & Çap kapsamı (Operatör vs Kaynakçı)
    d_min: Optional[float] = None
    d_max: Optional[float] = None
    extra_notes: List[str] = []

    if role == "operator":
        # QW-305 / QW-360 (ASME), §12.6 (API), EN ISO 14732: operatör kalınlık/çap ile kısıtlı değildir
        t_min: Optional[float] = None
        t_max: Optional[float] = None
        d_note = "Operatör kalifikasyonunda çap/kalınlık WPS sınırları dahilinde sınırsızdır."
    elif std == "ISO":
        # EN ISO 9606-1:2017 Madde 6.3 & 6.4
        if T < 3.0:
            t_min, t_max = round(T, 2), round(2.0 * T, 2)
        elif T < 12.0:
            t_min, t_max = 3.0, round(2.0 * T, 2)
        else:
            t_min, t_max = 3.0, None
        if OD is None or OD <= 0:
            d_note = "Plaka testi (>= 500 mm borular da kapsanabilir — ISO 9606-1 §6.4)."
        elif OD <= 25.0:
            d_min, d_max = round(OD, 1), round(2.0 * OD, 1)
            d_note = f"EN ISO 9606-1: D <= 25 mm için {d_min} – {d_max} mm aralığı kalifiye edilir."
        else:
            d_min, d_max = max(25.0, round(0.5 * OD, 1)), None
            d_note = f"EN ISO 9606-1: D > 25 mm için >= {d_min} mm boru çapları kalifiye edilir."
    elif std == "API":
        # API 1104 §6.2.2(d)-(e) çap ve kalınlık grupları + QW-452.1 uyumlu sayısal sınırlar
        if T < 4.8:
            t_min, t_max = round(T, 2), 4.79
            extra_notes.append("API 1104 §6.2.2(e): İnce duvar grubu (t < 4.8 mm).")
        elif T <= 19.1:
            t_min, t_max = 4.8, 19.1
            extra_notes.append("API 1104 §6.2.2(e): Orta duvar grubu (4.8 – 19.1 mm).")
        else:
            t_min, t_max = 19.1, None
            extra_notes.append("API 1104 §6.2.2(e): Kalın duvar grubu (t > 19.1 mm).")

        if OD is None or OD <= 0:
            d_note = "Boru dış çapı belirtilmedi."
        elif OD < 60.3:
            d_min, d_max = 0.0, 60.29
            d_note = "API 1104 §6.2.2(d) Grup 1: OD < 60.3 mm (2-3/8 in.)."
        elif OD <= 323.9:
            d_min, d_max = 60.3, 323.9
            d_note = "API 1104 §6.2.2(d) Grup 2: 60.3 mm – 323.9 mm (12-3/4 in.)."
        else:
            d_min, d_max = 323.91, None
            d_note = "API 1104 §6.2.2(d) Grup 3: OD > 323.9 mm."
    else:
        # ASME QW-452.1(b) / QW-452.3
        if T < 3.0:
            t_min, t_max = round(T, 2), round(2.0 * T, 2)
        elif T <= 19.0:
            t_min, t_max = 3.0, round(2.0 * T, 2)
        else:
            t_min, t_max = 3.0, None
        if deposit_layers is not None and T >= 13.0 and int(deposit_layers) >= 3:
            t_max = None

        if OD is None or OD <= 0:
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

    # 3. Backing & Dolgu / Operatör Kontrolleri
    qualified_backing = (
        "Altlıklı ve Altlıksız (QW-402.4 / ss nb)"
        if not backing_used
        else "Yalnız Altlıklı / Tek Taraf Altlıklı (With Backing / ss mb)"
    )
    f_scope = _f_number_scope(filler_f_number, std) if role == "welder" else []
    operator_controls = None
    if role == "operator":
        operator_controls = {
            "equipment_type": equipment_type or ("Tozaltı Traktör / Kolon-Bum" if proc == "SAW" else "Mekanize Orbital / Araba"),
            "visual_control": visual_control or "direct",
            "auto_voltage_control": bool(auto_voltage_control),
            "auto_joint_tracking": bool(auto_joint_tracking),
        }

    # 4. Progresyon
    prog_note = ""
    if pos in ("3G", "5G", "6G", "6GR", "3F", "5F", "6F"):
        prog = str(progression or "vertical_down")
        prog_note = f"İlerleme yönü: {prog}. Dikey pozisyonda yön (uphill/downhill) yeterlilikte esastır."

    # 5. Form Referansı & Kural Dayanağı
    if std == "ASME":
        form_ref = "ASME Form QW-484B" if role == "operator" else "ASME Form QW-484A"
        rule_basis = (
            "ASME Sec IX QW-305 / QW-360 (Kaynak Operatörü Kalifikasyonu)"
            if role == "operator"
            else "ASME Sec IX QW-304/QW-350, QW-452.1, QW-452.3, QW-461.9"
        )
    elif std == "ISO":
        form_ref = "EN ISO 14732" if role == "operator" else "EN ISO 9606-1"
        rule_basis = (
            "EN ISO 14732 (Mekanize/Otomatik Kaynak Operatörü Yeterlilik Sınavı)"
            if role == "operator"
            else "EN ISO 9606-1 (Çelik Kaynakçıları Yeterlilik Sınavı — ISO 6947)"
        )
    else:
        form_ref = "API 1104 Sec. 12.6" if role == "operator" else "API 1104 Sec. 6"
        rule_basis = (
            "API 1104 §12.6 (Mekanize Kaynak Operatörü & Ünite Kalifikasyonu)"
            if role == "operator"
            else "API 1104 Kısım 6 (Welder Qualification — Tekli/Çoklu)"
        )

    continuity = evaluate_continuity(
        test_date=test_date,
        last_continuity_date=last_continuity_date,
        expiry_date=expiry_date,
    )

    return {
        "standard": standard,
        "qualification_role": role,
        "form_reference": form_ref,
        "welder_position": pos,
        "iso6947_position": ISO_6947_LABELS.get(pos, pos),
        "qualified_positions": positions,
        "welding_process": proc,
        "coupon_thickness_mm": T,
        "qualified_thickness_min_mm": t_min,
        "qualified_thickness_max_mm": t_max,
        "coupon_od_mm": OD,
        "qualified_diameter_min_mm": d_min,
        "qualified_diameter_max_mm": d_max,
        "diameter_note": d_note,
        "progression_note": prog_note,
        "backing_used": bool(backing_used),
        "qualified_backing": qualified_backing,
        "filler_f_number": filler_f_number,
        "qualified_f_numbers": f_scope,
        "operator_controls": operator_controls,
        "continuity": continuity,
        "notes": extra_notes,
        "rule_basis": rule_basis,
    }


def wpq_is_valid_for(
    wpq: Dict[str, Any],
    position: str,
    thickness_mm: float,
    od_mm: Optional[float] = None,
    welding_process: str = "SMAW",
    qualification_role: Optional[str] = None,
    backing_used: Optional[bool] = None,
) -> Dict[str, Any]:
    """Mevcut bir WPQ/WOPQ kaydının belirli bir işi kapsayıp kapsamadığını değerlendirir."""
    reasons: List[str] = []
    pos = _norm_pos(position)

    if qualification_role is not None:
        rec_role = str(wpq.get("qualification_role") or "welder").lower()
        req_role = str(qualification_role).lower()
        if rec_role != req_role:
            reasons.append(f"Rol uyuşmazlığı: sertifika '{rec_role}', talep '{req_role}'.")

    cont = wpq.get("continuity") or evaluate_continuity(
        test_date=wpq.get("test_date"),
        last_continuity_date=wpq.get("last_continuity_date"),
        expiry_date=wpq.get("expiry_date"),
    )
    if cont.get("status") == "EXPIRED":
        reasons.append(f"6 aylık süreklilik süresi dolmuş (Son tarih: {cont.get('next_due_date')}).")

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

    if backing_used is False and wpq.get("backing_used") in (1, True):
        reasons.append("İş altlıksız (without backing) kaynak gerektiriyor; sertifika yalnız altlıklı.")

    return {"is_valid": len(reasons) == 0, "reasons": reasons, "continuity": cont}
