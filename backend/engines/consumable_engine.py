"""
Consumable & Heat Input Table Engine
====================================
API 1104 (22nd Edition) uyumlu, database'deki tüm tel/elektrotların
amperaj - voltaj - çap - ilerleme hızı zarfından Isı Girdisi (Heat Input)
aralığını üretir.

Temel ilkeler:
- Isı Girdisi (Heat Input), API 1104 Table 1 (5.4.2.8) uyarınca bir
  ESSENTIAL VARIABLE'dır; kalifikasyon değerinden ±%20'yi aşan değişim
  yeniden kalifikasyon gerektirir.
- Isı Girdisi = Gross Arc Energy: E = (60 · V · A) / (1000 · S)   [kJ/mm]
  (API 1104 22. Baskı §5.3.2.6 Denklem 1 / ASME IX QW-409.1)
- Zarf (envelope) yaklaşımı: en düşük enerji = min V · min A · max hız,
  en yüksek enerji = max V · max A · min hız.
"""

from typing import Dict, Any, List, Optional
from backend.engines.heat_input import calculate_arc_energy, PROCESS_EFFICIENCY
from backend.database.seed_data import FILLER_METALS

# API 1104 Table 1 / §5.4.2.8: Isı girdisi essential variable toleransı
API1104_HEAT_INPUT_ESSENTIAL_PCT = 20.0

# İşlem bazlı makul voltaj bantları (mantıklı aralık denetimi için)
PROCESS_VOLT_BAND = {
    "SMAW": (18.0, 36.0),
    "GTAW": (8.0, 22.0),
    "GMAW": (14.0, 38.0),
    "FCAW": (16.0, 36.0),
    "SAW": (22.0, 42.0),
}


def _hi(volts: float, amps: float, speed_mm_min: float) -> float:
    """Gross arc energy (kJ/mm). Hız <= 0 ise güvenli 0 döner."""
    if not speed_mm_min or speed_mm_min <= 0:
        return 0.0
    return round((60.0 * volts * amps) / (1000.0 * speed_mm_min), 3)


def compute_heat_input_envelope(
    process: str,
    min_volts: float,
    max_volts: float,
    rec_volts: float,
    min_amps: float,
    max_amps: float,
    rec_amps: float,
    min_speed: float,
    max_speed: float,
    rec_speed: float,
) -> Dict[str, Any]:
    """
    V/A/hız zarfından Isı Girdisi aralığını üretir.

    - min_heat_input: min V · min A · max hız (en soğuk paso)
    - max_heat_input: max V · max A · min hız (en sıcak paso)
    - nominal_heat_input: rec V · rec A · rec hız (PQR'a kaydedilen değer)
    """
    hi_min = _hi(min_volts, min_amps, max_speed)
    hi_max = _hi(max_volts, max_amps, min_speed)
    hi_nom = _hi(rec_volts, rec_amps, rec_speed)

    # Nominal her zaman zarfın içinde kalmalı (yuvarlama güvencesi)
    lo, hi = min(hi_min, hi_nom), max(hi_max, hi_nom)
    k = PROCESS_EFFICIENCY.get((process or "SMAW").upper(), 0.80)
    return {
        "process": process,
        "nominal_heat_input_kj_mm": round(hi_nom, 2),
        "min_heat_input_kj_mm": round(lo, 2),
        "max_heat_input_kj_mm": round(hi, 2),
        "heat_input_range": f"{round(lo, 2):.2f} - {round(hi, 2):.2f} kJ/mm",
        "net_nominal_heat_input_kj_mm": round(k * hi_nom, 3),
        "thermal_efficiency_k": k,
        "essential_variable": True,
        "essential_variable_pct": API1104_HEAT_INPUT_ESSENTIAL_PCT,
        "essential_variable_min_kj_mm": round(hi_nom * (1 - API1104_HEAT_INPUT_ESSENTIAL_PCT / 100.0), 2),
        "essential_variable_max_kj_mm": round(hi_nom * (1 + API1104_HEAT_INPUT_ESSENTIAL_PCT / 100.0), 2),
    }


def _rows_for_filler(filler: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Tek bir filler için (çap bazlı) ısı girdisi tablo satırları."""
    rows: List[Dict[str, Any]] = []
    process = filler.get("process", "SMAW")
    cls = filler.get("classification")
    sizes = filler.get("sizes") or []
    for s in sizes:
        dia = float(s.get("diameter_mm"))
        min_v, max_v, rec_v = float(s["min_volts"]), float(s["max_volts"]), float(s["rec_volts"])
        min_a, max_a, rec_a = float(s["min_amps"]), float(s["max_amps"]), float(s["rec_amps"])
        rec_s = float(s["rec_speed"])
        env = compute_heat_input_envelope(
            process, min_v, max_v, rec_v, min_a, max_a, rec_a,
            rec_s * 0.90, rec_s * 1.10, rec_s
        )
        rows.append({
            "classification": cls,
            "aws_spec": filler.get("aws_spec"),
            "process": process,
            "polarity": filler.get("polarity", "DCEP"),
            "api_group": filler.get("api_group"),
            "f_no": filler.get("f_no"),
            "is_low_hydrogen": filler.get("is_low_hydrogen", True),
            "diameter_mm": dia,
            "diameter_in": s.get("diameter_in"),
            "amperage_min": min_a,
            "amperage_rec": rec_a,
            "amperage_max": max_a,
            "amperage_range": f"{int(min_a)} - {int(max_a)} A",
            "voltage_min": min_v,
            "voltage_rec": rec_v,
            "voltage_max": max_v,
            "voltage_range": f"{min_v:g} - {max_v:g} V",
            "travel_speed_min_mm_min": round(rec_s * 0.90, 1),
            "travel_speed_rec_mm_min": rec_s,
            "travel_speed_max_mm_min": round(rec_s * 1.10, 1),
            **env,
        })
    return rows


def build_api1104_heat_input_table() -> Dict[str, Any]:
    """
    API 1104 uyumlu ısı girdisi tablosu: database'deki tüm elektrot/teller için
    amperaj, voltaj, çap ve ısı girdisi aralığı (essential variable) bilgisi.
    """
    rows: List[Dict[str, Any]] = []
    for f in FILLER_METALS:
        rows.extend(_rows_for_filler(f))
    return {
        "standard": "API 1104 (22nd Edition)",
        "reference": "Table 1 / §5.4.2.8 (essential variables) & §5.3.2.6 Denklem 1",
        "heat_input_formula": "E (kJ/mm) = (60 · V · A) / (1000 · S)",
        "essential_variable": {
            "name": "Heat Input (Isı Girdisi)",
            "is_essential": True,
            "tolerance_pct": API1104_HEAT_INPUT_ESSENTIAL_PCT,
            "rule": "Kalifikasyonda kaydedilen ısı girdisinden ±%20'yi aşan değişim yeniden kalifikasyon gerektirir (API 1104 §5.4.2.8.c).",
        },
        "row_count": len(rows),
        "rows": rows,
    }


def validate_filler_database() -> List[Dict[str, Any]]:
    """
    Database'deki tüm tel/elektrotların amperaj, voltaj ve çap bilgilerini denetler.
    Boş liste => veri tutarlı.
    """
    issues: List[Dict[str, Any]] = []
    required = ("min_amps", "max_amps", "rec_amps", "min_volts", "max_volts", "rec_volts", "rec_speed")

    for f in FILLER_METALS:
        cls = f.get("classification")
        proc_str = str(f.get("process") or "")
        band = PROCESS_VOLT_BAND.get(proc_str, (10.0, 42.0))
        sizes = f.get("sizes")
        if isinstance(sizes, list):
            for s in sizes:
                if not isinstance(s, dict):
                    continue
                dia = s.get("diameter_mm")
                for key in required:
                    if key not in s:
                        issues.append({"classification": cls, "diameter_mm": dia, "issue": f"eksik alan: {key}"})
                if all(k in s for k in required):
                    if not (s["min_amps"] <= s["rec_amps"] <= s["max_amps"]):
                        issues.append({"classification": cls, "diameter_mm": dia, "issue": "amperaj sırası bozuk"})
                    if not (s["min_volts"] <= s["rec_volts"] <= s["max_volts"]):
                        issues.append({"classification": cls, "diameter_mm": dia, "issue": "voltaj sırası bozuk"})
                    if not (band[0] <= s["min_volts"] and s["max_volts"] <= band[1]):
                        issues.append({"classification": cls, "diameter_mm": dia,
                                       "issue": f"voltaj bant dışı ({s['min_volts']}-{s['max_volts']} V, {proc_str} bandı {band})"})
                    if s["rec_speed"] <= 0:
                        issues.append({"classification": cls, "diameter_mm": dia, "issue": "ilerleme hızı <= 0"})

        detailed_brands = f.get("detailed_brands")
        if isinstance(detailed_brands, dict):
            for brand, d in detailed_brands.items():
                if not isinstance(d, dict):
                    continue
                rec_map = d.get("recommended_by_dia") or {}
                if not isinstance(rec_map, dict):
                    continue
                for dia, p in rec_map.items():
                    if not isinstance(p, dict):
                        continue
                    if all(k in p for k in required):
                        if not (p["min_amps"] <= p["rec_amps"] <= p["max_amps"]):
                            issues.append({"classification": cls, "brand": brand, "diameter_mm": dia, "issue": "amperaj sırası bozuk"})
                        if not (p["min_volts"] <= p["rec_volts"] <= p["max_volts"]):
                            issues.append({"classification": cls, "brand": brand, "diameter_mm": dia, "issue": "voltaj sırası bozuk"})
                    if not (band[0] <= p["min_volts"] and p["max_volts"] <= band[1]):
                        issues.append({"classification": cls, "brand": brand, "diameter_mm": dia,
                                       "issue": f"voltaj bant dışı ({p['min_volts']}-{p['max_volts']} V, {proc_str})"})
    return issues
