---
name: security-scan
description: Backend ve frontend'de P0-P2 güvenlik regresyonlarını tarar (bare except, kaçışlanmamış innerHTML, sanitize edilmemiş PDF Paragraph, eksik payload limiti) ve P0 uyum testlerini çalıştırır.
---

# Security Scan Skill

## What this does
Detects common security regressions and runs the P0 compliance tests:
- Bare `except:` / broad `except Exception:` in backend
- Unescaped `innerHTML` assignments in frontend
- Unsanitized `Paragraph(...)` in `pdf_engine.py`
- POST/PUT routes possibly missing payload-size limits
- `tests/test_p0_compliance_fixes.py`
- (if available) `pip-audit`

## When to use
Before committing or reviewing security-sensitive changes (routes, `pdf_engine.py`,
`app.js`, `index.html`, auth/CORS).

## Run
```bash
bash .opencode/hooks/security-scan.sh
```

## Exit codes
- `0` = pass
- `1` = critical finding (should block the commit)
- `2` = warning only

## Notes
This skill only **reports**; it never edits files. Findings feed the
`security-auditor` agent, which decides on fixes.
