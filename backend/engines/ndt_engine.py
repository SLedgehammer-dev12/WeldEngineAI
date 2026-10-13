"""
NDT (Tahribatsız Muayene) Kabul Kriterleri Motoru
- API 1104 (22. Baskı) Kısım 9: RT (§9.3), MT (§9.4), PT (§9.5), UT (§9.6),
  görsel kabul (undercut §9.7, internal concavity §9.8)
- ASME BPVC Section VIII Div. 1 Appendix 12 (RT kabul kriterleri)

Not: Bu modül danışma/ön-kontrol amaçlıdır; nihai kabul ilgili standardın
tam metnine ve şirket şartnamesine göre yapılmalıdır.
"""

import math
from typing import Dict, Any, List, Optional


def _num(value, default: float = 0.0) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return default
    return v if math.isfinite(v) else default


# API 1104 Kısım 9 genel sınırlar (mm)
API1104_LIMITS = {
    "porosity_max_mm": 3.2,           # gaz gözeneği (tek) tipik
    "porosity_max_accum_mm": 6.4,     # kümülatif (12 in içinde) tipik
    "slag_single_max_mm": 13.0,       # cüruf kalıntısı boy (0.5 in)
    "slag_depth_max_mm": 0.8,         # derinlik
    "undercut_max_depth_mm": 0.8,     # 12.5% t ile min
    "internal_concavity_max_mm": 0.8,
    "ip_length_factor": 1.0,          # IP boy <= t (basitleştirilmiş)
    "ip_max_cap_mm": 25.0,
}

# Yöntem bazlı geçerli kusur tipleri
_METHOD_TYPES = {
    "RT": ["crack", "incomplete_penetration", "incomplete_fusion", "porosity", "slag", "undercut", "burn_through"],
    "UT": ["crack", "incomplete_penetration", "incomplete_fusion", "porosity", "slag"],
    "MT": ["crack", "surface_break"],
    "PT": ["crack", "surface_break"],
    "VT": ["undercut", "internal_concavity", "excess_reinforcement"],
}


def evaluate_ndt(defect_type: str, length_mm: float = 0.0, depth_mm: float = 0.0,
                 thickness_mm: float = 8.18, method: str = "RT",
                 standard: str = "API 1104") -> Dict[str, Any]:
    """
    Tek bir kusuru standart kabul kriterine göre değerlendirir.
    Döner: status (PASS/FAIL), limit, rule, note.
    """
    dt = (defect_type or "").lower().strip()
    std = "ASME" if str(standard).upper().startswith("ASME") else "API"
    m = (method or "RT").upper()
    t = _num(thickness_mm, 8.18)
    if t <= 0:
        t = 8.18

    is_asme = (std == "ASME")
    length_mm = _num(length_mm, 0.0)
    depth_mm = _num(depth_mm, 0.0)

    # Çatlak / füzyon noksanlığı / yüzey kırığı: genel olarak red
    if dt in ("crack", "incomplete_fusion", "surface_break"):
        return {
            "defect_type": defect_type, "method": m, "status": "FAIL",
            "limit_mm": 0.0, "measured_mm": max(length_mm, depth_mm),
            "rule": ("ASME VIII Div.1 App.12" if is_asme else "API 1104 §9.3/§9.6 / §9.7"),
            "note": f"'{defect_type}' kabul edilemez (red). Onarım/tamir gerekir."
        }

    if dt == "burn_through":
        # API 1104 §9.3.7.2: tek delinme > 1/4 in. (6.4 mm) ise kusur; ASME'de kabul edilmez.
        if is_asme:
            return {
                "defect_type": defect_type, "method": m, "status": "FAIL",
                "limit_mm": 0.0, "measured_mm": max(length_mm, depth_mm),
                "rule": "ASME VIII Div.1 UW-51 / App.12",
                "note": "Delinme (burn-through) ASME kabul kriterinde reddedilir.",
            }
        limit = 6.4
        measured = max(length_mm, depth_mm)
        status = "PASS" if measured <= limit else "FAIL"
        return {
            "defect_type": defect_type, "method": m, "status": status,
            "limit_mm": limit, "measured_mm": measured,
            "rule": "API 1104 §9.3.7.2 (RT)",
            "note": f"Delinme boyutu ({measured} mm) izin verilen {limit} mm {'içindedir' if status=='PASS' else 'sınırını AŞMIŞTIR'}.",
        }

    if dt in ("incomplete_penetration", "ip"):
        if is_asme:
            # ASME Section VIII Div.1 UW-51 / App.12: yetersiz nüfuziyet reddedilir.
            return {
                "defect_type": defect_type, "method": m, "status": "FAIL",
                "limit_mm": 0.0, "measured_mm": max(length_mm, depth_mm),
                "rule": "ASME VIII Div.1 UW-51 / App.12 (IP red)",
                "note": "ASME kabul kriterinde yetersiz nüfuziyet (IP) kabul edilemez.",
            }
        # IP boy <= t (basitleştirilmiş), üst sınır 25 mm
        limit = min(t, API1104_LIMITS["ip_max_cap_mm"])
        status = "PASS" if length_mm <= limit else "FAIL"
        return {
            "defect_type": defect_type, "method": m, "status": status,
            "limit_mm": round(limit, 2), "measured_mm": length_mm,
            "rule": "API 1104 §9.6 (UT)/§9.3 (RT)",
            "note": (f"Yetersiz nüfuziyet boyu ({length_mm} mm) izin verilen {round(limit,2)} mm "
                     f"{'içindedir' if status=='PASS' else 'sınırını AŞMIŞTIR'}.")
        }

    if dt in ("porosity", "gas_pocket", "gözenek"):
        # API 1104 §9.3.9.2: tek gözenek 1/8 in VEYA et kalınlığının %25'ini aşamaz (küçük olan).
        # ASME: UW-51 / App.12 — muhafazakar olarak aynı sınır uygulanır (manuel teyit önerilir).
        limit = min(API1104_LIMITS["porosity_max_mm"], 0.25 * t)
        measured = max(length_mm, depth_mm)
        status = "PASS" if measured <= limit else "FAIL"
        return {
            "defect_type": defect_type, "method": m, "status": status,
            "limit_mm": round(limit, 2), "measured_mm": measured,
            "rule": "API 1104 §9.3.9.2 (RT) / §9.6 (UT)" if not is_asme else "ASME VIII UW-51 / App.12",
            "note": f"Gaz gözeneği ({measured} mm) izin verilen {round(limit,2)} mm {'içindedir' if status=='PASS' else 'sınırını AŞMIŞTIR'}."
        }

    if dt in ("slag", "slag_inclusion", "cüruf"):
        limit_l = API1104_LIMITS["slag_single_max_mm"]
        limit_d = API1104_LIMITS["slag_depth_max_mm"]
        status = "PASS" if (length_mm <= limit_l and depth_mm <= limit_d) else "FAIL"
        return {
            "defect_type": defect_type, "method": m, "status": status,
            "limit_mm": limit_l, "measured_mm": max(length_mm, depth_mm),
            "rule": "API 1104 §9.3 / §9.6 (cüruf kalıntısı)" if not is_asme else "ASME VIII App.12",
            "note": (f"Cüruf kalıntısı boy {length_mm} mm / derinlik {depth_mm} mm; "
                     f"sınırlar boy {limit_l} mm, derinlik {limit_d} mm — {'uygun' if status=='PASS' else 'RED'}.")
        }

    if dt == "undercut":
        # API 1104 §9.7: 0.8 mm VEYA %12.5t — HANGİSİ KÜÇÜKSE (max() yerine min()).
        limit = min(API1104_LIMITS["undercut_max_depth_mm"], 0.125 * t)
        measured = depth_mm if depth_mm is not None else length_mm
        status = "PASS" if measured <= limit else "FAIL"
        return {
            "defect_type": defect_type, "method": m, "status": status,
            "limit_mm": round(limit, 2), "measured_mm": measured,
            "rule": "API 1104 §9.7 (undercut)" if not is_asme else "ASME VIII App.12 / UW-35",
            "note": f"Yanma oluğu derinliği ({measured} mm) izin verilen {round(limit,2)} mm {'içindedir' if status=='PASS' else 'sınırını AŞMIŞTIR'}."
        }

    if dt == "internal_concavity":
        limit = API1104_LIMITS["internal_concavity_max_mm"]
        measured = depth_mm if depth_mm is not None else length_mm
        status = "PASS" if measured <= limit else "FAIL"
        return {
            "defect_type": defect_type, "method": m, "status": status,
            "limit_mm": limit, "measured_mm": measured,
            "rule": "API 1104 §9.8 (internal concavity)",
            "note": f"İç konkavlık ({measured} mm) izin verilen {limit} mm {'içindedir' if status=='PASS' else 'sınırını AŞMIŞTIR'}."
        }

    if dt in ("excess_reinforcement",):
        return {
            "defect_type": defect_type, "method": m, "status": "WARNING",
            "limit_mm": None, "measured_mm": length_mm,
            "rule": "API 1104 §9.7 / proje şartnamesi",
            "note": "Aşırı takviye yüksekliği: geometrik süreksizlik; proje şartnamesi ile değerlendirilir."
        }

    # Bilinmeyen kusur tipi
    return {
        "defect_type": defect_type, "method": m, "status": "UNKNOWN",
        "limit_mm": None, "measured_mm": max(length_mm, depth_mm),
        "rule": "N/A",
        "note": f"Tanımsız kusur tipi '{defect_type}'. Geçerli tipler: {', '.join(sorted(set(sum(_METHOD_TYPES.values(), []))))}."
    }


def evaluate_ndt_batch(defects: List[Dict[str, Any]], thickness_mm: float = 8.18,
                       method: str = "RT", standard: str = "API 1104") -> Dict[str, Any]:
    results = []
    fails = 0
    unknowns = 0
    for d in (defects or [])[:5000]:
        if not isinstance(d, dict):
            continue
        r = evaluate_ndt(
            defect_type=str(d.get("defect_type") or d.get("type") or ""),
            length_mm=_num(d.get("length_mm"), 0.0),
            depth_mm=_num(d.get("depth_mm"), 0.0),
            thickness_mm=thickness_mm, method=method, standard=standard,
        )
        if r["status"] == "FAIL":
            fails += 1
        elif r["status"] == "UNKNOWN":
            unknowns += 1
        results.append(r)
    is_compliant = (fails == 0 and unknowns == 0)
    if is_compliant:
        summary = "Kabul edilebilir (tüm kusurlar sınırlar içinde)."
    elif fails:
        summary = f"RED: {fails} adet kusur kabul kriterini aşıyor. Onarım gerekir."
    else:
        summary = f"TAMAMLANMADI: {unknowns} adet tanımsız kusur tipi değerlendirilemedi."
    return {
        "standard": standard, "method": (method or "RT").upper(),
        "thickness_mm": thickness_mm,
        "total": len(results), "fail_count": fails, "unknown_count": unknowns,
        "is_compliant": is_compliant,
        "results": results,
        "summary": summary,
    }
