# Verification plan and traceability

The [project milestones](PROJECT_PLAN.md#task-sequence) map to the test IDs below. [Run the checks](DEVELOPMENT.md#verify-the-application) using synthetic inputs, controlled campaign dates and isolated PostgreSQL schemas. The phase records describe observations at the time of each run. The [release checklist](RELEASE_NOTES.md#outstanding-gates) tracks remaining gates.

## Product and transaction tests

| Test | Requirements | Setup and action | Observable result |
|---|---|---|---|
| T01 | FR-01, FR-07 | Save defaults, try zero cost, duplicate a scored campaign | Defaults match §3. Reject zero cost. New Draft has settings only |
| T02 | FR-02–05, FR-09 | Preview five rows with one good, two same-ID, one restricted and one bad category, plus extra header | D04 yields 1 eligible, 2 duplicate, 1 restricted, 1 invalid. Warning, row and column detail, no raw content |
| T03 | FR-06, SEC-06 | Independently try 50,000 and 50,001 rows, 10,000,000 and 10,000,001 bytes, invalid quoting and wrong type | Accept inclusive boundaries when other limit holds. Reject overflow or structure errors without partial data |
| T04 | FR-08, FR-09 | Raw scores 0.8, 0.9 and 0.9 with tied displayed probabilities. Include excluded lead | Highest two sorted by anonymous ID then 0.8. Excluded row absent. Version retained |
| T05 | FR-10, FR-11, FR-13 | Due retry plus high new ranks, capacity 3, budget 45, cost 20. Start two concurrent list requests | Same list ID, retry first, 2 distinct assignments, 40 reserved, 5 available |
| T06 | FR-12, SEC-07 | Export ranking and one date with spreadsheet-sensitive text fixtures | Correct owner, order and row count. Safe text, valid quoting and original numeric types |
| T07 | FR-13–15 | Pay the same held attempt concurrently, retry, then correct to an uncharged outcome | One charge, one delta refund, no new hold, one audited correction. Reconcile spent and reserved |
| T08 | FR-15, FR-16 | Mix valid, identical, stale, foreign, over-budget and duplicated attempt rows | Independent classifications, no overdraw or cross-owner writes. Structural error writes nothing |
| T09 | §6, FR-10 | No response day 1, pause until day 4, resume, release next assignment and reach cap later | No early retry, no end extension, no attempt used on release, no retry above cap |
| T10 | §6, FR-11 | Open near local midnight, keep only future retries, then expire while paused with holds | Local dates govern uniqueness. Stay open for feasible retries. Close at expiry, settle old holds, block new calls |
| T11 | FR-17–20 | Run both hand checks in [business rules](BUSINESS_RULES.md), then add a retry | Reach 4, expected 1.00, net 70 in the forecast. Repeated ID adds no probability. Observed and pending disjoint |
| T12 | FR-21 | Compare two inputs, save, reload after source purge and simulate as demo | Immutable aggregate snapshot. No campaign edit, demo cannot save |
| T13 | §6, FR-08 | Race return to Draft against scoring. Try edits after activation | No stale ranking can publish. Illegal transitions leave state unchanged |

## Model and monitoring tests

| Test | Requirements | Evidence to collect |
|---|---|---|
| M01 | ML-01–05 | Exact schema and blocked-feature assertions, 999 vs 0, unknowns, A/B allowlists, ablation and split boundaries |
| M02 | ML-06–09 | All five reference families, expanding prefixes, fold-specific fitted state, bounded trials, logged failures and repeatable development metrics |
| M03 | ML-10–11 | Fit mappings only on calibration, compare on validation, never use test labels. Isotonic ties leave rank invariant |
| M04 | ML-12–16 | Reproduce [the hand calculation](ML_DESIGN.md#ranking-unit), tails, short group, zero positives, one-class and bootstrap pairing cases. Include all robustness sizes |
| M05 | ML-17 | Verify freeze and single-access evidence without rerunning the final test in CI. Publish model and random comparison regardless of outcome |
| M06 | ML-18–19 | Verify SHAP reconstruction on declared scale, wrong-version refusal, global summary and app access to all three reports |
| M07 | §9 | Use [the 10-customer fixture](ML_DESIGN.md#monitoring), zero labels, changed reference and mixed prior outcomes. Confirm denominators and no automatic retraining |
| M08 | §§8, 13 | Reload frozen model on fixed inputs, compare to offline scores within declared tolerance and verify exact ranks, schema and memory |

## Safety, experience and operations

| Test | Scope | Expected evidence |
|---|---|---|
| S01 | SEC-01–03 | Hash verification, expiry, two concurrent reset attempts with one success, neutral forgot response, revoked sessions, CSRF and cookie checks |
| S02 | SEC-04, SEC-08 | Owner B cannot read, edit, export, explain or delete A's objects. Demo may view only samples and simulate without persistent changes |
| S03 | SEC-05–07 | Throttle and recover for each protected route. No file residue after disconnect. Inspect exported text and redacted logs |
| S04 | §12 | At 90/180-day boundaries deny expired reads, then verify purge on next use, account deletion, audit minimization and saved scenario policy |
| U01 | §10, §15.1 | Sign up → download sample → upload → score → activate → generate → download ranked daily CSV and verify IDs |
| U02 | §10 | Keyboard, 360 px, 200% zoom, two themes, empty/error/loading states and CSV/PDF totals from same snapshot |
| O01 | §13 | P0 verifies local proxy health and database readiness, failure and recovery. Hosted release verifies 10 MB ingress, 10k warm ≤60 s target, 50k boundary, memory, cold recovery and rollback |

## Release gate

Acceptance 1 maps to U01. Acceptance 2 needs T05, T07–T10 and T13. Acceptance 3 needs S02. Acceptance 4 needs M01–M04 and M08. Acceptance 5 needs M05 and M06. Acceptance 6 needs the full regression set, O01 and versioned documentation. Record environment, commit, fixture version, observed result, evidence path and outstanding risk per ID. A missing run stays unverified.

## P5 local evidence

On 1 January 2027, 25 backend and six browser cases passed with disposable PostgreSQL schemas and synthetic identities. The [authentication tests](../backend/tests/test_auth.py) exercised session rotation, absolute and idle expiry, single-use reset redemption and revocation. The [security checks](../backend/tests/test_security.py) covered origin, CSRF, cookies and redaction. An independent 502-event fixture checked bounded audit cleanup and the exact 180-day boundary.

S01–S04 and U02 include local reset links and [mocked provider delivery](../backend/tests/test_email.py). Hosted cookies and real inbox delivery require separate verification.

## P6 local evidence

On 1 January 2027, the application accepted one eligible row in a five-row fixture, excluding two duplicates, one invalid row and one restricted row. The [import tests](../backend/tests/test_imports.py) cover acknowledgement counts, preview expiry, schema binding and sanitized diagnostics. A [scoring race](../backend/tests/test_scoring.py) cannot publish stale results after a return to Draft. Browser tests cover upload, scoring, ranking and export.

An initial Linux CI failure exposed timestamp differences between command responses and stored replays. UTC normalization before persistence and offset tests preserved exact responses across time zones. All 71 backend cases passed locally after the correction. The [release measurements](RELEASE_NOTES.md#observed-local-evidence) cover the complete proxy path and file boundaries.

## P7 local evidence

On 1 January 2027, 96 backend tests and nine browser journeys passed. Coordinated connections checked [daily list uniqueness](../backend/tests/test_daily_lists.py) and [settlement](../backend/tests/test_outcomes.py). The tests cover concurrent charges, correction refunds, rejected overdrafts, old-key replay, earlier assignments, midnight transitions and fixed end dates. [Migration coverage](../backend/tests/test_calling_migration.py) includes a refused destructive downgrade with existing history.

[Bulk imports](../backend/tests/test_bulk_outcomes.py) accepted 50,000 records and rejected 50,001. A 10,000,000-byte file with a semantic row error produced a bounded diagnostic. One additional byte returned 413. Settlement runs in resumable ranges of at most 200 logical records. The [browser journey](../frontend/e2e/outcomes.spec.ts) reconciles the ledger after individual and bulk edits.

## P8 local evidence

On 1 January 2027, 113 backend and eleven browser tests passed. [Scenario tests](../backend/tests/test_scenarios.py) cover version checks, two-plan calculations, source removal and owner isolation. A [browser retry](../frontend/e2e/scenarios.spec.ts) after losing a committed response yielded one saved snapshot. A synthetic native check with `leadrank-v1` measured a raw-score reconstruction error of 4.44e-16 and separated one observed customer, one released customer and zero pending customers.

One earlier concurrent-save failure lacked a diagnostic traceback. A focused rerun, five additional repetitions and the subsequent complete suite passed. The original cause remains unknown.

## P9 local evidence

On 2 January 2027, 123 backend, 14 shared, 18 ML and twelve Chromium tests passed. The [analytics tests](../backend/tests/test_analytics.py) include a ten-customer, fourteen-assignment fixture with 50% coverage and 40% observed conversion. A total variation distance of 0.5 is independently checked. Drift prompts apply at 100 scored rows and remain suppressed at 99. These thresholds require validation before operational adoption.

The [report workflow](../frontend/e2e/analytics-workflow.ts) checks CSV and PDF against one pinned report ID. Later corrections affect live aggregates while preserving that snapshot. The native check used 20 synthetic leads with reference counts from 24,712 training and 6,178 validation rows. Its workflow outcomes provide no additional model-quality evidence.

## P10 local evidence

2 January 2027 · Candidate `0.1.0-rc.1`, schema `0006_release`. See [runtime versions](RELEASE_NOTES.md#compatibility-and-contents). The regression suite uses synthetic inputs and disposable schemas. Load and package checks pair synthetic requests with the frozen `leadrank-v1` bundle. Hosted acceptance under §15.6 remains unverified.

| IDs | Observed result and evidence | Unverified consequence |
|---|---|---|
| S04 / K09 | `test_retention.py`: one microsecond before expiry is readable, exact expiry returns 410 `campaign_data_expired`. With the purge advisory lock held, campaign/detail/explanation, daily list/history, ledger, monitoring, estimates, reports, exports, simulation and replay are denied; lists/dashboard exclude the source. Foreign ownership remains 404. Saved scenario results remain readable | Hosted backup/history expiry; inactivity delays physical cleanup but not access denial |
| S04 / T10 | Paused/unobserved campaign retention starts at its original Dhaka end instant. SQL is tested with a New York database session across DST; pure domain tests cover both DST directions using 2,160 elapsed hours. Archive does not extend completion and unfinished configuration remains intact | Owner confirmation of existing A4/A5 defaults before hosted release |
| S04 / T13 | A 1,005-lead fixture shows at most 500 leads deleted per cleanup call; dependent reports, monitoring, outcomes, ledger and imports eventually disappear. Audit links clear and saved aggregates survive. Historical reserved counters are preserved, not refunded. Coordinated independent connections prove audit cleanup commits before waiting for a deleting owner; downgrade rejects any started purge | No scheduler; cleanup progress depends on API use. D12 remains open |
| S01-S03 | Expired-session code is distinct from incorrect login. Request IDs match stored audit IDs. A deliberate exception containing a private sentinel yields a generic 500 and type/ID-only logs. Security/auth/ownership tests still cover cookies, CSRF, throttles, demo restrictions, uploads, exports and account deletion. `npm run test:security` passes query-value redaction | Hosted TLS/cookie/ingress log policy and trusted client-address handling |
| U01-U02 | All 12 Chromium tests passed together; the demo/model test passed again in 12.6 seconds after adding 360 px dark layout at 200% root text size. Revoking the session then navigating/Back redirects to signin without old workspace content. Keyboard/main flow, CSV/PDF totals and saved scenario recovery remain covered. The enlarged-text screenshot was visually checked | Other browser engines, screen readers and desktop PDF viewers |
| T11-T12 / U02 | `test_analytics.py` uses strict pypdf 7.4.2 to parse exported pages, extract matching report IDs/rates and verify multipage output; existing independent cross-reference and pinned-snapshot checks remain. The package probe parses a frozen-model synthetic report too | No Acrobat/Preview or hosted export claim |
| O01 local load / T03-T04 | `release_rehearsal.py` runs 3×10k and 1×50k over native HTTP through the production Next.js proxy. Score times 1.9153/1.6837/1.5797 seconds (median 1.6837); 50k 6.8413 seconds. Complete ranks/counts reconcile; score replay is identical and an overlapping explanation succeeds. Exact 10,000,000 bytes and 50,000 records pass; one extra byte/record returns 413 | No hosted D09/K01 ingress result; no decomposition into separate transform/inference/write CPU times |
| O01 local memory | Actual API child process sampled every 20 ms: peak 156,954,624 bytes (149.68 MiB), lifetime peak 176,541,696 bytes (168.36 MiB), below the local 512 MiB target. The aggregate receipt confirms fixture deletion | Sampling can miss shorter spikes; frontend/PostgreSQL memory and hosted resource limits were not measured |
| O01 local recovery | `release_package.py` verifies archive/file digests, applies migrations in a generated isolated schema, starts extracted source/model, scores 20 samples, verifies SHAP/monitoring/PDF/scenario, then stops/restarts and compares persisted ranking/report/scenario. Expired ranking is 410 while saved scenario stays 200; schema is dropped at teardown. The recovery receipt records cold and restart readiness times | Reuses locked local interpreter/dependencies and existing PostgreSQL. No clean-machine install, DB backup restore, sleeping cloud host or deployed rollback |
| Acceptance 4-5 / M01-M08 | Shared 14 tests and ML 18 tests pass using development/synthetic fixtures. Original model and published evaluation digests remain unchanged. Existing P1-P4 reports provide experiment/final-test evidence; P10 only serves and checks packaged aggregates | No repeated final evaluation or new accuracy claim; existing calibration/group limitations remain |

The P10 regression passed **131 backend tests** in 547.78 seconds with no failures or skips. The eight-case retention run passed in 89.60 seconds. All twelve Chromium, 14 shared and 18 ML tests passed, along with lint, formatting, type checks, production build, proxy log redaction and actionlint 1.7.7.

The readiness assertion now verifies the release, schema and model. The campaign workflow uses a scoped 60-second timeout for concurrent regression runs. All twelve browser cases passed after these changes. The earlier P8 concurrent-save issue did not recur in the complete P10 run.

An earlier run overlapped two retention suites. One cleanup assertion found 20 leads remaining while all expired-read checks passed. Independent schemas still share a database-wide advisory lock. Run retention suites sequentially per database or use separate databases.

See the [release rehearsal](DEVELOPMENT.md#local-release-review), [retention tests](../backend/tests/test_retention.py) and [remaining release gates](RELEASE_NOTES.md#outstanding-gates). Raw logs and release archives stay outside version control.

The [first hosted P7–P10 run](https://github.com/AshrafAbid078/LeadRank/actions/runs/53204409276) passed all three Python jobs and failed the Model analytics browser check at 360 px with 200% root text size (U02). The original document-width check passed locally, but the Model documents toolbar needed 261 px inside an available 230 px. Workspace action buttons now shrink and wrap long labels. The browser test checks both toolbar and document width at that text size. The [follow-up CI run](https://github.com/AshrafAbid078/LeadRank/actions/runs/53319416183) passed for `0189a30` before the interface redesign.

## Portfolio frontend evidence

The final production build, lint, formatting, TypeScript checks and proxy log redaction test passed. Chromium passed all 12 browser cases in 58.9 seconds with two workers against the synthetic model and local PostgreSQL.

| Checks | Observed in the redesign |
|---|---|
| U01, S01, S02 | Home opens a synthetic ranking directly. A registered user keeps their account when using the same entry. Signup, sign-in, logout, reset, account deletion, upload, validation, scoring and daily CSV still pass. |
| U02 | Mobile menu opens, closes on Escape and restores focus. The ranking restores the submitted search and selected lead. Both Home and Model analytics fit 360 px at 200% root text size. The theme persists when a view reloads. At 360 px, the daily assignment editor opens within its own row without horizontal scrolling. |
| T11, T12, M06 | The demo shows plans reaching 4 and 4, then 5 and 6 when daily capacity increases. Signed score explanations retain the exact feature table. Snapshot saving, replay and recovery after source deletion still pass. |
| T05–T10, M07 | The browser still exercises budget reservation, outcomes, correction, bulk import, monitoring and pinned CSV/PDF outputs. |

The browser review caught a narrow-screen overflow from the tilted Home preview frame at large text sizes. The mobile frame uses a straight border, and the regression now measures the document width after enlarging text. Authentication controls wait until the client can handle form submission. The sign-in regression still checks keyboard order, and the reset flow still gives a neutral response.

The native production build also ran through the demo and an isolated synthetic owner account with the frozen `leadrank-v1` serving bundle. The demo displayed the published 53.50 per 100 and 38.08 per 100 random expectation. The capture checked desktop at 1440 px, tablet at 820 px, mobile at 360 px with normal and 200% text, and the owner’s Daily calls at 390 px. No Chromium page error was observed. The owner fixture was deleted through the account API. The [public screenshots](../README.md#from-a-csv-to-a-call-plan) use only synthetic leads. No final holdout labels were accessed. Other browser engines, screen readers and a visitor comprehension study were outside this run.

## Repository verification

A fresh local copy of the application sources installed the locked backend and frontend dependencies without private datasets or a trained model. The frontend passed lint, formatting, type checks, log redaction, production build and all twelve Chromium cases. The run used a disposable PostgreSQL schema, the synthetic fixture and a separate loopback API port to avoid the existing service.

The scoped Python run passed 30 backend tests covering startup, health, model loading, migrations, security and analytics, plus 18 ML and 14 shared tests. All 131 backend tests were discoverable. The complete execution count above belongs to the P10 regression.

The [HTTP reference](SYSTEM_ARCHITECTURE.md#http-api) matches 51 method and path pairs in the FastAPI schema. The [database diagram](SYSTEM_ARCHITECTURE.md#database) and relations list cover all 20 application tables in migrations through `0006_release`. Parsing the [synthetic CSV](DATA_CONTRACT.md#example-for-leadrank-v1) produced one eligible and one restricted lead. The model, aggregate evaluation and monitoring reference matched the release digests.
