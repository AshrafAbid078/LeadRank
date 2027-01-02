# P3 model improvement report

P3.1–P3.3 · Development evidence and frozen candidate · [P2 baselines](EXPERIMENT_REPORT.md) · [Jupyter notebook](../ml/notebooks/p3_model_improvement.ipynb)

## Development result

Selected Logistic Regression with the eight fields in Set A minus `age` and `marital`, followed by sigmoid probability calibration. The candidate uses the prior-campaign inputs and avoids the contact, calendar, and macroeconomic inputs. It ranked highest by mean validation Precision@100 among the eligible candidates.

| Validation measure | P2 Logistic A | Frozen P3 candidate | Change |
|---|---:|---:|---:|
| Mean Precision@100, 1,000-row batches | 18.17% | 18.33% | +0.17 percentage points |
| Subscribers among 600 selected leads | 109 | 110 | +1 |
| Whole-partition Log loss | 0.3891 | 0.3413 | 12.3% lower |
| Whole-partition Brier score | 0.1012 | 0.0960 | 5.2% lower |
| Whole-partition ROC-AUC | 0.5560 | 0.5658 | +0.0098 |
| Whole-partition average precision | 0.1526 | 0.1518 | −0.0008 |

The ranking gain over P2 is small and varies by batch. The paired descriptive 95% bootstrap interval for the Precision@100 difference is −1.67 to +2.67 percentage points. P3 trails P2 at the 500-row and 2,000-row sensitivity settings, at 14.50% vs 16.17% and 22.67% vs 23.67% respectively. On the whole partition, P3's Precision@100 is 36% vs 35% for P2. The clearest development gain is probability quality. Selection used no final outcomes.

| Complete validation batch | Random expectation | P2 Logistic A | Frozen P3 candidate |
|---:|---:|---:|---:|
| 1 | 9.2% | 22% | 19% |
| 2 | 27.8% | 39% | 38% |
| 3 | 6.3% | 10% | 16% |
| 4 | 5.6% | 9% | 9% |
| 5 | 7.0% | 12% | 12% |
| 6 | 8.5% | 17% | 16% |
| Mean | 10.73% | 18.17% | 18.33% |

The frozen candidate exceeded the batchwise random expectation by 7.60 points, with a paired descriptive 95% interval of +5.48 to +9.53. Each interval resamples the same six ordered group indices across scores. Adjacent groups may be dependent.

## Search and availability

Three parameter settings per family were compared on Sets A and B using the four expanding folds. Each family then had four matched feature ablations. This produced 40 configurations, 160 training-only fold fits and 24 shortlisted candidates evaluated on validation. All completed. The budget remained below 50 configurations per family even counting the two earlier P2 Logistic configurations. The search used seed 1729 and two numerical worker threads.

| Family | Set A | A minus history | A minus age and marital | Set B | B minus economic | B minus contact/calendar |
|---|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 18.17% | 12.50% | **18.33%** | 17.00% | 18.83% | 16.67% |
| Random Forest | 16.00% | 14.83% | 14.33% | 10.83% | 12.50% | 13.17% |
| XGBoost | 14.67% | 14.83% | 11.50% | 10.33% | 13.17% | 11.50% |
| CatBoost | 17.33% | 15.33% | 15.17% | 15.33% | 18.83% | 17.67% |

Values are validation Precision@100. The B variants stay research-only under D02 because their remaining recorded contact or macroeconomic context lacks verified pre-call availability. CatBoost A had lower probability loss after mapping, at 0.3332, with a lower primary ranking result of 17.33%. The selection followed the predeclared ranking criterion.

## Probability mapping

Base models and transforms were fitted on 24,712 training rows. Mappings were fitted on 4,119 separate calibration rows and compared on 6,178 validation rows. Ranking used the unchanged raw score throughout.

| Mapping for the frozen candidate | Validation log loss | Validation Brier |
|---|---:|---:|
| Identity | 0.3903 | 0.10127 |
| Sigmoid | **0.3413** | 0.09601 |
| Isotonic | 0.4951 | **0.09537** |

Sigmoid had the lowest validation log loss, the declared first criterion. Isotonic obtained a slightly lower Brier score. The Jupyter chart shows the size of each reliability bin, including where sparse bins limit interpretation. The full aggregate values and empty bins are in the run results.

## Group sensitivity

The matched comparison uses the same logistic parameters, six full validation batches and 100 slots per batch. The overall selection rate is 10%. Age and marital status are used here as evaluation fields. They are absent from the frozen model's inputs.

| Group | Full Set A selection share | Without age and marital | Change |
|---|---:|---:|---:|
| Under 30 | 28.70% | 16.41% | −12.29 pp |
| 30–44 | 6.10% | 7.42% | +1.32 pp |
| 45–59 | 5.16% | 10.16% | +5.00 pp |
| 60+ | 27.00% | 40.00% | +13.00 pp |
| Married | 6.57% | 9.51% | +2.94 pp |
| Single | 17.31% | 10.97% | −6.34 pp |
| Divorced | 3.74% | 9.86% | +6.12 pp |
| Marital status unknown | Insufficient support | Insufficient support | — |

The 60+ group accounts for about 1.7% of these rows and is the largest remaining selection gap. Its selection rate rose despite removal of age and marital status. Other inputs can reflect age-correlated patterns and the population differs by group. Logged group summaries include selection gaps, supported batch ranges, supported precision and recall, Brier and reliability. Group Brier and reliability in the matched review use identity probabilities for both models.

## Frozen candidate and reproduction

Version `leadrank-p3-v1` was serialized and reloaded using the local artifact produced by the training process. The refitted and reloaded candidate reproduced the validation ranking and probability metrics exactly. The [serving rehearsal](MODEL_CARD.md#local-resource-rehearsal) checked parity before the single [final evaluation](MODEL_EVALUATION.md).

- Candidate fingerprint SHA-256 `9251d491dc2b9cf8266525a906b3d5b0b97e7d9cd157d61752c925d67c6ac30c`
- Local run directory `artifacts/experiments/p3-models/` contains `candidate.pkl`, `freeze.json`, `metrics.json`, and `run.json`. Aggregates, versions and hashes are sufficient to inspect the run. Keep the serialized candidate in trusted local storage.
- Local run time about 4 minutes 42 seconds and peak working set about 348 MiB. This measures offline search, including tree models. Serving measurements appear in the model card.
- Python 3.12.10, scikit-learn 1.8.0, XGBoost 3.0.5 and CatBoost 1.2.10. Windows blocked the newer XGBoost wheel's native DLL. The pinned official build passed fitting. The notebook and model training dependencies are separate optional ML groups.

Run from the repository root after P1 and P2. Use a fresh output directory to replay on a machine that already has P3 results.

~~~powershell
uv run --project ml --locked --group modeling python ml/scripts/run_model_search.py
uv run --project ml --locked --group notebook python -m jupyterlab ml/notebooks/p3_model_improvement.ipynb
~~~
