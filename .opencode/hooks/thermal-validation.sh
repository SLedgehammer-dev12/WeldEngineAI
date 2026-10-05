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