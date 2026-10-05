"""
Independent WPS Compliance and Essential Variable Audit Engine
Audits a proposed WPS against a certified PQR based on:
- API 1104 22nd Edition (Table 1, Table 20, Annex A, Annex B)
- ASME Section IX (2023) QW-250 series, Table QW-451, QW-404, QW-424
"""

import re
import math
from typing import Dict, List, Any, Optional
from .api1104_engine import (
    get_api1104_qualified_thickness_range, 
    get_api1104_qualified_diameter_range
)
from .asme_engine import (
    get_asme_test_specimens_and_range, 
    evaluate_asme_p_number_scope
)
from .heat_input import (
    check_heat_input_category2_compliance,
    evaluate_annex_b_burn_through,
    evaluate_annex_b_hardness_detail,
)
from .thermal_engine import get_material_metallurgy, evaluate_temper_bead_qw290
from backend.database.seed_data import FILLER_METALS, get_filler_safety_meta


def _as_float(value, default=None):
    """JSON null/string/sayısal olmayan değerleri güvenli biçimde float'a çevirir.

    `dict.get(key, default)` yalnız anahtar YOKSA default döner; JSON `null`
    (anahtar var, değer None) eski kodda `float(None)` → 500 üretiyordu.
    """
    if value is None:
        return default
    try:
        result = float(value)
    except (TypeError, ValueError):
        return default
    return result if math.isfinite(result) else default


def _as_str(value, default: str = "") -> str:
    """None/JSON null güvenli string dönüşümü (.lower()/.upper() çökmelerini önler)."""
    if value is None:
        return default
    return str(value).strip()

# ==============================================================================
# ASME Section IX Table QW-461.9: Procedure Qualification Position Matrix
# (Groove Welds in Plate and Pipe)
#
# Technical Justification & Standard References:
# 1. 1G (Plate / Pipe Rotated): Qualifies Flat (1G) position only.
# 2. 2G (Plate / Pipe Fixed Vertical Axis): Qualifies Flat (1G) and Horizontal (2G).
# 3. 3G (Plate): Qualifies Flat (1G) and Vertical (3G).
# 4. 4G (Plate): Qualifies Flat (1G) and Overhead (4G).
# 5. 5G (Pipe Fixed Horizontal Axis): Qualifies Flat (1G), Vertical (3G/5G), and Overhead (4G).
#    IMPORTANT NOTE (Table QW-461.9): A 5G pipe test DOES NOT qualify Horizontal (2G) position!
#    In 5G pipe welding, the pipe axis is horizontal and welding progresses circumferentially
#    through flat, vertical, and overhead positions. Horizontal groove welding (2G - circumferential
#    weld with pipe axis vertical) involves completely different puddle dynamics and gravity control.
# 6. 6G (Pipe Fixed at 45° Inclination): Qualifies ALL positions (1G, 2G, 3G, 4G, 5G, 6G).
# 7. Combination 2G + 5G tests: Qualifies ALL positions per Table QW-461.9.
# ==============================================================================
ASME_POSITION_MATRIX_GROOVE = {
    "1G": ["1G"],
    "2G": ["1G", "2G"],
    "3G": ["1G", "3G"],
    "4G": ["1G", "4G"],
    "5G": ["1G", "5G", "3G", "4G"],
    "6G": ["1G", "2G", "3G", "4G", "5G", "6G", "ALL"],
    "6GR": ["1G", "2G", "3G", "4G", "5G", "6G", "6GR", "ALL"],
    "ALL": ["1G", "2G", "3G", "4G", "5G", "6G", "ALL"]
}

def normalize_position(pos: Any) -> str:
    """
    Normalizes welding position strings from UI, PQR certificates, or legacy databases
    (e.g., '5G (Sabit)', '5G (Fixed Horizontal)', '1G (Döner)', '6G (Pipe Inclined 45°)', '6GR')
    into standardized canonical codes: '1G', '2G', '3G', '4G', '5G', '6G', '6GR', 'ALL'.
    """
    if not pos:
        return "1G"
    p = str(pos).strip().upper()
    if p in ["1G", "2G", "3G", "4G", "5G", "6G", "6GR", "ALL"]:
        return p
    if "6GR" in p:
        return "6GR"
    if "6G" in p:
        return "6G"
    if "5G" in p:
        return "5G"
    if "4G" in p:
        return "4G"
    if "3G" in p:
        return "3G"
    if "2G" in p:
        return "2G"
    if "1G" in p:
        return "1G"
    if "ALL" in p:
        return "ALL"
    return p

def normalize_progression(prog: Any) -> str:
    """
    Normalizes progression strings from UI, PDFs, or backend schemas
    (e.g., 'vertical_down', 'Vertical-Down (Aşağı Yönlü)', 'vertical_up', 'dikey yukarı')
    into standardized canonical codes: 'vertical_down', 'vertical_up', 'hybrid'.
    """
    if not prog:
        return "vertical_down"
    pr = str(prog).strip().lower()
    if "down" in pr or "aşağı" in pr:
        return "vertical_down"
    if "up" in pr or "yukarı" in pr:
        return "vertical_up"
    if "hybrid" in pr or "kombin" in pr:
        return "hybrid"
    return pr

def _strip_aws_filler_suffix(cls_name: str) -> str:
    """
    Strips recognized AWS secondary designator suffixes (e.g. toughness '-1', 
    mixed gas '-M', diffusible hydrogen '-H4/-H8/-H16', '-J', or dot notation '.1')
    without altering primary classification identifiers (e.g., preserves E71T-1 vs E71T-12).
    """
    if not cls_name:
        return ""
    c = cls_name.strip().upper()
    # Strip diffusible hydrogen e.g. H4, H8, H16, R
    c = re.sub(r'-?H[0-9]+R?$', '', c)
    # Strip toughness and shielding gas suffixes: -1, -M, -J, .1
    c = re.sub(r'(-1|-M|-J|\.1)$', '', c)
    return c

def get_ano_from_catalog(classification: Optional[str]) -> Optional[int]:
    if not classification:
        return None
    cls_clean = classification.strip().upper()
    # 1. Exact match
    for f in FILLER_METALS:
        if f.get("classification", "").upper() == cls_clean:
            return f.get("a_no")
    # 2. Targeted suffix-stripped match (e.g., E7018-1 -> E7018)
    base_input = _strip_aws_filler_suffix(cls_clean)
    for f in FILLER_METALS:
        base_cat = _strip_aws_filler_suffix(f.get("classification", "").upper())
        if base_input and base_input == base_cat:
            return f.get("a_no")
    return None

def get_fno_from_catalog(classification: Optional[str]) -> Optional[int]:
    if not classification:
        return None
    cls_clean = classification.strip().upper()
    # 1. Exact match
    for f in FILLER_METALS:
        if f.get("classification", "").upper() == cls_clean:
            return f.get("f_no")
    # 2. Targeted suffix-stripped match (e.g., E7018-1 -> E7018)
    base_input = _strip_aws_filler_suffix(cls_clean)
    for f in FILLER_METALS:
        base_cat = _strip_aws_filler_suffix(f.get("classification", "").upper())
        if base_input and base_input == base_cat:
            return f.get("f_no")
    return None

def generate_audit_remediations(pqr_data: Dict[str, Any], wps_data: Dict[str, Any], audit_items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Analyzes failed/warning audit items and synthesizes standard-based actionable remediation
    guidance along with machine-executable auto-fix patch dictionaries.
    """
    remediations = []
    standard = str(pqr_data.get("standard", "API 1104"))
    
    for item in audit_items:
        if item.get("status") not in ["FAIL", "WARNING"]:
            continue
            
        param = item.get("parameter", "")
        rule = item.get("rule", "")
        details = item.get("details", "")
        
        remedy = ""
        auto_fix = {}
        can_auto_fix = False
        action_title = ""
        
        # 1. SMYS / Base Metal
        if "SMYS" in param or "Malzeme" in param or "Akma" in param:
            pqr_grade = pqr_data.get("base_metal_grade", "X52")
            pqr_smys = pqr_data.get("base_metal_smys_ksi", 52.2)
            remedy = f"WPS temel malzeme kalitesini PQR sınırına (en fazla {pqr_grade} - {pqr_smys} ksi) çekiniz veya yüksek dayanımlı çelik için yeni PQR testi yapınız."
            auto_fix = {"base_metal_grade": pqr_grade, "base_metal_smys_ksi": pqr_smys}
            can_auto_fix = True
            action_title = f"Malzemeyi {pqr_grade} ({pqr_smys} ksi) Olarak Güncelle"

        # 2. Application Method
        elif "Uygulama Yöntemi" in param or "Application Method" in param:
            pqr_app = pqr_data.get("application_method", "manual")
            remedy = f"WPS uygulama yöntemini PQR ile uyumlu hale getiriniz ({pqr_app})."
            auto_fix = {"application_method": pqr_app}
            can_auto_fix = True
            action_title = f"Uygulama Yöntemini {pqr_app.capitalize()} Yap"

        # 3. Welding Process (kaskad uyari ile: proses degisimi dolgu/yon/isi girdisini de etkiler)
        elif "Proses" in param or "Kaynak Yöntemi" in param or "Welding Process" in param:
            pqr_proc = pqr_data.get("welding_process", "SMAW")
            remedy = (
                f"WPS kaynak prosesini PQR kalifikasyon prosesi ({pqr_proc}) ile eşitleyiniz veya yeni proses için bağımsız PQR kalifiye ediniz. "
                f"KASKAD: proses degisimi dolgu metali (F-No/A-No), ilerleme yonu ve isi girdisi araligini da gecersiz kilabilir; bu alanlari da PQR ile esitleyin."
            )
            auto_fix = {"welding_process": pqr_proc}
            can_auto_fix = True
            action_title = f"Prosesi {pqr_proc} Olarak Değiştir (+Dolgu/Yön/Isı Girdisi Kontrol)"

        # 4. Progression
        elif "Kaynak Yönü" in param or "Progression" in param:
            pqr_prog = pqr_data.get("progression", "vertical_down")
            prog_tr = "Aşağı (Downhill)" if "down" in str(pqr_prog).lower() else "Yukarı (Uphill)"
            remedy = f"API 1104 Tablo 1 (5.4.2.9) uyarınca ilerleme yönünü PQR ile eşitleyin ({prog_tr})."
            auto_fix = {"progression": pqr_prog}
            can_auto_fix = True
            action_title = f"İlerleme Yönünü {prog_tr} Yap"

        # 5. Position
        elif "Pozisyon" in param or "Position" in param:
            pqr_pos = normalize_position(pqr_data.get("position", "5G"))
            remedy = f"WPS pozisyonunu PQR tarafından kalifiye edilen pozisyon grubuna (PQR: {pqr_pos}) çekiniz veya tüm pozisyonlar için 6G PQR kalifikasyonu gerçekleştiriniz."
            auto_fix = {"position": pqr_pos}
            can_auto_fix = True
            action_title = f"Pozisyonu {pqr_pos} Olarak Ayarla"

        # 6. Joint Design / Bevel Type
        elif "Ağız" in param or "Joint" in param:
            pqr_jt = pqr_data.get("joint_type", "Single-V")
            remedy = f"WPS kaynak ağzı geometrisini referans PQR ağız tipi ({pqr_jt}) ile eşitleyiniz."
            auto_fix = {"joint_type": pqr_jt}
            can_auto_fix = True
            action_title = f"Kaynak Ağzını '{pqr_jt}' Yap"

        # 7. F-Number / A-Number
        elif "F-No" in param or "F-Number" in param:
            pqr_fno = pqr_data.get("f_no") or (4 if "7018" in str(pqr_data.get("filler_metal_class", "")) else 3)
            remedy = f"ASME QW-404.4 uyarınca F-Number değerini PQR ile eşitleyiniz (F-{pqr_fno})."
            auto_fix = {"f_no": pqr_fno}
            can_auto_fix = True
            action_title = f"F-Number'ı F-{pqr_fno} Olarak Güncelle"

        elif "A-No" in param or "A-Number" in param:
            pqr_ano = pqr_data.get("a_no", 1)
            remedy = f"ASME QW-404.5 uyarınca A-Number kimyasal bileşimini PQR ile eşitleyiniz (A-{pqr_ano})."
            auto_fix = {"a_no": pqr_ano}
            can_auto_fix = True
            action_title = f"A-Number'ı A-{pqr_ano} Olarak Güncelle"

        # 8. Diameter (Mechanized)
        elif "Çap" in param or "Diameter" in param:
            pqr_d = _as_float(pqr_data.get("pipe_od_mm"), 219.1)
            min_d = round(0.5 * pqr_d, 1)
            max_d = round(2.0 * pqr_d, 1) if pqr_d < 323.9 else 9999.0
            remedy = f"API 1104 Tablo 20 (12.5.2.2.d) uyarınca boru çapını [{min_d} - {max_d if max_d < 9000 else 'Sınırsız'} mm] aralığında seçiniz."
            auto_fix = {"pipe_od_mm": pqr_d}
            can_auto_fix = True
            action_title = f"Boru Çapını PQR Çapına ({pqr_d} mm) Çek"

        # 9. Wall Thickness
        elif "Kalınlık" in param or "Thickness" in param or "T İhlali" in param:
            pqr_t = _as_float(pqr_data.get("wall_thickness_mm"), 8.18)
            cat = pqr_data.get("category", "Category I")
            if cat == "Category II":
                remedy = f"API 1104 Kategori II uyarınca et kalınlığını nominal ±%25 [{round(0.75*pqr_t, 2)} - {round(1.25*pqr_t, 2)} mm] aralığına ayarlayınız."
                auto_fix = {"wall_thickness_mm": pqr_t}
            else:
                remedy = f"Et kalınlığını PQR'ın yasal kalifikasyon sınırları dahiline ayarlayınız."
                auto_fix = {"wall_thickness_mm": pqr_t}
            can_auto_fix = True
            action_title = f"Et Kalınlığını {pqr_t} mm Olarak Ayarla"

        # 10. Heat Input
        elif "Isı Girdisi" in param or "Heat Input" in param:
            pqr_hi = _as_float(pqr_data.get("heat_input_kj_mm") or 1.0, 1.0)
            remedy = f"Kaynak akımı, gerilimi veya hızını ayarlayarak ısı girdisini referansın ±%20 aralığına ({round(pqr_hi*0.8, 2)} - {round(pqr_hi*1.2, 2)} kJ/mm) getiriniz."
            auto_fix = {"heat_input_kj_mm": round(pqr_hi, 2)}
            can_auto_fix = True
            action_title = f"Isı Girdisini {round(pqr_hi, 2)} kJ/mm Olarak Uyumla"

        # 11. Burn-Through
        elif "Delinme" in param or "Burn-Through" in param:
            remedy = "Canlı hat cidarının delinmesini önlemek için ısı girdisini 0.65 kJ/mm altına çekiniz ve ince elektrod (max 2.5 mm) veya düşük akımlı paso uygulayınız."
            auto_fix = {"heat_input_kj_mm": 0.60}
            can_auto_fix = True
            action_title = "Isı Girdisini 0.60 kJ/mm Güvenli Seviyeye İndir"

        # 12. Hardness / Temper Bead
        elif "Sertlik" in param or "Temper" in param:
            remedy = "Hızlı soğuma sertliğini 350 HV10 altında tutmak için ana boru ayağına (toe) Temper Bead tavlama pasosunu aktif ediniz ve düşük hidrojenli E7018-1 H4R elektrod seçiniz."
            auto_fix = {"temper_bead": True, "temper_bead_used": True}
            can_auto_fix = True
            action_title = "Temper Bead Tavlama Pasosunu Aktifleştir"

        # 13. ASME Group Number
        elif "Group" in param or "Grup" in param:
            pqr_gr = pqr_data.get("group_number", 1)
            remedy = f"ASME QW-403.5 uyarınca darbe tokluğu gerektiğinde WPS grup numarasını PQR grup numarası (Grup {pqr_gr}) ile eşitleyiniz."
            auto_fix = {"group_number": pqr_gr}
            can_auto_fix = True
            action_title = f"Grup Numarasını Grup {pqr_gr} Olarak Ayarla"

        # 14. Preheat
        elif "Ön Isıtma" in param or "Preheat" in param:
            pqr_pre = _as_float(pqr_data.get("preheat_c"), 20.0)
            if standard.startswith("ASME"):
                safe_pre = max(pqr_pre - 55.0, 20.0)
                remedy = f"ASME QW-406.1 uyarınca ön ısıtma düşüşü en fazla 55°C (100°F) olabilir; WPS ön ısıtmasını en az {safe_pre:.0f}°C yapınız."
                auto_fix = {"preheat_c": safe_pre}
            else:
                remedy = f"API 1104 Madde 5.4.2.9.a uyarınca ön ısıtma PQR değerinin altına düşemez; WPS ön ısıtmasını en az {pqr_pre:.0f}°C yapınız."
                auto_fix = {"preheat_c": pqr_pre}
            can_auto_fix = True
            action_title = f"Ön Isıtmayı {auto_fix['preheat_c']:.0f}°C Seviyesine Çıkar"

        # 15. PWHT
        elif "PWHT" in param or "Gerilim Giderme" in param or "Isıl İşlem" in param:
            pqr_pwht = bool(pqr_data.get("pwht_applied", False))
            remedy = f"Isıl işlem şartını PQR ile eşitleyiniz ({'PWHT Uygulanacak' if pqr_pwht else 'PWHT Yok (As-Welded)'})."
            auto_fix = {"pwht_applied": pqr_pwht}
            can_auto_fix = True
            action_title = f"PWHT Durumunu ({'Uygula' if pqr_pwht else 'Kaldır'}) Eşitle"

        # 16. Clamp Type
        elif "Merkezleme Klempi" in param or "Clamp" in param:
            pqr_clamp = pqr_data.get("lineup_clamp", "internal")
            remedy = f"API 1104 Tablo 20 (12.5.2.2.f) uyarınca merkezleme klempi türünü PQR ile eşitleyiniz ({pqr_clamp})."
            auto_fix = {"lineup_clamp": pqr_clamp, "line_up_clamp": pqr_clamp}
            can_auto_fix = True
            action_title = f"Klemp Tipini '{pqr_clamp}' Olarak Güncelle"

        # 17. Travel Speed
        elif "İlerleme Hızı" in param or "Travel Speed" in param:
            pqr_spd = _as_float(pqr_data.get("travel_speed") or pqr_data.get("travel_speed_mm_min") or 250.0, 250.0)
            remedy = f"API 1104 Tablo 20 (12.5.2.2.i) uyarınca ilerleme hızını PQR referansı ({pqr_spd:.0f} mm/dk) ±%10 aralığında ({pqr_spd*0.9:.0f} - {pqr_spd*1.1:.0f} mm/dk) ayarlayınız."
            auto_fix = {"travel_speed": pqr_spd, "travel_speed_mm_min": pqr_spd}
            can_auto_fix = True
            action_title = f"İlerleme Hızını {pqr_spd:.0f} mm/dk Olarak Ayarla"

        # 18. Backing / Backing Gas
        elif "Altlık" in param or "Backing" in param:
            pqr_bk = bool(pqr_data.get("backing", False))
            remedy = f"Altlık kullanımını PQR şartnamesi ile eşitleyiniz ({'Altlıklı' if pqr_bk else 'Altlıksız'})."
            auto_fix = {"backing": pqr_bk, "backing_used": pqr_bk}
            can_auto_fix = True
            action_title = f"Altlık Durumunu ({'Altlıklı' if pqr_bk else 'Altlıksız'}) Yap"

        # 19. Filler Metal Group (kaskad: dolgu degisimi proses/ilerleme ile tutarli olmali)
        elif "Dolgu Metali" in param or "Filler" in param or "Sarf" in param:
            pqr_fg = pqr_data.get("filler_group", 3)
            pqr_fc = pqr_data.get("filler_metal_class", "E7018")
            pqr_proc = pqr_data.get("welding_process", "SMAW")
            pqr_prog = pqr_data.get("progression", "vertical_down")
            remedy = (
                f"Dolgu metali sınıfını PQR grubu (Grup {pqr_fg} - {pqr_fc}) ile eşitleyiniz. "
                f"KASKAD: {pqr_fc} icin proses {pqr_proc} ve ilerleme {pqr_prog} ile uyumu da dogrulayin "
                f"(orn. selulozik-downhill / bazik-uphill)."
            )
            auto_fix = {"filler_group": pqr_fg, "filler_metal_class": pqr_fc}
            can_auto_fix = True
            action_title = f"Dolgu Metalini {pqr_fc} (Grup {pqr_fg}) Yap"

        # 20. Spiral / HSAW imalat yontemi
        elif "Spiral" in param or "HSAW" in param or "İmalat Yöntemi" in param:
            pqr_m = pqr_data.get("pipe_mfg") or pqr_data.get("pipe_manufacturing") or pqr_data.get("seam_type") or "LSAW"
            remedy = f"Boru imalat yontemini PQR ile esitleyin ({pqr_m}); spiral boru icin helis acisi ve serit genisligi PQR'da ayrica kalifiye edilmelidir."
            auto_fix = {"pipe_mfg": pqr_m}
            can_auto_fix = True
            action_title = f"Boru Imalatini {pqr_m} Yap"

        else:
            remedy = "İlgili parametreyi PQR nitelendirme sınırları içine getiriniz veya yeni bir PQR hazırlayınız."
            auto_fix = {}
            can_auto_fix = False
            action_title = "Parametreyi Gözden Geçir"

        item["remediation"] = remedy
        item["auto_fix_data"] = auto_fix
        item["can_auto_fix"] = can_auto_fix
        item["action_title"] = action_title

        remediations.append({
            "parameter": param,
            "rule": rule,
            "status": item.get("status"),
            "issue": details,
            "remediation": remedy,
            "auto_fix_data": auto_fix,
            "can_auto_fix": can_auto_fix,
            "action_title": action_title
        })

    return remediations

def perform_wps_audit(
    pqr_data: Dict[str, Any], 
    wps_data: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Compares a candidate WPS against reference PQR.
    Returns:
    - Overall status: 'APPROVED' (PASS) or 'REJECTED' (FAIL)
    - List of essential variable audits (each with status, standard clause, details)
    - Qualified range summary table
    """
    standard = pqr_data.get("standard", "API 1104")
    violations = []
    audit_items = []
    qualified_ranges = {}

    # 1. APPLICATION METHOD & AUTOMATION
    pqr_app = _as_str(pqr_data.get("application_method"), "manual").lower()
    wps_app = _as_str(wps_data.get("application_method"), "manual").lower()
    
    if standard.startswith("API"):
        if pqr_app != wps_app:
            msg = f"API 1104 Table 1 (5.4.2.1.b) / Section 12: Uygulama yöntemi değişimi ({pqr_app} -> {wps_app}) Essential Variable ihlalidir. Yeniden kalifikasyon (Requalification) gerekir."
            violations.append(msg)
            audit_items.append({"parameter": "Uygulama Yöntemi (Application Method)", "status": "FAIL", "rule": "API 1104 5.4.2.1.b / 12.5.2.1", "details": msg})
        else:
            audit_items.append({"parameter": "Uygulama Yöntemi (Application Method)", "status": "PASS", "rule": "API 1104 5.4.2.1.b", "details": f"Uygulama yöntemi uyumlu ({wps_app})."})
    else:
        if pqr_app != wps_app:
            msg = f"ASME Section IX QW-401: Uygulama yöntemi değişimi ({pqr_app} -> {wps_app}) prosedür revizyonu veya yeniden kalifikasyon gerektirebilir."
            audit_items.append({"parameter": "Uygulama Yöntemi", "status": "WARNING", "rule": "ASME Sec IX", "details": msg})
        else:
            audit_items.append({"parameter": "Uygulama Yöntemi", "status": "PASS", "rule": "ASME Sec IX", "details": "Uygulama yöntemi aynı."})

    # 1b. REPAIR WELDING (API 1104 Section 10 / ASME repair)
    is_repair = (
        pqr_data.get("manufacturing_type") == "repair_weld"
        or wps_data.get("manufacturing_type") == "repair_weld"
        or pqr_data.get("standard_route") == "section_10"
        or wps_data.get("standard_route") == "section_10"
    )
    if is_repair:
        if standard.startswith("API"):
            p_rt = pqr_data.get("repair_type") or "full_thickness"
            w_rt = wps_data.get("repair_type") or "full_thickness"
            # 10.3.4.2 Type of Repair
            if p_rt != w_rt:
                msg = (f"API 1104 Table 9 (10.3.4.2): Tamir tipi değişimi ({p_rt} -> {w_rt}) Essential Variable ihlalidir. "
                       f"Yalnızca Table 10'daki ikame izinleri (örn. tam kalınlık -> kısmi/kapak) geçerlidir ve WPS her tamir tipi için proses/filler belirtmelidir.")
                violations.append(msg)
                audit_items.append({"parameter": "Tamir Tipi (Repair Type)", "status": "FAIL", "rule": "API 1104 Table 9 (10.3.4.2)", "details": msg})
            else:
                audit_items.append({"parameter": "Tamir Tipi (Repair Type)", "status": "PASS", "rule": "API 1104 Table 9 (10.3.4.2)", "details": f"Tamir tipi uyumlu ({w_rt})."})

            # 10.3.4.1 Method of application (tamir WPS yöntemi) — bölüm 1'de de denetlenir
            if pqr_app != wps_app:
                audit_items.append({"parameter": "Tamir Uygulama Yöntemi (Method of Application)", "status": "FAIL", "rule": "API 1104 Table 9 (10.3.4.1)",
                                    "details": f"Tamir WPS'i uygulama yöntemi değişimi ({pqr_app} -> {wps_app}) Table 9 uyarınca Essential Variable'dır."})
            else:
                audit_items.append({"parameter": "Tamir Uygulama Yöntemi (Method of Application)", "status": "PASS", "rule": "API 1104 Table 9 (10.3.4.1)",
                                    "details": f"Tamir WPS'i uygulama yöntemi uyumlu ({wps_app})."})

            # 10.3.4.3 Multiple vs single bead (Category II)
            if pqr_data.get("category") == "Category II" or wps_data.get("category") == "Category II":
                p_bd = (pqr_data.get("repair_beads") or "multiple")
                w_bd = (wps_data.get("repair_beads") or "multiple")
                if p_bd != w_bd:
                    msg = (f"API 1104 Table 9 (10.3.4.3): Category II tamirde çoklu paso -> tek paso değişimi "
                           f"({p_bd} -> {w_bd}) Essential Variable ihlalidir.")
                    violations.append(msg)
                    audit_items.append({"parameter": "Tamir Paso Biçimi (Multiple/Single Bead)", "status": "FAIL", "rule": "API 1104 Table 9 (10.3.4.3)", "details": msg})
                else:
                    audit_items.append({"parameter": "Tamir Paso Biçimi (Multiple/Single Bead)", "status": "PASS", "rule": "API 1104 Table 9 (10.3.4.3)", "details": f"Paso biçimi uyumlu ({w_bd})."})

            # 10.3.4.4 Location of excavation (partial / cover pass)
            if w_rt in ("internal_partial", "external_partial", "cover_pass"):
                p_lc = pqr_data.get("excavation_location") or "centerline"
                w_lc = wps_data.get("excavation_location") or "centerline"
                if p_lc != w_lc:
                    msg = (f"API 1104 Table 9 (10.3.4.4): Kısmi/kapak tamirde kazı yeri değişimi "
                           f"({p_lc} -> {w_lc}) Essential Variable ihlalidir.")
                    violations.append(msg)
                    audit_items.append({"parameter": "Kazı Yeri (Excavation Location)", "status": "FAIL", "rule": "API 1104 Table 9 (10.3.4.4)", "details": msg})

            # 10.3.4.5 Bevel angle ±25%
            p_bv = pqr_data.get("bevel_angle")
            w_bv = wps_data.get("bevel_angle")
            try:
                if p_bv is not None and w_bv is not None and float(p_bv) > 0:
                    if abs(float(w_bv) - float(p_bv)) > 0.25 * float(p_bv):
                        msg = (f"API 1104 Table 9 (10.3.4.5): Pah açısı değişimi ±%25 sınırını aşmıştır "
                               f"({p_bv}° -> {w_bv}°). Essential Variable ihlalidir.")
                        violations.append(msg)
                        audit_items.append({"parameter": "Pah Açısı (Bevel Angle)", "status": "FAIL", "rule": "API 1104 Table 9 (10.3.4.5)", "details": msg})
            except (ValueError, TypeError):
                audit_items.append({
                    "parameter": "Pah Açısı (Bevel Angle)", "status": "WARNING", "rule": "API 1104 Table 9 (10.3.4.5)",
                    "details": f"Pah açısı verisi geçersiz (sayısal değil): {pqr_data.get('bevel_angle')!r} -> {wps_data.get('bevel_angle')!r}. Denetim yapılamadı."
                })

            # 10.2.6.2 Minimum repair area length (50 mm)
            w_len = wps_data.get("repair_area_length_mm")
            try:
                if w_len is not None and float(w_len) < 50.0:
                    msg = f"API 1104 10.2.6.2: Tamir alanı uzunluğu ({w_len} mm), asgari 50 mm (2 in.) sınırının altındadır."
                    violations.append(msg)
                    audit_items.append({"parameter": "Tamir Alanı Uzunluğu", "status": "FAIL", "rule": "API 1104 10.2.6.2", "details": msg})
            except (ValueError, TypeError):
                audit_items.append({
                    "parameter": "Tamir Alanı Uzunluğu", "status": "WARNING", "rule": "API 1104 10.2.6.2",
                    "details": f"Tamir alanı uzunluğu verisi geçersiz (sayısal değil): {wps_data.get('repair_area_length_mm')!r}. Denetim yapılamadı."
                })

            # Bilgilendirme: Table 11 kuponları + Not 1/2
            audit_items.append({
                "parameter": "Tamir Kuponları (Table 11)",
                "status": "PASS",
                "rule": "API 1104 Table 11",
                "details": "Tamir tipine göre çekme/eğme (ince) veya çekme/yan eğme (kalın) kuponları Table 11'den hesaplanır; sertlik ve/veya Charpy orijinal kaynakta yapıldıysa tamirde de zorunludur."
            })
        else:
            # ASME Section IX: ayrı tamir WPS kalifikasyonu yok; uyarı + QW-409 / referans kod
            audit_items.append({
                "parameter": "Tamir Kaynağı (ASME)",
                "status": "WARNING",
                "rule": "ASME Sec IX QW-409 / Referans Kod",
                "details": "ASME Section IX'te ayrı bir tamir WPS kalifikasyonu yoktur; tamir, mevcut nitelikli WPS ve referans kod (örn. ASME B31.3) ile yapılır. Uygulama yöntemine bağlı QW-409 değişkenleri (polarite/akım/transfer modu) ve referans kodun onay, NDT ve tekrar-tamir şartları kontrol edilmelidir."
            })

    # 1c. SOUR SERVICE (NACE MR0175 / ISO 15156 & NACE MR0103)
    _service = str(wps_data.get("service_condition") or pqr_data.get("service_condition") or "").lower()
    is_sour = any(k in _service for k in ["sour", "nace", "eksi", "h2s", "mr0175", "mr0103"])
    if is_sour:
        _filler_cls = (wps_data.get("filler_metal_class")
                       or pqr_data.get("filler_metal_class")
                       or wps_data.get("filler_metal")
                       or pqr_data.get("filler_metal") or "")
        _meta = get_filler_safety_meta(_filler_cls)
        _ni = _meta.get("nickel_pct")
        _aust = bool(_meta.get("austenitic"))
        # Nikel sınırı: karbon / az alaşımlı çelik kaynak metalinde <= %1.0 (SSC önleme)
        if _ni is not None and (not _aust) and float(_ni) > 1.0:
            msg = (f"NACE MR0175 / ISO 15156 (A.2.1.4) / MR0103: Ekşi serviste karbon/az alaşımlı çelik kaynak metalinde "
                   f"Nikel oranı ({_ni}%) %1.0 sınırını aşmaktadır. SSC (Sülfür Gerilimli Korozyon Çatlaması) riski nedeniyle FAIL.")
            violations.append(msg)
            audit_items.append({"parameter": "NACE Nikel Sınırı (Ni <= %1.0)", "status": "FAIL", "rule": "NACE MR0175 A.2.1.4 / MR0103", "details": msg})
        else:
            audit_items.append({"parameter": "NACE Nikel Sınırı (Ni <= %1.0)", "status": "PASS", "rule": "NACE MR0175 A.2.1.4 / MR0103",
                                "details": (f"Ostenitik paslanmaz ({_filler_cls}): Ni yüksek ancak MR0175 kapsamında sertlik sınırıyla değerlendirilir."
                                            if _aust else f"Nikel oranı ({_ni if _ni is not None else 'tanımsız'}%) <= %1.0 veya uygulanamaz.")})
        # Difüze hidrojen sınıfı: H4/H4R (<=4 ml/100g) tercih/zorunlu
        _hd = (wps_data.get("hydrogen_designation") or pqr_data.get("hydrogen_designation")
               or _meta.get("hydrogen_designation"))
        # Marka model adında H4R geçiyorsa H4 kabul
        _model = str(wps_data.get("selected_model") or "").upper()
        if "H4" in _model:
            _hd = "H4"
        if _hd in ("H4", "H4R"):
            audit_items.append({"parameter": "NACE Difüze Hidrojen (H4/H4R)", "status": "PASS", "rule": "NACE MR0175 / ISO 15156",
                                "details": f"Difüze hidrojen sınıfı {_hd} (<= 4 ml/100 g) ekşi servis için uygundur."})
        else:
            msg = (f"NACE MR0175 / ISO 15156 & MR0103: Ekşi serviste ultra düşük hidrojenli elektrot (H4/H4R, <= 4 ml/100 g) "
                   f"zorunludur. Seçilen sarf malzemesi hidrojen sınıfı: {_hd or 'tanımsız'}.")
            violations.append(msg)
            audit_items.append({"parameter": "NACE Difüze Hidrojen (H4/H4R)", "status": "FAIL", "rule": "NACE MR0175 / ISO 15156", "details": msg})
        # Sertlik: <= 250 HV10 (sour service)
        audit_items.append({"parameter": "NACE Sertlik Sınırı (<= 250 HV10)", "status": "WARNING", "rule": "NACE MR0175 / ISO 15156",
                            "details": "Ekşi serviste kaynak metali ve HAZ maks. sertliği 250 HV10 (rafineri MR0103'te 200-248 HV) ile sınırlandırılmalıdır; PQR sertlik taraması ile teyit edilmelidir."})

    # 2. WELDING PROCESS
    pqr_process = _as_str(pqr_data.get("welding_process"), "").upper()
    wps_process = _as_str(wps_data.get("welding_process"), "").upper()
    if pqr_process != wps_process:
        msg = f"Kaynak Yöntemi Değişimi ({pqr_process} -> {wps_process}) temel Essential Variable ihlalidir! Prosedür derhal reddedilir."
        violations.append(msg)
        audit_items.append({"parameter": "Kaynak Yöntemi (Welding Process)", "status": "FAIL", "rule": "API 1104 5.4.2.1.a / ASME QW-401", "details": msg})
    else:
        audit_items.append({"parameter": "Kaynak Yöntemi (Welding Process)", "status": "PASS", "rule": "API 1104 5.4.2.1.a / ASME QW-401", "details": f"Kaynak prosesi ({wps_process}) PQR ile tam eşleşiyor."})

    # 3. BASE METAL EVALUATION
    if standard.startswith("API"):
        pqr_smys = _as_float(pqr_data.get("base_metal_smys_ksi"), 42.0)
        wps_smys = _as_float(wps_data.get("base_metal_smys_ksi"), 42.0)
        pqr_grade = pqr_data.get("base_metal_grade", "X42")
        wps_grade = wps_data.get("base_metal_grade", "X42")

        if wps_smys > pqr_smys:
            msg = (
                f"API 1104 22. Baskı Table 1 (5.4.2.2.a): WPS malzeme nominal akma dayanımı "
                f"({wps_grade} - {wps_smys} ksi), PQR'da nitelendirilen temel malzeme dayanımından "
                f"({pqr_grade} - {pqr_smys} ksi) yüksektir! Yeniden yeterlilik (Requalification) zorunludur."
            )
            violations.append(msg)
            audit_items.append({"parameter": "Ana Malzeme Kalitesi (SMYS)", "status": "FAIL", "rule": "API 1104 5.4.2.2.a", "details": msg})
        else:
            audit_items.append({"parameter": "Ana Malzeme Kalitesi (SMYS)", "status": "PASS", "rule": "API 1104 5.4.2.2.a", "details": f"WPS malzemesi ({wps_grade}), PQR kalifikasyon sınırı (<= {pqr_grade}) içindedir."})
        qualified_ranges["base_metal"] = f"Nominal SMYS <= {pqr_smys} ksi ({pqr_grade} ve daha düşük kaliteler)"
    else:
        p_eval = evaluate_asme_p_number_scope(
            pqr_p_no=pqr_data.get("p_number", 1),
            pqr_group_no=pqr_data.get("group_number", 1),
            wps_p_no=wps_data.get("p_number", 1),
            wps_group_no=wps_data.get("group_number", 1),
            impact_testing_required=wps_data.get("impact_required", False)
        )
        if not p_eval["is_compliant"]:
            violations.append(p_eval["details"])
            audit_items.append({"parameter": "ASME P-Number / Group-Number", "status": "FAIL", "rule": "QW-424 / QW-403.5", "details": p_eval["details"]})
        else:
            audit_items.append({"parameter": "ASME P-Number / Group-Number", "status": "PASS", "rule": "QW-424 / QW-403.5", "details": p_eval["details"]})
        qualified_ranges["base_metal"] = f"P-No {pqr_data.get('p_number', 1)} Gr. {pqr_data.get('group_number', 1)}"

    # 4. WALL THICKNESS EVALUATION
    pqr_t = _as_float(pqr_data.get("wall_thickness_mm"), 10.0)
    wps_t = _as_float(wps_data.get("wall_thickness_mm"), 10.0)
    
    if standard.startswith("API"):
        category = pqr_data.get("category", "Category I")
        std_route = pqr_data.get("standard_route", "section_5")
        if category == "Annex B":
            std_route = "annex_b"
        t_range_info = get_api1104_qualified_thickness_range(
            tested_t_mm=pqr_t, 
            category=category,
            application_method=pqr_app,
            standard_route=std_route
        )
        t_min = t_range_info["t_min_mm"]
        t_max = t_range_info["t_max_mm"]
        qualified_ranges["wall_thickness"] = t_range_info["display_range"]

        is_t_ok = (wps_t >= t_min) if t_range_info["is_unlimited"] else (t_min <= wps_t <= t_max)
        if not is_t_ok:
            msg = (
                f"Et Kalınlığı Kapsama İhlali: WPS et kalınlığı ({wps_t} mm), PQR ({pqr_t} mm, {category}, {std_route}) "
                f"yasal kapsam alanı olan [{t_range_info['display_range']}] sınırlarının dışındadır! "
                f"Referans Kural: {t_range_info['rule_basis']}"
            )
            violations.append(msg)
            audit_items.append({"parameter": "Et Kalınlığı Kapsamı (Wall Thickness Range)", "status": "FAIL", "rule": "API 1104 Table 1 / Table 20 / Table B.1", "details": msg})
        else:
            audit_items.append({"parameter": "Et Kalınlığı Kapsamı (Wall Thickness Range)", "status": "PASS", "rule": "API 1104 Table 1 / Table 20 / Table B.1", "details": f"WPS kalınlığı ({wps_t} mm) yasal aralıkta ({t_range_info['display_range']})."})

        # Annex B In-Service Specific Burn-Through & Hardness Evaluation
        if std_route == "annex_b":
            wps_hi = wps_data.get("heat_input_kj_mm") or 0.95
            # Annex B parametreleri WPS/PQR verisinden al
            flow_rate = wps_data.get("flow_rate_m3s") or pqr_data.get("flow_rate_m3s")
            pressure = wps_data.get("pressure_bar") or pqr_data.get("pressure_bar")
            fluid = (wps_data.get("fluid_type") or pqr_data.get("fluid_type") or "gas")
            bt_eval = evaluate_annex_b_burn_through(
                wps_t, wps_hi,
                flow_rate_m3s=flow_rate,
                pressure_bar=pressure,
                fluid_type=fluid
            )
            if bt_eval["risk_level"] == "CRITICAL_BURN_THROUGH_RISK":
                violations.append(bt_eval["warning"])
                audit_items.append({"parameter": "Annex B Delinme Riski (Burn-Through)", "status": "FAIL", "rule": "API 1104 Annex B B.1", "details": bt_eval["warning"]})
            else:
                audit_items.append({"parameter": "Annex B Delinme Riski (Burn-Through)", "status": "PASS", "rule": "API 1104 Annex B B.1", "details": f"Kalan et kalınlığı ({wps_t} mm) için delinme riski emniyetli seviyede ({bt_eval['risk_level']})."})
            
            # API 1104 Tablo B.4 hesaplı sertlik değerlendirmesi (te = (2·ts + ta)/3, 2B interpolasyon)
            _ce = _as_float(pqr_data.get("ce_iiw"))
            _ce_source = "PQR kaydı (ce_iiw)"
            if _ce is None:
                _bm = str(pqr_data.get("base_metal_1") or pqr_data.get("base_metal") or "")
                try:
                    _ce = get_material_metallurgy(_bm).get("ce_iiw")
                    _ce_source = f"malzeme kataloğu ({_bm or 'varsayılan'})"
                except (TypeError, ValueError):
                    _ce = None
            _ta = _as_float(wps_data.get("fitting_thickness_mm") or pqr_data.get("fitting_thickness_mm"))
            if _ta is None:
                _ta, _ta_note = wps_t, "ataşman kalınlığı verilmedi; boru kalınlığı kullanıldı"
            else:
                _ta_note = "ataşman (fitting) kalınlığı"
            _filler = str(wps_data.get("filler_metal_class") or pqr_data.get("filler_metal_class") or "").upper()
            _is_lohi = any(k in _filler for k in ("7018", "8018", "9018", "E71T-1", "ER70S", "ER80S"))
            _proc_type = "low_hydrogen_4ml" if _is_lohi else "any_process"
            _proc_note = "düşük hidrojen varsayımı (H≤4 ml/100g)" if _is_lohi else "muhafazakar satır (any_process)"
            _b4 = None
            if _ce is not None:
                try:
                    _b4 = evaluate_annex_b_hardness_detail(wps_t, _ta, float(_ce), _proc_type)
                except (TypeError, ValueError):
                    _b4 = None
            if _b4 is None:
                audit_items.append({
                    "parameter": "Annex B Sertlik (Table B.4)",
                    "status": "WARNING",
                    "rule": "API 1104 Annex B B.2.5.4.3 / Table B.4",
                    "details": "Tablo B.4 hesabı için karbon eşdeğeri (CE_IIW) bulunamadı; sertlik saha ölçümüyle doğrulanmalıdır.",
                })
            else:
                _hv = _b4["max_hardness_hv10"]
                qualified_ranges["annex_b_hardness"] = (
                    f"Tablo B.4 izin verilen maks. {_hv} HV10 (te={_b4['te_mm']} mm, CE={_b4['ce_iiw']})"
                )
                if _b4["is_clamped"]:
                    audit_items.append({
                        "parameter": "Annex B Sertlik (Table B.4)",
                        "status": "WARNING",
                        "rule": "API 1104 Annex B B.2.5.4.3 / Table B.4",
                        "details": (
                            f"te={_b4['te_mm']} mm / CE={_b4['ce_iiw']} tablo aralığı dışında; sınır değere "
                            f"kısıtlandı ({'; '.join(_b4['warnings'])}). Hesaplanan maks. {_hv} HV10 saha "
                            "sertlik ölçümüyle teyit edilmelidir."
                        ),
                    })
                else:
                    audit_items.append({
                        "parameter": "Annex B Sertlik (Table B.4)",
                        "status": "PASS",
                        "rule": "API 1104 Annex B B.2.5.4.3 / Table B.4",
                        "details": (
                            f"Tablo B.4 izin verilen maks. sertlik {_hv} HV10 "
                            f"(te={_b4['te_mm']} mm, CE={_b4['ce_iiw']} [{_ce_source}], {_ta_note}, {_proc_note}). "
                            "Akışkan basıncı/debisi ve soğuma hızı sahada izlenmeli; sertlik ve temper bead "
                            "saha deneme kaynağında teyit edilmelidir."
                        ),
                    })
                if not _b4["sour_service_compliant"]:
                    audit_items.append({
                        "parameter": "Annex B Sour Servis Sertlik Uyarısı",
                        "status": "WARNING",
                        "rule": "NACE MR0175 / ISO 15156 (Tablo B.4 sour için governing standard'a atıf yapar)",
                        "details": (
                            f"Hesaplanan {_hv} HV10, sour servis 250 HV10 sınırını aşıyor. "
                            "Ekşi servis uygulamalarında governing standarda göre değerlendirme zorunludur."
                        ),
                    })
    else:
        pqr_proc = pqr_data.get("welding_process", "SMAW")
        side_sub = bool(pqr_data.get("side_bend_substitution", False))
        dep_t = pqr_data.get("deposit_thickness_t_mm")
        pqr_passes = pqr_data.get("passes", [])
        pqr_single_pass_over_13 = bool(
            (isinstance(pqr_passes, list) and any(isinstance(p, dict) and p.get("layer_thickness_mm", 0.0) > 13.0 for p in pqr_passes))
            or (dep_t is not None and float(dep_t) > 13.0)
        )
        asme_range = get_asme_test_specimens_and_range(
            coupon_thickness_t_mm=pqr_t,
            welding_process=pqr_proc,
            side_bend_substitution=side_sub,
            deposit_thickness_t_mm=dep_t,
            impact_testing_required=wps_data.get("impact_required", False),
            single_pass_over_13mm=pqr_single_pass_over_13
        )
        t_min = asme_range["qualified_thickness_range"]["min_base_metal_mm"]
        t_max = asme_range["qualified_thickness_range"]["max_base_metal_mm"]
        qualified_ranges["wall_thickness"] = asme_range["qualified_thickness_range"]["display"]

        if not (t_min <= wps_t <= t_max):
            msg = f"ASME Section IX Table QW-451.1 İhlali: WPS kalınlığı ({wps_t} mm) izin verilen [{t_min} - {t_max} mm] aralığı dışındadır."
            violations.append(msg)
            audit_items.append({"parameter": "ASME Et Kalınlığı", "status": "FAIL", "rule": "QW-451.1", "details": msg})
        else:
            audit_items.append({"parameter": "ASME Et Kalınlığı", "status": "PASS", "rule": "QW-451.1", "details": f"WPS kalınlığı ({wps_t} mm) uygundur."})

        # QW-403.9: Tek paso > 13 mm bir İHLAL DEĞİLDİR; nitelenen maks. temel metal 1.1T ile sınırlanır.
        wps_passes = wps_data.get("passes", [])
        if pqr_single_pass_over_13:
            cap_11t = round(1.1 * pqr_t, 2)
            if wps_t > cap_11t:
                msg = (f"ASME QW-403.9: PQR'da tek pasoda > 13 mm birikinti nedeniyle nitelenen maksimum temel metal kalınlığı "
                       f"2T yerine 1.1T = {cap_11t} mm'dir. WPS kalınlığı ({wps_t} mm) bu sınırı aşmaktadır!")
                violations.append(msg)
                audit_items.append({"parameter": "Tek Paso Kalınlık Sınırı (QW-403.9)", "status": "FAIL", "rule": "ASME QW-403.9", "details": msg})
            else:
                audit_items.append({"parameter": "Tek Paso Kalınlık Sınırı (QW-403.9)", "status": "PASS", "rule": "ASME QW-403.9",
                                    "details": f"Tek paso > 13 mm: nitelenen maks. temel metal 1.1T = {cap_11t} mm; WPS kalınlığı ({wps_t} mm) uygundur."})
        elif isinstance(wps_passes, list) and any(isinstance(p, dict) and p.get("layer_thickness_mm", 0.0) > 13.0 for p in wps_passes):
            audit_items.append({"parameter": "Tek Paso Kalınlık Sınırı (QW-403.9)", "status": "WARNING", "rule": "ASME QW-403.9",
                                "details": "WPS'te tek pasoda > 13 mm birikinti var; bu durumda nitelenen maks. temel metal 1.1T ile sınırlanır (ihlal değildir)."})
        else:
            audit_items.append({"parameter": "Tek Paso Kalınlık Sınırı (QW-403.9)", "status": "PASS", "rule": "ASME QW-403.9 / QW-451.1 Not 3", "details": "Tüm pasoların birikinti kalınlığı <= 13 mm (QW-403.9'a uygun)."})

    # 5. PIPE DIAMETER (OD) EVALUATION (CRITICAL RULE ROUTING)
    is_plate = (pqr_data.get("product_form") == "plate" or wps_data.get("product_form") == "plate")
    pqr_d = pqr_data.get("pipe_od_mm", 219.1)
    wps_d = wps_data.get("pipe_od_mm", 219.1)

    if is_plate:
        audit_items.append({
            "parameter": "Boru Dış Çapı (Pipe OD)",
            "status": "PASS",
            "rule": "N/A (Plaka)",
            "details": "Plaka kaynağı — boru çapı uygulanamaz (N/A)."
        })
        qualified_ranges["pipe_diameter"] = "Uygulanamaz (Plaka Geometrisi)"
    elif standard.startswith("API"):
        std_route = pqr_data.get("standard_route", "section_5")
        d_range_info = get_api1104_qualified_diameter_range(
            tested_d_mm=pqr_d,
            application_method=pqr_app,
            standard_route=std_route
        )
        qualified_ranges["pipe_diameter"] = d_range_info["display_range"]

        if d_range_info["is_essential"]:
            d_min = d_range_info["d_min_mm"]
            d_max = d_range_info["d_max_mm"]
            is_d_ok = (wps_d >= d_min) if d_max is None else (d_min <= wps_d <= d_max)
            if not is_d_ok:
                msg = (
                    f"Boru Çapı Kapsama İhlali: Uygulama yöntemi ({pqr_app}) / {std_route} için boru çapı Essential Variable'dır. "
                    f"WPS çapı ({wps_d} mm), izin verilen [{d_range_info['display_range']}] aralığı dışındadır! "
                    f"Referans: {d_range_info['rule_basis']}"
                )
                violations.append(msg)
                audit_items.append({"parameter": "Boru Dış Çapı (Pipe OD)", "status": "FAIL", "rule": "API 1104 Table 20 / Table A.1", "details": msg})
            else:
                audit_items.append({"parameter": "Boru Dış Çapı (Pipe OD)", "status": "PASS", "rule": "API 1104 Table 20 / Table A.1", "details": f"WPS çapı ({wps_d} mm) yasal aralıkta ({d_range_info['display_range']})."})
        else:
            audit_items.append({
                "parameter": "Boru Dış Çapı (Pipe OD)", 
                "status": "PASS", 
                "rule": "API 1104 Section 5.4.2", 
                "details": f"WPS Çapı ({wps_d} mm) - Section 5 Manuel/Yarı-Otomatik prosedür kalifikasyonunda çap Essential Variable DEĞİLDİR; tüm çaplar nitelendirilmiştir."
            })
    else:
        # In ASME Section IX groove weld procedure, diameter is not an essential variable (all diameters qualified)
        audit_items.append({
            "parameter": "Boru Dış Çapı",
            "status": "PASS",
            "rule": "ASME Section IX QW-451",
            "details": f"ASME Sec. IX alın kaynaklarında prosedür için boru çapı Essential Variable değildir. Tüm boru çapları nitelendirilmiştir."
        })
        qualified_ranges["pipe_diameter"] = "Tüm Çaplar (All Diameters)"

    # 6. WELDING POSITION & PROGRESSION
    pqr_pos = normalize_position(pqr_data.get("position", "5G"))
    wps_pos = normalize_position(wps_data.get("position", "5G"))
    pqr_prog = normalize_progression(pqr_data.get("progression", "vertical_down"))
    wps_prog = normalize_progression(wps_data.get("progression", "vertical_down"))
    impact_req = bool(wps_data.get("impact_required", False) or pqr_data.get("category") in ["Category II", "Toughness Required"])

    if standard.startswith("API"):
        if "1G" in pqr_pos and ("5G" in wps_pos or "6G" in wps_pos or "2G" in wps_pos):
            msg = "API 1104 Table 1 (5.4.2.5): Döner pozisyondan (1G Roll) sabit pozisyona (Fixed) geçiş Essential Variable ihlalidir. Sabit pozisyon testi gereklidir."
            violations.append(msg)
            audit_items.append({"parameter": "Kaynak Pozisyonu (5.4.2.5 Roll vs Fixed)", "status": "FAIL", "rule": "API 1104 5.4.2.5", "details": msg})
        else:
            fixed_note = " (Fixed 5G döner 1G pozisyonunu kalifiye eder)" if ("5G" in pqr_pos and "1G" in wps_pos) else ""
            audit_items.append({"parameter": "Kaynak Pozisyonu (5.4.2.5 Roll vs Fixed)", "status": "PASS", "rule": "API 1104 5.4.2.5", "details": f"Pozisyon uygun ({wps_pos}){fixed_note}."})

        # Progression check (Vertical-down vs Vertical-up vs Hybrid)
        is_hybrid_ok = (pqr_prog == wps_prog) or (pqr_prog in ["hybrid", "combination"] and wps_prog in ["hybrid", "combination"])
        if not is_hybrid_ok and pqr_prog != wps_prog:
            msg = f"API 1104 Table 1 (5.4.2.9): Kaynak yönü değişimi ({pqr_prog} -> {wps_prog}) Essential Variable ihlalidir! Requalification gerekir."
            violations.append(msg)
            audit_items.append({"parameter": "Kaynak Yönü (Progression)", "status": "FAIL", "rule": "API 1104 5.4.2.9", "details": msg})
        else:
            audit_items.append({"parameter": "Kaynak Yönü (Progression)", "status": "PASS", "rule": "API 1104 5.4.2.9", "details": f"İlerleme yönü uyumlu ({wps_prog})."})
    else:
        # 1. Base Essential Variable: Table QW-461.9 groove weld position matrix
        allowed_pos = ASME_POSITION_MATRIX_GROOVE.get(pqr_pos, [pqr_pos])
        is_base_pos_qualified = (wps_pos in allowed_pos or ("ALL" in allowed_pos and wps_pos != "6GR"))

        # Special Rule: 6GR (Restricted Ring for T-, K-, Y-joints) requires 6GR test coupon per QW-461.9 / AWS D1.1
        if wps_pos == "6GR" and pqr_pos != "6GR":
            is_base_pos_qualified = False

        if not is_base_pos_qualified:
            if wps_pos == "6GR":
                msg = "ASME Section IX Table QW-461.9 / AWS D1.1: 6GR pozisyonu (Kısıtlama Halkalı / Restriction Ring) standart 6G PQR ile kalifiye edilemez! T-, K-, Y-bağlantıları için 6GR test kuponu zorunludur."
            else:
                msg = (
                    f"ASME Section IX Table QW-461.9: PQR test pozisyonu ({pqr_pos}), WPS pozisyonunu ({wps_pos}) kapsamaz! "
                    f"(İzin verilen pozisyonlar: {allowed_pos}). Not: 5G pozisyonu yatay (2G) oluk kaynağını kalifiye etmez."
                )
            violations.append(msg)
            audit_items.append({"parameter": "ASME Kaynak Pozisyonu", "status": "FAIL", "rule": "ASME QW-461.9", "details": msg})
        else:
            audit_items.append({"parameter": "ASME Kaynak Pozisyonu", "status": "PASS", "rule": "ASME QW-405.1 / QW-461.9", "details": f"PQR {pqr_pos} pozisyonu WPS {wps_pos} pozisyonunu kalifiye eder."})

        # 2. Supplementary Essential Variable: QW-405.2 (when notch toughness / CVN is required)
        if impact_req:
            pqr_prog_clean = str(pqr_prog).lower()
            wps_prog_clean = str(wps_prog).lower()
            is_pqr_uphill = "up" in pqr_prog_clean or "dikey yukarı" in pqr_prog_clean
            is_wps_uphill = "up" in wps_prog_clean or "dikey yukarı" in wps_prog_clean

            if (not is_pqr_uphill) and is_wps_uphill and wps_pos in ["3G", "5G", "6G"]:
                msg = (
                    f"ASME Section IX QW-405.2 (Supplementary Essential Variable): Darbe tokluğu (CVN) gerektiğinde, "
                    f"dikey yukarı ilerlemeye geçiş ({pqr_prog} -> {wps_prog}) veya {wps_pos} dikey yukarı pozisyonu ilavesi "
                    f"PQR yeterlilik testi gerektirir!"
                )
                violations.append(msg)
                audit_items.append({"parameter": "ASME Kaynak Pozisyonu (QW-405.2 CVN)", "status": "FAIL", "rule": "ASME QW-405.2", "details": msg})
            elif pqr_pos != wps_pos:
                if is_pqr_uphill and is_base_pos_qualified:
                    details_msg = (
                        f"ASME QW-405.2: PQR dikey yukarı ({pqr_pos} uphill) testi, QW-405.2 ve Tablo QW-461.9 uyarınca "
                        f"{wps_pos} pozisyonunu kapsar. (Not: Proje spesifikasyonunda ilave tokluk testi istenebilir)."
                    )
                    audit_items.append({"parameter": "ASME Kaynak Pozisyonu (QW-405.2 CVN)", "status": "PASS", "rule": "ASME QW-405.2 / QW-461.9", "details": details_msg})
                else:
                    msg = (
                        f"ASME Section IX QW-405.2: Darbe tokluğu şartında ({pqr_pos} -> {wps_pos}) "
                        f"pozisyon değişimi Supplementary Essential Variable ihlalidir!"
                    )
                    violations.append(msg)
                    audit_items.append({"parameter": "ASME Kaynak Pozisyonu (QW-405.2 CVN)", "status": "FAIL", "rule": "ASME QW-405.2", "details": msg})
            else:
                audit_items.append({"parameter": "ASME Kaynak Pozisyonu (QW-405.2 CVN)", "status": "PASS", "rule": "ASME QW-405.2", "details": f"Tokluk şartı altında pozisyon ({wps_pos}) uyumludur."})

        # ASME Progression (QW-405.1 & QW-405.3)
        # QW-405.3 exception strictly requires that the root pass is backgouged to sound metal
        # and welded from both sides. Backing alone does NOT exempt general downhill to uphill pass progression change.
        # QW-405.3 muafiyeti aday WPS'in kökünün oyulmasına bağlıdır; PQR'daki bayrak tek başına yetmez.
        has_root_backgouge = bool(wps_data.get("backgouged_root"))
        pqr_backgouged_only = bool(pqr_data.get("backgouged_root")) and not has_root_backgouge
        if pqr_prog != wps_prog:
            if has_root_backgouge:
                details_text = "ASME QW-405.3 İstisnası: Kök paso arkadan oyulup sağlam metale kaynaklandığından (backgouged to sound metal) kök yön muafiyeti geçerlidir."
                audit_items.append({"parameter": "Kaynak Yönü", "status": "PASS", "rule": "ASME QW-405.1 / QW-405.3", "details": details_text})
            else:
                backing_note = " (Not: Altlık [backing] varlığı tek başına genel dolgu/kapak pasolarında yön değişimini muaf kılmaz; kök sağlam metale kadar oyulmalıdır [QW-405.3])." if (wps_data.get("backing_used") or pqr_data.get("backing_used") or wps_data.get("backing") or pqr_data.get("backing")) else ""
                qw4053_note = " (PQR'da kök oyulmuş olsa bile aday WPS'te backgouged_root belirtilmediğinden QW-405.3 muafiyeti uygulanamaz.)" if pqr_backgouged_only else ""
                msg = f"ASME Sec IX QW-405.1: Dikey kaynakta yön değişimi ({pqr_prog} -> {wps_prog}) Essential Variable ihlalidir!{backing_note}{qw4053_note}"
                violations.append(msg)
                audit_items.append({"parameter": "Kaynak Yönü", "status": "FAIL", "rule": "ASME QW-405.1", "details": msg})
        else:
            audit_items.append({"parameter": "Kaynak Yönü", "status": "PASS", "rule": "ASME QW-405.1", "details": "Kaynak yönü uyumlu."})

    # 7. FILLER METAL & CLASSIFICATION & A-NUMBER
    pqr_filler = pqr_data.get("filler_metal_class", "E7018")
    wps_filler = wps_data.get("filler_metal_class", "E7018")
    pqr_fg = pqr_data.get("filler_group", 3)
    wps_fg = wps_data.get("filler_group", 3)

    if standard.startswith("API"):
        is_cat2 = pqr_data.get("category") == "Category II"
        smys_high = pqr_data.get("base_metal_smys_ksi", 42.0) >= 65.0
        
        if is_cat2 or smys_high:
            # Classification matching with -1 toughness suffix exemption
            is_toughness_suffix_ok = (pqr_filler == "E7018" and wps_filler == "E7018-1") or (pqr_filler == wps_filler)
            if not is_toughness_suffix_ok:
                reason = "Category II sertlik/tokluk şartı" if is_cat2 else "SMYS >= X65 yüksek mukavemet"
                msg = f"API 1104 Table 1 (5.4.2.6.c/h): {reason} altında sarf malzeme AWS klasifikasyonu değişimi ({pqr_filler} -> {wps_filler}) Essential Variable ihlalidir!"
                violations.append(msg)
                audit_items.append({"parameter": "Sarf Malzeme Klasifikasyonu", "status": "FAIL", "rule": "API 1104 5.4.2.6.c/h", "details": msg})
            else:
                desc = f"AWS Klasifikasyonu ({wps_filler}) uyumlu." if pqr_filler == wps_filler else f"API 1104 §5.4.2.6.h İstisnası: {pqr_filler} üzerine -1 tokluk eki ({wps_filler}) nitelendirilmiş kabul edilir."
                audit_items.append({"parameter": "Sarf Malzeme Klasifikasyonu", "status": "PASS", "rule": "API 1104 5.4.2.6", "details": desc})
        else:
            # Grouping change (Table 2)
            if pqr_fg != wps_fg:
                msg = f"API 1104 Table 1 (5.4.2.6.a): SMYS < X65 için Table 2 Sarf Malzeme Grubu değişimi (Grup {pqr_fg} -> Grup {wps_fg}) Essential Variable ihlalidir!"
                violations.append(msg)
                audit_items.append({"parameter": "Sarf Malzeme Grubu", "status": "FAIL", "rule": "API 1104 5.4.2.6.a", "details": msg})
            else:
                audit_items.append({"parameter": "Sarf Malzeme Grubu", "status": "PASS", "rule": "API 1104 5.4.2.6.a", "details": f"Table 2 Sarf Malzeme Grubu ({wps_fg}) uyumlu."})
    else:
        pqr_fno = pqr_data.get("f_number") or get_fno_from_catalog(pqr_filler)
        wps_fno = wps_data.get("f_number") or get_fno_from_catalog(wps_filler)
        if pqr_fno is not None and wps_fno is not None:
            if pqr_fno != wps_fno:
                msg = f"ASME Section IX QW-404.4: F-Number değişimi (F-{pqr_fno} -> F-{wps_fno}) Essential Variable ihlalidir!"
                violations.append(msg)
                audit_items.append({"parameter": "ASME F-Number", "status": "FAIL", "rule": "QW-404.4", "details": msg})
            else:
                audit_items.append({"parameter": "ASME F-Number", "status": "PASS", "rule": "QW-404.4", "details": f"F-Number (F-{wps_fno}) uyumlu."})
        else:
            audit_items.append({
                "parameter": "ASME F-Number", 
                "status": "WARNING", 
                "rule": "QW-404.4", 
                "details": "F-Number belirlenemedi (katalogda tanımlı değil veya PQR/WPS verisinde eksik). Sarf malzeme F-Number sınıfı doğrulanmalıdır."
            })

        # ASME A-Number evaluation (QW-404.5) with catalog derivation fallback
        pqr_ano = pqr_data.get("a_number") or get_ano_from_catalog(pqr_filler)
        wps_ano = wps_data.get("a_number") or get_ano_from_catalog(wps_filler)
        if pqr_ano is not None and wps_ano is not None:
            if pqr_ano != wps_ano:
                msg = f"ASME Section IX QW-404.5: A-Number kimyasal kompozisyon değişimi (A-{pqr_ano} -> A-{wps_ano}) Essential Variable ihlalidir!"
                violations.append(msg)
                audit_items.append({"parameter": "ASME A-Number", "status": "FAIL", "rule": "QW-404.5", "details": msg})
            else:
                audit_items.append({"parameter": "ASME A-Number", "status": "PASS", "rule": "QW-404.5", "details": f"A-Number (A-{wps_ano}) eşleşiyor."})
        else:
            audit_items.append({"parameter": "ASME A-Number", "status": "WARNING", "rule": "QW-404.5", "details": "A-Number belirlenemedi (katalogda tanımlı değil). Kaynak metal analizi kontrol edilmelidir."})

    # 8. HEAT INPUT (API 1104 & ASME ESSENTIAL VARIABLE)
    pqr_hi = _as_float(pqr_data.get("heat_input_kj_mm"))
    wps_hi = _as_float(wps_data.get("heat_input_kj_mm"))
    if pqr_hi and wps_hi:
        is_api1104 = standard.startswith("API")
        is_mech = (wps_data.get("application_method") in ["mechanized", "automatic"]) or (pqr_data.get("application_method") in ["mechanized", "automatic"])
        is_cat2 = (pqr_data.get("category") == "Category II") or (wps_data.get("category") == "Category II")
        std_route_local = pqr_data.get("standard_route", "section_5")
        if pqr_data.get("manufacturing_type") == "hot_tap" or wps_data.get("manufacturing_type") == "hot_tap":
            std_route_local = "annex_b"
        is_annex_b = std_route_local == "annex_b"
        is_annex_a = is_api1104 and (
            std_route_local == "annex_a"
            or pqr_data.get("category") == "Annex A"
            or wps_data.get("category") == "Annex A"
        )
        impact_req = bool(wps_data.get("impact_required") or pqr_data.get("impact_required"))

        if is_api1104 and is_annex_b:
            # B.2.3.1.10: "specified heat input range" değişimi essential'dır;
            # tekil değerle aralık kuralı doğrulanamaz.
            pqr_lo = _as_float(pqr_data.get("heat_input_min"))
            pqr_up = _as_float(pqr_data.get("heat_input_max"))
            wps_lo = _as_float(wps_data.get("heat_input_min"))
            wps_up = _as_float(wps_data.get("heat_input_max"))
            rule_b = "API 1104 Annex B (B.2.3.1.10)"
            if None not in (pqr_lo, pqr_up, wps_lo, wps_up):
                qualified_ranges["heat_input"] = f"{pqr_lo} - {pqr_up} kJ/mm (belirtilen aralık)"
                if wps_lo >= pqr_lo and wps_up <= pqr_up:
                    audit_items.append({"parameter": "Isı Girdisi (Heat Input - Belirtilen Aralık)", "status": "PASS", "rule": rule_b, "details": f"WPS aralığı ({wps_lo}-{wps_up} kJ/mm) PQR'da belirtilen aralık ({pqr_lo}-{pqr_up} kJ/mm) içinde."})
                else:
                    msg = f"Annex B ısı girdisi aralığı değişimi: WPS ({wps_lo}-{wps_up} kJ/mm), belirtilen PQR aralığı ({pqr_lo}-{pqr_up} kJ/mm) dışında! Essential Variable ihlalidir."
                    violations.append(msg)
                    audit_items.append({"parameter": "Isı Girdisi (Heat Input - Belirtilen Aralık)", "status": "FAIL", "rule": rule_b, "details": msg})
            else:
                # Geriye dönük uyumluluk: aralık belirtilmemişse ±20% tarama yap
                hi_eval = check_heat_input_category2_compliance(pqr_hi, wps_hi)
                qualified_ranges["heat_input"] = f"{hi_eval['min_allowed_kj_mm']} - {hi_eval['max_allowed_kj_mm']} kJ/mm (±%20 tarama)"
                if not hi_eval["is_compliant"]:
                    audit_items.append({"parameter": "Isı Girdisi (Heat Input - Belirtilen Aralık)", "status": "FAIL", "rule": rule_b, "details": hi_eval["message"]})
                else:
                    audit_items.append({"parameter": "Isı Girdisi (Heat Input - Belirtilen Aralık)", "status": "PASS", "rule": rule_b, "details": f"Annex B (tarama ±%20): {hi_eval['message']}"})
        elif is_api1104:
            # Section 5/12: ±%20; Annex A not q): ±%10
            tol = 10.0 if is_annex_a else 20.0
            essential = is_cat2 or is_mech or is_annex_a or impact_req
            hi_eval = check_heat_input_category2_compliance(pqr_hi, wps_hi, tol)
            if is_annex_a:
                rule_ref = "API 1104 Annex A (A.3.2 not q, ±%10)"
                param_name = "Isı Girdisi (Heat Input ±%10 - Essential Variable)"
            elif is_mech:
                rule_ref = "API 1104 Tablo 20 (12.5.2.9.c)"
                param_name = "Isı Girdisi (Heat Input ±%20 - Essential Variable)"
            else:
                rule_ref = "API 1104 5.4.2.8.c"
                param_name = "Isı Girdisi (Heat Input ±%20 - Essential Variable)"
            if essential or is_cat2 or impact_req:
                if not hi_eval["is_compliant"]:
                    violations.append(f"{rule_ref} Essential Variable İhlali: {hi_eval['message']}")
                    audit_items.append({"parameter": param_name, "status": "FAIL", "rule": rule_ref, "details": hi_eval["message"]})
                else:
                    audit_items.append({"parameter": param_name, "status": "PASS", "rule": rule_ref, "details": f"{rule_ref} Essential Variable uyumlu: {hi_eval['message']}"})
                qualified_ranges["heat_input"] = f"{hi_eval['min_allowed_kj_mm']} - {hi_eval['max_allowed_kj_mm']} kJ/mm (±%{tol:.0f})"
            else:
                # Category I Manual / Semiautomatic procedure monitoring per §5.3.2.6
                qualified_ranges["heat_input"] = f"{hi_eval['min_allowed_kj_mm']} - {hi_eval['max_allowed_kj_mm']} kJ/mm (±%{tol:.0f})"
                if not hi_eval["is_compliant"]:
                    warn_msg = f"API 1104 §5.3.2.6 Uyarısı: Isı girdisi PQR referansından %{hi_eval['delta_percent']:+} sapmıştır. (İzin verilen işletme aralığı: {hi_eval['min_allowed_kj_mm']} - {hi_eval['max_allowed_kj_mm']} kJ/mm)."
                    audit_items.append({"parameter": "Isı Girdisi (Heat Input - §5.3.2.6 İzleme)", "status": "WARNING", "rule": "API 1104 §5.3.2.6", "details": warn_msg})
                else:
                    audit_items.append({"parameter": "Isı Girdisi (Heat Input - §5.3.2.6 İzleme)", "status": "PASS", "rule": "API 1104 §5.3.2.6", "details": f"API 1104 §5.3.2.6 uyarınca ısı girdisi nominal işletme aralığında ({wps_hi} kJ/mm)."})
        else:
            # ASME QW-409.1: ARTIŞ essential variable'dır (tokluk şartında supplementary essential).
            if impact_req:
                if wps_hi > pqr_hi:
                    msg = f"ASME QW-409.1: Isı girdisi artışı ({wps_hi} > {pqr_hi} kJ/mm) Essential Variable ihlalidir!"
                    violations.append(msg)
                    audit_items.append({"parameter": "Isı Girdisi (Heat Input - Artış)", "status": "FAIL", "rule": "ASME QW-409.1", "details": msg})
                else:
                    audit_items.append({"parameter": "Isı Girdisi (Heat Input - Artış)", "status": "PASS", "rule": "ASME QW-409.1", "details": f"Isı girdisi artışı yok ({wps_hi} <= {pqr_hi} kJ/mm)."})
                qualified_ranges["heat_input"] = f"artış yok (PQR {pqr_hi} kJ/mm, QW-409.1)"
                pqr_first = _as_float(pqr_data.get("first_layer_heat_input_kj_mm"))
                wps_first = _as_float(wps_data.get("first_layer_heat_input_kj_mm"))
                if pqr_first and wps_first and wps_first > pqr_first * 1.10:
                    msg = f"ASME QW-409.26: İlk katman ısı girdisi artışı ({wps_first} > {round(pqr_first * 1.10, 3)} kJ/mm, +%10) ihlalidir!"
                    violations.append(msg)
                    audit_items.append({"parameter": "İlk Katman Isı Girdisi (QW-409.26)", "status": "FAIL", "rule": "ASME QW-409.26", "details": msg})
            else:
                # Tokluk şartı yoksa QW-409.1 supplementary essential değildir: bilgilendirme izlemesi.
                hi_eval = check_heat_input_category2_compliance(pqr_hi, wps_hi)
                qualified_ranges["heat_input"] = f"{hi_eval['min_allowed_kj_mm']} - {hi_eval['max_allowed_kj_mm']} kJ/mm (bilgilendirme)"
                if not hi_eval["is_compliant"]:
                    audit_items.append({"parameter": "Isı Girdisi (Heat Input - İzleme)", "status": "WARNING", "rule": "ASME QW-409.1", "details": f"Isı girdisi %{hi_eval['delta_percent']:+} saptı; tokluk şartı olmadığından supplementary essential değildir (bilgilendirme)."})
                else:
                    audit_items.append({"parameter": "Isı Girdisi (Heat Input - İzleme)", "status": "PASS", "rule": "ASME QW-409.1", "details": f"Isı girdisi nominal aralıkta ({wps_hi} kJ/mm)."})

    # 9. PREHEAT & INTERPASS TEMPERATURE
    pqr_preheat = _as_float(pqr_data.get("preheat_c"), 20.0)
    wps_preheat = _as_float(wps_data.get("preheat_c"), 20.0)
    if standard.startswith("API"):
        if wps_preheat < pqr_preheat:
            msg = f"API 1104 5.4.2.9.a: Ön ısıtma sıcaklığı düşüşü ({wps_preheat}°C < {pqr_preheat}°C) Essential Variable ihlalidir!"
            violations.append(msg)
            audit_items.append({"parameter": "Ön Isıtma Sıcaklığı (Preheat)", "status": "FAIL", "rule": "API 1104 5.4.2.9.a", "details": msg})
        else:
            audit_items.append({"parameter": "Ön Isıtma Sıcaklığı (Preheat)", "status": "PASS", "rule": "API 1104 5.4.2.9.a", "details": f"Ön ısıtma ({wps_preheat}°C >= {pqr_preheat}°C) uygundur."})
    else:
        # ASME Section IX QW-406.1: Decrease of more than 55°C (100°F) is Essential Variable
        if wps_preheat < (pqr_preheat - 55.0):
            msg = f"ASME Section IX QW-406.1: Ön ısıtma sıcaklığı ({wps_preheat}°C), PQR değerinden ({pqr_preheat}°C) 55°C'den (100°F) fazla düşmüştür! Essential Variable ihlalidir."
            violations.append(msg)
            audit_items.append({"parameter": "ASME Ön Isıtma Sıcaklığı", "status": "FAIL", "rule": "ASME QW-406.1", "details": msg})
        elif wps_preheat < pqr_preheat:
            audit_items.append({"parameter": "ASME Ön Isıtma Sıcaklığı", "status": "WARNING", "rule": "ASME QW-406.1", "details": f"Ön ısıtma PQR'a göre düşmüştür ({wps_preheat}°C < {pqr_preheat}°C) ancak 55°C yasal sınır dahilindedir."})
        else:
            audit_items.append({"parameter": "ASME Ön Isıtma Sıcaklığı", "status": "PASS", "rule": "ASME QW-406.1", "details": f"Ön ısıtma ({wps_preheat}°C >= {pqr_preheat}°C) uygundur."})
    qualified_ranges["min_preheat"] = f">= {pqr_preheat}°C"

    # API 1104 5.4.2.9.b: Unheated qualification minimum ambient temperature 16°C (60°F)
    if standard.startswith("API") and pqr_preheat < 16.0 and wps_preheat < 16.0:
        msg = "API 1104 Madde 5.4.2.9.b: Ön ısıtmasız yapılan kalifikasyonlarda çalışma ortam sıcaklığı min. 16°C (60°F) olmalıdır."
        audit_items.append({"parameter": "Asgari Ortam Sıcaklığı", "status": "WARNING", "rule": "API 1104 5.4.2.9.b", "details": msg})

# Interpass temperature check (API 1104 5.4.2.10 & ASME QW-406.3)
    pqr_interpass = _as_float(pqr_data.get("max_interpass_c"), 250.0)
    wps_interpass = _as_float(wps_data.get("max_interpass_c"), 250.0)
    interpass_increase = wps_interpass - pqr_interpass
    
    if wps_interpass > 260.0:
        msg = f"Şirket Şartnamesi Tavsiyesi: Pasolar arası sıcaklık ({wps_interpass}°C), önerilen üst sınır olan 260°C'yi (500°F) aşıyor. C-Mn çeliklerde aşırı tane irileşmesi riskine karşı dikkat edilmelidir."
        audit_items.append({"parameter": "Pasolar Arası Sıcaklık (Interpass)", "status": "WARNING", "rule": "Şirket Şartnamesi Tavsiyesi (>260°C)", "details": msg})
    
    if standard.startswith("API"):
        # API 1104 5.4.2.10: Interpass increase > 55°C (100°F) is Essential Variable FOR ALL CATEGORIES
        if interpass_increase > 55.0:
            msg = f"API 1104 5.4.2.10: Pasolar arası sıcaklık artışı ({interpass_increase:.1f}°C), PQR değerinden ({pqr_interpass}°C) 55°C'den (100°F) fazla artmıştır! Essential Variable ihlalidir."
            violations.append(msg)
            audit_items.append({"parameter": "Pasolar Arası Sıcaklık (Interpass)", "status": "FAIL", "rule": "API 1104 5.4.2.10", "details": msg})
        else:
            audit_items.append({"parameter": "Pasolar Arası Sıcaklık (Interpass)", "status": "PASS", "rule": "API 1104 5.4.2.10 / ASME QW-406.3", "details": f"Interpass sıcaklık artışı ({interpass_increase:.1f}°C <= 55°C) uygundur."})
    else:
        # ASME QW-406.3: Interpass increase > 55°C is Essential Variable ONLY when impact testing required
        if impact_req and interpass_increase > 55.0:
            msg = f"ASME QW-406.3: Pasolar Arası Sıcaklık Artışı ({interpass_increase:.1f}°C) 55°C'yi aşıyor! Tokluk şartlarında Essential Variable ihlalidir."
            violations.append(msg)
            audit_items.append({"parameter": "Pasolar Arası Sıcaklık (Interpass)", "status": "FAIL", "rule": "ASME QW-406.3", "details": msg})
        else:
            audit_items.append({"parameter": "Pasolar Arası Sıcaklık (Interpass)", "status": "PASS", "rule": "API 1104 5.4.2.10 / ASME QW-406.3", "details": f"Interpass sıcaklığı ({wps_interpass}°C <= maks. izin verilen) uygundur."})

    # 10. POST-WELD HEAT TREATMENT (PWHT) EVALUATION
    pqr_pwht = bool(pqr_data.get("pwht_applied", False))
    wps_pwht = bool(wps_data.get("pwht_applied", False))
    if pqr_pwht != wps_pwht:
        act = "eklenmesi" if wps_pwht else "çıkarılması"
        msg = f"Gerilim Giderme (PWHT) Değişimi: PQR'da PWHT {'uygulandı' if pqr_pwht else 'uygulanmadı'} iken WPS'te PWHT {act} API 1104 Tablo 1 (5.4.2.14) ve ASME QW-407.1 uyarınca Essential Variable ihlalidir!"
        violations.append(msg)
        audit_items.append({"parameter": "Isıl İşlem (PWHT)", "status": "FAIL", "rule": "API 1104 5.4.2.14 / ASME QW-407", "details": msg})
    else:
        pwht_txt = "PWHT uygulandı" if wps_pwht else "PWHT uygulanmadı (Kaynak Sonrası Hali / As-Welded)"
        audit_items.append({"parameter": "Isıl İşlem (PWHT)", "status": "PASS", "rule": "API 1104 5.4.2.14 / ASME QW-407", "details": f"PWHT durumu PQR ile eşleşiyor ({pwht_txt})."})
    qualified_ranges["pwht"] = "PWHT Uygulanacak" if pqr_pwht else "None (As-Welded)"

    # 10b. POSTHEAT / HYDROGEN BAKE-OUT (API 1104 5.4.2.13 & ASME QW-406.11)
    # Yalnızca taraflardan biri postheat bildirdiyse değerlendirilir (geriye dönük uyumluluk).
    pqr_ph = pqr_data.get("postheat_applied")
    wps_ph = wps_data.get("postheat_applied")
    if pqr_ph is not None or wps_ph is not None:
        pqr_ph_b, wps_ph_b = bool(pqr_ph), bool(wps_ph)
        if pqr_ph_b != wps_ph_b:
            act = "kaldırılması" if pqr_ph_b else "eklenmesi"
            msg = (
                f"Postheat (Hidrojen Difüzyon Tavlaması) Değişimi: PQR'da postheat "
                f"{'uygulandı' if pqr_ph_b else 'uygulanmadı'} iken WPS'te {act} "
                "API 1104 5.4.2.13 ve ASME QW-406.11 uyarınca Essential Variable ihlalidir!"
            )
            violations.append(msg)
            audit_items.append({"parameter": "Postheat (Hidrojen Bake-out)", "status": "FAIL", "rule": "API 1104 5.4.2.13 / ASME QW-406.11", "details": msg})
        else:
            pqr_pht = _as_float(pqr_data.get("postheat_temp_c"))
            wps_pht = _as_float(wps_data.get("postheat_temp_c"))
            if pqr_ph_b and pqr_pht is not None and wps_pht is not None and wps_pht < pqr_pht - 33.0:
                msg = (
                    f"Postheat Sıcaklık Düşüşü: WPS postheat sıcaklığı ({wps_pht}°C), PQR değerinden "
                    f"({pqr_pht}°C) 33 °C'den (60 °F) fazla düşmüştür! API 1104 5.4.2.13.b uyarınca ihlaldir."
                )
                violations.append(msg)
                audit_items.append({"parameter": "Postheat (Hidrojen Bake-out)", "status": "FAIL", "rule": "API 1104 5.4.2.13.b", "details": msg})
            else:
                ph_txt = "postheat uygulandı" if wps_ph_b else "postheat uygulanmadı"
                audit_items.append({"parameter": "Postheat (Hidrojen Bake-out)", "status": "PASS", "rule": "API 1104 5.4.2.13 / ASME QW-406.11", "details": f"Postheat durumu PQR ile eşleşiyor ({ph_txt})."})

    # 11. SHIELDING GAS & FLOW RATE
    pqr_gas = _as_str(pqr_data.get("shielding_gas"))
    wps_gas = _as_str(wps_data.get("shielding_gas"))
    if pqr_gas and wps_gas:
        if pqr_gas.upper() != wps_gas.upper():
            msg = f"Koruyucu Gaz Değişimi: Gaz bileşimi ({pqr_gas} -> {wps_gas}) değişimi API 1104 5.4.2.7.a ve ASME QW-408.2 uyarınca Essential Variable ihlalidir!"
            violations.append(msg)
            audit_items.append({"parameter": "Koruyucu Gaz (Shielding Gas)", "status": "FAIL", "rule": "API 1104 5.4.2.7.a / ASME QW-408.2", "details": msg})
        else:
            audit_items.append({"parameter": "Koruyucu Gaz (Shielding Gas)", "status": "PASS", "rule": "API 1104 5.4.2.7.a / ASME QW-408.2", "details": f"Koruyucu gaz ({wps_gas}) uyumlu."})
    else:
        audit_items.append({"parameter": "Koruyucu Gaz (Shielding Gas)", "status": "SKIPPED", "rule": "API 1104 5.4.2.7.a / ASME QW-408.2", "details": "PQR veya WPS verisinde koruyucu gaz bilgisi tanımlanmadığı için denetim atlandı (NOT CHECKED)."})

    pqr_flow = _as_float(pqr_data.get("gas_flow_rate_l_min"))
    wps_flow = _as_float(wps_data.get("gas_flow_rate_l_min"))
    if pqr_flow and wps_flow:
        if wps_flow < (pqr_flow * 0.80):
            msg = f"Koruyucu Gaz Debisi Düşüşü: WPS gaz debisi ({wps_flow} L/dk), PQR değerinden ({pqr_flow} L/dk) %20'den fazla azalmıştır! API 1104 5.4.2.7.b ve ASME QW-408.9 uyarınca Essential Variable ihlalidir."
            violations.append(msg)
            audit_items.append({"parameter": "Gaz Debisi (Flow Rate)", "status": "FAIL", "rule": "API 1104 5.4.2.7.b / ASME QW-408.9", "details": msg})
        else:
            audit_items.append({"parameter": "Gaz Debisi (Flow Rate)", "status": "PASS", "rule": "API 1104 5.4.2.7.b / ASME QW-408.9", "details": f"Gaz debisi ({wps_flow} L/dk) izin verilen aralıktadır."})
    elif pqr_gas or wps_gas:
        audit_items.append({"parameter": "Gaz Debisi (Flow Rate)", "status": "SKIPPED", "rule": "API 1104 5.4.2.7.b / ASME QW-408.9", "details": "Gaz debisi değeri belirtilmediği için denetim atlandı (NOT CHECKED)."})

    # 12. ELECTRICAL CHARACTERISTICS (POLARITY)
    pqr_pol = _as_str(pqr_data.get("polarity"))
    wps_pol = _as_str(wps_data.get("polarity"))
    if pqr_pol and wps_pol:
        if pqr_pol.upper() != wps_pol.upper():
            msg = f"Akım Kutbu (Polarite) Değişimi: ({pqr_pol} -> {wps_pol}) API 1104 Tablo 1 (5.4.2.8.a) ve ASME QW-409.4 uyarınca Essential Variable ihlalidir!"
            violations.append(msg)
            audit_items.append({"parameter": "Akım Kutbu (Polarity)", "status": "FAIL", "rule": "API 1104 5.4.2.8.a / ASME QW-409.4", "details": msg})
        else:
            audit_items.append({"parameter": "Akım Kutbu (Polarity)", "status": "PASS", "rule": "API 1104 5.4.2.8.a / ASME QW-409.4", "details": f"Akım polaritesi ({wps_pol}) uyumlu."})
    else:
        audit_items.append({"parameter": "Akım Kutbu (Polarity)", "status": "SKIPPED", "rule": "API 1104 5.4.2.8.a / ASME QW-409.4", "details": "Akım polaritesi bilgisi belirtilmediği için denetim atlandı (NOT CHECKED)."})

    # 13. JOINT DESIGN (API 1104 5.4.2.3 & ASME QW-402.1)
    pqr_joint = pqr_data.get("joint_type")
    wps_joint = wps_data.get("joint_type")
    if pqr_joint and wps_joint:
        def _norm_joint(j: str) -> str:
            jc = str(j).strip().upper()
            # 1. Compound / Bileşik grooves (prioritized before simple V or U)
            if "COMPOUND" in jc or "BİLEŞİK" in jc or "BILESIK" in jc:
                return "COMPOUND_V"
            # 2. Square / I-Groove / Düz Alın (avoid 'U' in 'BUTT' or 'SQUARE')
            if "SQUARE" in jc or "KARE" in jc or "I-GROOVE" in jc or "I GROOVE" in jc or "FLAT BUTT" in jc:
                return "SQUARE"
            # 3. Double-V / X-Groove
            if "DOUBLE-V" in jc or "DOUBLE V" in jc or "ÇIFT V" in jc or "CIFT V" in jc or "X-GROOVE" in jc or "X GROOVE" in jc:
                return "DOUBLE_V"
            # 4. Single-V
            if "SINGLE-V" in jc or "SINGLE V" in jc or "TEK V" in jc or "V-GROOVE" in jc or "V GROOVE" in jc:
                return "SINGLE_V"
            # 5. U and J grooves - match whole tokens / specific phrases only (NEVER single letter 'U' or 'J')
            u_j_tokens = [
                "SINGLE-U", "SINGLE U", "TEK U", "DOUBLE-U", "DOUBLE U", "ÇIFT U", "CIFT U", "U-GROOVE", "U GROOVE",
                "SINGLE-J", "SINGLE J", "TEK J", "DOUBLE-J", "DOUBLE J", "ÇIFT J", "CIFT J", "J-GROOVE", "J GROOVE"
            ]
            if any(t in jc for t in u_j_tokens):
                return "U_J_GROOVE"
            # 6. Bevel
            if "BEVEL" in jc or "K-GROOVE" in jc or "K GROOVE" in jc:
                return "BEVEL"
            return jc.replace(" ", "_").replace("-", "_")

        if _norm_joint(pqr_joint) != _norm_joint(wps_joint):
            msg = f"Kaynak Ağzı Tasarımı Değişimi: ({pqr_joint} -> {wps_joint}) API 1104 5.4.2.3 ve ASME QW-402 uyarınca majör geometri değişimi Essential Variable ihlalidir!"
            violations.append(msg)
            audit_items.append({"parameter": "Kaynak Ağzı Tasarımı (Joint Design)", "status": "FAIL", "rule": "API 1104 5.4.2.3 / ASME QW-402", "details": msg})
        else:
            audit_items.append({"parameter": "Kaynak Ağzı Tasarımı (Joint Design)", "status": "PASS", "rule": "API 1104 5.4.2.3 / ASME QW-402", "details": f"Ağız geometrisi uyumlu ({wps_joint})."})
    else:
        audit_items.append({"parameter": "Kaynak Ağzı Tasarımı (Joint Design)", "status": "SKIPPED", "rule": "API 1104 5.4.2.3 / ASME QW-402", "details": "Kaynak ağzı tipi belirtilmediği için denetim atlandı (NOT CHECKED)."})

    # 14. BACKING (API 1104 5.4.2.4 & ASME QW-402.4)
    pqr_backing = pqr_data.get("backing") if pqr_data.get("backing") is not None else pqr_data.get("backing_used")
    wps_backing = wps_data.get("backing") if wps_data.get("backing") is not None else wps_data.get("backing_used")
    if pqr_backing is not None and wps_backing is not None:
        p_bk = bool(pqr_backing)
        w_bk = bool(wps_backing)
        if standard.startswith("API"):
            if p_bk != w_bk:
                act = "eklenmesi" if w_bk else "kaldırılması"
                msg = f"API 1104 Madde 5.4.2.4: Altlık (Backing) {act} Essential Variable ihlalidir. Requalification gerekir."
                violations.append(msg)
                audit_items.append({"parameter": "Altlık (Backing)", "status": "FAIL", "rule": "API 1104 5.4.2.4", "details": msg})
            else:
                audit_items.append({"parameter": "Altlık (Backing)", "status": "PASS", "rule": "API 1104 5.4.2.4", "details": f"Altlık durumu uyumlu ({'Altlıklı' if w_bk else 'Altlıksız'})."})
        else:
            if p_bk and not w_bk:
                msg = "ASME Section IX QW-402.4: Tek taraflı kaynakta altlığın (backing) kaldırılması Essential Variable ihlalidir!"
                violations.append(msg)
                audit_items.append({"parameter": "Altlık (Backing)", "status": "FAIL", "rule": "ASME QW-402.4", "details": msg})
            else:
                audit_items.append({"parameter": "Altlık (Backing)", "status": "PASS", "rule": "ASME QW-402.4", "details": "Altlık kullanımı ASME QW-402.4'e uygundur."})
    else:
        audit_items.append({"parameter": "Altlık (Backing)", "status": "SKIPPED", "rule": "API 1104 5.4.2.4 / ASME QW-402.4", "details": "Altlık durumu (backing) veride tanımlanmadığı için denetim atlandı (NOT CHECKED)."})

    # 15. BACKING GAS (API 1104 5.4.2.7.c & ASME QW-408.8)
    pqr_bg = pqr_data.get("backing_gas")
    wps_bg = wps_data.get("backing_gas")
    if pqr_bg is not None and wps_bg is not None:
        p_bg_bool = bool(pqr_bg) and str(pqr_bg).lower() not in ["none", "none (open root)", "yok", "false"]
        w_bg_bool = bool(wps_bg) and str(wps_bg).lower() not in ["none", "none (open root)", "yok", "false"]
        if p_bg_bool != w_bg_bool:
            act = "eklenmesi" if w_bg_bool else "kaldırılması"
            msg = f"Kök Koruma Gazı (Backing Gas) {act}: API 1104 5.4.2.7.c ve ASME QW-408.8 uyarınca Essential Variable ihlalidir!"
            violations.append(msg)
            audit_items.append({"parameter": "Kök Koruma Gazı (Backing Gas)", "status": "FAIL", "rule": "API 1104 5.4.2.7.c / ASME QW-408.8", "details": msg})
        else:
            audit_items.append({"parameter": "Kök Koruma Gazı (Backing Gas)", "status": "PASS", "rule": "API 1104 5.4.2.7.c / ASME QW-408.8", "details": "Kök koruma gazı kullanımı uyumlu."})
    else:
        audit_items.append({"parameter": "Kök Koruma Gazı (Backing Gas)", "status": "SKIPPED", "rule": "API 1104 5.4.2.7.c / ASME QW-408.8", "details": "Kök koruma gazı bilgisi belirtilmediği için denetim atlandı (NOT CHECKED)."})

    # 16. WAVEFORM CONTROLLED PROCESS (API 1104 5.4.2.8.b & ASME QW-409.12)
    pqr_wf = pqr_data.get("waveform_controlled")
    wps_wf = wps_data.get("waveform_controlled")
    if pqr_wf is not None and wps_wf is not None:
        if bool(pqr_wf) != bool(wps_wf):
            act = "Waveform kontrollü moda geçiş" if wps_wf else "Waveform modunun iptal edilmesi"
            msg = f"Dalga Formu Kontrolü (Waveform): ({act}) API 1104 5.4.2.8.b ve ASME QW-409.12 uyarınca Essential Variable ihlalidir!"
            violations.append(msg)
            audit_items.append({"parameter": "Dalga Formu Kontrolü (Waveform)", "status": "FAIL", "rule": "API 1104 5.4.2.8.b / ASME QW-409.12", "details": msg})
        else:
            audit_items.append({"parameter": "Dalga Formu Kontrolü (Waveform)", "status": "PASS", "rule": "API 1104 5.4.2.8.b / ASME QW-409.12", "details": "Dalga formu çalışma modu uyumlu."})
    else:
        audit_items.append({"parameter": "Dalga Formu Kontrolü (Waveform)", "status": "SKIPPED", "rule": "API 1104 5.4.2.8.b / ASME QW-409.12", "details": "Dalga formu (waveform) modu belirtilmediği için denetim atlandı (NOT CHECKED)."})

    # 17. TEMPER-BEAD SEQUENCE (API 1104 5.4.2.11 & ASME QW-290 / QW-410.63)
    # QW-290 Temper Bead Welding detailed evaluation
    tb_eval = evaluate_temper_bead_qw290(
        base_metal=pqr_data.get("base_metal_1") or wps_data.get("base_metal_1"),
        wall_thickness_mm=_as_float(pqr_data.get("wall_thickness_mm")) or _as_float(wps_data.get("wall_thickness_mm")) or 0.0,
        welding_process=pqr_data.get("welding_process") or wps_data.get("welding_process") or "SMAW",
        temper_bead_passes=int(pqr_data.get("temper_bead_passes") or wps_data.get("temper_bead_passes") or 0),
        temper_bead_applied=bool(pqr_data.get("temper_bead")) or bool(wps_data.get("temper_bead")),
        temper_bead_heat_input_kj_mm=_as_float(pqr_data.get("temper_bead_heat_input_kj_mm")) or _as_float(wps_data.get("temper_bead_heat_input_kj_mm")),
        root_pass_heat_input_kj_mm=_as_float(pqr_data.get("first_pass_heat_input_kj_mm")) or _as_float(wps_data.get("first_pass_heat_input_kj_mm")),
        fill_pass_heat_input_kj_mm=_as_float(pqr_data.get("fill_pass_heat_input_kj_mm")) or _as_float(wps_data.get("fill_pass_heat_input_kj_mm")),
        interpass_temp_c=_as_float(pqr_data.get("max_interpass_c")) or _as_float(wps_data.get("max_interpass_c")),
    )
    for v in tb_eval.get("violations", []):
        violations.append(v.get("details", ""))
        audit_items.append(v)
    for w in tb_eval.get("warnings", []):
        audit_items.append(w)
    if tb_eval.get("is_compliant"):
        audit_items.append({"parameter": "Temper-Bead (QW-290)", "status": "PASS", "rule": "ASME QW-290 / API 1104 5.4.2.11", "details": "Temper bead uygulaması QW-290'a uygun."})
    else:
        violations.append("Temper bead (QW-290) uyumsuzlukları tespit edildi.")
        audit_items.append({"parameter": "Temper-Bead (QW-290)", "status": "FAIL", "rule": "ASME QW-290 / API 1104 5.4.2.11", "details": "Temper bead uygulamasında QW-290 ihlalleri tespit edildi."})

    # 18. CLEANING / GRINDING (API 1104 5.4.2.12 & ASME QW-410.26)
    pqr_clean = pqr_data.get("cleaning_method")
    wps_clean = wps_data.get("cleaning_method")
    if pqr_clean and wps_clean:
        is_pqr_power = any(k in str(pqr_clean).lower() for k in ["power", "motor", "taşlama", "taslama", "grind"])
        is_wps_power = any(k in str(wps_clean).lower() for k in ["power", "motor", "taşlama", "taslama", "grind"])
        if is_pqr_power != is_wps_power:
            msg = f"Temizleme Yöntemi Değişimi: ({pqr_clean} -> {wps_clean}) API 1104 5.4.2.12 uyarınca mekanik güç aletinden el aletine geçiş Essential Variable kontrolü gerektirir."
            audit_items.append({"parameter": "Pasolar Arası Temizleme (Cleaning)", "status": "WARNING", "rule": "API 1104 5.4.2.12", "details": msg})
        else:
            audit_items.append({"parameter": "Pasolar Arası Temizleme (Cleaning)", "status": "PASS", "rule": "API 1104 5.4.2.12", "details": f"Temizleme yöntemi uyumlu ({wps_clean})."})
    else:
        audit_items.append({"parameter": "Pasolar Arası Temizleme (Cleaning)", "status": "SKIPPED", "rule": "API 1104 5.4.2.12", "details": "Temizleme yöntemi bilgisi belirtilmediği için denetim atlandı (NOT CHECKED)."})

    # 19. SINGLE PASS VS MULTI PASS PER SIDE (ASME QW-410.9)
    pqr_passes = pqr_data.get("passes") or []
    wps_passes = wps_data.get("passes") or []
    if isinstance(pqr_passes, list) and isinstance(wps_passes, list) and len(pqr_passes) > 0 and len(wps_passes) > 0:
        pqr_is_single = len(pqr_passes) == 1
        wps_is_single = len(wps_passes) == 1
        if pqr_is_single != wps_is_single:
            act = "Çoklu pasodan tek pasoya geçiş" if wps_is_single else "Tek pasodan çoklu pasoya geçiş"
            msg = f"ASME QW-410.9: ({act}) Essential Variable ihlalidir! Yeniden kalifikasyon gerekir."
            violations.append(msg)
            audit_items.append({"parameter": "Tek/Çok Paso Değişimi (QW-410.9)", "status": "FAIL", "rule": "ASME QW-410.9", "details": msg})
        else:
            audit_items.append({"parameter": "Tek/Çok Paso Değişimi (QW-410.9)", "status": "PASS", "rule": "ASME QW-410.9", "details": f"Paso yapısı uyumlu ({'Tek Paso' if wps_is_single else 'Çoklu Paso'})."})

    # 19. POST-HEATING / HYDROGEN BAKEOUT (API 1104 5.4.2.13)
    pqr_post = pqr_data.get("post_heat_temp_c")
    wps_post = wps_data.get("post_heat_temp_c")
    if pqr_post is not None:
        if wps_post is None or float(wps_post) < float(pqr_post):
            msg = f"API 1104 5.4.2.13: Hidrojen giderme / son ısıtma sıcaklığı ({wps_post}°C), PQR değerinden ({pqr_post}°C) düşük olamaz!"
            violations.append(msg)
            audit_items.append({"parameter": "Son Isıtma / Hidrojen Tahliyesi (Post-Heating)", "status": "FAIL", "rule": "API 1104 5.4.2.13", "details": msg})
        else:
            audit_items.append({"parameter": "Son Isıtma / Hidrojen Tahliyesi (Post-Heating)", "status": "PASS", "rule": "API 1104 5.4.2.13", "details": f"Son ısıtma sıcaklığı ({wps_post}°C >= {pqr_post}°C) uygundur."})

    # 20. TECHNIQUE - STRINGER VS WEAVE (ASME QW-410.1)
    pqr_tech = pqr_data.get("technique") or pqr_data.get("bead_type")
    wps_tech = wps_data.get("technique") or wps_data.get("bead_type")
    if pqr_tech and wps_tech:
        pqr_is_string = "string" in str(pqr_tech).lower()
        wps_is_weave = "weave" in str(wps_tech).lower()
        if impact_req and pqr_is_string and wps_is_weave:
            msg = "ASME Section IX QW-410.1: Darbe tokluğu (impact testing) zorunlu olduğunda düz pasonun (stringer bead) salınımlı pasoya (weave bead) dönüştürülmesi Supplementary Essential Variable ihlalidir!"
            violations.append(msg)
            audit_items.append({"parameter": "Teknik (Stringer vs Weave Bead)", "status": "FAIL", "rule": "ASME QW-410.1", "details": msg})
        else:
            audit_items.append({"parameter": "Teknik (Stringer vs Weave Bead)", "status": "PASS", "rule": "ASME QW-410.1", "details": f"Kaynak tekniği uyumlu ({wps_tech})."})
    else:
        audit_items.append({"parameter": "Teknik (Stringer vs Weave Bead)", "status": "SKIPPED", "rule": "ASME QW-410.1", "details": "Kaynak tekniği (stringer/weave) belirtilmediği için denetim atlandı (NOT CHECKED)."})

    # 21. LINE-UP CLAMP TYPE (API 1104 Table 20 12.5.2.2.f)
    pqr_clamp = pqr_data.get("lineup_clamp")
    wps_clamp = wps_data.get("lineup_clamp")
    if pqr_clamp and wps_clamp:
        if str(pqr_clamp).strip().lower() != str(wps_clamp).strip().lower():
            msg = f"API 1104 Tablo 20 (12.5.2.2.f): Merkezleme klempi türü değişimi ({pqr_clamp} -> {wps_clamp}) mekanize kaynakta Essential Variable ihlalidir! Yeniden yeterlilik gerekir."
            violations.append(msg)
            audit_items.append({"parameter": "Merkezleme Klempi (Line-up Clamp)", "status": "FAIL", "rule": "API 1104 12.5.2.2.f", "details": msg})
        else:
            audit_items.append({"parameter": "Merkezleme Klempi (Line-up Clamp)", "status": "PASS", "rule": "API 1104 12.5.2.2.f", "details": f"Klemp tipi uyumlu ({wps_clamp})."})

    # 22. TRAVEL SPEED DEVIATION (API 1104 Table 20 12.5.2.2.i)
    pqr_speed = pqr_data.get("travel_speed") or pqr_data.get("travel_speed_mm_min")
    wps_speed = wps_data.get("travel_speed") or wps_data.get("travel_speed_mm_min")
    if pqr_speed is not None and wps_speed is not None:
        try:
            ps = float(pqr_speed)
            ws = float(wps_speed)
            if ps > 0:
                delta_speed_pct = abs(ws - ps) / ps * 100.0
                if delta_speed_pct > 10.0:
                    msg = f"API 1104 Tablo 20 (12.5.2.2.i): Kaynak ilerleme hızı sapması ({ws:.1f} mm/dk vs {ps:.1f} mm/dk, %{delta_speed_pct:.1f} sapma) izin verilen ±%10 sınırını aşmıştır! Essential Variable ihlalidir."
                    violations.append(msg)
                    audit_items.append({"parameter": "İlerleme Hızı (Travel Speed)", "status": "FAIL", "rule": "API 1104 12.5.2.2.i", "details": msg})
                else:
                    audit_items.append({"parameter": "İlerleme Hızı (Travel Speed)", "status": "PASS", "rule": "API 1104 12.5.2.2.i", "details": f"İlerleme hızı ({ws:.1f} mm/dk) ±%10 tolerans dahilindedir."})
        except (ValueError, TypeError):
            audit_items.append({
                "parameter": "İlerleme Hızı (Travel Speed)", "status": "WARNING", "rule": "API 1104 12.5.2.2.i",
                "details": "İlerleme hızı verisi geçersiz (sayısal değil); essential variable denetimi yapılamadı."
            })

    # 23. PIPE MANUFACTURING / SPIRAL (HSAW) SEAM (API 1104 kapsam disi birakilmaz)
    pqr_mfg = str(pqr_data.get("pipe_mfg") or pqr_data.get("pipe_manufacturing") or pqr_data.get("seam_type") or "").strip().lower()
    wps_mfg = str(wps_data.get("pipe_mfg") or wps_data.get("pipe_manufacturing") or wps_data.get("seam_type") or "").strip().lower()
    spiral_keys = ["spiral", "hsaw", "helical", "sawh", "helezoni"]
    pqr_is_spiral = any(k in pqr_mfg for k in spiral_keys)
    wps_is_spiral = any(k in wps_mfg for k in spiral_keys)
    if pqr_mfg or wps_mfg:
        if pqr_is_spiral != wps_is_spiral:
            msg = (
                f"Boru Imalat Yontemi (Spiral/HSAW) Degisimi: PQR ({pqr_mfg or 'tanimsiz'}) -> WPS ({wps_mfg or 'tanimsiz'}). "
                f"Spiral (HSAW) borularda helis acisi, serit genisligi ve spiral dikis kalifikasyonu ayri Essential Variable'dir; "
                f"farkli imalat yontemi ayni PQR ile kapsanamaz."
            )
            violations.append(msg)
            audit_items.append({"parameter": "Boru İmalat Yöntemi / Spiral (HSAW)", "status": "FAIL", "rule": "API 1104 5.4.2.2 / Proje Sartnamesi (HSAW)", "details": msg})
        else:
            audit_items.append({"parameter": "Boru İmalat Yöntemi / Spiral (HSAW)", "status": "PASS", "rule": "API 1104 5.4.2.2", "details": f"Boru imalat yontemi uyumlu ({wps_mfg})."})
        if wps_is_spiral:
            audit_items.append({
                "parameter": "Spiral Dikiş Ek Şartları (HSAW)",
                "status": "WARNING",
                "rule": "API 1104 + Proje Sartnamesi (HSAW)",
                "details": "Spiral boruda helis acisi/serit genisligi degisimi, tokluk yon bagimliligi (T-L) ve spiral dikis onarim sinirlari PQR'da ayrica belgelenmelidir."
            })
    else:
        audit_items.append({
            "parameter": "Boru İmalat Yöntemi / Spiral (HSAW)",
            "status": "SKIPPED",
            "rule": "API 1104 5.4.2.2",
            "details": "Boru imalat yontemi (seamless/ERW/LSAW/HSAW-spiral) belirtilmedigi icin spiral kontrolu atlandi. Spiral boru kullanilacaksa pipe_mfg='HSAW-spiral' giriniz."
        })
    qualified_ranges["pipe_mfg"] = pqr_mfg or "tanimsiz (duz boru varsayimi)"

    # Overall Audit Decision
    overall_status = "REJECTED" if violations else "APPROVED"

    remediations = generate_audit_remediations(pqr_data, wps_data, audit_items)

    return {
        "overall_status": overall_status,
        "is_compliant": len(violations) == 0,
        "total_checks": len(audit_items),
        "violations_count": len(violations),
        "violations": violations,
        "audit_items": audit_items,
        "qualified_ranges": qualified_ranges,
        "summary_text": (
            "ONAYLANDI (PASS): Teklif edilen WPS, dayandığı referans PQR'ın yasal imalat sınırları ve standart Essential Variable kurallarına tam uyumludur."
            if not violations else
            f"REDDEDİLDİ (FAIL): Teklif edilen WPS'te {len(violations)} adet kritik Essential Variable ihlali tespit edilmiştir. İmalatta kullanılamaz, revizyon veya PQR kalifikasyonu zorunludur!"
        ),
        "remediations": remediations
    }
