---
name: leadrank-business-logic
description: "Resolve or verify LeadRank domain decisions, including eligibility, payment, retry priority, corrections, closure and simulator arithmetic."
---

# Campaign behaviour

Use [business rules](../../../docs/BUSINESS_RULES.md) as the operational reference and [decisions](../../../docs/DECISIONS.md) for proposal status. For persistence consult the [transaction protocol](../../../docs/SYSTEM_ARCHITECTURE.md#transaction-protocol).

1. Build the smallest worked example with a local date, settings, ranked IDs, existing assignments, effective revisions and opening balances. Identify the exact governing section. Keep open decisions visible.
2. For planning, follow each candidate through eligibility and ordering. Show reasons for exclusions. Probe dates around a pause, a due date, local midnight and the end boundary. Check future work before deciding closure.
3. For settlement, trace holds, signed charge differences and counters after each action. Compare duplicate, concurrent, stale, over-budget and corrected outcomes. Reconcile the final ledger to outstanding work.
4. For scenarios, trace the population and intermediate totals from the same snapshot. Compare the worked example with a repeated customer, missing final labels and a saved version.

**Return** a transition, dated queue, ledger or scenario table as appropriate, plus the first divergence, affected requirement and regression example.

[Verification](../../../docs/TEST_PLAN.md) · T01, T04–T13.
