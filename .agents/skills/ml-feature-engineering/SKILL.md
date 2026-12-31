---
name: ml-feature-engineering
description: "Create or verify LeadRank feature transformations, ablation manifests and offline-to-serving input consistency. Use the data audit skill for source provenance."
---

# Feature transformations

Use the [field dictionary](../../../docs/DATA_CONTRACT.md#field-dictionary) and [representation design](../../../docs/ML_DESIGN.md#representations-and-leakage-controls).

1. Create ordered manifests for the requested variants. Trace derived terms to source columns. Confirm that removing a field removes every derived input and changes the upload template accordingly.
2. Fit each prefix independently. Compare a never-contacted record, genuine zero, ordinary elapsed time and missing input. Test allowed unknown, valid unseen and invalid categories separately.
3. Pass one synthetic row through the training transform and the reloaded serving path. Compare names, order, types, output dimensions and class convention. Check fit state remains unchanged by inference.

**Return** the manifest difference, transformation scope, fixture results and any input that cannot be supplied at prediction time.

[Verification](../../../docs/TEST_PLAN.md) · M01, M08.
