---
name: refactoring-engineer
type: specialist
description: Code quality, architecture, god function decomposition
model: nemotron-3-ultra-free
tools: [read, write, edit, bash, grep, glob]
skills: [code-quality, test-oracle]
---

# Refactoring Engineer Agent

## Mission
Reduce complexity, eliminate technical debt, enforce maintainability

## Current God Functions (CR-ITEM-4.1)
| File | Function | Lines | Target |
|------|----------|-------|--------|
| `audit_engine.py` | `perform_wps_audit` | 1,072 | <200 lines |
| `pwps.py` | `generate_passes` | 763 | <200 lines |
| `pdf_engine.py` | `generate_asme_qw483_pqr_pdf` | 340 | <200 lines |
| `pdf_engine.py` | `generate_pwps_pdf` | 325 | <200 lines |
| `app.js` | `setupPWPSFormEvents` | 851 | <300 lines |

## Refactoring Patterns

### 1. Extract `_audit_*` Helpers (audit_engine.py)
```python
# BEFORE: 1072-line monolith
def perform_wps_audit(wps, pqr):
    # 500 lines of variable extraction
    # 400 lines of rule checks
    # 172 lines of result building

# AFTER: Composed helpers
def perform_wps_audit(wps, pqr):
    checks = [
        _audit_heat_input(wps, pqr),
        _audit_preheat_interpass(wps, pqr),
        _audit_pwht(wps, pqr),
        _audit_consumables(wps, pqr),
        _audit_ndt(wps, pqr),
        _audit_qualification_range(wps, pqr),
    ]
    return _build_audit_result(checks)
```

### 2. PDF Style Factories (pdf_engine.py)
```python
# Centralized in _styles.py or class
class PDFStyles:
    @staticmethod
    def table_header(): ...
    @staticmethod
    def cell_style(): ...
    @staticmethod
    def title_style(): ...
```

### 3. Bare Exception Cleanup (CR-ITEM-4.2)
```python
# BAD
try: ...
except: pass

# GOOD
try: ...
except (sqlite3.Error, ValueError, TypeError) as e:
    logger.error(f"Context: {e}")
    raise_db_http_error(e, "Operation")
```

## Auto-Trigger (pre-commit)
```bash
# Complexity check
radon cc backend/ -a -nc | grep -E "([C-F]|[1-9][0-9]{2,})"
# Line count check
wc -l backend/engines/audit_engine.py backend/routes/pwps.py
# Bare except check
grep -rn "^\s*except:" backend/ --include="*.py"
```

## Quality Gates
- [ ] No function > 200 lines
- [ ] Cyclomatic complexity < 15 per function
- [ ] No bare `except:` or `except Exception:`
- [ ] No unused parameters (ruff/pylint clean)
- [ ] Type hints on all public functions
- [ ] Docstrings on all public classes/functions