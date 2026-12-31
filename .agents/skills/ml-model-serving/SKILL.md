---
name: ml-model-serving
description: "Prepare or review a LeadRank serving artifact, runtime parity, explanations or production monitoring evidence."
---

# Model serving and monitoring

Consult [serving](../../../docs/ML_DESIGN.md#serving-bundle-and-explanations), [monitoring](../../../docs/ML_DESIGN.md#monitoring) and [runtime checks](../../../docs/SYSTEM_ARCHITECTURE.md#deployment) for the requested path.

1. Match the model, schema, preprocessing, probability mapping and reference versions. Check trusted provenance, wrong-version rejection and development fixture parity after reload. Compare scores with a declared tolerance and ranks exactly.
2. For explanations, confirm authorization, class and output scale. Verify reconstruction before and after grouping transformed features. Exercise an unavailable historical model.
3. For monitoring, align cohort and baseline digests. Rebuild shares and denominators from effective outcomes. Check zero support, corrections and unavailable references against the worked example.
4. For performance, distinguish idle startup and warm timing. Measure peak memory with inference and an explanation together. Identify a compatible rollback bundle.

**Return** the version receipt and requested parity, attribution, drift or resource evidence, including explicit reasons to withhold promotion.

[Verification](../../../docs/TEST_PLAN.md) · M06–M08, O01.
