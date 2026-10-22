"""
PQR Export Engine - Exports filtered PQR archives into standard CSV and formatted Microsoft Excel (XLSX) spreadsheets.
"""

import io
import csv
from typing import List, Dict, Any, Tuple

PQR_EXPORT_COLUMNS: List[Tuple[str, str]] = [
    ("pqr_number", "PQR No"),
    ("project_code", "Proje Kodu"),
    ("project_name", "Proje Adı"),
    ("pwps_number", "pWPS No"),
    ("standard", "Standart"),
    ("category", "Kategori"),
    ("application_method", "Uygulama Yöntemi"),
    ("manufacturing_type", "İmalat Türü"),
    ("pipe_od_mm", "Çap (OD mm)"),
    ("wall_thickness_mm", "Et Kalınlığı (mm)"),
    ("base_metal_1", "Ana Malzeme"),
    ("welding_process", "Kaynak Prosesi"),
    ("position", "Pozisyon"),
    ("progression", "İlerleme"),
    ("status", "Tescil Durumu"),
    ("doc_status", "Belge Durumu"),
    ("doc_count", "Belge Sayısı"),
    ("missing_docs_labels", "Eksik Belgeler"),
    ("certified_by", "Onaylayan"),
    ("certified_date", "Onay Tarihi"),
    ("created_at", "Kayıt Tarihi"),
]


def _safe_cell(value: Any) -> Any:
    """CSV/Excel formül enjeksiyonunu (OWASP) önler: = + - @ \\t \\r ile başlayan metinleri kaçırır."""
    if not isinstance(value, str) or not value:
        return value
    first = value[0]
    if first in ("=", "+", "@", "\t", "\r"):
        return "'" + value
    if first == "-" and not value[1:].replace(".", "", 1).isdigit():
        return "'" + value
    return value


def generate_pqr_xlsx_bytes(rows: List[Dict[str, Any]], columns: List[Tuple[str, str]] = PQR_EXPORT_COLUMNS) -> bytes:
    """Generates formatted Excel workbook bytes for PQR archive."""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font
    except ImportError:
        raise RuntimeError("openpyxl paketi kurulu değil.")

    wb = Workbook()
    ws = wb.active
    ws.title = "PQR Arsivi"
    for col_idx, (_, label) in enumerate(columns, start=1):
        cell = ws.cell(row=1, column=col_idx, value=label)
        cell.font = Font(bold=True)
    for row_idx, row in enumerate(rows, start=2):
        for col_idx, (key, _) in enumerate(columns, start=1):
            value = row.get(key)
            if isinstance(value, list):
                value = ", ".join(str(v) for v in value)
            ws.cell(row=row_idx, column=col_idx, value=_safe_cell(value))
    buf_xlsx = io.BytesIO()
    wb.save(buf_xlsx)
    return buf_xlsx.getvalue()


def generate_pqr_csv_bytes(rows: List[Dict[str, Any]], columns: List[Tuple[str, str]] = PQR_EXPORT_COLUMNS) -> bytes:
    """Generates UTF-8 with BOM CSV bytes for PQR archive."""
    buf_csv = io.StringIO()
    writer = csv.writer(buf_csv, delimiter=";")
    writer.writerow([label for _, label in columns])
    for row in rows:
        out = []
        for key, _ in columns:
            value = row.get(key)
            if isinstance(value, list):
                value = ", ".join(str(v) for v in value)
            out.append(_safe_cell(value))
        writer.writerow(out)
    return ("\ufeff" + buf_csv.getvalue()).encode("utf-8")
