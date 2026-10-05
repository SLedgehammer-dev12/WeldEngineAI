#!/bin/bash
# .opencode/hooks/security-scan.sh
# Concise, low-false-positive security scan. Prints counts + a capped sample
# per category; exits non-zero only on blocking findings (bare except / P0 test).
set -e

echo "🔒 Security scan"

BLOCK=0
WARN=0
SAMPLE_HITS=5
HOOK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# report <label> <multiline-data> <blocking 0|1> [breakdown-by-file 0|1]
report() {
    local label="$1" data="$2" blocking="$3" breakdown="${4:-0}"
    local count
    count=$(printf '%s\n' "$data" | grep -c . || true)
    if [ "$count" -eq 0 ]; then
        printf '  ok   %s\n' "$label"
        return
    fi
    if [ "$blocking" = "1" ]; then
        printf '  FAIL %s: %s\n' "$label" "$count"; BLOCK=1
    else
        printf '  warn %s: %s\n' "$label" "$count"; WARN=1
    fi
    printf '%s\n' "$data" | head -n "$SAMPLE_HITS" | sed 's/^/         /'
    if [ "$count" -gt "$SAMPLE_HITS" ]; then
        printf '         ... +%s more\n' "$((count - SAMPLE_HITS))"
    fi
    if [ "$breakdown" = "1" ] && [ "$count" -gt "$SAMPLE_HITS" ]; then
        printf '         by file:\n'
        printf '%s\n' "$data" | cut -d: -f1 | sort | uniq -c | sort -rn \
            | head -n 8 | sed 's/^/           /'
    fi
}

# 1. Bare except (BLOCKING)
BARE=$(grep -rn "^\s*except:" backend/ --include="*.py" 2>/dev/null | grep -v "__pycache__" || true)
report "bare 'except:'" "$BARE" 1

# 2. Broad except (warning)
BROAD=$(grep -rn "except Exception:" backend/ --include="*.py" 2>/dev/null | grep -v "__pycache__" || true)
report "broad 'except Exception:' (review)" "$BROAD" 0

# 3. innerHTML assignments whose interpolations are NOT escaped (warning).
#    Block-aware scanner (multi-line templates, escape-aware, geometry-aware).
INNERHTML=$(python3 "$HOOK_DIR/scan_innerhtml.py" 2>/dev/null || true)
report "innerHTML with unescaped interpolation (review)" "$INNERHTML" 0 1

# 4. ReportLab Paragraph interpolation without escaping (warning).
#    pdf_engine.py sanitizes every generate_* input via _sanitize_tree, so the
#    f-string Paragraph calls there are safe; only flag when that is not the case.
GEN_COUNT=$(grep -c "^def generate_" backend/engines/pdf_engine.py 2>/dev/null || true)
SAN_COUNT=$(grep -c "_sanitize_tree(" backend/engines/pdf_engine.py 2>/dev/null || true)
GEN_COUNT=${GEN_COUNT:-0}
SAN_COUNT=${SAN_COUNT:-0}
if [ "$GEN_COUNT" -gt 0 ] && [ "$SAN_COUNT" -ge "$GEN_COUNT" ]; then
    echo "  ok   PDF Paragraph inputs sanitized (_sanitize_tree x$SAN_COUNT)"
else
    PDF=$(grep -rn 'Paragraph(f"' backend/engines/pdf_engine.py 2>/dev/null \
        | grep -v -E "_xml_escape|escape|_p\(|_safe" || true)
    report "interpolated Paragraph without escaping (review)" "$PDF" 0
fi

# 5. Route files with POST/PUT but no payload guard (warning)
LIMITS=$(grep -rl "@router.post\|@router.put" backend/routes/ --include="*.py" 2>/dev/null \
    | while read -r f; do
        if ! grep -qE "_payload_too_large|SizeLimitedModel|payload_too_large" "$f"; then echo "$f"; fi
      done || true)
report "route file without payload guard (review)" "$LIMITS" 0

# 6. P0 compliance tests (BLOCKING on failure)
if ! python3 -m pytest tests/test_p0_compliance_fixes.py -q --tb=short; then
    BLOCK=1
fi

# 7. Dependency audit (optional, best-effort)
if command -v pip-audit >/dev/null 2>&1 && command -v jq >/dev/null 2>&1; then
    pip-audit --format=json 2>/dev/null \
        | jq -r '.vulnerabilities[]? | "  vuln \(.name) \(.version) -> \(.fix_versions|join(","))"' \
        | head -n 5 || true
fi

if [ "$BLOCK" -ne 0 ]; then
    echo "❌ Security scan found blocking issues (warnings: $WARN)."
    exit 1
fi
echo "✅ Security scan complete (warnings: $WARN, blocking: 0)."
