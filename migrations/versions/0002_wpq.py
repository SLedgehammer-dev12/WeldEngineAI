"""WPQ (Welder Performance Qualification) tablosu

Revision ID: 0002_wpq
Revises: 0001_baseline
Create Date: 2026-01-02
"""
from alembic import op

revision = "0002_wpq"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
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


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS wpq_records")
