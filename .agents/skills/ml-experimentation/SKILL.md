---
name: ml-experimentation
description: "Plan or run authorized LeadRank development backtests, ablations and tuning. Use for training candidate models and reproducing development runs."
---

# Development experiments

Follow [backtesting](../../../docs/ML_DESIGN.md#backtesting-and-search), [trial records](../../../docs/ML_DESIGN.md#trial-record) and [the role of each partition](../../../docs/ML_DESIGN.md#information-boundary).

1. Check the approved split and feature eligibility first. Allocate the family trial budget across defaults, comparisons and failures before fitting.
2. Verify prefix boundaries and class support. Compare candidate families against the planned baselines using matching ordered groups. Pair ablations by seed, folds and settings.
3. Record failed trials as well as successful fits. Replay one development candidate using the recorded data, dependency versions, parameters and seed. Explain any deviation.
4. Hand fitted candidates and aligned development predictions to the evaluation stage. Avoid opening the final holdout during search or replay.

**Return** the trial ledger, consumed budget, paired comparisons, reproducibility check and candidate shortlist with eligibility caveats.

[Verification](../../../docs/TEST_PLAN.md) · M02–M04.
