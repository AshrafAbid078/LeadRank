# Project status and milestones

LeadRank has a locally verified release candidate, `0.1.0-rc.1`, on schema `0006_release` with model `leadrank-v1`. The [requirements](REQUIREMENTS.md) define acceptance. The [release notes](RELEASE_NOTES.md) distinguish the rehearsed package from subsequent interface changes.

| Milestone | Scope | Status |
|---|---|---|
| M1 · Model evidence | Ordered audit, selection, calibration, one frozen evaluation and serving parity | Complete |
| M2 · Campaign workflow | Account creation, CSV review, ranking and export | Verified locally |
| M3 · Operations | Daily lists, budget reservations, outcomes, explanations and scenario comparison | Verified locally |
| M4 · Hosted release | Retention, regression, performance, recovery and hosted acceptance | Local checks complete. Hosted acceptance remains open under §15.6. |

## Task sequence

The ML track runs from P1 through P4. Campaign scoring depends on the serving package and authenticated ownership. Calling and simulation share a ranking, while analytics reconciles the two workflows.

| Phase | Implemented work | Evidence |
|---|---|---|
| P0 | P0.1 dependency locks and CI, P0.2 browser-to-database connection, P0.3 outage and recovery | O01 · Database outage returned 503 on readiness while liveness stayed 200. Readiness recovered after restart. |
| P1 | P1.1 source and split verification, P1.2 leakage audit, P1.3 quality report | M01 · [35,009 development rows](DATA_QUALITY_REPORT.md) |
| P2 | P2.1 feature sets, P2.2 batch evaluator, P2.3 random and logistic baselines | M01, M02, M04 · [Baseline comparison](EXPERIMENT_REPORT.md) |
| P3 | P3.1 expanding search, P3.2 ablations and group review, P3.3 calibration and freeze | M02–M04 · [Eight-input logistic model](MODEL_IMPROVEMENT_REPORT.md) |
| P4 | P4.1 serving parity, P4.2 single final evaluation, P4.3 explanations and package | M05, M06, M08 · [Evaluation](MODEL_EVALUATION.md) and [model card](MODEL_CARD.md) |
| P5 | P5.1 identity and ownership, P5.2 reset, P5.3 demo, rate limits and audit | [S01–S04](TEST_PLAN.md#p5-local-evidence) · Local outbox and mocked delivery |
| P6 | P6.1 campaigns, P6.2 CSV review, P6.3 scoring and export | [T01–T04, T06, T13](TEST_PLAN.md#p6-local-evidence) |
| P7 | P7.1 lifecycle, P7.2 reservations and lists, P7.3 corrections, retries and bulk settlement | [T05–T10, T13](TEST_PLAN.md#p7-local-evidence) |
| P8 | P8.1 score explanations, P8.2 scenario calculations, P8.3 comparisons and saved snapshots | [T11, T12, M06](TEST_PLAN.md#p8-local-evidence) |
| P9 | P9.1 aggregates and monitoring, P9.2 reports, P9.3 reconciliation across formats | [M06, M07, U02](TEST_PLAN.md#p9-local-evidence) |
| P10 | P10.1 retention and regression, P10.2 local load and recovery, P10.3 release evidence | [S04, U01, U02, O01](TEST_PLAN.md#p10-local-evidence) · Hosted checks outstanding |

## Portfolio frontend

| Stage | Delivered behaviour |
|---|---|
| 1 · Discovery | [Home and demo](DESIGN.md#portfolio-walkthrough), shared navigation, themes, ranking search and signed score explanations |
| 2 · Planning | [Two-budget comparison](DESIGN.md#one-example-that-explains-the-simulator), dashboard, campaign settings and upload review |
| 3 · Operations | Mobile calling, outcomes, monitoring, report snapshots, model evidence and account flows |
| 4 · Verification | [Chromium regression and visual review](TEST_PLAN.md#portfolio-frontend-evidence) with synthetic campaigns, keyboard checks and enlarged text |

## Release checklist

- Confirm the open [policy decisions](DECISIONS.md) on retention, audit references and fixed campaign dates.
- Package the intended source revision with the verified model and monitoring extension. Recheck the exact revision in CI.
- Verify hosted upload and export limits, secure sessions, trusted client addresses, TLS, logging and recovery against the [deployment checklist](SYSTEM_ARCHITECTURE.md#deployment).
- Exercise controlled password-reset delivery under A6. Keep general delivery disabled pending domain and policy review.
- Record the verified public URL, deployed revision, rollback target and acceptance evidence in the [release notes](RELEASE_NOTES.md#outstanding-gates).
