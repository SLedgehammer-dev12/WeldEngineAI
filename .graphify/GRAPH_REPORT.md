# WeldEngineAI Knowledge Graph Report

Generated deterministically by `.agents/skills/graphify/scripts/graphify.py`.

## Summary
- **Total Nodes:** 1486
- **Total Edges:** 12325
- **Files Indexed:** 164 (153 Python, 11 JS)
- **Classes & Functions:** 1255
- **FastAPI Routes:** 59
- **SQLite Tables:** 8

## Top Internal Hubs (Highest Import Fan-In)
- `backend.engines.audit.base` (40 internal imports)
- `backend.main` (36 internal imports)
- `backend.database.seed_data` (24 internal imports)
- `backend.engines.api1104_engine` (24 internal imports)
- `backend.engines.thermal_engine` (18 internal imports)
- `backend.engines.audit_engine` (17 internal imports)
- `backend.database.db` (16 internal imports)
- `backend.engines.asme_engine` (15 internal imports)
- `backend.engines.heat_input` (12 internal imports)
- `backend.engines.iso15614_engine` (11 internal imports)
- `backend.routes.pwps` (11 internal imports)
- `backend.validation` (10 internal imports)

## Largest Source Modules (by Line Count)
- `static/js/app.js` — 6045 lines, 130 symbols
- `backend/database/seed_data.py` — 4343 lines, 4 symbols
- `static/js/pipe_3d.js` — 2652 lines, 4 symbols
- `static/js/joint_simulator.js` — 2109 lines, 4 symbols
- `static/js/position_3d.js` — 1850 lines, 3 symbols
- `vendor/ponytail/benchmarks/agentic/tasks.py` — 1544 lines, 32 symbols
- `backend/engines/thermal_engine.py` — 1437 lines, 20 symbols
- `backend/engines/api1104_engine.py` — 1336 lines, 11 symbols
- `backend/engines/pdf/pqr.py` — 1118 lines, 4 symbols
- `backend/engines/pdf/wps.py` — 1069 lines, 6 symbols
- `backend/engines/iso15614_engine.py` — 972 lines, 8 symbols
- `backend/routes/pqr.py` — 833 lines, 19 symbols

## SQLite Database Tables & Consumers
- `audit_records`: `backend/database/db.py`, `backend/routes/audit.py`, `backend/routes/projects.py`
- `pqr_documents`: `backend/database/db.py`, `backend/documents.py`, `backend/routes/pqr.py`, `backend/routes/projects.py`, `backend/storage.py`
- `pqr_records`: `backend/database/db.py`, `backend/database/migrate.py`, `backend/database/numbering.py`, `backend/main.py`, `backend/routes/audit.py`, `backend/routes/pqr.py`, `backend/routes/projects.py`
- `project_documents`: `backend/database/db.py`, `backend/routes/projects.py`, `backend/storage.py`
- `project_members`: `backend/database/db.py`, `backend/routes/projects.py`
- `projects`: `backend/database/db.py`, `backend/main.py`, `backend/routes/pqr.py`, `backend/routes/projects.py`, `backend/routes/pwps.py`, `backend/storage.py`
- `pwps_records`: `backend/database/db.py`, `backend/database/migrate.py`, `backend/database/numbering.py`, `backend/routes/pqr.py`, `backend/routes/projects.py`, `backend/routes/pwps.py`
- `wpq_records`: `backend/routes/wpq.py`

## FastAPI Route Surface
- `GET /` -> `backend/main.py:get_root` (L292)
- `GET /health` -> `backend/main.py:health_check` (L299)
- `POST /api/audit/run` -> `backend/routes/audit.py:run_audit` (L88)
- `POST /api/audit/download-pdf` -> `backend/routes/audit.py:download_audit_pdf` (L133)
- `POST /api/audit/download-pwps-pdf` -> `backend/routes/audit.py:download_pwps_pdf_endpoint` (L150)
- `GET /api/audit/list` -> `backend/routes/audit.py:list_audits` (L167)
- `GET /api/materials/catalog` -> `backend/routes/materials.py:get_catalog` (L16)
- `GET /api/materials/heat-input-table` -> `backend/routes/materials.py:get_heat_input_table` (L20)
- `GET /api/materials/consumables-audit` -> `backend/routes/materials.py:get_consumables_audit` (L29)
- `POST /api/materials/en1011-preheat` -> `backend/routes/materials.py:en1011_preheat` (L46)
- `GET /api/materials/t8-5` -> `backend/routes/materials.py:t8_5` (L62)
- `GET /api/materials/strategies` -> `backend/routes/materials.py:get_strategies` (L67)
- `GET /api/materials/asme-ucs66-check` -> `backend/routes/materials.py:check_ucs66` (L71)
- `POST /api/ndt/evaluate` -> `backend/routes/ndt.py:ndt_evaluate` (L34)
- `POST /api/pqr/specimen-plan` -> `backend/routes/pqr.py:get_specimen_plan` (L134)
- `POST /api/pqr/evaluate-tensile` -> `backend/routes/pqr.py:evaluate_tensile` (L145)
- `POST /api/pqr/evaluate-test` -> `backend/routes/pqr.py:evaluate_test` (L157)
- `POST /api/pqr/save` -> `backend/routes/pqr.py:save_pqr` (L182)
- `POST /api/pqr/register` -> `backend/routes/pqr.py:register_pqr` (L273)
- `GET /api/pqr/{pqr_id}/documents` -> `backend/routes/pqr.py:list_pqr_documents` (L437)
- `GET /api/pqr/{pqr_id}/documents/checklist` -> `backend/routes/pqr.py:get_pqr_document_checklist` (L459)
- `GET /api/pqr/{pqr_id}/checklist` -> `backend/routes/pqr.py:get_pqr_document_checklist` (L459)
- `POST /api/pqr/{pqr_id}/documents` -> `backend/routes/pqr.py:upload_pqr_document` (L469)
- `GET /api/pqr/{pqr_id}/documents/{document_id}/download` -> `backend/routes/pqr.py:download_pqr_document` (L555)
- `DELETE /api/pqr/{pqr_id}/documents/{document_id}` -> `backend/routes/pqr.py:delete_pqr_document` (L589)
- `GET /api/pqr/export` -> `backend/routes/pqr.py:export_pqrs` (L670)
- `GET /api/pqr/missing-documents` -> `backend/routes/pqr.py:list_missing_documents` (L704)
- `GET /api/pqr/list` -> `backend/routes/pqr.py:list_pqrs` (L734)
- `GET /api/pqr/all` -> `backend/routes/pqr.py:list_pqrs` (L734)
- `GET /api/pqr/{pqr_id}` -> `backend/routes/pqr.py:get_pqr` (L756)
- `GET /api/pqr/{pqr_id}/pdf` -> `backend/routes/pqr.py:download_pqr_pdf` (L779)
- `GET /api/projects/storage/usage` -> `backend/routes/projects.py:get_storage_usage` (L120)
- `POST /api/projects/storage/cleanup` -> `backend/routes/projects.py:cleanup_storage` (L125)
- `GET /api/projects` -> `backend/routes/projects.py:list_projects` (L139)
- `POST /api/projects` -> `backend/routes/projects.py:create_project` (L197)
- `GET /api/projects/{project_id}` -> `backend/routes/projects.py:get_project` (L232)
- `PATCH /api/projects/{project_id}` -> `backend/routes/projects.py:update_project` (L317)
- `PUT /api/projects/{project_id}/layer-settings` -> `backend/routes/projects.py:set_project_layer_settings` (L353)
- `DELETE /api/projects/{project_id}` -> `backend/routes/projects.py:delete_project` (L373)
- `GET /api/projects/{project_id}/next-number` -> `backend/routes/projects.py:get_next_number` (L408)
- `GET /api/projects/{project_id}/members` -> `backend/routes/projects.py:list_members` (L423)
- `POST /api/projects/{project_id}/members` -> `backend/routes/projects.py:add_member` (L436)
- `DELETE /api/projects/{project_id}/members/{member_id}` -> `backend/routes/projects.py:delete_member` (L454)
- `GET /api/projects/{project_id}/documents` -> `backend/routes/projects.py:list_project_documents` (L474)
- `POST /api/projects/{project_id}/documents` -> `backend/routes/projects.py:upload_project_document` (L490)
- `GET /api/projects/{project_id}/documents/{document_id}/download` -> `backend/routes/projects.py:download_project_document` (L540)
- `DELETE /api/projects/{project_id}/documents/{document_id}` -> `backend/routes/projects.py:delete_project_document` (L572)
- `POST /api/pwps/recalculate-pass` -> `backend/routes/pwps.py:recalculate_pass` (L35)
- `POST /api/pwps/generate-passes` -> `backend/routes/pwps.py:generate_passes` (L76)
- `POST /api/pwps/thermal-recommendations` -> `backend/routes/pwps.py:get_thermal_recommendations_endpoint` (L105)
- `POST /api/pwps/validate-param` -> `backend/routes/pwps.py:validate_param` (L134)
- `POST /api/pwps/save` -> `backend/routes/pwps.py:save_pwps` (L263)
- `GET /api/pwps/list` -> `backend/routes/pwps.py:list_pwps` (L320)
- `GET /api/pwps/{pwps_id}` -> `backend/routes/pwps.py:get_pwps` (L344)
- `POST /api/wpq/evaluate` -> `backend/routes/wpq.py:wpq_evaluate` (L43)
- `POST /api/wpq/save` -> `backend/routes/wpq.py:wpq_save` (L54)
- `GET /api/wpq/list` -> `backend/routes/wpq.py:wpq_list` (L98)
- `GET /api/wpq/{wpq_id}` -> `backend/routes/wpq.py:wpq_get` (L115)
- `POST /api/wpq/check` -> `backend/routes/wpq.py:wpq_check` (L132)
