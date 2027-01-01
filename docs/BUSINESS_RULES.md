# Campaign rules and worked checks

Design for FR-01–21 and §6. [Decisions](DECISIONS.md) distinguish the owner's D07 historical-correction choice from remaining review defaults. Rules use a single campaign-local day and one owner. All currency displays carry the label “scenario estimate”. Keep actual ledger movements distinguishable from forecasts.

## Settings and eligibility

Require name, positive cost, nonnegative budget and subscription value, positive integer capacity and duration, start date and a valid time zone (default Asia/Dhaka). Failed calls are charged by default. Proposed minimum retry interval is one calendar day, default two. Maximum attempts is a positive integer, default three including the first call. Use integer paisa for BDT. Validate money to two decimal places and round only displayed estimates.

Only Draft accepts setting changes or a replacement upload. A duplicate creates a fresh Draft with settings only, even when duplicating an archived campaign. On a return to Draft remove the ranking and require revalidation. Skip invalid, duplicate and restricted leads before scoring. Break equal raw scores by ascending case-sensitive ID. Calibrated ties never change rank.

## State machine

| From | Allowed destination | Guard or effect |
|---|---|---|
| Draft | Validated, Archived | Accept a nonempty reviewed import, or archive unused work |
| Validated | Scored, Draft | Publish one complete ranking or discard validation |
| Scored | Active, Draft | Activate before expiry or invalidate the ranking |
| Active | Paused, Completed | Keep existing holds on pause |
| Paused | Active, Completed | Resume only before expiry. Overdue retries are immediately available |
| Completed | Archived | Resolve all holds first under D07 |
| Archived | None | Read-only and hidden by default. Account deletion and retention still apply |

Activation may precede the start. Calls require start ≤ local date < start + duration. Check expiry when opened or changed, including while paused. At the end close even with holds. Pending attempts may still settle or be released after completion. Never reopen automatically.

Close for explicit user action, expiry, remaining below cost with zero reserved, or no possible future work. “No future work” requires no pending holds, uncontacted or released leads, or retries that could fit before the end and below the cap. Check the next possible list date if today's list already exists. A temporarily empty queue alone does not close a campaign.

## Daily list transaction

1. Resolve owner and lock the campaign. Re-evaluate time and state after locking. For a repeat generation return the day's existing list without new entries or holds. Reading historical lists remains possible after pause.
2. Exclude outstanding assignments, final outcomes, restrictions and exhausted retries. Prioritize due retries by due date then rank, then uncontacted customers by rank. A released retry preserves its previous attempt history.
3. Select at most the minimum of available candidates, daily capacity and floor(remaining / cost). If none qualify return a reason and next due date if known. Do not persist an empty list.
4. Insert the list, unique assignments with attempt IDs and holds in one transaction. Never refill a released slot on the same day. On a conflict roll back and read the committed list.

## Settlement and correction

Remaining = total − reserved − spent. Require reserved and spent ≥ 0 and their sum ≤ total at every commit. One pending assignment holds one cost. Settlement always removes that hold exactly once.

| Outcome | Charge | Attempt used | Label | Next action |
|---|---|---|---|---|
| Subscribed | One cost | Yes | Positive | Stop |
| Not subscribed | One cost | Yes | Negative | Stop |
| No response | One cost | Yes | None | Retry if allowed |
| Call failed | Per setting | Yes | None | Retry if allowed |
| Not contacted | Zero | No | None | Restore prior queue eligibility |

Occurrence must be on or after listing and no later than today, within the calling window. Late entry can occur after closure. Record the actual historical call date. A release uses the listing date. Retry due date = occurrence date + interval. Derive eligibility from effective attempts after corrections. Do not schedule from edit time.

Match owner, attempt, requested outcome, occurrence date, revision and replay identifier. An identical effective outcome is unchanged. Never apply stale conflicting edits. A correction requires current revision and an audit record. Under the owner's D07 decision, earlier assignments can also be corrected while the campaign is Active, Paused or Completed. Archived campaigns remain read-only. Apply only new charge minus old charge without recreating a hold. Reject unaffordable changes atomically.

Historical corrections preserve later assignments, actual calls and their charges. Recompute attempts used from every effective non-release outcome. The most recent actual occurrence date, with listing date as its tie-break, governs the next retry. Any effective final outcome blocks new assignments for that customer. Preserve an already pending assignment and its hold until it is settled or explicitly released; surface a history warning so the owner can review an uncalled assignment. Flag a corrected final outcome before a later listing, an invalidated earlier retry interval or attempts used above the cap. A correction can reveal a historical limit breach, but must not erase later calls to hide it. Stop additional calls at the current cap. A refund or changed history never automatically reopens a Completed campaign.

An assignment's attempt sequence is the snapshot recorded when it was listed. Historical corrections do not renumber old lists. Show current attempts used separately. Conflicting historical final outcomes remain visible for review; reporting and label aggregation must not silently turn an inconsistent history into a training example.

Bulk processing validates the entire file structure before any settlement, then settles distinct attempts in file order with a transaction per row. Reject every repeated occurrence of an attempt in the file. Valid rows may commit while other rows are rejected. Process bounded ranges, retain completed row results and let an interrupted import resume. Return accepted, unchanged and rejected rows, plus pending work while processing is incomplete.

**Ledger check in BDT.** A 100 budget at 20 per call and capacity three creates holds of 60. One subscription, one uncharged failure and one release leave 20 spent, 0 held and 80 available. Correcting the failure to no response spends another 20. Replaying it leaves 40 spent and 60 available. No additional list today.

## Calendar check

Consider a five-day campaign starting 10 January in Asia/Dhaka. Its final calling day is 14 January. A no-response on the 10th with the default interval is due on the 12th. If paused on the 11th and resumed on the 13th, this lead takes priority over a fresh lead on the 13th. A second no-response that day would be due on the 15th, outside the window. With no other work or holds, the campaign can close. A charge-free failed call still consumes an attempt.

## Estimates

Before launch use the first N unique eligible ranks where N = min(eligible, floor(budget / cost), daily capacity × days). This is an upper bound on initial reach under the stated charged-call assumption. Expected subscriptions = sum of their full-precision probabilities. Calling cost = N × cost. Gross = expected subscriptions × value. Net = gross − calling cost. Unused = budget − calling cost. Retries consume capacity and may reduce reach. Uncharged failures can release money.

**Scenario check.** With budget 100, cost 20, two calls per day for two days and six leads, N = 4. Probabilities 0.40, 0.30, 0.20 and 0.10 sum to 1.00. At value 150 the gross is 150, calling cost 80, net 70 and unused 20.

During calling show distinct observed subscriptions separately from the probability sum for unresolved listed customers with a hold or a feasible retry. Count each once. Show exhausted unlabeled customers separately. Saved scenarios retain parameters, model version, timestamp and aggregate results. Compare against the same ranking snapshot. Mark a different version clearly and never change campaign settings through a simulation.

The owner confirmed D08 on 1 January 2027. An observed subscriber has at least one effective Subscribed assignment. An effective Not subscribed assignment counts as observed negative only when no effective Subscribed exists. Exclude both final populations from pending, even if a historical correction leaves an outstanding hold. Show contradictory final histories and final customers with holds as overlapping warnings, rather than additional customers in the population total. Superseded outcome revisions are audit history, not additional observations.

Pending includes unresolved listed customers with an outstanding hold, including after completion, or an individually feasible retry. A retry requires Active or Paused, a remaining attempt, a retryable last actual outcome, enough currently free money for one call, and a possible list day before the exclusive end. If today's list already exists, the next possible list day is tomorrow. This checks individual feasibility; it does not allocate shared future capacity or promise all pending customers will be called. Listed customers with no used attempts and no hold are released uncontacted and appear separately. Never-listed customers appear as unlisted. Remaining unresolved listed customers are exhausted or blocked unlabeled. These six populations partition eligible unique customers; ever-listed coverage and history warnings overlap them.

Simulation always uses the original live ranking, independently of actual calling progress; it does not add retry probabilities or deduct actual ledger balances. Calculate both comparison inputs from one locked ranking snapshot. Keep full probability precision through the sum and monetary products; round gross and net independently to integer paisa using half-up rounding. Independent display rounding can differ by one paisa from subtracting rounded displayed amounts. Immutable saved snapshots contain only a name, source reference, model/ranking version, time, five input values and aggregate results. Source deletion unlinks the campaign reference. Customer purge does not change a saved result; account or explicit snapshot deletion removes it. Recalculation requires a live ranking and saving rejects a stale source revision or model version.

The separate unlisted upper-bound forecast uses only never-listed customers, currently free money and future ungenerated campaign days, applying the same original rank ordering and scenario arithmetic. It assumes no competing retries or released customers. Show that assumption and do not add its reach to pending reach as a guaranteed combined plan. A Completed or Archived campaign has zero future calling reach.

## Reporting populations and snapshots

Reporting uses the effective unique-customer outcome partition defined in [estimates](#estimates), including the owner's D08 precedence for contradictory finals. Outcome coverage is final customers divided by distinct ever-listed customers. Observed conversion is subscribed customers divided by final customers. Show both counts and the denominators. With no listed customers coverage is unavailable; with no final customers conversion is unavailable. Neither no-response, failed calls nor released assignments supply a negative label. These are selected and incompletely observed cohorts, not causal conversion lift or automatically valid training labels.

The owner dashboard aggregates only owned campaigns. A customer is unique within a campaign, so dashboard customer totals count customer-campaign pairs rather than asserting identity across anonymous files. Optional date filters select campaigns by their creation instant in UTC, inclusive of both selected calendar dates; outcome and ledger totals are lifetime values for those selected campaigns, not events occurring during that interval. Date-expired Active/Paused campaigns display as Completed at the read timestamp without reopening anything. Budget totals combine separate campaign budgets and do not form a shared wallet.

A pinned campaign report captures actual balances, effective-outcome counts/rates, import reconciliation, the original-ranking forecast and versioned monitoring aggregates under one campaign lock. A correction changes live analytics; it cannot rewrite an existing report. CSV and PDF must identify and render the exact same pinned report. Reports contain aggregates, source/model IDs and time, not customer identifiers or feature rows. Returning the source to Draft can remove its live ranking while leaving historical reports readable. Campaign/account deletion removes associated reports. Completed-data retention below also removes pinned reports. Saved scenarios retain their separate source-independent policy.

## Completed-data retention

Under requirements §12/A4, completed campaign data expires after 90 elapsed days (2,160 hours). The exact expiry instant is inaccessible; an instant immediately before it is accessible. Manual or early completion uses its recorded completion instant. Calendar expiry uses midnight at the original exclusive end in the campaign's time zone, even when an Active or Paused campaign was not opened for months. Pausing, late observation and later archiving cannot restart the clock. An unfinished Draft, Validated or Scored campaign, including one archived without ever completing, has no completion-based expiry.

Expired campaigns disappear from campaign lists and dashboard aggregates. All campaign-scoped reads, exports, mutations and command replays refuse expired data independently of physical cleanup progress. Cleanup on API use permanently removes leads, predictions, call state, lists, attempts, outcome history/import payloads, ledger entries, diagnostics, monitoring, pinned reports and their command receipts. A sanitized hidden campaign header and its historical aggregate counters can remain; cleanup does not invent a financial refund for expired holds. The name becomes `Expired campaign`, and identifying audit object links are cleared. Saved scenario aggregates remain under the policy in [estimates](#estimates); account deletion removes them.

Audit entries older than 180 elapsed days expire; an entry exactly at that boundary remains until a later cleanup. D12's anonymous audit retention interpretation and the existing A4/A5 defaults remain owner-review items before a hosted release. Physical deletion progresses only while the API is used. Host backup/history expiry is a separate hosted gate; local cleanup does not certify it.
