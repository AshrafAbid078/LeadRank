# Verification plan and traceability

Execution evidence is recorded in the [project plan](PROJECT_PLAN.md#task-sequence). Use Pytest for ML, API and ledger checks, separate PostgreSQL connections for races and Playwright for the principal browser paths. Control campaign-local time, use synthetic fixtures and reset isolated databases between cases.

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

Observed on 1 January 2027 using Windows, Python 3.12.10, local PostgreSQL 17.12 and Chromium through the production Next.js build. Fixtures use synthetic addresses, controllable UTC time and random isolated schemas. Each schema is dropped after its test. The local browser suite cleans up the accounts it creates. The repository has no commit yet and the owner controls committing.

| ID | Observed evidence | Remaining scope |
|---|---|---|
| S01 | `backend/tests/test_auth.py`, `test_security.py` and `test_email.py` passed. Argon2id hashes, incorrect password rejection, rotated cookies, 30-minute idle/eight-hour absolute expiry, one successful concurrent reset redemption, replaced/expired links, revoked sessions, neutral unavailable delivery, CSRF/origin rejection, secure cookie flags, bounded body and redacted validation errors | Real owner-inbox delivery and hosted secure-cookie forwarding |
| S02 | `backend/tests/test_permissions.py` passed for two isolated own-account reads, ignored owner override, demo read/delete denial and the shared registered-session guard | Campaign CRUD, nested objects, downloads and explanations when those endpoints exist |
| S03 | Session, signup, signin, demo, forgot, reset and delete route limits reject overflow. The clock-driven limiter recovers after its window. Responses include Retry-After. Insecure local outbox is disabled with Secure cookies. The Resend transport mock refuses non-owner recipients | Upload, scoring, disconnect cleanup and safe export checks in later phases. Hosted client-address handling |
| S04, partial | Account deletion rejects a wrong password or confirmation and cascades sessions/reset tokens while unlinking audit actors. An independent 502-event fixture proves 500-row cleanup batches and preserves the exact 180-day boundary | Owner confirmation of D12, campaign 90-day retention and saved scenarios |
| U02, partial | `frontend/e2e/access.spec.ts` passed signup, logout/login/deletion, demo restrictions, local reset-link recovery with URL-fragment removal, and keyboard focus at 360 px | Shared navigation, two themes, chart alternatives and report reconciliation in later phases |
| O01, local | Existing readiness/recovery browser checks and backend tests still pass. `test_migrations.py` passed downgrade to base and upgrade to head in an isolated schema. Six browser and 25 backend tests passed in total | Hosted CI execution, deployment and rollback rehearsal |

Reproduce using the [local commands](../README.md#local-development). Backend types run with `python -m mypy` through the locked uv environment. The locked tools include Alembic 1.20.1, Argon2-CFFI 25.1.0 and Mypy 1.20.2. CI now prepares PostgreSQL before applying migrations and runs authentication integration tests. The workflow passed local actionlint, but no hosted run is claimed. Model training and final-label evaluation did not run during P5.

## P6 local evidence

Observed on 1 January 2027 in the same local Windows/PostgreSQL environment. All new fixtures contain synthetic data. Pytest creates disposable isolated schemas. Chromium uses a generated `synthetic-e2e-v1` model, with no training data or final labels. Separate local HTTP and timing checks used the verified `leadrank-v1` artifact with synthetic inputs. Application startup loads that bundle once. There is no commit identifier because the owner has not committed the workspace.

| ID | Observed evidence | Remaining scope |
|---|---|---|
| T01 | `test_campaigns.py` rejects invalid settings and stale revisions, preserves false charging, resolves defaults, copies settings without leads and enforces archive/deletion rules. Browser settings preserve BDT 1000.29 exactly | Post-activation lifecycle in P7 |
| T02 | `test_imports.py` uses the independent five-record fixture. Counts are exactly 1 eligible, 2 duplicate, 1 invalid and 1 restricted. It retains all reasons, drops extras without echoing headers/values, rejects mismatched counts and checks replacement, schema and expiry binding | Owner review of D04 |
| T03 | Exactly 50,000 parser records pass and 50,001 fail. An actual multipart file with exactly 10,000,000 bytes persists 100 normalized eligible rows; one extra byte returns 413. A native HTTP check verifies the same byte boundary through the local Next.js proxy. Structural/encoding/quoting failures preserve no new rows | Hosted ingress under D09 and full 50,000-row database/memory load in P10 |
| T04 | `test_scoring.py` compares an independent four-lead ordering with raw ties, case-sensitive IDs and identical displayed probabilities. It checks pagination/search, pinned version and replay without duplicate predictions | Later active/archived ranking surfaces |
| T06 | The ranked download reconciles IDs, ranks and numeric scores to the API. `test_exports.py` checks formula triggers after whitespace/control prefixes and preserves negative numeric scores as numbers. The server uses fixed filenames and bounded batches | Daily exports in P7 and reports in P9 |
| T13 | A coordinated two-connection score/Draft race cannot publish stale results. Nonfinite scoring writes no predictions and preserves the accepted import. The browser retries a committed create after a deliberately lost response and receives the original campaign | Activation races and daily commands in P7 |
| S02 | `test_campaign_permissions.py` rejects foreign campaign detail, edit, duplicate, delete, upload, preview diagnostics, accept, transition, score, ranking and export. A composite FK rejects a cross-owner import reference. Demo mutations are denied and sample ranking reads work | Calling, explanations and saved scenarios in later phases |
| S03–S04, partial | Upload/score quotas reject overflow. Spoofed multipart cannot bypass JSON-body limits. A disconnected upload closes its spooled raw file. Preview replacement/expiry removes normalized children. Account deletion cascades campaigns, imports, leads, predictions and receipts | Ninety-day completed retention, physical cleanup scheduling behaviour and full release load in P10 |
| U01–U02, partial | Eight browser tests passed including sample → upload → preview → explicit acceptance → score → ranked CSV. The P6 cases were rerun after final changes. Dark/light layouts, a 360 px table region and 200% text size remain usable. Desktop/mobile screenshots were visually checked | Activation, daily CSV and remaining product surfaces |
| O01, local | `test_campaign_migrations.py` upgrades an existing P5 account and rehearses a downgrade back to P5 in an isolated schema. The complete backend suite passed 69 tests. Format/lint/type/build/actionlint checks pass | Hosted CI, release and rollback rehearsal |

One observed 10,000-row run loaded the real frozen model into an ASGI harness and used a disposable schema. Upload/validation was 1.140 seconds, scoring through committed response 6.037 seconds and export 4.069 seconds. The generated upload was 640,092 bytes. These are individual local observations. They are not latency percentiles, a memory measurement, model-quality evidence or a hosted guarantee. Aggregate-only local evidence is in `.local/runtime/p6-local-check.json` and `.local/runtime/p6-proxy-boundary.json`. No raw customer records or final labels are retained in these evidence files.

For reproduction, run the [backend and browser commands](../README.md#local-development). Focused suites are `tests/test_campaigns.py`, `test_imports.py`, `test_scoring.py`, `test_campaign_permissions.py`, `test_exports.py`, `test_upload_cleanup.py`, `test_campaign_migrations.py` and `frontend/e2e/campaign.spec.ts`. Review the [file contract](DATA_CONTRACT.md#lead-upload) before supplying a real anonymous file. D04, D05 and D12 remain review items. Real email delivery and hosted gates remain unverified.

P6 CI regression, O01/T13. The initial Linux run exposed two timestamp-format differences between a first command response and its stored replay. The isolated test connection now explicitly selects UTC, with URI-safe encoding of PostgreSQL connection options. Both failing cases reproduced locally before the fix and passed after campaign summaries were encoded once into UTC ISO text. Two additional offset cases prove that UTC and UTC+06 database representations yield the same UTC timestamp and retain date-only campaign dates. The complete 71-test backend suite passed locally in 40.64 seconds. The exact-response assertions remain intact. See the [plan follow-up](PROJECT_PLAN.md#task-sequence) and the commit's hosted Actions result for environment-specific evidence.
