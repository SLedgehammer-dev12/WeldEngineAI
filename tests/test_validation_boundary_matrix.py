"""
Bağımsız Doğrulama & Sınır Matrisi (Validation)
================================================
Amaç: Kod içindeki API1104_REPAIR_TABLE'a GÜVENMEDEN, standart metninden
elle kodlanmış BAĞIMSIZ bir referans oracle ile motoru çapraz doğrulamak
(döngüsel doğrulama riskini kırmak).

Kapsam:
- Bağımsız Table 11 oracle (5 tamir tipi x ince/kalın)
- Kalınlık sınırı (t=12.7 eşiği) hassasiyeti
- Çap Essential Variable (uygulama yöntemi) hassasiyeti
- Kategori (Cat I/II) ve Annex A etkisi
- Non-repair Tablo 3/22 OD/t sınır kademeleri
- Tek faktör sensitivite analizi
"""

import pytest
from backend.engines.api1104_engine import (
    get_api1104_test_specimens,
    get_api1104_qualified_diameter_range,
    get_api1104_qualified_thickness_range,
)

# ---------------------------------------------------------------------------
# BAĞIMSIZ ORACLE — API 1104 Table 11 (standart metninden elle kodlandı;
# motordaki API1104_REPAIR_TABLE import EDİLMEZ)
# ---------------------------------------------------------------------------
ORACLE_T11 = {
    ("full_thickness", "thin"):   {"tensile": 1, "root_bend": 1, "face_bend": 1},
    ("full_thickness", "thick"):  {"tensile": 1, "side_bend": 2},
    ("internal_partial", "thin"):  {"tensile": 1, "face_bend": 1},
    ("internal_partial", "thick"): {"tensile": 1, "side_bend": 1},
    ("external_partial", "thin"):  {"tensile": 1, "face_bend": 1},
    ("external_partial", "thick"): {"tensile": 1, "side_bend": 1},
    ("cover_pass", "thin"):   {"face_bend": 1},
    ("cover_pass", "thick"):  {"side_bend": 1},
    ("back_weld", "thin"):    {"face_bend": 1},
    ("back_weld", "thick"):   {"side_bend": 1},
}

RTS = ["full_thickness", "internal_partial", "external_partial", "cover_pass", "back_weld"]
APPS = ["manual", "semiautomatic", "mechanized", "automatic"]
MECH = {"mechanized", "automatic"}


def _repair(t, rt, app="manual", cat2=False):
    return get_api1104_test_specimens(
        od_mm=323.9, wall_thickness_mm=t, smys_ksi=65.0, application_method=app,
        is_category_2=cat2, is_repair=True, repair_type=rt, standard_route="section_10")


# ===========================================================================
# 1. BAĞIMSIZ ORACLE ÇAPRAZ DOĞRULAMA
# ===========================================================================
@pytest.mark.parametrize("rt", RTS)
@pytest.mark.parametrize("t,tcase", [(8.0, "thin"), (15.0, "thick")])
def test_oracle_table11(rt, t, tcase):
    got = {k: v for k, v in _repair(t, rt)["specimens"].items() if v}
    assert got == ORACLE_T11[(rt, tcase)], f"{rt} t={t}"


# ===========================================================================
# 2. KALINLIK SINIRI HASSASİYETİ (t = 12.7 eşiği)
# ===========================================================================
def test_thickness_boundary_12_7():
    # t = 12.7 -> ince (is_thick = t > 12.7 değil)
    assert {k: v for k, v in _repair(12.7, "full_thickness")["specimens"].items() if v} \
        == ORACLE_T11[("full_thickness", "thin")]
    # t = 12.71 -> kalın
    assert {k: v for k, v in _repair(12.71, "full_thickness")["specimens"].items() if v} \
        == ORACLE_T11[("full_thickness", "thick")]


# ===========================================================================
# 3. ÇAP ESSENTIAL VARIABLE — UYGULAMA YÖNTEMİ HASSASİYETİ
# ===========================================================================
@pytest.mark.parametrize("app", APPS)
def test_diameter_essential_sensitivity(app):
    d = get_api1104_qualified_diameter_range(323.9, app, "section_10")
    assert d["is_essential"] == (app in MECH), app


# ===========================================================================
# 4. KATEGORİ / ANNEX A ETKİSİ
# ===========================================================================
def test_category_2_adds_cvn():
    base = {k: v for k, v in _repair(8.0, "full_thickness")["specimens"].items() if v}
    cat2 = {k: v for k, v in _repair(8.0, "full_thickness", cat2=True)["specimens"].items() if v}
    assert cat2.get("charpy_cvn") == 18
    for k, v in base.items():
        assert cat2[k] == v


def test_annex_a_adds_ctod_and_cvn():
    plan = get_api1104_test_specimens(od_mm=323.9, wall_thickness_mm=12.0, smys_ksi=65.0,
                                      application_method="manual", standard_route="annex_a")
    assert plan["specimens"].get("ctod") == 6
    assert plan["specimens"].get("charpy_cvn") == 6


# ===========================================================================
# 5. NON-REPAIR TABLE 3 / 22 OD-t SINIR KADEMELERİ (bağımsız oracle)
# ===========================================================================
# (od, t, smys, app) -> beklenen core sözlük
ORACLE_STD = [
    ((219.1, 8.18, 65.0, "manual"), {"tensile": 2, "nick_break": 2, "root_bend": 2, "face_bend": 2}),
    ((323.9, 15.88, 65.0, "manual"), {"tensile": 2, "nick_break": 2, "side_bend": 4}),
    ((508.0, 20.0, 70.0, "manual"), {"tensile": 4, "nick_break": 4, "side_bend": 8}),  # t>12.7 -> yan eğme
    ((88.9, 5.5, 65.0, "manual"), {"tensile": 1, "nick_break": 2, "root_bend": 2}),
    ((60.3, 4.0, 65.0, "manual"), {"tensile": 1, "nick_break": 2, "root_bend": 2}),
    ((25.4, 3.2, 42.0, "manual"), {"nick_break": 2, "root_bend": 2}),  # SMYS <= X42 -> çekme yok
]


@pytest.mark.parametrize("args,expected", ORACLE_STD)
def test_oracle_standard_counts(args, expected):
    od, t, smys, app = args
    plan = get_api1104_test_specimens(od_mm=od, wall_thickness_mm=t, smys_ksi=smys,
                                      application_method=app, standard_route="section_5")
    got = {k: v for k, v in plan["specimens"].items() if v and k != "charpy_cvn"}
    assert got == expected, (args, got)


# ===========================================================================
# 6. TEK FAKTÖR SENSİTİVİTE ANALİZİ
# ===========================================================================
def test_sensitivity_single_factor():
    """Sadece bir faktörü değiştirerek hangi çıktının değiştiğini belirle."""
    base = _repair(10.0, "full_thickness", "manual")
    base_counts = {k: v for k, v in base["specimens"].items() if v}

    # (a) repair_type değişimi -> adet değişir
    alt_rt = _repair(10.0, "cover_pass", "manual")
    assert {k: v for k, v in alt_rt["specimens"].items() if v} != base_counts

    # (b) application_method değişimi -> adet AYNI kalır, ama çap essential değişir
    alt_app = _repair(10.0, "full_thickness", "mechanized")
    assert {k: v for k, v in alt_app["specimens"].items() if v} == base_counts
    assert get_api1104_qualified_diameter_range(323.9, "manual", "section_10")["is_essential"] is False
    assert get_api1104_qualified_diameter_range(323.9, "mechanized", "section_10")["is_essential"] is True

    # (c) kalınlık sınırı geçişi -> adet değişir
    assert {k: v for k, v in _repair(15.0, "full_thickness")["specimens"].items() if v} != base_counts

    # (d) kategori -> CVN eklenir
    assert "charpy_cvn" in {k: v for k, v in _repair(10.0, "full_thickness", cat2=True)["specimens"].items() if v}
