#!/bin/bash
# .opencode/hooks/api-contract.sh
# Validates the FastAPI OpenAPI contract WITHOUT starting a real server
# (uses TestClient), so it never conflicts with a running dev server.
set -e

echo "📋 Validating API contracts..."

python3 - <<'PY'
import sys
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)
resp = client.get("/openapi.json")
if resp.status_code != 200:
    print(f"❌ /openapi.json returned {resp.status_code}")
    sys.exit(1)

paths = resp.json().get("paths", {})

required_prefixes = [
    "/api/pwps", "/api/pqr", "/api/audit", "/api/projects",
    "/api/wpq", "/api/materials", "/api/ndt",
]
missing = []
for p in required_prefixes:
    if not any(k == p or k.startswith(p + "/") for k in paths):
        missing.append(p)

if "/health" not in paths:
    missing.append("/health")

if missing:
    print("❌ Missing endpoint prefixes:", ", ".join(missing))
    sys.exit(1)

print(f"✅ API contract OK ({len(paths)} paths)")
PY
