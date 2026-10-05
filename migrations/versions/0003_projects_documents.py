"""Proje yönetimi ve PQR belge (test sonuç raporu) arşivi

Revision ID: 0003_projects_documents
Revises: 0002_wpq
Create Date: 2026-09-24
"""
from alembic import op

revision = "0003_projects_documents"
down_revision = "0002_wpq"
branch_labels = None
depends_on = None


def _column_exists(table: str, column: str) -> bool:
    from alembic import context
    bind = context.get_bind()
    rows = bind.exec_driver_sql(f"PRAGMA table_info({table})").fetchall()
    return any(r[1] == column for r in rows)


def upgrade() -> None:
    op.execute("""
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
    op.execute("""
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
    op.execute("""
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
    op.execute("""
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

    for table in ("pwps_records", "pqr_records", "audit_records"):
        if not _column_exists(table, "project_id"):
            op.execute(f"ALTER TABLE {table} ADD COLUMN project_id INTEGER")
    if not _column_exists("pqr_records", "registration_note"):
        op.execute("ALTER TABLE pqr_records ADD COLUMN registration_note TEXT")

    op.execute("CREATE INDEX IF NOT EXISTS idx_pwps_project ON pwps_records(project_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_pqr_project ON pqr_records(project_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_audit_project ON audit_records(project_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_pqr_docs_pqr ON pqr_documents(pqr_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_project_members_project ON project_members(project_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_project_docs_project ON project_documents(project_id)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS pqr_documents")
    op.execute("DROP TABLE IF EXISTS project_documents")
    op.execute("DROP TABLE IF EXISTS project_members")
    op.execute("DROP TABLE IF EXISTS projects")
