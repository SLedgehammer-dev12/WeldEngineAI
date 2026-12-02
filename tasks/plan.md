# Implementation Plan: Teardown 3D Welding Simulators

## Objective
Build three interactive, standalone, standard-compliant 3D teardown simulators using the Teardown kit for Antigravity and OpenCode:
1. `hottap`: ASME B31.8 / API 1104 In-Service Pipeline Hot-Tap Drilling & Welding Simulator
2. `pqr-specimen`: ASME IX QW-451 / API 1104 Destructive Test Coupon Exploded Teardown
3. `multipass-weld`: ASME IX QW-410 / QW-290 & EN 1011-2 Multi-pass Weld Bead & HAZ Thermal Simulator

Each simulator will compile into a standalone, offline, single HTML file (<1MB) with Three.js, HUD telemetry, cutaway views, and auto-tour, and will be integrated into the WPS platform.

## Architecture
- `kin.js`: Pure mathematical models (stroke kinematics, cutting mechanics, specimen geometries, heat input formulas).
- Geometry modules (`hottap.js`, `specimens.js`, `weld.js`): Three.js procedural meshes, lathed parts, materials, cutaways.
- `stage.js`: High-contrast lighting, shadows, studio ground, camera projections.
- `console.js`: 1600x900 responsive layout HUD with real-time gauges, engineering telemetry, and controls.
- `film.js`: Auto-tour choreography and timeline beats.
- `live.js`: User event handlers (orbit, zoom, scrubber slider, buttons, idle tour timer).
- `main.js`: Entry point for bundling via `sims/build.mjs`.

## Verification Gates
1. Standards compliance: Authentic equations and dimensions from ASME Sec IX, ASME B31.8, API 1104, EN 1011-2.
2. Build verification: `node .agents/skills/teardown/sims/build.mjs` compiles all 3 to standalone HTML under 1MB.
3. Test suite: New pytest tests in `tests/test_teardown_sims.py` passing + 100% test pass rate across existing 623 tests.
