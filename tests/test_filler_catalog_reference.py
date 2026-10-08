"""Sarf (elektrot) akım aralıklarının üretici kataloglarına göre referans doğrulaması.

Kaynaklar (üretici ürün veri sayfaları):
- Lincoln Fleetweld 5P+ (E6010):
  https://www.lincolnelectric.com/en/Products/fleetweld5pplus_smaw
- ESAB Pipeweld 6010 Plus (E6010):
  https://esab.com/us/nam_en/products-solutions/product/filler-metals/mild-steel/stick-electrodes-smaw/pipeweld-6010-plus/
- Lincoln Excalibur 7018 MR (E7018):
  https://www.lincolnelectric.com/en/products/excalibur7018mr_smaw
- ESAB OK 48.00 (E7018):
  https://www.elmdale.co.uk/files/ESAB_OK_4800_PDS.pdf
- Böhler FOX EV 50 (E7018-1 / E 42 5 B):
  https://www.spawelding.com/wp-content/uploads/2024/04/Datasheet-BOHLER-FOX-EV-50.pdf
- Lincoln Shield-Arc 85 (E7010-P1):
  https://www.lincolnelectric.com/en-GB/Products/shieldarc85_smaw
- ESAB OK AristoRod 12.50 (ER70S-6):
  https://esab.com/lv/eur_en/products-solutions/product/filler-metals/mild-steel/mig-wires-tig-rods-gmaw-gtaw/ok-aristorod-12-50/
- Lincoln Outershield 71M (E71T-1M):
  https://www.lincolnelectric.com/en/Products/outershield71m_fcawg
- Lincoln Pipeliner Arc 80 (E8010-P1):
  https://www.lincolnelectric.com/en/Products/pipelinerarc80_smaw
- Lincoln Excalibur 7018-1 MR (E7018-1):
  https://www.lincolnelectric.com/en/products/excalibur70181mr_smaw
- Lincoln Innershield NR-207 (E71T-8):
  https://www.lincolnelectric.com/en/Products/innershieldnr207_fcaws
- ESAB OK 61.30 (E308L-16/17) and OK 63.30 (E316L-16/17):
  https://www.cigweld.com.au/wp-content/uploads/ESAB-OK-63.30-PDS-V1-2024.pdf
- ESAB OK NiCrMo-3 (ENiCrMo-3):
  https://expressweldcare.co.uk/wp-content/uploads/2025/10/ESAB-OK-NiCrMo-3-Nickel-Electrodes-Datasheet.pdf
- Lincoln Excalibur 8018-B2 MR (E8018-B2):
  https://www.lincolnelectric.com/en/Products/excalibur8018b2mr_smaw
- Böhler FOX CM 2 Kb (E9018-B3) / FOX CM 1 Kb (E8018-B2):
  https://arosaf.ro/wp-content/uploads/2024/03/10-BOHLER-FOX-CM-2-Kb.pdf
- Lincoln ER80S-B2 (Cr-Mo TIG):
  https://ch-delivery.lincolnelectric.com/api/public/content/56ea21b7b5524623a2e7bb3dda089391?v=6a36bcec

Not: Katalog çap anahtarları metrik nomimal (2.5/5.0) kullanır; üretici verilerindeki
en yakın çapa eşlenir (örn. 3/16" -> 4.8 mm == 5.0 mm anahtarı). Tolerans ±5 A.
"""

from backend.database.seed_data import FILLER_METALS

TOL = 5.0

# (classification, brand) -> {diameter_mm: (min_amps, max_amps)}
REFERENCE_AMPS = {
    ("E6010", "Lincoln Electric"): {2.4: (50, 85), 3.2: (75, 135), 4.0: (100, 175), 5.0: (140, 225)},
    ("E6010", "ESAB"): {2.4: (60, 80), 3.2: (75, 130), 4.0: (100, 190), 5.0: (160, 240)},
    ("E7010-P1", "Lincoln Electric"): {3.2: (75, 130), 4.0: (90, 175), 4.8: (140, 225)},
    ("E7018", "Lincoln Electric"): {2.5: (70, 110), 3.2: (90, 160), 4.0: (130, 210), 5.0: (180, 300)},
    ("E7018", "ESAB"): {2.5: (70, 110), 3.2: (90, 140), 4.0: (120, 190), 5.0: (190, 260)},
    ("E7018", "Böhler Welding"): {2.5: (80, 110), 3.2: (100, 140), 4.0: (130, 180), 5.0: (180, 230)},
    ("ER70S-6", "ESAB"): {0.8: (60, 200), 0.9: (70, 250), 1.0: (80, 300), 1.2: (120, 380)},
    ("E71T-1M", "Lincoln Electric"): {1.2: (140, 260), 1.6: (205, 445)},
    ("E8010-P1", "Lincoln Electric"): {4.0: (100, 165), 4.8: (125, 205)},
    ("E7018-1", "Lincoln Electric"): {2.5: (70, 110), 3.2: (90, 160), 4.0: (130, 210)},
    ("E71T-8", "Lincoln Electric"): {1.6: (190, 295), 2.0: (205, 300)},
    ("E308L-16", "ESAB"): {2.5: (50, 90), 3.2: (70, 130), 4.0: (90, 180)},
    ("E316L-16", "ESAB"): {2.5: (45, 90), 3.2: (60, 125), 4.0: (70, 190)},
    ("ENiCrMo-3", "ESAB"): {3.2: (65, 100)},
    ("E8018-B2", "Lincoln Electric"): {3.2: (85, 160)},
    ("ER80S-B2", "Lincoln Electric"): {2.4: (100, 160), 3.2: (125, 200)},
}


def _filler(cls):
    return next(f for f in FILLER_METALS if f["classification"] == cls)


def _nearest_entry(recommended, dia):
    best, best_diff = None, 1e9
    for k, v in recommended.items():
        diff = abs(float(k) - float(dia))
        if diff < best_diff:
            best, best_diff = v, diff
    return best if best_diff <= 0.3 else None


def test_reference_amp_ranges_match_catalog():
    checked = 0
    for (cls, brand), dia_map in REFERENCE_AMPS.items():
        entry = (_filler(cls).get("detailed_brands") or {}).get(brand)
        assert entry, f"{cls}/{brand}: detailed_brands kaydı yok"
        rec = entry.get("recommended_by_dia") or {}
        for dia, (ref_min, ref_max) in dia_map.items():
            got = _nearest_entry(rec, dia)
            assert got is not None, f"{cls}/{brand}: Ø{dia} yakınında kayıt yok ({list(rec)})"
            assert abs(got["min_amps"] - ref_min) <= TOL, (
                f"{cls}/{brand} Ø{dia}: min_amps {got['min_amps']} != katalog {ref_min} (±{TOL})"
            )
            assert abs(got["max_amps"] - ref_max) <= TOL, (
                f"{cls}/{brand} Ø{dia}: max_amps {got['max_amps']} != katalog {ref_max} (±{TOL})"
            )
            checked += 1
    assert checked >= 16
