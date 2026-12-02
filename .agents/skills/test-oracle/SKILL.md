---
name: test-oracle
description: Standart maddeleri için bağımsız oracle testleri çalıştırır ve yeni madde/hesaplamalar eklendiğinde veri-güdümlü oracle test şablonları üretir.
---

# Test Oracle Skill

## What this does
- Runs the independent thermal oracle suite: `tests/test_thermal_oracle.py`
- Provides the pattern for adding new oracle tests: ONE standard clause → ONE expected value.

## When to use
When adding or modifying a standard rule or calculation, add an oracle test that is
independent of the implementation (computed from the standard's formula, not from the code).

## Run
```bash
python3 -m pytest tests/test_thermal_oracle.py -q
```

## Template
```python
import pytest
from backend.engines.thermal_engine import calculate_heat_input_standard

@pytest.mark.parametrize("voltage,amperage,speed,expected", [
    (24.0, 150.0, 200.0, 1.08),  # QW-409.1: V×A×60/(1000×S)
])
def test_qw409_1_oracle(voltage, amperage, speed, expected):
    result = calculate_heat_input_standard(voltage, amperage, speed)
    assert abs(result - expected) < 0.01
```

## Adding a new oracle test
1. Identify the standard clause and its formula/limit.
2. Encode the expected value by hand (not from the code path).
3. Add a parametrized case; run the single test.
4. Commit with message `test: add oracle for <STANDARD> <CLAUSE>`.
