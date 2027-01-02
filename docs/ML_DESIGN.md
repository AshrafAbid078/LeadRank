# ML design and selection protocol

ML-01–19 · [D01–D03 and D11](DECISIONS.md#decision-register). LeadRank estimates historical term-deposit subscription propensity to prioritize leads under a call limit. This protocol defines the controls used for [model selection](MODEL_IMPROVEMENT_REPORT.md) and [final evaluation](MODEL_EVALUATION.md).

[Data and split](#information-boundary) · [Metrics](#ranking-unit) · [Group review](#group-review) · [Serving](#serving-bundle-and-explanations) · [Monitoring](#monitoring) · [Reports](#evidence-by-phase)

## Information boundary

1. Verify the [source contract](DATA_CONTRACT.md) and preserve original row ordinals. No random shuffle. Order is a proxy for time. Exact event dates and reliable customer linkage are absent.
2. Before target exploration reserve the final partition. For N rows use cumulative floor boundaries at 60%, 70% and 85%. The P1 audit verified 41,188 records and retained the **one-based, inclusive** boundaries below. [Data quality report](DATA_QUALITY_REPORT.md)
3. The audit examined contiguous development blocks and retained the original boundaries. Never move the holdout to improve its composition. Keep the final label file outside notebooks, dashboards, demos and routine CI.

| Partition | Rows if N = 41,188 | Count | Allowed use |
|---|---|---:|---|
| Training | 1–24,712 | 24,712 | Expanding folds and final base fits |
| Calibration | 24,713–28,831 | 4,119 | Fit probability mappings |
| Validation | 28,832–35,009 | 6,178 | Select allowed model and mapping |
| Final test | 35,010–41,188 | 6,179 | One frozen evaluation with baseline |

### Data audit

Compare blanks, explicit unknowns, out-of-vocabulary categories and structural sentinels by feature and development block. Check numeric quantiles, non-finite inputs and consistency of prior contact fields. Compare full-row duplicates with repeated input patterns across development boundaries. Do not infer customer identity from a match. Record anomalies and any proposed cleaning before changing ordinals. A variant mismatch, invalid target, lost order or split overlap blocks P2.

## Representations and leakage controls

Use the allowlists in [the dictionary](DATA_CONTRACT.md#field-dictionary). A contains customer and prior history. B adds eight contextual fields. Compare A, B, A without history, B without economic fields, B without contact/calendar and A without age and marital. Record exactly which variants are eligible for deployment before comparing. A reduced eligible variant must be reproducible from its upload fields.

Remove `duration`, `campaign`, `y`, row order, IDs and restriction flags before any transformer. Derive a never-contacted indicator from `pdays = 999`. Replace that elapsed value with an explicit missing state and use a training-fold median for numeric estimators. Retain the indicator. Preserve explicit categorical unknowns. Use fold-fitted encoding with unseen handling, scaling for logistic regression, and native categorical processing for CatBoost where configured. Fit imputation, vocabularies, scaling and any weighting only inside each training prefix. Record distribution changes separately from preprocessing.

## Backtesting and search

- The expanding windows use the first 40%, 55%, 70% and 85% of the training partition as prefixes. Evaluate on the next 15% each time with floor boundaries. Discard the model after each fold. Verify non-overlap of each fold's fit and evaluation rows.
- Use a uniform random ordering with a fixed seed, Logistic Regression, Random Forest, XGBoost and CatBoost. Use a training-prevalence constant if a probability baseline is needed. Random rank keys are never probabilities.
- Use seed 1729, deterministic worker limits and pinned versions. Record seed exceptions, failed trials and elapsed time. Limit each trainable family to 50 candidate configurations total across feature variants. Count defaults and ablations. Reserve at least one matched comparison per ablation.
- The [search grid](../ml/configs/p3.toml) specifies three settings per family. The [experiment report](MODEL_IMPROVEMENT_REPORT.md#search-and-availability) records the number of configurations, worker limits and feature ablations.
- Select settings by mean fold Precision@100 on complete groups. Refit the chosen configuration per candidate on training only. Fit sigmoid and isotonic mappings on calibration only. Preserve the base model for validation and final evaluation.

## Evaluation and freeze

Rank descending by uncalibrated positive score. Resolve exact ties by ascending anonymous ID with bytewise collation. Use a stable generated ID offline. Display the selected probability separately. Compare identity, sigmoid and isotonic on the same validation customers. Select the eligible model with highest mean validation Precision@100. Break exact ties in favour of fewer required inputs, then simpler family in the order logistic, forest, XGBoost, CatBoost. Disclose near ties. Select the mapping for that model by lowest validation log loss, then Brier, then identity, sigmoid, isotonic. Identity must be a valid base probability.

See [the metric specification](#ranking-unit) for tails, threshold, intervals and undefined cases. Sign off the feature list, code and data digests, evaluation plan, threshold, mapping and candidate before final access. Do not refit on validation. Execute the frozen test and random comparator together. Retain predictions privately for predeclared summaries. Publish poor results and incidents.

### Trial record

Capture run ID and timestamp, parent run, source and split digests, commit, package lock, hardware, worker count, random seeds, model version, exact feature names, fold bounds, transformations, trial number, parameter values, elapsed time, peak memory, exceptions, metrics and artifact path. Preserve failed attempts against the family budget. Keep row-level data out of the public log.

For each finalist show a row per fold and validation batch with counts, positives, Precision@100, Lift@100, difference from random and difference from logistic regression. Include all secondary measures defined in [evaluation](#ranking-unit). Mark B research-only until D02 is resolved. Report latency, bundle size and eligible deployment status alongside predictive quality.

## Ranking unit

Preserve original partition order, split into consecutive non-overlapping groups, then rank **inside each group**. Use complete groups of 1,000 and K = 100 for the primary macro mean. Repeat at 500 and 2,000 and on the whole partition as one group. Report size, positive count and optional metrics of each short tail separately, excluding it from complete-group means. The whole-partition result includes the tail.

Under D01 the primary validation view has six complete groups plus 178 records. The final partition has six complete groups plus 179. The [published P4.2 results](MODEL_EVALUATION.md) report the tail separately.

| Measure | Definition and undefined cases |
|---|---|
| Precision@50/100/200 | Hits in first K divided by K. Mark unavailable if group size is below K |
| Recall@100 | Hits in first 100 divided by all positives. Undefined with zero positives |
| Lift@100 | Precision@100 divided by group prevalence. Undefined with zero prevalence |
| PR-AUC | Report average precision using recall increments and identify this convention |
| ROC-AUC | Area under the ROC from raw scores. Require both classes for discrimination comparisons |
| F1 | Twice TP divided by twice TP plus FP plus FN, with fixed probability threshold 0.5. Report undefined if denominator is zero |
| Brier and log loss | Mean squared probability error and mean negative log likelihood. Clip only for logarithms at 1e−15 and 1−1e−15 |
| Calibration curve | Ten fixed equal-width probability bins, inclusive of 1 in the last bin. Publish counts, means and observed rates. Mark empty bins |

Use full-precision probabilities. Publish whole-partition discrimination and calibration alongside group ranking results. State valid and excluded counts for every mean. A group with zero positives still contributes zero precision. A single-class group gets no comparative PR/ROC area. Do not replace undefined metrics with zeros.

## Random baseline and uncertainty

Within each group, expected random precision equals prevalence. Also summarize seeded random permutations on identical rows with the seed and repetition count recorded in advance (1,000 repetitions). Compare paired model-minus-baseline group differences. For each primary summary report mean, min, max and a descriptive 95% percentile interval from 10,000 bootstrap draws of complete group IDs with replacement, seed 1729. Preserve pairing. Six ordered groups may be dependent. Treat intervals as descriptive and show every group.

**Hand check.** A synthetic group of 1,000 contains 80 positives and 20 in the first 100. Precision is 0.20, recall 0.25, prevalence 0.08 and lift 2.5. These figures only test the evaluator.

## Group review

Use fixed validation batches, the same ranking capacity and paired rows for A and A without age and marital. Hold model family, folds and seed fixed for the ablation. Refit preprocessing after removing fields. Keep group fields in a separate evaluation view indexed by ordinal. Do not send them to a reduced estimator. Document any independently tuned comparison separately.

Descriptive age bands are under 30, 30–44, 45–59 and 60+. Preserve each recorded marital category, including unknown. Examine intersections only where supported. The [group analysis](../ml/src/leadrank_training/fairness.py) suppresses groups below 30 rows, precision below 30 selections and recall below 10 positives. This is a reporting heuristic, not a guarantee of privacy or precision. Do not back-calculate suppressed cells from displayed totals.

| Measure by group | Denominator | What to inspect |
|---|---|---|
| Representation | Eligible group rows / all eligible rows | Change across ordered batches |
| Selection rate | Selected group rows / group rows | Gaps in access to calls |
| Precision | Selected group positives / selected group rows | Small selected samples |
| Recall | Selected group positives / group positives | Missed subscribers |
| Reliability | Mean probability and recorded rate on the same rows | Over- or underestimation |
| Brier | All evaluable rows within group | Probability error after mapping |

Publish signed differences from overall rates, matched ablation changes and variation across batches. Record the largest supported gap, possible proxies, performance trade-offs and mitigation decision. Predeclare any test summaries before final access.

## Serving bundle and explanations

Bundle the exact input schema, preprocessing, estimator, mapping, output class order, versions, dependency lock, digests, split manifest, thresholds, reference distributions and known-input checks. Verify provenance, finite score, probability bounds, deterministic order and offline/API parity before promotion. Use trusted immutable artifacts only. Record model version on every ranking.

Compute global mean absolute SHAP on a fixed development sample with the background, transformed feature grouping and output scale recorded. Compute individual contributions only on demand for the matching version. Check base plus contributions against the explained raw output in its declared units. Never decompose the displayed calibrated percentage or imply causation. The [resource rehearsal](MODEL_CARD.md#local-resource-rehearsal) covers the loaded API, parser, scoring and on-demand explanations.

## Monitoring

Section 9 of the requirements governs monitoring. Recompute feature and score aggregates on scoring. Reconcile outcome metrics when a report opens. Include campaign snapshot time, model version, baseline digest, population size and cohort definition with every comparison.

| Signal | Reference and population | Computation | Interpretation |
|---|---|---|---|
| Numeric drift | Eligible scored leads vs training | Use frozen training quantile boundaries, merge duplicate edges and include extremes. Separate missing and never-contacted states | Show bin shares and largest changes |
| Category drift | Eligible leads vs training vocabulary | Compare shares on a shared domain including unknown, unseen and missing buckets | Distinguish an allowed unknown from an unseen category |
| Prediction drift | Raw scores vs same-version validation scores | Use fixed validation bins and report tail shares | Changes in mix can move ranks without implying a defect |
| Missingness and unknowns | All parsed rows before exclusions vs training | Per-column count divided by rows examined. Retain aggregates only | Report rejection counts so validation does not hide poor input |
| Outcome coverage | Distinct ever-listed customers | Use the [reporting population definition](BUSINESS_RULES.md#reporting-populations-and-snapshots) | A release has no final label. Repeated attempts add no customers |
| Observed conversion | Current final labels only | Use the [effective-outcome rate definition](BUSINESS_RULES.md#reporting-populations-and-snapshots) | Always show counts and coverage beside the rate |

Use total variation distance for aligned bins, half the sum of absolute share differences. Range is zero to one. Missing baseline, mismatched version, empty population or zero denominator yields unavailable with reason. Never silently substitute the latest reference. Use current effective revisions, excluding superseded outcomes.

**Proposed triage thresholds for review.** Below 100 scored rows show small-sample context instead of automated drift flags. At 100 or more, review a distance ≥ 0.10 or a missing/unknown change of at least 5 percentage points. These are unvalidated prompts for investigation. Benchmark them on development windows before adoption. Schema failure is an ingestion or readiness error, independent of these thresholds.

**Synthetic reconciliation.** Ten distinct customers appear in 14 assignments. Two subscribe, three decline and five lack final labels. Coverage is 5/10 = 50%. Conversion is 2/5 = 40%. Four extra assignments change neither denominator.

Investigate parsing and model version first, then mix and publication timing. Compare coverage and explain selection bias before interpreting outcome movements. Document cause, affected cohorts, action and follow-up. Never trigger automatic training or promote a model in response to an alert.

### P9 reference extension

The P4 `references.json` records boundaries and categorical counts but lacks numeric and validation-score bin counts. P9 adds `monitoring-reference-v1.json` and a separate `monitoring-manifest.json`; the frozen model, original manifest and final evaluation remain unchanged. `ml/scripts/build_monitoring_extension.py` verifies the frozen development split and original reference digest, reads training/validation inputs only from the development partitions, and scores validation inputs with the portable frozen model. It performs no fitting and opens no final-test labels. The extension records model/version, source partition digests, complete bin counts and a reference digest. It also packages the existing published data-quality and experiment documents by digest, without creating new experiment results.

Numeric boundaries are sorted and unique. Bins use bisect-right: below the first edge, successive half-open intervals and an upper-tail bin starting at the last edge. Missing numeric values and pdays=999 never-contacted values have separate buckets. Categorical comparisons align the schema vocabulary plus explicit missing/unseen buckets; allowed `unknown` remains distinct. Training is the feature/quality reference and validation is the raw-score reference. Keep exact counts and denominators beside shares and TV distance.

Pre-exclusion missing, unknown and unseen counts are recorded while parsing every structurally valid CSV data row, including duplicate, invalid and restricted rows. Old imports have nullable quality metadata and must show unavailable rather than reconstructing omitted raw rows. Monitoring snapshots publish with rankings and can be generated from an existing live ranking on first report access. A changed digest or model after a measured snapshot returns unavailable; it does not silently substitute a newer reference. Thresholds remain the unvalidated review prompts above, without automated training or promotion. Outcome aggregation follows the owner's D08 choice and [reporting contract](BUSINESS_RULES.md#reporting-populations-and-snapshots).

## Evidence by phase

The API serves version-matched aggregate documents under ML-19. Synthetic fixtures carry separate labels. The public documents summarize each stage of the evaluation.

| Phase | Published record | Minimum evidence |
|---|---|---|
| P1 | [Data quality](DATA_QUALITY_REPORT.md) | Source, license, digests, parser, schema, row reconciliation, missingness, duplicates, development class balance and shift by ordinal, leakage review and frozen split |
| P2–P3 | [Baseline](EXPERIMENT_REPORT.md) and [selection](MODEL_IMPROVEMENT_REPORT.md) | [Trial records](#trial-record), paired feature ablations, calibration alternatives, failed trials, runner-up, eligible winner and replay evidence |
| P3 | [Group sensitivity](MODEL_IMPROVEMENT_REPORT.md#group-sensitivity) | [Group review](#group-review), support and suppressed cells, paired differences, limitations and decision |
| P4 | [Final evaluation](MODEL_EVALUATION.md) | Freeze ID, operator, date, artifact digest, seeds, actual batch counts, tails, random comparison, uncertainty, discrimination, reliability and limitations |
| P4 | [Model card](MODEL_CARD.md) | Intended population and excluded uses, attribution, version, input manifest, selection, final evidence, explanation scale, fairness, resources, monitoring and rollback reference |

The single final evaluation is complete. Preserve the access record and use saved aggregate metrics for reporting. Repeating this evaluation or selecting a new candidate on the same final outcomes would invalidate the holdout.

## Interpretation limits

The [UCI data](https://doi.org/10.24432/C5K306) comes from Portuguese campaigns in 2008–2010. File order approximates time and repeated customers may cross boundaries. Historical selection and sparse final labels limit comparisons to the wider population. Drift can impair calibration. Correlated inputs can shift SHAP contributions. Removing age and marital status alone cannot establish fairness.

Restrict use to marketing scenarios. Scores provide no evidence of incremental revenue, suitability for credit or validated performance in Bangladesh. A real pilot needs local validation, a contact permission process and governance review. Anonymous IDs still carry re-identification risk when paired with customer attributes.
