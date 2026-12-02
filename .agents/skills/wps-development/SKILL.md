---
name: wps-development
description: Maintain or extend WeldEngineAI (WPS Platform) with international welding code accuracy, awareness of the FastAPI/SQLite/Vanilla-JS architecture, graph-assisted impact analysis, and mandatory regression validation. Use when modifying welding rules, position matrices, thermal calculations, PDF reports, UI workflows, or packaging.
---

# WeldEngineAI (WPS) Development

Use this skill for feature development, bug fixes, and standards audits in WeldEngineAI.

## First Reads

1. Read `AGENTS.md` for Ponytail engineering rules and domain standards constraints.
2. Read `PROJECT_INDEX.md` for architecture, modules, and operational commands.
3. Read `.graphify/GRAPH_REPORT.md` (or rebuild via `python3 .agents/skills/graphify/scripts/graphify.py build`) to check hub modules, route surfaces, DB table consumers, and test mappings.

## Architecture & Working Rules

- **Backend Engines (`backend/engines/`):**
  - `asme_engine.py`, `api1104_engine.py`, `iso15614_engine.py`, `thermal_engine.py`, `wpq_engine.py`, `ndt_engine.py`, `consumable_engine.py`, `heat_input.py`
  - Modular subpackages: `pwps/`, `pqr/`, `audit/`, `pdf/`
- **Routes (`backend/routes/`) & Database (`backend/database/`, `migrations/`):**
  - Keep database access inside `db_connection()` context manager (`backend/database/db.py`).
  - Keep schema changes synchronized with Alembic migrations under `migrations/versions/`.
- **Frontend (`static/index.html`, `static/js/app.js`, `static/js/modules/`):**
  - Keep UI changes aligned across pWPS, PQR, Audit, WPQ, PDF export, and 3D simulators (`pipe_3d.js`, `position_3d.js`, `joint_simulator.js`).
  - If any new Tailwind utility class is added in HTML or JS, rebuild with `npm run build:css` and bump `tailwind.css?v=` in `static/index.html`.
- **Standards Fidelity:**
  - Strictly follow **API 1104 (22nd Ed. + Addendum 1)**, **ASME BPVC Section IX (2023)**, **ASME Section VIII Div 1 (UCS-66)**, **ASME B31.8**, **EN ISO 15614-1**, **EN 1011-2**, and **EN ISO 6947**.
  - Treat formula, position-matrix, thickness/diameter range, or acceptance-criteria edits as safety-relevant; always add or update deterministic unit/oracle tests.

## Validation Commands

```bash
python3 -m pytest tests/ -q
ruff check backend/
mypy backend/
node --check static/js/app.js
bash .opencode/hooks/security-scan.sh
bash .opencode/hooks/code-quality.sh
bash .opencode/hooks/thermal-validation.sh
bash .opencode/hooks/api-contract.sh
```
