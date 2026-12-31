---
name: frontend-engineering
description: "Design, implement or review a LeadRank user journey or component, including UI states, accessibility and client integration."
---

# Product interface

Read the relevant [journey](../../../docs/APPLICATION_FLOW.md), [design tokens](../../../docs/DESIGN.md#proposed-visual-tokens) and [API operation](../../../docs/SYSTEM_ARCHITECTURE.md#http-api).

1. Identify role, state, next action and authoritative response. Check privacy of caches, first-party session flow and recovery after expiry or an ambiguous mutation.
2. Map loading, empty, error, success, stale and restricted states. Use shared presentation components. Keep calculations in the owning service and verify displayed units, labels and denominators.
3. Walk keyboard navigation, focus restoration, accessible names, error announcements and chart equivalents. Check narrow screens, long IDs, zoom and both themes. Distinguish missing results from measured zero.
4. For an export or settlement, reconcile the display against the committed snapshot. For a design-only request, identify browser checks still required.

**Return** the screen-state map, component and endpoint dependencies, accessibility findings and evidence for the requested journey.

[Verification](../../../docs/TEST_PLAN.md) · U01, U02.
