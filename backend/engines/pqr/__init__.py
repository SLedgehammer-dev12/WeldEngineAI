"""
PQR Domain Package - Modular architecture for PQR specimen planning, test evaluation, fit check, and exports.
"""

from backend.engines.pqr.schemas import (
    SpecimenPlanRequest,
    SavePQRRequest,
    RegisterPQRRequest,
    EvaluateTestRequest
)
from backend.engines.pqr.fit_check import (
    compute_fit_check,
    KERF_MM,
    MIN_GAP_MM
)
from backend.engines.pqr.evaluation import (
    evaluate_tensile_logic,
    evaluate_pqr_test_result_logic,
    collect_test_failures
)
from backend.engines.pqr.planning import (
    compute_specimen_plan_logic
)
from backend.engines.pqr.export import (
    PQR_EXPORT_COLUMNS,
    generate_pqr_xlsx_bytes,
    generate_pqr_csv_bytes
)

__all__ = [
    "SpecimenPlanRequest",
    "SavePQRRequest",
    "RegisterPQRRequest",
    "EvaluateTestRequest",
    "compute_fit_check",
    "KERF_MM",
    "MIN_GAP_MM",
    "evaluate_tensile_logic",
    "evaluate_pqr_test_result_logic",
    "collect_test_failures",
    "compute_specimen_plan_logic",
    "PQR_EXPORT_COLUMNS",
    "generate_pqr_xlsx_bytes",
    "generate_pqr_csv_bytes"
]
