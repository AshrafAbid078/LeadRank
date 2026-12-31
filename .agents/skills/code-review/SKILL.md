---
name: code-review
description: "Review an existing LeadRank change or document, diagnose a reported defect or trace requirements to evidence. Use for findings and root cause analysis."
---

# Review and diagnosis

Locate the owner of each rule through the [review map](../../../README.md#review-map), then compare [requirements](../../../docs/REQUIREMENTS.md), [proposals](../../../docs/DECISIONS.md) and [test coverage](../../../docs/TEST_PLAN.md).

1. Establish the scope, baseline and changed behaviour. For review-only work, inspect without editing. Distinguish an introduced defect from an existing limitation or open choice.
2. Trace the smallest safe input to the first divergence across boundaries. Test a competing explanation or look for an existing guard before reporting. Separate the trigger from downstream effects.
3. For documentation, trace IDs through responsible sections, tasks and acceptance tests. Check links, wire units, worked examples and stale policy copies. A planned test is not evidence of a passing implementation.
4. Prioritize findings by impact and reproducibility. Use a controlled synthetic reproduction when in scope. Never repair live records or repeat a final evaluation as part of diagnosis.

**Return** location, triggering condition, impact, confidence, focused correction and retest for each finding. If none are substantiated, state what was checked and what remains unverified.

[Verification](../../../docs/TEST_PLAN.md) · Relevant T, M, S, U or O cases and acceptance criteria.
