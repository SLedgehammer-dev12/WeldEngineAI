---
name: repo-indexer
description: >-
  Expert repository indexing, structural mapping, dependency graphing, change hotspot detection,
  and token-efficient context summarization for AI-assisted development workflows. Use when
  indexing a repository, creating or updating PROJECT_INDEX.md/PROJECT_INDEX.json, or analyzing
  codebase architecture, entry points, and dependency coupling.
---

# Repository Indexer Skill

Expert agent workflow for structural analysis, entry point mapping, dependency graphing, change hotspot detection, and token-efficient context generation.

## When to Use This Skill
- Indexing a new or modified repository to generate or update `PROJECT_INDEX.md` and `PROJECT_INDEX.json`.
- Mapping architecture, entry points, public API surfaces, and service boundaries.
- Generating internal dependency graphs, calculating fan-in/fan-out and instability metrics.
- Identifying change hotspots, maintenance risk surfaces, and architectural coupling bottlenecks.
- Producing compressed, token-efficient summaries for downstream agent consumption.

## Workflow Pipeline

### Step 1: Detect Index Freshness
1. Check for existing `PROJECT_INDEX.md` and `PROJECT_INDEX.json` in the root.
2. Evaluate `updated_at` against the staleness threshold (default: 7 days).
3. Check VCS/git history or filesystem mtimes for recent churn or structural drift.
4. If fresh and no structural drift exists, validate and halt; otherwise initiate full indexing.

### Step 2: Scan Repository Structure
1. Run parallel scans across 5 focus areas:
   - Source code (`src/`, `backend/`, `frontend/`, `static/`, etc.)
   - Tests (`tests/`, `spec/`, etc.)
   - Configuration (`package.json`, `requirements.txt`, `alembic.ini`, `.gitignore`, Dockerfiles, CI/CD)
   - Documentation (`README.md`, docs, ADRs, standards)
   - Scripts & Migrations (`scripts/`, `migrations/`, etc.)
2. Record file counts, text line counts, and language distributions.
3. Detect build systems, monorepo configurations, and layout conventions.

### Step 3: Map Entry Points and Service Boundaries
1. Locate application bootstrap entry points (FastAPI, Express, Django, CLI scripts, etc.).
2. Document public API surfaces (REST endpoints, WebSocket channels, CLI commands).
3. Map internal service boundaries and shared cross-cutting utilities.

### Step 4: Analyze Dependencies & Risk Surfaces
1. Parse imports to build internal dependency graphs.
2. Calculate fan-in, fan-out, and instability index (`I = fo / (fi + fo)`).
3. Check for circular dependencies and coupling anti-patterns.
4. Catalog external dependencies with versions and licenses.
5. Identify change hotspots and coverage/documentation gaps.

### Step 5: Generate Index Documents & Token Metrics
1. Generate `PROJECT_INDEX.md` with hierarchical, human-readable sections.
2. Generate `PROJECT_INDEX.json` adhering to the machine-parseable schema.
3. Calculate token budgets and compression savings against the full repository context.

### Step 6: Validate & Publish
1. Verify all referenced file paths exist.
2. Validate JSON syntax and consistency with Markdown index.
3. Confirm zero secrets or credentials are leaked in index artifacts.
4. Output findings to `TODO_repo-indexer.md` with trackable checklist items.
