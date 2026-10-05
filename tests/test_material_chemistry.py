"""Kimyasal kompozisyon veri seti testleri.

- Tüm katalog malzemeleri (API 5L + ASME) tam kimya sözlüğüne sahip olmalı.
- Tablodaki CE_IIW / Pcm değerleri kimya türevleriyle tutarlı olmalı (stainless hariç).
- resolve_chemistry: standart varsayılan ↔ MTC override davranışı.
- /api/materials/catalog kimya alanlarını yayınlar.
"""

from fastapi.testclient import TestClient
from backend.main import app
from backend.database.seed_data import API5L_MATERIALS, ASME_MATERIALS
from backend.engines.thermal_engine import (
    CHEMISTRY_KEYS,
    GENERIC_CHEMISTRY,
    MATERIAL_METALLURGY,
    calculate_ce_iiw,
    calculate_pcm,
    get_material_chemistry,
    get_material_metallurgy,
    resolve_chemistry,
)

client = TestClient(app)


def _catalog_material_names():
    return [m["grade"] for m in API5L_MATERIALS] + [m["spec"] for m in ASME_MATERIALS]


def test_all_catalog_materials_have_complete_chemistry():
    for name in _catalog_material_names():
        chem = get_material_chemistry(name)
        assert set(chem.keys()) == set(CHEMISTRY_KEYS), f"{name}: eksik kimya alanı"
        for key, val in chem.items():
            assert isinstance(val, float) and 0.0 <= val <= 100.0, f"{name}.{key}={val}"


def test_chemistry_derived_ce_pcm_matches_table():
    """Kimya türevi CE_IIW/Pcm, tablodaki değerleri ±0.005 içinde üretmeli."""
    for name, meta in MATERIAL_METALLURGY.items():
        if meta.get("is_stainless"):
            continue
        c = meta["chemistry"]
        ce = calculate_ce_iiw(c["C"], c["Mn"], c["Cr"], c["Mo"], c["V"], c["Ni"], c["Cu"])
        pcm = calculate_pcm(c["C"], c["Si"], c["Mn"], c["Cu"], c["Cr"], c["Ni"], c["Mo"], c["V"], c["B"])
        assert abs(ce - meta["ce_iiw"]) <= 0.005, f"{name}: CE {ce} != {meta['ce_iiw']}"
        assert abs(pcm - meta["pcm"]) <= 0.005, f"{name}: Pcm {pcm} != {meta['pcm']}"


def test_stainless_ce_not_applicable():
    meta = get_material_metallurgy("SA-312 TP316L")
    assert meta["is_stainless"] is True
    assert meta["ce_iiw"] == 0.0 and meta["pcm"] == 0.0
    # Kimya bilgi amaçlı yine de mevcut
    chem = get_material_chemistry("SA-312 TP316L")
    assert chem["Cr"] > 15.0 and chem["Ni"] > 10.0


def test_subtype_variants_resolve_to_base_material():
    for variant in ("SA-516 Gr. 70 (Normalized)", "SA-53 Gr. B (Type E/S - Seamless/ERW)", "SA-106 Gr. A"):
        chem = get_material_chemistry(variant)
        assert chem["C"] > 0.0 and chem["Mn"] > 0.0


def test_longest_key_wins_tp316l_not_tp316():
    """CR-ITEM-2.9: 'SA-312 TP316L', 'SA-312 TP316' kaydıyla eşleşmemeli."""
    chem_l = get_material_chemistry("SA-312 TP316L")
    chem = get_material_chemistry("SA-312 TP316")
    assert chem_l["C"] == 0.03
    assert chem["C"] == 0.08
    assert chem_l["Ni"] == 12.0 and chem["Ni"] == 11.0


def test_resolve_chemistry_default_and_mtc_override():
    chem, source, note = resolve_chemistry("X52")
    assert source == "default"
    assert chem["C"] == 0.145 and chem["Mn"] == 1.40

    chem2, source2, note2 = resolve_chemistry("X52", {"C": 0.20, "mn": 1.60, "badkey": 5.0, "Cr": 999.0})
    assert source2 == "mtc"
    assert chem2["C"] == 0.20 and chem2["Mn"] == 1.60
    assert chem2["Cr"] == 0.03          # geçersiz değer (999) yok sayıldı
    assert "badkey" not in chem2
    assert "MTC" in note2 or "Kullanıcı" in note2


def test_unknown_material_uses_generic_default():
    chem = get_material_chemistry("Bilinmeyen Çelik XYZ")
    assert chem == {k: float(GENERIC_CHEMISTRY[k]) for k in CHEMISTRY_KEYS}


def test_catalog_endpoint_exposes_chemistry():
    res = client.get("/api/materials/catalog")
    assert res.status_code == 200
    data = res.json()

    x52 = next(m for m in data["api5l"] if m["grade"] == "X52")
    assert x52["chemistry"]["C"] == 0.145
    assert x52["ce_iiw"] == 0.392
    assert x52["pcm"] == 0.227
    assert "chemistry_source" in x52

    sa516 = next(m for m in data["asme"] if m["spec"] == "SA-516 Gr. 70")
    assert sa516["chemistry"]["Mn"] == 1.10
    assert sa516["ce_iiw"] == 0.437
