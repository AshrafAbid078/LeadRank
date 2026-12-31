# System architecture

D2 design draft · [decisions](DECISIONS.md). P0 implements and verifies local connectivity. Hosted transport is a release milestone.

[Components](#components-and-boundaries) · [Database](#database) · [Transactions](#transaction-protocol) · [API](#http-api) · [Security](#security) · [Deployment](#deployment)

[Business rules](BUSINESS_RULES.md) define allowed actions and calculations. [Data contract](DATA_CONTRACT.md) defines file contents. This document describes how to store, transport and enforce those contracts.

## Components and boundaries

```mermaid
flowchart LR
    U[Owner or demo browser] -->|HTTPS and first party cookie| W[Next.js on Vercel]
    W -->|Restricted API proxy| A[FastAPI on Render]
    A -->|Owner scoped transactions| P[(Neon PostgreSQL)]
    A -->|Reset delivery over HTTPS| E[Email provider]
    T[Offline UCI experiment] -->|Reviewed versioned bundle| M[Model and reference summaries]
    M -->|Load one version at startup| A
```

| Boundary | Responsibility | Failure behaviour |
|---|---|---|
| Browser and Next.js | Forms, navigation, presentation, same-origin API forwarding and streaming downloads | Preserve safe form values. Never compute authoritative charges or expose provider credentials |
| FastAPI | Session and CSRF checks, authorization, validation, commands, inference and report queries | Return stable application errors with correlation IDs. Reject stale writes |
| PostgreSQL | Durable ownership, campaign state, immutable revisions, ledger constraints and serialization | Roll back conflicting mutations. Never leave a partially funded list |
| Offline training | Source checks, chronological comparisons, final run, artifact manifest and summaries | Keep failed versions out of serving. No production-to-training data path |
| Runtime model | Validate manifest, transform, score, map probabilities and explain lazily | Fail readiness on mismatch. Preserve earlier rankings when unavailable |

## Critical paths

**Import.** Authenticate before parsing. Stream through a bounded, verified ingress. Bind the normalized preview to owner, schema and revision. Keep file validation and cleanup consistent with [the upload contract](DATA_CONTRACT.md#lead-upload).

**Scoring.** Snapshot the accepted import and artifact digest. Score bounded chunks outside the campaign lock. Under lock recheck owner, state, revision and input count before atomically publishing ranks and the [monitoring snapshot](ML_DESIGN.md#monitoring). Discard stale work. Duplicate commands return the committed version or an in-progress conflict.

**Planning and outcomes.** Apply [the domain rules](BUSINESS_RULES.md) under the [transaction protocol](#transaction-protocol). Both entry methods use the same settlement operation. Resolve network ambiguity by reading committed results. Use one timestamped snapshot for each report.

**Inference.** Load one [versioned bundle](ML_DESIGN.md#serving-bundle-and-explanations). Authorize each lookup. A historical model mismatch leaves the stored score visible and its explanation unavailable. Bound inference concurrency on the single process. Check campaign expiry on access and purge expired data in bounded batches during API use.

## Database

Use opaque internal UUIDs, UTC event timestamps and campaign-local dates. [Wire units](#wire-names-and-units) also apply to storage. Use typed state and outcome values.

```mermaid
erDiagram
  USERS ||--o{ SESSIONS : owns
  USERS ||--o{ RESET_TOKENS : requests
  USERS ||--o{ CAMPAIGNS : manages
  CAMPAIGNS ||--o{ IMPORTS : receives
  IMPORTS ||--o{ LEADS : contains
  LEADS ||--o| PREDICTIONS : scores
  MODEL_VERSIONS ||--o{ PREDICTIONS : supplies
  CAMPAIGNS ||--o{ DAILY_LISTS : schedules
  DAILY_LISTS ||--|{ ATTEMPTS : assigns
  LEADS ||--o{ ATTEMPTS : receives
  ATTEMPTS ||--o{ OUTCOME_REVISIONS : records
  ATTEMPTS ||--|{ BUDGET_ENTRIES : funds
  USERS ||--o{ SCENARIOS : saves
  CAMPAIGNS ||--o{ MONITORING_SNAPSHOTS : measures
```

### Relations and keys

Every owned relation carries `owner_id` or is reachable only through a checked parent. Use composite parent keys including the campaign and owner for child references. A valid lead from another campaign must fail the database relationship check.

| Relation | Principal fields beyond ID and timestamps | Constraints and access paths |
|---|---|---|
| users | normalized email, password hash | Unique normalized email. Demo sessions do not create users |
| sessions | nullable owner, token digest, server-assigned role, created/last-seen/expiry times | Unique digest, owner and expiry indexes. Registered role requires an owner. Revocation deletes the row. CSRF is derived from the opaque session token |
| reset_tokens | owner, digest, expiry, consumed time | Unique digest, one atomic consume |
| campaigns | owner, settings from FR-01, state, revision, selected import, model, spent, reserved, completion reason and time | Owner/state index. Positive cost, capacity, duration, attempt cap. Budget check below |
| imports | campaign, status, schema version, preview expiry, counts, sanitized diagnostics | At most one accepted current import per campaign. No raw file |
| import_errors | import, owner, campaign, logical record, known column, code and correction hint | Composite import ownership and keyset pagination. No uploaded values |
| leads | campaign, import, anonymous ID, typed normalized features | Unique import and ID using bytewise collation. Eligible records only |
| model_versions | version, digest, manifest, reference summaries, model card | Immutable unique version and digest |
| predictions | campaign, lead, model, raw score, probability, rank | Unique campaign/lead and campaign/rank. Probability in [0,1], finite scores |
| daily_lists | campaign, local date, capacity snapshot, cost snapshot | Unique campaign/date |
| attempts | campaign, list, lead, slot, status, revision, effective outcome, occurred date, charge | Unique list/lead and list/slot. Partial uniqueness for one outstanding campaign/lead |
| outcome_revisions | attempt, revision, outcome, occurred date, actor, change time | Unique attempt/revision. Append only until retention expiry |
| budget_entries | campaign, attempt, revision, kind, reserved delta, spent delta | One entry per attempt/revision. Revision zero is reservation |
| command_receipts | owner, operation, request key, input digest, result reference, expiry | Unique owner/operation/key. No raw bodies |
| scenarios | owner, optional source reference, model version, settings, aggregate results | Owner/time index. No customer rows. Unlink on campaign removal |
| monitoring_snapshots | campaign, model, reference version, sample size, aggregate bins, measured time | Campaign/time index, no raw features |
| audit_logs | opaque actor and object references, event type, event time, request ID | Append-only for users. Time index. Exclude lead identifiers and secrets |

### Transaction protocol

Lock the owner-scoped campaign first, then the list or attempt, then related mutable records in stable key order. All mutations that can race with completion, scoring or deletion take the same parent lock. Recheck lifecycle and revisions after acquisition. Store a successful command receipt in the transaction. A key reused with a different input digest conflicts.

Post a reservation at revision zero. Convert each [settlement or correction](BUSINESS_RULES.md#settlement-and-correction) to one signed pair of reserved and spent deltas. Write a unique entry even for an effective outcome change with zero deltas. An unchanged replay writes nothing.

Enforce spent ≥ 0, reserved ≥ 0 and spent + reserved ≤ total on the campaign. Validate unique slot within the capacity snapshot and enforce cross-row capacity under the campaign lock. Reconcile counters to summed entries and pending holds to unresolved assignments after a race test. Abort the whole command on mismatch.

### Deletion and evolution

Delete lead-linked records, attempts, lists, receipts, diagnostics and ledger details together on campaign deletion or expiry. Retain only permitted aggregate summaries with explicit snapshot time. Preserve saved scenarios independently until owner deletion. Account deletion removes all owner data and revokes access. D12 covers audit unlinking. Test empty creation, upgrade from prior schema, ownership constraints, safe backfill and application rollback before destructive changes.

## HTTP API

All routes are relative to `/api/v1` behind the first-party proxy. Accounts and the P6 campaign/import/ranking operations are implemented locally. Daily calling, explanations, simulation, analytics and reports remain planned in their owning phases. For permitted transitions, validation and money see [the domain rules](BUSINESS_RULES.md). For lead and outcome formats see [the file contract](DATA_CONTRACT.md).

### Conventions

Use JSON except for multipart CSV uploads and streamed CSV/PDF downloads. IDs are opaque text. Use ISO local dates, UTC instants with offset, integer minor units for currency and full-precision JSON numbers for scores. Return campaign revision, local date and state with every campaign mutation. Collection responses include items and a nullable next cursor. Proposed page size 50, maximum 200. Bind cursors to owner, filters, version and stable sort key.

All non-public resources require a current server session. Derive owner from that session. Require origin validation and CSRF protection on unsafe methods, including sign-in flows. Use `If-Match` with current campaign revision for edits and transitions. Supply `Idempotency-Key` for retryable commands. Match an existing receipt before treating a repeated successful command as stale. Do not let a receipt bypass current authorization.

### Accounts and shared data

| Method and path | Input | Successful response |
|---|---|---|
| GET /health, GET /ready | Public probe | Liveness or dependency readiness only, 503 if unready |
| GET /auth/session | Browser context | Role, expiry and CSRF bootstrap. Anonymous state before login |
| POST /auth/signup | Email and password | 201 session summary and rotated cookie |
| POST /auth/signin | Email and password | 200 session summary and secure cookie |
| POST /auth/signout | Current session | 204 and revoke |
| POST /auth/forgot | Email | 202 neutral acknowledgement for any account |
| POST /auth/reset | Single-use token and new password | 204 revoke all old sessions |
| POST /auth/demo | No identity override | Restricted session with sample visibility |
| GET /account | Registered session, no owner override | Own ID, normalized email and creation time |
| DELETE /account | Fresh authentication and confirmation | 204 revoke and delete |
| GET /samples/leads.csv | Current schema | Anonymous sample with version |
| GET /models/{version} | Visible model version | Model card, quality, experiment and evaluation summaries |

### Campaign commands

Use `/campaigns/{id}` for C below. All references are owner-scoped. Demo access is limited to sample reads and unsaved simulation. An owner can read an archived record but cannot mutate its contents.

| Method and path | Request | Result |
|---|---|---|
| GET /campaigns | State, archived filter, cursor | Owner's summaries ordered by recent change and ID |
| POST /campaigns | FR-01 settings | 201 Draft with defaults resolved |
| GET C | Campaign ID | Current details, counts, totals, allowed actions and end boundary |
| PATCH C | Changed settings and revision | Updated Draft |
| DELETE C | Confirmation and revision | 204 delete campaign and personal children |
| POST C/duplicate | Optional new name | 201 settings-only Draft |
| POST C/imports | One lead CSV | Preview ID, schema, counts, exclusions, warnings, expiry |
| GET C/imports/{preview}/errors | Cursor | Sanitized row/column diagnostics |
| POST C/imports/{preview}/accept | Acknowledged counts and revision | Validated campaign with one current import |
| POST C/score | Current import and revision | Complete ranking summary with model version, eligible count and timestamp |
| POST C/transitions | Target state, revision and close reason if applicable | Updated state. Validation and scoring require their dedicated commands |
| GET C/ranking | Cursor and optional anonymous ID | Rank, ID, score, probability and version |
| GET C/leads/{lead} | Internal lead reference | Authorized feature summary, rank and effective history |
| GET C/leads/{lead}/explanation | Same version | SHAP baseline, contributions and scale or explicit unavailable reason |
| POST C/daily-lists | Server determines local date | 201 new list, 200 existing list or no-work reason |
| GET C/daily-lists/{date} | Local date and cursor | Slots, attempt IDs, revisions, status and totals |
| PUT C/attempts/{attempt}/outcome | Outcome code, occurred_on, revision | Accepted or unchanged, effective revision, charge difference and totals |
| POST C/outcomes/import | Outcome CSV | Accepted, unchanged and rejected row results with counts and reasons |
| POST C/simulate | Capacity, budget, cost, days and value | Unsaved scenario, assumptions, reach, expected and financial totals |
| POST C/scenarios | Name, inputs and ranking version | 201 server-calculated snapshot |
| GET /scenarios, GET /scenarios/{id}, DELETE /scenarios/{id} | Owner and optional cursor | List, saved snapshot or 204 delete |
| GET /dashboard | Optional date filter | Owner totals with denominators and as-of time |
| GET C/monitoring | Campaign scope | Drift, reference IDs, coverage, conversion and warnings |
| GET C/exports/{kind} | ranking.csv, daily.csv with date, report.csv or report.pdf | Streamed attachment with safe filename and audited access |

### Wire names and units

For FR-01 use `name`, `budget_minor`, `cost_per_call_minor`, `daily_capacity`, `start_date`, `duration_days`, `time_zone`, `value_per_subscription_minor`, `charge_failed_calls`, `retry_interval_days` and `max_attempts`. Apply the defaults in [campaign rules](BUSINESS_RULES.md) only when omitted. In particular, preserve an explicit false charging flag. A scenario overrides exactly the three money values, daily capacity and duration.

Return `reserved_minor`, `spent_minor` and `remaining_minor` on the same revision as the total. Under D05, a budget of 100 BDT travels as 10,000 minor units. A charge difference of −2,000 means a refund of 20 BDT. The client must never submit derived balances. Use `expected_subscriptions` for the fractional forecast and `observed_subscriptions` for the integer count of distinct final positives.

P6 campaign names contain 1–120 trimmed characters without ASCII control characters. Money is a strict integer between zero and the JSON safe-integer ceiling, with positive call cost. Capacity, duration, retry interval and attempts are positive 32-bit integers. The exclusive end must fit the supported calendar. Validate IANA zones with the pinned tzdata package. Omitted charging defaults to true and an explicit false remains false.

Campaign-summary timestamps are normalized to UTC ISO text with an explicit `+00:00` offset before the first response and receipt storage. This keeps an exact replay identical across database time zones and response serialization paths. Campaign-local dates remain date-only strings.

For P6, send numeric `If-Match` on settings changes, upload, acceptance, scoring, transitions and deletion. JSON create, duplicate, accept, score and transition commands also require a UUID `Idempotency-Key`. Acceptance sends `{counts: {total, eligible, duplicate, invalid, restricted}}`, score sends `{}`, and deletion sends `{confirmation: "DELETE"}`. PATCH accepts only settings fields. A key replay returns the committed summary for 24 hours after current ownership checks. A different body or revision with that key returns 409. Client retries retain the key for the same unresolved command and never automatically replay a mutation. Expired receipts are purged in batches of at most 500 during command use.

P6 locks the owner row with KEY SHARE before locking a campaign, coordinating with account deletion. Owned import/lead/prediction joins use composite campaign/owner keys. Scoring reads at most 50,001 rows as an integrity check, computes in chunks of 1,000 outside the parent lock, then rechecks state, import and revision under lock before publishing the complete ranking in one transaction. A return to Draft or deletion during computation prevents publication. One process-wide scoring slot rejects overlap with 429.

List, ranking and diagnostics pages default to 50, maximum 200. Cursors bind owner, resource, revision where relevant and filters. Ranking search uses an exact case-sensitive `customer_id`. The ranking download holds a shared parent lock and a server cursor, emitting at most 500 records per batch. Fixed filenames, sanitized text fields and numeric outputs preserve the export boundary. The P6 workspace supports Draft, Validated, Scored and Draft-to-Archived actions. Activation and post-activation actions extend in P7.

### Errors and reconciliation

Return stable code, safe message, request ID and optional field errors or current revision. Use 400 for unreadable input, 401 for expired sessions, 403 for demo/CSRF denial, 404 for unavailable or foreign objects, 409 for state, version, duplicate-key conflict or budget shortfall, 413 for size, 415 for media type, 422 for semantic validation, 429 for throttling and 503 for unavailable dependencies. Never return internal traces.

Example recovery — after a timeout generating a list, read today's list. If absent, repeat with the same key. If a correction returns 409, fetch current attempt and totals before presenting a fresh confirmation. A syntactically valid bulk request returns per-row outcomes even when some rows fail. A structural error produces no writes.

## Security

### Trust boundaries

| Risk | Planned control | Expected evidence |
|---|---|---|
| SEC-01 · password disclosure | Argon2id with library-generated salts. Benchmark parameters against host memory, cap concurrent verification and keep passwords out of logs | Stored hash format and successful verification with wrong-password rejection |
| SEC-02 · account recovery misuse | Random opaque token, database digest, short expiry and atomic single use. Use a configured HTTPS origin and email API. Neutral acknowledgement regardless of account | Same public response, expiry and concurrent redemption tests, every previous session revoked |
| SEC-03 · stolen or forged requests | Rotated server session on sign-in, server expiry and revocation. Host-only Secure, HttpOnly, SameSite cookie. Bind CSRF to session and check request origin for unsafe methods | Cookie attributes, rejected foreign origin and missing token, logout invalidation |
| SEC-04 · cross-owner access | Derive owner from session for every lookup, mutation, nested join, receipt, export and cached result. Use composite constraints | Two owners cannot exchange object references or inference results |
| SEC-05 · resource abuse | Bounded single-process rate controls on sign-in, reset, upload and scoring. Limit concurrent expensive jobs. Trust forwarding headers only from the configured proxy | 429 with retry guidance, recovery after window and documented restart limitation |
| SEC-06 · unsafe file processing | Auth first, type and byte limits, bounded decoding and row counters. Never use names as paths. Drop raw buffers on every outcome | Boundary fixtures and cleanup after failure or disconnect |
| SEC-07 · spreadsheet formulas | Escape dangerous text before CSV serialization, covering leading controls and whitespace. Apply to headers and free text | Safe round trip in a spreadsheet reader while preserving genuine numeric data |
| SEC-08 · demo writes | Server allowlist of sample reads and unsaved simulations. No owner queries, exports of private data, saves or updates | Direct service requests denied with no persisted changes |

### Additional safeguards

Pin deployment origins and proxy destinations. Do not expose a generic forwarding endpoint. Validate session and scope in FastAPI even when reached outside the normal frontend. Keep private responses out of shared caches. A direct file transfer exception under D09 must be short-lived, one-use, owner-bound and limited to one campaign and file size. Verify expiry and replay denial before use.

P5 uses 20-minute, single-use reset tokens, an eight-hour registered-session absolute limit and a 30-minute idle limit. Anonymous and demo sessions expire absolutely after 30 minutes. Sign-in, sign-up and demo entry rotate the session. Reset revokes every session for that account. Passwords contain 12–128 characters. Argon2id uses 19,456 KiB, two passes and one lane with at most two concurrent hash/verify operations. These are local implementation settings. Host resource verification remains a deployment gate.

Use host-only `leadrank_session` cookies with HttpOnly, SameSite=Lax and Secure. Only explicitly permitted local HTTP origins may disable Secure. Unsafe account operations require the session-bound `X-CSRF-Token` and an exact allowed Origin. The browser first obtains session metadata from `GET /auth/session`. Authentication bodies are limited to 8,192 bytes before validation. Private responses, including validation and size failures, use no-store. Error responses contain a stable `code`, safe `detail` and server-generated `request_id`, also returned as `X-Request-ID`.

Single-process, per-socket-address authentication limits use 60-second windows. Bootstrap allows 60 requests, sign-in and demo entry allow 10 each, and signup, forgot, reset and account deletion allow 5 each. P6 additionally allows 10 uploads and 5 score commands per registered owner per 60-second window, plus the single scoring slot. The limiter holds at most 10,000 keys and returns 429 with Retry-After. Restart clears counters. The application does not trust client-supplied forwarding headers. A deployed proxy needs an explicitly reviewed address policy.

Never log reset URLs, tokens, request bodies, raw feature vectors or customer IDs. Use a configured origin for reset links and keep the token in the URL fragment, which the form clears on opening. Delivery runs after the neutral HTTP acknowledgement. The local outbox is available only with insecure local cookies. The HTTPS Resend adapter permits the configured owner recipient under A6. Provider delivery and domain verification remain unverified. Background delivery is in-process and can be lost on restart. The user can request another link.

Keep email service keys, database URLs and signing material in the host's secret store. Separate environments. Allow only reviewed, digest-verified model bundles.

### Retention and audit

- Record sign-in, upload, scoring, transitions, corrections, exports and deletions with opaque actor, action, internal object reference, time and request ID. Avoid customer identifiers. Keep business revision details in owner data, separate from sanitized audit.
- Discard raw files immediately after parsing. Expire rejected previews promptly. Delete leads, predictions and outcomes on deletion or 90 days after completion. Archive does not reset that clock. Purge audit events after 180 days. Saved simulations last until deletion. Verify D12 with the owner.
- Enforce access expiry on reads. Run bounded cleanup on API use. Host history follows its own expiry. Account deletion revokes sessions and removes owned data. Explain any retained de-identified audit record before confirmation.

P5 stores signup, signin, signout, reset request, completed reset and deletion audit actions with UUID actor references and database UTC timestamps. Account deletion clears actor and object links before cascading removal of its sessions and reset tokens. A fresh session bootstrap purges at most 500 expired sessions, 500 expired reset tokens and 500 audit events older than 180 days. D12 remains an owner-review item before release. Campaign retention, object audit references and request-ID correlation in stored audit events extend in their owning phases.

The initial identity migration is additive relative to P4. An application rollback can leave these tables in place. Its destructive downgrade is exercised only in an isolated disposable schema and must not be used on live accounts without an owner-approved recovery plan.

### Incident response

For an ownership or secret incident, contain affected access, revoke relevant sessions or credentials, preserve sanitized evidence and determine affected scope. Restore only after regression checks and owner review. For suspicious ingestion, discard raw content and retain counts and a request reference. Treat any real bank pilot as a separate governance decision.

## Deployment

### Environments

| Surface | Configuration to supply later | Readiness evidence |
|---|---|---|
| Local and CI | Isolated PostgreSQL, throwaway accounts, synthetic inputs and pinned dependencies | Repeatable migrations and test reset |
| Vercel frontend | Public app origin, private API destination, fixed proxy routes and cookie forwarding | Browser health check through the deployed origin, secure session round trip |
| Render API | Database connection, trusted origin, session secrets, model version and digest, resource limits, email configuration | Ready only after schema and bundle checks for scoring releases |
| Neon database | Separate environment, migration credentials and limited runtime role | Transaction rollback and ownership tests on the selected connection mode |
| HTTPS email provider | Server-side key, sender identity, reset origin, delivery policy | Owner-only reset test until domain verification |

Do not copy production credentials into previews. Keep training dependencies and raw training records off the runtime. P0 readiness checks the database before a model exists. P4 onward also verifies the designated bundle. An unhealthy dependency fails readiness without leaking internal details.

### Deployment sequence

1. **P0.** Verify browser → Next.js proxy → FastAPI → local PostgreSQL. The proxy forwards the two versioned probes. Liveness confirms the API can respond. Readiness queries PostgreSQL and returns 503 when the database cannot be reached.
2. **P4.** Verify the immutable artifact, runtime dependency lock, compatible schema, positive class order and fixed-input parity. Load one model. Measure peak memory with scoring and an on-demand explanation. Compare to actual host limits before authorizing promotion.
3. **P5–P9.** Verify cookie forwarding, CSRF, trusted origin, owner separation, A6 delivery, demo restrictions, export streaming and local campaign date. Run migration and reconciliation tests on a separate database.
4. **P10.** Record commit, schema, artifact, environment and prior known-good versions. Apply compatible migrations, verify readiness, deploy API then compatible frontend. Under D09, exercise a 10 MB multipart file and large export through the real hosted ingress. The default [Vercel Functions request limit](https://vercel.com/docs/functions/limitations) is 4.5 MB. Resolve hosted transport before release. Run the acceptance path with synthetic data and capture evidence from [the test plan](TEST_PLAN.md).

### Performance and failure handling

Measure warm 10,000-row score command from request to committed ranking response against the 60-second target. Report parsing, transformation, inference, database writes, export time and first access after idle separately. Repeat warm runs and report individual times, median and worst case. Exercise 50,000 rows within the file ceiling for correctness and memory. Document the [Render free instance idle behaviour](https://render.com/docs/free) applicable on the test date.

Stop rollout on failed readiness, incompatible model, cross-owner access, duplicate charges, missing ranks or unbounded memory. Disable affected operations, restore compatible application and model versions, then verify stored rankings and reconcile the ledger. Prefer backward-compatible migrations. Do not restore an older database over newer outcomes without an explicit recovery plan and authorization. Record any unverified release gate.

### Continuous integration

GitHub Actions should run locked lint, type and contract checks, isolated PostgreSQL migrations and Pytest suites, followed by Playwright smoke tests. Use synthetic model fixtures for parity. Routine CI must never receive holdout labels. Separate untrusted pull requests from credentialed releases. Record compatible versions, redact logs and retain only safe evidence. Require [the release checks](TEST_PLAN.md#release-gate) before promotion.
