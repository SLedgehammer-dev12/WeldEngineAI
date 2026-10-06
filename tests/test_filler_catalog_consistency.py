"""Sarf (elektrot) kataloğu çap/kalınlık tutarlılık testleri.

Marka elektrotların çap (diameter) bilgilerinin iç tutarlılığını doğrular:
  - birleşik (inch) ve metrik (mm) çap etiketleri bilinen standart eşleşmelere uymalı
  - aynı sarf içinde yinelenen inch veya mm çap olmamalı
  - detailed_brands çap anahtarları sarfın çap listesiyle örtüşmeli
  - build_pass_param, seçilen markaya göre çap listesini daraltmalı
"""

from backend.database.seed_data import FILLER_METALS
from backend.routes.pwps import build_pass_param

# Kabul edilen (inch etiketi -> izinli mm karşılıkları) eşleşmeleri.
# Metrik nominal (2.5/5.0) ile tam karşılık (2.4/4.8) birlikte kabul edilir.
ALLOWED_PAIRS = {
    '0.030"': {0.8},
    '0.035"': {0.9},
    '0.040"': {1.0},
    '0.045"': {1.2},
    '0.197"': {5.0},
    '1/16"': {1.6},
    '5/64"': {2.0},
    '3/32"': {2.4, 2.5},
    '1/8"': {3.2},
    '5/32"': {4.0},
    '3/16"': {4.8, 5.0},
    '15/64"': {6.0},
}


def test_all_fillers_have_sizes_with_required_keys():
    assert FILLER_METALS
    for f in FILLER_METALS:
        sizes = f.get("sizes")
        assert sizes, f"{f.get('classification')} çap listesi boş"
        for s in sizes:
            for key in ("diameter_in", "diameter_mm", "min_amps", "max_amps"):
                assert key in s, f"{f.get('classification')} size eksik alan: {key}"
            assert float(s["diameter_mm"]) > 0
            assert float(s["min_amps"]) < float(s["max_amps"])


def test_no_duplicate_diameters_within_filler():
    for f in FILLER_METALS:
        seen_in, seen_mm = {}, {}
        for s in f["sizes"]:
            inch, mm = s["diameter_in"], float(s["diameter_mm"])
            assert inch not in seen_in or seen_in[inch] == mm, (
                f"{f['classification']}: yinelenen inch etiketi {inch}"
            )
            assert mm not in seen_mm or seen_mm[mm] == inch, (
                f"{f['classification']}: yinelenen mm çap {mm}"
            )
            seen_in[inch] = mm
            seen_mm[mm] = inch


def test_inch_mm_pairs_are_recognized():
    for f in FILLER_METALS:
        for s in f["sizes"]:
            inch, mm = s["diameter_in"], float(s["diameter_mm"])
            assert inch in ALLOWED_PAIRS, f"{f['classification']}: bilinmeyen inch {inch}"
            assert mm in ALLOWED_PAIRS[inch], (
                f"{f['classification']}: {inch} -> {mm} mm izinli değil {ALLOWED_PAIRS[inch]}"
            )


def test_detailed_brand_diameters_exist_in_sizes():
    for f in FILLER_METALS:
        sizes = [float(s["diameter_mm"]) for s in f["sizes"]]
        for brand, entry in (f.get("detailed_brands") or {}).items():
            for k in (entry.get("recommended_by_dia") or {}).keys():
                assert any(abs(float(k) - d) < 0.05 for d in sizes), (
                    f"{f['classification']}/{brand}: {k} çapı sizes listesinde yok {sizes}"
                )


def test_build_pass_param_diameters_are_brand_aware():
    # Lincoln E7018-1 yalnız 2.5/3.2/4.0 sunar (detailed_brands).
    p = build_pass_param(1, "Dolgu", "fill", "E7018-1", 20.0, "Lincoln Electric", "SMAW")
    assert p.available_diameters == [2.5, 3.2, 4.0]

    # AS Kaynak E7018-1 5.0 dahil sunar.
    p2 = build_pass_param(1, "Dolgu", "fill", "E7018-1", 20.0, "AS Kaynak", "SMAW")
    assert p2.available_diameters == [2.5, 3.2, 4.0, 5.0]


def test_build_pass_param_snaps_to_brand_diameter():
    # Lincoln E7018-1 için varsayılan 4.0 mm; markada 4.0 var -> korunur.
    p = build_pass_param(1, "Dolgu", "fill", "E7018-1", 8.0, "Lincoln Electric", "SMAW")
    assert any(abs(d - p.diameter_mm) < 0.05 for d in p.available_diameters)


def test_brand_data_available_flag_true_for_detailed_brand():
    # AS Kaynak E71T-1 için marka-özel veri var.
    p = build_pass_param(1, "Dolgu", "fill", "E71T-1", 8.0, "AS Kaynak", "FCAW")
    assert p.brand_data_available is True


def test_brand_data_available_flag_false_for_missing_brand():
    # Böhler E71T-1 için marka-özel veri yok -> sarf geneli.
    p = build_pass_param(1, "Dolgu", "fill", "E71T-1", 8.0, "Böhler Welding", "FCAW")
    assert p.brand_data_available is False
