# P2 baseline experiment report

P2.1–P2.3 · Verified development results for the Random and Logistic Regression baselines. The final test CSV remains reserved for P4.2. [Frozen split manifest](../ml/configs/split-manifest.json) · [English Jupyter walkthrough](../ml/notebooks/p2_baselines.ipynb)

## Configuration

- **Random** uses a uniform seeded permutation for ranking and the training-slice subscription rate as a constant probability. The analytical expectation for Precision@100 equals each complete batch's prevalence.
- **Logistic A** uses 10 customer and prior-campaign fields. **Logistic B** adds eight contact, calendar and macroeconomic fields for research.
- The shared input transform validates the ordered feature list, preserves explicit unknown categories and maps `pdays=999` to an unavailable interval plus an indicator. The model fits median imputation, scaling and one-hot vocabularies only on the current training prefix. Valid categories unseen during fitting use the encoder's zero-vector fallback for that field. [Feature code](../shared/src/leadrank_model/features.py)
- Logistic Regression used `C=1.0`, `lbfgs`, a 1,000-iteration cap, seed 1729 and one numerical worker thread. Probability outputs are the original Logistic Regression probabilities. Validation was scored after fitting on all 24,712 training rows. P2 leaves calibration-set fitting and model tuning to P3.
- The ML lockfile pins scikit-learn 1.8.0. Windows blocked a native module imported by the initially resolved 1.10.0 wheel. The official 1.8.0 build fit and replayed successfully on this machine.

## Validation ranking

Six complete consecutive batches of 1,000 rows, followed by a separate 178-row tail. Each batch is ranked independently. Exact ties are resolved by the stable offline ID. The primary metric averages the six batch values.

| Baseline | Precision@50 | Precision@100 | Precision@200 | Recall@100 | Lift@100 | Batch P@100 range | 95% descriptive P@100 interval |
|---|---:|---:|---:|---:|---:|---:|---:|
| Seeded Random | 11.33% | 10.17% | 10.58% | 8.89% | 0.89× | 3–30% | 5.17–18.50% |
| Logistic A | 22.67% | **18.17%** | 16.25% | 17.84% | 1.78× | 9–39% | 11.33–26.83% |
| Logistic B | 21.00% | 17.00% | 15.58% | 17.32% | 1.73× | 10–38% | 11.50–25.67% |

| Batch start row | Subscribers in batch | Random P@100 | A P@100 | B P@100 |
|---:|---:|---:|---:|---:|
| 28,832 | 92 | 7% | 22% | 11% |
| 29,832 | 278 | 30% | 39% | 38% |
| 30,832 | 63 | 7% | 10% | 10% |
| 31,832 | 56 | 3% | 9% | 14% |
| 32,832 | 70 | 8% | 12% | 13% |
| 33,832 | 85 | 6% | 17% | 16% |
| Tail · 34,832 | 14 of 178 | 12% | 6% | 7% |

Analytical random expectation was **10.73%** across the six complete groups. The 1,000 seeded permutations averaged **10.74%** with a central 95% simulation range of 8.50–13.17%. Paired differences against batchwise random expectation were **+7.43 percentage points** for A (95% interval +4.67 to +10.43) and **+6.27 points** for B (+3.92 to +8.50). Intervals for these differences and the primary table use 10,000 bootstrap draws of the same group indices. The six groups are ordered and may be dependent. These intervals describe the observed validation batches.

| Validation grouping | Complete groups | Random P@100 | A P@100 | B P@100 |
|---|---:|---:|---:|---:|
| 500 rows | 12 | 10.50% | 16.17% | 15.17% |
| 2,000 rows | 3 | 11.67% | 23.67% | 19.00% |
| Entire validation partition | 1 | 14.00% | 35.00% | 35.00% |

The 500- and 2,000-row settings each leave the same 178-row tail. Precision@200 is unavailable in that tail. The whole-partition row includes it. Capacity differs across group sizes, so compare candidates within each row.

## Backtests and probability quality

The four expanding folds are inside the training partition. Each validation slice here has 3,707 later rows with three complete primary batches. Their tails are reported in the machine-readable results.

| Training fold | Random P@100 | Logistic A P@100 | Logistic B P@100 |
|---|---:|---:|---:|
| 1 | 5.00% | 4.00% | 6.00% |
| 2 | 9.33% | 7.67% | 7.67% |
| 3 | 5.00% | 6.33% | 6.67% |
| 4 | 4.33% | 3.00% | 3.67% |

Logistic A beat seeded Random in one of the four earlier folds. Logistic B beat it in two. Both were ahead on the later validation set. Carry this time variation into model comparison.

| Baseline | Average precision | ROC-AUC | F1 at 0.5 | Brier | Log loss |
|---|---:|---:|---:|---:|---:|
| Seeded Random + constant probability | 0.109 | 0.501 | 0.000 | 0.0986 | 0.3673 |
| Logistic A | 0.153 | 0.556 | 0.061 | 0.1012 | 0.3891 |
| Logistic B | 0.171 | 0.617 | 0.000 | 0.1064 | 1.2172 |

Average precision is the PR-AUC convention used here. The probability table uses all 6,178 validation rows. Both logistic variants had worse probability loss than the training-prevalence constant. In B, every predicted probability landed in the lowest calibration bin, with a mean of 0.0175% against a 10.65% observed rate. B still orders leads using raw scores. This makes the difference between ranking and estimating probabilities visible. Treat D02 and D03 as working design choices for development. P3 validates alternative models and calibration mappings before any final selection.

In Logistic A's reliability chart, the lowest bin contains 6,082 rows. The point at 100% observed subscription represents one row. Empty bins and every bin's count, mean prediction and observed rate are recorded in the metrics JSON.

## Reproduce

From the repository root, run the baselines with prepared development CSVs and a fresh output directory. The first command below also creates the result path used by the notebook on a fresh machine. On a machine where that directory already has results, use a new directory and update the notebook's `results_path` to inspect the replay.

~~~powershell
uv run --project ml --locked python ml/scripts/run_experiments.py --output-dir artifacts/experiments/p2-baselines
uv run --project ml --locked --group notebook python -m jupyterlab ml/notebooks/p2_baselines.ipynb
~~~

The run ledger records the fifteen fit or evaluation attempts, fold bounds, parameters, source and code fingerprints, lockfile hash, timing and process peak memory. The initial run completed all fifteen on Windows with Python 3.12.10 in approximately 4.8 seconds and a process peak of 300 MiB. That is an offline measurement.

The independent replay had byte-identical metrics JSON with SHA-256 `5e20aeb712d6f57c1b389558af5f36ba88ed98365ffa285cca9395fd366f909d`. Runtime metadata differs between runs. Eleven ML tests and twelve shared-package tests passed. Remaining M02 model families and M03 calibration comparisons are scheduled for P3. The final test remains sealed.
