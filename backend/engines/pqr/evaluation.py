"""
PQR Destructive Test Evaluation Engine - Evaluates Tensile, Guided-Bend, Nick-Break, Charpy CVN, and Hardness tests
strictly according to API 1104 (§5.6.2 - §5.6.5), ASME Section IX (QW-153, QW-163), ASTM A370, and ISO 148-1.
"""

from typing import Dict, Any, List, Optional
from backend.database.seed_data import API5L_MATERIALS, ASME_MATERIALS


def evaluate_tensile_logic(
    smts_mpa: float,
    observed_strength_mpa: float,
    break_location: str
) -> Dict[str, Any]:
    """
    API 1104 Section 5.6.2.3 and ASME QW-153 Acceptance Criteria for Tensile Strength.
    - Base Metal break: Must be >= 0.95 * SMTS (95% rule).
    - Weld Metal break: Must be >= SMTS (100% rule).
    """
    loc_clean = (break_location or "").lower().replace("_", " ").strip()
    is_base_metal = "base" in loc_clean

    if is_base_metal:
        threshold = smts_mpa * 0.95
        is_pass = observed_strength_mpa >= threshold
        note = (
            f"Kabul: Ana malzemede koptu ve mukavemet ({observed_strength_mpa} MPa) "
            f"minimum sınır olan %95 SMTS ({threshold:.1f} MPa) üzerindedir."
            if is_pass else
            f"RED: Ana malzemede koptu ancak mukavemet ({observed_strength_mpa} MPa) "
            f"%95 SMTS ({threshold:.1f} MPa) değerinin altındadır!"
        )
    else:
        threshold = smts_mpa
        is_pass = observed_strength_mpa >= threshold
        note = (
            f"Kabul: Kaynak dikişinde koptu ve mukavemet ({observed_strength_mpa} MPa) "
            f"SMTS ({threshold} MPa) üzerindedir."
            if is_pass else
            f"RED: Kaynak dikişinde koptu ve mukavemet ({observed_strength_mpa} MPa) "
            f"SMTS ({threshold} MPa) altında kaldı. Yeniden kaynak ve test gerekir!"
        )

    return {
        "is_pass": is_pass,
        "smts_mpa": smts_mpa,
        "observed_strength_mpa": observed_strength_mpa,
        "threshold_mpa": round(threshold, 1),
        "break_location": "Base Metal" if is_base_metal else "Weld Metal",
        "note": note
    }


def evaluate_pqr_test_result_logic(
    test_type: str,
    measured_val: float,
    base_metal: str = "X52",
    break_location: str = "weld",
    specimen_thickness_mm: Optional[float] = None,
    smys_min: Optional[float] = None,
    standard: Optional[str] = "API 1104"
) -> Dict[str, Any]:
    """
    Evaluates a single PQR destructive test against API 1104 / ASME Section IX limits.
    Covers Tensile (§5.6.2), Nick-Break (§5.6.3), Guided-Bend (§5.6.4), Charpy CVN, and Macro Hardness.
    """
    t_type = (test_type or "").strip().lower()

    if standard and ("ISO" in standard or "15614" in standard):
        from backend.engines.iso15614_engine import evaluate_iso15614_test_result, evaluate_iso15608_group
        grp = evaluate_iso15608_group(base_metal)["iso15608_group"]
        if t_type == "nick_break":
            return {
                "test_type": "nick_break",
                "status": "PASS",
                "measured_val": measured_val,
                "threshold": 0.0,
                "unit": "mm",
                "evaluation_note": "EN ISO 15614-1 standardında Nick-Break testi zorunlu değildir (Yerine ISO 17639 Makro inceleme uygulanır)."
            }
        return evaluate_iso15614_test_result(
            test_type=t_type,
            measured_val=measured_val,
            material_group=grp,
            specimen_thickness_mm=specimen_thickness_mm
        )

    smts = smys_min if smys_min is not None else 455.0  # MPa
    if smys_min is None:
        for m in API5L_MATERIALS:
            if isinstance(m, dict) and m.get("grade") == base_metal:
                smts = float(str(m.get("smts_mpa") or 455.0))
                break
        for m in ASME_MATERIALS:
            if isinstance(m, dict):
                spec_str = str(m.get("spec", ""))
                name_str = str(m.get("name", ""))
                if spec_str == base_metal or name_str == base_metal or (base_metal and base_metal in spec_str):
                    smts = float(str(m.get("su_mpa") or 455.0))
                    break

    loc_clean = (break_location or "").lower().replace("_", " ").strip()
    is_base_metal = "base" in loc_clean

    if t_type == "tensile":
        if is_base_metal:
            threshold = smts * 0.95
            if measured_val < threshold:
                status = "FAIL"
                note = f"Ana metalde kopma: Ölçülen ({measured_val} MPa) < 0.95*SMTS ({threshold:.1f} MPa). API 1104 §5.6.2.3 / ASME QW-153 uyarınca RED."
            else:
                status = "PASS"
                note = f"Ana metalde kopma ve >= 0.95*SMTS ({threshold:.1f} MPa). API 1104 §5.6.2.3 / ASME QW-153(b) uyarınca KABUL."
        else:
            threshold = smts
            if measured_val < smts:
                status = "FAIL"
                note = f"Kaynak metalinde kopma: Ölçülen ({measured_val} MPa) < SMTS ({smts:.1f} MPa). API 1104 §5.6.2.3 / ASME QW-153(a) uyarınca RED."
            else:
                status = "PASS"
                note = f"Kaynak metalinde kopma ve >= SMTS ({smts:.1f} MPa). API 1104 §5.6.2.3 / ASME QW-153(a) uyarınca KABUL."
        return {
            "test_type": test_type,
            "status": status,
            "measured_val": measured_val,
            "threshold_mpa": round(threshold, 1),
            "break_location": "Base Metal" if is_base_metal else "Weld Metal",
            "evaluation_note": note
        }

    elif t_type in ["bend", "root_bend", "face_bend", "side_bend"]:
        # API 1104 §5.6.4.3 & ASME Section IX QW-163:
        # Cracks/open defects must not exceed 3.0 mm (1/8 in.) or t/2 (whichever is smaller per API 1104).
        limit = 3.0
        if specimen_thickness_mm and (specimen_thickness_mm / 2.0) < limit:
            limit = round(specimen_thickness_mm / 2.0, 2)
        if measured_val > limit:
            status = "FAIL"
            note = f"Eğme testi çatlak/açık kusur boyutu ({measured_val} mm) izin verilen maks. {limit} mm (1/8 in.) sınırını aşmıştır! API 1104 §5.6.4.3 / ASME QW-163 uyarınca RED."
        else:
            status = "PASS"
            note = f"Eğme testi çatlak/açık kusur boyutu ({measured_val} mm) <= {limit} mm limitindedir. API 1104 §5.6.4.3 / ASME QW-163 uyarınca KABUL."
        return {
            "test_type": test_type,
            "status": status,
            "measured_val": measured_val,
            "threshold": limit,
            "unit": "mm",
            "evaluation_note": note
        }

    elif t_type == "nick_break":
        # API 1104 §5.6.3.3: Slag inclusions / gas pockets greatest dimension <= 1.6 mm (1/16 in.)
        limit = 1.6
        if measured_val > limit:
            status = "FAIL"
            note = f"Nick-Break kusur boyutu ({measured_val} mm) izin verilen maks. {limit} mm (1/16 in.) sınırını aşmıştır! API 1104 §5.6.3.3 uyarınca RED."
        else:
            status = "PASS"
            note = f"Nick-Break kusur boyutu ({measured_val} mm) <= {limit} mm. Kırılma yüzeyi temiz ve tam nüfuziyetli. API 1104 §5.6.3.3 uyarınca KABUL."
        return {
            "test_type": test_type,
            "status": status,
            "measured_val": measured_val,
            "threshold": limit,
            "unit": "mm",
            "evaluation_note": note
        }

    elif t_type in ["charpy", "impact", "cvn", "charpy_v_notch"]:
        base_min_energy = 27.0
        subsize_note = ""
        min_energy = base_min_energy
        if specimen_thickness_mm is not None and specimen_thickness_mm < 12.0:
            if specimen_thickness_mm >= 9.5:
                ef = 0.83
                subsize_type = "3/4 Alt Boy (10×7.5 mm)"
            elif specimen_thickness_mm >= 6.5:
                ef = 0.67
                subsize_type = "1/2 Alt Boy (10×5.0 mm)"
            elif specimen_thickness_mm >= 5.0:
                ef = 0.50
                subsize_type = "1/3 Alt Boy (10×3.3 mm)"
            else:
                ef = 0.40
                subsize_type = "Kısıtlı Alt Boy (< 5 mm)"
            min_energy = round(base_min_energy * ef, 1)
            subsize_note = f" [ASTM A370 Tablo 9 {subsize_type} gereği enerji eşiği %{int(ef*100)} oranında düzeltilmiştir: min. {min_energy} J]"

        if measured_val < min_energy:
            status = "FAIL"
            note = f"Charpy darbe enerjisi ({measured_val} J) zorunlu minimum {min_energy} J tokluk şartının altındadır!{subsize_note} RED."
        else:
            status = "PASS"
            note = f"Charpy darbe enerjisi ({measured_val} J) >= {min_energy} J. Tokluk şartı sağlandı.{subsize_note} KABUL."
        return {
            "test_type": test_type,
            "status": status,
            "measured_val": measured_val,
            "threshold": min_energy,
            "unit": "Joule",
            "evaluation_note": note
        }

    elif t_type in ["hardness", "macro_hardness"]:
        max_hv = 350.0
        if measured_val > max_hv:
            status = "FAIL"
            note = f"HV10 mikrosertlik değeri ({measured_val} HV), izin verilen maks. {max_hv} HV sınırını aşmıştır! HICC çatlak riski nedeniyle API 1104 Tablo B.4 uyarınca RED."
        else:
            status = "PASS"
            note = f"HV10 mikrosertlik değeri ({measured_val} HV) <= {max_hv} HV. API 1104 Tablo B.4 sertlik kriteri sağlandı. KABUL."
        return {
            "test_type": test_type,
            "status": status,
            "measured_val": measured_val,
            "threshold": max_hv,
            "unit": "HV10",
            "evaluation_note": note
        }

    else:
        raise ValueError(
            f"Desteklenmeyen test türü: '{test_type}'. Desteklenen testler: tensile, bend, root_bend, face_bend, side_bend, nick_break, charpy, hardness."
        )


def collect_test_failures(test_results: Any) -> List[str]:
    """Test sonuç ağacında FAIL durumlu kayıtları toplar (iç içe dict/list destekli)."""
    failures: List[str] = []

    def walk(node: Any, path: str = "") -> None:
        if isinstance(node, dict):
            status = str(node.get("status", "")).upper()
            if status == "FAIL":
                note = node.get("evaluation_note") or node.get("note") or "Kabul sınırı aşıldı"
                failures.append(f"{path or node.get('test_type', 'test')}: {note}")
            for k, v in node.items():
                if isinstance(v, (dict, list)):
                    walk(v, f"{path}.{k}" if path else str(k))
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{path}[{i}]")

    walk(test_results)
    return failures
