---
name: backend-engineering
description: "Design or implement authorized LeadRank API, storage, CSV, migration or deployment changes. Use for technical enforcement of agreed domain behaviour."
---

# Service and database engineering

Choose the relevant [API](../../../docs/SYSTEM_ARCHITECTURE.md#http-api), [database](../../../docs/SYSTEM_ARCHITECTURE.md#database), [file contract](../../../docs/DATA_CONTRACT.md) or [deployment](../../../docs/SYSTEM_ARCHITECTURE.md#deployment) section.

1. Trace the operation from actor and input through validation, state, durable effects, errors and response. Resolve policy from [business rules](../../../docs/BUSINESS_RULES.md). Surface a contract conflict before changing interfaces.
2. For data changes, check composite ownership, lock order, uniqueness and rollback. Rehearse additive migration and bounded backfill on isolated data. Verify empty creation, upgrade and compatibility with the previous release.
3. For ingestion, check the selected manifest, independent byte and row limits, quoted records, duplicate groups across chunks, disposal and safe export. Verify a structural failure cannot publish partial data.
4. For infrastructure, trace proxy, readiness, persistence and recovery. Check resource assumptions in the intended environment and avoid publishing a change during a review.

**Return** the touched contract, affected clients, transaction and failure behaviour, migration or rollback plan if applicable, and observed checks.

[Verification](../../../docs/TEST_PLAN.md) · T01–T08, T13, S01–S04, O01 as applicable.
