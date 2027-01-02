# System architecture

The runtime uses a first-party Next.js proxy, a FastAPI service and PostgreSQL. The [deployment targets](#deployment) remain separate from the verified local environment. See [decisions](DECISIONS.md) for open policy choices.

[Components](#components-and-boundaries) · [Database](#database) · [Transactions](#transaction-protocol) · [API](#http-api) · [Security](#security) · [Deployment](#deployment)

[Business rules](BUSINESS_RULES.md) define allowed actions and calculations. [Data contract](DATA_CONTRACT.md) defines file contents. This document describes how to store, transport and enforce those contracts.

## Components and boundaries

```mermaid
flowchart LR
    U[Owner or demo browser] -->|Same-origin session| W[Next.js]
    W -->|Restricted API proxy| A[FastAPI]
    A -->|Owner scoped transactions| P[(PostgreSQL)]
    A -.->|Optional reset delivery| E[Local outbox or HTTPS adapter]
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

**Scoring.** Check the accepted import against the loaded model version and schema. Score bounded chunks outside the campaign lock. Under lock recheck owner, state, revision and input count before atomically publishing ranks and the [monitoring snapshot](ML_DESIGN.md#monitoring). Discard stale work. Duplicate commands return the committed version or an in-progress conflict.

**Planning and outcomes.** Apply [the domain rules](BUSINESS_RULES.md) under the [transaction protocol](#transaction-protocol). Both entry methods use the same settlement operation. Resolve network ambiguity by reading committed results. Use one timestamped snapshot for each report.

**Inference.** Load one [versioned bundle](ML_DESIGN.md#serving-bundle-and-explanations). Authorize each lookup. A historical model mismatch leaves the stored score visible and its explanation unavailable. Bound inference concurrency on the single process. Check campaign expiry on access and purge expired data in bounded batches during API use.

## Database

The [Alembic migrations](../backend/migrations/versions) define the storage schema. Campaigns, leads and assignments use UUIDs. Store event timestamps in UTC, campaign dates in the local calendar and monetary balances in integer paisa. Predictions store the model version. The separate [serving bundle](ML_DESIGN.md#serving-bundle-and-explanations) contains the manifest, reference distributions and model documents.

```mermaid
erDiagram
  USERS |o--o{ SESSIONS : owns
  USERS ||--o{ RESET_TOKENS : requests
  USERS ||--o{ CAMPAIGNS : manages
  CAMPAIGNS ||--o{ IMPORTS : receives
  IMPORTS ||--o{ LEADS : contains
  LEADS ||--o| PREDICTIONS : scores
  IMPORTS ||--o{ IMPORT_ERRORS : diagnoses
  LEADS ||--o| LEAD_CALL_STATE : tracks
  CAMPAIGNS ||--o{ DAILY_LISTS : schedules
  DAILY_LISTS ||--o{ ATTEMPTS : assigns
  LEADS ||--o{ ATTEMPTS : receives
  ATTEMPTS ||--o{ OUTCOME_REVISIONS : records
  ATTEMPTS ||--|{ BUDGET_ENTRIES : funds
  USERS ||--o{ SCENARIOS : saves
  USERS ||--o{ COMMAND_RECEIPTS : retains
  USERS |o--o{ AUDIT_LOGS : performs
  IMPORTS ||--o| MONITORING_SNAPSHOTS : measures
  CAMPAIGNS ||--o{ REPORT_SNAPSHOTS : captures
  CAMPAIGNS ||--o{ OUTCOME_IMPORTS : receives
  OUTCOME_IMPORTS ||--o{ OUTCOME_IMPORT_ROWS : contains
```

### Relations and keys

Every owned relation carries `owner_id` or is reachable only through a checked parent. Use composite parent keys including the campaign and owner for child references. A valid lead from another campaign must fail the database relationship check.

| Relation | Principal fields beyond ID and timestamps | Constraints and access paths |
|---|---|---|
| users | normalized email, password hash | Unique normalized email. Demo sessions do not create users |
| sessions | nullable owner, token digest, server-assigned role, created/last-seen/expiry times | Unique digest, owner and expiry indexes. Registered role requires an owner. Revocation deletes the row. CSRF is derived from the opaque session token |
| reset_tokens | owner, digest, expiry, consumed time | Unique digest, one atomic consume |
| campaigns | owner, settings from FR-01, state, revision, selected import, model, spent, reserved, completion reason and time | Owner and recency index. Positive cost, capacity, duration, attempt cap. Budget check below |
| imports | campaign, status, schema version, preview expiry, counts, sanitized diagnostics | At most one accepted current import per campaign. No raw file |
| import_errors | import, owner, campaign, logical record, known column, code and correction hint | Composite import ownership and keyset pagination. No uploaded values |
| leads | campaign, import, anonymous ID, typed normalized features | Unique import and ID using bytewise collation. Eligible records only |
| predictions | campaign, lead, model, raw score, probability, rank | Unique campaign/lead and campaign/rank. Probability in [0,1], finite scores |
| daily_lists | campaign, local date, capacity snapshot, cost snapshot | Unique campaign/date |
| attempts | campaign, list, lead, slot, status, revision, effective outcome, occurred date, charge | Unique list/lead and list/slot. Partial uniqueness for one outstanding campaign/lead |
| lead_call_state | campaign/owner/lead, consumed attempts, latest actual outcome/date, terminal flag, outstanding/latest assignment, history warning | Rebuilt from effective history after settlement/correction. Composite ownership links to leads and attempts |
| outcome_revisions | attempt, revision, outcome, occurred date, charge, change time | Unique attempt/revision. Append only until retention expiry |
| budget_entries | campaign, attempt, revision, kind, reserved delta, spent delta | One entry per attempt/revision. Revision zero is reservation |
| command_receipts | owner, operation, request key, input digest, result, expiry | Unique owner/operation/key. No raw bodies |
| outcome_imports and outcome_import_rows | owner/campaign, request key, file digest, logical record, normalized pending command and safe result | Unique campaign/request key and import/record. Row result commits atomically with its settlement. Completed rows discard payload |
| scenarios | owner, optional source reference, model version, settings, aggregate results | Owner/time index. No customer rows. Unlink on campaign removal |
| monitoring_snapshots | campaign, owner, import, model version, aggregate payload, measurement time | One per campaign. Removed with its source import |
| report_snapshots | campaign, owner, creation time, pinned payload | Indexed by campaign, owner, creation time and ID. Removed with the campaign |
| audit_logs | opaque actor and object references, event type, event time, request ID | Append-only for users. Time index. Exclude lead identifiers and secrets |

### Transaction protocol

Coordinate with account deletion by locking the owner before the campaign. Then lock the list or attempt and related mutable records in stable key order. All mutations that can race with completion, scoring or deletion take the same parent lock. Recheck lifecycle and revisions after acquisition. Store a successful command receipt in the transaction. A key reused with a different input digest conflicts.

Post a reservation at revision zero. Convert each [settlement or correction](BUSINESS_RULES.md#settlement-and-correction) to one signed pair of reserved and spent deltas. Write a unique entry even for an effective outcome change with zero deltas. An unchanged replay writes nothing.

Enforce spent ≥ 0, reserved ≥ 0 and spent + reserved ≤ total on the campaign. Validate unique slot within the capacity snapshot and enforce cross-row capacity under the campaign lock. Reconcile counters to summed entries and pending holds to unresolved assignments after a race test. Abort the whole command on mismatch.

### Deletion and evolution

Campaign deletion cascades to dependent imports, assignments, reports and ledger records. Expiry denies access immediately and removes dependent data in [bounded batches](#p10-local-release-implementation). A saved scenario survives loss of its source until deleted explicitly or through account deletion. D12 governs audit unlinking. Verify backfills and downgrade guards in an isolated schema.

## HTTP API

The first-party proxy exposes a fixed allowlist of routes. The [domain rules](BUSINESS_RULES.md) govern transitions and money. The [data contract](DATA_CONTRACT.md) defines inputs and exports.

### Conventions

Paths below are relative to `/api/v1`. See the [router registration](../backend/app/main.py) for the runtime API.

Use JSON except for multipart CSV uploads and streamed CSV/PDF downloads. IDs are opaque text. Use ISO local dates, UTC instants with offset, integer minor units for currency and full-precision JSON numbers for scores. Return campaign revision, local date and state with every campaign mutation. Collection responses include items and a nullable next cursor. Default page size 50, maximum 200. Bind cursors to owner, filters, version and stable sort key.

All non-public resources require a current server session. Derive owner from that session. Require origin validation and CSRF protection on unsafe methods, including sign-in flows. Use `If-Match` with current campaign revision for edits and transitions. Supply `Idempotency-Key` for retryable commands. Match an existing receipt before treating a repeated successful command as stale. Do not let a receipt bypass current authorization.

### Accounts and shared data

| Method and path | Input | Successful response |
|---|---|---|
| GET /health | Public probe | API liveness |
| GET /ready | Public probe | Database, schema and model readiness. Returns 503 when unready |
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
| GET /models | Current model | Verified evaluation aggregates, global SHAP and document availability |
| GET /models/{version}/documents/{kind} | Version and document kind | Matching document and digest |

### Campaign commands

Use `/campaigns/{campaign}` for C below. All references are owner-scoped. Demo access is limited to sample reads and unsaved simulation. An owner can read an archived record but cannot mutate its contents.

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
| GET C/daily-lists/{day} | Local date and cursor | Slots, attempt IDs, revisions, status and totals |
| GET C/ledger | Campaign and pagination | Budget movements and reconciliation |
| GET C/attempts/{attempt}/history | Assignment | Effective outcome and revision history |
| GET C/outcomes/template.csv | List date | Editable outcome template with assignment revisions |
| PUT C/attempts/{attempt}/outcome | Outcome code, occurred_on, revision | Accepted or unchanged, effective revision, charge difference and totals |
| POST C/outcomes/import | Outcome CSV | Accepted, unchanged and rejected row results with counts and reasons |
| GET C/outcomes/imports/{batch} | Batch and pagination | Processing status and sanitized results |
| POST C/outcomes/imports/{batch}/process | Start record | Results for the requested range |
| POST C/simulate | One or two plans with capacity, budget, cost, days and value | Unsaved estimates for one source ranking |
| GET C/estimates | Owner and locked campaign | As-of population counts, observed subscriptions and pending probability sum under FR-19/D08 |
| POST C/scenarios | Name, inputs and ranking version | 201 server-calculated snapshot |
| GET /scenarios | Owner and optional cursor | Saved scenario list |
| GET /scenarios/{identity} | Saved scenario ID | Immutable scenario |
| DELETE /scenarios/{identity} | Saved scenario ID | 204 delete |
| GET /dashboard | Optional date filter | Owner totals with denominators and as-of time |
| GET C/monitoring | Campaign scope | Drift, reference IDs, coverage, conversion and warnings |
| POST C/reports | Empty JSON object and idempotency key | 201 immutable report |
| GET C/reports | Cursor | Report history |
| GET C/reports/{identity} | Report ID | Pinned aggregate snapshot |
| GET C/exports/ranking.csv | Campaign | Full ranked CSV |
| GET C/exports/daily.csv | List date | Assignment CSV |
| GET C/exports/report.{kind} | `report_id` and format (csv or pdf) | Pinned report attachment |

### Wire names and units

P8 implements `POST C/simulate` as `{scenarios: [inputsA, inputsB]}` with one or two strict input objects. It returns the source `model_version`, `ranking_revision`, assumptions and server-calculated input/result pairs. Both pairs are computed while holding the owner-scoped campaign lock. Simulation is allowed for a demo session with CSRF; saving requires a registered owner. `POST C/scenarios` requires `name`, `inputs`, `model_version`, `ranking_revision` and a UUID idempotency key. A source mismatch rejects with 409. Receipt replay returns the existing immutable snapshot and refuses a deleted snapshot.

Scenario input money remains safe-range integer paisa. Result money and fractional expected subscriptions are decimal strings, preserving precision above JavaScript's integer ceiling. The client formats monetary strings with BigInt. No customer IDs, features, probabilities per customer or outcome rows enter a saved result. `GET /scenarios` uses owner-bound `(created_at,id)` pagination with a maximum page of 200. Detail/delete also bind owner and ID. All scenario responses are private/no-store.

`GET C/leads/{lead}` and its `/explanation` alias return an owned, pinned prediction and feature inputs. The matching loaded bundle supplies grouped additive influences only after raw-score, probability and reconstruction checks at tolerance 1e-10. A missing, mismatched or unverifiable bundle returns an explicit unavailable explanation while preserving stored detail. The response declares Subscribed class and raw-log-odds scale, never calibrated percentage-point attribution.

Migration `0004_scenarios` adds owner-cascaded aggregate snapshots. Its composite campaign/owner FK nulls only the campaign reference on source deletion; account deletion removes the snapshot. Downgrade refuses nonempty snapshots. Keep the additive schema for application rollback. [Retention enforcement](#p10-local-release-implementation) applies to source campaigns. The population definitions for `GET C/estimates` live in [the estimates rules](BUSINESS_RULES.md#estimates).

For FR-01 use `name`, `budget_minor`, `cost_per_call_minor`, `daily_capacity`, `start_date`, `duration_days`, `time_zone`, `value_per_subscription_minor`, `charge_failed_calls`, `retry_interval_days` and `max_attempts`. Apply the defaults in [campaign rules](BUSINESS_RULES.md) only when omitted. In particular, preserve an explicit false charging flag. A scenario overrides exactly the three money values, daily capacity and duration.

Return `reserved_minor`, `spent_minor` and `remaining_minor` on the same revision as the total. Under D05, a budget of 100 BDT travels as 10,000 minor units. A charge difference of −2,000 means a refund of 20 BDT. The client must never submit derived balances. Use `expected_subscriptions` for the fractional forecast and `observed_subscriptions` for the integer count of distinct final positives.

P6 campaign names contain 1–120 trimmed characters without ASCII control characters. Money is a strict integer between zero and the JSON safe-integer ceiling, with positive call cost. Capacity, duration, retry interval and attempts are positive 32-bit integers. The exclusive end must fit the supported calendar. Validate IANA zones with the pinned tzdata package. Omitted charging defaults to true and an explicit false remains false.

Campaign-summary timestamps are normalized to UTC ISO text with an explicit `+00:00` offset before the first response and receipt storage. This keeps an exact replay identical across database time zones and response serialization paths. Campaign-local dates remain date-only strings.

For P6, send numeric `If-Match` on settings changes, upload, acceptance, scoring, transitions and deletion. JSON create, duplicate, accept, score and transition commands also require a UUID `Idempotency-Key`. Acceptance sends `{counts: {total, eligible, duplicate, invalid, restricted}}`, score sends `{}`, and deletion sends `{confirmation: "DELETE"}`. PATCH accepts only settings fields. A key replay returns the committed summary for 24 hours after current ownership checks. A different body or revision with that key returns 409. Client retries retain the key for the same unresolved command and never automatically replay a mutation. Expired receipts are purged in batches of at most 500 during command use.

The owner lock uses `FOR KEY SHARE` for campaign operations. Owned import/lead/prediction joins use composite campaign/owner keys. Scoring reads at most 50,001 rows as an integrity check, computes in chunks of 1,000 outside the parent lock, then rechecks state, import and revision under lock before publishing the complete ranking in one transaction. A return to Draft or deletion during computation prevents publication. One process-wide scoring slot rejects overlap with 429.

List, ranking and diagnostics pages default to 50, maximum 200. Cursors bind owner, resource, revision where relevant and filters. Ranking search uses an exact case-sensitive `customer_id`. The ranking download holds a shared parent lock and a server cursor, emitting at most 500 records per batch. Fixed filenames, sanitized text fields and numeric outputs preserve the export boundary. The workspace supports Draft, Validated, Scored and Draft-to-Archived actions.

P7 adds `Active`, `Paused`, `Completed` and completed-to-archived transitions. Activation freezes the existing accepted ranking and initializes per-lead calling projections. Store activation/completion UTC timestamps and a stable completion-reason code. Resolve the campaign-local date after acquiring the parent lock. An automatic close commits even when a requested mutation is rejected; a nested savepoint rolls back only the rejected command. Completion never reopens automatically. Ranking reads and exports remain available after activation and completion.

Daily generation sends `{}` with a UUID `Idempotency-Key`. The server chooses the local date, serializes on the campaign and enforces the unique campaign/date list. It returns 201 for a new list and 200 for an existing list or a no-work result. A retry may return an already committed list after pause/completion, without creating calls or holds. Each assignment stores its list-date/slot, sequence-at-listing and call-cost snapshot. Write its revision-zero reservation entry, projection reference and campaign reserved counter in the same transaction. There is no scheduler or refill command.

`PUT C/attempts/{attempt}/outcome` accepts `outcome`, `occurred_on` and the attempt's current `revision`, with CSRF and an idempotency key. It does not use the campaign revision, so recording a different attempt does not make an otherwise valid edit stale. Lock campaign then attempt. Update the effective attempt, append one outcome revision and signed ledger entry, rebuild that lead's projection, adjust counters and re-evaluate closure atomically. The owner's historical-correction policy is defined in [business rules](BUSINESS_RULES.md#settlement-and-correction); representations expose `history_warning`, `used_attempts` and immutable `attempt_sequence` separately. An identical current outcome/date is unchanged. A stale conflicting edit is 409.

`GET C/daily-lists/{date}` returns a nullable list header, authoritative campaign balances/local date, at most 200 assignments, the next feasible work date and a scoped cursor. `GET C/attempts/{attempt}/history` paginates by `after_revision`. `GET C/ledger` returns at most 200 signed entries and compares both campaign counters with ledger sums and pending holds. `GET C/exports/daily.csv?date=...` streams the pinned ranking and assignment fields. `GET C/outcomes/template.csv?date=...` supplies the four-column import format with current revisions and blank pending outcomes.

`POST C/outcomes/import` authenticates before reading one multipart CSV. It validates the full structure, binds its digest to a UUID idempotency key, persists normalized pending records and processes the first 200 logical records. `POST C/outcomes/imports/{id}/process` takes `{start_record}` and processes only that explicit range of at most 200 records. Each row has its own database transaction and result; replaying a range skips committed rows and cannot consume a later range. `GET C/outcomes/imports/{id}` provides paginated safe results, aggregate status counts and `next_pending_record`. The browser keeps the import ID in its URL and requires an explicit continuation or retry after ambiguity. No background worker is required.

Migration `0003_calling` is additive over P6. It uses composite ownership, one-pending-attempt and one-attempt/revision ledger constraints. Its downgrade rejects existing activation/calling/import history. For an application rollback retain the newer schema and historical data; destructive recovery requires an owner-approved plan. The P6/P7 app/schema combination and full deployed rollback remain release checks.

### Errors and reconciliation

Return stable code, safe message, request ID and optional field errors or current revision. Use 400 for unreadable input, 401 for expired sessions, 403 for demo/CSRF denial, 404 for unavailable or foreign objects, 409 for state, version, duplicate-key conflict or budget shortfall, 410 for expired previews or campaign data, 413 for size, 415 for media type, 422 for semantic validation, 429 for throttling and 503 for unavailable dependencies. Never return internal traces.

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

Single-process limits use 60-second windows. Session reads have a 600-per-socket-IP outer cap, 120 per registered owner and 60 per IP for anonymous/demo reads or new bootstrap sessions. This keeps signed-in owners from sharing a small proxy-IP allowance. Sign-in and demo entry allow 10 per IP each; signup, forgot, reset and account deletion allow 5 each. Lead upload allows 10 and scoring 5 per registered owner, plus the single scoring slot. P7 outcome-file upload allows 5 per owner. The limiter holds at most 10,000 keys and returns 429 with Retry-After. Restart clears counters. The application does not trust client-supplied forwarding headers. A deployed proxy needs an explicitly reviewed address policy.

Never log reset URLs, tokens, request bodies, raw feature vectors or customer IDs. Use a configured origin for reset links and keep the token in the URL fragment, which the form clears on opening. Delivery runs after the neutral HTTP acknowledgement. The local outbox is available only with insecure local cookies. The HTTPS Resend adapter permits the configured owner recipient under A6. Provider delivery and domain verification remain unverified. Background delivery is in-process and can be lost on restart. The user can request another link.

Keep email service keys, database URLs and signing material in the host's secret store. Separate environments. Allow only reviewed, digest-verified model bundles.

### Retention and audit

- Record sign-in, upload, scoring, transitions, corrections, exports and deletions with opaque actor, action, internal object reference, time and request ID. Avoid customer identifiers. Keep business revision details in owner data, separate from sanitized audit.
- Discard raw files immediately after parsing. Expire rejected previews promptly. Delete leads, predictions and outcomes on deletion or 90 days after completion. Archive does not reset that clock. Purge audit events after 180 days. Saved simulations last until deletion. Verify D12 with the owner.
- Enforce access expiry on reads. Run bounded cleanup on API use. Host history follows its own expiry. Account deletion revokes sessions and removes owned data. Explain any retained de-identified audit record before confirmation.

P5 stores signup, signin, signout, reset request, completed reset and deletion audit actions with UUID actor references. Account deletion clears actor and object links before cascading removal of its sessions and reset tokens. P10 adds request-clock timestamps, stored request-ID correlation and cleanup during authenticated API use as well as anonymous bootstrap. D12 remains an owner-review item before hosted release. See the [P10 implementation](#p10-local-release-implementation) for campaign cleanup and lock ordering.

The initial identity migration is additive relative to P4. An application rollback can leave these tables in place. Its destructive downgrade is exercised only in an isolated disposable schema and must not be used on live accounts without an owner-approved recovery plan.

### Incident response

For an ownership or secret incident, contain affected access, revoke relevant sessions or credentials, preserve sanitized evidence and determine affected scope. Restore only after regression checks and owner review. For suspicious ingestion, discard raw content and retain counts and a request reference. Treat any real bank pilot as a separate governance decision.

## Deployment

### Environments

| Surface | Required configuration | Readiness evidence |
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
4. **P10.** Record commit, schema, artifact, environment and prior known-good versions. Apply compatible migrations, verify readiness, deploy API then compatible frontend. Under D09, exercise a 10 MB multipart file and large export through the real hosted ingress. Check the [provider limits](https://vercel.com/docs/functions/limitations) for the selected routing path, including the multipart envelope. Resolve hosted transport before release. Run the acceptance path with synthetic data and capture evidence from [the test plan](TEST_PLAN.md).

### Performance and failure handling

Measure warm 10,000-row score command from request to committed ranking response against the 60-second target. Report parsing, transformation, inference, database writes, export time and first access after idle separately. Repeat warm runs and report individual times, median and worst case. Exercise 50,000 rows within the file ceiling for correctness and memory. Document the [Render free instance idle behaviour](https://render.com/docs/free) applicable on the test date.

Stop rollout on failed readiness, incompatible model, cross-owner access, duplicate charges, missing ranks or unbounded memory. Disable affected operations, restore compatible application and model versions, then verify stored rankings and reconcile the ledger. Prefer backward-compatible migrations. Do not restore an older database over newer outcomes without an explicit recovery plan and authorization. Record any unverified release gate.

### Continuous integration

The [CI workflow](../.github/workflows/ci.yml) runs separate backend, ML, shared and frontend jobs. It checks locked environments, types, migrations, Pytest suites, the frontend build and Chromium journeys. Use synthetic model fixtures for parity. Routine CI must never receive holdout labels. Separate untrusted pull requests from credentialed releases. Record compatible versions, redact logs and retain only safe evidence. Require [the release checks](TEST_PLAN.md#release-gate) before promotion.

## P9 analytics implementation

Migration `0005_analytics` adds nullable `imports.quality`, import-linked `monitoring_snapshots` and owner/campaign-linked `report_snapshots`. Composite foreign keys enforce source ownership. Import removal cascades its monitoring snapshot; campaign/account removal cascades reports. There is no raw input backfill. Empty schema round-trip is supported; a nonempty report table blocks destructive downgrade. Keep the additive schema for an application rollback. P10's retention guard also applies to pinned report reads and exports.

| Operation | Representation and enforcement |
|---|---|
| GET /dashboard | Registered owner totals from a repeatable-read, read-only database snapshot; date_from/date_to use the [reporting cohort](BUSINESS_RULES.md#reporting-populations-and-snapshots). Counts and rate denominators are computed in SQL, with ten recent campaigns. Demo returns a labelled synthetic sample |
| GET /models | Current loaded version, field list, verified global SHAP and existing published evaluation aggregates; never runs evaluation |
| GET /models/{version}/documents/{kind} | Static document whitelist, same-version bundle, model digest and document digest checks. Missing/wrong versions are explicit unavailable states. No request-supplied filename or path |
| GET C/monitoring | Parent lock, authoritative clock and lifecycle refresh, same D08 population service as P8, matched monitoring reference and the same forecast function as Simulator |
| POST C/reports | Empty strict JSON body, registered owner, CSRF and UUID idempotency key. Captures aggregate payload and receipt atomically; identical replay returns the existing snapshot |
| GET C/reports | Owner/campaign-bound opaque after cursor over descending (created_at,id), default 50 and maximum 200 records; returns next_after |
| GET C/reports/{id} | Owner and campaign check before immutable aggregate payload |
| GET C/exports/report.csv or report.pdf | Required report_id. Reads that immutable snapshot and audits export; fixed attachment filename, same report ID header and no-store response |

Serving imports only the standard-library histogram module from the shared package. Offline reference preparation remains in `ml/`. All artifacts are read from the configured local bundle through fixed names and verified digests. A matching model/reference is required; customer rows never enter a model report or a saved campaign report. The API performs bounded ranking reads of at most 50,001 records and only aggregate monitoring payloads persist. Reports serialize timestamps once before storage; aggregate money remains decimal integer strings for client BigInt formatting.

CSV and paginated PDF share a flattened metric/value representation. Text is neutralized for spreadsheet formulas while negative numeric money remains numeric. PDF uses a built-in font and escaped ASCII aggregate text, explicit cross-reference offsets and bounded pages, with no remote rendering dependency. These downloads do not fetch fonts, images or external URLs. P10 verifies strict parsing and extracted totals with dev-only pypdf 7.4.2; other desktop readers and deployed streaming remain unverified.

## P10 local release implementation

Release candidate `0.1.0-rc.1` requires schema `0006_release` and the existing `leadrank-v1` JSON bundle plus P9 monitoring extension. Migration 0006 adds campaign expiry/purge timestamps, an expiry index and audit request IDs; existing completed campaigns are backfilled without changing money, outcomes or saved scenarios. `purge_started_at` prevents destructive downgrade once cleanup has begun. An application recovery keeps the additive schema; a database rollback is a separate owner-authorized operation.

`app/domain/retention.py` implements the [retention policy](BUSINESS_RULES.md#completed-data-retention). The shared owner-scoped campaign lookup denies access before receipts, snapshots or nested resources can be returned. Lists/dashboard filter expired parents, including unobserved calendar closures. Streamed ranking/daily exports recheck the clock after acquiring their parent lock. Expiry is checked at request authorization, not by cancelling an already authorized stream. A request-scoped clock and correlation context propagate into synchronous worker threads and audit writes.

Maintenance first commits bounded session/reset/audit/receipt deletion in its own transaction. A separate purge transaction uses a nonblocking advisory lock, selects at most ten candidate headers, then locks owner before campaign (`FOR KEY SHARE`, `FOR UPDATE SKIP LOCKED`). It rechecks expiry and deletes one phase of at most 500 rows. Dependent payloads/revisions/ledger precede attempts, call-state references are cleared before attempt deletion, and leads cascade only to their prediction/call-state rows. Lists/imports and audit unlinking finish the purge. The marker and sanitized header persist. Holding the purge lock delays physical work but cannot bypass read denial. Ancillary cleanup commits before waiting for an owner, preventing an account-delete/audit-lock inversion. No scheduler or worker is introduced.

Start the API with `python -m scripts.serve_api`. It requires a verified loaded model for readiness, disables URL access logs and refuses forwarded client-address headers. `--allow-no-model` is an explicit setup-only option. `/ready` requires reachable PostgreSQL and the exact schema revision; with the database available it returns release, schema and model status. Missing database, incompatible schema or a required missing model returns 503. Invalid configured model bundles fail startup. Hosting behind an ingress requires a separately reviewed trusted-address policy rather than trusting arbitrary `X-Forwarded-For`.

The frontend production launcher, `npm run start`, redacts URL queries from Next.js process output. The API logs unexpected errors using exception type and request ID only; the response contains a generic message. Response headers add `X-Content-Type-Options: nosniff` and `X-Frame-Options: DENY`. Workspace data waits for a session check, checks again on focus/pageshow/visibility, resets on identity changes and clears/redirects on `session_expired`. It does not send a timer that keeps an idle session alive. Existing no-store API responses and private server shells complement browser recovery; there is no claim of instant cross-tab logout while another tab remains idle.

Local rehearsal tools are `backend/scripts/release_rehearsal.py` (loopback-only synthetic load and bounded HTTP rejection) and `release_package.py` (checksum-pinned source/model snapshots, safe extraction, isolated-schema migration and application restart recovery). Packaging excludes ignored files and non-example environment files. Recovery uses the existing locked local Python dependencies, not a clean-machine installation. It verifies persisted rankings/reports/scenarios after restarting the exact extracted candidate, expiry denial and retained saved aggregates. It creates/drops only its generated schema and does not restore the live database. See [release notes](RELEASE_NOTES.md) for evidence, recovery target and remaining hosted gates.
