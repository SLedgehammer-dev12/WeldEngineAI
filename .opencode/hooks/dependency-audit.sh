#!/bin/bash
# .opencode/hooks/dependency-audit.sh

set -e

echo "📦 Running dependency audit..."

# 1. Python dependencies
if [ -f requirements.txt ]; then
    echo "🐍 Python dependencies:"
    if command -v pip-audit >/dev/null 2>&1; then
        pip-audit --desc -r requirements.txt --format=json | \
        jq -r '.vulnerabilities[] | "  ❌ \(.package) \(.version): \(.id) - \(.description)"' | head -10
    else
        echo "ℹ️  pip-audit kurulu değil (CVE taraması atlandı)"
    fi
fi

# 2. Check for unpinned deps
UNPINNED=$(grep -v "==" requirements.txt | grep -v "^#" | grep -v "^$" || true)
if [ -n "$UNPINNED" ]; then
    echo "⚠️  Unpinned dependencies:"
    echo "$UNPINNED"
fi

# 3. Check for stdlib modules in requirements (kelime sınırı ile: reportlab != re)
STDLIB_IN_REQ=$(grep -E "^(os|sys|json|pathlib|datetime|sqlite3|uuid|hashlib|base64|typing|dataclasses|enum|collections|itertools|functools|math|statistics|decimal|fractions|random|secrets|string|re|html|xml|urllib|http|email|mimetypes|csv|configparser|argparse|logging|unittest|doctest|inspect|importlib|pkgutil|modulefinder|runpy|site|sysconfig|builtins|types|warnings|contextlib|atexit|traceback|linecache|pickle|copyreg|shelve|marshal|dbm|zlib|gzip|bz2|lzma|zipfile|tarfile|netrc|xdrlib|plistlib)(==|[[:space:]]|$)" requirements.txt || true)
if [ -n "$STDLIB_IN_REQ" ]; then
    echo "⚠️  Stdlib modules in requirements.txt:"
    echo "$STDLIB_IN_REQ"
fi

echo "✅ Dependency audit complete"