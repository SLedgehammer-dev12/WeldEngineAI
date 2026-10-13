"""
PQR Specimen Fit Check Engine - Geometrical feasibility and spatial clearance analysis on pipe/plate coupon.
"""

import math
from typing import Dict, Any, List

KERF_MM = 4.0
MIN_GAP_MM = 5.0


def compute_fit_check(layout_coordinates: Any, pipe_od_mm: float, product_form: str = "pipe") -> Dict[str, Any]:
    """Numunelerin alınma yerine sığıp sığmadığı geometrik ön kontrolü.

    Boru: çevre uzunluğu C=pi*OD ile numune genişlikleri toplamı
    (genişlik + kesme payı + min aralık) karşılaştırılır. En küçük açısal
    aralık da çakışma rozeti için raporlanır. Plaka: kupon boyu varsayımı
    (600 mm) ile numune boyları toplamı kontrol edilir. Standart adedi
    değiştirmez, sadece kesim fizibilite uyarısı üretir.
    """
    try:
        coords = list(layout_coordinates or [])
        if not coords:
            return {"status": "UNKNOWN", "message": "Yerleşim koordinatı yok."}
        if (product_form or "pipe") == "plate":
            need = sum(
                float((c.get("dimensions") or {}).get("width_mm") or (c.get("dimensions") or {}).get("reduced_width_mm") or 25.4) + KERF_MM 
                for c in coords if "discard" not in str(c.get("shape_type", "")).lower()
            )
            avail = 600.0
            ok = need <= avail
            return {
                "status": "PASS" if ok else "FAIL",
                "available_mm": round(avail, 1),
                "required_mm": round(need, 1),
                "message": "Plaka kupon boyu yeterli." if ok else f"Plaka kupon boyu yetersiz: gerekli ~{need:.0f} mm > mevcut ~{avail:.0f} mm.",
            }
        od = float(pipe_od_mm or 0)
        if od <= 0:
            return {"status": "UNKNOWN", "message": "OD bilinmiyor."}
        circ = math.pi * od
        widths = []
        for c in coords:
            d = c.get("dimensions") or {}
            w = float(d.get("width_mm") or d.get("reduced_width_mm") or 25.4)
            widths.append(w)
        need = sum(w + KERF_MM + MIN_GAP_MM for w in widths)
        angs = sorted([float(c.get("angle_deg", 0) or 0) % 360 for c in coords])
        min_gap_deg = 360.0
        for i in range(len(angs)):
            gap = (angs[(i + 1) % len(angs)] - angs[i]) % 360
            if gap < 1e-9:
                gap = 0.0
            min_gap_deg = min(min_gap_deg, gap)
        min_arc = circ * min_gap_deg / 360.0 if angs else circ
        max_w = max(widths) if widths else 0
        ok = need <= circ and min_arc >= (max_w + KERF_MM)
        if ok:
            return {
                "status": "PASS",
                "available_mm": round(circ, 1),
                "required_mm": round(need, 1),
                "min_arc_mm": round(min_arc, 1),
                "message": f"Çevre yeterli (C={circ:.0f} mm, gerekli ~{need:.0f} mm).",
            }
        detail = f"C={circ:.0f} mm, gerekli ~{need:.0f} mm; en dar yay {min_arc:.0f} mm."
        if od < 60.3:
            detail += " OD < 60.3 mm ise 2 adet deneme kaynağı gerekir (Table 3)."
        return {
            "status": "FAIL",
            "available_mm": round(circ, 1),
            "required_mm": round(need, 1),
            "min_arc_mm": round(min_arc, 1),
            "message": f"Kadran çakışma riski: {detail}",
        }
    except (ValueError, TypeError) as e:
        return {"status": "UNKNOWN", "message": f"Hesaplanamadı: {e}"}
