"""Tüm sarf malzemelerinin akım/gerilim (amper/volt) verileri doğrulama testleri.

Kapsam:
  - Katalog: min <= rec <= max (akım & gerilim), boş aralık yok
  - Çapa göre monotonik artış (akım ve gerilim)
  - Sürece göre makul gerilim bandı
  - build_pass_param: HER sarf × HER marka için geçerli A/V üretir (marka verisi
    yoksa sarf geneli taban değerine düşer)
"""

from backend.database.seed_data import FILLER_METALS
from backend.routes.pwps import build_pass_param

BRANDS = ["AS Kaynak", "Böhler Welding", "ESAB", "Gedik / GeKa", "Lincoln Electric", "Magmaweld"]

VOLT_BAND = {
    "SMAW": (18.0, 36.0),
    "GTAW": (8.0, 22.0),
    "GMAW": (14.0, 40.0),
    "FCAW": (14.0, 36.0),
    "SAW": (24.0, 42.0),
}


def _entries(f):
    """(tag, params) listesi: filler-level sizes + tüm marka dia girişleri."""
    out = [("size", s) for s in (f.get("sizes") or [])]
    for b, v in (f.get("detailed_brands") or {}).items():
        for k, p in (v.get("recommended_by_dia") or {}).items():
            out.append((f"{b} Ø{k}", p))
    return out


def test_rec_amps_volts_within_min_max():
    for f in FILLER_METALS:
        for tag, s in _entries(f):
            assert s["min_amps"] <= s["rec_amps"] <= s["max_amps"], f"{f['classification']}/{tag} akım aralığı"
            assert s["min_volts"] <= s["rec_volts"] <= s["max_volts"], f"{f['classification']}/{tag} gerilim aralığı"
            assert s["min_amps"] < s["max_amps"], f"{f['classification']}/{tag} boş akım aralığı"
            assert s["min_volts"] < s["max_volts"], f"{f['classification']}/{tag} boş gerilim aralığı"


def test_amps_volts_monotonic_with_diameter():
    for f in FILLER_METALS:
        sizes = sorted(f.get("sizes") or [], key=lambda s: float(s["diameter_mm"]))
        for i in range(1, len(sizes)):
            prev, cur = sizes[i - 1], sizes[i]
            assert cur["rec_amps"] >= prev["rec_amps"], f"{f['classification']} rec_amps monotonik değil"
            assert cur["max_amps"] >= prev["max_amps"], f"{f['classification']} max_amps monotonik değil"
        for b, v in (f.get("detailed_brands") or {}).items():
            items = sorted((v.get("recommended_by_dia") or {}).items(), key=lambda kv: float(kv[0]))
            for i in range(1, len(items)):
                (_, p0), (_, p1) = items[i - 1], items[i]
                assert p1["rec_amps"] >= p0["rec_amps"], f"{f['classification']}/{b} marka içi rec_amps monotonik değil"


def test_voltage_band_plausible_per_process():
    for f in FILLER_METALS:
        band = VOLT_BAND.get(f.get("process"))
        if not band:
            continue
        for tag, s in _entries(f):
            assert s["min_volts"] >= band[0] and s["max_volts"] <= band[1], (
                f"{f['classification']}/{tag}: gerilim {s['min_volts']}-{s['max_volts']} "
                f"beklenen {band} ({f.get('process')}) dışında"
            )


def test_build_pass_param_valid_amps_volts_for_all_fillers_and_brands():
    for f in FILLER_METALS:
        proc = f.get("process", "SMAW")
        for brand in BRANDS:
            p = build_pass_param(1, "Dolgu", "fill", f["classification"], 12.0, brand, proc)
            assert p.min_amps <= p.amperage <= p.max_amps, (
                f"{f['classification']}/{brand}: amper {p.amperage} [{p.min_amps},{p.max_amps}] dışında"
            )
            assert p.min_volts <= p.voltage <= p.max_volts, (
                f"{f['classification']}/{brand}: gerilim {p.voltage} [{p.min_volts},{p.max_volts}] dışında"
            )
            assert p.min_volts < p.max_volts
            assert p.heat_input_kj_mm > 0
