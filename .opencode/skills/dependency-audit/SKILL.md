---
name: dependency-audit
description: requirements.txt bağımlılıklarını güvenlik açıkları için tarar; sabitlenmemiş paketleri ve gereksiz stdlib girişlerini işaretler.
---

# Dependency Audit Skill

## What this does
- Runs `pip-audit` against `requirements.txt` (if available)
- Flags unpinned dependencies (missing `==`)
- Flags stdlib modules mistakenly listed as dependencies

## When to use
Weekly, and before releases or when bumping dependencies.

## Run
```bash
bash .opencode/hooks/dependency-audit.sh
```

## Quality gates
- No critical/high CVEs in dependencies
- All dependencies pinned (`==`)
- No stdlib modules in `requirements.txt`
