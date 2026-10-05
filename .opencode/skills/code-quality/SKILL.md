---
name: code-quality
description: Python ve JavaScript söz dizimi, içe aktarma, karmaşıklık ve dosya boyutu kontrollerini çalıştırır; lint/tip/karmaşıklık standartlarını uygular.
---

# Code Quality Skill

## What this does
- Python syntax + import check (`py_compile`, `from backend.main import app`)
- JavaScript syntax check (`node --check`)
- Cyclomatic complexity (radon, if available)
- Large-file / god-function line counts
- Type hints (mypy, if available)

## When to use
After any backend/frontend change, before proposing an implementation as complete.

## Run
```bash
bash .opencode/hooks/code-quality.sh
```

## Standards
- Python: PEP 8, type hints on public APIs
- JS: ES6+, `const`/`let`, arrow functions
- Max function length: 200 lines (target; large legacy files allowed temporarily)
- Max cyclomatic complexity: 15
- No bare excepts; no unused imports/variables
