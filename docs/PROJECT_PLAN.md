# LeadRank: Project Plan (v1.0, draft)

Based on [REQUIREMENTS.md](REQUIREMENTS.md) v0.2. No deadline: a phase ends when its exit gate passes, not on a date. Size is relative effort (S, M, L).

## 1. Who does what
| Participant | Current role |
|---|---|
| Codex | Plan, implement and verify the current task |
| Project owner | Review results, resolve product decisions and control commits |

Use the task sequence below to agree on scope. Codex implements the task and reports observed results for owner review.

## 2. Design documents (before code)
| Step | Documents | Settles |
|---|---|---|
| D1 | [ML design](ML_DESIGN.md), [data contract](DATA_CONTRACT.md) | Data, features, splits, experiments, calibration, evaluation and artifacts |
| D2 | [System architecture](SYSTEM_ARCHITECTURE.md), [business rules](BUSINESS_RULES.md) | Components, storage, API, security, money and deployment |
| D3 | [Application flow](APPLICATION_FLOW.md) | User journeys, campaign states and recovery |
| D4 | [Design](DESIGN.md) | Pages, components, colours and interaction states |
| D5 | [Agent brief](../AGENTS.md), [tests](TEST_PLAN.md), [decisions](DECISIONS.md), [index](../README.md) | Task instructions, unresolved choices and verification |


## 3. Build phases
| # | Phase | Size | Deliverables | Exit gate |
|---|---|---|---|---|
| P0 | Local setup and working connection | S | Git, CI checks, Next.js, FastAPI and local PostgreSQL | Browser checks database readiness through the local proxy, including failure and recovery |
| P1 | Data understanding | M | Quality report, EDA, leakage check, subscription rate over row order | Split shares confirmed and recorded |
| P2 | Features and baselines | M | Pipeline, feature sets A and B, random and logistic baselines, batch evaluator | Evaluator tested; runs repeat with the same results |
| P3 | Models and calibration | L | Backtesting, tuning, ablation, calibration comparison, experiment log | Model and calibrator frozen using validation only |
| P4 | Final test and packaging | M | One test run, SHAP, model card, versioned artifact | Artifact loads and scores within Render's memory limit |
| P5 | Accounts and security | M | Sign up, sign in, reset, sessions, demo account | Isolation and demo restriction tests pass |
| P6 | Campaigns and scoring | L | Settings, upload, validation, scoring, ranking, export | Sample CSV goes from upload to ranked download |
| P7 | Daily plan, budget, outcomes | L | Lifecycle, daily lists, reservations, retries, bulk outcomes | Concurrency and duplicate charge tests pass |
| P8 | Explanation and simulator | M | Lead detail, SHAP on demand, saved scenarios | Estimates match hand-worked examples |
| P9 | Analytics and reports | M | Dashboard, model page, monitoring, PDF and CSV | Every number traces to a query or artifact |
| P10 | Release | M | End-to-end tests, limits and speed check, retention, documentation | Acceptance criteria in requirements section 15 pass |

## 4. Order and dependencies
- P0 → P1 → P2 → P3 → P4 is the ML track and comes first.
- P5 needs only P0, so it can run during P3 if you want a change of work.
- P6 needs P4 and P5. P7 needs P6. P8 needs P6. P9 needs P7. P10 comes last.

## 5. Milestones
| Milestone | After | What you can show |
|---|---|---|
| M1 Honest model | P4 | Experiments, model card, final test result |
| M2 First usable product | P6 | Upload to ranked list, live |
| M3 Full workflow | P8 | Daily calling, budget, explanations, simulator |
| M4 Release | P10 | Complete portfolio project |

## 6. Risks
| Risk | Sign | Response |
|---|---|---|
| Subscription rate shifts over row order | Good validation, poor calibration on test | Check in P1; report the shift; keep the test set untouched |
| Model barely beats logistic regression or random | Overlapping intervals | Report it; prefer the simpler model |
| Leakage | Unusually high scores | Feature availability check in P1; tests that ban excluded columns |
| 512 MB memory on the free backend | Restarts in P0 or P4 | Load one model; load SHAP only when needed; choose a smaller model |
| Budget errors | Totals disagree with attempts | Database constraints and tests before the outcome screens |
| Scope growth | New features mid-phase | Add to a later list, not the current phase |
| Implementation drifts from the design | Unplanned libraries or files | Scope each change to a task and review it before committing |

## 7. Definition of done for every task
Code runs, relevant tests pass, credentials stay out of version control and documents reflect behaviour. The owner reviews the result and controls commits.

## Task sequence

P0.1 covers the local repository, dependency locks, application shells and CI definition. P0.2 adds the local database and health path. P0 closes with P0.3 local verification. Hosted upload and download verification remains open under D09 before the hosted release. Final label access is reserved for P4.2. The [test plan](TEST_PLAN.md) defines the evidence for each phase.

**P0.1 complete locally.** Python 3.12 and Node.js 24 environments resolved from their lockfiles. Pytest passed in backend, ML and shared. FastAPI served its OpenAPI document over HTTP. The Next.js production build and Chromium smoke test passed. The workflow passed actionlint. Hosted GitHub Actions evidence is pending the first push.

**P0.2 and P0.3 complete locally.** The browser reached FastAPI and PostgreSQL 17.12 through the Next.js proxy. Stopping PostgreSQL left liveness at 200 and changed readiness to 503. Restarting PostgreSQL restored readiness to 200. Four backend tests, two Chromium tests, the frontend production build and actionlint passed. The deployed portion of O01 remains in P10.2.

**P1.1–P1.3 complete locally.** Verified the UCI additional full member, staged the untouched final suffix outside the workspace before analysis, audited 35,009 development rows and retained the ordered 60/10/15/15 split. The source and split portions of M01 passed, along with five ML-environment and data-audit tests. See the [data quality report](DATA_QUALITY_REPORT.md) for class drift, unknown categories, repeated patterns and feature availability. P2 implements and tests the feature pipeline.

**P2.1–P2.3 complete locally.** Implemented A/B feature pipelines, ordered Top-K evaluation, Random and Logistic Regression baselines and a byte-identical replay. Eleven ML tests and twelve shared-package tests passed. Logistic A reached 18.17% validation Precision@100 against a 10.73% random expectation. Its backtest and probability results vary by period and metric. [Experiment report](EXPERIMENT_REPORT.md)

**P3.1–P3.3 complete locally.** Compared four families, matched feature ablations, and three probability mappings. Froze the eight-input logistic candidate with sigmoid calibration. Validation Precision@100 was 18.33% and log loss was 0.3413. The artifact reloaded with exact validation metrics. Sixteen ML tests and twelve shared tests passed. P4 starts with serving rehearsal. [Model improvement report](MODEL_IMPROVEMENT_REPORT.md)

**P4.1–P4.3 complete locally.** Exported the frozen candidate as a versioned JSON model, verified all development scores and exact ranks, reconstructed 512 explanations and benchmarked the loaded API process. Final evaluation ran once on the 6,179 reserved rows. Precision@100 was 53.50% versus 38.08% random expectation. The test prevalence was 38.45%, with substantial probability underprediction. The release includes aggregate reports, reference distributions, global SHAP and environment locks. [Final evaluation](MODEL_EVALUATION.md) · [Model card](MODEL_CARD.md)

**P5.1–P5.3 complete locally.** Added the `0001_identity` PostgreSQL migration, signup/signin, rotating revocable sessions, session-bound CSRF, own-account reads, fresh-password account deletion, restricted demo sessions, single-use password reset, local outbox, owner-only HTTPS email adapter, bounded authentication rate controls and sanitized audit events. Twenty-five backend tests and six Chromium tests passed, including concurrent reset redemption, absolute/idle expiry, every authentication throttle, deletion rejection, bounded audit cleanup and a 360 px keyboard path. Ruff, backend Mypy, frontend lint/format/type checks, production build and actionlint passed. Migration downgrade/upgrade ran only in an isolated synthetic schema. See [P5 evidence](TEST_PLAN.md#p5-local-evidence).

**P5 limits and remaining gates.** Provider delivery was mocked and local recovery ran through the real proxy. No real email was sent. Resend credentials, sender verification and a controlled owner-inbox test remain unverified under A6/K06. D12 audit unlinking follows the draft default and still requires owner review before release. Campaign/lead ownership, upload/scoring abuse controls and demo restrictions extend with P6–P9 features. Hosted cookie forwarding, trusted client-address policy, general delivery and retention/release checks remain in P10. No deployment or commit was made. Final holdout labels were not accessed in P5. The next implementation task is P6.1.

**P6.1–P6.3 complete locally.** Added additive migration `0002_campaigns`, owner-scoped campaign CRUD, settings-only duplication, Draft/Validated/Scored handling, reviewed CSV imports, sanitized paginated diagnostics, schema/revision/expiry checks, frozen-model scoring, exact-ID ranking search and streamed spreadsheet-safe CSV export. The browser workspace includes sample download, explicit exclusion acknowledgement, read-only synthetic demo rankings and light/dark layouts. Successful command receipts make a committed request safe to retry after a lost response. The client preserves its key until that command is resolved.

**P6 verification.** The 69-test backend suite and eight Chromium tests passed. Affected import/campaign and browser cases passed again after the final cleanup and retry changes. The browser test deliberately lost a successful create response and retried with the same key, reaching the same campaign. Checks also covered cross-owner requests, composite foreign keys, account cascades, both upload boundaries, malformed/disconnected uploads, duplicate precedence, zero-eligible rejection, score/Draft races and safe export types. Ruff, Mypy, frontend lint/format/type checks, production build and actionlint passed. Both local migrations are applied. [P6 evidence](TEST_PLAN.md#p6-local-evidence)

**P6 measurement and remaining gates.** One local ASGI run with the real `leadrank-v1` artifact and 10,000 synthetic leads took 1.140 seconds for upload/validation, 6.037 seconds from score request to committed response, and 4.069 seconds for export. This is a local observation, not a hosted guarantee. A separate native HTTP check through Next.js accepted exactly 10,000,000 file bytes and rejected 10,000,001 with 413. The 50,000-record parser boundary passed. Full 50,000-row database/memory load and hosted transport remain P10 gates. D04/D05 retain owner-review status and D12 remains open. No final labels, retraining, deployment or commit were used in P6. The next implementation task is P7.1, activation and campaign-local lifecycle.

**P6 CI follow-up, O01.** The owner requested the initial push. In [the first hosted run](https://github.com/AshrafAbid078/LeadRank/actions/runs/53058075911), ML, shared and frontend passed. Backend passed 67 tests and failed two exact-replay comparisons because live UTC datetimes serialized with `Z` while JSONB receipt strings retained `+00:00`. Reproduced both failures locally with an explicit UTC test database, then normalized campaign summaries before response and receipt storage. All 71 backend tests now pass locally, including new UTC/UTC+06 representation checks. Ruff, formatting and Mypy pass. The [Actions workflow](https://github.com/AshrafAbid078/LeadRank/actions/workflows/ci.yml) records the hosted result for each fix commit. No schema migration, model change or final-label access was needed.

| Phase | Work in order | Verification |
|---|---|---|
| P0 | P0.1 repo boundaries, dependency locks and CI. P0.2 frontend → proxy → FastAPI → PostgreSQL. P0.3 verify the local chain, outage and recovery | Local O01 connectivity evidence |
| P1 | P1.1 verify source manifest and seal holdout. P1.2 profile development blocks and leakage. P1.3 record split and quality decisions | M01 and reviewed P1 report |
| P2 | P2.1 A/B preprocessing. P2.2 batch evaluator and edge fixtures. P2.3 random and logistic comparisons with replay | M01, M02, M04 development checks |
| P3 | P3.1 bounded expanding search. P3.2 paired ablations and group review. P3.3 mapping comparison and validation freeze | M02–M04, candidate digest and decision |
| P4 | P4.1 serving rehearsal with development fixtures. P4.2 one authorized frozen evaluation. P4.3 explanation summaries, model card and release bundle | M05, M06 offline evidence, M08 |
| P5 | P5.1 identities, sessions and ownership. P5.2 reset and delivery. P5.3 demo permissions, throttling and audit | S01–S03 scoped to available routes |
| P6 | P6.1 campaign settings and draft states. P6.2 import preview and acceptance. P6.3 score, display and export ranking | T01–T04, T06, T13 |
| P7 | P7.1 transitions and local time. P7.2 funding, lists and races. P7.3 outcomes, revisions, retry and bulk settlement | T05–T10, T13 and ledger reconciliation |
| P8 | P8.1 versioned lead details. P8.2 scenario math. P8.3 save and compare. Integrate active metrics after P7 | T11, T12, M06 detail |
| P9 | P9.1 aggregate queries and monitoring. P9.2 reports and model pages. P9.3 reconcile PDF, CSV and scenario surfaces with P8 | M06, M07 and U02 with traceable denominators |
| P10 | P10.1 retention and regression. P10.2 load, deployed CSV boundary under D09 and recovery. P10.3 evidence and documentation review | S04, U01–U02, O01 and all six §15 criteria. M4 |

M3 needs both P7 and P8. P9 can start after P7. Verify scenario surfaces once P8 is ready. Keep phase status here as gates pass.

## Review before coding

- [x] Audit the source and freeze the D01 split. [Data quality report](DATA_QUALITY_REPORT.md)
- [ ] Review [D02–D03](DECISIONS.md) on operational feature availability and model selection.
- [ ] Check both [worked examples](BUSINESS_RULES.md) and D04–D08 on exclusions, money, timing, edits and estimates.
- [ ] Resolve D09–D13 as needed for transport, snapshots, explanation versions, deletion and replay.
- [ ] Confirm A4–A6 and who authorizes final test access.
