"""Hot-tap fitting/view ve katman varsayılanları kolonları

Revision ID: 0004_hot_tap_and_layer_settings
Revises: 0003_projects_documents
Create Date: 2026-12-02
"""
from alembic import op

revision = "0004_hot_tap_and_layer_settings"
down_revision = "0003_projects_documents"
branch_labels = None
depends_on = None


def _table_exists(table: str) -> bool:
    from alembic import context
    bind = context.get_bind()
    row = bind.exec_driver_sql(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table,),
    ).fetchone()
    return row is not None


def _column_exists(table: str, column: str) -> bool:
    from alembic import context
    bind = context.get_bind()
    rows = bind.exec_driver_sql(f"PRAGMA table_info({table})").fetchall()
    return any(r[1] == column for r in rows)


def _add_column_if_missing(table: str, column: str, ddl_type: str) -> None:
    if _table_exists(table) and not _column_exists(table, column):
        op.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl_type}")


def upgrade() -> None:
    _add_column_if_missing("projects", "layer_settings", "TEXT")

    _add_column_if_missing("pwps_records", "layer_settings", "TEXT")
    _add_column_if_missing("pwps_records", "hot_tap_fitting", "TEXT DEFAULT 'split_tee'")
    _add_column_if_missing("pwps_records", "hot_tap_view", "TEXT DEFAULT 'fillet'")
    _add_column_if_missing("pwps_records", "fitting_thickness_mm", "REAL DEFAULT 9.5")

    _add_column_if_missing("pqr_records", "backgouged_root", "INTEGER DEFAULT 0")
    _add_column_if_missing("pqr_records", "backing_used", "INTEGER DEFAULT 0")
    _add_column_if_missing("pqr_records", "joint_type", "TEXT DEFAULT 'Single-V'")
    _add_column_if_missing("pqr_records", "hot_tap_fitting", "TEXT DEFAULT 'split_tee'")
    _add_column_if_missing("pqr_records", "hot_tap_view", "TEXT DEFAULT 'fillet'")


def downgrade() -> None:
    # SQLite geriye dönük sütun silmeyi tüm sürümlerde güvenli desteklemediğinden no-op.
    pass
