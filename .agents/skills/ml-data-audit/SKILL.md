---
name: ml-data-audit
description: "Audit LeadRank source data, chronological splits and feature availability before accepting a dataset or experiment. Use for evidence about data quality or leakage."
---

# Data quality and leakage audit

Start with the [source contract](../../../docs/DATA_CONTRACT.md#offline-input), [data audit](../../../docs/ML_DESIGN.md#data-audit) and [decision status](../../../docs/DECISIONS.md).

1. Identify the member, header, order, parser and digests. Compare expected and actual counts. If only the design exists, state which checks still need data.
2. Inspect the partition manifest and trace which rows informed each transformation, stopping rule and mapping. Flag any accidental final-label access before proceeding with an affected evaluation.
3. Profile development blocks with separate counts for missing, unknown and structural values. Compare full duplicates and matching inputs across boundaries without assuming customer identity.
4. Trace suspicious features through joins, cached encodings and sample generation. Record when each value was available relative to the decision. Use a synthetic late-only category to verify that prior fitted state cannot change.

**Return** a receipt, anomaly table, feature availability findings, affected runs and a reasoned recommendation on split approval or remediation.

[Verification](../../../docs/TEST_PLAN.md) · M01–M03.
