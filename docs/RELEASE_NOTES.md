# Local release candidate 0.1.0-rc.1

Prepared on 2 January 2027, Asia/Dhaka. This candidate completes P10's local implementation and verification scope. The owner deferred cloud preview and deployment. The hosted release gate and milestone M4 remain open under requirements §15.6. The local rehearsal preceded the P7–P10 commit and used no production migration or real email delivery.

## Compatibility and contents

| Item | Candidate |
|---|---|
| Source | Base commit `efbf6cc` plus the reviewed local working tree; exact per-file digests in the package manifest |
| API release | `0.1.0-rc.1` |
| Database head | `0006_release`, additive over P9 `0005_analytics` |
| Frozen model | `leadrank-v1` |
| Model SHA-256 | `2e14ec39b5b77a93b915c81747d84344f3d7bcde9496e2d1ddc7724478d150da` |
| Published evaluation SHA-256 | `ceabcaae2398332d34b8b8a807495f1908f6f2284789196e64a94311a3abce41` |
| Monitoring reference SHA-256 | `75c88071906f5bed8b232fc44d9c55b6a24a7c9317e287b7d3565d5b45aa1a57` |
| Local environment | Windows, Python 3.12.10, uv 0.13.9, PostgreSQL 17.12, Node.js 24.19.0, npm 12.0.2 |
| Frontend | Next.js 16.5.3, React 19.3.1, TypeScript 6.0.3, Playwright 1.66.1 Chromium |
| New verification dependency | Dev-only pypdf 7.4.2, pinned in backend lockfile; API PDF generation remains standard library |

P10 adds completed-data retention enforcement and bounded cleanup, request-ID audit correlation, safe unexpected-error responses, schema/model readiness, production launchers with query-safe logs, session expiry recovery and local release/load tools. It carries forward the P7 calling workflow, P8 scenarios/explanations and P9 analytics/reports. It changes no estimator, calibrated probability, frozen ranking rule or published evaluation. No final holdout labels were accessed and no training/evaluation ran in P10.

Read [retention semantics](BUSINESS_RULES.md#completed-data-retention), [expiry response codes](DATA_CONTRACT.md#p10-expiry-and-recovery-responses) and [implementation/recovery boundaries](SYSTEM_ARCHITECTURE.md#p10-local-release-implementation) before review. Saved scenarios remain readable after campaign customer expiry. Expired campaign reports are removed with the campaign data. The sanitized hidden campaign header retains historical counters without fabricating ledger refunds.

## Observed local evidence

The [P10 test matrix](TEST_PLAN.md#p10-local-evidence) records verification and remaining gates. The final complete backend run passed 131 tests in 547.78 seconds with zero failures, errors or skips. All twelve Chromium tests passed in 1.4 minutes; shared 14 and ML 18 tests, lint/format/type checks, production build, the security log test and actionlint also passed. Synthetic tests cover ownership/demo rejection, capacity/budget races, historical correction, response-loss replay, outcome import, scenario/report reconciliation and account cleanup. The retention fixture holds the maintenance advisory lock while proving that every expired campaign surface still denies access, then resumes cleanup. A coordinated account-deletion test verifies the maintenance lock order. Database-session daylight saving does not change the elapsed retention boundary. An intermediate overlapping-suite cleanup failure and the successful final serial run are both recorded in the test matrix.

Native HTTP measurements used the Next.js production proxy, local PostgreSQL and the existing frozen model, not an in-process substitute. The ignored aggregate receipt is `.local/runtime/p10-load.json`.

| Synthetic input | Upload/validate seconds | Score to committed response seconds | Complete CSV export seconds |
|---|---:|---:|---:|
| 10,000 rows, run 1 | 1.8477 | 1.9153 | 13.7737 |
| 10,000 rows, run 2 | 1.5940 | 1.6837 | 13.7548 |
| 10,000 rows, run 3 | 1.5995 | 1.5797 | 13.7305 |
| 50,000 rows | 6.4464 | 6.8413 | 1.3523 |

Warm 10k scoring median was 1.6837 seconds, worst 1.9153 seconds, within the local 60-second target. Every downloaded rank and row count reconciled. Score timing includes route handling, transformation/inference and database commit; internal CPU stages were not separately profiled. The variation in export duration is an observation, not a diagnosed model performance difference. A concurrent explanation request succeeded while the 50k campaign scored, and score receipt replay was identical.

The route accepted exactly 10,000,000 file bytes and 50,000 records, rejecting 10,000,001 bytes and 50,001 records with 413. The API's sampled peak working set was 156,954,624 bytes (149.68 MiB, 20 ms sampling); process lifetime peak was 176,541,696 bytes (168.36 MiB). This is API memory on this machine, not combined frontend/database memory or a hosted memory guarantee. The synthetic load account was deleted at teardown. No hosted ingress was exercised.

The package rehearsal migrates an isolated schema, starts the extracted candidate, scores 20 synthetic leads, checks explanation/monitoring, parses the pinned PDF using strict pypdf, and saves a scenario. It stops and restarts that exact candidate with the same isolated database, verifies unchanged ranking/report/scenario, then verifies expired campaign rejection while the saved aggregate remains available. It drops only its generated schema and leaves checksum-verified archives for review. Startup and restart durations are recorded in `.local/release/rc1/recovery.json`; they measure local process readiness, not a sleeping cloud service. This is application recovery against a retained database, not a database-backup restoration test.

## Reproduction and recovery target

Use the [local setup and launch commands](../README.md#local-development), then run the [release commands](../README.md#local-release-review). The package directory contains `source.zip`, `model.zip`, `manifest.json` and `recovery.json`. Its manifest binds each archive member, both ZIP hashes, release/schema/model versions and the uncommitted base source. Environment files, ignored customer data, runtime logs and final labels are excluded. Keep the verified directory unchanged; use a new `--output` directory when making another candidate.

The verified rc.1 source/model pair with schema 0006 retained is the first retention-compatible local recovery target. Pre-P10 application code lacks expired-read enforcement and must not serve a database after retention cleanup has begun. The ignored `pre-p10-source.zip` is a forensic snapshot, not a safe serving rollback target. There is no earlier production release with verified retention compatibility.

For an owner-authorized future application recovery:

1. Stop new application writes and keep the current database; do not overwrite newer outcomes with an old database snapshot.
2. Verify archive hashes and per-member checksums against the preserved manifest. Restore the exact compatible source and model together into a separate directory. Reuse only reviewed secret configuration outside the archives. `release_package.unpack` demonstrates checked extraction in the local rehearsal.
3. Resolve the preserved lockfiles in the intended runtime and confirm schema remains `0006_release`. Do not run a destructive Alembic downgrade after `purge_started_at` is set; migration 0006 refuses it.
4. Start the API through `scripts.serve_api`, then the compatible production frontend through `npm run start`. Refuse traffic if readiness, ownership, ledger reconciliation or expired-read checks fail.
5. Run the synthetic acceptance path, verify stored rankings/reports/saved scenarios and record the actual target/evidence before reopening writes. A database restore, host switch or deployment still needs the owner's direction and its own verification.

The automated rehearsal reused the existing locked local Python environment and library paths. A clean-machine dependency installation and cloud service remain unverified. The package manifest identifies the exact files tested before the subsequent documentation changes.

## Outstanding gates

| Gate | Current status and consequence |
|---|---|
| Hosted deployment / §15.6 | Excluded by owner for now. No cloud preview, provider account or payment is needed to review this local candidate |
| D09/K01 hosted upload/export | Local limits pass. Real hosted request/body/response limits remain unverified; choose and test transport before deployment |
| A6/K06 real reset email | Local outbox and provider mock pass. Sender/domain setup and controlled owner-inbox delivery remain unverified |
| D12 and A4/A5 | Existing retention/pause implementation defaults are preserved; owner review of open policy items remains required before hosted release |
| Hosted identity/networking | TLS, Secure cookie forwarding, trusted client-address policy, host logs, backup/history expiry and deployed rollback remain unverified |
| Hosted CI | Check the [GitHub Actions run](https://github.com/AshrafAbid078/LeadRank/actions/workflows/ci.yml) for the specific commit. The evidence above covers local checks. |
| Wider accessibility/PDF/browser review | Chromium flows, keyboard/mobile checks, 200% text sizing and strict pypdf parsing ran. Other assistive technologies, browser engines and desktop PDF applications were not tested |
| Model limits | Existing calibration drift, selected outcome cohorts and lack of Bangladesh validation remain in the model card. Local workflow/load fixtures add no accuracy evidence |

The [portfolio frontend proposal](DESIGN.md#portfolio-walkthrough) is pending review. Deployment and email delivery remain deferred.
