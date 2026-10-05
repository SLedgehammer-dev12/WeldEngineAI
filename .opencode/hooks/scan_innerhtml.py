#!/usr/bin/env python3
"""Detect innerHTML assignments whose interpolations are not escaped.

Block-aware: extracts the full right-hand-side expression of every
``.innerHTML =`` assignment (including multi-line template literals) and flags
only data interpolations that are not wrapped in an escape helper.

Prints one finding per line as ``path:line: ${expr-snippet}``. Exits 0 always
(the caller decides how to treat findings).
"""
import glob
import os
import re

# Pure geometry/SVG renderers: numeric coordinate math + internal labels only.
GEOMETRY = {"joint_simulator.js", "position_3d.js", "pipe_3d.js", "pqr_forecast_3d.js"}

SAFE_CALL = re.compile(
    r"escapeHtml|escapeAttr|SecurityUtils|safeInnerHTML|_html\b"
    r"|pqrStatusBadge|docStatusBadge|getSpecimenShapeBadge|toFixed\("
)
PURE_NUM = re.compile(r"^[\s\d+\-*/().,%?:]+$")
BARE_ID = re.compile(r"^[A-Za-z_$][\w$]*$")
# condition ? "literal" : "literal"  (internal CSS class / label toggles)
LITERAL_TERNARY = re.compile(r"^.*\?\s*['\"][^'\"]*['\"]\s*:\s*['\"][^'\"]*['\"]$")
# property access ending in a numeric-ish field (ids, sizes, counts, measures)
NUMERIC_TAIL = re.compile(
    r"\.id\b|(_mm|_mb|_count|_pct|_kj_mm|_mpa|_c|_bar|_l_min)\b"
    r"|(pwps_count|pqr_count|audit_count|member_count|document_count|file_count)\b"
)
SAFE_VARS = {"idx", "i", "index", "n", "k", "id", "x", "y", "j", "row"}


def is_safe(expr):
    e = expr.strip()
    return bool(
        SAFE_CALL.search(e)
        or PURE_NUM.match(e)
        or BARE_ID.match(e)
        or LITERAL_TERNARY.match(e)
        or NUMERIC_TAIL.search(e)
        or e in SAFE_VARS
    )


def interpolations(expr):
    out = []
    i, n = 0, len(expr)
    while i < n:
        if expr[i] == "$" and i + 1 < n and expr[i + 1] == "{":
            depth, j, buf = 1, i + 2, []
            while j < n and depth > 0:
                c = expr[j]
                if c == "{":
                    depth += 1
                elif c == "}":
                    depth -= 1
                    if depth == 0:
                        break
                buf.append(c)
                j += 1
            out.append("".join(buf))
            i = j + 1
        else:
            i += 1
    return out


def rhs_span(src, start):
    """Return the source slice of the RHS expression beginning at ``start``."""
    if start >= len(src):
        return ""
    if src[start] == "`":
        depth, j = 0, start + 1
        while j < len(src):
            c = src[j]
            if c == "\\":
                j += 2
                continue
            if c == "$" and j + 1 < len(src) and src[j + 1] == "{":
                depth += 1
                j += 2
                continue
            if c == "}" and depth > 0:
                depth -= 1
                j += 1
                continue
            if c == "`" and depth == 0:
                break
            j += 1
        return src[start:j + 1]
    if src[start] in "'\"":
        q, j = src[start], start + 1
        while j < len(src):
            if src[j] == "\\":
                j += 2
                continue
            if src[j] == q:
                break
            j += 1
        return src[start:j + 1]
    j, pd = start, 0
    while j < len(src):
        c = src[j]
        if c in "([{":
            pd += 1
        elif c in ")]}":
            if c == "}" and pd == 0:
                break
            pd = max(0, pd - 1)
        elif c == ";" and pd == 0:
            break
        j += 1
    return src[start:j]


def scan(src):
    findings = []
    for m in re.finditer(r"\.innerHTML\s*=", src):
        i = m.end()
        while i < len(src) and src[i] in " \t":
            i += 1
        expr = rhs_span(src, i)
        if "${" not in expr:
            continue
        unsafe = [x.strip() for x in interpolations(expr) if not is_safe(x)]
        if unsafe:
            line = src.count("\n", 0, m.start()) + 1
            findings.append((line, unsafe[0].replace("\n", " ").strip()[:60]))
    return findings


def main():
    for path in sorted(glob.glob("static/js/**/*.js", recursive=True)):
        if os.path.basename(path) in GEOMETRY:
            continue
        try:
            src = open(path, encoding="utf-8").read()
        except OSError:
            continue
        for line, snip in scan(src):
            print(f"{path}:{line}: ${{{snip}}}")


if __name__ == "__main__":
    main()
