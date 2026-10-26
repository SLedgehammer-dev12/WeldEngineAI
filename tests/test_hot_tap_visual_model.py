"""
Hot-tap görsel model yapısal regresyon testleri (JS çalıştırıcısı yokluğunda kaynak tarama):
- 2D: Fig I-1.1-1 oluk geometrisi (pah/N/W1), semer W3 + kavis notu, kaynak seçici
- 3D: sleeve branşman nozulu, fitting-gizleme kuralı, branch/sb torç yörüngeleri
"""

from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "static"
JOINT = (STATIC / "js" / "joint_simulator.js").read_text(encoding="utf-8")
POS3D = (STATIC / "js" / "position_3d.js").read_text(encoding="utf-8")
APPJS = (STATIC / "js" / "app.js").read_text(encoding="utf-8")
INDEX = (STATIC / "index.html").read_text(encoding="utf-8")


def test_2d_branch_groove_follows_fig_I_1_1_1():
    assert "renderHotTapBranchGroove" in JOINT
    # Set-on geometri: surekli header + oturan bransman + aynali flare + eksen + stand-off
    assert "headerThicknessMm" in JOINT
    assert "tGroove" in JOINT
    assert "standoff" in JOINT.lower()
    assert "bevelAngle" in JOINT
    assert "GENERAL NOTES" in JOINT
    assert "1.59 mm" in JOINT and "3.18 mm" in JOINT
    assert "Saddle kullanılıyorsa" in JOINT or "Saddle kullan" in JOINT
    assert "W1 min = 3B/8" in JOINT or "W1min" in JOINT
    assert "Weld #1" in JOINT
    assert "Fig I-1.1-1" in JOINT
    # Yarim kesit: tek yan, tek paso listesi (P1/P2.., L/R aynasi yok)
    assert "Yarim kesit" in JOINT or "yarım kesit" in JOINT
    assert "P${i + 1}$" in JOINT or "P${i + 1} " in JOINT
    # Bransman header ustune oturur (stand-off kalkti); B girdisi durur
    assert "pwps-standoff" not in INDEX
    assert "header ustune oturur" in JOINT or "oturma" in JOINT
    # B kullanici girdisi + gercek H/B orani (capsiz branchB)
    assert "branchB" in JOINT
    assert "branchThicknessMm" in JOINT
    assert "pwps-branch-thickness" in INDEX
    assert "pwps-branch-thickness" in APPJS
    # CAD tarzi: tarama desenleri + ok baslikli kotlar + leader etiketler + CJP + icbukey kapak
    assert "hdrHatch" in JOINT and "brHatch" in JOINT
    assert "CJP" in JOINT and "tam nüfuziyet" in JOINT
    # Tam nufuziyet: bransman alt ucu header ustunde, agiz ile yuzey arasi dolar
    assert "header ust yuzeyinde (oturma)" in JOINT
    assert "ic cidara" in JOINT or "ic-alt kose" in JOINT
    # Onayli topoloji: A ic-alt kose (ix), B dis cidar ustunde (tama B boyu), C topuk
    assert "const P1 = [ix, seatY]" in JOINT
    assert "const Bpt = [ox, seatY - bPx]" in JOINT
    assert "P1[0] + run" not in JOINT
    # Oluk derinligi = tam B: pah ustu dis cidar uzerinde (34px kelepce yok)
    assert "DIS CIDAR uzerinde" in JOINT
    assert "min(34" not in JOINT
    assert "W1=${w1Min" in JOINT
    assert ">Branch<" in JOINT and ">Header<" in JOINT
    assert "min (ağız ref.)" in JOINT or "min pah" in JOINT
    assert "Q " in JOINT  # icbukey kapak yayi


def test_2d_saddle_markings_follow_fig_I_1_1_2():
    assert "Fig I-1.1-2(a)" in JOINT
    assert "Fig I-1.1-2(b)" in JOINT
    assert '"W3"' in JOINT or ">W3<" in JOINT
    assert "W2 min = M/2" in JOINT
    # Semerde her iki kaynak da W3'tür (W1 yalnızca branch groove kökünde);
    # yarım kesitte tek ayak W3 etiketi
    assert "W3 = min(M,H)" in JOINT
    assert ">W3<" in JOINT
    assert "saddleInnerSection" in JOINT and "saddleOuterSection" in JOINT
    assert "taper" in JOINT
    # Tek-parça yuvarlak semer konturu (kanat + yaka birleşik, Q eğrili)
    assert "saddleSideD" in JOINT
    # Paralel kabuk bandı (bombeli alt yüz) + stab-on oturma çizgisi
    assert "oturma (set-on)" in JOINT
    # Kavisli köprü: A süpürme (varsayılan) + B eliptik yay; B cidarına göre dinamik
    assert "ellOut" in JOINT and "ellIn" in JOINT
    assert "arc: !!arc" in JOINT
    assert "branchBmm" in JOINT and "branchThicknessMm" in JOINT
    assert "arc = false" in JOINT
    # Saddle 2D: ayak = gerçek ID (OD−2B) + sağ yarım kesit
    assert "branchOdMm" in JOINT and "idMm" in JOINT and "ReffMm" in JOINT
    assert "cutX" in JOINT and "yarım kesit" in JOINT
    assert "getBranchWallMm" in APPJS
    assert "idScene" in POS3D
    assert "saddleDims3D" in (STATIC / "js" / "pipe_3d.js").read_text(encoding="utf-8")
    # Sabit R daire yayları + 2M ayak alnı + oturtulmuş havalık
    assert "ARC_R" in JOINT and "2 * o.collarT" in JOINT
    assert "weepW" in JOINT and "innerToeX" in JOINT
    assert "clampBranchOd" in APPJS and "branchDiameterMm" in APPJS
    assert "branch-od" in INDEX
    assert "bod / hod, 1.0" in POS3D
    # Pad dış köşe: paso bantları + endFace sınırlı dikey bacak (kopma yok)
    assert "padBands" in JOINT and "legVmm" in JOINT
    # Branşman OD girdisi + 3D orantı + boru boyu kuralı
    assert "pwps-branch-od" in INDEX and "pwps-branch-nps-select" in INDEX
    assert "branchDiameterMm" in APPJS and "getBranchOdMm" in APPJS
    assert "hotTapBranchRatio" in POS3D
    # Eyer eğrisi: kesişim formülü + normal ofset + tüp dikiş + fallback
    assert "branchSaddlePoint" in POS3D and "branchSaddleCurve" in POS3D
    assert "headerSurfaceNormal" in POS3D and "saddleCurveValid" in POS3D
    assert "R * R - z * z" in POS3D
    # Rozet ① yalnızca oluk görünümünde; lejant branch satırı soluklaşır
    assert "isSaddle && isBranchActive" in POS3D
    assert "opacity-40" in APPJS and 'data-seq-view="branch"' in APPJS
    # Yekpare gövde: merge + subdiv + eğri üstü rozetler
    assert "mergeGeometries" in POS3D and "saddleBodyParts" in POS3D
    assert "headerSurfaceNormal(p1)" in POS3D
    assert "setBranchDiameter" in (STATIC / "js" / "pipe_3d.js").read_text(encoding="utf-8")
    # PQR kupon oluk dikişi de eyer eğrisinde
    _p3d = (STATIC / "js" / "pipe_3d.js").read_text(encoding="utf-8")
    assert "branchSaddleCurveX" in _p3d and "saddleCurveValidX" in _p3d
    assert "R * R - z * z" in _p3d
    # Split-tee fillet: bantlar + boğaz rozeti + sleeve hesap cidarı eşiği
    assert "ftBands" in JOINT and "throatMm" in JOINT
    assert "sleeveReqThicknessMm" in JOINT
    assert "pwps-sleeve-req-thickness" in INDEX
    assert "getSleeveReqThickness" in APPJS


def test_3d_saddle_skirt_follows_fig_B8():
    pos3d = (STATIC / "js" / "position_3d.js").read_text(encoding="utf-8")
    pipe3d = (STATIC / "js" / "pipe_3d.js").read_text(encoding="utf-8")
    for src in (pos3d, pipe3d):
        assert "saddleSkirtCollar" in src
        assert "saddleSkirtTopWeld" in src
        assert "B.8" in src


def test_3d_saddle_weld_sequence_fig_B8():
    pos3d = (STATIC / "js" / "position_3d.js").read_text(encoding="utf-8")
    pipe3d = (STATIC / "js" / "pipe_3d.js").read_text(encoding="utf-8")
    assert "weldSeq1" in pos3d and "weldSeq2" in pos3d and "weldSeq3" in pos3d
    assert "makeSeqSprite" in pos3d
    assert "pos-3d-seq-legend" in INDEX
    assert "data-seq-view" in INDEX
    assert "önerilen" in INDEX
    # PQR kupon görünümü: rozet + halka adları + mini lejant
    assert "makeSeqBadgeSprite" in pipe3d
    assert "weldSeq1" in pipe3d and "weldSeq2" in pipe3d and "weldSeq3" in pipe3d
    assert "pqr-seq-legend" in INDEX


def test_2d_weld_selector_per_fitting():
    assert "weldOptionsForFitting" in JOINT
    assert '"sb_fillet"' in JOINT
    assert "hot-tap-weld-select" in INDEX
    assert "btn-view-fillet" not in INDEX
    assert "updateHotTapWeldSelector" in APPJS


def test_3d_sleeve_branch_nozzle_and_fitting_rule():
    assert "showFitting" in POS3D
    # kovan builder içinde branşman nozulu + oluk + birleşim halkası
    assert "brRadius" in POS3D
    assert "Sleeve-to-Branch" in POS3D or "sbFillet" in POS3D or "isSbFilletActive" in POS3D


def test_3d_torch_orbits_for_branch_and_sb():
    assert "hotTapView === 'branch'" in POS3D
    assert "hotTapView === 'sb_fillet'" in POS3D
    # oluk kökü yörünge hedefi taşıyıcı yüzeyinde olmalı
    assert "fittingsiz" in POS3D


def test_2d_split_tee_longitudinal_weld_cross_section_and_passes():
    # Güncel joint_simulator.js'i tekrar oku
    joint_code = (STATIC / "js" / "joint_simulator.js").read_text(encoding="utf-8")
    assert "renderHotTapLongitudinal" in joint_code
    # Altlık laması koruması (API 1104 Annex B standardı)
    assert "ALTLIK LAMASI" in joint_code
    assert "API 1104 §B.4: Arkın ana boruya teması yasak" in joint_code
    # Taşıyıcı boru ve montaj boşluğu
    assert "TAŞIYICI ANA BORU (BASINÇLI CANLI HAT)" in joint_code
    assert "Montaj Boşluğu" in joint_code
    # Kovan yarıları
    assert "SOL KOVAN YARISI" in joint_code
    assert "SAĞ KOVAN YARISI" in joint_code
    # Dinamik kaynak pasoları grubu ve tıklanabilirlik
    assert "longitudinal-weld-passes" in joint_code
    assert "hot-tap-pass-" in joint_code
    assert "window.jointSim.selectPass(" in joint_code
    # Geometrik kök nüfuziyeti ve kapak takviye bombesi
    assert "crownHPx" in joint_code
    assert "penPx" in joint_code
    # Ağız açısı ve kök boşluğu kotları
    assert "Ağız Açısı:" in joint_code
    assert "Kök Boşluğu:" in joint_code



def test_saddle_2d_uses_defined_layer_prefix():
    # Tanımsız ${ftLayerPrefix} interpolasyonu ReferenceError üretiyordu (saddle dış köşe butt'a düşüyordu).
    assert "${ftLayerPrefix}" not in JOINT
    assert "function _layerPrefix(p)" in JOINT
    assert "${_layerPrefix(p)}" in JOINT


def test_torch_fillet_uses_sleeve_end_not_recomputed_length():
    assert "const weldY = sleeveLength / 2;" in POS3D
    assert "const sleeveLenA" not in POS3D


def test_branch_nozzle_uses_saddle_cut_tube_and_combined_normal():
    assert "createSaddleBranchTube(radius, brRadius, radius + brHeight" in POS3D
    assert "headerSurfaceNormal(P).add(new THREE.Vector3(0, Math.cos(phi), Math.sin(phi))).normalize()" in POS3D


def test_reinforcing_sleeve_offers_branch_views():
    assert 'value: "branch", label: "Branch Groove (Branşman Oluk)"' in JOINT
    assert 'value: "fillet", label: "Branch Fillet W1 (Branşman Köşe)"' in JOINT
    assert "isTypeAFillet" in POS3D


def test_pipe3d_saddle_branch_uses_saddle_cut_tube():
    # pipe_3d parity: saddle/pad branşman nozulu düz kesim değil, eyer kesimli olmalı.
    src = (STATIC / "js" / "pipe_3d.js").read_text(encoding="utf-8")
    assert "createSaddleBranchTubeY" in src
    assert "createSaddleBranchTubeY(pipeRadius, branchRadius" in src


def test_pipe3d_full_sleeve_coupon_has_branch_groove():
    src = (STATIC / "js" / "pipe_3d.js").read_text(encoding="utf-8")
    # Full sleeve / Tip A kuponunda branşman nozulu + kesişim eğrisi üzerinde oluk dikişi
    assert 'createSaddleBranchTubeY(sleeveRadius, branchRadius' in src
    assert 'branchSaddleCurveX(sleeveRadius, branchRadius' in src
    assert 'grooveMesh.name = "branchGrooveWeld"' in src


def test_dense_pass_legend_and_leader_lines():
    # Çok paso: isimler yanda liste + leader line; in-shape yalnız P{n}
    assert "function _densePassLegend" in JOINT
    assert "const dense = totalPasses > 6" in JOINT
    assert "PASO LİSTESİ" in JOINT
    assert "window.jointSim.selectPass(${it.idx})" in JOINT


def test_dense_pass_type_color_declared_before_use():
    # TDZ regresyonu: typeColor, fillGrad'dan önce tanımlanmalı (yoksa tüm paso gösterimi kaybolur).
    assert JOINT.index("const typeColor = denseColor") < JOINT.index("const fillGrad = isSelected")


def test_same_layer_passes_split_side_by_side():
    # Aynı layer_index'e sahip pasolar (split-pass bead'leri) katman içinde yan yana çizilmeli.
    assert "const layerMap = new Map()" in JOINT
    assert "layer.items.forEach((item, j) =>" in JOINT
    assert "const u0 = j / m" in JOINT
    assert "sx: xb1 + 2" in JOINT
