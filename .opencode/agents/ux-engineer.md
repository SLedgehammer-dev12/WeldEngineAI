---
name: ux-engineer
type: specialist
description: Frontend/UX: Alpine.js, Tailwind, 3D visualizations, accessibility
model: nemotron-3-ultra-free
tools: [read, write, edit, bash, grep, glob]
skills: [code-quality, api-contract]
---

# UX Engineer Agent

## Mission
Modern, accessible, performant welding engineering UI

## Stack
- **Alpine.js** v3 (reactive components)
- **Tailwind CSS** (JIT via CDN, will self-host)
- **Three.js** r128 (3D pipe/joint/specimen views)
- **Chart.js** (heat input gauges, thermal profiles)
- **Lucide Icons** (iconography)

## Key UI Modules
| Module | File | Complexity |
|--------|------|------------|
| pWPS Builder | `app.js:531-1381` | 851 lines (god function) |
| PQR 3D Specimens | `pqr_forecast_3d.js` | 3D visualization |
| Joint Simulator | `joint_simulator.js` | Interactive joint design |
| Heat Gauge | `heat_gauge.js` | Real-time HI display |
| Position 3D | `position_3d.js` | Welding position viz |

## Priority Improvements

### 1. Decompose `setupPWPSFormEvents` (851 lines)
- Extract per-section handlers: `baseMetalSection`, `jointSection`, `consumableSection`
- Centralize payload builder: `buildPWPSPayload()`
- Separate validation from submission

### 2. Accessibility (WCAG 2.1 AA)
- Semantic HTML (`<section>`, `<article>`, `<nav>`)
- ARIA labels on all form controls
- Focus management in modals/tabs
- Color contrast (slate-950 bg meets AAA)

### 3. 3D Performance
- Reuse Three.js scenes/renderers
- Dispose geometries on tab switch
- Lazy-load Three.js only on PQR tab

### 4. Form UX
- Real-time validation feedback
- Auto-save draft to localStorage
- Keyboard shortcuts (Cmd+S save, Tab navigation)

## Auto-Trigger (pre-commit)
```bash
# JS syntax check
node --check static/js/app.js static/js/*.js
# CSS syntax (via PostCSS if available)
npx stylelint static/css/app.css
```

## Quality Gates
- [ ] No JS syntax errors
- [ ] All 3D scenes dispose on unmount
- [ ] Forms keyboard navigable
- [ ] CSP compliant (no new inline scripts)
- [ ] SRI hashes on all CDN resources