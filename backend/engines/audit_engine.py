"""
Independent WPS Compliance and Essential Variable Audit Engine
Audits a proposed WPS against a certified PQR based on:
- API 1104 22nd Edition (Table 1, Table 20, Annex A, Annex B)
- ASME Section IX (2023) QW-250 series, Table QW-451, QW-404, QW-424

MODULAR ARCHITECTURE: Core logic extracted to backend.engines.audit.checks.*
This file now serves as: public API, helpers, remediations, and constants.
"""

import re
from typing import Dict, List, Any, Optional, Sequence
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

# Import helpers from audit.base to avoid circular imports
from .audit.base import _as_float, _as_str, normalize_position

# Re-export the modular perform_wps_audit as the public API
from .audit.composer import perform_wps_audit

__all__ = [
    "perform_wps_audit",
    "generate_audit_remediations",
    "_as_float",
    "_as_str",
    "_strip_aws_filler_suffix",
]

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

def generate_audit_remediations(pqr_data: Dict[str, Any], wps_data: Dict[str, Any], audit_items: Sequence[Any]) -> List[Dict[str, Any]]:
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

        # Layer / Bead (split-pass) danışmanlık
        elif ("Çoklu-Bead" in param or "Katman Başına Bead" in param
              or "Katman / Paso Yapısı" in param or "Split-Pass" in param
              or "Tek/Çok Paso" in param):
            remedy = (
                "Yan yana bead (split-pass) / katman yapısını PQR kalifikasyon kapsamı ve proje şartnamesiyle doğrulayınız: "
                "her bead için ısı girdisi tanımlayın ve kalifiye aralıkta tutun; çoklu-bead tekniğinde sertlik ve temper-bead "
                "gereklerini kontrol edin. Gerekiyorsa PQR yeniden kalifiye edilmelidir. "
                "Standart dayanak: ASME QW-410.9 / QW-409; API 1104 Sec. 5.2.15."
            )
            auto_fix = {}
            can_auto_fix = False
            action_title = "Katman/Bead Yapısını Doğrula"

        # Hot-Tap sıra/katman (API 1104 Annex B / Fig B.8)
        elif "Hot-Tap" in param:
            remedy = (
                "Hot-tap kaynak sırasını Fig B.8'e göre doğrulayın: kök→dolgu→kapak katmanları eksiksiz ve sıralı olmalı; "
                "çoklu-bead katmanlarda sıra ve her bead için ısı girdisi kontrol edilmelidir. "
                "Standart dayanak: API 1104 Annex B (Fig B.8) / Sec. 5.2.15."
            )
            auto_fix = {}
            can_auto_fix = False
            action_title = "Hot-Tap Kaynak Sırasını Doğrula"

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
