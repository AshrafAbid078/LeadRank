# Campaign rules and worked checks

Design for FR-01–21 and §6. [D04–D08, D10 and D13](DECISIONS.md) require owner review. Rules use a single campaign-local day and one owner. All currency displays carry the label “scenario estimate”. Keep actual ledger movements distinguishable from forecasts.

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

Match owner, attempt, requested outcome, occurrence date, revision and replay identifier. An identical effective outcome is unchanged. Never apply stale conflicting edits. A correction requires current revision, latest assignment and an audit record. Apply only new charge minus old charge without recreating a hold. Reject unaffordable changes atomically. Bulk processing validates the file first, then settles distinct attempts in file order with a transaction per row. Return accepted, unchanged and rejected rows.

**Ledger check in BDT.** A 100 budget at 20 per call and capacity three creates holds of 60. One subscription, one uncharged failure and one release leave 20 spent, 0 held and 80 available. Correcting the failure to no response spends another 20. Replaying it leaves 40 spent and 60 available. No additional list today.

## Calendar check

Consider a five-day campaign starting 10 January in Asia/Dhaka. Its final calling day is 14 January. A no-response on the 10th with the default interval is due on the 12th. If paused on the 11th and resumed on the 13th, this lead takes priority over a fresh lead on the 13th. A second no-response that day would be due on the 15th, outside the window. With no other work or holds, the campaign can close. A charge-free failed call still consumes an attempt.

## Estimates

Before launch use the first N unique eligible ranks where N = min(eligible, floor(budget / cost), daily capacity × days). This is an upper bound on initial reach under the stated charged-call assumption. Expected subscriptions = sum of their full-precision probabilities. Calling cost = N × cost. Gross = expected subscriptions × value. Net = gross − calling cost. Unused = budget − calling cost. Retries consume capacity and may reduce reach. Uncharged failures can release money.

**Scenario check.** With budget 100, cost 20, two calls per day for two days and six leads, N = 4. Probabilities 0.40, 0.30, 0.20 and 0.10 sum to 1.00. At value 150 the gross is 150, calling cost 80, net 70 and unused 20.

During calling show distinct observed subscriptions separately from the probability sum for unresolved listed customers with a hold or a feasible retry. Count each once. Show exhausted unlabeled customers separately. Saved scenarios retain parameters, model version, timestamp and aggregate results. Compare against the same ranking snapshot. Mark a different version clearly and never change campaign settings through a simulation.
