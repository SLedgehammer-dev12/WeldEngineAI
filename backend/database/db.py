"""
Database initialization and storage layer using SQLite.
Stores pWPS, PQR records, and Audit reports.
"""

import sqlite3
import logging
from contextlib import contextmanager
from pathlib import Path
from typing import Dict, Iterator, List, NoReturn, Optional, Any
from fastapi import HTTPException
from backend.version import get_user_data_dir, is_frozen
from .seed_data import PIPE_DIMENSIONS, API5L_MATERIALS, ASME_MATERIALS, FILLER_METALS, CONSUMABLE_STRATEGIES

DB_PATH = (
    (get_user_data_dir() / "wps_platform.db")
    if is_frozen()
    else (Path(__file__).resolve().parent.parent / "wps_platform.db")
)

logger = logging.getLogger(__name__)


def raise_db_http_error(exc: Exception, context: str = "Kayıt işlemi") -> NoReturn:
    """DB hatasını istemciye güvenli HTTP hatasına çevirir (iç mesaj sızdırmaz).

    - UNIQUE/FOREIGN KEY çakışması -> 409 Conflict (kullanıcı dostu mesaj)
    - Diğer hatalar -> 400, ayrıntı sunucu loguna yazılır
    """
    if isinstance(exc, sqlite3.IntegrityError):
        logger.warning(f"{context} çakışması: {exc}")
        raise HTTPException(
            status_code=409,
            detail="Kayıt çakışması: aynı numaraya/koda sahip bir kayıt zaten mevcut.",
        )
    logger.exception(f"{context} hatası")
    raise HTTPException(status_code=400, detail=f"{context} başarısız oldu.")

def get_db_connection():
    if is_frozen():
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=5.0)
    conn.row_factory = sqlite3.Row
    # FK kısıtları SQLite'ta varsayılan kapalıdır; WAL + busy_timeout eşzamanlı yazımı güvenli kılar.
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextmanager
def db_connection() -> Iterator[sqlite3.Connection]:
    """SQLite bağlantısını hata durumunda dahi kesin kapatan context manager."""
    conn = get_db_connection()
    try:
        yield conn
    finally:
        conn.close()


def init_db():
    conn = get_db_connection()
    try:
        _init_db_schema(conn)
    finally:
        conn.close()


def _init_db_schema(conn: sqlite3.Connection) -> None:
    cursor = conn.cursor()
    
    # pWPS Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS pwps_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        doc_number TEXT UNIQUE NOT NULL,
        standard TEXT NOT NULL,
        manufacturing_type TEXT NOT NULL,
        application_method TEXT NOT NULL,
        category TEXT NOT NULL,
        pipe_nps TEXT,
        pipe_od_mm REAL,
        pipe_od_in REAL,
        wall_thickness_mm REAL,
        wall_thickness_in REAL,
        base_metal_1 TEXT NOT NULL,
        base_metal_2 TEXT,
        joint_type TEXT NOT NULL,
        bevel_angle REAL,
        root_face_mm REAL,
        root_gap_mm REAL,
        welding_process TEXT NOT NULL,
        position TEXT NOT NULL,
        progression TEXT,
        passes_data TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        author TEXT,
        status TEXT DEFAULT 'DRAFT',
        hot_tap_fitting TEXT DEFAULT 'split_tee',
        hot_tap_view TEXT DEFAULT 'fillet',
        fitting_thickness_mm REAL DEFAULT 9.5
    )
    """)

    # PQR Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS pqr_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        pqr_number TEXT UNIQUE NOT NULL,
        pwps_id INTEGER,
        standard TEXT NOT NULL,
        manufacturing_type TEXT NOT NULL,
        application_method TEXT NOT NULL,
        category TEXT NOT NULL,
        pipe_od_mm REAL NOT NULL,
        wall_thickness_mm REAL NOT NULL,
        base_metal_1 TEXT NOT NULL,
        base_metal_2 TEXT,
        welding_process TEXT NOT NULL,
        position TEXT NOT NULL,
        progression TEXT,
        filler_metal_data TEXT NOT NULL,
        heat_input_min REAL,
        heat_input_max REAL,
        max_interpass_c REAL,
        min_preheat_c REAL,
        pwht_applied INTEGER DEFAULT 0,
        pwht_notes TEXT,
        test_results_data TEXT NOT NULL,
        qualified_range_data TEXT,
        backgouged_root INTEGER DEFAULT 0,
        backing_used INTEGER DEFAULT 0,
        joint_type TEXT DEFAULT 'Single-V',
        hot_tap_fitting TEXT DEFAULT 'split_tee',
        hot_tap_view TEXT DEFAULT 'fillet',
        certified_by TEXT,
        certified_date TEXT,
        status TEXT DEFAULT 'CERTIFIED',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (pwps_id) REFERENCES pwps_records(id)
    )
    """)

    # Dynamic migrations for pqr_records
    cursor.execute("PRAGMA table_info(pqr_records)")
    pqr_cols = [c[1] for c in cursor.fetchall()]
    if "backgouged_root" not in pqr_cols:
        cursor.execute("ALTER TABLE pqr_records ADD COLUMN backgouged_root INTEGER DEFAULT 0")
    if "backing_used" not in pqr_cols:
        cursor.execute("ALTER TABLE pqr_records ADD COLUMN backing_used INTEGER DEFAULT 0")
    if "joint_type" not in pqr_cols:
        cursor.execute("ALTER TABLE pqr_records ADD COLUMN joint_type TEXT DEFAULT 'Single-V'")
    if "project_id" not in pqr_cols:
        cursor.execute("ALTER TABLE pqr_records ADD COLUMN project_id INTEGER")
    if "registration_note" not in pqr_cols:
        cursor.execute("ALTER TABLE pqr_records ADD COLUMN registration_note TEXT")
    if "hot_tap_fitting" not in pqr_cols:
        cursor.execute("ALTER TABLE pqr_records ADD COLUMN hot_tap_fitting TEXT DEFAULT 'split_tee'")
    if "hot_tap_view" not in pqr_cols:
        cursor.execute("ALTER TABLE pqr_records ADD COLUMN hot_tap_view TEXT DEFAULT 'fillet'")

    # Dynamic migrations for pwps_records
    cursor.execute("PRAGMA table_info(pwps_records)")
    pwps_cols = [c[1] for c in cursor.fetchall()]
    if "layer_settings" not in pwps_cols:
        cursor.execute("ALTER TABLE pwps_records ADD COLUMN layer_settings TEXT")
    if "hot_tap_fitting" not in pwps_cols:
        cursor.execute("ALTER TABLE pwps_records ADD COLUMN hot_tap_fitting TEXT DEFAULT 'split_tee'")
    if "hot_tap_view" not in pwps_cols:
        cursor.execute("ALTER TABLE pwps_records ADD COLUMN hot_tap_view TEXT DEFAULT 'fillet'")
    if "fitting_thickness_mm" not in pwps_cols:
        cursor.execute("ALTER TABLE pwps_records ADD COLUMN fitting_thickness_mm REAL DEFAULT 9.5")

    # Project Management Tables
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS projects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_code TEXT UNIQUE NOT NULL,
        project_name TEXT NOT NULL,
        client TEXT,
        contract_no TEXT,
        location TEXT,
        description TEXT,
        status TEXT DEFAULT 'ACTIVE',
        start_date TEXT,
        end_date TEXT,
        created_by TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS project_members (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        role TEXT,
        company TEXT,
        email TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (project_id) REFERENCES projects(id)
    )
    """)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS project_documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        doc_no TEXT,
        title TEXT NOT NULL,
        revision TEXT,
        doc_type TEXT,
        issue_date TEXT,
        file_name TEXT,
        stored_name TEXT,
        file_path TEXT,
        mime_type TEXT,
        size_bytes INTEGER,
        sha256 TEXT,
        uploaded_by TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (project_id) REFERENCES projects(id)
    )
    """)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS pqr_documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        pqr_id INTEGER NOT NULL,
        doc_type TEXT NOT NULL,
        file_name TEXT NOT NULL,
        stored_name TEXT,
        file_path TEXT,
        mime_type TEXT,
        size_bytes INTEGER,
        sha256 TEXT,
        revision TEXT,
        notes TEXT,
        replaces_document_id INTEGER,
        uploaded_by TEXT,
        is_deleted INTEGER DEFAULT 0,
        deleted_by TEXT,
        deleted_at TEXT,
        delete_reason TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (pqr_id) REFERENCES pqr_records(id),
        FOREIGN KEY (replaces_document_id) REFERENCES pqr_documents(id)
    )
    """)

    # Audit Records Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audit_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        audit_number TEXT UNIQUE NOT NULL,
        wps_number TEXT NOT NULL,
        pqr_number TEXT NOT NULL,
        standard TEXT NOT NULL,
        application_method TEXT NOT NULL,
        status TEXT NOT NULL,
        overall_compliance TEXT NOT NULL,
        violations_data TEXT NOT NULL,
        qualified_ranges_data TEXT NOT NULL,
        auditor_name TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Dynamic migrations for project_id columns (legacy DB uyumu)
    for _table in ("pwps_records", "audit_records"):
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (_table,))
        if cursor.fetchone() is None:
            continue
        cursor.execute(f"PRAGMA table_info({_table})")
        _cols = [c[1] for c in cursor.fetchall()]
        if "project_id" not in _cols:
            cursor.execute(f"ALTER TABLE {_table} ADD COLUMN project_id INTEGER")

    # Dynamic migration: projects.layer_settings (proje bazlı katman varsayılanları)
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='projects'")
    if cursor.fetchone() is not None:
        cursor.execute("PRAGMA table_info(projects)")
        _project_cols = [c[1] for c in cursor.fetchall()]
        if "layer_settings" not in _project_cols:
            cursor.execute("ALTER TABLE projects ADD COLUMN layer_settings TEXT")

    # WPQ / WOPQ tablosu ve dinamik sütun migrasyonları
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS wpq_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        welder_id TEXT NOT NULL,
        welder_name TEXT,
        standard TEXT NOT NULL,
        welding_process TEXT NOT NULL,
        position TEXT NOT NULL,
        progression TEXT,
        coupon_thickness_mm REAL NOT NULL,
        coupon_od_mm REAL,
        product_form TEXT DEFAULT 'pipe',
        qualified_positions TEXT,
        qualified_thickness_min_mm REAL,
        qualified_thickness_max_mm REAL,
        qualified_diameter_min_mm REAL,
        qualified_diameter_max_mm REAL,
        test_date TEXT,
        expiry_date TEXT,
        certified_by TEXT,
        status TEXT DEFAULT 'QUALIFIED',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(welder_id, standard, welding_process, position)
    )
    """)
    cursor.execute("PRAGMA table_info(wpq_records)")
    _wpq_cols = [c[1] for c in cursor.fetchall()]
    for _col_name, _col_def in (
        ("qualification_role", "TEXT DEFAULT 'welder'"),
        ("equipment_type", "TEXT"),
        ("visual_control", "TEXT DEFAULT 'direct'"),
        ("auto_voltage_control", "INTEGER DEFAULT 0"),
        ("auto_joint_tracking", "INTEGER DEFAULT 0"),
        ("backing_used", "INTEGER DEFAULT 1"),
        ("filler_f_number", "TEXT"),
        ("last_continuity_date", "TEXT"),
        ("qualified_summary", "TEXT"),
    ):
        if _col_name not in _wpq_cols:
            cursor.execute(f"ALTER TABLE wpq_records ADD COLUMN {_col_name} {_col_def}")

    cursor.execute("CREATE INDEX IF NOT EXISTS idx_pwps_project ON pwps_records(project_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_pqr_project ON pqr_records(project_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_audit_project ON audit_records(project_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_pqr_docs_pqr ON pqr_documents(pqr_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_project_members_project ON project_members(project_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_project_docs_project ON project_documents(project_id)")

    conn.commit()

def get_strategies_filtered(standard: Optional[str] = None, process: Optional[str] = None) -> List[Dict[str, Any]]:
    result = list(CONSUMABLE_STRATEGIES)
    if standard:
        std_low = standard.lower()
        if std_low.startswith("api"):
            result = [s for s in result if str(s.get("standard_scope") or "").startswith("API")]
        elif "asme" in std_low:
            result = [s for s in result if str(s.get("standard_scope") or "").startswith("ASME")]
    if process:
        p_up = process.upper()
        filtered = []
        for s in result:
            procs = s.get("compatible_processes")
            if isinstance(procs, list) and p_up in [str(x).upper() for x in procs]:
                filtered.append(s)
        result = filtered
    return result

def get_materials_catalog() -> Dict[str, Any]:
    from backend.engines.thermal_engine import get_material_chemistry, get_material_metallurgy

    def _enrich(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        enriched = []
        for m in items:
            d = dict(m)
            name = d.get("grade") or d.get("spec") or d.get("name") or ""
            meta = get_material_metallurgy(name)
            d["chemistry"] = get_material_chemistry(name)
            d["ce_iiw"] = meta.get("ce_iiw")
            d["pcm"] = meta.get("pcm")
            d["chemistry_source"] = meta.get("chemistry_source")
            enriched.append(d)
        return enriched

    api_strats = [s for s in CONSUMABLE_STRATEGIES if str(s.get("standard_scope") or "").startswith("API")]
    asme_strats = [s for s in CONSUMABLE_STRATEGIES if str(s.get("standard_scope") or "").startswith("ASME")]
    return {
        "pipes": PIPE_DIMENSIONS,
        "api5l": _enrich(API5L_MATERIALS),
        "asme": _enrich(ASME_MATERIALS),
        "fillers": FILLER_METALS,
        "standards": ["API 1104", "ASME Section IX", "EN ISO 15614-1"],
        "application_methods": [
            {"id": "manual", "name": "Manuel (Manual)", "rule_set": "API 1104 Sec. 5 / ASME Sec. IX"},
            {"id": "semiautomatic", "name": "Yarı-Otomatik (Semiautomatic)", "rule_set": "API 1104 Sec. 5 / ASME Sec. IX"},
            {"id": "mechanized", "name": "Mekanize (Mechanized)", "rule_set": "API 1104 Sec. 12 (Çap Essential Variable)"},
            {"id": "automatic", "name": "Otomatik (Automatic)", "rule_set": "API 1104 Sec. 12 (Çap Essential Variable)"}
        ],
        "positions": {
            "api1104": [
                "1G (Döner / Roll)", "5G (Sabit / Fixed Horizontal)", "6G (Sabit 45°)", "2G (Sabit Dikey)",
                "1F (Döner Köşe / Flat Fillet)", "2F (Yatay Köşe / Horizontal Fillet)",
                "3F (Düşey Köşe / Vertical Fillet)", "4F (Tavan Köşe / Overhead Fillet)",
                "5F (Sabit Yatay Boru Köşe / Fixed Pipe Fillet)", "6F (45° Eğimli Boru Köşe / Inclined Pipe Fillet)",
            ],
            "asme": [
                "1G (Flat)", "2G (Horizontal)", "3G (Vertical)", "4G (Overhead)",
                "5G (Pipe Horizontal Fixed)", "6G (Pipe Inclined 45°)", "6GR (Restricted Ring)",
                "1F (Flat Fillet)", "2F (Horizontal Fillet)", "3F (Vertical Fillet)",
                "4F (Overhead Fillet)", "5F (Pipe Fixed Horizontal Fillet)", "6F (Pipe 45° Inclined Fillet)",
            ],
            "iso15614": [
                "PA / 1G (Flat)", "PC / 2G (Horizontal)", "PF-PG / 3G (Vertical)",
                "PE / 4G (Overhead)", "PH-PJ / 5G (Pipe Fixed)", "H-L045 / 6G (Pipe 45°)",
                "PA / 1F (Flat Fillet)", "PB / 2F (Horizontal Fillet)", "PF-PG / 3F (Vertical Fillet)",
                "PD / 4F (Overhead Fillet)", "PH-PJ / 5F (Pipe Fixed Fillet)", "H-L045 / 6F (Pipe 45° Fillet)",
            ],
        },
        "joint_types": [
            "Single-V (Tek V)", "Compound-V (Birleşik V)", "Square (Küt Ağız)", 
            "Single-Bevel (Tek Yarıklı)", "Single-U (U-Ağzı)", "Single-J (J-Ağzı)"
        ],
        "strategies": CONSUMABLE_STRATEGIES,
        "strategies_by_standard": {
            "API 1104": api_strats,
            "ASME Section IX": asme_strats
        },
        "brands": [
            "Lincoln Electric",
            "Böhler Welding",
            "Gedik / GeKa",
            "ESAB",
            "Magmaweld",
            "AS Kaynak"
        ]
    }

# NOT: init_db() import aninda cagrilmaz; cagri backend.main lifespan hook'undan yapilir.
# (Import-side-effect DB yazma onlendi; testler ve worker importlari guvenli.)
if __name__ == "__main__":
    init_db()
