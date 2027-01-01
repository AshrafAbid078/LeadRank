# File and prediction contracts

Draft for FR-02–09, FR-12, FR-16 and SEC-06/07. Confirm D04 and D09 before implementation. The deployed model manifest owns the ordered feature list and supported categories. [Field meanings](#field-dictionary) and [test cases](TEST_PLAN.md) accompany this contract.

P6 implements the D04 review defaults locally. D04/D05 remain owner-review items and D09 remains a hosted-release gate. The current `leadrank-v1` sample requires, in order, `job`, `education`, `default`, `housing`, `loan`, `pdays`, `previous` and `poutcome`, plus `customer_id`. Age and marital status are omitted by the frozen model. The sample endpoint returns `X-LeadRank-Model-Version` and `X-LeadRank-Schema-ID`. A different configured model supplies its own declared input subset.

## Offline input

Use `bank-additional.zip` → `bank-additional/bank-additional-full.csv` from the [UCI source](https://doi.org/10.24432/C5K306). Expect semicolon-separated quoted headers, 20 inputs and `y`, 41,188 records in supplied order. Inspect the archive member and encoding before reading. Store archive and member digests, size, provenance, attribution, row index and parser version in the manifest. Fail closed on a variant mismatch. Keep raw data immutable and outside the app.

Generate sample IDs from a separate opaque sequence. Remove target, blocked fields and unused inputs. Use synthetic or development-only examples for demos. Never expose final holdout labels or use demo outcomes in training.

## Lead upload

- One accepted CSV per campaign. Use UTF-8 with optional BOM, comma delimiter, conventional double quoting, LF or CRLF. Proposed FR-06 boundaries are 10,000,000 file bytes and 50,000 data records, excluding the header. Enforce both while reading. Apply the same safety ceiling to outcome uploads.
- Require unique, case-sensitive headers after trimming. Require `customer_id` and every manifest input. Accept optional `do_not_contact` with true/false or 1/0. An omitted column means false. A present blank or unknown flag is unsafe and excludes the record.
- Keep IDs as trimmed case-sensitive text. Proposed format is 1–64 ASCII letters, digits, hyphens or underscores. Reject empty IDs. Never derive IDs from names or phone numbers. Ask for opaque identifiers and warn that automated checks cannot guarantee anonymity.
- Normalize category whitespace and case against the dictionary. Explicit `unknown` is a valid category only where listed. Empty required cells, non-finite numbers, fractional counts and out-of-domain categories are invalid. Preserve allowed-but-unseen training categories through a versioned fallback.
- Discard undeclared columns before persistence or scoring. Warn about discarded columns without echoing arbitrary headers or values. Blocked features, labels and contact details cannot enter the model. Reject recognizable personal identifiers in allowed fields. Do not log file contents or client filenames.

## Validation and acceptance

| Condition | Scope | Result |
|---|---|---|
| Oversize, invalid encoding, missing header, ambiguous quoting, wrong field count | Entire file | Remain Draft. Keep no newly parsed rows |
| Missing field, category, ID or boolean error | Record | Exclude with field and reason |
| Same normalized ID anywhere in file | All occurrences | Exclude the entire duplicate group, including IDs seen in an invalid record |
| Valid do-not-contact flag set | Record | Exclude, never score or export as callable |
| Extra columns only | Warning | Continue after discarding extras |
| Zero eligible records | Entire import | No acceptance. Offer a corrected file |

Number logical records from 2 after the header. A quoted line break does not add a record. Report row, known column or column index, stable error code and correction hint, never raw values. Count a row once using precedence duplicate → invalid → restricted, while retaining all reasons. Reconcile total records to eligible plus the three disjoint exclusions.

Propose a preview ID bound to owner, campaign revision and schema. Retain only normalized eligible records and sanitized diagnostics until acceptance or expiry. Discard raw bytes immediately after parsing, including on error. A new preview invalidates the previous one. Explicit acceptance locks the import. Replacement requires a return to Draft and invalidation of derived results.

P6 previews expire after 30 minutes. Acceptance requires the exact five counts displayed by the preview and at least one eligible lead. Settings edits invalidate an unaccepted preview. Expired previews cannot be accepted or read through the diagnostics endpoint. Opening a campaign removes its expired preview. Each registered campaign-list request also removes at most one expired preview for that owner, using a nonblocking parent lock. Accepted rows follow [completed-data retention](BUSINESS_RULES.md#completed-data-retention) and campaign/account deletion.

## P10 expiry and recovery responses

Owned campaign operations return HTTP 410 with stable code `campaign_data_expired` when the completed-data retention guard rejects access. This is distinct from `preview_expired`. The response contains a safe message and request ID, without expired rows. Foreign ownership still yields 404 before an expiry disclosure. Saved scenario endpoints remain independently readable. Expired/revoked authenticated sessions return 401 `session_expired`; incorrect login credentials retain their ordinary authentication error and do not signal workspace revocation. Private responses and errors use `Cache-Control: no-store`, `Referrer-Policy: no-referrer` and `X-Request-ID`. [Enforcement and readiness](SYSTEM_ARCHITECTURE.md#p10-local-release-implementation)

P6 applies the inclusive 10,000,000-byte and 50,000-record boundaries. The multipart envelope has a separate 65,536-byte allowance and accepts exactly one `file` part without extra fields. Accepted part media types are `text/csv`, `application/csv` and `application/vnd.ms-excel`. Filename extensions do not establish trust and filenames never become storage paths. The parser closes spooled raw files on success, failure and disconnect. Only normalized eligible features and sanitized diagnostics enter PostgreSQL.

Integer feature cells accept finite whole-number spellings such as `1` and `1.0`, within the field minimum and the JSON safe-integer ceiling of 9,007,199,254,740,991. As a conservative identifier check, P6 rejects IDs made entirely of 10–15 digits as phone-like. Other IDs still require the stated ASCII format. This heuristic cannot prove anonymity and can reject a legitimate numeric identifier. Use an opaque prefixed ID instead. Diagnostics paginate with a default of 50 and a maximum of 200 entries, and never echo an uploaded value or arbitrary extra header.

## Example for the full A manifest

| customer_id | age | job | marital | education | default | housing | loan | pdays | previous | poutcome | do_not_contact |
|---|---|---|---|---|---|---|---|---|---|---|---|
| LR_001 | 39 | services | single | high.school | no | yes | no | 999 | 0 | nonexistent | false |
| LR_002 | 51 | technician | married | professional.course | unknown | no | no | 7 | 1 | success | true |

Synthetic check. Only LR_001 reaches inference. A model that drops age and marital must omit those columns from its sample and required fields.

## Outcomes and exports

Outcome CSV requires `attempt_id`, `revision`, `outcome` and `occurred_on` (campaign-local ISO date). Outcome codes are `subscribed`, `not_subscribed`, `no_response`, `call_failed`, `not_contacted`. For a release use the list date. Reject extra ambiguous fields or multiple occurrences of one attempt within a file. Check ownership and revision per row. Report accepted, unchanged and rejected counts plus a reason for each rejection. See [outcome rules](BUSINESS_RULES.md).

P7 requires exactly those four unique trimmed headers. Decode UTF-8 with an optional BOM and use the same strict CSV structure checks and inclusive file/record ceilings as lead uploads. Bad quoting, wrong field count or invalid encoding causes no settlement. Invalid values, stale conflicting revisions, foreign attempts and every occurrence of a duplicated attempt are row rejections. An identical current outcome and occurrence date is unchanged. Diagnostics return logical record number and a safe reason, without echoing uploaded values.

The outcome-template download uses current attempt revisions. Its pending outcome cell is blank so the owner must select the actual result before importing. Do not feed the wider daily-list export directly to the four-column import. The daily export retains numeric score, probability, revision, sequence and `charge_minor` values; text is spreadsheet-safe. It also carries `history_warning` so a historical correction is visible in a saved list.

An outcome import stores a digest, normalized pending commands and sanitized per-row results. Raw bytes and client filenames are discarded. The first request processes the first 200 logical records. Larger files return `pending` and `next_pending_record`. Continue a specific 200-record range; replaying that same range cannot settle additional rows outside it. Completed rows keep their result and discard their pending payload. Refreshing the same import ID recovers progress. Every imported outcome uses the same settlement operation as the individual editor.

Ranking export contains rank, anonymous ID, score, probability and model version. Daily export adds list date, attempt ID, revision and attempt sequence. Export only eligible authorized records. Quote CSV correctly and neutralize spreadsheet formula triggers in text, including after leading whitespace or control characters. Keep genuine numeric fields numeric. Refuse a non-finite output and publish no partial ranking.

## Field dictionary

Use the dictionary inside the additional archive. The main catalogue also describes an older file. The [P1 data quality report](DATA_QUALITY_REPORT.md) records observed frequencies and source conventions.

### Customer and previous history · set A

All fields below must refer to the snapshot before ranking. A reduced model must publish its exact input list. Preserve categorical spelling, including punctuation.

| Field | Type and meaning | Permitted input or transformation |
|---|---|---|
| `age` | Integer years | Positive. Flag implausible values for source review. Include in ablation |
| `job` | Occupation | admin., blue-collar, entrepreneur, housemaid, management, retired, self-employed, services, student, technician, unemployed, unknown |
| `marital` | Marital category | divorced, married, single, unknown. Include in ablation |
| `education` | Education level | basic.4y, basic.6y, basic.9y, high.school, illiterate, professional.course, university.degree, unknown |
| `default` | Credit in default | yes, no, unknown |
| `housing` | Housing loan | yes, no, unknown |
| `loan` | Personal loan | yes, no, unknown |
| `pdays` | Days since contact in a previous campaign | Non-negative integer. Reserve 999 for the source's never-contacted sentinel in this field. Derive an indicator and separate elapsed days. Preserve the independently recorded `previous` and `poutcome` fields |
| `previous` | Earlier contacts before this campaign | Non-negative integer. Never use as current retry count |
| `poutcome` | Previous campaign result | failure, nonexistent, success |

### Additional context · B includes A and these eight fields

| Field | Domain and units | Availability question |
|---|---|---|
| `contact` | cellular, telephone | Was the channel assigned before ranking? |
| `month` | jan through dec, three lowercase letters | Is this the planned month or the recorded last call? |
| `day_of_week` | mon, tue, wed, thu, fri | Can a planned day be known before the list exists? |
| `emp.var.rate` | Finite numeric, employment variation | Was the quarterly release already available? |
| `cons.price.idx` | Finite numeric, consumer price index | Which monthly publication was available? |
| `cons.conf.idx` | Finite numeric, consumer confidence index | Does the snapshot avoid later revisions? |
| `euribor3m` | Finite numeric, three-month rate | Was the daily observation published at scoring? |
| `nr.employed` | Finite numeric, employment indicator | Does the quarterly vintage predate the decision? |

Keep B out of deployment selection until the data owner demonstrates these conditions. Economic observations from Portugal do not describe another market.

### Reserved fields and outputs

| Field | Origin | Rule |
|---|---|---|
| `duration` | Last call duration, seconds | Exclude, known after the call |
| `campaign` | Number of current contacts including last contact | Exclude, unavailable for pre-call ranking |
| `y` | yes/no subscription | Offline label only, yes maps to 1 |
| `customer_id` | Anonymous campaign identifier | Text, preserves leading zeros. Identity and tie-break only |
| `do_not_contact` | Optional contact restriction | Eligibility gate only. Missing column defaults false, malformed cell excludes row |
| `raw_score` | Frozen estimator | Finite numeric, higher ranks first |
| `probability` | Selected probability mapping | Finite in [0,1], retained at full precision for sums |
| `rank` | Ordering of eligible rows | Positive integer starting at 1 within campaign |
| `attempt_id` | One daily list assignment | Opaque server identifier. Remains stable on correction |
| `revision` | Attempt update version | Integer from 0. Increment once per effective outcome change |

Campaign duration in settings uses `duration_days`. It never enters the estimator.

## Scenario and explanation outputs

P8 snapshot inputs are strict integer-paisa money and positive integer capacity/duration values. Scenario aggregate money and fractional expectations travel as decimal strings so the client preserves large amounts. Snapshots contain no customer IDs, feature inputs or per-customer outcomes. Their source reference may become null while results remain readable. See [API representation](SYSTEM_ARCHITECTURE.md#wire-names-and-units) and [estimate definitions](BUSINESS_RULES.md#estimates).

Owned lead detail exposes only that lead's accepted inputs and pinned prediction. Available explanations declare Subscribed and raw log-odds, with baseline and grouped contributions verified against the stored score. Unavailable/mismatched versions return an explicit reason rather than substituting a newer model. These influences are neither causal effects nor a decomposition of calibrated percentage probability. [Serving contract](ML_DESIGN.md#serving-bundle-and-explanations)

## P9 aggregate quality and report outputs

For structurally valid uploads P9 retains `rows_examined` and per-input missing, unknown and unseen counts across all data rows before eligibility exclusions. It retains no rejected values. Older imports use null metadata and show unavailable. The [monitoring extension](ML_DESIGN.md#p9-reference-extension) declares fixed bins, model/source digests and complete reference counts.

Pinned `leadrank-report-v1` payloads include UTC as-of time, opaque report/campaign IDs, model version, source revision, aggregate balances/populations/rates, input reconciliation, original-ranking forecast and monitoring bins. They contain no customer IDs, per-customer predictions or feature rows. CSV and PDF consume the same payload and expose the same report ID. Full forecast precision is retained in decimal strings; undefined rates remain null with a reason. [Reporting rules](BUSINESS_RULES.md#reporting-populations-and-snapshots) and [API representation](SYSTEM_ARCHITECTURE.md#p9-analytics-implementation) own the semantics and enforcement.
