"""
pWPS Advanced Models - Split-pass, repair welding, bead expansion, and specimen forecasting.
"""

import math
from typing import List, Dict, Any, Tuple
from backend.engines.pwps.schemas import PassParam, GeneratePassesRequest
from backend.engines.pwps.geometry import _groove_width_at_height, _max_bead_width_mm
from backend.database.seed_data import API5L_MATERIALS
from backend.engines.asme_engine import get_asme_test_specimens_and_range
from backend.engines.api1104_engine import get_api1104_test_specimens
from backend.engines.heat_input import evaluate_annex_b_burn_through


def _apply_hot_tap_split_model(req: GeneratePassesRequest, passes: List[Any], notices: List[str]) -> None:
    """Hot-tap kaynaklarında görünüme göre yan yana çoklu paso (split-pass)."""
    view = (req.hot_tap_view or "fillet").lower()
    th = float(req.wall_thickness_mm or 8.18)
    tf = float(req.fitting_thickness_mm or 9.5)
    gap = 1.6
    bevel = float(req.bevel_angle or 30.0)
    fitting = (req.hot_tap_fitting or "split_tee").lower()
    branch_b = float(req.branch_thickness_mm or req.fitting_thickness_mm or 9.5)

    def coverage(y_mid: float) -> float:
        if view == "fillet":
            if fitting == "saddle":
                return round(min(tf, th), 2)
            return round(max(1.0 * th + gap, min(tf, 1.2 * th + gap)), 2)
        if view == "sb_fillet":
            tg = min(branch_b, 9.5)
            return round(max(1.0 * tg + gap, min(tf, 1.2 * tg + gap)), 2)
        if view == "branch":
            return round(max(3.0 * branch_b / 8.0, 6.35), 2)
        return _groove_width_at_height(y_mid, req.joint_type, bevel, gap)

    height = 0.0
    split_layers = 0
    total_beads = 0
    max_w = 0.0
    for idx, p in enumerate(passes):
        try:
            th_l = float(getattr(p, "layer_thickness_mm", 0.0) or 0.0)
        except (TypeError, ValueError):
            th_l = 0.0
        y_mid = height + th_l / 2.0
        height += th_l

        p.layer_index = idx + 1
        p.bead_index = 0
        p.lateral_position_mm = 0.0
        p.bead_count = 1
        p.bead_positions_mm = None
        p.bead_span_mm = None

        if getattr(p, "pass_type", "") not in ("fill", "cap"):
            continue
        w = coverage(y_mid)
        w_max = _max_bead_width_mm(
            getattr(p, "diameter_mm", 3.2),
            factor=req.bead_dia_factor,
            cap_mm=req.max_bead_width_mm,
            floor_mm=req.min_bead_width_mm,
        )
        if w <= w_max:
            continue
        n = max(1, min(4, int(math.ceil(w / w_max))))
        if n <= 1:
            continue
        p.bead_count = n
        p.bead_span_mm = round(w, 2)
        p.bead_positions_mm = [round(w * (k + 0.5) / n, 2) for k in range(n)]
        split_layers += 1
        total_beads += n
        max_w = max(max_w, w)

    if split_layers:
        notices.append(
            f"Split-Pass (Hot-Tap {view}): Katman kapsama genişliği tek paso sınırını (5×elektrot çapı, ≤16 mm) "
            f"aştığından {split_layers} dolgu/kapak katmanı yan yana paso ile doldurulur. Toplam yan yana paso: {total_beads}; "
            f"en geniş ≈ {max_w:.1f} mm. (Tarama değeri; proje WPS/şartnamesine göre teyit edilmelidir.)"
        )


def _apply_split_pass_model(req: GeneratePassesRequest, passes: List[Any], notices: List[str]) -> None:
    """Katman bazlı çoklu paso (split-pass) planı."""
    if req.manufacturing_type == "repair_weld":
        return
    if req.manufacturing_type == "hot_tap":
        _apply_hot_tap_split_model(req, passes, notices)
        return

    bevel_half = float(req.bevel_angle or 30.0)
    gap = float(req.root_gap_mm if req.root_gap_mm is not None else 1.6)

    height = 0.0
    split_layers = 0
    total_beads = 0
    max_w = 0.0

    for idx, p in enumerate(passes):
        try:
            th = float(getattr(p, "layer_thickness_mm", 0.0) or 0.0)
        except (TypeError, ValueError):
            th = 0.0
        y_mid = height + th / 2.0
        height += th

        p.layer_index = idx + 1
        p.bead_index = 0
        p.lateral_position_mm = 0.0
        p.bead_count = 1
        p.bead_positions_mm = None
        p.bead_span_mm = None

        if getattr(p, "pass_type", "") not in ("fill", "cap"):
            continue

        w = _groove_width_at_height(y_mid, req.joint_type, bevel_half, gap)
        w_max = _max_bead_width_mm(
            getattr(p, "diameter_mm", 3.2),
            factor=req.bead_dia_factor,
            cap_mm=req.max_bead_width_mm,
            floor_mm=req.min_bead_width_mm,
        )
        if w <= w_max:
            continue

        n = max(1, min(4, int(math.ceil(w / w_max))))
        if n <= 1:
            continue

        p.bead_count = n
        p.bead_span_mm = round(w, 2)
        p.bead_positions_mm = [round(-w / 2.0 + w * (k + 0.5) / n, 2) for k in range(n)]
        split_layers += 1
        total_beads += n
        max_w = max(max_w, w)

    if split_layers:
        notices.append(
            f"Split-Pass (Çoklu Paso / Katman): Maks. tek paso genişliği (5×elektrot çapı, ≤16 mm) "
            f"aşıldığından {split_layers} dolgu/kapak katmanı yan yana paso ile doldurulur. "
            f"Toplam yan yana paso: {total_beads}; en geniş katman ağızı ≈ {max_w:.1f} mm. "
            f"Paso sırası soldan sağa (bindirme ~1/3); ASME QW-410.9 ve QW-409 (ısı girdisi dağılımı) etkilenir. "
            f"(Tek paso genişliği eşiği tarama değeridir; proje WPS/şartnamesine göre teyit edilmelidir.)"
        )


def _apply_repair_weld_model(req: GeneratePassesRequest, passes: List[Any], notices: List[str]) -> List[Any]:
    """Apply API 1104 Section 10 localized repair-pass model; returns (possibly trimmed) passes."""
    if req.manufacturing_type == "repair_weld":
        _rt = (req.repair_type or "full_thickness").lower()
        _t = float(req.wall_thickness_mm)
        if _rt == "full_thickness":
            repair_depth = round(_t, 2)
        elif _rt in ("internal_partial", "external_partial"):
            repair_depth = round(_t * 0.5, 2)
        elif _rt == "cover_pass":
            repair_depth = round(min(3.0, _t * 0.3), 2)
        else:
            repair_depth = round(min(2.5, _t * 0.3), 2)

        target_beads = max(1, min(10, int(math.ceil(repair_depth / 2.2))))
        if _rt in ("back_weld", "cover_pass"):
            target_beads = 1

        if len(passes) > target_beads:
            passes = passes[:target_beads]
            if passes:
                last = passes[-1]
                if hasattr(last, "pass_name") and "kapak" not in last.pass_name.lower() and "cap" not in last.pass_name.lower():
                    last.pass_name = last.pass_name + " (Tamir Kapak)"
                if hasattr(last, "pass_type"):
                    last.pass_type = "cap"
        per_layer = round(repair_depth / max(len(passes), 1), 2)
        for _p in passes:
            _p.layer_thickness_mm = per_layer
            _p.repair_depth_mm = repair_depth
            _p.repair_localized = True
        notices.append(
            f"API 1104 Section 10 (Repair): Lokalize tamir modeli uygulandı. Tamir tipi: {_rt}, "
            f"tamir derinliği ≈ {repair_depth} mm, lokal paso sayısı: {len(passes)} (katman ≈ {per_layer} mm), "
            f"tamir alanı uzunluğu: {req.repair_area_length_mm if req.repair_area_length_mm else 'belirtilmedi'} mm. "
            f"Her tamir alanı min. 50 mm olmalıdır (10.2.6.2)."
        )

    return passes


def _pass_display_name(p_type: str, is_hot_tap: bool, hot_tap_view: str, hot_tap_fitting: str, fill_idx: int) -> Tuple[str, int]:
    """Return the localized pass name and the updated fill index."""
    if is_hot_tap and hot_tap_view == "fillet":
        if p_type == "root":
            p_name = "Kök Köşe Pasosu (Fillet Root)"
        elif p_type == "temper_bead":
            p_name = "TEMPER BEAD (Tavlama Pasosu - HAZ Sertlik Kırıcı)"
        elif p_type == "cap":
            p_name = "Kapak Köşe Pasosu (Fillet Cap)"
        else:
            p_name = f"Dolgu Köşe Pasosu {fill_idx} (Fillet Fill)"
            fill_idx += 1
    elif is_hot_tap and hot_tap_view == "branch":
        if p_type == "root":
            p_name = "Branşman Oluk Kök Pasosu (Branch Groove Root)"
        elif p_type == "hot":
            p_name = "Branşman Oluk Sıcak Pasosu (Branch Groove Hot Pass)"
        elif p_type == "cap":
            p_name = "Branşman Oluk Kapak Pasosu (Branch Groove Cap)"
        else:
            p_name = f"Branşman Oluk Dolgu Pasosu {fill_idx} (Branch Groove Fill)"
            fill_idx += 1
    elif is_hot_tap and hot_tap_view == "sb_fillet":
        if p_type == "root":
            p_name = "Manşon-Branşman Kök Köşe Pasosu (Sleeve-to-Branch Fillet Root)"
        elif p_type == "cap":
            p_name = "Manşon-Branşman Kapak Köşe Pasosu (Sleeve-to-Branch Fillet Cap)"
        else:
            p_name = f"Manşon-Branşman Dolgu Köşe Pasosu {fill_idx} (Sleeve-to-Branch Fillet Fill)"
            fill_idx += 1
    elif is_hot_tap and hot_tap_view == "longitudinal":
        if hot_tap_fitting in ["split_tee", "full_encirclement_sleeve", "reinforcing_sleeve"]:
            if p_type == "root":
                p_name = "Kök Paso (Altlık Laması Üzeri)"
            elif p_type == "hot":
                p_name = "Sıcak Paso (Hot Pass)"
            elif p_type == "cap":
                p_name = "Kapak Paso (Cap)"
            else:
                p_name = f"Dolgu Paso {fill_idx} (Fill)"
                fill_idx += 1
        else:
            if p_type == "root":
                p_name = "Branşman Kök Pasosu (Branch Root)"
            elif p_type == "cap":
                p_name = "Branşman Kapak Pasosu (Branch Cap)"
            else:
                p_name = f"Boğaz Dolgu Pasosu {fill_idx} (Collar Fill)"
                fill_idx += 1
    else:
        if p_type == "root":
            p_name = "Kök Paso (Root)"
        elif p_type == "hot":
            p_name = "Sıcak Paso (Hot Pass)"
        elif p_type == "cap":
            p_name = "Kapak Paso (Cap)"
        else:
            p_name = f"Dolgu Paso {fill_idx} (Fill)"
            fill_idx += 1

    return p_name, fill_idx


def _append_construction_notices(
    req: GeneratePassesRequest,
    passes: List[Any],
    strategy: Dict[str, Any],
    notices: List[str],
    is_hot_tap: bool,
    hot_tap_view: str,
    single_pass_over_13mm: bool,
    tf: float,
    th: float,
) -> None:
    """Append fit-up / taper / undermatch / temper-bead / tie-in construction notices."""
    if req.wall_thickness_mm < 4.0:
        notices.append(
            "İnce Kesit Bildirimi (t < 4.0 mm): İnce et kalınlığı sebebiyle kök pasodan sonra bağımsız sıcak paso (hot pass) "
            "uygulanmamış olup doğrudan dolgu/kapak pasosuna geçilmiştir (API 1104 §5.4.2.5 uyarınca uygundur)."
        )

    if req.standard.startswith("ASME") and single_pass_over_13mm:
        max_p_t = max(getattr(p, "layer_thickness_mm", 0.0) for p in passes)
        cap_11t = round(1.1 * float(req.wall_thickness_mm), 2)
        notices.append(
            f"ASME QW-403.9 Kısıtı (İhlal Değil): Tek pasoda yatırılan birikinti kalınlığı ({max_p_t} mm) > 13 mm (0.5 in.) olduğundan "
            f"bu prosedürün nitelediği maksimum temel metal kalınlığı 2T yerine 1.1T = {cap_11t} mm ile sınırlandırılır "
            "(QW-451.1 Not 3). Daha geniş kalınlık kapsamı için paso sayısını artırınız."
        )

    if req.manufacturing_type == "hot_tap" or req.category == "Annex B":
        fit_labels = {
            "split_tee": "Split-Tee (Tam Saran T-Manşon)",
            "reinforcement_pad": "Reinforcement Pad (Dairesel Takviye Pedi)",
            "saddle": "Welding Saddle (Takviye Semeri)",
            "full_encirclement_sleeve": "Full Encirclement Sleeve (Tip B Basınç Kovanı)",
            "reinforcing_sleeve": "Reinforcing Sleeve (Tip A Takviye Kovanı)"
        }
        fit_key = str(req.hot_tap_fitting or "split_tee")
        fit_name = fit_labels.get(fit_key, req.hot_tap_fitting or "Split-Tee")
        tf = float(req.fitting_thickness_mm or 9.5)
        th = float(req.wall_thickness_mm)

        if hot_tap_view == "fillet":
            has_temper_fillet = any(getattr(p, "pass_type", "") == "temper_bead" for p in passes)
            temper_suffix = (
                " Son paso olarak ana boru ayak ucuna (toe) kontrollü Temper Bead uygulanmıştır (1.0-2.5 mm içeride, arc-strike yasak)."
                if has_temper_fillet else
                " Bu dizilimde Temper Bead kapatılmıştır; standart Cap ile bitirilmiştir."
            )
            if req.hot_tap_fitting == "reinforcing_sleeve":
                notices.append(
                    "Branşman Köşe Kaynağı W1 (Reinforcing Sleeve - Tip A): Branşman çıkış borusu ile manşon boğazı "
                    "arasındaki köşe kaynağıdır. Açık uç yalnızca çevresel uç filletini kaldırır; branşman köşe kaynağı "
                    "zorunludur (ASME B31.8 §831.4.2(j))." + temper_suffix
                )
            elif req.hot_tap_fitting == "saddle":
                _w3 = round(min(tf, th), 2)
                notices.append(
                    "Welding Saddle (Takviye Semeri - Fig I-1.1-2(a)): Semerin branşman ve header cidarını birleştiren "
                    f"her iki kaynağı da W3'tür (W3 = min(M, H) = {_w3} mm; M = tf = {tf} mm, H = th = {th} mm). "
                    "Min boğaz a = 0.707 × W3 [not (a)]. M > H ise etek header kalınlığına pahlanır [not (b)]. "
                    "ASME B31.8 §831.4.1(h) uyarınca kaynak öncesi gaz tahliye deliği (weep hole min. 1/4\" NPT) bırakılmalı "
                    "[not (c)] ve HAZ sertliği <= 350 HV10 hedeflenmelidir." + temper_suffix
                )
            elif req.hot_tap_fitting == "reinforcement_pad":
                notices.append(
                    "Reinforcement Pad (Dairesel Takviye Pedi - Dış Çevre Köşe Kaynağı): Takviye pedi dış çevresi ana boruya "
                    "kaynatılmakta olup delinme riski ana boru et kalınlığına bağlıdır. ASME B31.8 §831.4.1(h) uyarınca hava tahliye deliği (weep hole) "
                    "açılmalıdır." + temper_suffix
                )
            else:
                has_temper = any(getattr(p, "pass_type", "") == "temper_bead" for p in passes)
                if has_temper:
                    notices.append(
                        f"Canlı Hat / Hot-Tap Kaynağı (Annex B & ASME B31.8): Ana boru cidarındaki aşırı sertleşmeyi ve HICC çatlak riskini önlemek "
                        f"için {fit_name} çevre köşe dikişlerinde ana boru ayağına (toe) kontrollü Temper Bead (Tavlama Pasosu) uygulanacaktır. "
                        "Ayak ucundan 1.0-2.5 mm içeride, yalnızca kapak pasosu üzerine çekilir; arkın ana boruya dokunması (arc-strike) yasaktır."
                    )
                else:
                    notices.append(
                        f"Canlı Hat / Hot-Tap Kaynağı (Annex B): {fit_name} çevre köşe dikişi Temper Bead uygulanmadan standart Cap ile bitirilmiştir "
                        "(ısı girdisi + ön ısıtma ile HAZ kontrolü öngörülmüştür)."
                    )
        elif hot_tap_view == "branch":
            notices.append(
                f"Branşman Oluk Kaynağı (Branch Groove - {fit_name}): Branşman borusu ile taşıyıcı boru açıklığı arasındaki oluk dikişidir "
                f"(ASME B31.8 Şekil I-1.1-2/I-1.1-3). Oluk doğrudan ana boruya açıldığından delinme (burn-through) kontrolü ana boru cidarına (th = {th} mm) göredir; "
                "düşük hidrojenli (E7018-1) uphill prosedür ve PRCI termal modelle ısı girdisi zarfı zorunludur."
            )
        elif hot_tap_view == "sb_fillet":
            notices.append(
                f"Manşon-Branşman Köşe Kaynağı (Sleeve-to-Branch Fillet - {fit_name}): Branşman çıkış borusu ile manşon boğazı arasındaki "
                "birleştirme köşe kaynağıdır. Ana boru gövdesine doğrudan kaynak yapılmadığından delinme riski bulunmamaktadır."
            )
        else:
            if req.hot_tap_fitting in ["split_tee", "full_encirclement_sleeve", "reinforcing_sleeve"]:
                notices.append(
                    f"Boyuna Kaynak Dikişi (Longitudinal Seam - {fit_name}): Manşon boyuna kaynağı çelik altlık laması (backing strip) "
                    f"üzerinde tek taraflı V-alın kaynağı olarak icra edilir. Et kalınlığı manşon kalınlığına (tf = {tf} mm) göredir. "
                    "Altlık laması ana boruyu koruduğundan ana boru cidarında delinme (burn-through) riski yoktur."
                )
            else:
                notices.append(
                    f"{fit_name} - İç Branşman Boğaz Kaynağı: Takviye semeri/pedi manşon boğazı ile branşman çıkış borusu "
                    "arasındaki birleştirme köşe kaynağıdır. Ana boru gövdesine doğrudan kaynak yapılmadığından delinme riski bulunmamaktadır."
                )

        if req.fitting_thickness_mm and hot_tap_view == "fillet":
            if req.hot_tap_fitting == "saddle" and tf > th:
                notices.append(
                    f"ASME B31.8 Şekil I-1.1-2 Not (b) Taper Uyarısı: Semer sac kalınlığı (M = tf = {tf} mm), "
                    f"header et kalınlığını (H = th = {th} mm) aştığı için "
                    f"semer eteği header cidar kalınlığına pahlanmalıdır (taper transition)."
                )
            elif req.hot_tap_fitting in ("split_tee", "full_encirclement_sleeve"):
                t_req_in = req.sleeve_required_thickness_mm
                t_req = float(t_req_in) if (t_req_in is not None and float(t_req_in) > 0) else th
                t_req_src = "girilen hesap cidarı" if (t_req_in is not None and float(t_req_in) > 0) else "boruya göre varsayılan (th)"
                if tf > 1.4 * t_req:
                    notices.append(
                        f"ASME B31.8 Şekil I-1.1-4 Taper Uyarısı: Fitting et kalınlığı (tf = {tf} mm), "
                        f"kovan hesap kalınlığının 1.4 katını (1.4 x {t_req} = {(1.4*t_req):.2f} mm, {t_req_src}) aştığı için "
                        f"fitting köşe uçlarında min. 45° pah kırma (taper transition) zorunludur."
                    )
            elif req.hot_tap_fitting != "saddle" and tf > 1.4 * th:
                notices.append(
                    f"ASME B31.8 Şekil I-1.1-4 Taper Uyarısı: Fitting et kalınlığı (tf = {tf} mm), "
                    f"ana boru et kalınlığının 1.4 katını (1.4 x {th} = {(1.4*th):.2f} mm) aştığı için "
                    f"fitting köşe uçlarında min. 45° pah kırma (taper transition) zorunludur."
                )

        try:
            _bod = float(req.branch_diameter_mm) if req.branch_diameter_mm is not None else None
            _hod = float(req.pipe_od_mm) if req.pipe_od_mm is not None else None
        except (TypeError, ValueError):
            _bod, _hod = None, None
        if _bod is not None and _hod is not None and _bod > _hod:
            notices.append(
                f"Branşman çapı kontrolü: branşman OD ({_bod} mm) header OD ({_hod} mm) değerini aşamaz; "
                f"oran 1.0 ile sınırlandırılmıştır."
            )

    if passes and any("E6010" in p.filler_metal for p in passes if p.pass_type == "root"):
        if req.base_metal_1 in ["X60", "X65", "X70", "X80"]:
            notices.append(
                f"Kök Pasoda Undermatch (E6010 / {req.base_metal_1}): API 1104 §5.4.2.2 ve saha boru hattı mühendislik pratiği "
                "uyarınca kök pasoda E6010 kullanımı kök çatlak direncini artırmak ve yüksek nüfuziyet sağlamak amacıyla standart bir saha uygulamasıdır; "
                "mukavemet hesaplarında dolgu ve kapak pasolarının (E8010/E8018) ana metale tam uyumu (matching/overmatching) esastır."
            )

    if (strategy.get("id") or "") == "api_tiein_gold_weld":
        notices.append(
            "Tie-in / Gold Weld (Kapanış Dikişi): Basınç testi uygulanamaz; B31.8 §841.3.1 / B31.4 §437.1.4 uyarınca %100 RT veya %100 UT "
            "+ kök ve kapakta MT/PT zorunludur. Yüksek kısıtlama nedeniyle düşük hidrojenli uphill prosedür ve yüksek vasıflı kaynakçı gerekir."
        )

    try:
        ce_val = float(req.mtc_ce) if req.mtc_ce is not None else None
    except (TypeError, ValueError):
        ce_val = None
    try:
        pcm_val = float(req.mtc_pcm) if req.mtc_pcm is not None else None
    except (TypeError, ValueError):
        pcm_val = None
    has_temper_now = any(getattr(p, "pass_type", "") == "temper_bead" for p in passes)
    if is_hot_tap and hot_tap_view == "fillet" and not has_temper_now:
        if (ce_val is not None and ce_val > 0.43) or (pcm_val is not None and pcm_val > 0.20):
            notices.append(
                f"Akıllı Öneri: Karbon eşdeğeri yüksek (CE={ce_val}, Pcm={pcm_val}) olduğundan HAZ sertlik riski artar; "
                "Temper Bead (HAZ Tavlama Pasosu) uygulanması önerilir."
            )

    temper_passes = [p for p in passes if getattr(p, "pass_type", "") == "temper_bead"]
    if temper_passes and passes:
        root_hi = passes[0].heat_input_kj_mm or 0.0
        tb_hi = temper_passes[-1].heat_input_kj_mm or 0.0
        if tb_hi + 1e-9 < root_hi:
            notices.append(
                f"DİKKAT: Temper Bead ısı girdisi ({tb_hi} kJ/mm) kök paso ısı girdisinden ({root_hi} kJ/mm) düşüktür; "
                "HI_TB ≥ HI_root şartı için temper paso akımı/hızı gözden geçirilmelidir."
            )
        else:
            notices.append(
                f"Temper Bead doğrulaması: HI_TB ({tb_hi} kJ/mm) ≥ HI_kök ({root_hi} kJ/mm) sağlanmıştır."
            )


def _expand_beads(passes: List[PassParam]) -> List[PassParam]:
    """Çoklu-bead katmanları, her bead ayrı düzenlenebilir paso satırına açar."""
    out: List[PassParam] = []
    num = 0
    for p in passes:
        n = int(getattr(p, "bead_count", 1) or 1)
        positions = getattr(p, "bead_positions_mm", None) or []
        if n <= 1:
            num += 1
            p.pass_number = num
            p.bead_index = 0
            p.lateral_position_mm = 0.0
            p.expanded = True
            out.append(p)
            continue
        for k in range(n):
            q = p.model_copy(deep=True)
            num += 1
            q.pass_number = num
            q.bead_index = k
            q.lateral_position_mm = positions[k] if k < len(positions) else 0.0
            q.pass_name = f"{p.pass_name} · B{k + 1}/{n}"
            q.expanded = True
            out.append(q)
    return out


def _forecast_pqr_specimens(
    req: GeneratePassesRequest,
    passes: List[Any],
    is_hot_tap: bool,
    hot_tap_view: str,
    notices: List[str],
) -> Tuple[Dict[str, Any], str, bool]:
    """Compute the destructive-test specimen forecast + active process + single-pass flag."""
    smys_val = 42.0
    for mat in API5L_MATERIALS:
        if mat.get("grade") == req.base_metal_1:
            smys_val = float(str(mat.get("smys_ksi", 42.0)))
            break

    active_proc = str((passes[0].process if passes else None) or req.welding_process or "SMAW")
    single_pass_over_13mm = any(getattr(p, "layer_thickness_mm", 0.0) > 13.0 for p in passes)

    from backend.engines.pqr.planning import is_fillet_joint
    is_fillet = is_fillet_joint(req.position, req.joint_type) and not is_hot_tap

    if "ISO" in req.standard or "15614" in req.standard:
        from backend.engines.iso15614_engine import get_iso15614_test_specimens_and_range, evaluate_iso15608_group
        iso_lvl = 1 if ("Level 1" in req.standard or "Seviye 1" in req.standard) else 2
        iso_grp = evaluate_iso15608_group(req.base_metal_1)["iso15608_group"]
        forecast = get_iso15614_test_specimens_and_range(
            coupon_thickness_t_mm=req.wall_thickness_mm,
            pipe_od_mm=req.pipe_od_mm if req.product_form != "plate" else None,
            product_form=req.product_form or "pipe",
            level=iso_lvl,
            material_group=iso_grp,
            impact_testing_required=(req.category in ["Category II", "Toughness Required"]),
            is_fillet=is_fillet,
        )
    elif req.product_form == "plate":
        forecast = get_asme_test_specimens_and_range(
            coupon_thickness_t_mm=req.wall_thickness_mm,
            impact_testing_required=(req.category in ["Category II", "Toughness Required"]),
            product_form="plate",
            side_bend_substitution=bool(req.side_bend_substitution),
            welding_process=active_proc,
            single_pass_over_13mm=single_pass_over_13mm,
            is_fillet=is_fillet,
        )
    elif req.standard.startswith("API"):
        od_val = req.pipe_od_mm if req.pipe_od_mm and req.pipe_od_mm > 0 else 219.1
        is_annex_a = (req.category in ["Annex A", "Annex A (ECA)"])
        is_annex_b = (req.category == "Annex B" or req.manufacturing_type == "hot_tap")
        is_repair = (req.manufacturing_type == "repair_weld")
        std_route = "annex_a" if is_annex_a else ("annex_b" if is_annex_b else ("section_10" if is_repair else "section_5"))
        forecast = get_api1104_test_specimens(
            od_mm=od_val,
            wall_thickness_mm=req.wall_thickness_mm,
            smys_ksi=smys_val,
            application_method=req.application_method,
            is_category_2=(req.category == "Category II"),
            is_annex_b=is_annex_b,
            standard_route=std_route,
            manufacturing_type=req.manufacturing_type or "mainline",
            hot_tap_fitting=req.hot_tap_fitting or "split_tee",
            hot_tap_view=hot_tap_view if is_hot_tap else None,
            is_repair=is_repair,
            repair_type=req.repair_type or "full_thickness",
            is_fillet=is_fillet,
        )
        if is_annex_a:
            notices.append(
                "API 1104 Annex A (ECA): Mühendislik Kritik Değerlendirme rotası devrededir. "
                "Tablo A.1 uyarınca nitelendirilen et kalınlığı aralığı t ± 3.18 mm (±0.125 in.) ve çap aralığı sınırlandırılmıştır. "
                "Kırılma mekaniği (CTOD) ve Charpy V-Notch (CVN) darbe tokluğu testleri zorunludur."
            )
    else:
        forecast = get_asme_test_specimens_and_range(
            coupon_thickness_t_mm=req.wall_thickness_mm,
            impact_testing_required=(req.category in ["Category II", "Toughness Required"]),
            product_form=req.product_form or "pipe",
            pipe_od_mm=req.pipe_od_mm or 219.1,
            side_bend_substitution=bool(req.side_bend_substitution),
            welding_process=active_proc,
            single_pass_over_13mm=single_pass_over_13mm,
            is_fillet=is_fillet,
        )

    return forecast, active_proc, single_pass_over_13mm


def _evaluate_inservice_burn_through(
    req: GeneratePassesRequest,
    passes: List[Any],
    is_hot_tap: bool,
    hot_tap_view: str,
    tf: float,
) -> Dict[str, Any]:
    """Evaluate burn-through risk for hot-tap / Annex B in-service welding."""
    root_net_hi = passes[0].net_heat_input_kj_mm if (passes and passes[0].net_heat_input_kj_mm) else (passes[0].heat_input_kj_mm if passes else 0.8)

    if is_hot_tap:
        if hot_tap_view in ("longitudinal", "sb_fillet"):
            if hot_tap_view == "sb_fillet":
                burn_through_eval = {
                    "risk_level": "SAFE",
                    "is_thin_wall": False,
                    "remaining_thickness_mm": min(tf, 9.5),
                    "heat_input_kj_mm": root_net_hi,
                    "warning": "Manşon-branşman köşe kaynağı branşman borusu ile manşon boğazı arasında kaynatılmaktadır; ana boruda delinme riski yoktur."
                }
            elif req.hot_tap_fitting in ["split_tee", "full_encirclement_sleeve", "reinforcing_sleeve"]:
                burn_through_eval = {
                    "risk_level": "SAFE",
                    "is_thin_wall": False,
                    "remaining_thickness_mm": tf,
                    "heat_input_kj_mm": root_net_hi,
                    "warning": "Boyuna dikiş çelik altlık laması (backing strip) üzerinde kaynatılmaktadır; ana boru cidarında delinme (burn-through) riski yoktur."
                }
            else:
                burn_through_eval = {
                    "risk_level": "SAFE",
                    "is_thin_wall": False,
                    "remaining_thickness_mm": min(tf, 9.5),
                    "heat_input_kj_mm": root_net_hi,
                    "warning": "İç branşman boğaz kaynağı branşman borusu ile takviye elemanı arasında kaynatılmaktadır; ana boruda delinme riski yoktur."
                }
        elif req.hot_tap_fitting == "reinforcing_sleeve":
            burn_through_eval = {
                "risk_level": "SAFE",
                "is_thin_wall": False,
                "remaining_thickness_mm": req.wall_thickness_mm,
                "heat_input_kj_mm": 0.0,
                "warning": "Tip A manşonlarda ana boruya köşe kaynağı yapılmaz (ASME B31.8 §851.4). Delinme riski yoktur."
            }
        else:
            burn_through_eval = evaluate_annex_b_burn_through(
                req.wall_thickness_mm,
                root_net_hi,
                flow_rate_m3s=req.flow_rate_m3s,
                pressure_bar=req.pressure_bar,
                fluid_type=req.fluid_type or "gas",
            )
    else:
        burn_through_eval = {
            "risk_level": "NOT_APPLICABLE",
            "is_thin_wall": False,
            "remaining_thickness_mm": req.wall_thickness_mm,
            "heat_input_kj_mm": root_net_hi,
            "warning": "Delinme (burn-through) riski yalnızca Annex B / Hot-Tap senaryolarında değerlendirilir."
        }

    return burn_through_eval
