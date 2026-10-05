#!/bin/bash
# .opencode/hooks/security-scan.sh

set -e

echo "🔒 Running security scan..."

# 1. Bare exception check
BARE_EXCEPTS=$(grep -rn "^\s*except:" backend/ --include="*.py" | grep -v "__pycache__" || true)
if [ -n "$BARE_EXCEPTS" ]; then
    echo "❌ Bare 'except:' found:"
    echo "$BARE_EXCEPTS"
    exit 1
fi

# 2. Broad exception check
BROAD_EXCEPTS=$(grep -rn "except Exception:" backend/ --include="*.py" | grep -v "__pycache__" || true)
if [ -n "$BROAD_EXCEPTS" ]; then
    echo "⚠️  Broad 'except Exception:' found (review recommended):"
    echo "$BROAD_EXCEPTS"
fi

# 3. InnerHTML without escapeHtml/SecurityUtils.escapeHtml/safeInnerHTML (P1 - warn only, not blocking)
# Excludes: escapeHtml, SecurityUtils.escapeHtml, safeInnerHTML, _html helper, SecurityUtils.safeInnerHTML
UNESCAPED_HTML=$(grep -rn "\.innerHTML\s*=" static/js/ --include="*.js" | grep -v -E "(escapeHtml|SecurityUtils\.escapeHtml|safeInnerHTML|SecurityUtils\.safeInnerHTML|_html|element\.innerHTML = content)" || true)
if [ -n "$UNESCAPED_HTML" ]; then
    echo "⚠️  Unescaped innerHTML assignment (P1 - review for XSS):"
    echo "$UNESCAPED_HTML"
fi

# 4. ReportLab Paragraph without sanitization
UNSANITIZED_PDF=$(grep -rn "Paragraph(" backend/engines/pdf_engine.py | grep -v "_p\|_xml_escape\|escape" | head -20 || true)
if [ -n "$UNSANITIZED_PDF" ]; then
    echo "⚠️  Potential unsanitized Paragraph (review):"
    echo "$UNSANITIZED_PDF"
fi

# 5. Payload size limits check
MISSING_LIMITS=$(grep -rn "@router.post\|@router.put" backend/routes/ --include="*.py" | grep -v "_payload_too_large" | head -10 || true)
if [ -n "$MISSING_LIMITS" ]; then
    echo "⚠️  Routes possibly missing payload limits:"
    echo "$MISSING_LIMITS"
fi

# 6. P0 compliance tests
python3 -m pytest tests/test_p0_compliance_fixes.py -q --tb=short

# 7. Dependency audit (quick)
pip-audit --desc --format=json 2>/dev/null | jq -r '.vulnerabilities[] | "\(.package) \(.version) \(.id)"' | head -5 || true

echo "✅ Security scan complete"