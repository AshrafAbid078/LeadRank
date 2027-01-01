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
| P10 | Release | M | End-to-end tests, limits and speed check, retention, documentation | Local candidate checks pass; hosted §15.6 remains excluded under the owner's current direction |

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
| M4 Release | P10 plus authorized deployment | Hosted acceptance gate; local release candidate is available first |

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

**P7.1–P7.3 complete locally.** Implemented activation, pause/resume, completion/expiry, held-attempt archive protection and campaign-local dates. Daily generation reserves affordable distinct slots atomically, prioritizes due retries, returns an existing date's list on repeats and never refills released slots. Individual and resumable bulk outcomes share revision checks, signed ledger changes, historical correction, retry eligibility and closure. Daily CSV, outcome templates, revision history, ledger reconciliation and calling/outcome screens are available. Additive schema `0003_calling` is applied locally.

**P7 owner decision.** The owner explicitly chose corrections to earlier assignments under D07. Later actual calls and charges remain, only the corrected assignment's charge difference is applied, and effective history is rebuilt. Invalidated later history, a past final outcome or a corrected attempt-cap breach produces a visible warning and prevents inappropriate new assignments. Completed campaigns do not reopen. [Business rules](BUSINESS_RULES.md#settlement-and-correction)

**P7 verification.** All 96 backend tests passed locally in 261.89 seconds, including T05–T10/T13 worked examples, coordinated independent-connection races, delta refunds, old-key replay after a newer correction, over-budget rollback, midnight closure, historical corrections, bulk rejection/resume, owner/demo denials and cascade cleanup. Two strengthened lifecycle checks passed afterward. Nine Chromium tests passed together, including the complete calling workflow, bulk import, CSV download and reconciled balances. Ruff, format, Mypy, frontend lint/type/build and actionlint passed. Desktop light and 360 px dark calling screens were visually checked with the real frozen model and synthetic leads. [P7 evidence](TEST_PLAN.md#p7-local-evidence)

**P7 operational fixes and remaining gates.** Concurrent browser flows exposed a shared-IP session-read quota. Registered session reads now have per-owner limits, while anonymous/demo reads retain their IP quota and all session reads have an outer IP cap; regression tests cover owner isolation and overflow. Migration downgrade refuses existing activation/calling/import history. Large bulk files are explicitly continued in at most 200-record ranges; no worker or scheduler was added. Hosted P7 CI, full-load behaviour, 90-day completed-data retention/recovery and deployed rollback remain P10 checks. D05/D06/D13 review defaults and D12 retention review remain open; D07's correction choice is resolved. Reporting of contradictory corrected histories needs care in P8–P9. No model retraining or final-label access occurred. P7 changes remain local for owner review. P8 status follows below.

**P8.1-P8.3 complete locally.** Added owner-scoped lead detail with matching-version, reconstruction-checked SHAP influences on raw log-odds; unavailable historical explanations preserve the stored ranking. The simulator compares two strict five-input plans on one locked original ranking, calculates unique-customer reach and Decimal-based financial estimates, and saves immutable aggregate snapshots. Snapshots reload after source-customer purge or campaign deletion and disappear on account deletion. Source revision/model checks, exact save replay, bounded pagination and demo restrictions are enforced. Additive schema `0004_scenarios` is applied locally.

**P8 owner decision and active integration.** D08 is resolved: released uncontacted customers appear separately from pending. Any effective Subscribed assignment counts the customer once as observed, even when another effective final outcome conflicts. Final customers never add pending probability. Overview displays the population partition, contradictory-history/final-hold warnings and a separate upper-bound unlisted forecast. [Estimates contract](BUSINESS_RULES.md#estimates)

**P8 verification.** All 113 backend tests passed together in 188.62 seconds; all 17 P8 tests also passed after the final response-time changes. All 11 Chromium tests passed together in 37.7 seconds; the two P8 cases passed again after adding a committed-response-loss/retry check. Ruff, formatting, Mypy (68 application sources), frontend lint/types and production build passed. Five additional concurrent-save repetitions passed. Native local verification used `leadrank-v1` and synthetic leads: grouped explanation reconstruction error was 4.44e-16; calling counts were 1 observed, 1 released and 0 pending. Desktop light and 360 px dark screens were visually inspected. [P8 evidence](TEST_PLAN.md#p8-local-evidence)

**P8 handoff.** No retraining, final-label access, commit, push or deployment occurred. P7/P8 work remains local for owner review. D10/D11 remain documented implementation defaults, not newly approved proposals. An initial concurrent-save failure did not recur in focused repetitions or the subsequent full suite; its cause is unconfirmed and is recorded with the release checks. Hosted CI, maximum-size/load behaviour, request-triggered retention and deployed rollback remain unverified. P9 carries forward D08's effective-outcome interpretation; its status follows below.

**P9.1-P9.3 complete locally, 2 January 2027.** Added owner dashboard with explicit UTC campaign-creation filters, current effective-outcome rates/coverage, model analytics with digest-verified global SHAP and published model/data-quality/experiment documents, campaign monitoring and pinned CSV/PDF reports. Reports reuse P8 population and forecast services, keep their original snapshot after later corrections and remain readable after returning the source to Draft. Campaign/account deletion cascades reports. Additive schema `0005_analytics` is applied locally.

**P9 reference and evidence boundary.** The original P4 reference omitted numeric/prediction bin counts. A separate development-only monitoring extension now supplies aligned counts, model/source digests and fixed boundaries without rewriting the frozen model, original manifest or final evaluation. Pre-exclusion input-quality aggregates are retained from new uploads; legacy missing aggregates are explicitly unavailable. Changed/missing reference versions are not silently substituted. D08 is carried forward. Triage thresholds remain unvalidated display prompts requiring review before production; no automatic training or promotion was added.

**P9 verification.** All 123 backend tests passed together in 326.84 seconds. The ten analytics tests passed again after the final metadata/history changes. Fourteen shared and eighteen ML tests passed. All twelve Chromium tests passed together in 41.2 seconds; the three affected browser cases passed again after final layout/history recovery changes. Ruff/format (195 Python files), Mypy (70 application sources), frontend lint/format/types and production build passed. The independent ten-customer/fourteen-assignment fixture yields 50% coverage and 40% conversion; pinned CSV/PDF reconcile to one report ID and the P8 forecast. [P9 evidence](TEST_PLAN.md#p9-local-evidence)

**P9 native review and handoff.** The restored local app uses schema `0005_analytics` and frozen model `leadrank-v1`. Synthetic native inputs produced valid monitoring against 24,712 training and 6,178 validation reference rows; two listed customers with one subscribed and one released yield 50% coverage and 100% conversion. This is a workflow check, not new accuracy evidence. Desktop and 360 px dark views were inspected. No retraining, final-label access, commit, push or deployment occurred. P7-P9 changes remain local for owner review. Hosted CI, request-triggered retention/expired-read enforcement, maximum-load/PDF-reader checks and deployed rollback remain P10. The next task is P10.1.

**P10 scope checkpoint, 2 January 2027.** The owner asked to finish P10 while retaining the earlier local-only direction. P10.1 retention/regression, P10.2 local load/application recovery and P10.3 release documentation are implemented. Cloud preview/deployment, production migration, real email configuration and hosted transport verification remain excluded. Approved requirements are unchanged: §15.6 and hosted M4 cannot be marked passed from local evidence. [Release notes](RELEASE_NOTES.md)

**P10.1 implementation.** Added schema `0006_release`, immediate owner-scoped expiry denial, list/dashboard exclusion and request-triggered bounded purge. Unobserved paused campaigns use their original calendar end. Saved scenario aggregates survive; expired reports/customer data do not. Cleanup preserves lock ordering with account deletion, audit request IDs propagate through the request clock, unexpected errors are sanitized and expired sessions clear the workspace. Existing A4/A5 and D12 defaults are implemented without marking their proposals newly approved.

**P10.2 local measurements.** Three native HTTP 10k scoring runs took 1.9153, 1.6837 and 1.5797 seconds (median 1.6837), and 50k took 6.8413 seconds. Complete exports reconciled; exact 10,000,000-byte/50,000-record boundaries passed and both overflows returned 413. Sampled API peak was 149.68 MiB; lifetime peak 168.36 MiB. An explanation succeeded during 50k scoring. Checksum-pinned source/model packaging and isolated-schema restart recovery passed, including persisted rankings/reports/scenarios and expiry enforcement. These are local observations, not hosted guarantees or database-backup recovery. [Evidence matrix](TEST_PLAN.md#p10-local-evidence)

**P10.1-P10.3 local scope complete.** The final complete backend suite passed 131 tests in 547.78 seconds with no failures or skips. All twelve Chromium tests passed after the final UI/test changes; shared 14 and ML 18 tests, lint/format/types, production build, security log test and actionlint passed. A separate overlapping retention-suite cleanup assertion failed because test schemas share a database-wide lock; the final serial suite is green and the intermediate result is retained in the [test evidence](TEST_PLAN.md#p10-local-evidence).

**P10.3 candidate handoff.** Release ID is `0.1.0-rc.1`, schema `0006_release`, model `leadrank-v1` unchanged. Release notes record compatibility, actual checks, safe application recovery target and unverified gates. Source/model packages and aggregate receipts are ignored local artifacts. No final-label access, retraining, commit, push, cloud deployment or real email occurred. Next action is owner review of the local candidate; any hosted work and commit/push follow the owner's direction. Hosted P10.2 and requirements §15.6 remain deferred, not passed.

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

## Portfolio frontend proposal

**Current checkpoint · design review only.** The owner wants an eye-catching portfolio that a first-time visitor can understand without ML knowledge. Review the [interface proposal](DESIGN.md#what-a-visitor-should-understand) before coding. These are proposed frontend work items after the P10 local candidate. They do not change its release evidence or the approved requirements. Cloud deployment and real email remain deferred.

| Order | Proposed work | Review result to look for |
|---|---|---|
| 1 | [Home and demo](DESIGN.md#portfolio-walkthrough), shared navigation, theme and typography, then Ranking and Lead detail | A visitor can explain the problem, open a synthetic ranking and understand one score. Review the proposed demo destination change from Account to Ranking. |
| 2 | [Simulator comparison](DESIGN.md#one-example-that-explains-the-simulator), dashboard, campaign setup and overview | A visitor can explain why budget alone may leave reach unchanged. A manager can find outstanding work and start or resume a campaign. |
| 3 | Daily calls, outcomes, monitoring, reports, model evidence, authentication and account screens | The same visual system handles sensitive actions and errors. Readers can distinguish observed outcomes, forecast values and historical model results. |
| 4 | [Comprehension, browser checks and portfolio material](DESIGN.md#how-to-review-the-redesign) | Record what visitors understood, run affected U01/U02, T11/T12 and security regressions, and capture the synthetic walkthrough. |

All four implementation items are pending. The [design document](DESIGN.md) owns the layout, example copy, screen states and review criteria.

## Review before coding

- [x] Audit the source and freeze the D01 split. [Data quality report](DATA_QUALITY_REPORT.md)
- [ ] Review [D02–D03](DECISIONS.md) on operational feature availability and model selection.
- [ ] Check both [worked examples](BUSINESS_RULES.md) and D04–D08 on exclusions, money, timing, edits and estimates.
- [ ] Resolve D09–D13 as needed for transport, snapshots, explanation versions, deletion and replay.
- [ ] Confirm A4–A6 and who authorizes final test access.
