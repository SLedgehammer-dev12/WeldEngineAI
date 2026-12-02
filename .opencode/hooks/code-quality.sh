#!/bin/bash
# .opencode/hooks/code-quality.sh

set -e

echo "🔍 Running code quality checks..."

# 1. Python syntax + imports
python3 -m py_compile $(find backend -name "*.py" -not -path "*__pycache__*")

# 2. Import check
python3 -c "from backend.main import app; print('✅ FastAPI app imports OK')"

# 3. JS syntax (node --check her seferinde yalnızca ilk dosyayı denetler; döngü şart)
for f in static/js/*.js static/js/modules/*.js; do
    node --check "$f"
done

# 4. Complexity (radon)
if command -v radon &> /dev/null; then
    radon cc backend/ -a -nc | awk '$2 >= 15 {print "⚠️  High complexity:", $0}' | head -10
fi

# 5. Ruff lint (varsa)
if command -v ruff &> /dev/null; then
    ruff check backend/ --quiet || echo "⚠️  Ruff lint bulguları mevcut (ruff check backend/)"
fi

# 6. Line count check (large backend files)
find backend -name "*.py" -exec wc -l {} + | awk '$1 > 1000 && $2 != "total" {print "⚠️  Large file:", $0}'

# 7. Type hints check (mypy if available)
if command -v mypy &> /dev/null; then
    mypy backend/ --explicit-package-bases --namespace-packages --ignore-missing-imports --no-error-summary 2>&1 | head -20
fi

echo "✅ Code quality checks complete"