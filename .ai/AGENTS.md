# Agent Context Loading & Task Execution Protocol

As an AI engineer working on this repository, you must follow this strict context-loading and execution protocol to maximize efficiency and maintain persistent architectural integrity.

---

## 1. Context Loading Hierarchy

Do NOT recursively scan the entire repository. Load documentation strictly by tier:

### Level 1 — ALWAYS Read (Start of every session/task)
- .ai/PROJECT.md: Identity, user workflow, project domain, core directives.
- .ai/STATE.md: Current live project state, passing/failing tests, immediate next action.
- .ai/TASKS.md: Prioritized backlog and pending checklist items.

### Level 2 — Read When Relevant to Current Task
- .ai/SPEC.md: Authoritative functional specification (frozen).
- .ai/ARCHITECTURE.md: Module boundaries and unidirectional dependency flow.
- .ai/DO_NOT_CHANGE.md: 16 immutable architectural invariants.
- .ai/DECISIONS.md: Architectural Decision Records (ADR-001 through ADR-016).

### Level 3 — Read When Needed for Code Writing
- .ai/CONVENTIONS.md: Naming rules, Pydantic v2 schemas, CTE guidelines, error envelopes.
- .ai/TESTING.md: Test suites and the 8-point Definition of Done.
- Relevant source files and tests specific to the task.

### Level 4 — DO NOT SCAN Unnecessarily
- data/ (raw datasets, SQLite files, bootstrap archives)
- 
ode_modules/, .venv/, .git/, __pycache__/, .pytest_cache/
- Build artifacts and binary logs

---

## 2. Task Execution Protocol

For every implementation task:
1. **Load State**: Read PROJECT.md, STATE.md, and TASKS.md.
2. **Identify Task**: Select the top-priority uncompleted task from TASKS.md.
3. **Consult Spec**: Read ONLY the specific section of SPEC.md and ARCHITECTURE.md governing this component.
4. **Implement Minimally**: Write the smallest correct, idiomatic implementation adhering to CONVENTIONS.md and DO_NOT_CHANGE.md.
5. **Verify Locally**: Execute tests using pytest to confirm functionality and check for regressions.
6. **Update Memory**:
   - Update .ai/STATE.md (mark milestone / tests).
   - Update .ai/TASKS.md (check off task).
   - Update .ai/CHANGELOG.md (record addition/fix).
   - Update .ai/WORKLOG.md (summarize session actions).
7. **Report**: Clearly state what changed and what remains.
