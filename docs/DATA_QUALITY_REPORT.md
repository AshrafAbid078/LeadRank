# P1 data quality report

P1.1–P1.3 · ML-01–05 · Source verified, development profiled and D01 frozen. All outcome statistics in this report use the 35,009 development rows. The final test suffix was partitioned as opaque bytes before opening the development CSVs for analysis.

## Source and split

Moro, S., Rita, P., & Cortez, P. (2014). *Bank Marketing*. UCI Machine Learning Repository, DOI 10.24432/C5K306, CC BY 4.0. UCI describes the additional full file as date-ordered Portuguese bank campaign data from May 2008 to November 2010. The dataset provides row order and coarse calendar fields. Exact contact dates and stable customer IDs are absent. The code verified the archive and exact schema against the names file inside the additional archive. [UCI source](https://archive.ics.uci.edu/dataset/222/bank+marketing)

| Source check | Result |
|---|---|
| Download | UCI dataset 222 ZIP, 1,023,843 bytes |
| Nested member | `bank-additional.zip` → `bank-additional/bank-additional-full.csv`, 5,834,924 bytes |
| Schema | Semicolon-separated ASCII, exact ordered header of 20 inputs and `y`; 41,188 original data records |
| Order | Original sequence retained. `row_ordinal` is 1-based and used only for provenance and evaluation |
| Integrity | SHA-256 of archive, uncompressed source and each partition recorded in [the frozen manifest](../ml/configs/split-manifest.json) |
| Storage | Raw archive and sealed final test outside the workspace. Only the three development CSVs and an audit copy of the manifest are in ignored `data/processed/` |

| Partition | Inclusive original rows | Rows | Subscriptions | Rate |
|---|---:|---:|---:|---:|
| Training | 1–24,712 | 24,712 | 1,188 | 4.81% |
| Calibration | 24,713–28,831 | 4,119 | 418 | 10.15% |
| Validation | 28,832–35,009 | 6,178 | 658 | 10.65% |
| Final test | 35,010–41,188 | 6,179 | Excluded from P1 | Excluded from P1 |
| Development total | 1–35,009 | 35,009 | 2,264 | 6.47% |

**Decision.** Retain 60/10/15/15 with cumulative floor boundaries. Every development partition and expanding fold supports both labels. Calibration has 418 positives and validation has six complete 1,000-row primary batches plus 178 records. The later development partitions have roughly twice the training prevalence. Keeping the ordered split preserves that shift for evaluation and calibration review. No rows were shuffled, deleted, oversampled or recoded in P1.

## Changes across row order

Each numbered block below has 1,000 successive development records. These diagnostic blocks begin at source row 1 and may cross a partition boundary. P2 evaluation batches start inside their own partitions.

| Blocks | Subscription rates in order |
|---|---|
| 1–5 | 1.9%, 2.3%, 2.9%, 4.0%, 3.4% |
| 6–10 | 3.4%, 2.7%, 4.4%, 4.6%, 3.8% |
| 11–15 | 4.1%, 4.5%, 5.1%, 6.3%, 6.9% |
| 16–20 | 7.9%, 5.4%, 5.9%, 4.4%, 7.5% |
| 21–25 | 7.6%, 4.4%, 4.4%, 3.0%, 9.3% |
| 26–30 | 4.3%, 5.7%, 16.9%, 14.9%, 9.7% |
| 31–35 | 27.2%, 6.3%, 5.0%, 7.5%, 8.7% |
| Tail · rows 35,001–35,009 | 1 positive in 9 rows. Excluded from the complete-block range |

The complete blocks range from 1.9% to 27.2%. The four expanding evaluation slices within training contain 3,707 rows each and 177, 255, 233 and 196 positives. The earliest training prefix has 327 positives in 9,884 rows. Macro values change across the same periods. Median `euribor3m` falls from 4.960 in training to 4.076 in calibration and 1.327 in validation. Calibration and ranking should be assessed on the designated disjoint partitions, with variation reported by batch.

## Missingness and source conventions

The development CSVs contain zero blank cells, zero out-of-domain values under the audited schema and zero malformed labels. UCI encodes some missing categorical information as the literal `unknown`. The counts exclude `pdays`' numeric sentinel.

| Field | Training unknown | Calibration unknown | Validation unknown | Development unknown |
|---|---:|---:|---:|---:|
| `default` | 6,845 | 457 | 1,066 | 8,368 |
| `education` | 1,075 | 108 | 176 | 1,359 |
| `housing` | 617 | 77 | 138 | 832 |
| `loan` | 617 | 77 | 138 | 832 |
| `job` | 247 | 2 | 19 | 268 |
| `marital` | 40 | 9 | 19 | 68 |

- **Days since previous contact.** 34,798 rows use `pdays = 999`. The 211 measured intervals range from 0 to 12 days with median 6. Of the sentinel rows, 2,751 still have a positive `previous` count. Apply ML-02 to `pdays` and preserve `previous` and `poutcome` independently. Do not infer that every prior-history field is empty when the sentinel is present. A genuine elapsed value of 0 is retained.
- **Categories absent in training.** 2,750 development rows contain a valid `month` value that was not seen in the full training slice. Other categorical inputs have zero such rows at this boundary. Expanding prefixes may expose additional unseen values. Fit any learned category vocabulary inside each prefix.
- **Age.** Development values range from 18 to 95 years, with median 38. Keep the distribution for the planned age ablation.

## Repeated patterns

An excess row is one record beyond the first instance of a tuple. Pair counts below are distinct tuples observed on both sides of the boundary.

| Tuple definition | Excess rows in development | Training ∩ calibration | Training ∩ validation | Calibration ∩ validation |
|---|---:|---:|---:|---:|
| Full source row, including the target | 10 | 0 | 0 | 0 |
| Set A inputs | 21,719 | 1,391 | 1,645 | 844 |
| Set B inputs | 4,303 | 2 | 0 | 2 |

Rows with identical inputs can describe different customers. The source also says repeat contacts were common. Without customer linkage, matching feature vectors cannot establish whether a person appears across partitions. Preserve the source order and counts. Document the limitation when publishing model results.

## Pre-call feature availability

| Inputs | P1 disposition |
|---|---|
| Customer fields in A | Collect a snapshot available before ranking. Preserve explicit unknown categories. Review age and marital ablations in P3. |
| Previous campaign fields in A | Use only history recorded before the current campaign. Keep the `pdays` sentinel separate from the other history fields. |
| Contact, month and weekday in B | UCI gives the recorded last-contact context. Use B for research until planned values are demonstrably available with the same semantics. |
| Five economic fields in B | Require an as-of release available before ranking and verify market relevance before operational use. |
| Duration and campaign contacts | Excluded by ML-01. Recorded duration comes after the call and the contact count includes the last contact. Four zero-duration development records all have `y=no`. |
| Target, row ordinal, identity and restriction flag | Excluded from feature inputs. Ordinal tracks chronology. Identity and eligibility have separate application uses. |

The [baseline experiments](EXPERIMENT_REPORT.md) document training-only preprocessing. The [model card](MODEL_CARD.md) records parity checks for the serving bundle. The separate [final evaluation](MODEL_EVALUATION.md) reports held-out metrics.

## Reproduce the development audit

Run from the repository root after syncing the locked ML environment.

~~~powershell
uv run --project ml --locked python ml/scripts/prepare_data.py audit
uv run --directory ml --locked python -m pytest
~~~

The audit checks the local manifest against the frozen copy, verifies the development files by hash, checks contiguous ordinals and writes aggregate statistics to ignored `artifacts/reports/p1-quality.json`. Reproducing this audit uses only the development files. For source preparation on a fresh machine, download the pinned [UCI archive](https://archive.ics.uci.edu/static/public/222/bank+marketing.zip) outside the workspace and pass its path and a separate outside-workspace directory to `prepare_data.py prepare --archive ... --holdout-dir ...`.

## Explore in Jupyter

Open the [P1 data audit notebook](../ml/notebooks/p1_data_audit.ipynb) to review the saved charts and tables. To run the cells interactively, start JupyterLab from the repository root. The optional `notebook` dependency group belongs to the ML project.

~~~powershell
uv run --project ml --locked --group notebook python -m jupyterlab ml/notebooks/p1_data_audit.ipynb
~~~
