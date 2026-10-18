# Agent Skills & Orchestration Model

This project integrates the engineering patterns and specialist personas from [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills).

## Three Composable Layers
1. **Skills (`.agents/skills/` & `.opencode/skills/`)**: Procedural workflows with strict exit criteria (The *How*).
2. **Personas (`agents/` & Antigravity built-in subagents)**: Specialist roles with dedicated perspectives (The *Who*).
3. **Commands (`.opencode/command/`)**: Lifecycle entry points and fan-out orchestrators (The *When*).

---

## Lifecycle Mapping (Implicit Commands & Skills)

Coding tasks follow this lifecycle:
- **DEFINE** → `spec-driven-development` (structured specification before coding)
- **PLAN** → `planning-and-task-breakdown` (dependency graph, atomic tasks)
- **BUILD** → `incremental-implementation` + `test-driven-development` (thin slices, TDD RED-GREEN-REFACTOR)
- **VERIFY** → `debugging-and-error-recovery` (root cause isolation)
- **REVIEW** → `code-review-and-quality` / `code-reviewer` (5-axis review: correctness, readability, architecture, security, performance)
- **SHIP** → `shipping-and-launch` / `/ship` (Parallel fan-out across specialists → merge into GO/NO-GO decision)

---

## Orchestration: Parallel Fan-Out with Merge

When launching a pre-flight review, security audit, or `/ship`:
1. **Fan-Out:** The orchestrator dispatches specialist subagents in parallel (using `invoke_subagent` in Antigravity or `Task` in OpenCode):
   - `code-reviewer`: 5-axis review
   - `security-auditor`: security vulnerability and OWASP review
   - `test-engineer`: test coverage and QA audit
   - `web-performance-auditor`: Core Web Vitals & frontend performance (if UI touched)
2. **Merge:** The orchestrator synthesizes the findings in the main conversation:
   - **Blockers:** Must fix before merge/ship.
   - **Recommended:** Important improvements.
   - **Rollback Plan:** Signals, recovery procedure, RTO.
   - **Verdict:** GO or NO-GO.

Personas do not call other personas; the user or slash command is the sole orchestrator.

---

## Anti-Rationalization Rules
Never bypass skills with these thoughts:
- "This task is too small for a skill"
- "I can just quickly implement this"
- "I'll add the tests later"

Always apply the relevant engineering skill and maintain Ponytail's lazy senior dev rule: write the minimum code necessary, never cut verification, data integrity, or security.
