# P4 final model evaluation

One frozen evaluation completed at 2026-12-31T20:03:01.589100+00:00. The owner requested full P4. The final access marker and completion receipt are stored with the private holdout outside the repository. The evaluator created its exclusive marker before opening the final CSV. Subsequent execution is rejected. Publication and notebook execution use these saved aggregates.

## Final cohort and primary result

The final 6,179 rows contain 2,376 recorded subscriptions (38.45%). Training had 4.81% and validation had 10.65%. Source order is preserved. This large change limits probability reliability and cross-period comparisons.

Six complete 1,000-row batches contribute to the primary mean. The final 179-row tail is reported separately. The frozen model selects 321 subscribers among 600 selected leads. Random expectation is 228.5 across those slots. The seeded random sample selects 217 and P2 selects 316.

| Candidate | Precision@100 | Batch range | 95% descriptive interval | Average precision | ROC-AUC | Brier | Log loss |
|---|---:|---:|---:|---:|---:|---:|---:|
| frozen_model | 53.50% | 11%–72% | 34.83%–66.83% | 0.4802 | 0.5496 | 0.3010 | 0.9119 |
| random | 36.17% | 10%–54% | 24.00%–46.00% | 0.3845 | 0.5027 | 0.3499 | 1.1974 |
| p2_logistic_a | 52.67% | 9%–71% | 33.17%–66.33% | 0.4786 | 0.5460 | 0.3225 | 1.1804 |

| Batch | First ordinal | Subscribers / 1,000 | Model P@100 | Seeded Random P@100 | Random expectation |
|---|---:|---:|---:|---:|---:|
| 1 | 35,010 | 128 | 11% | 10% | 12.8% |
| 2 | 36,010 | 336 | 48% | 35% | 33.6% |
| 3 | 37,010 | 343 | 56% | 33% | 34.3% |
| 4 | 38,010 | 431 | 67% | 46% | 43.1% |
| 5 | 39,010 | 541 | 72% | 54% | 54.1% |
| 6 | 40,010 | 506 | 67% | 39% | 50.6% |

The model exceeded random expectation by 15.42 percentage points (paired 95% interval 7.85 to 20.92). Its difference against P2 was 0.83 points (interval -0.50 to 2.33). Bootstrap resampled six group IDs jointly 10,000 times at seed 1729. Adjacent groups can be dependent. The first batch's model precision was below random expectation.

## Secondary measures and probability quality

Macro Precision@50 / @100 / @200 is 54.33% / 53.50% / 48.58%. Macro Recall@100 is 13.55% and Lift@100 is 1.355. Whole-partition F1 at 0.5 is 0.1028.

Precision@100 at batch sizes 500 and 2,000 is 48.33% and 55.00%. The whole-partition Top 100 precision is 62.00%. These settings use different calling capacities. In the 179-row tail there are 91 subscribers, with model Precision@100 of 55%, versus P2 57% and seeded Random 49%. Precision@200 is unavailable for this tail.

The probability sum over all final rows is 822.4, versus 2,376 observed subscriptions. Mean predicted probability is 13.31%. Log loss is 0.9119 and Brier is 0.3010. These improve on the declared P2 and training-prevalence comparators while still showing substantial underprediction. Keep financial outputs labelled scenario estimates. A new pilot requires a fresh, independent validation of its probability estimates. Preserve this final result when planning future changes.

## Evidence

The complete calibration-bin table, all K metrics, robustness groups and random permutation summaries are in artifacts/experiments/p4-final/metrics.json. The evaluation records the selected artifact digest, evaluator digest, split, configuration, environment and seed. Frozen input and selection are in the [P3 report](MODEL_IMPROVEMENT_REPORT.md). The [P4 notebook](../ml/notebooks/p4_final_evaluation.ipynb) visualizes the saved result.

Final metrics SHA-256 ceabcaae2398332d34b8b8a807495f1908f6f2284789196e64a94311a3abce41.
