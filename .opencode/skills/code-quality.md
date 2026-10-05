---
name: code-quality
description: Enforces linting, types, complexity limits
trigger: auto
paths:
  - backend/**/*.py
  - static/js/**/*.js
---

# Code Quality Skill

## Purpose
Maintain code standards, catch regressions early.

## Auto-Trigger Script
```bash
#!/bin/bash
# .opencode/hooks/code-quality.sh

set -e

echo "🔍 Running code quality checks..."

# 1. Python syntax + imports
python3 -m py_compile $(find backend -name "*.py" -not -path "*__pycache__*")

# 2. Import check
python3 -c "from backend.main import app; print('✅ FastAPI app imports OK')"

# 3. JS syntax
node --check static/js/app.js static/js/pipe_3d.js static/js/position_3d.js static/js/pqr_forecast_3d.js

# 4. Complexity (radon)
if command -v radon &> /dev/null; then
    radon cc backend/ -a -nc | awk '$2 >= 15 {print "⚠️  High complexity:", $0}' | head -10
fi

# 5. Line count check (god functions)
wc -l backend/engines/audit_engine.py backend/routes/pwps.py backend/engines/pdf_engine.py | \
awk '$1 > 1000 {print "⚠️  Large file:", $0}'

# 6. Type hints check (mypy if available)
if command -v mypy &> /dev/null; then
    mypy backend/ --ignore-missing-imports --no-error-summary 2>&1 | head -20
fi

echo "✅ Code quality checks complete"
```

## Standards
- Python: PEP 8, type hints on public APIs
- JS: ES6+, no var, const/let, arrow functions
- Max function length: 200 lines
- Max cyclomatic complexity: 15
- No bare excepts
- No unused imports/variables