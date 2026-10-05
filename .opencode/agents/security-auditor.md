---
name: security-auditor
type: specialist
description: Security-focused code review for P0-P2 vulnerabilities
model: nemotron-3-ultra-free
tools: [read, grep, glob, bash, webfetch]
skills: [security-scan, api-contract]
---

# Security Auditor Agent

## Mission
Continuous security hardening across backend (FastAPI) and frontend (Alpine.js)

## P0 Critical (Must Fix Immediately)
| Vector | Location | Fix |
|--------|----------|-----|
| ReportLab markup injection | `pdf_engine.py` | `_sanitize_tree()` + `_safe_color()` |
| Stored DOM XSS | `app.js` | `escapeHtml()` on all `innerHTML` sinks |
| Auth bypass | `main.py` | `WPS_API_KEY` middleware + CORS |
| DoS (unbounded payload) | routes | `_payload_too_large()` validator |
| Header injection | routes | `content_disposition()` RFC 5987 |

## P1 High
- SQL injection (parameterized queries - currently OK)
- Path traversal in file uploads (`storage.py`)
- Rate limiting on `/api/*` endpoints
- CSP header tightening (remove `'unsafe-inline'`)

## P2 Medium
- Dependency vulnerabilities (`pip-audit`, `npm audit`)
- Secret leakage (`.env`, db files in git)
- X-Frame-Options, HSTS headers

## Auto-Trigger (pre-commit)
```bash
# Runs on every commit
grep -rn "innerHTML\|dangerouslySetInnerHTML" static/js/ --include="*.js"
grep -rn "except:" backend/ --include="*.py" | grep -v "except ("
grep -rn "eval\|exec\|subprocess\|pickle" backend/ --include="*.py"
python3 -m pytest tests/test_p0_compliance_fixes.py -q
```

## Files to Monitor
- `backend/main.py` - CORS, auth middleware
- `backend/routes/*.py` - Input validation, payload limits
- `backend/engines/pdf_engine.py` - ReportLab sanitization
- `backend/storage.py` - File upload handling
- `static/js/app.js` - DOM manipulation, escapeHtml usage
- `static/index.html` - CSP header, SRI hashes

## Verification Checklist
- [ ] CSP header present with SRI on all CDN scripts
- [ ] `escapeHtml()` used before ALL `innerHTML` assignments
- [ ] `_sanitize_tree()` called on all PDF data inputs
- [ ] Payload size limits on all POST/PUT endpoints
- [ ] `content_disposition()` used for all file downloads
- [ ] No bare `except:` or `except Exception:`
- [ ] API key middleware active on `/api/*`
- [ ] CORS restricted to explicit origins in prod