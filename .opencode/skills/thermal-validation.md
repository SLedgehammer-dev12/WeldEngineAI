---
name: thermal-validation
description: Validates thermal calculations against welding standards
trigger: auto
paths:
  - backend/engines/thermal_engine.py
  - backend/engines/heat_input.py
  - backend/engines/audit_engine.py
---

# Thermal Validation Skill

## Purpose
Ensure every thermal calculation change passes oracle tests and maintains standard compliance.

## Auto-Trigger
Runs on any change to thermal engine files.

## Validation Steps
```bash
#!/bin/bash
# .opencode/hooks/thermal-validation.sh

set -e

echo "🔬 Running thermal validation suite..."

# 1. Oracle tests (independent verification)
python3 -m pytest tests/test_thermal_oracle.py -q --tb=short

# 2. Core thermal engine tests
python3 -m pytest tests/test_thermal_engine.py -q --tb=short

# 3. Heat input tests
python3 -m pytest tests/test_heat_input.py tests/test_heat_input_table.py -q --tb=short

# 4. Annex B hardness audit
python3 -m pytest tests/test_annex_b_hardness_audit.py -q --tb=short

# 5. EN 1011-2 package tests
python3 -m pytest tests/test_thermal_package_en1011.py -q --tb=short

# 6. Postheat/bakeout tests
python3 -m pytest tests/test_postheat_bakeout.py -q --tb=short

echo "✅ All thermal validations passed"
```

## Oracle Test Coverage (30 tests)
| Standard | Clause | Tests |
|----------|--------|-------|
| ASME IX | QW-409.1 | 3 |
| ASME IX | QW-406.3 | 4 |
| ASME IX | QW-290 | 5 |
| API 1104 | Annex A | 4 |
| API 1104 | Annex B | 5 |
| EN 1011-2 | Preheat | 4 |
| B31.8 | CE/Dissimilar | 3 |
| UCS-56 | PWHT soaking | 2 |

## Failure Response
- Block commit if any test fails
- Output specific clause that failed
- Suggest: "Check clause X.Y.Z in standard"