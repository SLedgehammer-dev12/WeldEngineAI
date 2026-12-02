"""
Base types and helpers for modular audit checks.
"""

import math
import re
from typing import Dict, List, Any, Optional, TypedDict
from backend.database.seed_data import FILLER_METALS


def _as_float(value, default=None):
    """JSON null/string/sayısal olmayan değerleri güvenli biçimde float'a çevirir."""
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


def _as_int(value: Any, default: Optional[int] = None) -> Optional[int]:
    """JSON null/string/sayısal olmayan değerleri güvenli biçimde int'e çevirir."""
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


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

# Köşe (fillet) kaynağı pozisyon matrisi (ASME QW-461.4 analog).
# Not: Tarama değeridir; nihai kapsam standart metni ve şartnameye göre teyit edilmelidir.
FILLET_POSITION_CODES = ("6F", "5F", "4F", "3F", "2F", "1F")
ASME_POSITION_MATRIX_FILLET = {
    "1F": ["1F"],
    "2F": ["1F", "2F"],
    "3F": ["1F", "3F"],
    "4F": ["1F", "4F"],
    "5F": ["1F", "2F", "3F", "4F", "5F"],
    "6F": ["1F", "2F", "3F", "4F", "5F", "6F", "ALL"],
    "ALL": ["1F", "2F", "3F", "4F", "5F", "6F", "ALL"],
}


def is_fillet_position(pos: Any) -> bool:
    """Pozisyon kodunun köşe (fillet, F) pozisyonu olup olmadığını döndürür."""
    return str(pos or "").strip().upper().endswith("F")


def normalize_position(pos: Any) -> str:
    """
    Normalizes welding position strings from UI, PQR certificates, or legacy databases
    (e.g., '5G (Sabit)', '5G (Fixed Horizontal)', '1G (Döner)', '6G (Pipe Inclined 45°)', '6GR')
    into standardized canonical codes: '1G', '2G', '3G', '4G', '5G', '6G', '6GR', 'ALL'
    and fillet codes '1F', '2F', '3F', '4F', '5F', '6F'.
    """
    if not pos:
        return "1G"
    p = str(pos).strip().upper()
    if p in ["1G", "2G", "3G", "4G", "5G", "6G", "6GR", "ALL",
             "1F", "2F", "3F", "4F", "5F", "6F"]:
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
    if "6F" in p:
        return "6F"
    if "5F" in p:
        return "5F"
    if "4F" in p:
        return "4F"
    if "3F" in p:
        return "3F"
    if "2F" in p:
        return "2F"
    if "1F" in p:
        return "1F"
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


class AuditCheck(TypedDict):
    """Standardized audit check result."""
    parameter: str
    status: str  # "PASS" | "FAIL" | "WARNING" | "SKIPPED"
    rule: str
    details: str


class CheckResult(TypedDict):
    """Result of a single audit check function."""
    checks: List[AuditCheck]
    violations: List[str]
    qualified_ranges: Dict[str, str]


class AuditContext:
    """Context passed to all audit checks containing PQR/WPS data and standard info."""
    
    def __init__(self, pqr_data: Dict[str, Any], wps_data: Dict[str, Any]):
        self.pqr = pqr_data
        self.wps = wps_data
        self.standard = pqr_data.get("standard", "API 1104")
        self.is_api = self.standard.startswith("API")
        self.is_iso = bool("ISO" in self.standard or "15614" in self.standard)
        self.is_asme = not self.is_api and not self.is_iso
        self.category = pqr_data.get("category", "Category I")
        self.impact_required = bool(
            wps_data.get("impact_required") 
            or pqr_data.get("category") in ["Category II", "Toughness Required"]
        )
        self.pqr_app = _as_str(pqr_data.get("application_method"), "manual").lower()
        self.wps_app = _as_str(wps_data.get("application_method"), "manual").lower()
    
    def pqr_get(self, key: str, default=None):
        return self.pqr.get(key, default)
    
    def wps_get(self, key: str, default=None):
        return self.wps.get(key, default)
    
    def pqr_float(self, key: str, default=None):
        return _as_float(self.pqr.get(key), default)
    
    def wps_float(self, key: str, default=None):
        return _as_float(self.wps.get(key), default)
    
    def pqr_str(self, key: str, default="") -> str:
        return _as_str(self.pqr.get(key), default)
    
    def wps_str(self, key: str, default="") -> str:
        return _as_str(self.wps.get(key), default)
    
    def pqr_bool(self, key: str, default=False) -> bool:
        val = self.pqr.get(key)
        if val is None:
            return default
        if isinstance(val, bool):
            return val
        if isinstance(val, (int, float)):
            return bool(val)
        return str(val).lower() not in ["none", "yok", "false", "0", ""]
    
    def wps_bool(self, key: str, default=False) -> bool:
        val = self.wps.get(key)
        if val is None:
            return default
        if isinstance(val, bool):
            return val
        if isinstance(val, (int, float)):
            return bool(val)
        return str(val).lower() not in ["none", "yok", "false", "0", ""]


def make_check(parameter: str, status: str, rule: str, details: str) -> AuditCheck:
    """Factory for creating standardized AuditCheck dicts."""
    return {
        "parameter": parameter,
        "status": status,
        "rule": rule,
        "details": details
    }


def pass_check(parameter: str, rule: str, details: str) -> AuditCheck:
    return make_check(parameter, "PASS", rule, details)


def fail_check(parameter: str, rule: str, details: str) -> AuditCheck:
    return make_check(parameter, "FAIL", rule, details)


def warning_check(parameter: str, rule: str, details: str) -> AuditCheck:
    return make_check(parameter, "WARNING", rule, details)


def skipped_check(parameter: str, rule: str, details: str) -> AuditCheck:
    return make_check(parameter, "SKIPPED", rule, details)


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
        f_cls = str(f.get("classification") or "").upper()
        if f_cls == cls_clean:
            return _as_int(f.get("a_no"))
    # 2. Targeted suffix-stripped match (e.g., E7018-1 -> E7018)
    base_input = _strip_aws_filler_suffix(cls_clean)
    for f in FILLER_METALS:
        base_cat = _strip_aws_filler_suffix(str(f.get("classification") or "").upper())
        if base_input and base_input == base_cat:
            return _as_int(f.get("a_no"))
    return None


def get_fno_from_catalog(classification: Optional[str]) -> Optional[int]:
    if not classification:
        return None
    cls_clean = classification.strip().upper()
    # 1. Exact match
    for f in FILLER_METALS:
        f_cls = str(f.get("classification") or "").upper()
        if f_cls == cls_clean:
            return _as_int(f.get("f_no"))
    # 2. Targeted suffix-stripped match (e.g., E7018-1 -> E7018)
    base_input = _strip_aws_filler_suffix(cls_clean)
    for f in FILLER_METALS:
        base_cat = _strip_aws_filler_suffix(str(f.get("classification") or "").upper())
        if base_input and base_input == base_cat:
            return _as_int(f.get("f_no"))
    return None