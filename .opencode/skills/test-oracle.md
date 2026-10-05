---
name: test-oracle
description: Generates/updates oracle test cases for thermal calculations
trigger: manual
paths:
  - backend/engines/thermal_engine.py
---

# Test Oracle Skill

## Purpose
Maintain independent verification tests for every standard clause.

## Usage
```bash
# Manual invocation when thermal rules change
python3 -m pytest tests/test_thermal_oracle.py -v
```

## Oracle Test Template
```python
# tests/test_thermal_oracle.py

import pytest
from backend.engines.thermal_engine import (
    calculate_heat_input_standard,
    evaluate_preheat_interpass,
    evaluate_pwht_requirement,
    evaluate_temper_bead_qw290,
    evaluate_burn_through,
    calculate_b318_ce,
)

# ============================================================
# ASME IX QW-409.1 - Unidirectional Heat Input
# ============================================================
@pytest.mark.parametrize("voltage,amperage,speed,expected", [
    (24.0, 150.0, 200.0, 1.08),   # Standard case
    (30.0, 200.0, 250.0, 1.44),   # Higher energy
    (20.0, 100.0, 150.0, 0.80),   # Lower energy
])
def test_qw409_1_oracle(voltage, amperage, speed, expected):
    """ASME IX QW-409.1: HI = V × A × 60 / (1000 × S) [kJ/mm]"""
    result = calculate_heat_input_standard(voltage, amperage, speed)
    assert abs(result - expected) < 0.01, f"QW-409.1: {result} != {expected}"

# ============================================================
# ASME IX QW-406.3 - Interpass Temperature
# ============================================================
def test_qw406_3_asme_scope():
    """ASME: max interpass only when impact test required"""
    # ... test cases

# ============================================================
# API 1104 Annex A - Burn-through (±10%)
# ============================================================
def test_annex_a_burnthrough():
    """API 1104 Annex A: bt = f(t, P, v) ±10%"""
    # ... test cases

# ============================================================
# API 1104 Annex B - Burn-through (±20%)
# ============================================================
def test_annex_b_burnthrough():
    """API 1104 Annex B: bt = f(t, P, v, flow, fluid) ±20%"""
    # ... test cases
```

## Adding New Oracle Tests
1. Identify standard clause
2. Get reference value from standard/example
3. Add parametrized test
4. Run: `python3 -m pytest tests/test_thermal_oracle.py::test_new_clause -v`
5. Commit with message: "test: add oracle for [STANDARD] [CLAUSE]"