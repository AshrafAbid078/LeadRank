# LeadRank model card · leadrank-v1

## Intended use and data

Prioritize anonymous bank marketing leads under a human manager's call capacity and budget. Scores estimate historical term-deposit subscription propensity. Financial figures are scenario estimates. Phone integration, lending eligibility and causal impact decisions are outside the model's intended use.

Training and evaluation use Moro, Rita and Cortez (2014), Bank Marketing, UCI DOI 10.24432/C5K306, CC BY 4.0. The source covers Portuguese bank campaigns from 2008–2010. Retain attribution when distributing derived summaries. [UCI dataset](https://archive.ics.uci.edu/dataset/222/bank+marketing)

## Model and inputs

Logistic Regression C=1, lbfgs, with training-only median imputation, scaling and one-hot category vocabularies. Sigmoid calibration was fitted on the separate 4,119-row calibration partition. The original 24,712-row training partition supplies all base estimator fits. Validation contains 6,178 rows. The final test contains 6,179 rows.

Inputs are job, education, default, housing, loan, pdays, previous, poutcome. Raw output is a log-odds score used for ordering. Sigmoid-mapped probability is summed once per unique customer for scenario estimates. Source fields duration and campaign, the target, identity and row order are excluded. Age and marital status were removed in the selected ablation. Valid categories unseen during training use the frozen encoder fallback.

## Evidence and limitations

Final mean Precision@100 was 53.50% versus 38.08% random expectation and 52.67% for P2, with six primary batches. Final ROC-AUC was 0.5496. The mean probability was 13.31% against a 38.45% observed subscription rate. Calling priority has measured lift in this sample while probability forecasts substantially underpredict. [Final evaluation](MODEL_EVALUATION.md)

Removing age and marital status does not establish fairness. The P3 60+ group remained disproportionately selected. Feature combinations can retain proxies, and original customers cannot be linked reliably across partitions. The historical data and temporal drift limit generalization. Performance for Bangladesh or a present-day bank requires local validation and governance review. [Group review](MODEL_IMPROVEMENT_REPORT.md)

## Explanations and operation

Exact interventional linear SHAP uses additive feature functions and an empirical background of 256 training rows at seed 1729. Encoded category and sentinel contributions are grouped back to their original field. Global mean absolute contributions use the first 512 validation rows. Base plus contributions reconstructs raw log odds within 1e-10. Correlation and the background choice affect interpretation. Explanations describe the model output and do not break down the calibrated percentage.

The portable JSON artifact is 3,117 bytes, verified by SHA-256 and version before loading. It uses Python and the shared package, with no executable serialization. A historical version mismatch returns unavailable. A new model requires an explicit version and independent evaluation. Reports and references accompany the artifact.

## Local resource rehearsal

With the FastAPI app loaded, the warm 10,000-row CSV parse, score, rank and JSON serialization runs took 0.289, 0.270, 0.259 seconds. The 50,000-row path overlapped with an individual explanation. Process peak was 113.0 MiB on the Windows development machine. This benchmark excludes database writes and network transfer. See the [release measurements](RELEASE_NOTES.md#observed-local-evidence) for the complete local request path. Hosted performance remains unverified.

Artifact SHA-256 2e14ec39b5b77a93b915c81747d84344f3d7bcde9496e2d1ddc7724478d150da. Rehearsal checked all 35,009 development rows for numerical parity, exact ordering and 512 explanation reconstructions. A rollback requires retaining a prior reviewed artifact and its matching version.
