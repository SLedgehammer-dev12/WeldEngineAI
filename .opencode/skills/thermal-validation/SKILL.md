---
name: thermal-validation
description: Termal/metallürjik hesaplamaların (ısı girdisi, ön ısıtma, pasolar arası, PWHT, Annex A/B, QW-290, EN 1011-2) standart uyumunu oracle ve motor testleriyle doğrular.
---

# Thermal Validation Skill

## What this does
Runs the thermal/metallurgical test suites that must stay green after any change to
thermal or audit logic:
- `tests/test_thermal_oracle.py` (independent verification)
- `tests/test_thermal_engine.py`
- `tests/test_heat_input.py`, `tests/test_heat_input_table.py`
- `tests/test_annex_b_hardness_audit.py`
- `tests/test_thermal_package_en1011.py`
- `tests/test_postheat_bakeout.py`

## When to use
After editing `backend/engines/thermal_engine.py`, `heat_input.py`,
`audit_engine.py`, `audit/`, or any standard-clause logic.

## Run
```bash
bash .opencode/hooks/thermal-validation.sh
```

## Key rules to preserve
- Every constant carries a standard-clause citation.
- ASME QW-409.1; API 1104 §5/§12/Annex A (±10%)/Annex B; EN 1011-2; B31.8 CE = C+Mn/4.
- QW-406.3 scope: API all categories; ASME only when impact testing is required.
- Temper bead (QW-290): 1st pass ≈ 1/3 thickness, 2nd pass ≈ 2/3.
