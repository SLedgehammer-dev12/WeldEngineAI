# Project Index: WeldEngineAI (WPS Platform)

> Machine-generated repository index for LLM agents and developers.
> Updated: 2026-12-02 | Stack: Python 3.12+ (FastAPI), SQLite/Alembic (rev 0004), ReportLab, Vanilla JS SPA, Three.js 3D

---

## 1. Architectural Overview

WeldEngineAI is an engineering-grade welding procedure specification (pWPS/WPS), qualification record (PQR), welder qualification (WPQ), NDT acceptance, and compliance audit system complying with **API 1104 (22nd Ed. w/ Addendum 1)**, **ASME Section IX (2023)**, **ASME Section VIII Div 1 (UCS-66 / App. 12)**, **ASME B31.8**, **EN ISO 15614-1:2017**, and **EN 1011-2**.

```mermaid
graph TD
    UI["Client SPA: index.html + app.js + modules/*"] -->|HTTP / JSON| API["FastAPI Gateway: backend/main.py"]
    UI -->|WebGL| T3D["Three.js 3D: pipe_3d, position_3d, joint_simulator, pqr_forecast_3d"]
    
    API --> R1["Materials & Thermal: routes/materials.py"]
    API --> R2["pWPS Generator: routes/pwps.py"]
    API --> R3["PQR & Docs: routes/pqr.py"]
    API --> R4["WPS Audit: routes/audit.py"]
    API --> R5["Welder WPQ: routes/wpq.py"]
    API --> R6["Projects: routes/projects.py"]
    API --> R7["NDT Router: routes/ndt.py"]
    
    R1 --> E_TH["Thermal Engine: EN 1011-2 t8/5 & Preheat"]
    R2 --> E_ASME["ASME Engine: QW-451 / QW-403 / UCS-66"]
    R2 --> E_API["API 1104 Engine: Sec 5 / Sec 10 / Sec 12 / Annex B"]
    R2 --> E_ISO["ISO Engine: EN ISO 15614-1 Level 1/2"]
    R3 --> E_PDF["PDF Engine: ReportLab Certificates"]
    R4 --> E_AUD["Audit Engine: Compliance Rule Checker"]
    R5 --> E_WPQ["WPQ Engine: QW-452 / API Sec 6"]
    
    R3 --> DB[("SQLite: wps_platform.db (8 tables)")]
    R6 --> FS[("Storage: uploads/")]
```

---

## 2. Key Directories and Modules

- `run.py` / `run_app.py`: Uvicorn server launcher (`127.0.0.1:8055`) and desktop browser-auto-open wrapper for macOS/Windows frozen bundles.
- `backend/main.py`: FastAPI server setup, lifespan DB auto-migration + seed idempotency, API key security guard, and 7 router mounts (59 total HTTP routes).
- `backend/database/`:
  - `db.py` (367 lines): SQLite `db_connection()` context manager, schema initialization, and materials/positions/strategies catalog API.
  - `seed_data.py` (4343 lines): Reference welding materials (API 5L Grade B to X80, ASME P-No 1 to 15E), filler metals catalog with manufacturer datasheets, and standard tables.
  - `numbering.py`: Project-isolated sequential document number generator (`WPS-PRJ-001`).
  - `migrate.py`: Programmatic Alembic migration runner on app startup (auto-creates parent directory for packaged desktop runs).
- `backend/engines/`:
  - `asme_engine.py` (765 lines): ASME Section IX QW-451 thickness/diameter qualification ranges, QW-403.6 impact limits, and Section VIII Div 1 UCS-66 / UCS-66.1 / UCS-68(c) MDMT exemption engine.
  - `api1104_engine.py` (1293 lines): API 1104 22nd Ed. (incl. Addendum 1) Section 5/10/12 qualification, Table 8 undercut, and Annex B in-service sleeve rules.
  - `iso15614_engine.py` (972 lines): EN ISO 15614-1:2017+A1:2019 Level 1 (ASME IX aligned) and Level 2 qualification engine with ISO/TR 15608 material groupings, Table 5/6/7 ranges, Table 1 test matrices, and Table 2 HV10 hardness limits.
  - `thermal_engine.py` (1437 lines): EN 1011-2 Method A/B preheat, 2D/3D cooling time ($t_{8/5}$), and hydrogen bakeout calculations.
  - `audit_engine.py` & `backend/engines/audit/`: Multi-variable automated WPS vs. PQR compliance verification engine (`base.py`, `composer.py`, `checks/*` including `position_progression.py`).
  - `pdf_engine.py` & `backend/engines/pdf/`: ReportLab PDF modular architecture (`base.py`, `drawings.py`, `audit.py`, `wps.py`, `pqr.py`).
  - `pwps/`: Modular pWPS generation engine (`schemas.py`, `consumables.py`, `geometry.py`, `models.py`, `generator.py`).
  - `pqr/`: Modular PQR destructive test planning, fit check, test result evaluation, and export engine.
  - `wpq_engine.py`: Welder Performance Qualification groove (`1G`–`6GR`) and fillet (`1F`–`6F`) position/thickness/diameter evaluator.
  - `heat_input.py`, `consumable_engine.py`, `ndt_engine.py`: Heat input efficiency, consumable envelope, and NDT Section 9 flaw evaluation engines.
- `static/`:
  - `static/index.html`: Responsive single-page application dashboard with self-hosted Tailwind CSS / Three.js / Lucide assets.
  - `static/js/app.js` (6041 lines): Master UI controller, pWPS/PQR workflows, dynamic position/consumable filters, and API integration.
  - `static/js/modules/`: Modular frontend submodules (`wpq.js`, `autosave.js`, `audit.js`, `projects.js`).
  - `static/js/pipe_3d.js`, `joint_simulator.js`, `position_3d.js`, `pqr_forecast_3d.js`, `heat_gauge.js`: Three.js 3D visualizers and SVG heat-input gauge.
  - `static/sims/`: Standalone 3D simulators (`hottap-live.html`, `multipass-weld-live.html`, `pqr-specimen-live.html`).
- `installer/` & `.github/workflows/`: PyInstaller spec, Inno Setup script, macOS `.dmg` & Windows `.exe`/`.zip` CI/Release workflows (`ci.yml`, `release.yml`), and release notes (`docs/WHATS_NEW.md`, `docs/RELEASE_NOTES_v1.0.md`).
- `.agents/skills/`: Domain and engineering skills including `graphify`, `wps-development`, `repo-indexer`, `thermal-validation`, `test-oracle`, `security-scan`, `code-quality`, `api-contract`, `dependency-audit`.
- `.graphify/`: Deterministic AST knowledge graph (`graph.json` + `GRAPH_REPORT.md`) generated by `graphify`.
- `tests/`: Automated Pytest test suite (646+ tests passing).
- `migrations/`: Alembic database version control scripts (`0001_baseline` through `0004_hot_tap_and_layer_settings`).

---

## 3. Critical Files by Importance

1. `backend/main.py`: Central routing, security middleware, and server configuration entry point.
2. `backend/engines/audit_engine.py` & `backend/engines/audit/base.py`: Primary business engine auditing WPS compliance against PQR.
3. `backend/engines/asme_engine.py`: ASME Section IX qualification range calculation rules.
4. `backend/engines/api1104_engine.py`: Pipeline welding standard qualification range calculation rules.
5. `backend/engines/thermal_engine.py`: Thermodynamic cooling rate and preheat determination models.
6. `backend/engines/pdf_engine.py` & `backend/engines/pdf/base.py`: Official document certification rendering engine.
7. `backend/database/seed_data.py`: Central repository of verified manufacturer filler metal datasheets and material properties.
8. `static/js/app.js`: SPA frontend controller.

---

## 4. Operational Commands

- **Start Dev Server**: `python3 run.py` (Runs on `http://127.0.0.1:8055`)
- **Execute Tests**: `python3 -m pytest tests/ -q`
- **Build Codebase Graph**: `python3 .agents/skills/graphify/scripts/graphify.py build`
- **Check Graph Impact**: `python3 .agents/skills/graphify/scripts/graphify.py impact <file_or_symbol>`
- **Lint & Typecheck**: `ruff check backend/ && mypy backend/`
- **Run Security Scan**: `bash .agents/skills/security-scan/scripts/security-scan.sh`
- **Run Code Quality Checks**: `bash .agents/skills/code-quality/scripts/code-quality.sh`
- **Run Thermal Validations**: `bash .agents/skills/thermal-validation/scripts/thermal-validation.sh`
- **Run API Contract Checks**: `bash .agents/skills/api-contract/scripts/api-contract.sh`
- **Rebuild Tailwind CSS**: `npm run build:css`
- **Run Migrations**: `alembic upgrade head`
