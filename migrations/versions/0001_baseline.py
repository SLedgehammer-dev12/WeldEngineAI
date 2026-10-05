"""Baseline schema (pwps_records, pqr_records, audit_records)

Revision ID: 0001_baseline
Revises:
Create Date: 2026-01-01
"""
from alembic import op

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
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
        status TEXT DEFAULT 'DRAFT'
    )
    """)
    op.execute("""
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
        certified_by TEXT,
        certified_date TEXT,
        status TEXT DEFAULT 'CERTIFIED',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    op.execute("""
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


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS audit_records")
    op.execute("DROP TABLE IF EXISTS pqr_records")
    op.execute("DROP TABLE IF EXISTS pwps_records")
