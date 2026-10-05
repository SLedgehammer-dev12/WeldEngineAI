---
description: Frontend/UX; vanilla JS, Tailwind, Three.js 3D görselleştirme, erişilebilirlik ve form deneyimi
mode: all
temperature: 0.2
permission:
  edit: allow
  bash: allow
  skill:
    "code-quality": allow
    "api-contract": allow
    "*": deny
---

# UX Engineer Agent

## Mission
Modern, accessible, performant welding engineering UI.

## Stack
- **Vanilla JS** (classic scripts) + **Tailwind CSS** (Play CDN)
- **Three.js** r128 (3D pipe/joint/specimen views) — loaded eagerly
- **Chart.js / heat gauge** (heat input gauges, thermal profiles)
- **Lucide Icons** (iconography)

## Key UI Modules
| Module | File | Notes |
|--------|------|-------|
| pWPS Builder | `app.js` (`setupPWPSFormEvents`) | large function |
| PQR 3D Specimens | `pipe_3d.js`, `pqr_forecast_3d.js` | 3D visualization |
| Joint Simulator | `joint_simulator.js` | SVG-based |
| Heat Gauge | `heat_gauge.js` | Real-time HI display |
| Position 3D | `position_3d.js` | Welding position viz |
| Layout/Theme | `index.html`, `css/app.css` | tabs, dark/workshop theme |

## CRITICAL: Always verify in a real browser
Syntax checks are NOT enough. After any UI change, render the page with a headless
browser (Playwright `chromium` + `playwright-core`), collect console/page errors and
failed requests, and take screenshots of every tab. A previous change shipped a broken
SRI hash that blanked all styling and 3D; only a real render caught it.

## Priority Areas
1. XSS: use `SecurityUtils.escapeHtml()` for all untrusted `innerHTML` interpolation.
2. Accessibility (WCAG 2.1 AA): semantic HTML, ARIA labels, focus management.
3. Performance: avoid re-creating 3D scenes; release WebGL on teardown.
4. Form UX: draft auto-save (localStorage), keyboard shortcuts (`Ctrl/Cmd+S`).
5. CDN integrity: versioned + verified SRI (Tailwind Play CDN cannot carry SRI).

## How to Check
Load the `code-quality` skill, or run directly:
```bash
node --check static/js/app.js static/js/*.js
bash .opencode/hooks/code-quality.sh
```

## Quality Gates
- No JS console/page errors on load or tab switch
- All tabs render (verified via screenshots)
- Forms keyboard navigable
- CSP compliant (no new inline scripts beyond existing)
- SRI hashes present AND correct on versioned CDN resources
