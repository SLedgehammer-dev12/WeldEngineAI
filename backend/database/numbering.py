"""
Proje bazlı doküman numaralandırma yardımcıları.

Şema:
- Projeli  : {PREFIX}-{PROJE_KODU}-{NNN}   (örn. PQR-AB12-003)
- Projesiz : {PREFIX}-{YIL}-{NNN}          (örn. pWPS-2026-014)

Numara, mevcut kayıtların en büyük sıra değerinden üretilir; UNIQUE kısıtı
yarış durumuna karşı son savunmadır (kayıt uçları çakışmada yeniden dener).
"""

import re
from datetime import datetime
from typing import Optional


def _normalize_code(project_code: Optional[str]) -> str:
    code = (project_code or "").strip().upper()
    code = re.sub(r"[^A-Z0-9_\-]", "-", code)
    code = re.sub(r"-{2,}", "-", code).strip("-")
    return code


def next_document_number(
    conn,
    kind: str,
    project_code: Optional[str] = None,
    year: Optional[int] = None,
) -> str:
    kind_upper = (kind or "").upper()
    if kind_upper == "PQR":
        table, col, prefix = "pqr_records", "pqr_number", "PQR"
    elif kind_upper in ("PWPS", "WPS"):
        table, col, prefix = "pwps_records", "doc_number", "pWPS"
    else:
        raise ValueError(f"Desteklenmeyen doküman türü: {kind}")

    code = _normalize_code(project_code)
    base = f"{prefix}-{code}" if code else f"{prefix}-{year or datetime.now().year}"

    # LIKE jokerlerinden koru: normalize edilmiş kod '_' içerebilir (örn. PROJE_A).
    # Sondaki '%' joker olarak kalır; yalnızca taban kısmı kaçırılır.
    escaped_base = base.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    rows = conn.execute(
        f"SELECT {col} FROM {table} WHERE {col} LIKE ? ESCAPE '\\'",
        (f"{escaped_base}-%",),
    ).fetchall()

    pattern = re.compile(re.escape(base) + r"-(\d+)$")
    max_n = 0
    for (val,) in rows:
        m = pattern.match(val or "")
        if m:
            max_n = max(max_n, int(m.group(1)))
    return f"{base}-{max_n + 1:03d}"
