---
name: ml-evaluation
description: "Evaluate LeadRank candidate predictions and review ranking, calibration, group metrics, selection or a frozen test report."
---

# Evaluation and model selection

Select the relevant [metrics](../../../docs/ML_DESIGN.md#ranking-unit), [freeze rule](../../../docs/ML_DESIGN.md#evaluation-and-freeze), [group review](../../../docs/ML_DESIGN.md#group-review) and [report requirements](../../../docs/ML_DESIGN.md#evidence-by-phase).

1. Establish whether the request concerns validation, a review of saved final outputs or an explicitly authorized first final evaluation. Check the freeze record before final access. Review stored results without initiating another run.
2. For ranking, verify grouping happens before sorting. Reconcile the hand example, short tails, zero positives and tie cases. Check the comparator and resampling use matching groups.
3. For calibration, align row IDs and classes. Check fit and selection partitions, mapping support, empty bins, clipping and displayed ties. Confirm that a mapping cannot reorder customers.
4. For fairness, use matched variants, denominators and suppression checks. Report uncertainty, proxies and possible cohort changes. Explain any proposed mitigation separately from measured findings.

**Return** per-group evidence, mapping comparison, selection rationale or holdout result as requested, with uncertainty and missing evidence clearly identified.

[Verification](../../../docs/TEST_PLAN.md) · M03–M06.
