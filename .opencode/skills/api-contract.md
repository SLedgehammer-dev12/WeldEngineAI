---
name: api-contract
description: Validates FastAPI schemas, OpenAPI sync
trigger: auto
paths:
  - backend/routes/**/*.py
  - backend/main.py
---

# API Contract Skill

## Purpose
Ensure API contracts are valid, documented, and backward compatible.

## Auto-Trigger Script
```bash
#!/bin/bash
# .opencode/hooks/api-contract.sh

set -e

echo "📋 Validating API contracts..."

# 1. Start server in background
python3 run.py &
SERVER_PID=$!
sleep 3

# 2. Fetch OpenAPI spec
curl -s http://127.0.0.1:8055/openapi.json > /tmp/openapi.json

# 3. Validate required endpoints exist
REQUIRED_ENDPOINTS=(
    "/api/pwps"
    "/api/pqr"
    "/api/audit"
    "/api/projects"
    "/api/wpq"
    "/api/materials"
    "/api/ndt"
    "/health"
)

for ep in "${REQUIRED_ENDPOINTS[@]}"; do
    if ! grep -q "\"$ep\"" /tmp/openapi.json; then
        echo "❌ Missing endpoint: $ep"
        kill $SERVER_PID
        exit 1
    fi
done

# 4. Check all routes have response models
python3 -c "
import ast
import sys
for f in ['backend/routes/pwps.py', 'backend/routes/pqr.py', 'backend/routes/audit.py']:
    with open(f) as fp:
        tree = ast.parse(fp.read())
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.decorator_list:
            for dec in node.decorator_list:
                if hasattr(dec, 'attr') and 'router.' in str(dec):
                    # Check return annotation
                    if not node.returns:
                        print(f'⚠️  {f}:{node.lineno} {node.name} missing return type')
"

# 5. Shutdown
kill $SERVER_PID

echo "✅ API contract validation passed"
```

## Quality Gates
- [ ] All endpoints in OpenAPI spec
- [ ] Response models defined (Pydantic)
- [ ] Request models with validation
- [ ] No breaking changes without version bump
- [ ] Health endpoint responds < 100ms