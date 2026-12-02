"""Test ortamı izolasyonu.

1. Yüklenen belgeler geçici bir WPS_UPLOAD_DIR altında tutulur.
2. Gerçek geliştirme DB'si (backend/wps_platform.db) kirletilmez; testler
   başlangıçta alınan geçici bir kopya üzerinde çalışır.
"""

import os
import shutil
import tempfile
from pathlib import Path

_TMP_DIR = tempfile.mkdtemp(prefix="wps_test_")
os.environ.setdefault("WPS_UPLOAD_DIR", os.path.join(_TMP_DIR, "uploads"))

_REAL_DB = Path(__file__).resolve().parent.parent / "backend" / "wps_platform.db"
_TEST_DB = Path(_TMP_DIR) / "test_wps_platform.db"
if _REAL_DB.exists():
    shutil.copy(_REAL_DB, _TEST_DB)

import backend.database.db as db  # noqa: E402
import backend.database.migrate as migrate  # noqa: E402

db.DB_PATH = _TEST_DB
migrate.DB_PATH = _TEST_DB

# Temiz CI klonlarında (backend/wps_platform.db yokken) migrasyonlar ve demo veriler hazır olmalı.
migrate.run_migrations()
db.init_db()

from backend.main import seed_demo_records  # noqa: E402
seed_demo_records()
