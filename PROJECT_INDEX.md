# Project Index: WeldEngineAI (WPS Platform)

> Machine-generated repository index for LLM agents and developers.
> Updated: 2026-12-02 | Stack: Python 3.12+ (FastAPI), SQLite/Alembic (rev 0004), ReportLab, Vanilla JS SPA, Three.js 3D

---

## 1. Architectural Overview

WeldEngineAI is an engineering-grade welding procedure specification (pWPS/WPS), qualification record (PQR), welder qualification (WPQ), NDT acceptance, and compliance audit system complying with **API 1104 (22nd Ed. w/ Addendum 1)**, **ASME Section IX (2023)**, **ASME Section VIII Div 1 (UCS-66 / App. 12)**, **EN ISO 15614-1:2017**, and **EN 1011-2**.

```mermaid
graph TD
    UI["Client SPA: index.html + app.js"] -->|HTTP / JSON| API["FastAPI Gateway: backend/main.py"]
    UI -->|WebGL| T3D["Three.js 3D: pipe_3d, position_3d, joint_simulator, pqr_forecast_3d"]
    
    API --> R1["Materials & Thermal: routes/materials.py"]
    API --> R2["pWPS Generator: routes/pwps.py"]
    API --> R3["PQR & Docs: routes/pqr.py"]
    API --> R4["WPS Audit: routes/audit.py"]
    API --> R5["Welder WPQ: routes/wpq.py"]
    API --> R6["Projects: routes/projects.py"]
    API --> R7["NDT Router: routes/ndt.py"]
    
    R1 --> E_TH["Thermal Engine: EN 1011-2 t8/5 & Preheat"]
    R2 --> E_ASME["ASME Engine: QW-451 / QW-403"]
    R2 --> E_API["API 1104 Engine: Sec 5 / Annex B"]
    R3 --> E_PDF["PDF Engine: ReportLab Certificates"]
    R4 --> E_AUD["Audit Engine: Compliance Rule Checker"]
    
    R3 --> DB[("SQLite: wps_platform.db")]
    R6 --> FS[("Storage: uploads/")]
```

---

## 2. Key Directories and Modules

- `run.py`: Uvicorn server launcher hosting `backend.main:app` on port 8055.
- `backend/main.py`: FastAPI server setup, lifespan DB auto-migration, API key security guard, and router registration.
- `backend/database/`:
  - `db.py`: SQLite connection factory (`get_db_connection`) and schema table initializers.
  - `seed_data.py`: Reference welding materials (API 5L Grade B to X80, ASME P-No 1 to 15E), filler metals catalog with manufacturer datasheets, and standard tables.
  - `numbering.py`: Project-isolated sequential document number generator (`WPS-PRJ-001`).
  - `migrate.py`: Programmatic Alembic migration runner on app startup.
- `backend/engines/`:
  - `asme_engine.py`: ASME Section IX QW-451 thickness/diameter qualification ranges, QW-403.6 impact limits, and Section VIII Div 1 UCS-66 / UCS-66.1 / UCS-68(c) MDMT exemption engine.
  - `api1104_engine.py`: API 1104 22nd Ed. Section 5 diameter groups, wall thickness qualification, and Annex B in-service sleeve rules.
  - `iso15614_engine.py`: EN ISO 15614-1:2017+A1:2019 Level 1 (ASME IX aligned) and Level 2 (European comprehensive) qualification engine with ISO/TR 15608 material groupings, Table 5/6 thickness ranges, Table 7 diameter ranges, Table 1 test matrices, and Table 2 Vickers HV10 hardness limits.
  - `thermal_engine.py`: EN 1011-2 Method A/B preheat, 2D/3D cooling time ($t_{8/5}$), and hydrogen bakeout calculations.
  - `audit_engine.py` & `backend/engines/audit/`: Multi-variable automated WPS vs. PQR compliance verification engine and modular check suite.
  - `pdf_engine.py` & `backend/engines/pdf/`: ReportLab PDF modular architecture (drawings, base styles, audit, wps, pqr).
  - `pwps/`: Modular pWPS generation engine (schemas, consumables, geometry, models, generator).
  - `pqr/`: Modular PQR destructive test planning, fit check, test result evaluation, and export engine.
  - `heat_input.py`: Welding heat input ($HI = \frac{V \times I \times 60}{v \times 1000} \times \eta$) calculation and process efficiency factors.
  - `consumable_engine.py`: Filler metal classification, amperage/voltage envelopes, and shielding gas compatibility auditor.
  - `iso15614_engine.py`: EN ISO 15614-1:2017+A1:2019 (Level 1/2) qualification, ISO/TR 15608 material groupings, Table 3-7 ranges, test matrices, and Figure 1/2 specimen layouts.
  - `ndt_engine.py`: NDT flaw evaluation and API 1104 Section 9 acceptance criteria.
  - `wpq_engine.py`: Welder Performance Qualification thickness/diameter/position range evaluator.
- `static/`:
  - `static/index.html`: Responsive single-page application dashboard with interactive Charpy CVN specimen technical guidance and self-hosted Tailwind CSS / Three.js / Lucide assets.
  - `static/js/app.js`: Master UI controller, pWPS/PQR workflows, and asynchronous API integration.
  - `static/js/modules/`: Cohesive frontend submodules (`wpq.js`, `autosave.js`, `audit.js`, `projects.js`).
  - `static/sims/`: Standalone 3D Teardown simulators (`hottap-live.html`, `multipass-weld-live.html`, `pqr-specimen-live.html`).
  - `static/js/pipe_3d.js` & `static/js/joint_simulator.js`: Three.js interactive joint bevel and multi-pass bead simulations.
  - `static/js/position_3d.js`: 3D pipe orientation (1G, 2G, 5G, 6G) and welding progression visualizer.
  - `static/js/pqr_forecast_3d.js`: Mechanical test specimen layout on pipe circumference.
  - `static/js/heat_gauge.js`: Real-time SVG heat input monitor.
- `tests/`: Automated Pytest test suite (650+ tests passing).
- `migrations/`: Alembic database version control scripts (`0001_baseline` through `0004_hot_tap_and_layer_settings`).

---

## 3. Critical Files by Importance

1. `backend/main.py`: Central routing, security middleware, and server configuration entry point.
2. `backend/engines/audit_engine.py`: Primary business engine auditing WPS compliance against PQR.
3. `backend/engines/asme_engine.py`: ASME Section IX qualification range calculation rules.
4. `backend/engines/api1104_engine.py`: Pipeline welding standard qualification range calculation rules.
5. `backend/engines/thermal_engine.py`: Thermodynamic cooling rate and preheat determination models.
6. `backend/engines/pdf_engine.py`: Official document certification rendering engine.
7. `backend/database/seed_data.py`: Central repository of verified manufacturer filler metal datasheets and material properties.
8. `static/js/app.js`: SPA frontend controller.

---

## 4. Operational Commands

- **Start Dev Server**: `python3 run.py` (Runs on `http://127.0.0.1:8055`)
- **Execute Tests**: `python3 -m pytest tests/ -q` (650+ tests pass in ~3.5s)
- **Run Security Scan**: `bash .opencode/hooks/security-scan.sh`
- **Run Code Quality Checks**: `bash .opencode/hooks/code-quality.sh`
- **Run Thermal Validations**: `bash .opencode/hooks/thermal-validation.sh`
- **Run CI Checks**: `bash .opencode/hooks/ci-checks.sh`
- **Run Migrations**: `alembic upgrade head`
