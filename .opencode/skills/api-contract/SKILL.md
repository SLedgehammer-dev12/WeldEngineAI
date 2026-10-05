---
name: api-contract
description: FastAPI rotalarının OpenAPI sözleşmesini doğrular; gerekli uç noktaların ve yanıt modellerinin varlığını, sağlık uç noktasının çalışmasını kontrol eder.
---

# API Contract Skill

## What this does
- Boots the server briefly and fetches `/openapi.json`
- Verifies required endpoints exist (`/api/pwps`, `/api/pqr`, `/api/audit`,
  `/api/projects`, `/api/wpq`, `/api/materials`, `/api/ndt`, `/health`)
- Flags route handlers missing return-type annotations
- Confirms `/health` responds

## When to use
After changing anything under `backend/routes/` or `backend/main.py`.

## Run
```bash
bash .opencode/hooks/api-contract.sh
```

## Quality gates
- All endpoints present in OpenAPI
- Request/response models defined (Pydantic)
- No breaking changes without a version bump
- `/health` responds quickly
