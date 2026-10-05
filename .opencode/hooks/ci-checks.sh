#!/bin/bash
# .opencode/hooks/ci-checks.sh
# Runs in CI/CD pipeline

set -e

echo "🏗️  CI Checks running..."

# 1. Full test suite
python3 -m pytest tests/ -q --tb=short --junitxml=test-results.xml

# 2. Security scan
bash .opencode/hooks/security-scan.sh

# 3. Code quality
bash .opencode/hooks/code-quality.sh

# 4. Thermal validation
bash .opencode/hooks/thermal-validation.sh

# 5. API contract
bash .opencode/hooks/api-contract.sh

# 6. Dependency audit
bash .opencode/hooks/dependency-audit.sh

echo "✅ All CI checks passed"