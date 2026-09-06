# Advanced Analytics Copilot Capability Targets

**Target Phase**: Advanced Analytics Copilot (Level 5)  
**Target Milestone**: 10/10 Production-Grade Reasoning Copilot  

---

## 1. Architectural Targets

1. **Analytical Planning Engine**:
   - System accepts a user question and formulates an `AnalysisPlan` containing structured `AnalysisStep[]`.
   - Distinguishes 6 analytical goals: `TREND`, `RANKING`, `COMPARISON`, `RELATIONSHIP`, `ROOT_CAUSE`, `MULTI_DIMENSIONAL`.
2. **Multi-Hop Execution**:
   - Executes dependent steps sequentially, dynamically piping outputs of Step $N-1$ into derived filters for Step $N$ across existing 6 MCP tools.
3. **Analytical Evaluator**:
   - Evaluates intermediate results against metric validity, grain compatibility, evidence sufficiency, and causal restraint.
4. **Bounded Replanning Loop**:
   - Automatically replans when initial evidence is insufficient (`max_replans=1`, `max_steps=4`, `timeout=10.0s`).
5. **Root-Cause Analysis**:
   - Decomposes performance swings mathematically: $\Delta \text{Revenue} = \text{Price Effect} (\Delta \text{AOV}) + \text{Volume Effect} (\Delta \text{Orders})$, followed by category and seller attribution.
6. **Hypothesis & Association Analysis**:
   - Bivariate relationship estimation (correlation, sample size, direction, magnitude) with explicit "association is not causation" guardrail.
7. **Analytical Conversation State**:
   - Persistent `AnalyticalState` tracking active goal, active entities, working hypothesis, and investigation stage across multi-turn investigations.
8. **Clarification Intelligence**:
   - Low ambiguity → immediate execution.
   - Medium ambiguity → reasonable default with transparent assumption.
   - High ambiguity → interactive clarification prompt.
9. **Evidence & Confidence Modeling**:
   - Structured `Evidence` object attached to each claim (claim, calculation, sample size, confidence, limitations).
10. **Self-Verification Gate**:
    - Pre-response check verifying claims against tabular data, arithmetic accuracy, and non-causal phrasing.

---

## 2. Benchmark Target: 100 Scenarios Suite

| Category | Tests | Target Pass Rate |
|:---|---:|:---:|
| Direct Analytics | 15 | 100% |
| Natural-Language Variations | 10 | 100% |
| Semantic Distinctions | 10 | 100% |
| Parameter Extraction | 10 | 100% |
| Multi-Tool Composition | 10 | 100% |
| Multi-Hop Execution | 10 | 100% |
| Root-Cause Analysis | 10 | 100% |
| Hypothesis / Relationship | 5 | 100% |
| Conversational Multi-Turn | 10 | 100% |
| Ambiguity & Clarification | 5 | 100% |
| Boundary Refusals & Insufficient Evidence | 5 | 100% |
| **TOTAL** | **100** | **$\ge 95\%$** |

---

## 3. Regression Gate Criteria

- Pytest suite: 100% pass rate (existing 33 + new copilot unit/integration tests).
- Zero Cartesian join explosions (1.0000 match ratio against reference SQL).
- Sub-second execution for simple single-step queries; $<3.0\text{s}$ for multi-hop investigations.
- Zero external dependencies added (strict Invariant 14 compliance).
