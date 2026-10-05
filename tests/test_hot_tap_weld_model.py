"""
3 kaynaklı / 4 kaynaklı hot-tap model testleri:
- Görünüme duyarlı PQR tahmini (active_seam + seam_breakdown)
- Branch groove ve sleeve-branch fillet paso dizilimleri
- Geçersiz görünüm kombinasyonlarının fillet'e düşmesi
"""

from fastapi.testclient import TestClient
from backend.main import app
from backend.engines.api1104_engine import get_api1104_test_specimens

client = TestClient(app)

BASE = {
    "standard": "API 1104",
    "manufacturing_type": "hot_tap",
    "fitting_thickness_mm": 10.0,
    "wall_thickness_mm": 7.11,
    "pipe_od_mm": 323.9,
    "category": "Annex B",
    "application_method": "manual",
    "welding_process": "SMAW",
    "base_metal_1": "X52",
    "consumable_strategy": "api_annex_b_standard_low_h2",
}


def _gen(fitting, view):
    p = dict(BASE)
    p.update({"hot_tap_fitting": fitting, "hot_tap_view": view})
    return client.post("/api/pwps/generate-passes", json=p)


def test_split_tee_longitudinal_active_seam_is_2_root_bends():
    # Kullanıcının vakası: t<12.7 split-tee boyuna → Root Bend 2, toplam 8
    r = _gen("split_tee", "longitudinal")
    assert r.status_code == 200
    fc = r.json()["pqr_forecast"]
    assert fc["active_seam"] == "longitudinal_seam"
    assert fc["seam_breakdown"]["longitudinal_seam"]["root_bend"] == 2
    assert fc["seam_breakdown"]["longitudinal_seam"]["total"] == 8


def test_split_tee_fillet_active_seam():
    r = _gen("split_tee", "fillet")
    fc = r.json()["pqr_forecast"]
    assert fc["active_seam"] == "fillet_ring"
    assert fc["seam_breakdown"]["fillet_ring"]["root_bend"] == 4
    assert fc["seam_breakdown"]["fillet_ring"]["total"] == 12


def test_branch_groove_pass_names():
    for fit in ["saddle", "reinforcement_pad", "full_encirclement_sleeve"]:
        r = _gen(fit, "branch")
        assert r.status_code == 200
        names = [p["pass_name"] for p in r.json()["passes"]]
        assert any("Branch Groove Root" in n for n in names), fit
        assert any("Branch Groove Cap" in n for n in names), fit
        fc = r.json()["pqr_forecast"]
        assert fc["active_seam"] == "branch"
        assert fc["seam_breakdown"]["branch"]["total"] == 12


def test_branch_groove_throat_based_passes():
    # Kaynak alani kalinligi = bogaz (0.707 * W1), W1 = max(3B/8, 6.35); H girmez
    def gen(B):
        r = client.post("/api/pwps/generate-passes", json={
            "standard": "API 1104", "manufacturing_type": "hot_tap",
            "hot_tap_fitting": "saddle", "hot_tap_view": "branch",
            "welding_process": "SMAW", "wall_thickness_mm": 8.18,
            "fitting_thickness_mm": 9.5, "branch_thickness_mm": B,
            "base_metal_1": "X52", "category": "Annex B",
            "selected_brand": "Lincoln Electric"})
        assert r.status_code == 200
        return r.json()["passes"]
    p95 = gen(9.5)
    assert [p["pass_type"] for p in p95] == ["root", "hot", "cap"]
    assert abs(sum(p["layer_thickness_mm"] for p in p95) - round(0.707 * 6.35, 2)) < 0.15
    p25 = gen(25.0)
    assert [p["pass_type"] for p in p25] == ["root", "hot", "fill", "fill", "cap"]
    assert abs(sum(p["layer_thickness_mm"] for p in p25) - round(0.707 * max(3 * 25.0 / 8, 6.35), 2)) < 0.2


def test_sleeve_branch_fillet_pass_names_and_counts():
    r = _gen("full_encirclement_sleeve", "sb_fillet")
    assert r.status_code == 200
    names = [p["pass_name"] for p in r.json()["passes"]]
    assert any("Sleeve-to-Branch Fillet Root" in n for n in names)
    assert any("Sleeve-to-Branch Fillet Cap" in n for n in names)
    fc = r.json()["pqr_forecast"]
    assert fc["active_seam"] == "sleeve_branch_fillet"
    assert fc["seam_breakdown"]["sleeve_branch_fillet"]["total"] == 12
    assert fc["total_destructive_count"] == 44


def test_invalid_view_combinations_fall_back_to_fillet():
    # split-tee'de branch/sb yok → fillet dizilimi
    r = _gen("split_tee", "branch")
    names = [p["pass_name"] for p in r.json()["passes"]]
    assert any("Fillet Root" in n for n in names)
    assert not any("Branch Groove" in n for n in names)
    # saddle'da sb_fillet yok → fillet dizilimi
    r2 = _gen("saddle", "sb_fillet")
    names2 = [p["pass_name"] for p in r2.json()["passes"]]
    assert any("Fillet Root" in n for n in names2)


def test_pad_saddle_24_branch_and_fillet_breakdown():
    f = get_api1104_test_specimens(323.9, 9.5, is_annex_b=True, hot_tap_fitting="saddle",
                                   hot_tap_view="fillet")
    assert f["active_seam"] == "fillet"
    assert f["seam_breakdown"]["fillet"]["total"] == 12
    assert f["total_destructive_count"] == 24
    assert len(f["specimen_locations"]) == 24


def test_saddle_fillet_w3_is_min_of_m_and_h():
    # Fig I-1.1-2(a): W3 = min(M, H); boğaz = 0.707 × W3 paso tabanıdır
    def gen(th, tf):
        p = dict(BASE)
        p.update({"hot_tap_fitting": "saddle", "hot_tap_view": "fillet",
                  "wall_thickness_mm": th, "fitting_thickness_mm": tf})
        r = client.post("/api/pwps/generate-passes", json=p)
        assert r.status_code == 200
        return r.json()
    d1 = gen(8.18, 9.5)   # M > H → W3 = H = 8.18
    w3 = 8.18
    assert f"W3 = min(M, H) = {w3}" in " ".join(d1["notices"])
    s1 = sum(p["layer_thickness_mm"] for p in d1["passes"])
    assert abs(s1 - round(0.707 * w3, 2)) < 1.6
    d2 = gen(12.7, 9.5)   # M < H → W3 = M = 9.5
    assert "W3 = min(M, H) = 9.5" in " ".join(d2["notices"])
    s2 = sum(p["layer_thickness_mm"] for p in d2["passes"])
    assert abs(s2 - round(0.707 * 9.5, 2)) < 1.6


def test_saddle_taper_rule_b_m_gt_h():
    # Not (b): M > H ise taper uyarısı; M <= H ise yok
    def notices(th, tf):
        p = dict(BASE)
        p.update({"hot_tap_fitting": "saddle", "hot_tap_view": "fillet",
                  "wall_thickness_mm": th, "fitting_thickness_mm": tf})
        r = client.post("/api/pwps/generate-passes", json=p)
        assert r.status_code == 200
        return r.json()["notices"]
    assert any("I-1.1-2 Not (b)" in n for n in notices(8.18, 9.5))
    assert not any("I-1.1-2 Not (b)" in n for n in notices(12.7, 9.5))
    # split-tee I-1.1-4 kuralı etkilenmez
    p = dict(BASE)
    p.update({"hot_tap_fitting": "split_tee", "hot_tap_view": "fillet",
              "wall_thickness_mm": 8.18, "fitting_thickness_mm": 9.5})
    r = client.post("/api/pwps/generate-passes", json=p)
    assert not any("Taper" in n for n in r.json()["notices"])


def test_branch_diameter_accepted_and_passive():
    # branch_diameter_mm kabul edilir, paso dizilimini değiştirmez (yalnızca 3D orantı)
    def gen(extra):
        p = dict(BASE)
        p.update({"hot_tap_fitting": "saddle", "hot_tap_view": "fillet"})
        p.update(extra)
        r = client.post("/api/pwps/generate-passes", json=p)
        assert r.status_code == 200
        return r.json()
    d_ok = gen({"branch_diameter_mm": 114.3, "pipe_od_mm": 219.1})
    d_base = gen({})
    assert [x["pass_type"] for x in d_ok["passes"]] == [x["pass_type"] for x in d_base["passes"]]
    assert not any("branşman OD" in n for n in d_ok["notices"])
    # branşmanOD > headerOD → bildirim notu (sert kural)
    d_bad = gen({"branch_diameter_mm": 323.9, "pipe_od_mm": 219.1})
    assert any("branşman OD" in n for n in d_bad["notices"])


def test_saddle_inner_auto_fill_split():
    # İç boğaz otomatik: fillet ölçeği ara=ceil((T-4.5)/2.2); tek dolgu ~2-2.5mm
    def gen(tf, extra=None):
        p = dict(BASE)
        p.update({"hot_tap_fitting": "saddle", "hot_tap_view": "longitudinal",
                  "wall_thickness_mm": 8.18, "fitting_thickness_mm": tf})
        if extra:
            p.update(extra)
        r = client.post("/api/pwps/generate-passes", json=p)
        assert r.status_code == 200
        return r.json()["passes"]
    p95 = gen(9.5)
    assert [p["pass_type"] for p in p95] == ["root", "fill", "fill", "fill", "cap"]
    fills = [p["layer_thickness_mm"] for p in p95 if p["pass_type"] == "fill"]
    assert max(fills) <= 2.6
    assert abs(sum(p["layer_thickness_mm"] for p in p95) - min(9.5, 9.5)) < 0.3
    # ince cidar: dolgusuz
    p50 = gen(5.0)
    assert [p["pass_type"] for p in p50] == ["root", "cap"]
    # kullanıcı adedi korunur
    p25 = gen(12.7, {"target_pass_count": 4})
    assert [p["pass_type"] for p in p25] == ["root", "fill", "fill", "cap"]


def test_specimen_plan_accepts_view():
    r = client.post("/api/pqr/specimen-plan", json={
        "standard": "API 1104",
        "manufacturing_type": "hot_tap",
        "hot_tap_fitting": "full_encirclement_sleeve",
        "hot_tap_view": "branch",
        "standard_route": "annex_b",
        "category": "Annex B",
        "pipe_od_mm": 323.9,
        "wall_thickness_mm": 9.5,
        "base_metal_1": "X52",
        "product_form": "pipe",
    })
    assert r.status_code == 200
    assert r.json()["active_seam"] == "branch"
