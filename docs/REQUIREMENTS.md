# LeadRank requirements

**Approved baseline v0.2** · This document defines product scope. See [project status](PROJECT_PLAN.md) for implementation evidence and [release gates](RELEASE_NOTES.md#outstanding-gates) for outstanding checks.

## 1. Goal and principles
A bank marketing team has more leads than it can call. LeadRank ranks leads by subscription propensity and turns the ranking into a daily call plan within budget and capacity.

- Prioritize measurable model quality and a usable end-to-end campaign workflow.
- A real pilot requires local data validation and compliance review.
- **Propensity is not causal impact.** The score estimates how likely a lead was to subscribe in historical campaigns. It does not show that the call causes the subscription. Every financial figure is labelled "scenario estimate".

## 2. Users and access
| Role | Can do |
|---|---|
| Registered user (manager or analyst) | Everything, on their own data only |
| Demo visitor | View sample data and run unsaved simulations |

## 3. Campaign and data
- FR-01 Campaign settings: name, total budget, cost per call, daily capacity, start date, duration (calendar days), time zone (default Asia/Dhaka), value per subscription, failed calls chargeable (default yes), retry interval (default 2 days), maximum total attempts (default 3).
- FR-02 One customer CSV per campaign; sample CSV download.
- FR-03 Validate format, columns, types, categories, missing values and duplicate IDs; report errors by row and column.
- FR-04 Required: `customer_id` and model input features. Optional: `do_not_contact`.
- FR-05 Anonymous IDs only. No names, phone numbers or addresses. Columns outside the schema are discarded, with a warning.
- FR-06 Limits: 10 MB and 50,000 rows.
- FR-07 Duplicate a campaign: copies settings only, never leads or outcomes.

UCI has no `customer_id`; the sample-data script generates it.

## 4. Scoring and daily planning
- FR-08 Score eligible leads with one versioned model; rank by model score, then `customer_id`.
- FR-09 Exclude invalid, duplicate and do-not-contact leads, with the reason shown.
- FR-10 Daily lists are generated when the user asks (no scheduler): due retries first, then the highest-ranked uncontacted leads.
- FR-11 A list never exceeds daily capacity or the calls the remaining budget can pay for. At most one list per campaign per day, and a lead appears once in it.
- FR-12 Export the daily list or full ranking as CSV.

## 5. Budget and outcomes
| Figure | Meaning |
|---|---|
| Total | Campaign budget |
| Reserved | Cost held for listed calls with no outcome yet |
| Spent | Cost of recorded chargeable attempts |
| Remaining | Total − reserved − spent |

| Outcome | Charged | Training label | Retry |
|---|---|---|---|
| Subscribed | Yes | Positive | No |
| Not subscribed | Yes | Negative | No |
| No response | Yes | None | Yes |
| Call failed | Per campaign setting (default yes) | None | Yes |
| Not contacted | No, reservation released | None | Returns to queue, no attempt used |

- FR-13 Listing a call reserves its cost. Recording an outcome moves it to spent or releases it.
- FR-14 Each attempt has a unique ID. Recording the same outcome again changes nothing and charges nothing. Database constraints and transactions enforce this, including under simultaneous requests.
- FR-15 A correction to an outcome adjusts the charge by the difference only and is audit logged.
- FR-16 Record outcomes individually or by CSV. A bulk file reports each accepted, unchanged and rejected row.

## 6. Campaign lifecycle
| State | Meaning | Next states |
|---|---|---|
| Draft | Settings and upload | Validated, Archived |
| Validated | Data passed checks | Scored, Draft |
| Scored | Ranking ready | Active, Draft |
| Active | Daily lists allowed | Paused, Completed |
| Paused | No new lists | Active, Completed |
| Completed | Closed for calling | Archived |
| Archived | Read-only, hidden by default | none |

Rules:
- Returning to Draft discards the ranking. It is not possible once Active.
- **Pause:** no new lists. Outcomes for listed calls can still be recorded. Reservations stay.
- **Resume:** retries that fell due are eligible at once. The end date does not move.
- **Retry eligibility:** outcome is No response or Call failed, the interval has passed, attempts are below the maximum, the lead is not do-not-contact and the campaign is Active.
- **Completion reasons:** end date reached, budget exhausted, no eligible leads left, or closed by the user.
- **Budget exhausted:** Remaining is below one call and nothing is reserved. If money is only reserved, the campaign stays Active because a release could free it.
- **After completion:** outcomes for already listed calls can be recorded or released. No new lists.
- The end date is checked whenever the campaign is opened or changed, so no scheduled job is needed.

## 7. Estimates and financials
- FR-17 Expected subscriptions = sum of calibrated probabilities over **unique customers**. Retries never add probability.
- FR-18 Before launch, show the estimate for the top `min(eligible, affordable calls, daily capacity × days)` leads and label it an upper bound on reach, because retries use up calls.
- FR-19 During a campaign, show separately: observed subscriptions, and expected subscriptions for unique customers still pending.
- FR-20 Show calling cost, gross value, net value and unused budget as scenario estimates.
- FR-21 Simulator: vary capacity, budget, cost, days and value; compare, save and reload scenarios.

## 8. ML requirements

### 8.1 Data and features
- ML-01 Exclude `duration` and `campaign`.
- ML-02 Treat `pdays = 999` as never contacted.
- ML-03 Feature set A: customer and history. Set B: A plus contact, calendar and economic fields.
- ML-04 Feature ablation by group, including removal of `age` and `marital` for the fairness review.
- ML-05 Data quality report: missing and unknown values, duplicates, class balance, drift over row order, leakage checks.

### 8.2 Splits (by row order, no shuffling)
The data has row order but no exact dates.

| Partition | Share | Use |
|---|---|---|
| Training | 60% | Fitting and expanding-window tuning |
| Calibration | 10% | Fitting sigmoid and isotonic |
| Validation | 15% | Choosing model and calibration method |
| Test | 15% | One final evaluation |

The shares are provisional until the subscription rate over row order has been checked. Any change is made and recorded before modelling, without looking at test results.

### 8.3 Experiments
- ML-06 Models: random baseline, Logistic Regression, Random Forest, XGBoost, CatBoost.
- ML-07 Chronological backtesting with expanding windows inside the training partition.
- ML-08 Bounded tuning (proposed: at most 50 trials per model), fixed seeds, pinned library versions.
- ML-09 Record every run: data hash, code version, features, parameters, seed, metrics, model version.
- ML-10 Compare uncalibrated, sigmoid and isotonic probabilities. Never tune or choose on the test set.
- ML-11 Rank by the uncalibrated score and display the calibrated probability, so that isotonic ties do not disturb Top-K.

### 8.4 Evaluation
- ML-12 Batches are consecutive, non-overlapping groups of rows in order.
- ML-13 Primary: batches of 1,000 leads, Top 100. Primary selection metric: mean validation Precision@100.
- ML-14 Robustness: batches of 500 and 2,000, plus the whole partition.
- ML-15 Report Precision@50/100/200, Recall@100, Lift@100, PR-AUC, ROC-AUC, F1, Brier score, log loss and calibration curves.
- ML-16 A 15% partition is about 6,180 rows, so only about 6 primary batches. Report mean, range and bootstrap intervals.
- ML-17 The final model is evaluated once on the untouched test set against random selection and reported honestly. Beating random is a performance objective, not an acceptance condition.

### 8.5 Explanations and reporting
- ML-18 Global SHAP is computed offline; individual SHAP on demand. Labelled as what influenced the model score, not as causes and not as a breakdown of the calibrated percentage.
- ML-19 Deliver a model card, data quality report and experiment comparison, viewable in the app.

## 9. Monitoring
Computed when a campaign is scored or a report is opened.

| Signal | Compared with |
|---|---|
| Feature drift | Training distribution |
| Prediction drift | Validation score distribution |
| Missing and unknown-category rates | Training rates |
| Outcome coverage | Listed leads with a final label |
| Observed conversion | Subscribed ÷ (Subscribed + Not subscribed), shown with coverage |

No response and failed calls are not negatives. No automatic retraining.

## 10. Product pages and audit
- Dashboard, campaigns, create campaign, lead ranking, customer detail, simulator, model analytics, reports (CSV and PDF).
- Authentication pages: sign up, sign in, forgot and reset password.
- Light and dark mode, responsive, loading, empty and error states.

## 11. Security
- SEC-01 Passwords hashed with Argon2id.
- SEC-02 Password reset by single-use, expiring token; the same response whether or not the email exists; existing sessions revoked.
- SEC-03 Server-side revocable sessions in `HttpOnly`, `Secure`, `SameSite` cookies, with expiry and CSRF protection. The frontend proxies API calls so the cookie is first-party.
- SEC-04 Every query is scoped to the signed-in user. Automated tests prove one user cannot read or change another's data.
- SEC-05 Rate limits on sign-in, reset, upload and scoring, held in the single API instance.
- SEC-06 Uploads: size and type checks, safe parsing, no use of client file names as paths, raw file discarded after parsing.
- SEC-07 CSV exports neutralise cells that a spreadsheet would run as formulas.
- SEC-08 Demo restrictions enforced by the backend, not only hidden in the UI.

## 12. Data retention and audit
| Data | Kept |
|---|---|
| Raw uploaded file | Not stored after parsing |
| Leads, predictions, outcomes | Until deleted, or 90 days after completion |
| Simulations | Until deleted by the user |
| Audit log | 180 days |
| Account | Until the user deletes it, with all their campaigns |

- Deletion is permanent in the live database. Copies in the host's database history expire on the host's schedule.
- Expired data is purged when the API is in use, without a scheduler.
- Audit log records who, action, object ID and time for sign-in, upload, scoring, state changes, outcome corrections, exports and deletions. It holds no lead attributes, customer IDs, passwords or tokens, and users cannot edit it.

## 13. Deployment

These are target environments. See [deployment verification](SYSTEM_ARCHITECTURE.md#deployment) for the release procedure.

- Next.js on Vercel, FastAPI on Render, PostgreSQL on Neon.
- Training is offline; the API loads one saved model.
- No Docker, Redis, Celery, Kubernetes or automatic retraining.
- Reset email goes through an HTTPS email API, not SMTP.
- Target: score 10,000 rows within 60 seconds (to be measured). A slow first request after idle time is acceptable, with a loading message.
- Tests: Pytest (ML, API, budget, concurrency, isolation) and Playwright (main flow), run in GitHub Actions.

## 14. Out of scope
Phone system integration, A/B testing, uplift modelling, multiple organisations, and any accuracy claim for Bangladeshi customers. MLflow is optional and local.

## 15. Acceptance criteria
1. A new user can sign up, upload the sample CSV and download a ranked daily list.
2. No list or charge breaks daily capacity or budget, including repeated and simultaneous requests.
3. Isolation and demo restriction tests pass.
4. Experiments can be reproduced from the recorded settings.
5. The final test result against random is published, whatever it shows.
6. The app is deployed, tested and documented.

## 16. Open items
- **A4** Data kept 90 days after completion; audit log 180 days.
- **A5** Pausing does not extend the end date.
- **A6** Until a domain is verified, restrict real reset delivery to the project owner’s address. Provider delivery remains unverified.
