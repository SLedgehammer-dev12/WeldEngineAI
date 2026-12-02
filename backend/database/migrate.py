"""
Alembic programatik migrasyon çalıştırıcı.
- Mevcut (legacy) DB'de tablolar var ama alembic_version yoksa: baseline'a stamp eder (veri korunur).
- Sonra upgrade head uygular.

Alembic kurulu değilse sessizce atlanır (uygulama init_db ile yine çalışır).
"""

import sqlite3
import logging

from backend.version import get_resource_root
from .db import DB_PATH

BASE_DIR = get_resource_root()
logger = logging.getLogger(__name__)


def _table_exists(conn, name: str) -> bool:
    cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (name,))
    return cur.fetchone() is not None


def run_migrations() -> bool:
    alembic_ini = BASE_DIR / "alembic.ini"
    migrations_dir = BASE_DIR / "migrations"
    if not alembic_ini.is_file() or not migrations_dir.is_dir():
        logger.warning("alembic.ini veya migrations/ bulunamadı, migrasyon atlandı.")
        return False
    try:
        from alembic.config import Config
        from alembic import command
    except Exception as e:  # alembic yoksa
        logger.warning(f"Alembic bulunamadı, migrasyon atlandı: {e}")
        return False

    cfg = Config(str(alembic_ini))
    cfg.set_main_option("script_location", str(migrations_dir))
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{DB_PATH}")

    # Legacy DB tespiti: tablolar var ama alembic_version yok -> baseline stamp
    if DB_PATH.exists():
        try:
            conn = sqlite3.connect(str(DB_PATH))
            has_tables = _table_exists(conn, "pqr_records") or _table_exists(conn, "pwps_records")
            has_version = _table_exists(conn, "alembic_version")
            conn.close()
            if has_tables and not has_version:
                command.stamp(cfg, "head")
                logger.info("Alembic: mevcut DB baseline'a stamp edildi (veri korundu).")
        except Exception as e:
            logger.warning(f"Alembic stamp sırasında uyarı: {e}")

    command.upgrade(cfg, "head")
    return True
