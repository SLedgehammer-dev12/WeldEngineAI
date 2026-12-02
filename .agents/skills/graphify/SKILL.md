---
name: graphify
description: >-
  Deterministic AST codebase knowledge graph, call-graph analyzer, impact
  mapping, and FastAPI/SQLite/JS topology analyzer for WeldEngineAI (WPS).
  Indexes Python & JS files, classes, functions, FastAPI routes, SQLite tables,
  imports, and maps affected downstream consumers and linked test suites.
---

# Graphify (WeldEngineAI Knowledge Graph & Impact Analyzer)

Graphify turns the WeldEngineAI (`WPS`) codebase, routes, database schema, JS frontend, and test suite into a queryable local knowledge graph (`.graphify/graph.json` + `.graphify/GRAPH_REPORT.md`) using deterministic Python AST + JS regex analysis with zero external dependencies.

## Local WeldEngineAI Commands (Zero-Dependency, Instant)

Run these from the `/Users/macbook/Documents/Kodlama/WPS` repository root:

```bash
# Rebuild knowledge graph snapshot (.graphify/graph.json & .graphify/GRAPH_REPORT.md)
python3 .agents/skills/graphify/scripts/graphify.py build

# Impact analysis for a file or symbol
python3 .agents/skills/graphify/scripts/graphify.py impact backend/engines/audit/checks/position_progression.py
python3 .agents/skills/graphify/scripts/graphify.py impact evaluate_wpq

# Find callers of a function or class
python3 .agents/skills/graphify/scripts/graphify.py callers normalize_position

# Tests linked to a module
python3 .agents/skills/graphify/scripts/graphify.py test-map wpq_engine

# Graph metrics, FastAPI routes, and DB table usage
python3 .agents/skills/graphify/scripts/graphify.py stats
```

## Standard Workflow in WeldEngineAI

1. Run `python3 .agents/skills/graphify/scripts/graphify.py build` to refresh `.graphify/graph.json` and `.graphify/GRAPH_REPORT.md`.
2. Run `impact <target>` and `callers <symbol>` before modifying any standard matrix, engine calculation, schema, or route signature.
3. Run `test-map <module>` to identify linked test suites before running targeted and full verification.
4. Pair with `repo-indexer` (`PROJECT_INDEX.md` / `PROJECT_INDEX.json`) and `wps-development` when planning cross-cutting changes across `backend/engines/`, `static/js/`, and `static/index.html`.
